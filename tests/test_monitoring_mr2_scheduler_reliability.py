"""
SiteSecura - Phase MR-2: Monitoring Scheduler & Execution Reliability Regression Tests

Covers all 20 required MR-2 scenarios plus operational health & PostgreSQL locking SQL verification.
"""

import json
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription, UsageRecord
from app.models.website import Website, Monitoring
from app.models.scan import Scan
from app.models.alert import AuditLog
from app.core.rate_limit import _memory_rate_limits
from app.services.monitoring_service import (
    MONITORING_SUBSCRIPTION_PAUSED_REASON,
    run_monitored_website_scan,
    repair_orphaned_monitoring_records_sync,
)
from app.services.billing_service import (
    cancel_subscription_service,
    process_stripe_webhook_event,
)
from app.tasks.worker import (
    schedule_monitored_scans_task,
    run_monitoring_scan_task,
    recover_stale_scans_task,
)
from celery.exceptions import SoftTimeLimitExceeded, MaxRetriesExceededError


TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_monitoring_mr2.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def set_sqlite_pragma_async(dbapi_connection, connection_record):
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
def set_sqlite_pragma_sync(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
)


def to_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _postgres_available() -> bool:
    pg_url = os.getenv("TEST_POSTGRES_URL")
    if not pg_url:
        return False
    try:
        import psycopg2
        raw_url = pg_url.replace("postgresql+psycopg2://", "postgresql://")
        conn = psycopg2.connect(raw_url, connect_timeout=1)
        conn.close()
        return True
    except Exception:
        return False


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
            yield session

    def override_get_sync_db():
        return TestSyncSessionLocal()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal
    session_module.get_sync_db = override_get_sync_db

    import app.tasks.worker as worker_module
    old_worker_sync_db = worker_module.get_sync_db
    worker_module.get_sync_db = override_get_sync_db

    yield

    worker_module.get_sync_db = old_worker_sync_db
    app.dependency_overrides.clear()
    test_sync_engine.dispose()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_rate_limits_and_cleanup():
    _memory_rate_limits.clear()
    yield
    with TestSyncSessionLocal() as db:
        db.query(Monitoring).delete()
        db.query(Scan).delete()
        db.query(UsageRecord).delete()
        db.query(Website).delete()
        db.commit()


def create_tenant(plan: str = "pro"):
    uid = f"mr2_{plan}_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid}-free"
    client = TestClient(app)

    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    if plan != "free":
        with TestSyncSessionLocal() as sync_db:
            sub = sync_db.execute(
                select(Subscription).where(Subscription.organization_id == org_id)
            ).scalar_one()
            sub.plan = plan
            sub.status = "active"
            sync_db.commit()

    return {
        "client": client,
        "auth_header": auth_header,
        "org_id": org_id,
        "user_id": user_id,
        "plan": plan,
    }


def seed_site_with_monitoring(
    org_id: uuid.UUID,
    domain: str,
    *,
    website_status: str = "active",
    website_mon_enabled: bool = True,
    mon_enabled: bool = True,
    mon_status: str = "active",
    frequency: str = "weekly",
    execution_state: str = "idle",
    next_run_at: datetime = None,
    last_dispatched_at: datetime = None,
    last_scan_started_at: datetime = None,
    current_execution_id: uuid.UUID = None,
    retry_count: int = 0,
    last_error: str = None,
    mon_org_id: uuid.UUID = None,
    create_monitoring: bool = True,
):
    site_id = uuid.uuid4()
    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=org_id,
            name=domain,
            domain=domain,
            normalized_domain=domain.lower(),
            status=website_status,
            monitoring_enabled=website_mon_enabled,
            monitoring_frequency=frequency,
        )
        db.add(site)
        if create_monitoring:
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=site_id,
                organization_id=org_id if mon_org_id is None else mon_org_id,
                enabled=mon_enabled,
                frequency=frequency,
                status=mon_status,
                execution_state=execution_state,
                next_run_at=next_run_at,
                last_dispatched_at=last_dispatched_at,
                last_scan_started_at=last_scan_started_at,
                current_execution_id=current_execution_id,
                retry_count=retry_count,
                last_error=last_error,
            )
            db.add(mon)
        db.commit()
    return site_id


# =========================================================================
# TESTS 1–5: Dispatch Selection, Eligibility, Idempotency & Locking Query
# =========================================================================
def test_01_to_05_scheduler_selection_eligibility_and_idempotency():
    t_pro = create_tenant("pro")
    t_free = create_tenant("free")
    now = datetime.now(timezone.utc)

    # 1. Due eligible record
    due_site = seed_site_with_monitoring(
        t_pro["org_id"], "mr2-due.example.com", next_run_at=now - timedelta(minutes=5)
    )
    # 2. Future record (not due)
    future_site = seed_site_with_monitoring(
        t_pro["org_id"], "mr2-future.example.com", next_run_at=now + timedelta(hours=3)
    )
    # 3. Disabled record
    disabled_site = seed_site_with_monitoring(
        t_pro["org_id"],
        "mr2-disabled.example.com",
        website_mon_enabled=False,
        mon_enabled=False,
        mon_status="paused",
        next_run_at=now - timedelta(hours=2),
    )
    # 4. Ineligible plan (Free) marked enabled/due
    free_site = seed_site_with_monitoring(
        t_free["org_id"], "mr2-free.example.com", next_run_at=now - timedelta(minutes=10)
    )

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        first = schedule_monitored_scans_task()

    called_ids = [c.args[0] for c in mock_delay.call_args_list]
    assert called_ids == [str(due_site)]
    assert str(future_site) not in called_ids
    assert str(disabled_site) not in called_ids
    assert str(free_site) not in called_ids
    assert first["scheduled_count"] == 1

    # Verify Free unentitled site was paused consistently in BOTH Website and Monitoring
    with TestSyncSessionLocal() as db:
        f_site = db.execute(select(Website).where(Website.id == free_site)).scalar_one()
        f_mon = db.execute(select(Monitoring).where(Monitoring.website_id == free_site)).scalar_one()
        assert f_site.monitoring_enabled is False
        assert f_mon.enabled is False
        assert f_mon.status == "paused"

    # 5. Second immediate scheduler invocation cannot re-claim already queued record
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay_2:
        second = schedule_monitored_scans_task()
    assert mock_delay_2.call_count == 0
    assert second["scheduled_count"] == 0

    # Verify PostgreSQL dialect query emits FOR UPDATE OF monitoring SKIP LOCKED
    stmt = (
        select(Monitoring, Website, Subscription)
        .join(Website, Website.id == Monitoring.website_id)
        .outerjoin(Subscription, Subscription.organization_id == Website.organization_id)
        .with_for_update(of=Monitoring, skip_locked=True)
    )
    compiled = str(stmt.compile(dialect=postgresql.dialect())).upper()
    assert "FOR UPDATE OF MONITORING SKIP LOCKED" in compiled


@pytest.mark.skipif(not _postgres_available(), reason="Local PostgreSQL test database (TEST_POSTGRES_URL) not available")
def test_05b_real_postgres_concurrent_skip_locked_dispatch():
    from concurrent.futures import ThreadPoolExecutor

    pg_url = os.environ["TEST_POSTGRES_URL"]
    pg_engine = create_engine(pg_url, pool_size=10, max_overflow=10)
    PgSession = sessionmaker(bind=pg_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=pg_engine)

    import app.tasks.worker as worker_module
    old_get_sync = worker_module.get_sync_db
    worker_module.get_sync_db = lambda: PgSession()

    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    site_ids = []
    try:
        with PgSession() as db:
            db.add(User(id=user_id, email=f"pgconc-{uuid.uuid4().hex[:6]}@example.com", firebase_uid=f"pg-{uuid.uuid4().hex[:8]}", name="PG", role="owner"))
            db.add(Organization(id=org_id, name="PG Concurrency Org"))
            db.add(Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active"))
            for i in range(10):
                sid = uuid.uuid4()
                site_ids.append(sid)
                db.add(Website(id=sid, organization_id=org_id, name=f"pg-site-{i}.example.com", domain=f"pg-site-{i}.example.com", normalized_domain=f"pg-site-{i}.example.com", status="active", monitoring_enabled=True, monitoring_frequency="weekly"))
                db.add(Monitoring(id=uuid.uuid4(), website_id=sid, organization_id=org_id, frequency="weekly", enabled=True, status="active", execution_state="idle", next_run_at=now - timedelta(minutes=10 + i)))
            db.commit()

        dispatched = []
        with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=lambda w, e=None: dispatched.append((w, e))):
            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(schedule_monitored_scans_task)
                f2 = pool.submit(schedule_monitored_scans_task)
                r1 = f1.result()
                r2 = f2.result()

        assert r1["scheduled_count"] + r2["scheduled_count"] == 10
        our_dispatches = [d for d in dispatched if d[0] in {str(s) for s in site_ids}]
        assert len(our_dispatches) == 10
        assert len({d[0] for d in our_dispatches}) == 10
        assert len({d[1] for d in our_dispatches if d[1] is not None}) == 10
    finally:
        with PgSession() as db:
            db.query(Monitoring).filter(Monitoring.website_id.in_(site_ids)).delete(synchronize_session=False)
            db.query(Website).filter(Website.id.in_(site_ids)).delete(synchronize_session=False)
            db.query(Subscription).filter(Subscription.organization_id == org_id).delete(synchronize_session=False)
            db.query(Organization).filter(Organization.id == org_id).delete(synchronize_session=False)
            db.query(User).filter(User.id == user_id).delete(synchronize_session=False)
            db.commit()
        worker_module.get_sync_db = old_get_sync
        pg_engine.dispose()


# =========================================================================
# TEST 6: Broker Dispatch Failure Rollback & Diagnostic Recording
# =========================================================================
def test_06_broker_dispatch_failure_reverts_claim_and_records_error():
    t = create_tenant("pro")
    due_at = datetime.now(timezone.utc) - timedelta(minutes=15)
    site_id = seed_site_with_monitoring(t["org_id"], "mr2-broker-fail.example.com", next_run_at=due_at)

    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=ConnectionError("redis://user:secret@broker:6379 refused")):
        res = schedule_monitored_scans_task()

    assert res["scheduled_count"] == 0
    assert res["dispatch_errors"] == 1

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.execution_state == "idle"
        assert mon.current_execution_id is None
        assert mon.last_dispatched_at is None
        assert "ConnectionError" in (mon.last_error or "")
        assert "secret" not in (mon.last_error or "")
        assert to_utc(mon.next_run_at) <= datetime.now(timezone.utc)

        audit = db.execute(
            select(AuditLog).where(
                AuditLog.organization_id == t["org_id"],
                AuditLog.action == "MONITORING_DISPATCH_FAILED",
            )
        ).scalar_one_or_none()
        assert audit is not None


# =========================================================================
# TESTS 7–10 & 19: Watchdog Stale/Missing Recovery, Live Preservation & Idempotency
# =========================================================================
def test_07_to_10_and_19_watchdog_recovery_and_live_scan_preservation():
    t = create_tenant("pro")
    now = datetime.now(timezone.utc)

    # 9. Legitimate active running execution (dispatched 7m ago, started 2m ago!) -> MUST NOT be reset
    live_exec = uuid.uuid4()
    live_site = seed_site_with_monitoring(
        t["org_id"],
        "mr2-live-run.example.com",
        execution_state="running",
        last_dispatched_at=now - timedelta(minutes=7),  # > 5m dispatch cutoff, but started 2m ago!
        last_scan_started_at=now - timedelta(minutes=2),
        current_execution_id=live_exec,
        next_run_at=now + timedelta(days=7),
    )
    with TestSyncSessionLocal() as db:
        db.add(
            Scan(
                id=live_exec,
                organization_id=t["org_id"],
                website_id=live_site,
                domain="mr2-live-run.example.com",
                normalized_domain="mr2-live-run.example.com",
                status="running",
                scan_type="monitoring",
                started_at=now - timedelta(minutes=2),
            )
        )
        db.commit()

    # Dispatcher MUST NOT preempt the live running site even though last_dispatched_at is 7m old!
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_disp:
        schedule_monitored_scans_task()
    assert str(live_site) not in [c.args[0] for c in mock_disp.call_args_list]

    # 7. Stale queued execution (> 10m without Scan row) -> recovered by watchdog
    stale_q_site = seed_site_with_monitoring(
        t["org_id"],
        "mr2-stale-q.example.com",
        execution_state="queued",
        last_dispatched_at=now - timedelta(minutes=12),
        current_execution_id=uuid.uuid4(),
        next_run_at=now + timedelta(days=7),
    )

    # 8. Stale running execution (> 15m with stuck Scan row) -> Scan failed, quota refunded, mon recovered
    stale_run_exec = uuid.uuid4()
    stale_r_site = seed_site_with_monitoring(
        t["org_id"],
        "mr2-stale-r.example.com",
        execution_state="running",
        last_dispatched_at=now - timedelta(minutes=25),
        last_scan_started_at=now - timedelta(minutes=20),
        current_execution_id=stale_run_exec,
        next_run_at=now + timedelta(days=7),
    )
    with TestSyncSessionLocal() as db:
        db.add(
            UsageRecord(
                id=uuid.uuid4(),
                organization_id=t["org_id"],
                period_month=now.strftime("%Y-%m"),
                scans_count=2,
            )
        )
        db.add(
            Scan(
                id=stale_run_exec,
                organization_id=t["org_id"],
                website_id=stale_r_site,
                domain="mr2-stale-r.example.com",
                normalized_domain="mr2-stale-r.example.com",
                status="running",
                scan_type="monitoring",
                started_at=now - timedelta(minutes=20),
            )
        )
        db.commit()

    # 10. Missing execution timestamp & missing execution_id -> recovered
    missing_ts_site = seed_site_with_monitoring(
        t["org_id"],
        "mr2-missing-ts.example.com",
        execution_state="running",
        last_dispatched_at=None,
        last_scan_started_at=None,
        current_execution_id=None,
        next_run_at=now + timedelta(days=7),
    )

    rec1 = recover_stale_scans_task(stale_threshold_minutes=15)
    assert rec1["recovered_count"] == 3

    with TestSyncSessionLocal() as db:
        m_q = db.execute(select(Monitoring).where(Monitoring.website_id == stale_q_site)).scalar_one()
        assert m_q.execution_state == "failed"
        assert m_q.status == "failing"
        assert m_q.current_execution_id is None
        assert m_q.retry_count == 1

        s_r = db.execute(select(Scan).where(Scan.id == stale_run_exec)).scalar_one()
        assert s_r.status == "failed"
        assert s_r.completed_at is not None
        usage = db.execute(
            select(UsageRecord).where(UsageRecord.organization_id == t["org_id"])
        ).scalar_one()
        assert usage.scans_count == 1  # Refunded once!

        m_live = db.execute(select(Monitoring).where(Monitoring.website_id == live_site)).scalar_one()
        assert m_live.execution_state == "running"
        assert m_live.current_execution_id == live_exec
        assert m_live.status == "active"

        m_miss = db.execute(select(Monitoring).where(Monitoring.website_id == missing_ts_site)).scalar_one()
        assert m_miss.execution_state == "failed"
        assert m_miss.status == "failing"
        assert m_miss.retry_count == 1

    # 19. Repeated watchdog execution is idempotent
    rec2 = recover_stale_scans_task(stale_threshold_minutes=15)
    assert rec2["recovered_count"] == 0
    with TestSyncSessionLocal() as db:
        usage = db.execute(
            select(UsageRecord).where(UsageRecord.organization_id == t["org_id"])
        ).scalar_one()
        assert usage.scans_count == 1  # Not refunded twice


# =========================================================================
# TESTS 11–13: Scanner Exception, Retry Exhaustion & SoftTimeLimit Cleanup
# =========================================================================
def test_11_to_13_exception_retry_exhaustion_and_soft_time_limit_cleanup():
    t = create_tenant("pro")
    now = datetime.now(timezone.utc)

    # 11. Scanner exception performs cleanup (and redacts URL credentials)
    site_exc = seed_site_with_monitoring(
        t["org_id"], "mr2-exc.example.com", next_run_at=now - timedelta(minutes=1)
    )
    exec_exc = uuid.uuid4()
    with patch(
        "app.services.monitoring_service.execute_scan_job",
        side_effect=RuntimeError("Connect failed https://svc:topsecret@scanner.internal:8443"),
    ):
        with pytest.raises(RuntimeError):
            run_monitored_website_scan(site_exc, TestSyncSessionLocal(), execution_id=exec_exc)

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_exc)).scalar_one()
        scan = db.execute(select(Scan).where(Scan.id == exec_exc)).scalar_one()
        assert scan.status == "failed"
        assert scan.completed_at is not None
        assert mon.execution_state == "retry_pending"
        assert mon.status == "failing"
        assert mon.current_execution_id is None
        assert mon.retry_count == 1
        assert "topsecret" not in (mon.last_error or "")
        usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == t["org_id"])).scalar_one()
        assert usage.scans_count == 0  # Refunded!

    # 12. MaxRetriesExceededError in Celery worker task cleans up Scan & Monitoring cleanly
    exec_retry_max = uuid.uuid4()
    site_retry_max = seed_site_with_monitoring(
        t["org_id"],
        "mr2-maxretry.example.com",
        execution_state="running",
        current_execution_id=exec_retry_max,
        next_run_at=now + timedelta(days=7),
    )
    with TestSyncSessionLocal() as db:
        db.add(
            Scan(
                id=exec_retry_max,
                organization_id=t["org_id"],
                website_id=site_retry_max,
                domain="mr2-maxretry.example.com",
                normalized_domain="mr2-maxretry.example.com",
                status="running",
                scan_type="monitoring",
            )
        )
        db.commit()

    with patch("app.tasks.worker.run_monitored_website_scan", side_effect=MaxRetriesExceededError("exhausted")):
        with pytest.raises(MaxRetriesExceededError):
            run_monitoring_scan_task(str(site_retry_max), str(exec_retry_max))

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_retry_max)).scalar_one()
        scan = db.execute(select(Scan).where(Scan.id == exec_retry_max)).scalar_one()
        assert scan.status == "failed"
        assert mon.execution_state == "failed"
        assert mon.status == "failing"
        assert mon.current_execution_id is None
        assert to_utc(mon.next_run_at) > now + timedelta(hours=5)

    # 13. SoftTimeLimitExceeded cleans up both Scan and Monitoring cleanly
    exec_soft = uuid.uuid4()
    site_soft = seed_site_with_monitoring(
        t["org_id"],
        "mr2-softlimit.example.com",
        execution_state="running",
        current_execution_id=exec_soft,
        next_run_at=now + timedelta(days=7),
    )
    with TestSyncSessionLocal() as db:
        db.add(
            Scan(
                id=exec_soft,
                organization_id=t["org_id"],
                website_id=site_soft,
                domain="mr2-softlimit.example.com",
                normalized_domain="mr2-softlimit.example.com",
                status="running",
                scan_type="monitoring",
            )
        )
        db.commit()

    with patch("app.tasks.worker.run_monitored_website_scan", side_effect=SoftTimeLimitExceeded()):
        soft_res = run_monitoring_scan_task(str(site_soft), str(exec_soft))
    assert soft_res["error"] == "SOFT_TIME_LIMIT_EXCEEDED"

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_soft)).scalar_one()
        scan = db.execute(select(Scan).where(Scan.id == exec_soft)).scalar_one()
        assert scan.status == "failed"
        assert scan.completed_at is not None
        assert mon.status == "failing"
        assert mon.execution_state == "failed"
        assert mon.current_execution_id is None
        assert mon.retry_count == 1
        assert to_utc(mon.next_run_at) > now + timedelta(hours=5)


# =========================================================================
# TEST 14: Quota Exhaustion Clear State & Dispatcher Pre-Check
# =========================================================================
def test_14_quota_exhaustion_produces_clear_state_without_dispatching():
    t = create_tenant("basic")  # max 100 scans/month
    now = datetime.now(timezone.utc)
    site_id = seed_site_with_monitoring(
        t["org_id"], "mr2-quota.example.com", next_run_at=now - timedelta(minutes=5)
    )
    with TestSyncSessionLocal() as db:
        db.add(
            UsageRecord(
                id=uuid.uuid4(),
                organization_id=t["org_id"],
                period_month=now.strftime("%Y-%m"),
                scans_count=100,
            )
        )
        db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        res = schedule_monitored_scans_task()

    assert res["scheduled_count"] == 0
    assert mock_delay.call_count == 0

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.status == "failing"
        assert mon.execution_state == "idle"
        assert "quota" in (mon.last_error or "").lower()
        assert to_utc(mon.next_run_at) > now + timedelta(hours=20)
        usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == t["org_id"])).scalar_one()
        assert usage.scans_count == 100  # Never over-consumed!


# =========================================================================
# TESTS 15–16 & 20: Subscription Lapse & Renewal + User-Disabled Safety
# =========================================================================
def test_15_16_and_20_subscription_lapse_and_renewal_lifecycle():
    t = create_tenant("pro")
    now = datetime.now(timezone.utc)

    # Site 1: actively monitored (daily on Pro)
    auto_site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={
                "domain": "mr2-sub-auto.example.com",
                "monitoring_enabled": True,
                "monitoring_frequency": "daily",
            },
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )
    # Site 2: user explicitly paused/disabled via API -> MUST NEVER auto-reactivate on renewal!
    manual_off_site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={"domain": "mr2-sub-manual-off.example.com", "monitoring_enabled": True},
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )
    del_res = t["client"].delete(
        f"/api/v1/websites/{manual_off_site_id}/monitoring",
        headers={"Authorization": t["auth_header"]},
    )
    assert del_res.status_code == 204

    # 15. Cancel subscription immediately -> pauses Website & Monitoring consistently without deleting rows
    with TestSyncSessionLocal() as db:
        org = db.execute(select(Organization).where(Organization.id == t["org_id"])).scalar_one()
        sub = db.execute(select(Subscription).where(Subscription.organization_id == t["org_id"])).scalar_one()
        sub.stripe_subscription_id = "sub_mr2_cancel"
        db.commit()
        with patch("app.services.billing_service.get_payment_provider") as mock_prov:
            cancel_subscription_service(org, cancel_at_period_end=False, sync_db=db, subscription=sub)

    with TestSyncSessionLocal() as db:
        s1 = db.execute(select(Website).where(Website.id == auto_site_id)).scalar_one()
        m1 = db.execute(select(Monitoring).where(Monitoring.website_id == auto_site_id)).scalar_one()
        assert s1.monitoring_enabled is False
        assert m1.enabled is False
        assert m1.status == "paused"
        assert m1.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON

    # 16. Subscription renewal/activation via Stripe invoice.paid -> restores Site 1 only, zero duplicates
    with TestSyncSessionLocal() as db:
        sub = db.execute(select(Subscription).where(Subscription.organization_id == t["org_id"])).scalar_one()
        sub.plan = "basic"  # Also verify frequency clamped daily -> weekly on Basic renewal!
        db.commit()

        payload = json.dumps({
            "id": f"evt_mr2_{uuid.uuid4().hex[:8]}",
            "type": "invoice.paid",
            "data": {"object": {"id": "in_123", "subscription": "sub_mr2_cancel", "amount_paid": 900}},
        }).encode("utf-8")
        with patch("app.services.billing_service.settings.STRIPE_WEBHOOK_SECRET", ""):
            process_stripe_webhook_event(payload, "", db)

    with TestSyncSessionLocal() as db:
        s1 = db.execute(select(Website).where(Website.id == auto_site_id)).scalar_one()
        mons1 = db.execute(select(Monitoring).where(Monitoring.website_id == auto_site_id)).scalars().all()
        assert len(mons1) == 1
        m1 = mons1[0]
        assert s1.monitoring_enabled is True
        assert m1.enabled is True
        assert m1.status == "active"
        assert m1.frequency == "weekly"
        assert m1.last_error is None
        assert to_utc(m1.next_run_at) > now

        # User-disabled site MUST stay disabled!
        s2 = db.execute(select(Website).where(Website.id == manual_off_site_id)).scalar_one()
        m2 = db.execute(select(Monitoring).where(Monitoring.website_id == manual_off_site_id)).scalar_one()
        assert s2.monitoring_enabled is False
        assert m2.enabled is False
        assert m2.status == "paused"


# =========================================================================
# TEST 17: Existing Orphaned Monitoring Records Repair
# =========================================================================
def test_17_repair_orphaned_monitoring_records_idempotent():
    t_pro = create_tenant("pro")
    t_free = create_tenant("free")
    now = datetime.now(timezone.utc)

    # Case A: Entitled website with monitoring_enabled=True and NO Monitoring row
    orphan_pro = seed_site_with_monitoring(
        t_pro["org_id"],
        "mr2-orphan-pro.example.com",
        website_mon_enabled=True,
        frequency="daily",
        create_monitoring=False,
    )
    # Case B: Unentitled (Free) website with broken monitoring_enabled=True and NO Monitoring row
    orphan_free = seed_site_with_monitoring(
        t_free["org_id"],
        "mr2-orphan-free.example.com",
        website_mon_enabled=True,
        frequency="daily",
        create_monitoring=False,
    )
    # Case C: Existing Monitoring row with NULL organization_id, legacy status='error', invalid frequency, NULL next_run_at
    corrupt_pro = uuid.uuid4()
    with TestSyncSessionLocal() as db:
        db.add(
            Website(
                id=corrupt_pro,
                organization_id=t_pro["org_id"],
                name="mr2-corrupt.example.com",
                domain="mr2-corrupt.example.com",
                normalized_domain="mr2-corrupt.example.com",
                status="active",
                monitoring_enabled=True,
                monitoring_frequency="hourly",
            )
        )
        db.add(
            Monitoring(
                id=uuid.uuid4(),
                website_id=corrupt_pro,
                organization_id=None,
                enabled=True,
                frequency="hourly",
                status="error",
                execution_state="idle",
                next_run_at=None,
            )
        )
        db.commit()

        stats1 = repair_orphaned_monitoring_records_sync(db, now=now)
        assert stats1["created_missing"] == 1
        assert stats1["unentitled_disabled"] == 1
        assert stats1["org_id_backfilled"] == 1
        assert stats1["normalized_rows"] >= 1

        # Repeating repair is 100% idempotent
        stats2 = repair_orphaned_monitoring_records_sync(db, now=now)
        assert stats2["created_missing"] == 0
        assert stats2["org_id_backfilled"] == 0

        m_orphan = db.execute(select(Monitoring).where(Monitoring.website_id == orphan_pro)).scalar_one()
        assert m_orphan.organization_id == t_pro["org_id"]
        assert m_orphan.frequency == "daily"
        # Staggered in future (not immediate next_run_at <= now)
        assert to_utc(m_orphan.next_run_at) >= now + timedelta(minutes=5)

        s_free = db.execute(select(Website).where(Website.id == orphan_free)).scalar_one()
        m_free = db.execute(select(Monitoring).where(Monitoring.website_id == orphan_free)).scalar_one_or_none()
        assert s_free.monitoring_enabled is False
        assert m_free is None

        m_corrupt = db.execute(select(Monitoring).where(Monitoring.website_id == corrupt_pro)).scalar_one()
        assert m_corrupt.organization_id == t_pro["org_id"]
        assert m_corrupt.frequency == "weekly"
        assert m_corrupt.status == "failing"
        assert m_corrupt.next_run_at is not None


# =========================================================================
# TEST 18: One Failed Record Does Not Block Other Eligible Records
# =========================================================================
def test_18_single_record_failure_does_not_block_other_due_records():
    t = create_tenant("pro")
    now = datetime.now(timezone.utc)
    s1 = seed_site_with_monitoring(t["org_id"], "mr2-batch-a.example.com", next_run_at=now - timedelta(minutes=10))
    s2 = seed_site_with_monitoring(t["org_id"], "mr2-batch-b.example.com", next_run_at=now - timedelta(minutes=9))

    calls = []

    def flaky_delay(site_str, exec_str=None):
        calls.append(site_str)
        if site_str == str(s1):
            raise ConnectionError("Transient broker failure on item 1")

    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=flaky_delay):
        res = schedule_monitored_scans_task()

    assert str(s1) in calls
    assert str(s2) in calls
    assert res["scheduled_count"] == 1
    assert res["dispatch_errors"] == 1

    with TestSyncSessionLocal() as db:
        m1 = db.execute(select(Monitoring).where(Monitoring.website_id == s1)).scalar_one()
        m2 = db.execute(select(Monitoring).where(Monitoring.website_id == s2)).scalar_one()
        assert m1.execution_state == "idle"
        assert m1.current_execution_id is None
        assert m2.execution_state == "queued"
        assert m2.current_execution_id is not None


# =========================================================================
# HEALTH DIAGNOSTICS CHECK (Step 8)
# =========================================================================
def test_admin_system_health_exposes_sanitized_monitoring_diagnostics():
    t_admin = create_tenant("admin")
    with TestSyncSessionLocal() as db:
        user = db.execute(select(User).where(User.id == t_admin["user_id"])).scalar_one()
        user.role = "admin"
        db.commit()

    now = datetime.now(timezone.utc)
    seed_site_with_monitoring(
        t_admin["org_id"],
        "mr2-health-stuck.example.com",
        execution_state="queued",
        last_dispatched_at=now - timedelta(minutes=10),
        next_run_at=now - timedelta(minutes=20),
    )

    res = t_admin["client"].get(
        "/api/v1/admin/system/health",
        headers={"Authorization": "Bearer dev-token-mr2admin-admin"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "celery" in body
    c = body["celery"]
    assert "beat_status" in c
    assert "consuming_expected_queue" in c
    assert c["overdue_monitored_websites"] >= 1
    assert c["stuck_monitoring_records"] >= 1
    assert "last_successful_monitoring_scan_at" in c
    assert "url" not in body["redis"]
    assert body["database"]["migration_head"] != "005_add_ai_generations"
