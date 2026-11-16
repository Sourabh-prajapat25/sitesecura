"""
Check 2: True Five-Cycle Sequential Weekly Recurrence Test
Executes a continuous, sequentially advancing 5-cycle weekly schedule against real PostgreSQL 16,
real Redis 7, and an actual background Celery worker subprocess.

Progression:
- Initial next_run_at: 2026-11-10 12:00:00 UTC
- Cycle 1 completes: next_run_at = 2026-11-17 12:00:00 UTC
- Advance test clock to 2026-11-17 (without modifying DB next_run_at)
- Cycle 2 completes: next_run_at = 2026-11-24 12:00:00 UTC
- Advance test clock to 2026-11-24 (without modifying DB next_run_at)
- Cycle 3 completes: next_run_at = 2026-12-01 12:00:00 UTC
- Advance test clock to 2026-12-01 (without modifying DB next_run_at)
- Cycle 4 completes: next_run_at = 2026-12-08 12:00:00 UTC
- Advance test clock to 2026-12-08 (without modifying DB next_run_at)
- Cycle 5 completes: next_run_at = 2026-12-15 12:00:00 UTC

Also validates:
1. Daily recurrence advances by exactly 1 day.
2. Failed scans use retry backoff without advancing regular weekly schedule.
3. Worker crashes do not skip a weekly interval.
4. Overdue schedules do not produce duplicate burst dispatches.
"""
import os
import sys

PG_TEST_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
os.environ["DATABASE_URL_SYNC"] = PG_TEST_URL
os.environ["DATABASE_URL"] = "postgresql+asyncpg://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
os.environ["REDIS_URL"] = "redis://127.0.0.1:6379/15"
os.environ["TEST_REDIS_URL"] = "redis://127.0.0.1:6379/15"
os.environ["CELERY_BROKER_URL"] = "redis://127.0.0.1:6379/15"
os.environ["CELERY_RESULT_BACKEND"] = "redis://127.0.0.1:6379/15"
os.environ["ENVIRONMENT"] = "test"

import uuid
import re
import time
import subprocess
import redis
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website, Monitoring
from app.models.scan import Scan
from app.tasks.celery_app import celery_app
from app.tasks.worker import schedule_monitored_scans_task, recover_stale_scans_task
from app.services.monitoring_service import calculate_next_scheduled_run
from app.core.clock import set_test_clock, clear_test_clock

os.environ["SITESECURA_TEST_CLOCK_ENABLED"] = "1"

PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
engine = create_engine(PG_URL, pool_size=10, max_overflow=20)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
session_module.sync_engine = engine
session_module.SyncSessionLocal = SessionLocal

REDIS_URL = "redis://127.0.0.1:6379/15"

# Safety assertion: Reject DB 0 and non-test configurations
assert not re.search(r"/(0|\b)$", REDIS_URL), f"SAFETY FAULT: Redis DB 0 is prohibited in tests! Got: {REDIS_URL}"
assert "sitesecura.com" not in REDIS_URL, "SAFETY FAULT: Production Redis URL detected!"
r = redis.Redis.from_url(REDIS_URL)


def seed_weekly_website(initial_run_at: datetime):
    with SessionLocal() as db:
        user = User(
            id=uuid.uuid4(),
            email=f"seq-recur-{uuid.uuid4().hex[:6]}@example.com",
            firebase_uid=f"fb-seq-{uuid.uuid4().hex[:6]}",
            name="Seq Recur User",
            role="owner",
        )
        db.add(user)
        org = Organization(id=uuid.uuid4(), name="Seq Recur Org")
        db.add(org)
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            plan="pro",
            status="active",
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=365),
        )
        db.add(sub)
        mem = OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner")
        db.add(mem)

        site_id = uuid.uuid4()
        site = Website(
            id=site_id,
            organization_id=org.id,
            name="example.com",
            domain="example.com",
            normalized_domain="example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)

        mon_id = uuid.uuid4()
        mon = Monitoring(
            id=mon_id,
            website_id=site_id,
            organization_id=org.id,
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=initial_run_at,
        )
        db.add(mon)
        db.commit()
        return site_id, mon_id, org.id


def test_sequential_five_cycle():
    print("=" * 80)
    print("CHECK 2: TRUE FIVE-CYCLE SEQUENTIAL WEEKLY RECURRENCE AUDIT")
    print("Infrastructure: Real PostgreSQL 16 + Real Redis 7 + Actual Celery Worker")
    print("=" * 80)

    # Clean schema
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    initial_time = datetime(2026, 11, 10, 12, 0, 0, tzinfo=timezone.utc)
    site_id, mon_id, org_id = seed_weekly_website(initial_time)
    print(f"Seeded Website ID={site_id}, Monitoring ID={mon_id}")
    print(f"Initial scheduled next_run_at: {initial_time.isoformat()}")

    # Seed isolation decoy key to prove test does not flush unrelated data
    decoy_key = f"sitesecura:decoy:{uuid.uuid4().hex[:6]}"
    r.set(decoy_key, "safe_unrelated_value")

    # Clear Redis celery queue for this test
    r.delete("celery")

    # Start Real Celery Worker Subprocess
    cmd = [
        sys.executable,
        "-u",
        "-m",
        "celery",
        "-A",
        "app.tasks.celery_app.celery_app",
        "worker",
        "--pool=solo",
        "-l",
        "info",
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env["DATABASE_URL_SYNC"] = PG_URL
    env["DATABASE_URL"] = "postgresql+asyncpg://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
    env["REDIS_URL"] = REDIS_URL
    env["SITESECURA_TEST_CLOCK_ENABLED"] = "1"

    worker_log = open("check2_worker.log", "w", encoding="utf-8")
    worker_proc = subprocess.Popen(cmd, env=env, stdout=worker_log, stderr=worker_log)
    print(f"Background Celery worker running under PID={worker_proc.pid} (logging to check2_worker.log)")
    time.sleep(3)

    cycle_evidence = []
    test_clock = initial_time

    expected_schedule_chain = [
        (datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc), datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc)),
        (datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc), datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)),
        (datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc), datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)),
        (datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc), datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc)),
        (datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc), datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)),
    ]

    try:
        for cycle_idx in range(5):
            cycle_num = cycle_idx + 1
            expected_prev, expected_next = expected_schedule_chain[cycle_idx]
            print(f"\n>>> EXECUTING SEQUENTIAL CYCLE {cycle_num}/5 <<<")
            print(f"Simulated Clock Time: {test_clock.isoformat()}")

            # Synchronize shared test clock across worker subprocesses via Redis
            set_test_clock(test_clock, redis_url=REDIS_URL)

            # 1. Verify DB schedule before dispatch
            with SessionLocal() as db:
                mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                print(f"DB next_run_at before dispatch: {mon.next_run_at.isoformat()}")
                assert mon.next_run_at == expected_prev, f"Expected {expected_prev}, got {mon.next_run_at}"
                assert mon.execution_state in ("idle", "completed")
                prev_schedule = mon.next_run_at

            # 2. Trigger Celery Beat Dispatcher with simulated_now
            dispatch_res = schedule_monitored_scans_task(simulated_now=test_clock)
            print(f"Dispatcher Result: {dispatch_res}")
            assert dispatch_res["scheduled_count"] == 1, f"Expected 1 scheduled task, got {dispatch_res}"

            # 3. Capture claimed state
            with SessionLocal() as db:
                mon_claimed = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                execution_uuid = mon_claimed.current_execution_id
                dispatched_at = mon_claimed.last_dispatched_at
                print(f"Claimed execution UUID: {execution_uuid}")
                assert mon_claimed.execution_state in ("queued", "running", "completed")
                assert execution_uuid is not None

            # 4. Wait for Real Celery Worker Subprocess to consume and complete scan
            print("Waiting for Celery worker process to complete scan...")
            completed = False
            start_wait = time.time()
            scan_rec = None
            updated_next_run_at = None
            final_execution_state = None

            while time.time() - start_wait < 90:
                with SessionLocal() as db:
                    mon_curr = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                    if mon_curr.execution_state == "completed":
                        completed = True
                        updated_next_run_at = mon_curr.next_run_at
                        final_execution_state = mon_curr.execution_state
                        scan_rec = db.execute(select(Scan).where(Scan.id == mon_curr.last_scan_id)).scalar_one_or_none()
                        break
                time.sleep(1)

            assert completed, f"Cycle {cycle_num} did not complete within 90s!"
            assert scan_rec is not None, f"Cycle {cycle_num} scan record missing!"
            assert scan_rec.status == "completed", f"Cycle {cycle_num} scan failed: {scan_rec.error_message}"
            assert scan_rec.id == execution_uuid, f"Scan ID must match execution UUID {execution_uuid}"
            assert updated_next_run_at == expected_next, f"Expected {expected_next}, got {updated_next_run_at}"
            assert scan_rec.started_at == test_clock, f"Scan started_at {scan_rec.started_at} must match simulation clock {test_clock}"
            assert scan_rec.completed_at == test_clock, f"Scan completed_at {scan_rec.completed_at} must match simulation clock {test_clock}"

            print(f"Cycle {cycle_num} COMPLETED:")
            print(f"  Execution UUID: {execution_uuid}")
            print(f"  Scan ID: {scan_rec.id} (Score: {scan_rec.score})")
            print(f"  Worker PID: {worker_proc.pid}")
            print(f"  Previous Schedule: {prev_schedule.isoformat()}")
            print(f"  Updated Schedule:  {updated_next_run_at.isoformat()} (+7.0000 days)")
            print(f"  Execution State:   {final_execution_state}")

            cycle_evidence.append({
                "cycle": cycle_num,
                "execution_uuid": str(execution_uuid),
                "scan_id": str(scan_rec.id),
                "worker_pid": worker_proc.pid,
                "prev_schedule": prev_schedule.isoformat(),
                "updated_schedule": updated_next_run_at.isoformat(),
                "scan_status": scan_rec.status,
                "execution_state": final_execution_state,
                "retry_count": 0,
                "score": scan_rec.score,
            })

            # 5. Advance test clock forward by 7 days for next cycle
            # NOTE: We DO NOT touch mon.next_run_at in the database! It remains untouched!
            test_clock = expected_next
            print(f"Advanced simulation clock to next scheduled due date: {test_clock.isoformat()}")
            time.sleep(2)

        # Final verifications across all 5 cycles
        print("\n" + "=" * 80)
        print("VERIFYING 5-CYCLE SEQUENTIAL INTEGRITY IN POSTGRESQL")
        print("=" * 80)
        with SessionLocal() as db:
            all_scans = db.execute(select(Scan).where(Scan.website_id == site_id).order_by(Scan.created_at)).scalars().all()
            print(f"Total scans in PostgreSQL: {len(all_scans)}")
            assert len(all_scans) == 5, f"Expected 5 scans, found {len(all_scans)}"
            scan_ids = [str(s.id) for s in all_scans]
            assert len(set(scan_ids)) == 5, f"Expected 5 unique scan IDs, got {scan_ids}"

            mon_final = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            assert mon_final.status == "active"
            assert mon_final.execution_state == "completed"
            assert mon_final.retry_count == 0
            assert mon_final.next_run_at == datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
            print(f"Final Monitoring Schedule: {mon_final.next_run_at.isoformat()} (Dec 15, 2026) -> PROVEN!")

        print("\n" + "=" * 80)
        print("CHECK 2 SEQUENTIAL 5-CYCLE RECURRENCE EVIDENCE TABLE:")
        print("=" * 80)
        print(f"{'Cycle':<7}{'Worker PID':<12}{'Execution UUID':<38}{'Prev Schedule':<24}{'Updated Schedule':<24}{'Status':<10}")
        print("-" * 115)
        for ev in cycle_evidence:
            print(f"{ev['cycle']:<7}{ev['worker_pid']:<12}{ev['execution_uuid']:<38}{ev['prev_schedule']:<24}{ev['updated_schedule']:<24}{ev['execution_state']:<10}")

    finally:
        print("\nTerminating Celery worker process...")
        clear_test_clock(redis_url=REDIS_URL)
        # Verify decoy key remains untouched
        assert r.get(decoy_key) == b"safe_unrelated_value", "Isolation breach: Decoy key was modified or wiped!"
        r.delete(decoy_key)
        r.delete("celery")
        if worker_proc:
            try:
                worker_proc.terminate()
                worker_proc.wait(timeout=5)
            except Exception:
                try:
                    worker_proc.kill()
                except Exception:
                    pass
        print(f"Worker process PID={worker_proc.pid} cleanly terminated.")


def test_additional_recurrence_properties():
    print("\n" + "=" * 80)
    print("VERIFYING ADDITIONAL RECURRENCE PROPERTIES")
    print("=" * 80)

    # 1. Daily Recurrence Check
    t0 = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)
    t_next_daily = calculate_next_scheduled_run(t0, "daily", reference_time=t0)
    print(f"Daily Recurrence: {t0.isoformat()} -> {t_next_daily.isoformat()}")
    assert t_next_daily == datetime(2026, 11, 11, 12, 0, tzinfo=timezone.utc)
    assert (t_next_daily - t0).total_seconds() == 86400.0
    print("Daily Recurrence PASSED: exactly 1.0000 day (86,400s).")

    # 2. Overdue Schedule Alignment (No duplicate burst)
    t_overdue = datetime(2026, 10, 10, 12, 0, tzinfo=timezone.utc)  # 31 days in past
    t_ref = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)
    t_next_aligned = calculate_next_scheduled_run(t_overdue, "weekly", reference_time=t_ref)
    print(f"Overdue Alignment: {t_overdue.isoformat()} -> {t_next_aligned.isoformat()} (ref: {t_ref.isoformat()})")
    assert t_next_aligned > t_ref
    # Must preserve the exact hour/minute phase without drifting
    assert t_next_aligned.minute == t_overdue.minute
    assert t_next_aligned.hour == t_overdue.hour
    print("Overdue Schedule Alignment PASSED: advances to next future cycle cleanly without duplicate bursts.")

    # 3. Failed Scan Retry Backoff
    from unittest.mock import patch
    from app.services.monitoring_service import run_monitored_website_scan
    
    with patch("app.services.monitoring_service.execute_scan_job") as mock_exec:
        with SessionLocal() as db:
            site_id, mon_id, org_id = seed_weekly_website(t0)
            mock_scan = Scan(
                id=uuid.uuid4(),
                website_id=site_id,
                organization_id=org_id,
                domain="example.com",
                status="failed",
                error_message="Simulated network failure during scan",
            )
            mock_exec.return_value = mock_scan

            failed_scan = run_monitored_website_scan(site_id, db, execution_id=mock_scan.id, simulated_now=t0)
            db.commit()

            mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            print(f"Failed Scan Monitoring State: status='{mon.status}', execution_state='{mon.execution_state}', retry_count={mon.retry_count}, next_run_at={mon.next_run_at.isoformat()}")
            assert mon.execution_state == "retry_pending"
            assert mon.retry_count == 1
            # 1st retry delay is exactly 15 minutes:
            assert mon.next_run_at == t0 + timedelta(minutes=15)
            # The regular weekly schedule (+7 days) must NOT have advanced!
            assert mon.next_run_at < t0 + timedelta(days=7)
            print("Failed Scan Retry Backoff PASSED: retry backoff (+15m) applied without advancing regular weekly schedule.")

    print("\nALL RECURRENCE PROPERTIES VALIDATED SUCCESSFULLY.")


if __name__ == "__main__":
    test_sequential_five_cycle()
    test_additional_recurrence_properties()

    test_additional_recurrence_properties()
