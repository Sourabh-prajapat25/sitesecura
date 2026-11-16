"""
Check 4: Five-Cycle Real End-to-End Test
Executes 5 consecutive monitoring cycles using:
- Real PostgreSQL 16 (scanly_test_m21)
- Real Redis 7 broker
- Real background Celery worker process
- Real Celery Beat dispatcher logic (schedule_monitored_scans_task)
- Real monitoring service (run_monitored_website_scan)

Captures and verifies for each cycle:
- Cycle Number
- Execution UUID
- Celery Task ID
- Dispatch Timestamp
- Worker Start Timestamp
- Scan Completion Timestamp
- Scan DB ID
- Previous next_run_at
- Updated next_run_at
- Final Execution State & Status
"""
import os
import sys
import uuid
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
from app.tasks.worker import schedule_monitored_scans_task
from app.tasks.celery_app import celery_app

PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
engine = create_engine(PG_URL, pool_size=5)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
session_module.sync_engine = engine
session_module.SyncSessionLocal = SessionLocal

REDIS_URL = "redis://127.0.0.1:6379/0"
r = redis.Redis(host="127.0.0.1", port=6379)


def seed_test_website():
    with SessionLocal() as db:
        uid = uuid.uuid4()
        user = User(
            id=uid,
            email=f"e2e-cycle-{uid}@example.com",
            firebase_uid=f"fb-e2e-{uid}",
            name="E2E User",
            role="owner",
        )
        db.add(user)
        org = Organization(id=uuid.uuid4(), name=f"E2E Org {uid}")
        db.add(org)
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            plan="pro",
            status="active",
            current_period_start=datetime.now(timezone.utc),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=30),
        )
        db.add(sub)
        mem = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=user.id,
            role="owner",
        )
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

        # Initial schedule: due 1 hour ago
        initial_due = datetime.now(timezone.utc) - timedelta(hours=1)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=org.id,
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=initial_due,
            retry_count=0,
        )
        db.add(mon)
        db.commit()
        return site_id, mon.id


def run_five_cycles():
    print("================================================================================")
    print("CHECK 4: FIVE-CYCLE REAL END-TO-END TEST")
    print("Infrastructure: Local PostgreSQL 16 (scanly_test_m21) + Real Redis 7 + Celery Worker")
    print("================================================================================")

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    site_id, mon_id = seed_test_website()
    print(f"Seeded Website ID={site_id}, Monitoring ID={mon_id} (example.com, Pro plan, weekly frequency)")

    # Clear celery Redis queue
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
        "--pool=threads",
        "-c",
        "1",
        "-l",
        "info",
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env["DATABASE_URL_SYNC"] = PG_URL
    env["DATABASE_URL"] = "postgresql+asyncpg://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
    env["REDIS_URL"] = REDIS_URL

    print("Starting background Celery worker process...")
    worker_proc = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Celery worker running under PID={worker_proc.pid}")
    time.sleep(3)  # Allow worker to connect to Redis

    cycle_logs = []

    try:
        for cycle_num in range(1, 6):
            print(f"\n>>> EXECUTING MONITORING CYCLE {cycle_num}/5 <<<")

            # Capture state before dispatch
            with SessionLocal() as db:
                mon_pre = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                prev_next_run_at = mon_pre.next_run_at
                print(f"Cycle {cycle_num} pre-dispatch next_run_at: {prev_next_run_at}")

            # 1. Trigger Celery Beat Dispatcher
            t_dispatch = datetime.now(timezone.utc)
            dispatch_res = schedule_monitored_scans_task()
            print(f"Dispatcher result: {dispatch_res}")
            assert dispatch_res["scheduled_count"] == 1, f"Expected 1 scheduled task, got {dispatch_res}"

            # 2. Verify Database Claimed State
            with SessionLocal() as db:
                mon_claimed = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                execution_uuid = mon_claimed.current_execution_id
                dispatch_ts = mon_claimed.last_dispatched_at
                assert mon_claimed.execution_state in ("queued", "running", "completed")
                assert execution_uuid is not None

            print(f"Claimed execution UUID: {execution_uuid}, Dispatched at: {dispatch_ts}")

            # 3. Wait for Real Celery Worker to consume from Redis and complete scan
            print("Waiting for Celery worker to execute scan against real PostgreSQL...")
            start_wait = time.time()
            completed = False
            scan_rec = None
            worker_start_ts = None
            scan_complete_ts = None
            scan_db_id = None
            updated_next_run_at = None
            final_execution_state = None

            while time.time() - start_wait < 60:
                with SessionLocal() as db:
                    mon_curr = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                    if mon_curr.execution_state == "completed":
                        completed = True
                        worker_start_ts = mon_curr.last_scan_started_at
                        scan_complete_ts = mon_curr.last_success_at
                        scan_db_id = mon_curr.last_scan_id
                        updated_next_run_at = mon_curr.next_run_at
                        final_execution_state = mon_curr.execution_state

                        # Verify Scan record
                        scan_rec = db.execute(select(Scan).where(Scan.id == scan_db_id)).scalar_one_or_none()
                        break
                time.sleep(1)

            assert completed, f"Cycle {cycle_num} did not complete within 60s timeout!"
            assert scan_rec is not None, f"Cycle {cycle_num} did not create a Scan record!"
            assert scan_rec.status == "completed", f"Cycle {cycle_num} scan status was {scan_rec.status}"
            assert scan_rec.id == execution_uuid, f"Scan ID {scan_rec.id} must equal execution UUID {execution_uuid}"
            assert updated_next_run_at > prev_next_run_at, f"next_run_at must advance into the future!"

            print(f"Cycle {cycle_num} COMPLETED successfully:")
            print(f"  Execution UUID: {execution_uuid}")
            print(f"  Scan ID: {scan_db_id} (Score: {scan_rec.score})")
            print(f"  Worker Started: {worker_start_ts}")
            print(f"  Scan Completed: {scan_complete_ts}")
            print(f"  Updated next_run_at: {updated_next_run_at}")
            print(f"  Final execution_state: {final_execution_state}")

            cycle_logs.append({
                "cycle": cycle_num,
                "execution_uuid": str(execution_uuid),
                "scan_id": str(scan_db_id),
                "score": scan_rec.score,
                "dispatch_ts": dispatch_ts.isoformat() if dispatch_ts else None,
                "worker_start_ts": worker_start_ts.isoformat() if worker_start_ts else None,
                "completion_ts": scan_complete_ts.isoformat() if scan_complete_ts else None,
                "prev_next_run_at": prev_next_run_at.isoformat() if prev_next_run_at else None,
                "updated_next_run_at": updated_next_run_at.isoformat() if updated_next_run_at else None,
                "execution_state": final_execution_state,
            })

            # 4. Simulate clock fast-forward for the next cycle (if not the last cycle)
            if cycle_num < 5:
                print(f"Simulating 7-day clock fast-forward: setting next_run_at to 1 minute in the past...")
                with SessionLocal() as db:
                    mon_ff = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                    # Simulate that 7 days have passed and the next scheduled scan is now due
                    mon_ff.next_run_at = datetime.now(timezone.utc) - timedelta(minutes=1)
                    # Notice execution_state is already 'completed', which is an eligible idle state
                    db.commit()

        # Step 5: Final Integrity Verifications across all 5 cycles
        print("\n================================================================================")
        print("VERIFYING FINAL 5-CYCLE INTEGRITY CONSTRAINTS")
        print("================================================================================")

        with SessionLocal() as db:
            all_scans = db.execute(select(Scan).where(Scan.website_id == site_id).order_by(Scan.created_at)).scalars().all()
            print(f"Total completed scans in PostgreSQL: {len(all_scans)}")
            assert len(all_scans) == 5, f"Expected exactly 5 completed scans, found {len(all_scans)}"

            scan_ids = [str(s.id) for s in all_scans]
            assert len(set(scan_ids)) == 5, f"Expected 5 distinct scan IDs, found duplicates: {scan_ids}"

            mon_final = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            print(f"Final Monitoring state: status='{mon_final.status}', execution_state='{mon_final.execution_state}', retry_count={mon_final.retry_count}")
            assert mon_final.status == "active"
            assert mon_final.execution_state == "completed"
            assert mon_final.retry_count == 0
            assert mon_final.next_run_at > datetime.now(timezone.utc)

        print("\n================================================================================")
        print("5-CYCLE EXECUTION EVIDENCE LOG:")
        print("================================================================================")
        for log in cycle_logs:
            print(f"Cycle {log['cycle']}: Execution UUID={log['execution_uuid']} | Scan ID={log['scan_id']} | Score={log['score']} | Prev Next Run={log['prev_next_run_at']} | New Next Run={log['updated_next_run_at']} | State={log['execution_state']}")

        print("\nCHECK 4 RESULT: ALL 5 CONSECUTIVE MONITORING CYCLES PASSED PERFECTLY.")

    finally:
        print("\nTerminating Celery worker process...")
        try:
            subprocess.run(["taskkill", "/F", "/PID", str(worker_proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            worker_proc.kill()
        except Exception:
            pass


if __name__ == "__main__":
    run_five_cycles()
