"""
SiteSecura - Continuous Website Monitoring Reliability Audit & Regression Test Suite
Validates all 14 required reliability behaviors and multi-cycle recurring execution.

Tests:
1. Enable monitoring (persistence, initial schedule calculation)
2. Due monitoring detection (discovery, atomic claim, dispatch, execution recording)
3. Future monitoring detection (ignored by dispatcher)
4. Disabled monitoring (ignored by dispatcher)
5. Duplicate dispatcher execution (concurrency / idempotency protection)
6. Actual Celery worker execution (scanner execution, scan persistence, state transitions)
7. Successful recurring scan (advance next_run_at, maintain scan history)
8. Scanner failure recovery (status=error, bounded exponential retry backoff, no permanent hang)
9. Redis outage resilience (safe claim rollback, no silent job loss, recovery upon reconnection)
10. Worker crash/restart recovery (watchdog recovers orphaned scans and resets monitoring state)
11. Subscription plan eligibility (Free blocked, Basic weekly, Pro/Agency daily/weekly)
12. Timezone correctness (UTC awareness, no DST/local drift)
13. Long-running scan watchdog recovery (no runaway duplicates)
14. Multiple websites batch processing (failure isolation across multiple targets)
15. End-to-end 3 consecutive recurring monitoring cycles
"""

import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

# Ensure apps/api and root are in PYTHONPATH
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription, UsageRecord
from app.models.website import Website, Monitoring
from app.models.scan import Scan, ScanCheck, Report
from app.models.alert import Alert, AuditLog
from app.core.rate_limit import _memory_rate_limits
from app.services.monitoring_service import (
    run_monitored_website_scan,
    calculate_next_scheduled_run,
)
from app.tasks.worker import (
    schedule_monitored_scans_task,
    run_monitoring_scan_task,
    recover_stale_scans_task,
)

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_monitoring_reliability.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

def to_utc(dt):
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt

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
    worker_module.get_sync_db = override_get_sync_db

    yield

    app.dependency_overrides.clear()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_rate_limits():
    _memory_rate_limits.clear()


def create_tenant(plan: str = "pro"):
    """Helper creating a unique tenant on the specified subscription plan."""
    uid = f"user_{plan}_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid}-free"
    client = TestClient(app)

    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    if plan != "free":
        with TestSyncSessionLocal() as sync_db:
            sub = sync_db.execute(select(Subscription).where(Subscription.organization_id == org_id)).scalar_one_or_none()
            if not sub:
                sub = Subscription(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    plan=plan,
                    status="active",
                )
                sync_db.add(sub)
            else:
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


# =========================================================================
# TEST 1: Enable Monitoring
# =========================================================================
def test_01_enable_monitoring():
    """Test 1: User enables monitoring -> persists config, sets initial schedule, execution_state=idle."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "enable-test.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    assert res.status_code == 201
    site_id = res.json()["id"]

    enable_res = t["client"].post(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "weekly"},
        headers={"Authorization": t["auth_header"]},
    )
    assert enable_res.status_code == 201
    data = enable_res.json()
    assert data["enabled"] is True
    assert data["status"] == "active"
    assert data["frequency"] == "weekly"
    assert data["execution_state"] == "idle"
    assert data["next_run_at"] is not None

    # Verify next_run_at is immediately due for prompt initial baseline scan
    next_run = to_utc(data["next_run_at"])
    now = datetime.now(timezone.utc)
    assert next_run <= now + timedelta(seconds=5)


# =========================================================================
# TEST 2: Due Monitoring Detection
# =========================================================================
def test_02_due_monitoring_detection():
    """Test 2: Due monitoring detection (next_run_at in past) -> claimed, task dispatched, execution recorded."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "due-detection.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    past_time = datetime.now(timezone.utc) - timedelta(hours=2)
    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=past_time,
        )
        sync_db.add(mon)
        sync_db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        sched_res = schedule_monitored_scans_task()

    assert sched_res["scheduled_count"] >= 1
    dispatched_ids = [call[0][0] for call in mock_delay.call_args_list]
    assert str(site_id) in dispatched_ids
    matched_call = next(call for call in mock_delay.call_args_list if call[0][0] == str(site_id))
    assert len(matched_call[0]) >= 2  # Verifies execution_id is passed to Celery task

    # Verify claim state in database
    with TestSyncSessionLocal() as sync_db:
        mon_after = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon_after.execution_state == "queued"
        assert mon_after.current_execution_id is not None
        assert mon_after.last_dispatched_at is not None


# =========================================================================
# TEST 3: Future Monitoring Detection
# =========================================================================
def test_03_future_monitoring_detection():
    """Test 3: Monitoring record with future next_run_at -> ignored by dispatcher."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "future-detection.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    future_time = datetime.now(timezone.utc) + timedelta(days=3)
    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=future_time,
        )
        sync_db.add(mon)
        sync_db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        schedule_monitored_scans_task()

    # Should not have called delay for this website
    called_site_ids = [call.args[0] for call in mock_delay.call_args_list]
    assert str(site_id) not in called_site_ids


# =========================================================================
# TEST 4: Disabled Monitoring
# =========================================================================
def test_04_disabled_monitoring():
    """Test 4: Due record with monitoring disabled -> ignored by dispatcher."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "disabled-detection.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    past_time = datetime.now(timezone.utc) - timedelta(hours=2)
    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = False  # Disabled on website
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=False,  # Disabled on monitoring
            status="paused",
            execution_state="idle",
            next_run_at=past_time,
        )
        sync_db.add(mon)
        sync_db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        schedule_monitored_scans_task()

    called_site_ids = [call.args[0] for call in mock_delay.call_args_list]
    assert str(site_id) not in called_site_ids


# =========================================================================
# TEST 5: Duplicate Dispatcher Execution Guard
# =========================================================================
def test_05_duplicate_dispatcher_execution():
    """Test 5: Two consecutive/concurrent dispatcher ticks -> only 1 dispatch occurs."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "duplicate-guard.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    past_time = datetime.now(timezone.utc) - timedelta(hours=1)
    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=past_time,
        )
        sync_db.add(mon)
        sync_db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        # Tick 1: claims and dispatches
        sched1 = schedule_monitored_scans_task()
        # Tick 2: immediately runs again while task is in 'queued' execution state
        sched2 = schedule_monitored_scans_task()

    # The site should only have been dispatched ONCE
    called_site_ids = [call.args[0] for call in mock_delay.call_args_list if call.args[0] == str(site_id)]
    assert len(called_site_ids) == 1


# =========================================================================
# TEST 6: Actual Celery Execution & State Transitions
# =========================================================================
def test_06_actual_celery_execution():
    """Test 6: Celery worker task executes real scan, creates scan record, transitions state."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "worker-exec.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        sync_db.add(mon)
        sync_db.commit()

    # Execute worker task synchronously
    result = run_monitoring_scan_task(str(site_id))
    assert result["status"] == "success"
    assert "scan_id" in result

    with TestSyncSessionLocal() as sync_db:
        scan = sync_db.execute(select(Scan).where(Scan.id == uuid.UUID(result["scan_id"]))).scalar_one()
        assert scan.status == "completed"
        assert scan.scan_type == "monitoring"
        assert scan.score is not None

        mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.execution_state == "completed"
        assert mon.status == "active"
        assert mon.last_scan_id == scan.id
        assert mon.last_success_at is not None


# =========================================================================
# TEST 7: Successful Recurring Scan Advances Schedule
# =========================================================================
def test_07_successful_recurring_scan():
    """Test 7: Completed scan updates last_success_at and advances next_run_at forward."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "recurring-adv.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    original_scheduled = datetime.now(timezone.utc) - timedelta(days=1)
    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=original_scheduled,
        )
        sync_db.add(mon)
        sync_db.commit()

    run_monitoring_scan_task(str(site_id))

    with TestSyncSessionLocal() as sync_db:
        mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.next_run_at is not None
        # Must be in the future relative to execution time
        assert to_utc(mon.next_run_at) > datetime.now(timezone.utc)
        assert mon.last_success_at is not None


# =========================================================================
# TEST 8: Scanner Failure Handling & Bounded Retry
# =========================================================================
def test_08_scanner_failure_recovery():
    """Test 8: Scanner error records failure, status=error/failing, schedules bounded retry backoff."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "fail-recover.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        sync_db.add(mon)
        sync_db.commit()

    def fake_failing_scan(scan_id, db):
        scan = db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
        scan.status = "failed"
        scan.error_message = "DNS NXDOMAIN failure during automated audit"
        db.commit()
        return scan

    with patch("app.services.monitoring_service.execute_scan_job", side_effect=fake_failing_scan):
        result = run_monitoring_scan_task(str(site_id))

    assert result["status"] == "failed"
    assert result["error"] == "DNS NXDOMAIN failure during automated audit"

    with TestSyncSessionLocal() as sync_db:
        mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.status in ("error", "failing")
        assert mon.last_error == "DNS NXDOMAIN failure during automated audit"
        assert mon.execution_state == "retry_pending"
        assert mon.retry_count == 1
        # Retry scheduled in ~15 mins, not stuck in past or lost
        assert to_utc(mon.next_run_at) > datetime.now(timezone.utc)
        diff_min = (to_utc(mon.next_run_at) - datetime.now(timezone.utc)).total_seconds() / 60
        assert 13 < diff_min < 17


# =========================================================================
# TEST 9: Redis Outage Resilience
# =========================================================================
def test_09_redis_outage_resilience():
    """Test 9: Redis enqueue failure reverts claim cleanly; next tick recovers work when Redis returns."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "redis-outage.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])
    past_due = datetime.now(timezone.utc) - timedelta(minutes=10)

    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=past_due,
        )
        sync_db.add(mon)
        sync_db.commit()

    # Step 1: Redis is down / raises connection error
    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=ConnectionError("Redis broker connection refused")):
        sched_res = schedule_monitored_scans_task()

    # Verify claim was safely rolled back, next_run_at NOT lost in future!
    with TestSyncSessionLocal() as sync_db:
        mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.execution_state == "idle"
        assert mon.current_execution_id is None
        # next_run_at remains due in the past!
        assert to_utc(mon.next_run_at) <= datetime.now(timezone.utc)

    # Step 2: Redis recovers on next cycle!
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay_ok:
        sched_res2 = schedule_monitored_scans_task()

    # Task was successfully recovered and enqueued!
    called_ids = [call.args[0] for call in mock_delay_ok.call_args_list]
    assert str(site_id) in called_ids


# =========================================================================
# TEST 10: Worker Crash / Restart Watchdog Recovery
# =========================================================================
def test_10_worker_restart_and_watchdog_recovery():
    """Test 10: Orphaned scan from worker crash is recovered by watchdog, resetting monitoring state."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "worker-crash.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])
    now = datetime.now(timezone.utc)
    stale_time = now - timedelta(minutes=25)

    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True

        stale_scan = Scan(
            id=uuid.uuid4(),
            organization_id=t["org_id"],
            website_id=site_id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="running",
            scan_type="monitoring",
            created_at=stale_time,
            started_at=stale_time,
        )
        sync_db.add(stale_scan)

        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="running",
            current_execution_id=stale_scan.id,
            last_scan_started_at=stale_time,
            next_run_at=stale_time,
        )
        sync_db.add(mon)
        sync_db.commit()
        stale_scan_id = stale_scan.id

    # Run stale scan watchdog
    watchdog_res = recover_stale_scans_task(stale_threshold_minutes=15)
    assert watchdog_res["recovered_count"] >= 1

    with TestSyncSessionLocal() as sync_db:
        scan = sync_db.execute(select(Scan).where(Scan.id == stale_scan_id)).scalar_one()
        assert scan.status == "failed"
        assert "timed out" in scan.error_message

        mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.execution_state == "failed"
        assert mon.status in ("error", "failing")
        assert mon.current_execution_id is None
        # Recovery schedule set for retry
        assert to_utc(mon.next_run_at) > now


# =========================================================================
# TEST 11: Subscription Eligibility
# =========================================================================
def test_11_subscription_eligibility():
    """Test 11: Free tier rejected (403), Basic allowed weekly, Pro/Agency allowed daily/weekly."""
    # Free tier
    t_free = create_tenant("free")
    res_free = t_free["client"].post(
        "/api/v1/websites",
        json={"domain": "free-plan.example.com"},
        headers={"Authorization": t_free["auth_header"]},
    )
    site_free_id = res_free.json()["id"]

    res_enable_free = t_free["client"].post(
        f"/api/v1/websites/{site_free_id}/monitoring",
        json={"frequency": "weekly"},
        headers={"Authorization": t_free["auth_header"]},
    )
    assert res_enable_free.status_code == 403
    assert res_enable_free.json()["detail"]["error"]["code"] == "FEATURE_UPGRADE_REQUIRED"

    # Basic tier (weekly allowed, daily restricted to weekly)
    t_basic = create_tenant("basic")
    res_basic = t_basic["client"].post(
        "/api/v1/websites",
        json={"domain": "basic-plan.example.com"},
        headers={"Authorization": t_basic["auth_header"]},
    )
    site_basic_id = res_basic.json()["id"]

    res_enable_basic = t_basic["client"].post(
        f"/api/v1/websites/{site_basic_id}/monitoring",
        json={"frequency": "daily"},  # requests daily, should downgrade to weekly on basic
        headers={"Authorization": t_basic["auth_header"]},
    )
    assert res_enable_basic.status_code == 201
    assert res_enable_basic.json()["frequency"] == "weekly"

    # Pro tier (daily allowed)
    t_pro = create_tenant("pro")
    res_pro = t_pro["client"].post(
        "/api/v1/websites",
        json={"domain": "pro-plan.example.com"},
        headers={"Authorization": t_pro["auth_header"]},
    )
    site_pro_id = res_pro.json()["id"]

    res_enable_pro = t_pro["client"].post(
        f"/api/v1/websites/{site_pro_id}/monitoring",
        json={"frequency": "daily"},
        headers={"Authorization": t_pro["auth_header"]},
    )
    assert res_enable_pro.status_code == 201
    assert res_enable_pro.json()["frequency"] == "daily"


# =========================================================================
# TEST 12: Timezone Correctness
# =========================================================================
def test_12_timezone_correctness():
    """Test 12: Scheduled run calculations maintain UTC awareness without timezone drift."""
    now_utc = datetime(2026, 11, 7, 12, 0, 0, tzinfo=timezone.utc)
    
    # Weekly calculation
    next_weekly = calculate_next_scheduled_run(now_utc, "weekly", reference_time=now_utc)
    assert next_weekly.tzinfo is not None
    assert next_weekly == datetime(2026, 11, 14, 12, 0, 0, tzinfo=timezone.utc)

    # Daily calculation
    next_daily = calculate_next_scheduled_run(now_utc, "daily", reference_time=now_utc)
    assert next_daily == datetime(2026, 11, 8, 12, 0, 0, tzinfo=timezone.utc)

    # Overdue alignment: 3 weeks overdue catches up without drift
    overdue_3w = now_utc - timedelta(days=21)
    caught_up = calculate_next_scheduled_run(overdue_3w, "weekly", reference_time=now_utc)
    assert caught_up > now_utc
    # Preserves the exact 12:00:00 UTC time slot
    assert caught_up.hour == 12
    assert caught_up.minute == 0


# =========================================================================
# TEST 13: Long-Running Scan Recovery (No Duplicate Loop)
# =========================================================================
def test_13_long_running_scan_recovery():
    """Test 13: Detects stale execution and recovers safely without runaway duplicate scans."""
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "long-running.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])
    now = datetime.now(timezone.utc)
    stale_start = now - timedelta(minutes=45)

    with TestSyncSessionLocal() as sync_db:
        site = sync_db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True

        hung_scan = Scan(
            id=uuid.uuid4(),
            organization_id=t["org_id"],
            website_id=site_id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="running",
            scan_type="monitoring",
            created_at=stale_start,
            started_at=stale_start,
        )
        sync_db.add(hung_scan)

        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=t["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="running",
            current_execution_id=hung_scan.id,
            last_scan_started_at=stale_start,
            next_run_at=stale_start,
        )
        sync_db.add(mon)
        sync_db.commit()

    # Run recovery watchdog
    recover_stale_scans_task(stale_threshold_minutes=15)

    # Trigger dispatcher immediately: should NOT re-dispatch because recovery scheduled retry into future
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        sched_res = schedule_monitored_scans_task()

    called_ids = [call.args[0] for call in mock_delay.call_args_list if call.args[0] == str(site_id)]
    assert len(called_ids) == 0


# =========================================================================
# TEST 14: Multiple Monitored Websites Batch Processing & Fault Isolation
# =========================================================================
def test_14_multiple_websites():
    """Test 14: Processes 5 websites; 1 failure does not halt or affect remaining 4 websites."""
    t = create_tenant("pro")
    site_ids = []
    for i in range(5):
        res = t["client"].post(
            "/api/v1/websites",
            json={"domain": f"batch-site-{i}.example.com"},
            headers={"Authorization": t["auth_header"]},
        )
        site_ids.append(uuid.UUID(res.json()["id"]))

    past_time = datetime.now(timezone.utc) - timedelta(hours=1)
    with TestSyncSessionLocal() as sync_db:
        for sid in site_ids:
            site = sync_db.execute(select(Website).where(Website.id == sid)).scalar_one()
            site.monitoring_enabled = True
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=sid,
                organization_id=t["org_id"],
                frequency="weekly",
                enabled=True,
                status="active",
                execution_state="idle",
                next_run_at=past_time,
            )
            sync_db.add(mon)
        sync_db.commit()

    dispatched_ids = []

    def fake_delay(website_id_str, *args, **kwargs):
        # Simulate site 2 failing on enqueue (e.g. broker error)
        if website_id_str == str(site_ids[2]):
            raise RuntimeError("Transient Redis connection drop on site 2")
        dispatched_ids.append(website_id_str)

    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=fake_delay):
        sched_res = schedule_monitored_scans_task()

    # The other 4 websites MUST have been dispatched successfully!
    assert str(site_ids[0]) in dispatched_ids
    assert str(site_ids[1]) in dispatched_ids
    assert str(site_ids[3]) in dispatched_ids
    assert str(site_ids[4]) in dispatched_ids
    assert str(site_ids[2]) not in dispatched_ids


# =========================================================================
# TEST 15: End-to-End Three Consecutive Monitoring Cycles Simulation (Phase I)
# =========================================================================
def test_15_e2e_three_consecutive_cycles():
    """
    Simulates 3 consecutive monitoring cycles with shortened test interval:
    Cycle 1: Dispatcher -> Worker -> Scan -> Result stored -> next_run_at advances
    Cycle 2: Fast-forward time -> Dispatcher -> Worker -> Scan -> Result stored -> next_run_at advances
    Cycle 3: Fast-forward time -> Dispatcher -> Worker -> Scan -> Result stored -> next_run_at advances
    Verifies that all 3 completed scans exist in scan history.
    """
    t = create_tenant("pro")
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "e2e-simulation.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    # Configure test interval = 60s
    os.environ["MONITORING_TEST_INTERVAL_SECONDS"] = "60"

    try:
        # Initial: enable monitoring
        t["client"].post(
            f"/api/v1/websites/{site_id}/monitoring",
            json={"frequency": "daily"},
            headers={"Authorization": t["auth_header"]},
        )

        completed_scan_ids = []

        # ================= CYCLE 1 =================
        with TestSyncSessionLocal() as sync_db:
            mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            mon.next_run_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            mon.execution_state = "idle"
            sync_db.commit()

        # Dispatcher runs
        with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
            schedule_monitored_scans_task()
            assert mock_delay.call_count >= 1

        # Worker executes
        cycle1_res = run_monitoring_scan_task(str(site_id))
        assert cycle1_res["status"] == "success"
        completed_scan_ids.append(uuid.UUID(cycle1_res["scan_id"]))

        # ================= CYCLE 2 =================
        with TestSyncSessionLocal() as sync_db:
            mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            # Fast-forward next_run_at to simulate time passing to cycle 2
            mon.next_run_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            mon.execution_state = "idle"
            sync_db.commit()

        with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
            schedule_monitored_scans_task()
            assert mock_delay.call_count >= 1

        cycle2_res = run_monitoring_scan_task(str(site_id))
        assert cycle2_res["status"] == "success"
        completed_scan_ids.append(uuid.UUID(cycle2_res["scan_id"]))

        # ================= CYCLE 3 =================
        with TestSyncSessionLocal() as sync_db:
            mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            mon.next_run_at = datetime.now(timezone.utc) - timedelta(seconds=5)
            mon.execution_state = "idle"
            sync_db.commit()

        with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
            schedule_monitored_scans_task()
            assert mock_delay.call_count >= 1

        cycle3_res = run_monitoring_scan_task(str(site_id))
        assert cycle3_res["status"] == "success"
        completed_scan_ids.append(uuid.UUID(cycle3_res["scan_id"]))

        # ================= VERIFY ALL 3 CYCLES PERSISTED =================
        assert len(completed_scan_ids) == 3
        assert len(set(completed_scan_ids)) == 3  # All distinct scan IDs!

        with TestSyncSessionLocal() as sync_db:
            scans = sync_db.execute(
                select(Scan).where(Scan.website_id == site_id).order_by(Scan.created_at.asc())
            ).scalars().all()

            # Must have at least the 3 completed monitoring scans
            monitoring_scans = [s for s in scans if s.scan_type == "monitoring" and s.status == "completed"]
            assert len(monitoring_scans) >= 3

            # Verify monitoring record state
            mon = sync_db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            assert mon.execution_state == "completed"
            assert mon.status == "active"
            assert mon.last_scan_id == completed_scan_ids[-1]
            assert mon.last_success_at is not None

    finally:
        os.environ.pop("MONITORING_TEST_INTERVAL_SECONDS", None)
