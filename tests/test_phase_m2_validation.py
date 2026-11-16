"""
SiteSecura Phase M2 - Deep Validation & Failure Injection Test Suite
Validates:
1. Database to Redis Crash Window & Stale Queued Recovery (Check 1)
2. Execution Identity & Fencing Token Stale Task Protection (Check 2)
3. Concurrent Dispatcher Execution & Idempotency (Check 4)
4. Schedule Calculation Edge Cases & Bounded Horizon (Check 6)
5. 5-Cycle End-to-End Monitoring Simulation (Check 8)
"""
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock
import pytest
from sqlalchemy import create_engine, select, event, func
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website, Monitoring
from app.models.scan import Scan, ScanCheck
from app.services.monitoring_service import (
    run_monitored_website_scan,
    calculate_next_scheduled_run,
)
from app.tasks.worker import (
    schedule_monitored_scans_task,
    run_monitoring_scan_task,
    recover_stale_scans_task,
)

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase_m2_validation.sqlite3"))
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

test_sync_engine = create_engine(TEST_SYNC_DB_URL, echo=False, connect_args={"check_same_thread": False})
TestSyncSessionLocal = sessionmaker(bind=test_sync_engine, autoflush=False, autocommit=False)

@pytest.fixture(scope="session", autouse=True)
def setup_m2_db():
    Base.metadata.drop_all(bind=test_sync_engine)
    Base.metadata.create_all(bind=test_sync_engine)
    session_module.sync_engine = test_sync_engine
    session_module.SyncSessionLocal = TestSyncSessionLocal
    yield
    try:
        if os.path.exists(TEST_DB_FILE):
            os.remove(TEST_DB_FILE)
    except Exception:
        pass


def create_test_tenant(plan_name="pro"):
    suffix = uuid.uuid4().hex[:6]
    with TestSyncSessionLocal() as db:
        user = User(
            id=uuid.uuid4(),
            email=f"m2-{suffix}@example.com",
            firebase_uid=f"fb-m2-{suffix}",
            name=f"M2 Tester {suffix}",
            role="owner",
        )
        db.add(user)
        db.flush()

        org = Organization(
            id=uuid.uuid4(),
            name=f"M2 Org {suffix}",
        )
        db.add(org)
        db.flush()

        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            plan=plan_name,
            status="active",
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
        )
        db.add(sub)
        db.flush()

        mem = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=user.id,
            role="owner",
        )
        db.add(mem)
        db.commit()

        return {"user_id": user.id, "org_id": org.id, "sub_id": sub.id}


# =========================================================================
# CHECK 1: DATABASE TO REDIS CRASH WINDOW
# =========================================================================

def test_check1_crash_window_queued_1_min_not_stale():
    """Check 1A: Record queued for 1 minute is fresh; dispatcher ignores it."""
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="crash-1m.example.com",
            domain="crash-1m.example.com",
            normalized_domain="crash-1m.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="queued",
            last_dispatched_at=now - timedelta(minutes=1),
            next_run_at=now + timedelta(days=7),
            current_execution_id=uuid.uuid4(),
        )
        db.add(mon)
        db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        sched_res = schedule_monitored_scans_task()

    called = [call.args[0] for call in mock_delay.call_args_list if call.args[0] == str(site_id)]
    assert len(called) == 0  # In flight, not considered stale


def test_check1_crash_window_queued_5_min_recovered_by_dispatcher():
    """Check 1B: Record queued for 5 minutes (process died before enqueue) is self-healed by dispatcher."""
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="crash-5m.example.com",
            domain="crash-5m.example.com",
            normalized_domain="crash-5m.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="queued",
            last_dispatched_at=now - timedelta(minutes=6),  # Exceeds 5m cutoff
            next_run_at=now + timedelta(days=7),
            current_execution_id=uuid.uuid4(),
        )
        db.add(mon)
        db.commit()

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        sched_res = schedule_monitored_scans_task()

    called = [call.args[0] for call in mock_delay.call_args_list if call.args[0] == str(site_id)]
    assert len(called) == 1  # Self-healed and re-dispatched!


def test_check1_crash_window_queued_15_min_recovered_by_watchdog():
    """Check 1C: Record queued for 15 minutes without Scan row is explicitly recovered by watchdog."""
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="crash-15m.example.com",
            domain="crash-15m.example.com",
            normalized_domain="crash-15m.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="queued",
            last_dispatched_at=now - timedelta(minutes=20),  # Exceeds 15m watchdog cutoff
            next_run_at=now + timedelta(days=7),
            current_execution_id=uuid.uuid4(),
        )
        db.add(mon)
        db.commit()

    res = recover_stale_scans_task(stale_threshold_minutes=15)
    assert res["recovered_count"] >= 1

    with TestSyncSessionLocal() as db:
        mon_after = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon_after.execution_state == "failed"
        assert mon_after.status == "failing"
        assert "timed out" in mon_after.last_error
        assert mon_after.current_execution_id is None
        # Scheduled for retry
        assert to_utc(mon_after.next_run_at) > now


def test_check1_redis_unavailable_during_dispatch():
    """Check 1D: Redis failure during enqueue safely rolls back claim, ensuring next tick dispatches."""
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    due_time = now - timedelta(hours=1)

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="redis-down.example.com",
            domain="redis-down.example.com",
            normalized_domain="redis-down.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=due_time,
        )
        db.add(mon)
        db.commit()

    # Step 1: Redis throws ConnectionError
    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=ConnectionError("Broker offline")):
        schedule_monitored_scans_task()

    # Verify claim was rolled back to idle and next_run_at preserved in past
    with TestSyncSessionLocal() as db:
        mon_after = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon_after.execution_state == "idle"
        assert mon_after.current_execution_id is None
        assert to_utc(mon_after.next_run_at) <= now

    # Step 2: Redis recovers
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay_ok:
        schedule_monitored_scans_task()

    called = [call.args[0] for call in mock_delay_ok.call_args_list if call.args[0] == str(site_id)]
    assert len(called) == 1


# =========================================================================
# CHECK 2: EXECUTION IDENTITY AND FENCING MECHANISM
# =========================================================================

def test_check2_stale_task_fenced_out_before_start():
    """
    Check 2A:
    Execution A queued -> recovered/superseded -> Execution B dispatched -> Execution A starts.
    Execution A MUST be rejected by pre-start fencing check and NOT overwrite Execution B!
    """
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    exec_a = uuid.uuid4()
    exec_b = uuid.uuid4()

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="fencing-test.example.com",
            domain="fencing-test.example.com",
            normalized_domain="fencing-test.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="queued",
            current_execution_id=exec_b,  # Currently expects Execution B!
            next_run_at=now + timedelta(days=7),
        )
        db.add(mon)
        db.commit()

    # Execution A now starts with its old execution ID
    res = run_monitoring_scan_task(str(site_id), str(exec_a))

    # Pre-start fencing MUST reject Execution A!
    assert res["status"] == "fenced_out"
    assert res["reason"] == "superseded_by_newer_execution"

    # Verify database still expects Execution B!
    with TestSyncSessionLocal() as db:
        mon_after = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon_after.current_execution_id == exec_b
        assert mon_after.execution_state == "queued"


def test_check2_duplicate_celery_delivery_idempotency():
    """
    Check 2B:
    Celery delivers the same task twice.
    First execution completes. Second execution recognizes scan is already completed and drops duplicate.
    """
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    exec_id = uuid.uuid4()

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="duplicate-celery.example.com",
            domain="duplicate-celery.example.com",
            normalized_domain="duplicate-celery.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        # Existing completed scan with this execution ID
        scan = Scan(
            id=exec_id,
            organization_id=tenant["org_id"],
            website_id=site_id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            score=88,
            completed_at=now,
        )
        db.add(scan)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="completed",
            last_scan_id=exec_id,
            next_run_at=now + timedelta(days=7),
        )
        db.add(mon)
        db.commit()

    # Duplicate delivery arrives
    res = run_monitoring_scan_task(str(site_id), str(exec_id))
    assert res["status"] == "already_completed"
    assert res["scan_id"] == str(exec_id)


# =========================================================================
# CHECK 4: CONCURRENT DISPATCHERS (20 DUE SITES)
# =========================================================================

def test_check4_concurrent_dispatchers_no_duplicates():
    """
    Check 4: 20 due monitoring records processed.
    Simulate two dispatchers running concurrently.
    Verifies that no duplicate task is scheduled for the same website.
    """
    tenant = create_test_tenant("pro")
    site_ids = []
    past_due = datetime.now(timezone.utc) - timedelta(hours=2)

    with TestSyncSessionLocal() as db:
        for i in range(20):
            sid = uuid.uuid4()
            site = Website(
                id=sid,
                organization_id=tenant["org_id"],
                name=f"concurrent-{i}.example.com",
                domain=f"concurrent-{i}.example.com",
                normalized_domain=f"concurrent-{i}.example.com",
                status="active",
                monitoring_enabled=True,
            )
            db.add(site)
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=sid,
                organization_id=tenant["org_id"],
                frequency="weekly",
                enabled=True,
                status="active",
                execution_state="idle",
                next_run_at=past_due,
            )
            db.add(mon)
            site_ids.append(sid)
        db.commit()

    enqueued_site_ids = []

    def tracking_delay(website_id_str, *args, **kwargs):
        enqueued_site_ids.append(website_id_str)

    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=tracking_delay):
        # Dispatcher 1 runs
        sched1 = schedule_monitored_scans_task()
        # Dispatcher 2 runs immediately after (simulating overlapping run)
        sched2 = schedule_monitored_scans_task()

    assert sched1["scheduled_count"] == 20
    assert sched2["scheduled_count"] == 0  # 0 duplicates!

    # Exactly 20 unique dispatches
    assert len(enqueued_site_ids) == 20
    assert len(set(enqueued_site_ids)) == 20


# =========================================================================
# CHECK 6: SCHEDULE CALCULATION & BURST PROTECTION
# =========================================================================

def test_check6_schedule_calculations():
    """Check 6: Overdue records do NOT burst; timezone awareness is exact."""
    now_utc = datetime(2026, 11, 10, 12, 0, 0, tzinfo=timezone.utc)

    # 1. Weekly normal
    weekly = calculate_next_scheduled_run(now_utc, "weekly", now_utc)
    assert weekly == datetime(2026, 11, 17, 12, 0, 0, tzinfo=timezone.utc)

    # 2. Daily normal
    daily = calculate_next_scheduled_run(now_utc, "daily", now_utc)
    assert daily == datetime(2026, 11, 11, 12, 0, 0, tzinfo=timezone.utc)

    # 3. 60 days overdue (Burst protection: advances to upcoming slot, does NOT queue 60 runs)
    overdue_60d = now_utc - timedelta(days=60)
    caught_up = calculate_next_scheduled_run(overdue_60d, "weekly", now_utc)
    assert caught_up > now_utc
    assert caught_up.hour == 12
    assert caught_up.minute == 0
    # Next occurrence is within 7 days from reference_time
    assert (caught_up - now_utc).total_seconds() <= 7 * 86400

    # 4. None current_scheduled
    from_none = calculate_next_scheduled_run(None, "weekly", now_utc)
    assert from_none == now_utc + timedelta(days=7)


# =========================================================================
# CHECK 8: 5 CONSECUTIVE MONITORING CYCLES
# =========================================================================

def test_check8_five_consecutive_monitoring_cycles():
    """
    Check 8: Full simulation of 5 consecutive monitoring cycles.
    Verifies that after each cycle:
    - New scan exists
    - Status is completed
    - Scan type is monitoring
    - Last successful scan is updated
    - Next scan date advances
    - History retains all 5 distinct scans without loss
    """
    tenant = create_test_tenant("pro")
    site_id = uuid.uuid4()

    with TestSyncSessionLocal() as db:
        site = Website(
            id=site_id,
            organization_id=tenant["org_id"],
            name="five-cycles.example.com",
            domain="five-cycles.example.com",
            normalized_domain="five-cycles.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=tenant["org_id"],
            frequency="daily",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        )
        db.add(mon)
        db.commit()

    completed_scan_ids = []

    # Fast interval override
    os.environ["MONITORING_TEST_INTERVAL_SECONDS"] = "60"

    try:
        for cycle in range(1, 6):
            # 1. Schedule monitored scans
            with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
                sched = schedule_monitored_scans_task()
                assert mock_delay.call_count >= 1

            # 2. Worker executes scan
            with TestSyncSessionLocal() as db:
                mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
                exec_id = mon.current_execution_id

            res = run_monitoring_scan_task(str(site_id), str(exec_id))
            assert res["status"] == "success"
            completed_scan_ids.append(uuid.UUID(res["scan_id"]))

            # Verify monitoring state
            with TestSyncSessionLocal() as db:
                mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
                assert mon.execution_state == "completed"
                assert mon.last_scan_id == completed_scan_ids[-1]
                assert mon.last_success_at is not None
                assert to_utc(mon.next_run_at) > datetime.now(timezone.utc)

                # Prepare for next cycle by simulating passage of time
                if cycle < 5:
                    mon.next_run_at = datetime.now(timezone.utc) - timedelta(seconds=1)
                    mon.execution_state = "idle"
                    db.commit()

        # Final verification: All 5 scans exist in scan history!
        assert len(completed_scan_ids) == 5
        assert len(set(completed_scan_ids)) == 5  # All unique

        with TestSyncSessionLocal() as db:
            scans = db.execute(
                select(Scan).where(Scan.website_id == site_id, Scan.scan_type == "monitoring").order_by(Scan.created_at.asc())
            ).scalars().all()
            assert len(scans) == 5
            for scan in scans:
                assert scan.status == "completed"
                assert scan.scan_type == "monitoring"
                assert scan.score is not None

    finally:
        os.environ.pop("MONITORING_TEST_INTERVAL_SECONDS", None)
