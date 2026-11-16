"""
Check 5: PostgreSQL Lock Contention Test Improvement
Tests true concurrent row-level lock contention with SELECT ... FOR UPDATE SKIP LOCKED on PostgreSQL 16.

Scenario:
- 20 due monitoring records are seeded.
- Worker 1 claims a batch with LIMIT 10 and holds the open transaction using a synchronization barrier/hook.
- Worker 2 executes simultaneously with SKIP LOCKED and claims the remaining rows.
- PostgreSQL skips Worker 1's locked rows and grants Worker 2 rows 11..20.
- Both workers commit and dispatch.
- Repeated 10 consecutive times to prove zero duplicate claims, zero stranded records, and true concurrent claiming.
"""
import os
import sys
import uuid
import time
import threading
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website, Monitoring
from app.tasks.worker import schedule_monitored_scans_task
from app.tasks.celery_app import celery_app

TEST_PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
engine = create_engine(TEST_PG_URL, pool_size=10, max_overflow=20)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
session_module.sync_engine = engine
session_module.SyncSessionLocal = SessionLocal


def reset_and_seed_data(iteration_num: int):
    with SessionLocal() as db:
        db.query(Monitoring).delete()
        db.query(Website).delete()
        db.query(Subscription).delete()
        db.query(OrganizationMember).delete()
        db.query(User).delete()
        db.query(Organization).delete()
        db.commit()

        user = User(
            id=uuid.uuid4(),
            email=f"contention-{iteration_num}@example.com",
            firebase_uid=f"fb-cont-{iteration_num}",
            name="Contention User",
            role="owner",
        )
        db.add(user)
        org = Organization(id=uuid.uuid4(), name=f"Contention Org {iteration_num}")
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
        mem = OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner")
        db.add(mem)

        site_ids = []
        for i in range(20):
            sid = uuid.uuid4()
            site_ids.append(sid)
            site = Website(
                id=sid,
                organization_id=org.id,
                name=f"site-{iteration_num}-{i:02d}.com",
                domain=f"site-{iteration_num}-{i:02d}.com",
                normalized_domain=f"site-{iteration_num}-{i:02d}.com",
                status="active",
                monitoring_enabled=True,
            )
            db.add(site)
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=sid,
                organization_id=org.id,
                frequency="weekly",
                enabled=True,
                status="active",
                execution_state="idle",
                next_run_at=datetime.now(timezone.utc) - timedelta(hours=1, minutes=i),
            )
            db.add(mon)
        db.commit()
        return set(site_ids)


def run_contention_iteration(iteration_num: int):
    expected_site_ids = reset_and_seed_data(iteration_num)

    # Dispatched calls interceptor
    dispatched_calls = []
    lock = threading.Lock()

    def fake_delay(website_id_str, execution_id_str=None, *args, **kwargs):
        with lock:
            dispatched_calls.append((website_id_str, execution_id_str))

    import app.tasks.worker as worker_module
    orig_delay = worker_module.run_monitoring_scan_task.delay
    worker_module.run_monitoring_scan_task.delay = fake_delay

    # Synchronization events between Worker 1 and Worker 2
    worker1_in_hold = threading.Event()
    worker2_claimed = threading.Event()

    def worker1_hold_hook():
        # Worker 1 has locked rows 1..10 with FOR UPDATE SKIP LOCKED
        # Signal Worker 2 that locks are actively held
        worker1_in_hold.set()
        # Wait up to 3 seconds for Worker 2 to execute its query against the locked table
        worker2_claimed.wait(timeout=3.0)

    worker1_res = {}
    worker2_res = {}

    def worker1_task():
        res = schedule_monitored_scans_task(batch_size=10, post_claim_hook=worker1_hold_hook)
        worker1_res.update(res)

    def worker2_task():
        # Wait until Worker 1 is actively holding the open transaction and locks
        if not worker1_in_hold.wait(timeout=3.0):
            raise TimeoutError("Worker 1 failed to reach hold window")
        # Worker 2 now queries PostgreSQL while Worker 1's transaction is OPEN and holding rows 1..10
        res = schedule_monitored_scans_task(batch_size=10)
        worker2_res.update(res)
        # Signal Worker 1 that Worker 2 has completed its claim
        worker2_claimed.set()

    try:
        t1 = threading.Thread(target=worker1_task, name="Worker-1")
        t2 = threading.Thread(target=worker2_task, name="Worker-2")

        t1.start()
        t2.start()

        t1.join(timeout=10)
        t2.join(timeout=10)

        assert not t1.is_alive(), "Worker 1 deadlocked or hung!"
        assert not t2.is_alive(), "Worker 2 deadlocked or hung!"
    finally:
        worker_module.run_monitoring_scan_task.delay = orig_delay

    # Analyze results
    w1_items = worker1_res.get("claimed_items", [])
    w2_items = worker2_res.get("claimed_items", [])

    w1_sites = {item["website_id"] for item in w1_items}
    w2_sites = {item["website_id"] for item in w2_items}

    # Verify claim counts
    count1 = len(w1_sites)
    count2 = len(w2_sites)
    total_claimed = count1 + count2

    overlap = w1_sites.intersection(w2_sites)
    union_sites = w1_sites.union(w2_sites)
    stranded = expected_site_ids.difference(union_sites)

    # Check assertions
    assert count1 == 10, f"Worker 1 expected 10 claims, got {count1}"
    assert count2 == 10, f"Worker 2 expected 10 claims, got {count2}"
    assert len(overlap) == 0, f"Detected duplicate claims across workers: {overlap}"
    assert len(union_sites) == 20, f"Expected 20 unique websites, got {len(union_sites)}"
    assert len(stranded) == 0, f"Detected stranded websites not claimed: {stranded}"
    assert len(dispatched_calls) == 20, f"Expected 20 Celery task enqueues, got {len(dispatched_calls)}"

    # Verify PostgreSQL DB state
    with SessionLocal() as db:
        queued_count = db.query(Monitoring).filter(Monitoring.execution_state == "queued").count()
        assert queued_count == 20, f"Expected 20 rows in 'queued' state in DB, found {queued_count}"

    return count1, count2, len(overlap), len(stranded)


def main():
    print("=" * 80)
    print("CHECK 5: POSTGRESQL LOCK CONTENTION VALIDATION (10 CONSECUTIVE RUNS)")
    print("Database Engine: PostgreSQL 16 (scanly_test_m21)")
    print("Contention Architecture: Synchronized Transaction Hold + SKIP LOCKED")
    print("=" * 80)

    # Ensure clean base tables
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    iteration_results = []
    for i in range(1, 11):
        t0 = time.time()
        c1, c2, dup, strd = run_contention_iteration(i)
        elapsed = time.time() - t0
        print(f"Iteration {i:02d}/10: Worker 1 claimed={c1:2d} | Worker 2 claimed={c2:2d} | Duplicates={dup} | Stranded={strd} | Time={elapsed:.3f}s -> PASS")
        iteration_results.append({
            "iteration": i,
            "w1": c1,
            "w2": c2,
            "duplicates": dup,
            "stranded": strd,
            "elapsed": elapsed,
        })

    print("\n" + "=" * 80)
    print("CHECK 5 RESULTS SUMMARY TABLE:")
    print("=" * 80)
    print(f"{'Run':<6}{'Worker 1':<12}{'Worker 2':<12}{'Split':<10}{'Duplicates':<12}{'Stranded':<10}{'Status':<8}")
    print("-" * 70)
    for r in iteration_results:
        print(f"{r['iteration']:<6}{r['w1']:<12}{r['w2']:<12}{f'{r['w1']}/{r['w2']}':<10}{r['duplicates']:<12}{r['stranded']:<10}{'PASS':<8}")

    print("\nCHECK 5 RESULT: PASS — REAL POSTGRESQL ROW LOCK CONTENTION PROVEN")
    print("Worker 2 dynamically skipped Worker 1's locked rows and claimed remaining rows without duplicates or stranded records across all 10 runs.")


if __name__ == "__main__":
    main()
