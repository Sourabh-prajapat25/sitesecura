"""
SiteSecura - Phase AI-A3: Strict Output Validation, Scan Integrity & Evidence Context Tests

Covers:
- AI-F03: Centralized JSON extraction, strict feature Pydantic schemas, fence unwrapping vs prose rejection
- AI-F06: Authoritative deterministic score/risk_level, check status/severity grounding, foreign/invalid finding ID rejection
- AI-F08: ScanCheck.technical_details, confidence, score_breakdown enrichment & redaction/boundary preservation
- Cache & Persistence: Never persist or cache invalid/ungrounded outputs; zero leaked provider internals
"""
import json
import os
import sys
import uuid
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.ai import AIGeneration
from app.models.billing import Subscription, UsageRecord
from app.models.scan import Scan, ScanCheck
from app.models.website import Website
from app.core.rate_limit import _memory_rate_limits
from app.services.ai.base import AIProvider, AIResponse, AIValidationException
from app.services.ai.context_builder import AIContextBuilder
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.groq_provider import GroqProvider
from app.services.ai.orchestrator import orchestrator
from app.services.ai.validator import MAX_AI_RESPONSE_CHARS, extract_json_object

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_ai_advisor_a3.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _sqlite_fk_async(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestAsyncSessionLocal = async_sessionmaker(
    bind=test_async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

test_sync_engine = create_engine(
    TEST_SYNC_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_sync_engine, "connect")
def _sqlite_fk_sync(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass

    Base.metadata.create_all(bind=test_sync_engine)

    async def override_get_db():
        async with TestAsyncSessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    def override_get_sync_db():
        with TestSyncSessionLocal() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal
    orig_providers = dict(orchestrator.providers)

    yield

    orchestrator.providers = orig_providers
    app.dependency_overrides.clear()
    test_sync_engine.dispose()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def reset_state():
    _memory_rate_limits.clear()
    orchestrator._provider_failure_cooldown.clear()


class RawPayloadProvider(AIProvider):
    """Returns exact raw string content (unparsed) to test centralized validation & extraction."""

    def __init__(self, raw_content: str, name: str = "groq1", model: str = "mock-a3"):
        super().__init__(name=name, model=model, api_key="mock-key")
        self.raw_content = raw_content
        self.call_count = 0

    async def generate(self, prompt: str, system_prompt: str, temperature: float = 0.2, max_tokens: int = 2000, response_format_json: bool = True) -> AIResponse:
        self.call_count += 1
        return AIResponse(
            content=self.raw_content,
            structured_data=None,
            provider_used=self.name,
            model_used=self.model,
            latency_ms=15,
        )

    async def health_check(self) -> bool:
        return True


def _create_pro_org(client: TestClient, plan: str = "pro"):
    uid = f"u_a3_{uuid.uuid4().hex[:6]}"
    auth = f"Bearer dev-token-{uid}-free"
    me = client.get("/api/v1/auth/me", headers={"Authorization": auth}).json()
    org_id = uuid.UUID(me["organization"]["id"])
    with TestSyncSessionLocal() as db:
        sub = db.execute(select(Subscription).where(Subscription.organization_id == org_id)).scalar_one()
        sub.plan = plan
        sub.status = "active"
        db.commit()
    return auth, org_id


def _create_rich_scan(org_id: uuid.UUID, score: int = 68, risk_level: str = "Medium Risk", with_website: bool = True):
    with TestSyncSessionLocal() as db:
        site_id = None
        if with_website:
            site = Website(
                id=uuid.uuid4(),
                organization_id=org_id,
                name="Prod Target",
                domain="https://target.example.test",
                normalized_domain="target.example.test",
            )
            db.add(site)
            db.flush()
            site_id = site.id

        scan = Scan(
            id=uuid.uuid4(),
            organization_id=org_id,
            website_id=site_id,
            domain="https://target.example.test",
            normalized_domain="target.example.test",
            status="completed",
            score=score,
            risk_level=risk_level,
            score_breakdown={"headers": {"score": 12, "max": 25}, "dns": {"score": 15, "max": 25}},
            passed_checks_count=5,
            total_checks_count=8,
        )
        db.add(scan)
        db.flush()

        c_fail = ScanCheck(
            id=uuid.uuid4(),
            scan_id=scan.id,
            check_type="dns_dmarc",
            name="DMARC Email Auth",
            title="Missing DMARC Policy",
            status="fail",
            severity="high",
            score_impact=-15,
            confidence=0.95,
            summary="No _dmarc TXT record present.",
            why_it_matters="Attackers can spoof domain emails.",
            how_to_fix="Add TXT _dmarc v=DMARC1; p=quarantine;",
            technical_details={"observed_record": None, "server": "nginx", "raw_content": "SHOULD_BE_OMITTED"},
            evidence='{"dns_lookup": "NXDOMAIN"}',
        )
        c_unknown = ScanCheck(
            id=uuid.uuid4(),
            scan_id=scan.id,
            check_type="tls_cipher",
            name="TLS Cipher Check",
            title="TLS Inspection Indeterminate",
            status="unknown",
            severity="info",
            score_impact=0,
            confidence=0.35,
            summary="Remote firewall timed out on TLS probe.",
            why_it_matters="Cipher strength could not be assessed.",
            how_to_fix="Ensure port 443 accepts handshake.",
            technical_details={"timeout_ms": 5000},
            evidence=None,
        )
        c_pass = ScanCheck(
            id=uuid.uuid4(),
            scan_id=scan.id,
            check_type="https_redirect",
            name="HTTPS Enforcement",
            title="HTTP Redirects to HTTPS",
            status="pass",
            severity="info",
            score_impact=0,
            confidence=1.0,
            summary="301 redirect observed.",
        )
        db.add_all([c_fail, c_unknown, c_pass])
        db.commit()
        return scan.id, c_fail.id, c_unknown.id, c_pass.id


# ---------------------------------------------------------------------------
# 7.1 Provider response extraction & strict schema validation
# ---------------------------------------------------------------------------

def test_a3_extract_json_fences_vs_invalid_shapes():
    # Clean fenced JSON is unwrapped
    fenced = '```json\n{"summary": "OK", "what_we_found": "Missing CSP"}\n```'
    assert extract_json_object(fenced) == {"summary": "OK", "what_we_found": "Missing CSP"}

    # Surrounding prose, empty, truncated, array, scalar, oversized, refusal all rejected
    invalid_samples = [
        "",
        "   \n\t ",
        'Here is the JSON:\n```json\n{"a": 1}\n```',
        '{"summary": "truncated',
        '["not", "an", "object"]',
        '"plain scalar string"',
        "12345",
        "I'm sorry, I cannot assist with that security request.",
        json.dumps({"summary": "x" * (MAX_AI_RESPONSE_CHARS + 50)}),
    ]
    for sample in invalid_samples:
        with pytest.raises(AIValidationException):
            extract_json_object(sample)


@pytest.mark.parametrize(
    "bad_raw",
    [
        "",
        "   \n ",
        "{bad json",
        '{"summary": "cut off',
        '["list_not_object"]',
        '{"summary": "Missing what_we_found"}',  # missing required field
        '{"summary": 123, "what_we_found": "Missing header"}',  # wrong type
        '{"summary": "OK", "what_we_found": "Missing DMARC", "confidence": "ultra_high"}',  # bad enum
        "As an AI language model, I cannot analyze websites.",  # refusal
        'Sure! {"summary": "OK", "what_we_found": "Missing DMARC"}',  # surrounding prose
        '{"summary": "' + ("A" * 5000) + '", "what_we_found": "X"}',  # field length overflow
    ],
)
def test_a3_malformed_provider_outputs_rejected_not_cached_and_refunded(bad_raw: str):
    client = TestClient(app)
    auth, org_id = _create_pro_org(client)
    scan_id, fail_id, _, _ = _create_rich_scan(org_id)

    bad_prov = RawPayloadProvider(raw_content=bad_raw, name="groq1")
    orchestrator.providers = {"groq1": bad_prov}

    res = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth},
        json={"scan_id": str(scan_id), "check_id": str(fail_id)},
    )
    assert res.status_code == 503
    err = res.json()["detail"]["error"]
    assert err["code"] == "AI_SERVICE_UNAVAILABLE"
    assert "validated" in err["message"].lower()
    # Must never leak raw invalid payload to client
    if len(bad_raw.strip()) >= 8 and "validated" not in bad_raw.lower():
        assert bad_raw.strip()[:25] not in res.text

    # Quota refunded and ZERO "success" rows persisted/cached
    with TestSyncSessionLocal() as db:
        usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one_or_none()
        assert (usage.ai_requests_count if usage else 0) == 0
        succ_rows = db.execute(
            select(AIGeneration).where(
                AIGeneration.scan_id == scan_id,
                AIGeneration.request_status == "success",
            )
        ).scalars().all()
        assert len(succ_rows) == 0


def test_a3_strict_nested_and_plan_extra_fields_and_types_rejected():
    client = TestClient(app)
    auth, org_id = _create_pro_org(client)
    scan_id, fail_id, _, _ = _create_rich_scan(org_id)

    # FixGuide with bool step_number, bad priority enum, or unexpected nested field in step -> rejected
    bad_fix_payloads = [
        json.dumps({"title": "Fix", "priority": "Urgent", "steps": [{"step_number": 1, "title": "A", "instruction": "B"}]}),
        json.dumps({"title": "Fix", "priority": "High", "steps": [{"step_number": True, "title": "A", "instruction": "B"}]}),
        json.dumps({"title": "Fix", "priority": "High", "steps": [{"step_number": 1, "title": "A", "instruction": "B", "malicious_exec": "rm -rf"}]}),
        json.dumps({"title": "Fix", "priority": "High", "steps": []}),
    ]
    for raw in bad_fix_payloads:
        orchestrator.providers = {"groq1": RawPayloadProvider(raw)}
        r = client.post(
            "/api/v1/ai/fix-guide",
            headers={"Authorization": auth},
            json={"scan_id": str(scan_id), "check_id": str(fail_id)},
        )
        assert r.status_code == 503

    # SecurityPlan with unexpected extra top-level key rejected (extra="forbid")
    bad_plan = json.dumps({
        "phases": [{
            "phase_name": "Phase 1",
            "items": [{"rank": 1, "title": "Missing DMARC Policy", "severity": "high", "action_summary": "Add TXT"}],
        }],
        "invented_score_override": 99,
    })
    orchestrator.providers = {"groq1": RawPayloadProvider(bad_plan)}
    r_plan = client.post(
        "/api/v1/ai/security-plan",
        headers={"Authorization": auth},
        json={"scan_id": str(scan_id)},
    )
    assert r_plan.status_code == 503


@pytest.mark.asyncio
async def test_a3_providers_reject_empty_and_unwrap_fences_via_http():
    gemini = GeminiProvider(name="gemini", model="gemini-1.5-flash", api_key="AIzaFakeKey1234567890")
    mock_g_client = AsyncMock()
    mock_g_client.__aenter__.return_value = mock_g_client
    mock_g_client.post.return_value = httpx.Response(
        200,
        json={"candidates": [{"content": {"parts": [{"text": '```json\n{"summary": "S", "what_we_found": "W"}\n```'}]}}]},
    )
    with patch("app.services.ai.gemini_provider.httpx.AsyncClient", return_value=mock_g_client):
        ok_res = await gemini.generate(prompt="p", system_prompt="s")
        assert ok_res.structured_data == {"summary": "S", "what_we_found": "W"}

    groq = GroqProvider(name="groq1", model="llama", api_key="gsk_FakeKey1234567890")
    mock_q_client = AsyncMock()
    mock_q_client.__aenter__.return_value = mock_q_client
    mock_q_client.post.return_value = httpx.Response(
        200,
        json={"choices": [{"message": {"content": "   "}}]},
    )
    with patch("app.services.ai.groq_provider.httpx.AsyncClient", return_value=mock_q_client):
        with pytest.raises(AIValidationException):
            await groq.generate(prompt="p", system_prompt="s")


# ---------------------------------------------------------------------------
# 7.2 Deterministic scan integrity & finding-reference grounding
# ---------------------------------------------------------------------------

def test_a3_score_and_risk_cannot_be_overridden_by_provider():
    client = TestClient(app)
    auth, org_id = _create_pro_org(client)
    scan_id, _, _, _ = _create_rich_scan(org_id, score=58, risk_level="Medium Risk")

    # Provider tries to inject score=100 and risk_level="Excellent"
    spoofed_summary = json.dumps({
        "score": 100,
        "risk_level": "Excellent",
        "posture_headline": "Email authentication needs remediation.",
        "score_assessment": "Moderate posture with high-severity DNS gaps.",
    })
    orchestrator.providers = {"groq1": RawPayloadProvider(spoofed_summary)}

    res = client.post(
        "/api/v1/ai/security-summary",
        headers={"Authorization": auth},
        json={"scan_id": str(scan_id)},
    )
    assert res.status_code == 200
    sd = res.json()["structured_data"]
    assert sd["score"] == 58
    assert sd["risk_level"] == "Medium Risk"


def test_a3_foreign_or_invalid_finding_ids_rejected_and_general_advice_separated():
    client = TestClient(app)
    auth_a, org_a = _create_pro_org(client)
    _, org_b = _create_pro_org(client)
    scan_a, fail_a, _, _ = _create_rich_scan(org_a)
    _, foreign_b, _, _ = _create_rich_scan(org_b)

    # 1. Plan referencing foreign tenant finding UUID -> rejected
    foreign_plan = json.dumps({
        "phases": [{
            "phase_name": "Phase 1",
            "items": [{
                "rank": 1,
                "finding_id": str(foreign_b),
                "title": "Cross-tenant leak",
                "severity": "critical",
                "action_summary": "Fix something",
            }],
        }]
    })
    orchestrator.providers = {"groq1": RawPayloadProvider(foreign_plan)}
    r_for = client.post("/api/v1/ai/security-plan", headers={"Authorization": auth_a}, json={"scan_id": str(scan_a)})
    assert r_for.status_code == 503

    # 2. Plan referencing non-existent UUID -> rejected
    fake_uuid_plan = json.dumps({
        "phases": [{
            "phase_name": "Phase 1",
            "items": [{
                "rank": 1,
                "finding_id": str(uuid.uuid4()),
                "title": "Non-existent",
                "severity": "high",
                "action_summary": "Fix",
            }],
        }]
    })
    orchestrator._provider_failure_cooldown.clear()
    orchestrator.providers = {"groq1": RawPayloadProvider(fake_uuid_plan)}
    r_fake = client.post("/api/v1/ai/security-plan", headers={"Authorization": auth_a}, json={"scan_id": str(scan_a)})
    assert r_fake.status_code == 503

    # 3. Valid plan matching fail_a (wrong severity "low" from LLM overridden to authoritative "high")
    #    + 1 general best-practice item cleanly marked "general_recommendation"
    valid_mixed_plan = json.dumps({
        "phases": [{
            "phase_name": "Phase 1",
            "items": [
                {
                    "rank": 1,
                    "finding_id": str(fail_a),
                    "title": "Missing DMARC Policy",
                    "severity": "low",  # LLM tries to downgrade critical/high finding
                    "action_summary": "Publish _dmarc TXT record.",
                },
                {
                    "rank": 2,
                    "title": "Enable security monitoring alerts",
                    "severity": "low",
                    "action_summary": "Configure alert webhooks.",
                },
            ],
        }]
    })
    orchestrator._provider_failure_cooldown.clear()
    orchestrator.providers = {"groq1": RawPayloadProvider(valid_mixed_plan)}
    r_ok = client.post("/api/v1/ai/security-plan", headers={"Authorization": auth_a}, json={"scan_id": str(scan_a)})
    assert r_ok.status_code == 200
    items = r_ok.json()["structured_data"]["phases"][0]["items"]
    assert items[0]["finding_id"] == str(fail_a)
    assert items[0]["severity"] == "high"  # Enforced from ScanCheck, NOT LLM's "low"
    assert items[0]["grounding_status"] == "verified_finding"
    assert items[1]["grounding_status"] == "general_recommendation"


def test_a3_unknown_and_fail_status_contradictions_rejected():
    client = TestClient(app)
    auth, org_id = _create_pro_org(client)
    scan_id, fail_id, unknown_id, _ = _create_rich_scan(org_id)

    # Claiming an UNKNOWN check "has passed" or "verified as passing" is rejected
    bad_unknown = json.dumps({
        "summary": "This check has passed cleanly.",
        "what_we_found": "TLS configuration is verified as passing.",
    })
    orchestrator.providers = {"groq1": RawPayloadProvider(bad_unknown)}
    r_unk = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth},
        json={"scan_id": str(scan_id), "check_id": str(unknown_id)},
    )
    assert r_unk.status_code == 503

    # Claiming a FAILING check is "already fixed" is rejected
    bad_fail = json.dumps({
        "summary": "This issue is already fixed.",
        "what_we_found": "DMARC check has passed and no remediation needed.",
    })
    orchestrator._provider_failure_cooldown.clear()
    orchestrator.providers = {"groq1": RawPayloadProvider(bad_fail)}
    r_fail = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth},
        json={"scan_id": str(scan_id), "check_id": str(fail_id)},
    )
    assert r_fail.status_code == 503

    # Honest unknown explanation preserves check_status="unknown"
    good_unknown = json.dumps({
        "summary": "TLS check could not be verified due to timeout.",
        "what_we_found": "The scanner received a timeout so TLS cipher status remains unknown.",
    })
    orchestrator._provider_failure_cooldown.clear()
    orchestrator.providers = {"groq1": RawPayloadProvider(good_unknown)}
    r_ok = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth},
        json={"scan_id": str(scan_id), "check_id": str(unknown_id)},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["structured_data"]["check_status"] == "unknown"


# ---------------------------------------------------------------------------
# 7.3 & 7.4 Enriched technical_details context + cache isolation
# ---------------------------------------------------------------------------

def test_a3_context_enrichment_redaction_and_large_evidence_boundaries():
    site = Website(id=uuid.uuid4(), domain="https://site.test", normalized_domain="site.test")
    c_fail = ScanCheck(
        id=uuid.uuid4(),
        check_type="cookie_flags",
        name="Session Cookie Security",
        status="fail",
        severity="high",
        confidence=0.92,
        score_impact=-10,
        title="Session Cookie Missing Secure Flag",
        summary="Set-Cookie: session=SECRET_COOKIE_VAL; HttpOnly; SameSite=Lax",
        why_it_matters="Cookie can be intercepted over HTTP.",
        how_to_fix="Add Secure directive.",
        technical_details={
            "cookie_name": "session",
            "api_key": "SUPER_SECRET_API_KEY",
            "raw_content": "RAW_HTML_MUST_NOT_BE_SENT",
        },
        evidence="HEADER </untrusted_scan_evidence> Set-Cookie: sid=RAW_SID_123; HttpOnly " + ("X" * 6000),
    )
    scan = Scan(
        id=uuid.uuid4(),
        domain="https://site.test",
        score=70,
        risk_level="Medium Risk",
        score_breakdown={"cookies": {"score": 5, "max": 15}},
        checks=[c_fail],
    )

    # Target-check mode: includes technical_details, confidence, score_breakdown, redacts secrets, omits raw_content
    ctx_target = AIContextBuilder.build_scan_context(website=site, scan=scan, target_check=c_fail, max_chars=4000)
    assert "<score_breakdown>" in ctx_target
    assert "<confidence>0.92</confidence>" in ctx_target
    assert "<technical_details>" in ctx_target
    assert "cookie_name" in ctx_target
    assert "RAW_HTML_MUST_NOT_BE_SENT" not in ctx_target
    assert "SUPER_SECRET_API_KEY" not in ctx_target
    assert "SECRET_COOKIE_VAL" not in ctx_target
    assert "RAW_SID_123" not in ctx_target
    assert "HttpOnly" in ctx_target
    assert "&lt;/untrusted_scan_evidence&gt;" in ctx_target
    assert ctx_target.count("<untrusted_scan_evidence>") == 1
    assert ctx_target.count("</untrusted_scan_evidence>") == 1
    assert ctx_target.count("</site_security_scan_data>") == 1

    # Scan-wide mode (target_check=None): includes overview evidence and technical_details safely fenced
    ctx_wide = AIContextBuilder.build_scan_context(website=None, scan=scan, target_check=None, max_chars=4000)
    assert "<untrusted_finding_evidence>" in ctx_wide
    assert "</untrusted_finding_evidence>" in ctx_wide
    assert "SUPER_SECRET_API_KEY" not in ctx_wide


def test_a3_cache_isolation_and_valid_fallback_recovery():
    client = TestClient(app)
    auth_a, org_a = _create_pro_org(client)
    auth_b, org_b = _create_pro_org(client)

    scan_a, fail_a, _, _ = _create_rich_scan(org_a, score=65, with_website=False)
    scan_b, fail_b, _, _ = _create_rich_scan(org_b, score=90, with_website=False)

    # Provider 1 returns invalid JSON, Provider 2 returns valid fenced JSON
    bad_p1 = RawPayloadProvider('{"summary": "missing_what_we_found"}', name="groq1")
    good_p2 = RawPayloadProvider('```json\n{"summary": "DMARC missing", "what_we_found": "No DMARC TXT record"}\n```', name="groq2")
    orchestrator.providers = {"groq1": bad_p1, "groq2": good_p2}

    res_a1 = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth_a},
        json={"scan_id": str(scan_a), "check_id": str(fail_a)},
    )
    assert res_a1.status_code == 200
    assert res_a1.json()["provider_used"] == "groq2"
    assert res_a1.json()["fallback_used"] is True
    assert res_a1.json()["structured_data"]["what_we_found"] == "No DMARC TXT record"

    # Org B's scan must NOT hit Org A's cache
    good_p1_b = RawPayloadProvider('{"summary": "Org B summary", "what_we_found": "Org B check"}', name="groq1")
    orchestrator._provider_failure_cooldown.clear()
    orchestrator.providers = {"groq1": good_p1_b}
    res_b = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth_b},
        json={"scan_id": str(scan_b), "check_id": str(fail_b)},
    )
    assert res_b.status_code == 200
    assert res_b.json()["cached"] is False
    assert res_b.json()["structured_data"]["summary"] == "Org B summary"
    assert good_p1_b.call_count == 1

    # Org B refresh hits Org B's cache cleanly
    res_b2 = client.post(
        "/api/v1/ai/explain-finding",
        headers={"Authorization": auth_b},
        json={"scan_id": str(scan_b), "check_id": str(fail_b)},
    )
    assert res_b2.status_code == 200
    assert res_b2.json()["cached"] is True
    assert good_p1_b.call_count == 1
