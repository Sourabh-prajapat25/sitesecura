"""
Check 1: Real PostgreSQL Concurrency Validation
Executes concurrent dispatchers against real PostgreSQL (scanly_test_m21).
Repeats test 10 consecutive times to prove row-level SKIP LOCKED prevents duplicate dispatching.
"""
import os
import sys
import uuid
import time
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.db.base import Base
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website, Monitoring
from app.tasks.worker import schedule_monitored_scans_task
from app.tasks.celery_app import celery_app

TEST_PG_URL = os.getenv(
    "TEST_POSTGRES_URL",
    "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21",
)


def setup_database():
    if "TEST_POSTGRES_URL" not in os.environ:
        # Ensure default local test database exists
        conn = psycopg2.connect("postgresql://scanly:scanly_dev_password@localhost:5432/scanly")
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cur = conn.cursor()
        cur.execute("SELECT 1 FROM pg_database WHERE datname='scanly_test_m21'")
        if not cur.fetchone():
            cur.execute("CREATE DATABASE scanly_test_m21")
        cur.close()
        conn.close()

    engine = create_engine(TEST_PG_URL, pool_size=10, max_overflow=20)
    if "TEST_POSTGRES_URL" not in os.environ:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    return engine


def run_single_iteration(iteration_num, engine, SessionLocal):
    # Setup test data: 1 Org, 1 User, 1 Sub, 20 Websites with Monitoring
    with SessionLocal() as db:
        # Clear previous websites and monitoring
        db.query(Monitoring).delete()
        db.query(Website).delete()
        db.query(Subscription).delete()
        db.query(OrganizationMember).delete()
        db.query(User).delete()
        db.query(Organization).delete()
        db.commit()

        user = User(id=uuid.uuid4(), email=f"concurrency-{iteration_num}@example.com", firebase_uid=f"fb-conc-{iteration_num}", name="Conc User", role="owner")
        db.add(user)
        org = Organization(id=uuid.uuid4(), name=f"Conc Org {iteration_num}")
        db.add(org)
        sub = Subscription(id=uuid.uuid4(), organization_id=org.id, plan="pro", status="active", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30))
        db.add(sub)
        mem = OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner")
        db.add(mem)

        site_ids = []
        for i in range(20):
            sid = uuid.uuid4()
            site_ids.append(sid)
            site = Website(
                id=sid,
                organization_id=org.id,
                name=f"site-{iteration_num}-{i}.com",
                domain=f"site-{iteration_num}-{i}.com",
                normalized_domain=f"site-{iteration_num}-{i}.com",
                status="active",
                monitoring_enabled=True,
            )
            db.add(site)
            past_due = datetime.now(timezone.utc) - timedelta(hours=1, minutes=i)
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=sid,
                organization_id=org.id,
                frequency="weekly",
                enabled=True,
                status="active",
                execution_state="idle",
                next_run_at=past_due,
            )
            db.add(mon)
        db.commit()

    dispatched_calls = []

    def fake_delay(website_id_str, execution_id_str=None, *args, **kwargs):
        dispatched_calls.append((website_id_str, execution_id_str))

    # Intercept run_monitoring_scan_task.delay
    from unittest.mock import patch
    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=fake_delay):
        # Run 2 dispatchers concurrently using ThreadPoolExecutor
        def worker_task(thread_id):
            # Each thread uses the sessionmaker to get its own DB session & connection
            res = schedule_monitored_scans_task()
            return thread_id, res

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(worker_task, 1), executor.submit(worker_task, 2)]
            results = [f.result() for f in futures]

    # Verify results
    dispatched_websites = [c[0] for c in dispatched_calls]
    dispatched_executions = [c[1] for c in dispatched_calls]

    # Check 1: Exactly 20 websites dispatched
    assert len(dispatched_websites) == 20, f"Expected 20 dispatches, got {len(dispatched_websites)}"

    # Check 2: All 20 website IDs are unique (zero duplicate scans)
    unique_sites = set(dispatched_websites)
    assert len(unique_sites) == 20, f"Duplicate website dispatches detected: {len(dispatched_websites) - len(unique_sites)}"

    # Check 3: All 20 execution IDs are unique and not None
    assert all(e is not None for e in dispatched_executions), "Found None execution_id"
    unique_execs = set(dispatched_executions)
    assert len(unique_execs) == 20, f"Duplicate execution IDs detected: {len(dispatched_executions) - len(unique_execs)}"

    # Check 4: Database state in real PostgreSQL
    with SessionLocal() as db:
        records = db.query(Monitoring).all()
        assert len(records) == 20
        for r in records:
            assert r.execution_state == "queued", f"Record {r.id} has invalid state: {r.execution_state}"
            assert r.current_execution_id is not None, f"Record {r.id} has no current_execution_id"
            assert str(r.current_execution_id) in unique_execs

    counts = [r[1]["scheduled_count"] for r in results]
    print(f"Iteration {iteration_num:02d}/10 PASSED: Dispatcher 1 claimed {counts[0]:02d}, Dispatcher 2 claimed {counts[1]:02d} | Total: 20/20 | Duplicates: 0")


def main():
    print("================================================================================")
    print("CHECK 1: REAL POSTGRESQL CONCURRENCY VALIDATION (10 CONSECUTIVE RUNS)")
    print(f"Database Engine: PostgreSQL 16 (scanly_test_m21)")
    print(f"Concurrency Setup: 2 Threads contending for 20 simultaneously due records")
    print("================================================================================")

    engine = setup_database()
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session_module.sync_engine = engine
    session_module.SyncSessionLocal = SessionLocal

    for i in range(1, 11):
        run_single_iteration(i, engine, SessionLocal)

    print("================================================================================")
    print("CHECK 1 RESULT: 10/10 ITERATIONS PASSED PERFECTLY AGAINST REAL POSTGRESQL")
    print("ZERO duplicate dispatches, ZERO duplicate execution IDs, ZERO stranded records.")
    print("================================================================================")


if __name__ == "__main__":
    main()
