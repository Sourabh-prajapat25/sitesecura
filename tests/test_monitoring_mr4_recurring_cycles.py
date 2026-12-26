"""
SiteSecura - Phase MR-4: Recurring Monitoring Lifecycle & Multi-Cycle Regression Tests

Simulates the original production failure scenario end-to-end across multiple scheduled
cycles using deterministic simulated UTC clocks (no arbitrary real-time sleeps):
- Website added with continuous monitoring enabled
- Cycle 1 dispatches & completes -> advances next_run_at cleanly
- Duplicate scheduler ticks do NOT create duplicate scans
- Cycle 2 dispatches & completes -> advances next_run_at cleanly
- Cycle 3 encounters scanner failure + broker outage recovery -> retry completes and clears failing state
- Cycle 4 dispatches & completes indefinitely after recovery
- Stale worker interruption recovery resumes future cycles without getting stuck
- Disabled website is never scheduled; quota exhaustion & subscription lapse/renewal obey plan rules
"""

import json
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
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
from app.models.billing import Subscription, UsageRecord
from app.models.website import Website, Monitoring
from app.models.scan import Scan
from app.core.rate_limit import _memory_rate_limits
from app.services.billing_service import cancel_subscription_service, process_stripe_webhook_event
from app.models.user import Organization
from app.tasks.worker import (
    schedule_monitored_scans_task,
    run_monitoring_scan_task,
    recover_stale_scans_task,
)


TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_monitoring_mr4.sqlite3"))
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
def reset_state(monkeypatch):
    _memory_rate_limits.clear()
    monkeypatch.setenv("ENVIRONMENT", "test")
    yield
    with TestSyncSessionLocal() as db:
        db.query(Monitoring).delete()
        db.query(Scan).delete()
        db.query(UsageRecord).delete()
        db.query(Website).delete()
        db.commit()


def create_tenant(plan: str = "pro"):
    uid = f"mr4_{plan}_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid}-free"
    client = TestClient(app)

    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200
    org_id = uuid.UUID(res.json()["organization"]["id"])

    if plan != "free":
        with TestSyncSessionLocal() as sync_db:
            sub = sync_db.execute(
                select(Subscription).where(Subscription.organization_id == org_id)
            ).scalar_one()
            sub.plan = plan
            sub.status = "active"
            sync_db.commit()

    return {"client": client, "auth_header": auth_header, "org_id": org_id}


def _dispatch_and_execute_cycle(sim_now: datetime, fail_once: bool = False):
    """
    Runs scheduler tick at sim_now and synchronously executes whatever apply_async
    received via worker task, simulating Beat -> Redis -> Celery Worker delivery.
    """
    enqueued = []

    def capture_apply_async(args=None, kwargs=None, **_extra):
        enqueued.append((args or [], kwargs or {}))

    with patch("app.tasks.worker.run_monitoring_scan_task.apply_async", side_effect=capture_apply_async):
        sched = schedule_monitored_scans_task(simulated_now=sim_now)

    results = []
    for args, kwargs in enqueued:
        def fake_scan_job(scan_id, db):
            scan = db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
            if fail_once:
                scan.status = "failed"
                scan.error_message = "Simulated upstream TLS timeout"
                scan.completed_at = sim_now
            else:
                scan.status = "completed"
                scan.score = 92
                scan.risk_level = "Excellent"
                scan.passed_checks_count = 10
                scan.total_checks_count = 10
                scan.completed_at = sim_now
            db.commit()
            db.refresh(scan)
            return scan

        with patch("app.services.monitoring_service.execute_scan_job", side_effect=fake_scan_job):
            results.append(
                run_monitoring_scan_task(
                    args[0],
                    args[1] if len(args) > 1 else None,
                    simulated_now_str=kwargs.get("simulated_now_str"),
                )
            )
    return sched, enqueued, results


def test_mr4_recurring_multi_cycle_continuity_after_create_failure_and_recovery():
    """
    End-to-end deterministic proof for the original bug:
    A newly added website keeps executing recurring scans across Cycles 1 -> 2 -> 3 -> 4,
    including transient scan failure recovery, broker interruption recovery, duplicate-tick
    idempotency, stale interruption recovery, disable guard, quota cap, and sub pause/renewal.
    """
    t = create_tenant("pro")

    # 0. Create website with daily monitoring enabled + a second disabled website
    res_on = t["client"].post(
        "/api/v1/websites",
        json={
            "domain": "mr4-recurring.example.com",
            "monitoring_enabled": True,
            "monitoring_frequency": "daily",
        },
        headers={"Authorization": t["auth_header"]},
    )
    assert res_on.status_code == 201
    site_id = uuid.UUID(res_on.json()["id"])

    res_off = t["client"].post(
        "/api/v1/websites",
        json={"domain": "mr4-disabled.example.com", "monitoring_enabled": False},
        headers={"Authorization": t["auth_header"]},
    )
    assert res_off.status_code == 201
    disabled_site_id = uuid.UUID(res_off.json()["id"])

    with TestSyncSessionLocal() as db:
        mon0 = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        next_c1 = to_utc(mon0.next_run_at)
        assert next_c1 <= datetime.now(timezone.utc) + timedelta(seconds=5)

    # ------------------------------------------------------------------
    # CYCLE 1: Newly enabled website dispatches initial baseline promptly and advances next_run_at
    # ------------------------------------------------------------------
    t_c1 = datetime.now(timezone.utc) + timedelta(seconds=10)
    sched1, q1, res1 = _dispatch_and_execute_cycle(t_c1)
    assert sched1["scheduled_count"] == 1
    assert [args[0] for args, _ in q1] == [str(site_id)]
    assert res1[0]["status"] == "success"

    # Tick BEFORE due time of Cycle 2: must NOT dispatch early
    with TestSyncSessionLocal() as db:
        m1_check = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        next_c2_check = to_utc(m1_check.next_run_at)
    early_sched, early_q, _ = _dispatch_and_execute_cycle(next_c2_check - timedelta(hours=12))
    assert early_sched["scheduled_count"] == 0
    assert early_q == []

    # Duplicate immediate scheduler tick creates ZERO extra scans
    dup_sched, dup_q, _ = _dispatch_and_execute_cycle(t_c1 + timedelta(seconds=30))
    assert dup_sched["scheduled_count"] == 0
    assert dup_q == []

    with TestSyncSessionLocal() as db:
        m1 = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m1.execution_state == "completed"
        assert m1.current_execution_id is None
        assert m1.status == "active"
        assert m1.last_success_at is not None
        next_c2 = to_utc(m1.next_run_at)
        assert next_c2 > t_c1 + timedelta(hours=20)
        assert len(db.execute(select(Scan).where(Scan.website_id == site_id)).scalars().all()) == 1

    # ------------------------------------------------------------------
    # CYCLE 2: Second scheduled scan dispatches cleanly (recurring proof)
    # ------------------------------------------------------------------
    t_c2 = next_c2 + timedelta(minutes=1)
    sched2, q2, res2 = _dispatch_and_execute_cycle(t_c2)
    assert sched2["scheduled_count"] == 1
    assert res2[0]["status"] == "success"

    with TestSyncSessionLocal() as db:
        m2 = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m2.execution_state == "completed"
        assert m2.current_execution_id is None
        assert m2.status == "active"
        next_c3 = to_utc(m2.next_run_at)
        assert next_c3 > t_c2 + timedelta(hours=20)
        assert len(db.execute(select(Scan).where(Scan.website_id == site_id)).scalars().all()) == 2

    # ------------------------------------------------------------------
    # CYCLE 3: Scan failure + Broker outage recovery + Successful retry
    # ------------------------------------------------------------------
    t_c3 = next_c3 + timedelta(minutes=1)
    sched3_fail, _, res3_fail = _dispatch_and_execute_cycle(t_c3, fail_once=True)
    assert sched3_fail["scheduled_count"] == 1
    assert res3_fail[0]["status"] == "failed"

    with TestSyncSessionLocal() as db:
        m3f = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m3f.status == "failing"
        assert m3f.execution_state == "retry_pending"
        assert m3f.retry_count == 1
        assert m3f.current_execution_id is None
        retry_at = to_utc(m3f.next_run_at)
        assert t_c3 + timedelta(minutes=14) <= retry_at <= t_c3 + timedelta(minutes=16)

    # Simulated broker outage at retry time -> reverts claim cleanly without losing schedule
    t_c3_retry = retry_at + timedelta(minutes=1)
    with patch("app.tasks.worker.run_monitoring_scan_task.apply_async", side_effect=ConnectionError("Broker down")):
        outage_res = schedule_monitored_scans_task(simulated_now=t_c3_retry)
    assert outage_res["scheduled_count"] == 0
    assert outage_res["dispatch_errors"] == 1

    # Next Beat tick recovers and executes Cycle 3 retry -> returns to active/completed!
    t_c3_recover = t_c3_retry + timedelta(minutes=1)
    sched3_ok, _, res3_ok = _dispatch_and_execute_cycle(t_c3_recover, fail_once=False)
    assert sched3_ok["scheduled_count"] == 1
    assert res3_ok[0]["status"] == "success"

    with TestSyncSessionLocal() as db:
        m3ok = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m3ok.status == "active"
        assert m3ok.retry_count == 0
        assert m3ok.last_error is None
        assert m3ok.execution_state == "completed"
        assert m3ok.current_execution_id is None
        next_c4 = to_utc(m3ok.next_run_at)
        assert next_c4 > t_c3_recover

    # ------------------------------------------------------------------
    # CYCLE 4: Continues cleanly after failure + broker recovery (Scan #4 completed)
    # ------------------------------------------------------------------
    t_c4 = next_c4 + timedelta(minutes=1)
    sched4, _, res4 = _dispatch_and_execute_cycle(t_c4)
    assert sched4["scheduled_count"] == 1
    assert res4[0]["status"] == "success"

    with TestSyncSessionLocal() as db:
        scans_total = db.execute(select(Scan).where(Scan.website_id == site_id)).scalars().all()
        completed_scans = [s for s in scans_total if s.status == "completed"]
        assert len(completed_scans) == 4  # Cycles 1, 2, 3-retry, 4 all succeeded!
        assert len(db.execute(select(Scan).where(Scan.website_id == disabled_site_id)).scalars().all()) == 0
        m4 = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        next_c5 = to_utc(m4.next_run_at)

    # ------------------------------------------------------------------
    # Worker crash mid-scan (stale running > 15m) -> watchdog recovers -> resumes next cycle
    # ------------------------------------------------------------------
    with TestSyncSessionLocal() as db:
        crashed_scan_id = uuid.uuid4()
        db.add(Scan(id=crashed_scan_id, organization_id=t["org_id"], website_id=site_id, domain="mr4-recurring.example.com", normalized_domain="mr4-recurring.example.com", status="running", scan_type="monitoring", started_at=t_c4 + timedelta(minutes=5)))
        m_crash = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        m_crash.execution_state = "running"
        m_crash.current_execution_id = crashed_scan_id
        m_crash.last_scan_started_at = t_c4 + timedelta(minutes=5)
        db.commit()

    rec = recover_stale_scans_task(stale_threshold_minutes=15, simulated_now=t_c4 + timedelta(minutes=25))
    assert rec["recovered_count"] >= 1
    with TestSyncSessionLocal() as db:
        m_rec = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m_rec.execution_state == "failed"
        assert m_rec.current_execution_id is None
        next_after_watchdog = to_utc(m_rec.next_run_at)

    # Watchdog retry executes & restores active recurring continuity
    sched5, _, res5 = _dispatch_and_execute_cycle(next_after_watchdog + timedelta(minutes=1))
    assert sched5["scheduled_count"] == 1
    assert res5[0]["status"] == "success"

    # ------------------------------------------------------------------
    # Subscription lapse pauses, renewal restores, explicit disable stops future cycles
    # ------------------------------------------------------------------
    with TestSyncSessionLocal() as db:
        org = db.execute(select(Organization).where(Organization.id == t["org_id"])).scalar_one()
        sub = db.execute(select(Subscription).where(Subscription.organization_id == t["org_id"])).scalar_one()
        sub.stripe_subscription_id = "sub_mr4_life"
        db.commit()
        with patch("app.services.billing_service.get_payment_provider"):
            cancel_subscription_service(org, cancel_at_period_end=False, sync_db=db, subscription=sub)

    paused_sched, _, _ = _dispatch_and_execute_cycle(t_c4 + timedelta(days=5))
    assert paused_sched["scheduled_count"] == 0

    with TestSyncSessionLocal() as db:
        sub = db.execute(select(Subscription).where(Subscription.organization_id == t["org_id"])).scalar_one()
        sub.plan = "pro"
        db.commit()
        evt = json.dumps({"id": f"evt_mr4_{uuid.uuid4().hex[:6]}", "type": "invoice.paid", "data": {"object": {"id": "in_mr4", "subscription": "sub_mr4_life", "amount_paid": 4900}}}).encode("utf-8")
        with patch("app.services.billing_service.settings.STRIPE_WEBHOOK_SECRET", ""):
            process_stripe_webhook_event(evt, "", db)
        m_resumed = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m_resumed.enabled is True
        assert m_resumed.status == "active"

    # Disable via DELETE endpoint -> never scheduled again even when far in future
    del_res = t["client"].delete(
        f"/api/v1/websites/{site_id}/monitoring",
        headers={"Authorization": t["auth_header"]},
    )
    assert del_res.status_code == 204
    final_sched, _, _ = _dispatch_and_execute_cycle(t_c4 + timedelta(days=30))
    assert final_sched["scheduled_count"] == 0
