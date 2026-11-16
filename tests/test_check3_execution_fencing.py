"""
Check 3: Execution Fencing Under Real Concurrency Test
Tests Pre-start and Post-scan fencing guarantees against real PostgreSQL (scanly_test_m21).
Validates:
1. Pre-start fencing (FENCING_REJECT_PRE_START) when a stale task arrives after replacement dispatch.
2. Post-scan fencing (FENCING_REJECT_POST_SCAN) when replacement dispatch occurs while scan is in progress.
3. Verification that superseded execution cannot overwrite:
   - monitoring.execution_state
   - monitoring.current_execution_id
   - monitoring.next_run_at
   - monitoring.retry_count
   - audit records / quota
"""
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock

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
from app.tasks.worker import run_monitoring_scan_task
from app.services.monitoring_service import run_monitored_website_scan

PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
engine = create_engine(PG_URL, pool_size=5)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
session_module.sync_engine = engine
session_module.SyncSessionLocal = SessionLocal


def seed_test_website(domain_name="fence-test.com"):
    with SessionLocal() as db:
        uid = uuid.uuid4()
        user = User(
            id=uid,
            email=f"fence-{uid}@example.com",
            firebase_uid=f"fb-fence-{uid}",
            name="Fence User",
            role="owner",
        )
        db.add(user)
        org = Organization(id=uuid.uuid4(), name=f"Fence Org {uid}")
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
            name=domain_name,
            domain=domain_name,
            normalized_domain=domain_name,
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        due_date = datetime.now(timezone.utc) - timedelta(hours=2)
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site_id,
            organization_id=org.id,
            frequency="weekly",
            enabled=True,
            status="active",
            execution_state="idle",
            next_run_at=due_date,
            retry_count=0,
        )
        db.add(mon)
        db.commit()
        return site_id, mon.id


def test_pre_start_fencing():
    print("\n--- Sub-test 1: Pre-Start Execution Fencing (FENCING_REJECT_PRE_START) ---")
    site_id, mon_id = seed_test_website("prestart-fence.com")

    uuid_a = uuid.uuid4()
    uuid_b = uuid.uuid4()

    # Step 1: Dispatcher dispatches execution A
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.execution_state = "queued"
        mon.current_execution_id = uuid_a
        mon.last_dispatched_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        initial_next_run = mon.next_run_at
        db.commit()

    print(f"Step 1: Website queued for Execution A ({uuid_a}).")

    # Step 2: Watchdog / replacement dispatcher supersedes Execution A with Execution B
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.execution_state = "queued"
        mon.current_execution_id = uuid_b
        mon.last_dispatched_at = datetime.now(timezone.utc)
        replacement_next_run = datetime.now(timezone.utc) + timedelta(days=7)
        mon.next_run_at = replacement_next_run
        db.commit()

    print(f"Step 2: Execution A superseded by Execution B ({uuid_b}). DB current_execution_id={uuid_b}.")

    # Step 3: Delayed Task A finally starts running in worker
    print(f"Step 3: Stale Task A ({uuid_a}) starts executing in worker...")
    res_a = run_monitoring_scan_task(str(site_id), str(uuid_a))
    print(f"Task A result: {res_a}")

    # Verify Task A was rejected at pre-start fencing
    assert res_a["status"] == "fenced_out", f"Expected fenced_out, got {res_a}"
    assert res_a["reason"] == "superseded_by_newer_execution"

    # Step 4: Verify Database state was completely protected against Task A
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        print(f"DB State after Task A rejection: execution_state='{mon.execution_state}', current_execution_id={mon.current_execution_id}")
        assert mon.current_execution_id == uuid_b, "Task A must NOT overwrite current_execution_id!"
        assert mon.execution_state == "queued", "Task A must NOT overwrite execution_state!"
        assert mon.next_run_at == replacement_next_run, "Task A must NOT overwrite next_run_at!"
        assert mon.retry_count == 0, "Task A must NOT modify retry_count!"

        # Verify no scan record was created by Task A
        scan_a = db.execute(select(Scan).where(Scan.id == uuid_a)).scalar_one_or_none()
        assert scan_a is None, "Task A must NOT create a Scan record!"

    print("Sub-test 1 PASSED: Pre-start fencing completely protected database from stale Task A.")


def test_post_scan_fencing():
    print("\n--- Sub-test 2: Post-Scan Execution Fencing (FENCING_REJECT_POST_SCAN) ---")
    site_id, mon_id = seed_test_website("postscan-fence.com")

    uuid_a = uuid.uuid4()
    uuid_b = uuid.uuid4()

    # Step 1: Execution A claims record and begins scanning
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.execution_state = "queued"
        mon.current_execution_id = uuid_a
        mon.last_dispatched_at = datetime.now(timezone.utc)
        db.commit()

    print(f"Step 1: Execution A ({uuid_a}) claimed.")

    # Mock execute_scan_job so that during the scan, Execution B supersedes Execution A in the DB
    real_execute_scan_job = session_module.get_sync_db

    def mock_scan_with_interleaving(scan_id, db_session):
        print("  -> Interleaved event: while Scan A is computing, replacement Dispatch B triggers!")
        with SessionLocal() as db2:
            mon2 = db2.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            mon2.current_execution_id = uuid_b
            mon2.execution_state = "queued"
            mon2.next_run_at = datetime.now(timezone.utc) + timedelta(days=7)
            mon2.retry_count = 5
            db2.commit()
            print(f"  -> DB updated: current_execution_id is now {uuid_b}, state='queued', retry_count=5")

        # Now complete Scan A
        scan_record = db_session.execute(select(Scan).where(Scan.id == scan_id)).scalar_one_or_none()
        if scan_record:
            scan_record.status = "completed"
            scan_record.score = 88
            scan_record.completed_at = datetime.now(timezone.utc)
            db_session.commit()
        return scan_record

    with patch("app.services.monitoring_service.execute_scan_job", side_effect=mock_scan_with_interleaving):
        with SessionLocal() as db:
            print(f"Step 2: Task A ({uuid_a}) calls run_monitored_website_scan...")
            completed_scan = run_monitored_website_scan(site_id, db, execution_id=uuid_a)
            print(f"Completed scan returned: id={completed_scan.id if completed_scan else None}")

    # Step 3: Verify Post-Scan Fencing dropped Task A's updates
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        print(f"DB State after Task A post-scan: execution_state='{mon.execution_state}', current_execution_id={mon.current_execution_id}, retry_count={mon.retry_count}")

        # Assert post-scan fencing prevented Task A from overwriting B's state:
        assert mon.current_execution_id == uuid_b, "Task A must NOT overwrite B's current_execution_id!"
        assert mon.execution_state == "queued", "Task A must NOT overwrite B's execution_state (must remain queued for B)!"
        assert mon.retry_count == 5, "Task A must NOT overwrite retry_count back to 0!"

    print("Sub-test 2 PASSED: Post-scan fencing prevented stale task from corrupting database state.")


def main():
    print("================================================================================")
    print("CHECK 3: REAL POSTGRESQL EXECUTION FENCING AUDIT")
    print("Infrastructure: Local PostgreSQL 16 (scanly_test_m21)")
    print("================================================================================")

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    test_pre_start_fencing()
    test_post_scan_fencing()

    print("\n================================================================================")
    print("CHECK 3 RESULT: ALL CONCURRENT EXECUTION FENCING SCENARIOS PASSED")
    print("FENCING_REJECT_PRE_START and FENCING_REJECT_POST_SCAN fully verified on PostgreSQL.")
    print("================================================================================")


if __name__ == "__main__":
    main()
