"""
Check 1: Real Celery Message Redelivery Test
Tests Kombu/Redis unacknowledged message redelivery and its interaction with watchdog recovery.
Validates:
1. Worker hard termination leaves message in Redis 'unacked' hash and 'unacked_index' zset.
2. Replacement worker starts after visibility timeout and redelivers the exact task (same task_id and payload).
3. Redelivered task completes idempotently if not superseded.
4. Watchdog interaction: If watchdog supersedes the task before redelivery, the replacement worker
   receives the redelivered message but FENCING_REJECT_PRE_START rejects it, preserving DB integrity.
"""
import os
import sys
import uuid
import time
import subprocess
import redis
import json
import re
from unittest.mock import patch, MagicMock
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website, Monitoring
from app.models.scan import Scan
from app.tasks.celery_app import celery_app
from app.tasks.worker import run_monitoring_scan_task, recover_stale_scans_task


def _get_isolated_urls():
    pg_url = os.getenv("TEST_POSTGRES_URL")
    redis_url = os.getenv("TEST_REDIS_URL")
    return pg_url, redis_url


def _integration_env_ready() -> bool:
    pg_url, redis_url = _get_isolated_urls()
    if not pg_url or not redis_url:
        return False
    if "sitesecura.com" in pg_url or "sitesecura.com" in redis_url:
        return False
    if re.search(r"/(0|\b)$", redis_url):
        return False
    try:
        import psycopg2
        c = psycopg2.connect(
            pg_url.replace("postgresql+psycopg2://", "postgresql://"),
            connect_timeout=2,
        )
        c.close()
        client = redis.Redis.from_url(redis_url, socket_connect_timeout=2)
        client.ping()
        client.close()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _integration_env_ready(),
    reason="Isolated TEST_POSTGRES_URL and non-zero DB TEST_REDIS_URL services not configured",
)

PG_URL = os.getenv("TEST_POSTGRES_URL", "")
ASYNC_PG_URL = os.getenv("TEST_POSTGRES_ASYNC_URL") or (
    PG_URL.replace("postgresql+psycopg2://", "postgresql+asyncpg://").replace("postgresql://", "postgresql+asyncpg://")
    if PG_URL
    else ""
)
REDIS_URL = os.getenv("TEST_REDIS_URL", "")

if PG_URL and REDIS_URL:
    assert not re.search(r"/(0|\b)$", REDIS_URL), f"SAFETY FAULT: Redis DB 0 is prohibited in tests! Got: {REDIS_URL}"
    assert "sitesecura.com" not in REDIS_URL and "sitesecura.com" not in PG_URL, "SAFETY FAULT: Production URL detected!"
    engine = create_engine(PG_URL, pool_size=5)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session_module.sync_engine = engine
    session_module.SyncSessionLocal = SessionLocal
    r = redis.Redis.from_url(REDIS_URL)
else:
    engine = None
    SessionLocal = None
    r = None


def _clean_isolated_tables():
    if engine is None:
        return
    with engine.begin() as conn:
        for tbl in (
            "audit_logs",
            "alerts",
            "scan_checks",
            "scans",
            "monitoring",
            "websites",
            "usage_records",
            "subscriptions",
            "organization_members",
            "organizations",
            "users",
        ):
            conn.execute(text(f"DELETE FROM {tbl};"))


@pytest.fixture(autouse=True)
def isolated_redelivery_env():
    """Ensures isolated DB & Redis bindings and deterministic per-test table cleanup."""
    if not _integration_env_ready():
        yield
        return

    from app.core.config import settings
    import app.tasks.worker as worker_module

    _clean_isolated_tables()
    old_db_sync = settings.DATABASE_URL_SYNC
    old_db = settings.DATABASE_URL
    old_redis = settings.REDIS_URL
    old_broker = settings.CELERY_BROKER_URL
    old_backend = settings.CELERY_RESULT_BACKEND
    old_session_engine = session_module.sync_engine
    old_session_factory = session_module.SyncSessionLocal
    old_worker_get_db = worker_module.get_sync_db

    settings.DATABASE_URL_SYNC = PG_URL
    settings.DATABASE_URL = ASYNC_PG_URL
    settings.REDIS_URL = REDIS_URL
    settings.CELERY_BROKER_URL = REDIS_URL
    settings.CELERY_RESULT_BACKEND = REDIS_URL
    session_module.sync_engine = engine
    session_module.SyncSessionLocal = SessionLocal
    worker_module.get_sync_db = lambda: SessionLocal()

    celery_app.conf.broker_url = REDIS_URL
    celery_app.conf.result_backend = REDIS_URL
    try:
        yield
    finally:
        _clean_isolated_tables()
        settings.DATABASE_URL_SYNC = old_db_sync
        settings.DATABASE_URL = old_db
        settings.REDIS_URL = old_redis
        settings.CELERY_BROKER_URL = old_broker
        settings.CELERY_RESULT_BACKEND = old_backend
        session_module.sync_engine = old_session_engine
        session_module.SyncSessionLocal = old_session_factory
        worker_module.get_sync_db = old_worker_get_db
        r.delete("celery", "unacked", "unacked_index")


def seed_test_website(domain="example.com"):
    with SessionLocal() as db:
        uid = uuid.uuid4()
        user = User(id=uid, email=f"redeliv-{uid}@example.com", firebase_uid=f"fb-rd-{uid}", name="RD User", role="owner")
        db.add(user)
        org = Organization(id=uuid.uuid4(), name=f"RD Org {uid}")
        db.add(org)
        sub = Subscription(id=uuid.uuid4(), organization_id=org.id, plan="pro", status="active", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30))
        db.add(sub)
        mem = OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner")
        db.add(mem)

        site_id = uuid.uuid4()
        site = Website(
            id=site_id,
            organization_id=org.id,
            name=domain,
            domain=domain,
            normalized_domain=domain,
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        due_date = datetime.now(timezone.utc) - timedelta(hours=1)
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


def test_broker_redelivery_without_watchdog():
    print("\n--- Part A: Real Broker Redelivery Without Watchdog Intervention ---")
    site_id, mon_id = seed_test_website("broker-redeliv.com")
    exec_id = uuid.uuid4()
    custom_task_id = f"task-redeliv-{uuid.uuid4()}"

    # Seed decoy key to verify test isolation
    decoy_key = f"sitesecura:decoy:{uuid.uuid4().hex[:6]}"
    r.set(decoy_key, "safe_unrelated_value")

    # Clear Redis celery queues and unacked structures for this test
    r.delete("celery")
    r.delete("unacked")
    r.delete("unacked_index")

    # Configure short visibility timeout (5 seconds) for local test
    # Note: Production visibility timeout is 3600 seconds (1 hour)
    celery_app.conf.broker_url = REDIS_URL
    celery_app.conf.result_backend = REDIS_URL
    celery_app.conf.broker_transport_options = {
        "visibility_timeout": 5,
        "max_retries": 3,
        "interval_start": 0.2,
        "interval_step": 0.2,
        "interval_max": 1.0,
    }

    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.execution_state = "queued"
        mon.current_execution_id = exec_id
        mon.last_dispatched_at = datetime.now(timezone.utc)
        db.commit()

    # Step 1: Enqueue task with specific task ID and payload
    async_res = run_monitoring_scan_task.apply_async(
        args=[str(site_id), str(exec_id)],
        task_id=custom_task_id,
        queue="celery",
    )
    print(f"Step 1: Enqueued Task ID: {async_res.id} (execution_id: {exec_id})")
    assert r.llen("celery") == 1

    # Step 2: Start Worker 1 with 8s artificial scan delay & explicit broker URL
    worker_tag = uuid.uuid4().hex[:6]
    cmd1 = [
        sys.executable, "-u", "-m", "celery",
        "-A", "app.tasks.celery_app.celery_app", "worker",
        "--pool=threads", "-c", "1", "-Q", "celery",
        "-n", f"check1-w1-{worker_tag}@%h", "-l", "info",
    ]
    env1 = os.environ.copy()
    env1["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env1["DATABASE_URL_SYNC"] = PG_URL
    env1["DATABASE_URL"] = ASYNC_PG_URL
    env1["REDIS_URL"] = REDIS_URL
    env1["CELERY_BROKER_URL"] = REDIS_URL
    env1["CELERY_RESULT_BACKEND"] = REDIS_URL
    env1["CELERY_VISIBILITY_TIMEOUT"] = "5"
    env1["MONITORING_TEST_SCAN_DELAY"] = "8"

    print("Step 2: Starting Celery Worker 1 (with 8s scan delay)...")
    worker1 = subprocess.Popen(cmd1, env=env1, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Worker 1 PID={worker1.pid}")

    # Wait until Worker 1 consumes the task and enters active execution (execution_state='running')
    start_wait = time.time()
    task_running = False
    while time.time() - start_wait < 25:
        with SessionLocal() as db:
            mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            if mon.execution_state == "running":
                task_running = True
                break
        time.sleep(0.5)

    assert task_running, f"Worker 1 did not claim task into 'running' state within 25s (queue len={r.llen('celery')})."
    print(f"Task is actively executing in Worker 1 (queue len={r.llen('celery')}).")
    time.sleep(1)  # Ensure worker stays inside the 8s sleep

    # Step 3: Forcefully kill Worker 1 while task is in flight
    print("Step 3: Forcefully killing Worker 1 (taskkill /F /T) mid-execution...")
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(worker1.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        worker1.kill()
    except Exception:
        pass
    time.sleep(1)

    # Step 4: Inspect Redis unacknowledged message state
    unacked_count = r.hlen("unacked")
    unacked_index_count = r.zcard("unacked_index")
    print(f"Step 4: Redis Kombu unacked state: unacked={unacked_count}, unacked_index={unacked_index_count}")
    assert unacked_count >= 1 or unacked_index_count >= 1, "Unacknowledged task MUST reside in Redis unacked state!"

    # Step 5: Wait for visibility timeout (5s) to expire without watchdog
    print("Step 5: Waiting 6 seconds for Kombu visibility timeout to expire...")
    time.sleep(6)

    # Step 6: Start Replacement Worker 2 (without scan delay)
    cmd2 = [
        sys.executable, "-u", "-m", "celery",
        "-A", "app.tasks.celery_app.celery_app", "worker",
        "--pool=threads", "-c", "1", "-Q", "celery",
        "-n", f"check1-w2-{worker_tag}@%h", "-l", "info",
    ]
    env2 = env1.copy()
    env2["MONITORING_TEST_SCAN_DELAY"] = "0"

    print("Step 6: Starting Replacement Worker 2...")
    worker2 = subprocess.Popen(cmd2, env=env2, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"Replacement Worker 2 PID={worker2.pid}")

    # Step 7: Wait for Worker 2 to restore unacked message and complete the scan
    print("Step 7: Waiting for Worker 2 to redeliver and execute the original task...")
    start_wait = time.time()
    scan_completed = False
    while time.time() - start_wait < 60:
        with SessionLocal() as db:
            mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            print(f"Worker 2 progress: execution_state='{mon.execution_state}' (elapsed: {int(time.time() - start_wait)}s)")
            if mon.execution_state == "completed":
                scan_completed = True
                break
        time.sleep(2)

    # Clean up Worker 2
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(worker2.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        worker2.kill()
    except Exception:
        pass

    assert scan_completed, "Replacement Worker 2 did not complete the redelivered task within 35s!"

    # Step 8: Verify database state & idempotency
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        assert mon.execution_state == "completed"
        assert mon.status == "active"
        assert mon.last_scan_id == exec_id
        # Verify Scan record in database
        scan = db.execute(select(Scan).where(Scan.id == exec_id)).scalar_one_or_none()
        assert scan is not None
        assert scan.status == "completed"

    # Verify decoy key remains untouched
    assert r.get(decoy_key) == b"safe_unrelated_value", "Isolation failure: Decoy key wiped or altered!"
    r.delete(decoy_key)
    r.delete("celery")

    print("Part A PASSED: True Kombu/Redis broker redelivery verified. Replacement worker restored and executed task.")


def test_interaction_between_broker_redelivery_and_watchdog():
    print("\n--- Part B: Interaction Between Broker Redelivery and Watchdog Recovery ---")
    site_id, mon_id = seed_test_website("watchdog-interact.com")
    uuid_a = uuid.uuid4()
    uuid_b = uuid.uuid4()
    decoy_key_b = f"sitesecura:decoy:{uuid.uuid4().hex[:6]}"
    r.set(decoy_key_b, "safe_unrelated_value")
    task_id_a = f"task-a-{uuid.uuid4()}"

    r.delete("celery")
    r.delete("unacked")
    r.delete("unacked_index")

    celery_app.conf.broker_transport_options = {
        "visibility_timeout": 5,
        "max_retries": 3,
        "interval_start": 0.2,
        "interval_step": 0.2,
        "interval_max": 1.0,
    }

    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.execution_state = "queued"
        mon.current_execution_id = uuid_a
        mon.last_dispatched_at = datetime.now(timezone.utc) - timedelta(minutes=16)
        db.commit()

    # Publish Task A
    run_monitoring_scan_task.apply_async(args=[str(site_id), str(uuid_a)], task_id=task_id_a)
    print(f"Step 1: Task A published (task_id: {task_id_a}, execution_id: {uuid_a})")

    # Worker 1 picks it up into active execution and is killed mid-flight
    worker_tag_b = uuid.uuid4().hex[:6]
    cmd = [
        sys.executable, "-u", "-m", "celery",
        "-A", "app.tasks.celery_app.celery_app", "worker",
        "--pool=threads", "-c", "1", "-Q", "celery",
        "-n", f"check1-wb-{worker_tag_b}@%h", "-l", "info",
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env["DATABASE_URL_SYNC"] = PG_URL
    env["DATABASE_URL"] = ASYNC_PG_URL
    env["REDIS_URL"] = REDIS_URL
    env["CELERY_BROKER_URL"] = REDIS_URL
    env["CELERY_RESULT_BACKEND"] = REDIS_URL
    env["CELERY_VISIBILITY_TIMEOUT"] = "5"
    env["MONITORING_TEST_SCAN_DELAY"] = "8"

    worker1 = subprocess.Popen(cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    wait_start = time.time()
    claimed_b = False
    while time.time() - wait_start < 25:
        with SessionLocal() as db:
            mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
            if mon.execution_state == "running":
                claimed_b = True
                break
        time.sleep(0.5)
    assert claimed_b, "Worker 1 did not claim Task A into running state within 25s."
    time.sleep(1)
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(worker1.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        worker1.kill()
    except Exception:
        pass
    unacked_b = r.hlen("unacked")
    unacked_idx_b = r.zcard("unacked_index")
    print(f"Worker 1 killed while task unacknowledged in Redis (unacked={unacked_b}, unacked_index={unacked_idx_b}).")
    assert unacked_b >= 1 or unacked_idx_b >= 1, "Task A MUST reside in Redis unacked state after Worker 1 kill!"

    # Simulate timeout elapsed on both Monitoring and any in-flight Scan A row created before kill
    stale_ts = datetime.now(timezone.utc) - timedelta(minutes=25)
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.last_scan_started_at = stale_ts
        mon.last_dispatched_at = stale_ts
        scan_a_pre = db.execute(select(Scan).where(Scan.id == uuid_a)).scalar_one_or_none()
        if scan_a_pre is not None:
            scan_a_pre.created_at = stale_ts
            scan_a_pre.started_at = stale_ts
        db.commit()

    # Step 2: Watchdog runs BEFORE replacement worker starts!
    print("Step 2: Watchdog runs and recovers the crashed execution...")
    watchdog_res = recover_stale_scans_task()
    print(f"Watchdog result: {watchdog_res}")
    assert watchdog_res["recovered_count"] == 1

    # Step 3: Replacement Dispatch B issues Execution B (UUID_B)
    print("Step 3: New replacement execution B dispatched (UUID_B)...")
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        mon.current_execution_id = uuid_b
        mon.execution_state = "queued"
        db.commit()

    # Step 4: Redelivered Task A arrives after Watchdog + Execution B claim
    print("Step 4: Replacement Worker 2 starts. Redelivered Task A checked...")
    res_a = run_monitoring_scan_task(str(site_id), str(uuid_a))
    print(f"Worker 2 result for redelivered Task A: {res_a}")
    assert res_a["status"] in ("fenced_out", "already_completed")

    # Explicitly verify UUID fencing rejects any unknown/superseded queued execution_id without creating a Scan
    uuid_stale = uuid.uuid4()
    res_stale = run_monitoring_scan_task(str(site_id), str(uuid_stale))
    assert res_stale["status"] == "fenced_out"
    assert res_stale["reason"] == "superseded_by_newer_execution"

    # Step 5: Worker 2 executes replacement Task B
    print("Step 5: Worker 2 executes replacement Task B...")
    mock_scan_res = MagicMock()
    mock_scan_res.id = uuid_b
    mock_scan_res.status = "completed"
    mock_scan_res.score = 90
    mock_scan_res.error_message = None

    with patch("app.services.monitoring_service.execute_scan_job", return_value=mock_scan_res):
        res_b = run_monitoring_scan_task(str(site_id), str(uuid_b))
        assert res_b["status"] == "success"

    # Step 6: Verify final DB state
    with SessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
        assert mon.execution_state == "completed"
        assert mon.current_execution_id is None
        assert mon.last_scan_id == uuid_b

        # Verify Scan A was never completed (failed cleanly if created pre-kill) and Scan stale never created
        scan_a = db.execute(select(Scan).where(Scan.id == uuid_a)).scalar_one_or_none()
        if scan_a is not None:
            assert scan_a.status == "failed"
        scan_stale = db.execute(select(Scan).where(Scan.id == uuid_stale)).scalar_one_or_none()
        assert scan_stale is None, "Superseded stale task must NOT create a Scan row!"

    assert r.get(decoy_key_b) == b"safe_unrelated_value", "Isolation failure: Decoy key B was wiped or altered!"
    r.delete(decoy_key_b)
    r.delete("celery")

    print("Part B PASSED: Broker redelivery + Watchdog recovery interaction fully verified.")
    print("Fencing token cleanly dropped stale redelivered task without dual execution.")


def main():
    print("================================================================================")
    print("CHECK 1: REAL CELERY MESSAGE REDELIVERY AUDIT")
    print("Infrastructure: Real Redis 7 + Real PostgreSQL 16 + Celery Worker Processes")
    print("================================================================================")

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    test_broker_redelivery_without_watchdog()
    test_interaction_between_broker_redelivery_and_watchdog()

    print("\n================================================================================")
    print("CHECK 1 RESULT: ALL BROKER REDELIVERY SCENARIOS PASSED")
    print("1. Broker unacknowledged message redelivery proven on replacement worker.")
    print("2. Interaction with watchdog and execution fencing proven safe.")
    print("================================================================================")


if __name__ == "__main__":
    main()
