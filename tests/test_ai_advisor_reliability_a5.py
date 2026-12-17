"""
SiteSecura - Phase AI-A5: Production Reliability, Concurrency Safety,
Provider Resilience, Fallback Controls & Telemetry Isolation Tests.

Uses mocked providers, in-process fake shared Redis, and real FastAPI ASGITransport
concurrency tests. Does not call real external Groq/Gemini APIs or production Redis.
"""
import asyncio
import json
import logging
import os
import sys
import time
import uuid
import warnings
from typing import Any, Dict, Optional
from unittest.mock import AsyncMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.core.config import Settings, parse_bool_flag, settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db, get_sync_db
from app.models.ai import AIGeneration
from app.models.billing import Subscription, UsageRecord
from app.models.scan import Scan, ScanCheck
from app.models.website import Website
from app.services.ai.base import (
    AIPermanentClientException,
    AIProvider,
    AIRateLimitException,
    AIResponse,
    AITimeoutException,
    AIUnavailableException,
)
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.groq_provider import GroqProvider
from app.services.ai.orchestrator import AIOrchestrator, orchestrator
from app.services.ai.resilience import (
    AICooldownManager,
    AIDistributedLockManager,
    build_generation_lock_key,
    compute_retry_delay,
)

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_ai_advisor_a5.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False, "timeout": 15},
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
    connect_args={"check_same_thread": False, "timeout": 15},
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


class FakeSharedRedis:
    """In-memory deterministic shared Redis substitute supporting SET NX EX, INCR, EXPIRE, GET, DELETE, and Lua EVAL."""

    def __init__(self, clock_fn=time.monotonic):
        self._store: Dict[str, tuple[str, Optional[float]]] = {}
        self._clock = clock_fn

    def _purge_expired(self, key: str) -> None:
        item = self._store.get(key)
        if item and item[1] is not None and self._clock() >= item[1]:
            self._store.pop(key, None)

    async def set(self, key: str, value: str, nx: bool = False, ex: Optional[int] = None) -> bool:
        self._purge_expired(key)
        if nx and key in self._store:
            return False
        exp = (self._clock() + float(ex)) if ex is not None else None
        self._store[key] = (str(value), exp)
        return True

    async def get(self, key: str) -> Optional[str]:
        self._purge_expired(key)
        item = self._store.get(key)
        return item[0] if item else None

    async def incr(self, key: str) -> int:
        self._purge_expired(key)
        cur = self._store.get(key)
        val = int(cur[0]) + 1 if cur else 1
        exp = cur[1] if cur else None
        self._store[key] = (str(val), exp)
        return val

    async def expire(self, key: str, ttl: int) -> bool:
        self._purge_expired(key)
        cur = self._store.get(key)
        if not cur:
            return False
        self._store[key] = (cur[0], self._clock() + float(ttl))
        return True

    async def delete(self, *keys: str) -> int:
        removed = 0
        for k in keys:
            if k in self._store:
                self._store.pop(k, None)
                removed += 1
        return removed

    async def eval(self, script: str, numkeys: int, *args: str) -> int:
        # Owner-safe Lua check-and-delete emulation
        key = args[0]
        expected_token = args[1]
        self._purge_expired(key)
        cur = self._store.get(key)
        if cur and cur[0] == expected_token:
            self._store.pop(key, None)
            return 1
        return 0


class FailingRedis:
    """Simulates a hard Redis network outage."""

    async def set(self, *args, **kwargs):
        raise ConnectionError("redis://user:secretpass@redis.internal:6379/0 refused connection")

    async def get(self, *args, **kwargs):
        raise ConnectionError("redis connection refused")

    async def incr(self, *args, **kwargs):
        raise ConnectionError("redis connection refused")

    async def delete(self, *args, **kwargs):
        raise ConnectionError("redis connection refused")

    async def eval(self, *args, **kwargs):
        raise ConnectionError("redis connection refused")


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
    orig_async_session_local = session_module.AsyncSessionLocal
    session_module.AsyncSessionLocal = TestAsyncSessionLocal
    orig_providers = dict(orchestrator.providers)

    yield

    orchestrator.providers = orig_providers
    orchestrator.telemetry_sink = None
    orchestrator.jitter_fn = None
    session_module.AsyncSessionLocal = orig_async_session_local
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
    orchestrator.dedup_locks.clear_local()
    orchestrator.jitter_fn = None
    orchestrator.telemetry_sink = None


class ScriptedProvider(AIProvider):
    """Deterministic scripted provider supporting delayed responses and exception sequences."""

    def __init__(self, name: str, script_fn, model: str = "mock-a5"):
        super().__init__(name=name, model=model, api_key="mock-key")
        self.script_fn = script_fn
        self.call_count = 0

    async def generate(
        self,
        prompt: str,
        system_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 2000,
        response_format_json: bool = True,
    ) -> AIResponse:
        self.call_count += 1
        res = self.script_fn(self.call_count)
        if asyncio.iscoroutine(res):
            res = await res
        if isinstance(res, Exception):
            raise res
        if isinstance(res, dict):
            res = json.dumps(res)
        return AIResponse(
            content=res,
            structured_data=None,
            provider_used=self.name,
            model_used=self.model,
            latency_ms=10,
        )

    async def health_check(self) -> bool:
        return True


def _create_pro_tenant_sync():
    with TestClient(app) as client:
        uid = f"u_a5_{uuid.uuid4().hex[:6]}"
        auth = f"Bearer dev-token-{uid}-free"
        me = client.get("/api/v1/auth/me", headers={"Authorization": auth}).json()
        org_id = uuid.UUID(me["organization"]["id"])
    with TestSyncSessionLocal() as db:
        sub = db.execute(select(Subscription).where(Subscription.organization_id == org_id)).scalar_one()
        sub.plan = "pro"
        sub.status = "active"
        site = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="A5 Site",
            domain="https://a5.example.test",
            normalized_domain="a5.example.test",
        )
        db.add(site)
        db.flush()
        scan = Scan(
            id=uuid.uuid4(),
            website_id=site.id,
            organization_id=org_id,
            domain="https://a5.example.test",
            normalized_domain="a5.example.test",
            scan_type="manual",
            status="completed",
            score=72,
            risk_level="Medium Risk",
            score_breakdown={"headers": -10},
            passed_checks_count=1,
            total_checks_count=2,
        )
        db.add(scan)
        db.flush()
        check = ScanCheck(
            id=uuid.uuid4(),
            scan_id=scan.id,
            check_type="security_headers",
            name="Missing CSP",
            title="Missing Content-Security-Policy",
            status="fail",
            severity="high",
            confidence=0.95,
            summary="CSP header absent.",
            evidence="No CSP header returned.",
            why_it_matters="Mitigates XSS.",
            how_to_fix="Configure Content-Security-Policy header.",
        )
        db.add(check)
        db.commit()
        return auth, org_id, scan.id, check.id


# ---------------------------------------------------------------------------
# 10.1 Distributed Deduplication & Concurrency Safety
# ---------------------------------------------------------------------------


def test_lock_key_isolation_and_secret_safety():
    org_a = uuid.uuid4()
    org_b = uuid.uuid4()
    scan_1 = uuid.uuid4()
    scan_2 = uuid.uuid4()
    site_1 = uuid.uuid4()
    chk_1 = uuid.uuid4()

    k1 = build_generation_lock_key(
        organization_id=org_a, scan_id=scan_1, website_id=site_1, feature_type="fix_guide_nginx__developer", finding_id=chk_1, prompt_version="v1"
    )
    k_diff_user = build_generation_lock_key(
        organization_id=org_b, scan_id=scan_1, website_id=site_1, feature_type="fix_guide_nginx__developer", finding_id=chk_1, prompt_version="v1"
    )
    k_diff_scan = build_generation_lock_key(
        organization_id=org_a, scan_id=scan_2, website_id=site_1, feature_type="fix_guide_nginx__developer", finding_id=chk_1, prompt_version="v1"
    )
    k_diff_role = build_generation_lock_key(
        organization_id=org_a, scan_id=scan_1, website_id=site_1, feature_type="fix_guide_nginx__owner", finding_id=chk_1, prompt_version="v1"
    )
    k_diff_env = build_generation_lock_key(
        organization_id=org_a, scan_id=scan_1, website_id=site_1, feature_type="fix_guide_apache__developer", finding_id=chk_1, prompt_version="v1"
    )

    assert len({k1, k_diff_user, k_diff_scan, k_diff_role, k_diff_env}) == 5
    assert k1.startswith("sitesecura:ai:lock:")
    assert str(org_a) not in k1
    assert "developer" not in k1


@pytest.mark.asyncio
async def test_lock_lifecycle_owner_safe_release_expiry_and_redis_fallback():
    fake_now = [100.0]
    shared_redis = FakeSharedRedis(clock_fn=lambda: fake_now[0])

    async def get_shared():
        return shared_redis

    mgr = AIDistributedLockManager(redis_getter=get_shared)
    lock_key = "sitesecura:ai:lock:unit1"

    lease1 = await mgr.try_acquire(lock_key, ttl_seconds=5)
    assert lease1.acquired is True and lease1.distributed is True

    # Contention rejected while held
    lease2 = await mgr.try_acquire(lock_key, ttl_seconds=5)
    assert lease2.acquired is False

    # Simulate expiry of lease1; lease3 acquires with a new owner token
    fake_now[0] = 106.0
    lease3 = await mgr.try_acquire(lock_key, ttl_seconds=5)
    assert lease3.acquired is True
    assert lease3.token != lease1.token

    # Stale owner lease1 CANNOT delete lease3's lock
    await lease1.release()
    assert await shared_redis.get(lock_key) == lease3.token

    # True owner lease3 releases cleanly
    await lease3.release()
    assert await shared_redis.get(lock_key) is None

    # Redis outage degrades cleanly to bounded local locks
    async def fail_redis():
        return FailingRedis()

    outage_mgr = AIDistributedLockManager(redis_getter=fail_redis)
    local_lease1 = await outage_mgr.try_acquire("sitesecura:ai:lock:local1", ttl_seconds=10)
    local_lease2 = await outage_mgr.try_acquire("sitesecura:ai:lock:local1", ttl_seconds=10)
    assert local_lease1.acquired is True and local_lease1.distributed is False
    assert local_lease2.acquired is False
    await local_lease1.release()
    local_lease3 = await outage_mgr.try_acquire("sitesecura:ai:lock:local1", ttl_seconds=10)
    assert local_lease3.acquired is True
    await local_lease3.release()


@pytest.mark.asyncio
async def test_concurrent_requests_deduplicated_single_provider_call_and_single_quota():
    auth, org_id, scan_id, check_id = _create_pro_tenant_sync()
    shared_redis = FakeSharedRedis()

    async def get_shared():
        return shared_redis

    provider_started = asyncio.Event()
    allow_provider_finish = asyncio.Event()

    async def delayed_valid(_n):
        provider_started.set()
        await allow_provider_finish.wait()
        return {"summary": "CSP absent", "what_we_found": "No CSP header present", "confidence": "high"}

    leader_provider = ScriptedProvider("groq1", delayed_valid)
    orig_locks = orchestrator.dedup_locks
    orchestrator.dedup_locks = AIDistributedLockManager(redis_getter=get_shared)
    orchestrator.providers = {"groq1": leader_provider}

    try:
        with patch("app.core.rate_limit.get_redis_client", side_effect=get_shared), \
             patch("app.api.v1.ai.settings.AI_DEDUP_POLL_INTERVAL_SECONDS", 0.03), \
             patch("app.api.v1.ai.settings.AI_DEDUP_WAIT_TIMEOUT_SECONDS", 5.0):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                payload = {"scan_id": str(scan_id), "check_id": str(check_id), "mode": "standard"}
                headers = {"Authorization": auth}

                t1 = asyncio.create_task(ac.post("/api/v1/ai/explain-finding", json=payload, headers=headers))
                await provider_started.wait()
                # Launch 3 simultaneous contending requests while leader holds distributed lock
                t2 = asyncio.create_task(ac.post("/api/v1/ai/explain-finding", json=payload, headers=headers))
                t3 = asyncio.create_task(ac.post("/api/v1/ai/explain-finding", json=payload, headers=headers))
                t4 = asyncio.create_task(ac.post("/api/v1/ai/explain-finding", json=payload, headers=headers))
                await asyncio.sleep(0.08)
                allow_provider_finish.set()

                responses = await asyncio.gather(t1, t2, t3, t4)

            assert all(r.status_code == 200 for r in responses), [r.text for r in responses]
            assert leader_provider.call_count == 1
            cached_flags = [r.json()["cached"] for r in responses]
            assert cached_flags.count(False) == 1
            assert cached_flags.count(True) == 3

            with TestSyncSessionLocal() as db:
                usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one()
                assert usage.ai_requests_count == 1
    finally:
        orchestrator.dedup_locks = orig_locks


@pytest.mark.asyncio
async def test_concurrent_leader_failure_recovers_waiter_and_wait_timeout_returns_503():
    auth, org_id, scan_id, check_id = _create_pro_tenant_sync()
    shared_redis = FakeSharedRedis()

    async def get_shared():
        return shared_redis

    first_started = asyncio.Event()
    allow_first_fail = asyncio.Event()

    async def fail_then_succeed(n):
        if n == 1:
            first_started.set()
            await allow_first_fail.wait()
            raise AIUnavailableException("Temporary glitch", provider="groq1")
        return {"summary": "Recovered", "what_we_found": "No CSP header present"}

    # AI_MAX_RETRIES=0 so failure 1 completes cleanly and releases lock to waiter
    prov = ScriptedProvider("groq1", fail_then_succeed)
    orig_locks = orchestrator.dedup_locks
    orchestrator.dedup_locks = AIDistributedLockManager(redis_getter=get_shared)
    orchestrator.providers = {"groq1": prov}

    try:
        with patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 0), \
             patch("app.api.v1.ai.settings.AI_DEDUP_POLL_INTERVAL_SECONDS", 0.03), \
             patch("app.api.v1.ai.settings.AI_DEDUP_WAIT_TIMEOUT_SECONDS", 2.0):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                payload = {"scan_id": str(scan_id), "check_id": str(check_id)}
                headers = {"Authorization": auth}
                t1 = asyncio.create_task(ac.post("/api/v1/ai/explain-finding", json=payload, headers=headers))
                await first_started.wait()
                t2 = asyncio.create_task(ac.post("/api/v1/ai/explain-finding", json=payload, headers=headers))
                await asyncio.sleep(0.06)
                allow_first_fail.set()
                r1, r2 = await asyncio.gather(t1, t2)

            assert r1.status_code == 503
            assert r2.status_code == 200
            assert r2.json()["structured_data"]["summary"] == "Recovered"
            assert prov.call_count == 2

            # Now test bounded wait timeout when lock is held continuously by another worker
            lock_key = build_generation_lock_key(
                organization_id=org_id,
                scan_id=scan_id,
                website_id=None,
                feature_type="security_summary",
                finding_id=None,
                prompt_version="v1",
            )
            # Match website_id of the scan in DB
            with TestSyncSessionLocal() as db:
                scan_row = db.get(Scan, scan_id)
                lock_key = build_generation_lock_key(
                    organization_id=org_id,
                    scan_id=scan_id,
                    website_id=scan_row.website_id,
                    feature_type="security_summary",
                    finding_id=None,
                    prompt_version="v1",
                )
            await shared_redis.set(lock_key, "other-worker-token", nx=True, ex=60)
            prov.call_count = 0
            with patch("app.api.v1.ai.settings.AI_DEDUP_WAIT_TIMEOUT_SECONDS", 0.08), \
                 patch("app.api.v1.ai.settings.AI_DEDUP_POLL_INTERVAL_SECONDS", 0.02):
                async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
                    r_wait = await ac.post("/api/v1/ai/security-summary", json={"scan_id": str(scan_id)}, headers=headers)
            assert r_wait.status_code == 503
            assert r_wait.json()["detail"]["error"]["code"] == "AI_GENERATION_IN_PROGRESS"
            assert r_wait.headers.get("Retry-After") == "3"
            assert prov.call_count == 0
    finally:
        orchestrator.dedup_locks = orig_locks


# ---------------------------------------------------------------------------
# 10.2 Shared Redis Cooldowns & Failure Classification
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_shared_cooldown_across_instances_expiry_and_secret_safety():
    fake_wall = [1000.0]
    shared_redis = FakeSharedRedis(clock_fn=lambda: fake_wall[0])

    async def get_shared():
        return shared_redis

    p1_a = ScriptedProvider("groq1", lambda _n: AIRateLimitException("Rate limit Bearer gsk_SecretShouldNotStore", provider="groq1", status_code=429, retry_after_seconds=5.0))
    p2_a = ScriptedProvider("groq2", lambda _n: {"summary": "Fallback ok", "what_we_found": "Missing CSP"})

    orch_a = AIOrchestrator(
        custom_providers={"groq1": p1_a, "groq2": p2_a},
        cooldown_manager=AICooldownManager(redis_getter=get_shared),
    )

    p1_b = ScriptedProvider("groq1", lambda _n: {"summary": "Primary recovered", "what_we_found": "Missing CSP"})
    p2_b = ScriptedProvider("groq2", lambda _n: {"summary": "Shared cooldown routed here", "what_we_found": "Missing CSP"})
    orch_b = AIOrchestrator(
        custom_providers={"groq1": p1_b, "groq2": p2_b},
        cooldown_manager=AICooldownManager(redis_getter=get_shared),
    )

    with patch("app.services.ai.resilience.time.time", side_effect=lambda: fake_wall[0]), \
         patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2"), \
         patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 0):
        # Instance A hits 429 on groq1 -> falls back to groq2 and sets shared Redis cooldown
        res_a = await orch_a.generate_with_fallback(prompt="test", feature_type="explain_standard")
        assert res_a.provider_used == "groq2"
        assert p1_a.call_count == 1

        # Verify zero secrets persisted inside Redis cooldown value
        raw_cd = await shared_redis.get("sitesecura:ai:cooldown:groq1")
        assert raw_cd is not None
        assert "gsk_SecretShouldNotStore" not in raw_cd
        parsed_cd = json.loads(raw_cd)
        assert parsed_cd["provider"] == "groq1" and parsed_cd["category"] == "rate_limit"

        # Instance B sees shared cooldown immediately and skips groq1
        res_b = await orch_b.generate_with_fallback(prompt="test", feature_type="explain_standard")
        assert res_b.provider_used == "groq2"
        assert p1_b.call_count == 0

        # Advance time past 60s cooldown -> groq1 becomes eligible again on Instance B
        fake_wall[0] += 65.0
        res_b_after = await orch_b.generate_with_fallback(prompt="test", feature_type="explain_standard")
        assert res_b_after.provider_used == "groq1"
        assert p1_b.call_count == 1


@pytest.mark.asyncio
async def test_cooldown_thresholds_permanent_400_exclusion_and_redis_outage():
    shared_redis = FakeSharedRedis()

    async def get_shared():
        return shared_redis

    cd = AICooldownManager(redis_getter=get_shared)

    # Bad request (400) must NEVER cooldown provider
    applied_400, _, cat_400 = await cd.record_failure(
        "groq1",
        AIPermanentClientException("Bad request", provider="groq1", status_code=400, error_category="invalid_request"),
    )
    assert applied_400 is False and cat_400 == "invalid_request"
    assert await cd.get_cooldown_remaining("groq1") == 0.0

    # Single 5xx must not disable provider immediately when threshold == 2; second 5xx triggers cooldown
    with patch("app.services.ai.resilience.settings.AI_COOLDOWN_FAILURE_THRESHOLD", 2):
        applied_500_1, _, _ = await cd.record_failure("groq1", AIUnavailableException("500", provider="groq1", status_code=500))
        assert applied_500_1 is False
        applied_500_2, dur_500, _ = await cd.record_failure("groq1", AIUnavailableException("500", provider="groq1", status_code=500))
        assert applied_500_2 is True and dur_500 > 0

    # Redis outage on cooldown manager falls back cleanly without raising
    async def fail_redis():
        return FailingRedis()

    outage_cd = AICooldownManager(redis_getter=fail_redis)
    applied_local, _, _ = await outage_cd.record_failure("groq1", AIRateLimitException("429", provider="groq1"))
    assert applied_local is True
    assert await outage_cd.get_cooldown_remaining("groq1") > 0.0


# ---------------------------------------------------------------------------
# 10.3 Retry Strategy, Error Classification, Backoff, Jitter & Deadlines
# ---------------------------------------------------------------------------


def test_backoff_bounds_jitter_and_deadline_budget():
    with patch("app.services.ai.resilience.settings.AI_RETRY_BACKOFF_BASE_SECONDS", 0.5), \
         patch("app.services.ai.resilience.settings.AI_RETRY_BACKOFF_MAX_SECONDS", 2.0), \
         patch("app.services.ai.resilience.settings.AI_RETRY_AFTER_MAX_SECONDS", 3.0):
        d1 = compute_retry_delay(1, jitter_fn=lambda _d: 0.1)
        d2 = compute_retry_delay(2, jitter_fn=lambda _d: 0.1)
        d4 = compute_retry_delay(4, jitter_fn=lambda _d: 0.0)
        d_ra = compute_retry_delay(1, retry_after=99.0, jitter_fn=lambda _d: 0.0)
        d_budget_expired = compute_retry_delay(1, remaining_budget=0.04)

        assert d1 == pytest.approx(0.6)
        assert d2 == pytest.approx(1.1)
        assert d4 == pytest.approx(2.0)  # Capped at AI_RETRY_BACKOFF_MAX_SECONDS
        assert d_ra == pytest.approx(3.0)  # Capped at AI_RETRY_AFTER_MAX_SECONDS
        assert d_budget_expired is None


@pytest.mark.asyncio
async def test_http_retry_vs_non_retryable_classification():
    # Permanent 400, 401, 403, 404 do NOT retry on same provider
    for code in (400, 401, 403, 404):
        iso_redis = FakeSharedRedis()

        async def get_iso():
            return iso_redis

        mock_http = AsyncMock()
        mock_http.is_closed = False
        mock_http.post.return_value = httpx.Response(code, text=f"HTTP {code} permanent")
        g = GroqProvider(name="groq1", model="llama", api_key="gsk_test", http_client=mock_http)
        orch = AIOrchestrator(custom_providers={"groq1": g}, cooldown_manager=AICooldownManager(redis_getter=get_iso))
        with patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 2), \
             patch("app.services.ai.orchestrator.settings.AI_ENABLE_FALLBACK", False):
            with pytest.raises(Exception):
                await orch.generate_with_fallback(prompt="test", feature_type="explain_standard")
        assert mock_http.post.call_count == 1, f"HTTP {code} should not retry on primary provider"

    # Transient ConnectError, TimeoutException, 429 Retry-After, 503 DO retry cleanly and succeed
    sleep_calls = []

    async def fake_sleep(sec):
        sleep_calls.append(sec)

    attempts = [0]

    async def transient_429_then_ok(url, json=None, headers=None):
        attempts[0] += 1
        if attempts[0] == 1:
            return httpx.Response(429, text="slow down", headers={"Retry-After": "2"})
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": '{"summary":"Recovered","what_we_found":"CSP ok"}'}}]},
        )

    iso_429_redis = FakeSharedRedis()

    async def get_429_redis():
        return iso_429_redis

    mock_http_429 = AsyncMock()
    mock_http_429.is_closed = False
    mock_http_429.post.side_effect = transient_429_then_ok
    groq_retry = GroqProvider(name="groq1", model="llama", api_key="gsk_test", http_client=mock_http_429)
    orch_retry = AIOrchestrator(custom_providers={"groq1": groq_retry}, cooldown_manager=AICooldownManager(redis_getter=get_429_redis))
    orch_retry.jitter_fn = lambda _d: 0.0

    with patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 2), \
         patch("app.services.ai.orchestrator.settings.AI_RETRY_AFTER_MAX_SECONDS", 5.0), \
         patch("app.services.ai.orchestrator.asyncio.sleep", side_effect=fake_sleep):
        res = await orch_retry.generate_with_fallback(prompt="test", feature_type="explain_standard")
    assert res.structured_data["summary"] == "Recovered"
    assert attempts[0] == 2
    assert sleep_calls == [pytest.approx(2.0)]

    # ConnectError and TimeoutException retry within AI_MAX_RETRIES
    attempts_net = [0]

    async def connect_timeout_then_ok(url, json=None, headers=None):
        attempts_net[0] += 1
        if attempts_net[0] == 1:
            raise httpx.ConnectError("DNS temporary failure")
        if attempts_net[0] == 2:
            raise httpx.ReadTimeout("Timed out")
        return httpx.Response(
            200,
            json={"candidates": [{"content": {"parts": [{"text": '{"summary":"Gem ok","what_we_found":"DMARC"}'}]}}]},
        )

    mock_gem = AsyncMock()
    mock_gem.is_closed = False
    mock_gem.post.side_effect = connect_timeout_then_ok
    gem = GeminiProvider(name="gemini", model="gemini-3.6-flash", api_key="AIza_test", http_client=mock_gem)
    orch_gem = AIOrchestrator(custom_providers={"gemini": gem}, cooldown_manager=AICooldownManager())
    orch_gem.jitter_fn = lambda _d: 0.0

    with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "gemini"), \
         patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 2), \
         patch("app.services.ai.orchestrator.asyncio.sleep", side_effect=fake_sleep):
        res_g = await orch_gem.generate_with_fallback(prompt="test", feature_type="explain_standard")
    assert res_g.provider_used == "gemini"
    assert attempts_net[0] == 3


# ---------------------------------------------------------------------------
# 10.4 Pooled HTTP Client Lifecycle & Closure
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_http_client_pooling_limits_mock_injection_and_shutdown():
    created_clients = []
    real_async_client = httpx.AsyncClient

    def tracking_factory(*args, **kwargs):
        c = real_async_client(*args, **kwargs)
        created_clients.append(c)
        return c

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        with patch("app.services.ai.groq_provider.httpx.AsyncClient", side_effect=tracking_factory):
            prov = GroqProvider(name="groq1", model="llama", api_key="gsk_pool", timeout_seconds=12.0)
            c1 = prov._http.get_client()
            c2 = prov._http.get_client()
            assert c1 is c2
            assert len(created_clients) == 1
            assert c1.timeout.connect == pytest.approx(5.0)
            assert c1.timeout.read == pytest.approx(12.0)
            await prov.aclose()
            assert c1.is_closed is True

    res_warnings = [w for w in caught if issubclass(w.category, ResourceWarning)]
    assert len(res_warnings) == 0


def test_fastapi_lifespan_closes_orchestrator_http_pools():
    prov = GroqProvider(name="groq1", model="llama", api_key="gsk_pool")
    orig_providers = dict(orchestrator.providers)
    orchestrator.providers = {"groq1": prov}
    try:
        with TestClient(app):
            client = prov._http.get_client()
            assert client.is_closed is False
        # Exited TestClient lifespan -> closed cleanly
        assert client.is_closed is True
    finally:
        orchestrator.providers = orig_providers


# ---------------------------------------------------------------------------
# 10.5 AI_ENABLE_FALLBACK Enforcement & Validation Interactions
# ---------------------------------------------------------------------------


def test_enable_fallback_boolean_parsing_and_enforcement():
    assert parse_bool_flag("false") is False
    assert parse_bool_flag("FALSE") is False
    assert parse_bool_flag("0") is False
    assert parse_bool_flag("true") is True

    with patch.dict(os.environ, {"AI_ENABLE_FALLBACK": "false"}, clear=False):
        s = Settings(_env_file=None)
        assert s.AI_ENABLE_FALLBACK is False

    auth, org_id, scan_id, check_id = _create_pro_tenant_sync()
    p1 = ScriptedProvider("groq1", lambda _n: AIUnavailableException("Down", provider="groq1", status_code=503))
    p2 = ScriptedProvider("groq2", lambda _n: {"summary": "Backup", "what_we_found": "Should not run"})
    p3 = ScriptedProvider("gemini", lambda _n: {"summary": "Backup2", "what_we_found": "Should not run"})
    orchestrator.providers = {"groq1": p1, "groq2": p2, "gemini": p3}

    with TestClient(app) as client:
        with patch("app.services.ai.orchestrator.settings.AI_ENABLE_FALLBACK", "false"), \
             patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 0):
            res = client.post(
                "/api/v1/ai/explain-finding",
                headers={"Authorization": auth},
                json={"scan_id": str(scan_id), "check_id": str(check_id)},
            )
        assert res.status_code == 503
        assert p1.call_count == 1
        assert p2.call_count == 0
        assert p3.call_count == 0

        # Quota must remain unconsumed / refunded
        with TestSyncSessionLocal() as db:
            usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one_or_none()
            assert (usage.ai_requests_count if usage else 0) == 0


# ---------------------------------------------------------------------------
# 10.6 Decoupled, Sanitized Failure Telemetry
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_telemetry_sanitized_isolated_non_blocking_and_cancellation_safe(caplog):
    caplog.set_level(logging.WARNING)
    captured_telemetry = []

    async def failing_then_hanging_sink(payload):
        captured_telemetry.append(payload)
        raise RuntimeError("Telemetry backend offline")

    p1 = ScriptedProvider(
        "groq1",
        lambda _n: AIPermanentClientException(
            "Auth failed with Bearer gsk_Secret999 and https://u:pass@api.groq.com/v1?key=AIzaSecret111",
            provider="groq1",
            status_code=401,
            error_category="auth_error",
        ),
    )
    p2 = ScriptedProvider("groq2", lambda _n: {"summary": "Fallback ok", "what_we_found": "Missing CSP"})

    iso_tel_redis = FakeSharedRedis()

    async def get_tel_redis():
        return iso_tel_redis

    orch = AIOrchestrator(custom_providers={"groq1": p1, "groq2": p2}, cooldown_manager=AICooldownManager(redis_getter=get_tel_redis))
    orch.telemetry_sink = failing_then_hanging_sink

    with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2"):
        res = await orch.generate_with_fallback(
            prompt="SENSITIVE PROMPT TEXT",
            feature_type="explain_standard",
            request_id="req_test_trace_123",
        )
    assert res.provider_used == "groq2"
    assert res.fallback_used is True
    assert len(captured_telemetry) == 1
    ev = captured_telemetry[0]
    assert ev["provider"] == "groq1"
    assert ev["error_category"] == "auth_error"
    assert ev["status_code"] == 401
    assert ev["retry_count"] == 0
    assert ev["cooldown_applied"] is True
    assert ev["request_id"] == "req_test_trace_123"
    log_text = "\n".join(r.message for r in caplog.records)
    assert "gsk_Secret999" not in log_text
    assert "AIzaSecret111" not in log_text
    assert "SENSITIVE PROMPT TEXT" not in log_text

    # Slow telemetry sink cannot block API indefinitely (isolated by timeout)
    async def slow_sink(_payload):
        await asyncio.sleep(5.0)

    orch.telemetry_sink = slow_sink
    await orch.cooldowns.clear_provider("groq1")
    with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2"), \
         patch("app.services.ai.resilience.asyncio.wait_for", wraps=asyncio.wait_for) as mock_wait:
        t0 = time.monotonic()
        res_fast = await orch.generate_with_fallback(prompt="test", feature_type="explain_standard")
        elapsed = time.monotonic() - t0
    assert res_fast.provider_used == "groq2"
    assert elapsed < 3.5
    assert mock_wait.called

    # CancelledError must NEVER be swallowed by orchestrator
    async def cancelling_sink(_payload):
        raise asyncio.CancelledError()

    orch.telemetry_sink = cancelling_sink
    await orch.cooldowns.clear_provider("groq1")
    with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2"):
        with pytest.raises(asyncio.CancelledError):
            await orch.generate_with_fallback(prompt="test", feature_type="explain_standard")


@pytest.mark.asyncio
async def test_real_local_redis_lua_lock_and_cooldown_roundtrip():
    """Verifies real Redis SET NX EX, Lua owner-safe lock release, and shared TTL cooldowns on isolated DB 15."""
    import redis.asyncio as aioredis

    r = aioredis.from_url("redis://localhost:6379/15", decode_responses=True, socket_connect_timeout=1)
    try:
        await r.ping()
    except Exception as exc:
        await r.aclose()
        pytest.skip(f"Local test Redis DB 15 unavailable: {exc}")

    test_lock_key = f"sitesecura:ai:lock:test_a5_{uuid.uuid4().hex}"
    test_prov = f"test_prov_{uuid.uuid4().hex[:8]}"

    async def get_real():
        return r

    try:
        locks = AIDistributedLockManager(redis_getter=get_real)
        lease_a = await locks.try_acquire(test_lock_key, ttl_seconds=10)
        lease_b = await locks.try_acquire(test_lock_key, ttl_seconds=10)
        assert lease_a.acquired is True and lease_a.distributed is True
        assert lease_b.acquired is False

        # Wrong token cannot release lease_a's Redis key via Lua script
        wrong_released = await locks.release(lock_key=test_lock_key, token="wrong-token", distributed=True)
        assert wrong_released is False
        assert await r.get(test_lock_key) == lease_a.token

        # Owner token releases cleanly
        await lease_a.release()
        assert await r.get(test_lock_key) is None

        # Cooldown manager shares TTL state between two separate instances
        cd1 = AICooldownManager(redis_getter=get_real)
        cd2 = AICooldownManager(redis_getter=get_real)
        applied, _, _ = await cd1.record_failure(test_prov, AIRateLimitException("429", provider=test_prov))
        assert applied is True
        assert await cd2.get_cooldown_remaining(test_prov) > 0.0
    finally:
        await r.delete(test_lock_key, f"sitesecura:ai:cooldown:{test_prov}", f"sitesecura:ai:failcount:{test_prov}")
        await r.aclose()


@pytest.mark.asyncio
async def test_fallback_success_is_cached_across_subsequent_and_concurrent_requests():
    """Regression A8: fallback_success rows must satisfy get_cached_generation so fallback responses do not re-bill quota or re-call providers."""
    auth, org_id, scan_id, check_id = _create_pro_tenant_sync()

    p1 = ScriptedProvider("groq1", lambda _n: AIUnavailableException("Down", provider="groq1", status_code=503))

    async def slow_fallback(_n):
        await asyncio.sleep(0.25)
        return {"summary": "Fallback cached ok", "what_we_found": "Missing CSP"}

    p2 = ScriptedProvider("groq2", slow_fallback)
    p3 = ScriptedProvider("gemini", slow_fallback)

    shared_redis = FakeSharedRedis()

    async def get_shared():
        return shared_redis

    orchestrator.providers = {"groq1": p1, "groq2": p2, "gemini": p3}
    orig_locks = orchestrator.dedup_locks
    orig_cd = orchestrator.cooldowns
    orchestrator.dedup_locks = AIDistributedLockManager(redis_getter=get_shared)
    orchestrator.cooldowns = AICooldownManager(redis_getter=get_shared)

    try:
        transport = httpx.ASGITransport(app=app)
        with patch("app.services.ai.orchestrator.settings.AI_PROVIDER_ORDER", "groq1,groq2,gemini"), \
             patch("app.services.ai.orchestrator.settings.AI_MAX_RETRIES", 0):
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                r1, r2 = await asyncio.gather(
                    client.post(
                        "/api/v1/ai/explain-finding",
                        headers={"Authorization": auth},
                        json={"scan_id": str(scan_id), "check_id": str(check_id), "mode": "developer"},
                    ),
                    client.post(
                        "/api/v1/ai/explain-finding",
                        headers={"Authorization": auth},
                        json={"scan_id": str(scan_id), "check_id": str(check_id), "mode": "developer"},
                    ),
                )
                assert r1.status_code == 200 and r2.status_code == 200
                cached_flags = sorted([r1.json()["cached"], r2.json()["cached"]])
                assert cached_flags == [False, True]
                assert p2.call_count == 1

                # Subsequent sequential request also hits fallback_success cache cleanly
                r3 = await client.post(
                    "/api/v1/ai/explain-finding",
                    headers={"Authorization": auth},
                    json={"scan_id": str(scan_id), "check_id": str(check_id), "mode": "developer"},
                )
                assert r3.status_code == 200
                assert r3.json()["cached"] is True
                assert p2.call_count == 1

        with TestSyncSessionLocal() as db:
            usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one()
            assert usage.ai_requests_count == 1
    finally:
        orchestrator.dedup_locks = orig_locks
        orchestrator.cooldowns = orig_cd
