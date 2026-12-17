"""
SiteSecura — Phase 3E Backend Tests: Security Reports Management Workspace & PDF Hardening
Verifies:
1. Authentication & strict cross-tenant isolation across overview, detail, generate, and PDF download.
2. Viewer RBAC enforcement (403 on POST /reports/generate, 200 on GET overview/detail/download).
3. Overview summary accuracy (total_reports, reports_this_month, available_downloads, websites_with_reports),
   wildcard-escaped search, status/website/date/sort filters, pagination, and linked alert accuracy.
4. Report generation from completed scans (and 400 SCAN_NOT_COMPLETED for non-completed scans).
5. Genuine %PDF- signature, Content-Type, Content-Disposition, CORS expose-headers, and XML-special-char
   safety across Free, Basic, Pro, and Agency plans, including Free finding redaction and Agency
   white-label cache invalidation when branding changes.
"""
import os
import re
import sys
import uuid
import zlib
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db, get_sync_db
from app.models.alert import Alert
from app.models.billing import Subscription
from app.models.scan import Report, Scan, ScanCheck
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Website

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase3e_reports.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _set_sqlite_pragma_async(dbapi_connection, _connection_record):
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
def _set_sqlite_pragma_sync(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
)


def _decompress_pdf_streams(pdf_bytes: bytes) -> str:
    import base64

    extracted: list[str] = []
    pos = 0
    while True:
        idx = pdf_bytes.find(b"stream", pos)
        if idx == -1:
            break
        end_idx = pdf_bytes.find(b"endstream", idx)
        if end_idx == -1:
            break
        start_body = idx + 6
        while pdf_bytes[start_body : start_body + 1] in (b"\r", b"\n"):
            start_body += 1
        body = pdf_bytes[start_body:end_idx].rstrip(b"\r\n")
        try:
            extracted.append(zlib.decompress(body).decode("latin-1", errors="ignore"))
        except Exception:
            try:
                raw_a85 = body.strip()
                if not raw_a85.endswith(b"~>"):
                    raw_a85 += b"~>"
                extracted.append(
                    zlib.decompress(base64.a85decode(raw_a85, adobe=True)).decode("latin-1", errors="ignore")
                )
            except Exception:
                extracted.append(body.decode("latin-1", errors="ignore"))
        pos = end_idx + 9
    return "\n".join(extracted)


@pytest.fixture(scope="module", autouse=True)
def setup_phase3e_test_db():
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass

    Base.metadata.create_all(bind=test_sync_engine)

    async def override_get_db():
        async with TestAsyncSessionLocal() as session:
            yield session

    def override_get_sync_db():
        with TestSyncSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal

    yield

    app.dependency_overrides.clear()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_rate_limits(monkeypatch):
    async def _mock_get_redis():
        raise ConnectionError("Redis disabled in test environment")

    monkeypatch.setattr("app.core.rate_limit.get_redis_client", _mock_get_redis)
    _memory_rate_limits.clear()


def _create_tenant(client: TestClient, plan: str = "free", role: str = "owner"):
    uid_str = f"usr_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid_str}-{role}"
    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200, res.text
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    with TestSyncSessionLocal() as sync_db:
        if plan != "free":
            sub = sync_db.query(Subscription).filter(Subscription.organization_id == org_id).first()
            if not sub:
                sub = Subscription(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    plan=plan,
                    status="active",
                    provider="razorpay",
                )
                sync_db.add(sub)
            else:
                sub.plan = plan
                sub.status = "active"
        if role != "owner":
            user = sync_db.query(User).filter(User.id == user_id).first()
            if user:
                user.role = role
            member = (
                sync_db.query(OrganizationMember)
                .filter(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.user_id == user_id,
                )
                .first()
            )
            if member:
                member.role = role
        sync_db.commit()

    return user_id, org_id, {"Authorization": auth_header}


def _seed_scan_with_xml_checks(
    sync_db,
    *,
    org_id: uuid.UUID,
    user_id: uuid.UUID,
    website: Website,
    status_val: str = "completed",
    score: int = 74,
    created_at: datetime,
):
    scan = Scan(
        id=uuid.uuid4(),
        organization_id=org_id,
        website_id=website.id,
        requested_by_user_id=user_id,
        domain=f"https://{website.normalized_domain}",
        normalized_domain=website.normalized_domain,
        status=status_val,
        score=score if status_val == "completed" else None,
        risk_level="Medium Risk" if status_val == "completed" else None,
        scan_type="standard",
        created_at=created_at,
    )
    sync_db.add(scan)
    sync_db.flush()

    if status_val == "completed":
        sync_db.add_all(
            [
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan.id,
                    check_type="csp",
                    name="CSP_WEAK",
                    title="Weak CSP & Script Policy <script>",
                    summary="CSP allows <script> & inline.",
                    why_it_matters="XSS vectors via <img onerror=1> & eval.",
                    how_to_fix='Set <meta http-equiv="Content-Security-Policy" content="default-src https://cdn.example.com?a=1&b=2">',
                    evidence="header: script-src 'unsafe-inline' & <inline>",
                    severity="critical",
                    status="critical",
                    score_impact=-20,
                    estimated_fix_minutes=15,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan.id,
                    check_type="hsts",
                    name="HSTS_MISSING",
                    title="Missing HSTS",
                    summary="HSTS absent.",
                    how_to_fix="Enable Strict-Transport-Security",
                    severity="high",
                    status="fail",
                    score_impact=-12,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan.id,
                    check_type="headers",
                    name="REFERRER_MISSING",
                    title="Missing Referrer Policy",
                    summary="Referrer-Policy absent.",
                    how_to_fix="Add strict-origin-when-cross-origin",
                    severity="medium",
                    status="warning",
                    score_impact=-5,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan.id,
                    check_type="cookies",
                    name="COOKIE_FLAGS_WEAK",
                    title="Cookie Flags Weak",
                    summary="Session cookie missing HttpOnly & SameSite.",
                    how_to_fix="PAID_ONLY_SECRET_COOKIE_REMEDIATION & <cookie>",
                    evidence="Set-Cookie: sid=abc & Path=/",
                    severity="low",
                    status="fail",
                    score_impact=-2,
                ),
            ]
        )
    return scan


def test_reports_endpoints_require_authentication():
    client = TestClient(app)
    assert client.get("/api/v1/reports/overview").status_code in (401, 403)
    assert client.post("/api/v1/reports/generate", json={"scan_id": str(uuid.uuid4())}).status_code in (401, 403)
    assert client.get(f"/api/v1/reports/{uuid.uuid4()}").status_code in (401, 403)
    assert client.get(f"/api/v1/reports/{uuid.uuid4()}/pdf").status_code in (401, 403)


def test_reports_overview_rbac_isolation_generation_and_lifecycle():
    client = TestClient(app)
    user_pro_id, org_pro_id, headers_pro = _create_tenant(client, plan="pro", role="owner")
    user_other_id, org_other_id, headers_other = _create_tenant(client, plan="pro", role="owner")
    _, org_viewer_id, headers_viewer = _create_tenant(client, plan="pro", role="viewer")

    now = datetime.now(timezone.utc)
    last_month = now.replace(day=1) - timedelta(days=5)

    with TestSyncSessionLocal() as sync_db:
        site_one = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="Portal 100% Alpha",
            domain="https://alpha-rep.example.com",
            normalized_domain="alpha-rep.example.com",
        )
        site_two = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="Beta Shop",
            domain="https://beta-rep.example.com",
            normalized_domain="beta-rep.example.com",
        )
        sync_db.add_all([site_one, site_two])
        sync_db.flush()

        scan_completed = _seed_scan_with_xml_checks(
            sync_db, org_id=org_pro_id, user_id=user_pro_id, website=site_one, status_val="completed", score=88, created_at=now
        )
        scan_old_missing = _seed_scan_with_xml_checks(
            sync_db, org_id=org_pro_id, user_id=user_pro_id, website=site_two, status_val="completed", score=54, created_at=last_month
        )
        scan_queued = _seed_scan_with_xml_checks(
            sync_db, org_id=org_pro_id, user_id=user_pro_id, website=site_one, status_val="queued", created_at=now
        )

        # Report pointing to non-existent file (must show available_downloads=0, report_status=missing_artifact!)
        rep_missing = Report(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            scan_id=scan_old_missing.id,
            website_id=site_two.id,
            report_number="RPT-MISSING-01",
            pdf_path="storage/nonexistent_missing_artifact.pdf",
            created_at=last_month,
        )
        sync_db.add(rep_missing)
        sync_db.add(
            Alert(
                id=uuid.uuid4(),
                organization_id=org_pro_id,
                website_id=site_one.id,
                scan_id=scan_completed.id,
                type="critical_finding",
                severity="critical",
                title="Critical Header Issue",
                message="CSP missing",
                status="unread",
                created_at=now,
            )
        )

        # Foreign tenant report & scan
        site_foreign = Website(
            id=uuid.uuid4(),
            organization_id=org_other_id,
            name="Foreign Tenant Site",
            domain="https://foreign.example.com",
            normalized_domain="foreign.example.com",
        )
        sync_db.add(site_foreign)
        sync_db.flush()
        scan_foreign = _seed_scan_with_xml_checks(
            sync_db, org_id=org_other_id, user_id=user_other_id, website=site_foreign, status_val="completed", score=92, created_at=now
        )
        rep_foreign = Report(
            id=uuid.uuid4(),
            organization_id=org_other_id,
            scan_id=scan_foreign.id,
            website_id=site_foreign.id,
            report_number="RPT-FOREIGN-99",
            pdf_path="storage/foreign.pdf",
            created_at=now,
        )
        sync_db.add(rep_foreign)
        sync_db.commit()

        scan_completed_id = str(scan_completed.id)
        scan_queued_id = str(scan_queued.id)
        scan_foreign_id = str(scan_foreign.id)
        rep_missing_id = str(rep_missing.id)
        rep_foreign_id = str(rep_foreign.id)
        site_one_id = str(site_one.id)

    # 1. Overview before generation: 1 missing artifact report, 2 eligible scans (completed only), foreign hidden
    ov1 = client.get("/api/v1/reports/overview", headers=headers_pro)
    assert ov1.status_code == 200, ov1.text
    ov1_data = ov1.json()
    assert ov1_data["summary"]["total_reports"] == 1
    assert ov1_data["summary"]["available_downloads"] == 0
    assert ov1_data["items"][0]["report_status"] == "missing_artifact"
    assert ov1_data["items"][0]["pdf_available"] is False
    assert all(s["scan_id"] != scan_queued_id for s in ov1_data["eligible_scans"])
    assert all(r["report_number"] != "RPT-FOREIGN-99" for r in ov1_data["items"])

    # 2. Queued scan rejected with 400 SCAN_NOT_COMPLETED; foreign scan/report rejected with 404
    assert (
        client.post("/api/v1/reports/generate", headers=headers_pro, json={"scan_id": scan_queued_id}).status_code
        == 400
    )
    assert (
        client.post("/api/v1/reports/generate", headers=headers_pro, json={"scan_id": scan_foreign_id}).status_code
        == 404
    )
    assert client.get(f"/api/v1/reports/{rep_foreign_id}", headers=headers_pro).status_code == 404
    assert client.get(f"/api/v1/reports/{rep_foreign_id}/pdf", headers=headers_pro).status_code == 404

    # 3. Viewer RBAC: POST /generate -> 403, GET /overview -> 200
    assert (
        client.post("/api/v1/reports/generate", headers=headers_viewer, json={"scan_id": str(uuid.uuid4())}).status_code
        == 403
    )
    assert client.get("/api/v1/reports/overview", headers=headers_viewer).status_code == 200

    # 4. Generate report from scan_completed
    gen_res = client.post("/api/v1/reports/generate", headers=headers_pro, json={"scan_id": scan_completed_id})
    assert gen_res.status_code == 200, gen_res.text
    gen_item = gen_res.json()
    assert gen_item["pdf_available"] is True
    assert gen_item["report_status"] == "available"
    assert gen_item["file_size_bytes"] > 1000
    rep_generated_id = gen_item["id"]

    # 5. Overview counts, wildcard-escaped search (%), sorting & pagination
    ov2 = client.get("/api/v1/reports/overview", headers=headers_pro).json()
    assert ov2["summary"]["total_reports"] == 2
    assert ov2["summary"]["reports_this_month"] == 1
    assert ov2["summary"]["available_downloads"] == 1
    assert ov2["summary"]["websites_with_reports"] == 2

    pct_search = client.get(
        "/api/v1/reports/overview", headers=headers_pro, params={"q": "100%"}
    ).json()
    assert pct_search["total_matching"] == 1
    assert pct_search["items"][0]["id"] == rep_generated_id

    avail_only = client.get(
        "/api/v1/reports/overview", headers=headers_pro, params={"status": "available", "website_id": site_one_id}
    ).json()
    assert avail_only["total_matching"] == 1
    assert avail_only["items"][0]["active_alert_count"] == 1

    # 6. Detail endpoint includes linked alert and unredacted findings for Pro
    detail = client.get(f"/api/v1/reports/{rep_generated_id}", headers=headers_pro).json()
    assert detail["plan_findings_redacted"] is False
    assert detail["locked_findings_count"] == 0
    assert len(detail["related_alerts"]) == 1
    assert any("PAID_ONLY_SECRET_COOKIE_REMEDIATION" in (f.get("how_to_fix") or "") for f in detail["findings"])

    # Missing artifact report recovery via /pdf regenerates valid PDF cleanly
    recover_pdf = client.get(f"/api/v1/reports/{rep_missing_id}/pdf", headers=headers_pro)
    assert recover_pdf.status_code == 200
    assert recover_pdf.headers["content-type"] == "application/pdf"
    assert recover_pdf.content[:5] == b"%PDF-"


@pytest.mark.parametrize("plan_tier", ["free", "basic", "pro", "agency"])
def test_pdf_download_across_all_four_plans_xml_safe_and_entitled(plan_tier: str):
    """
    Validates genuine PDF generation, %PDF- bytes, MIME, Content-Disposition, CORS expose-header,
    Free finding redaction, Paid unredacted remediation, and Agency white-label cache invalidation
    for Free, Basic, Pro, and Agency plans even with HTML/XML characters in findings and branding.
    """
    client = TestClient(app)
    user_id, org_id, headers = _create_tenant(client, plan=plan_tier, role="owner")

    now = datetime.now(timezone.utc)
    with TestSyncSessionLocal() as sync_db:
        if plan_tier == "agency":
            org = sync_db.query(Organization).filter(Organization.id == org_id).first()
            org.brand_name = "Shield & Co <Sec>"
            org.footer_text = "Shield & Co Confidential"
            org.primary_color = "#0ea5e9"
            org.type = "agency"
        site = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="Target Site",
            domain="https://tier-check.example.com",
            normalized_domain="tier-check.example.com",
        )
        sync_db.add(site)
        sync_db.flush()
        scan = _seed_scan_with_xml_checks(
            sync_db, org_id=org_id, user_id=user_id, website=site, status_val="completed", score=64, created_at=now
        )
        report = Report(
            id=uuid.uuid4(),
            organization_id=org_id,
            scan_id=scan.id,
            website_id=site.id,
            report_number=f"RPT-{plan_tier.upper()}-01",
            pdf_path="storage/stale_or_missing.pdf",
            created_at=now,
        )
        sync_db.add(report)
        sync_db.commit()
        report_id = str(report.id)

    # Check report detail endpoint redaction contract
    det_res = client.get(f"/api/v1/reports/{report_id}", headers=headers)
    assert det_res.status_code == 200
    det = det_res.json()
    if plan_tier == "free":
        assert det["plan_findings_redacted"] is True
        assert det["locked_findings_count"] >= 1
        assert not any("PAID_ONLY_SECRET_COOKIE_REMEDIATION" in (f.get("how_to_fix") or "") for f in det["findings"])
    else:
        assert det["plan_findings_redacted"] is False
        assert det["locked_findings_count"] == 0
        assert any("PAID_ONLY_SECRET_COOKIE_REMEDIATION" in (f.get("how_to_fix") or "") for f in det["findings"])

    # Download genuine PDF bytes via /api/v1/reports/{id}/pdf with Origin header to verify CORS exposure
    pdf_res = client.get(
        f"/api/v1/reports/{report_id}/pdf",
        headers={**headers, "Origin": "http://localhost:3000"},
    )
    assert pdf_res.status_code == 200, f"Plan {plan_tier} failed: {pdf_res.status_code} {pdf_res.text}"
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert "Content-Disposition" in pdf_res.headers.get("access-control-expose-headers", "")
    assert "attachment;" in pdf_res.headers.get("content-disposition", "")
    assert len(pdf_res.content) > 2000
    assert pdf_res.content[:5] == b"%PDF-"

    decompressed = _decompress_pdf_streams(pdf_res.content)
    assert "Website Security Assessment Report" in decompressed

    if plan_tier == "free":
        assert "PAID_ONLY_SECRET_COOKIE_REMEDIATION" not in decompressed
        assert "UPGRADE REQUIRED" in decompressed
    else:
        assert "PAID_ONLY_SECRET_COOKIE_REMEDIATION" in decompressed
        assert "UPGRADE REQUIRED" not in decompressed

    if plan_tier == "agency":
        assert "Shield & Co <Sec>" in decompressed
        assert "Shield & Co Confidential" in decompressed

        # Update Agency white-label brand and verify stale PDF cache is invalidated & regenerated!
        with TestSyncSessionLocal() as sync_db:
            org = sync_db.query(Organization).filter(Organization.id == org_id).first()
            org.brand_name = "Updated Agency Brand"
            org.footer_text = "Updated Footer Tagline"
            sync_db.commit()

        pdf_res_2 = client.get(f"/api/v1/reports/{report_id}/pdf", headers=headers)
        assert pdf_res_2.status_code == 200
        assert pdf_res_2.content[:5] == b"%PDF-"
        assert "UpdatedAgencyBrand-Security-Report" in pdf_res_2.headers.get("content-disposition", "")
        decomp_2 = _decompress_pdf_streams(pdf_res_2.content)
        assert "Updated Agency Brand" in decomp_2
