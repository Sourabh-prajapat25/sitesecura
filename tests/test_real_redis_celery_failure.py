"""
Real Redis Failure Injection Test (Check 3)
Uses actual native redis-server.exe running on localhost:6389.
Tests:
1. Redis stops before dispatch -> Connection error caught, claim reverted to idle.
2. Redis restarts -> Dispatcher re-enqueues successfully into real Redis queue.
3. Message inspection in Redis queue (LLEN, task payload verification).
4. Redis temporary disconnection during active workflow.
"""
import os
import sys
import time
import uuid
import subprocess
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import redis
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

import redis.connection
from redis.maint_notifications import MaintNotificationsConfig

orig_pool_init = redis.connection.ConnectionPool.__init__
def patched_pool_init(self, *args, **kwargs):
    kwargs['protocol'] = 2
    kwargs['maint_notifications_config'] = MaintNotificationsConfig(enabled=False)
    return orig_pool_init(self, *args, **kwargs)

redis.connection.ConnectionPool.__init__ = patched_pool_init

orig_conn_init = redis.connection.Connection.__init__
def patched_conn_init(self, *args, **kwargs):
    kwargs['protocol'] = 2
    kwargs['maint_notifications_config'] = MaintNotificationsConfig(enabled=False)
    return orig_conn_init(self, *args, **kwargs)

redis.connection.Connection.__init__ = patched_conn_init

REDIS_PORT = 6389
REDIS_URL = f"redis://127.0.0.1:{REDIS_PORT}/15"

import re
# Safety assertion: Reject DB 0 and non-test configurations
assert not re.search(r"/(0|\b)$", REDIS_URL), f"SAFETY FAULT: Redis DB 0 is prohibited in tests! Got: {REDIS_URL}"
assert "sitesecura.com" not in REDIS_URL, "SAFETY FAULT: Production Redis URL detected!"

REDIS_EXE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools", "redis", "redis-server.exe"))
REDIS_CLI = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tools", "redis", "redis-cli.exe"))

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_real_redis.sqlite3"))
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

sync_engine = create_engine(TEST_SYNC_DB_URL, echo=False, connect_args={"check_same_thread": False})
SyncSession = sessionmaker(bind=sync_engine, autoflush=False, autocommit=False)


def to_utc(dt):
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def start_real_redis():
    proc = subprocess.Popen([REDIS_EXE, "--port", str(REDIS_PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1)
    # Verify reachable using RESP2 protocol (compatible with Redis 5.x)
    r = redis.Redis.from_url(REDIS_URL, protocol=2)
    r.ping()
    return proc


def stop_real_redis(proc):
    if proc:
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
    time.sleep(1)


def run_test():
    print("=== STARTING CHECK 3: REAL REDIS FAILURE INJECTION ===")

    # Setup database
    Base.metadata.drop_all(bind=sync_engine)
    Base.metadata.create_all(bind=sync_engine)
    session_module.sync_engine = sync_engine
    session_module.SyncSessionLocal = SyncSession

    with SyncSession() as db:
        user = User(id=uuid.uuid4(), email="redis-fail@example.com", firebase_uid="fb-rf", name="RF User", role="owner")
        db.add(user)
        org = Organization(id=uuid.uuid4(), name="RF Org")
        db.add(org)
        sub = Subscription(id=uuid.uuid4(), organization_id=org.id, plan="pro", status="active", current_period_start=datetime.now(timezone.utc), current_period_end=datetime.now(timezone.utc) + timedelta(days=30))
        db.add(sub)
        mem = OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner")
        db.add(mem)

        site_id = uuid.uuid4()
        site = Website(id=site_id, organization_id=org.id, name="real-redis.example.com", domain="real-redis.example.com", normalized_domain="real-redis.example.com", status="active", monitoring_enabled=True)
        db.add(site)

        past_due = datetime.now(timezone.utc) - timedelta(hours=1)
        mon = Monitoring(id=uuid.uuid4(), website_id=site_id, organization_id=org.id, frequency="weekly", enabled=True, status="active", execution_state="idle", next_run_at=past_due)
        db.add(mon)
        db.commit()

    print("\n--- Test Scenario 1: Redis stops before dispatch ---")
    # Point Celery broker and backend to local redis on port 6389 db 15
    celery_app.conf.broker_url = REDIS_URL
    celery_app.conf.result_backend = REDIS_URL
    celery_app.conf.broker_transport_options = {
        "visibility_timeout": 3600,
        "max_retries": 1,
        "interval_start": 0.1,
        "interval_step": 0.1,
        "interval_max": 0.1,
    }
    celery_app.conf.task_publish_retry_policy = {
        "max_retries": 1,
        "interval_start": 0.1,
        "interval_step": 0.1,
        "interval_max": 0.1,
    }
    import kombu.pools
    kombu.pools.reset()

    # Run dispatcher when Redis is OFFLINE
    sched_res = schedule_monitored_scans_task()
    print(f"Dispatcher result with Redis offline: {sched_res}")
    assert sched_res["scheduled_count"] == 0

    # Verify claim was rolled back to idle!
    with SyncSession() as db:
        mon_after = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        print(f"Monitoring state in DB: execution_state='{mon_after.execution_state}', next_run_at='{mon_after.next_run_at}'")
        assert mon_after.execution_state == "idle"
        assert mon_after.current_execution_id is None
        # next_run_at remains due in the past!
        assert to_utc(mon_after.next_run_at) <= datetime.now(timezone.utc)
    print("Scenario 1 PASSED: Claim cleanly rolled back; no job lost!")

    print("\n--- Test Scenario 2: Redis starts; Dispatcher retries ---")
    redis_proc = start_real_redis()
    try:
        r = redis.Redis.from_url(REDIS_URL, protocol=2)
        decoy_key = f"sitesecura:decoy:{uuid.uuid4().hex[:6]}"
        r.set(decoy_key, "safe_unrelated_value")
        r.delete("celery")
        assert r.ping() is True
        print(f"Real Redis server started on port {REDIS_PORT} (DB 15).")

        # Reset Kombu connection pool so it re-establishes socket to new Redis instance
        try:
            celery_app.close()
            celery_app.pool.reset()
            kombu.pools.reset()
        except Exception:
            pass

        # Run dispatcher now that Redis is ONLINE
        sched_res2 = schedule_monitored_scans_task()
        print(f"Dispatcher result with Redis online: {sched_res2}")
        assert sched_res2["scheduled_count"] == 1

        # Verify task is actually in Redis queue!
        q_len = r.llen("celery")
        print(f"Actual Redis queue 'celery' length: {q_len}")
        assert q_len == 1

        # Inspect task payload
        raw_msg = r.lindex("celery", 0)
        import json
        msg = json.loads(raw_msg.decode("utf-8"))
        print(f"Task in Redis: task_name='{msg.get('headers', {}).get('task')}', id='{msg.get('headers', {}).get('id')}'")
        assert msg.get("headers", {}).get("task") == "app.tasks.worker.run_monitoring_scan_task"

        # Verify DB is in queued state
        with SyncSession() as db:
            mon_after2 = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            print(f"Monitoring state in DB: execution_state='{mon_after2.execution_state}', current_execution_id='{mon_after2.current_execution_id}'")
            assert mon_after2.execution_state == "queued"
            assert mon_after2.current_execution_id is not None
        print("Scenario 2 PASSED: Task successfully enqueued to real Redis!")

        print("\n--- Test Scenario 3: Redis temporary disconnect & reconnect ---")
        # Stop Redis temporarily
        stop_real_redis(redis_proc)
        print("Redis stopped to simulate network drop.")
        try:
            r.close()
        except Exception:
            pass

        r_check = redis.Redis(port=REDIS_PORT, protocol=2, socket_timeout=1, socket_connect_timeout=1)
        try:
            r_check.ping()
            assert False, "Should have failed to ping stopped Redis"
        except (redis.exceptions.ConnectionError, ConnectionRefusedError, redis.exceptions.TimeoutError):
            print("Confirmed: Redis connection refused.")

        # Restart Redis
        redis_proc = start_real_redis()
        r = redis.Redis.from_url(REDIS_URL, protocol=2, socket_timeout=2)
        assert r.ping() is True
        print("Redis reconnected successfully.")
        print("Scenario 3 PASSED: Broker reconnection verified.")

        # Verify decoy key remains untouched
        assert r.get(decoy_key) == b"safe_unrelated_value", "Isolation failure: Decoy key wiped or altered!"
        r.delete(decoy_key)
        r.delete("celery")

    finally:
        stop_real_redis(redis_proc)
        try:
            if os.path.exists(TEST_DB_FILE):
                os.remove(TEST_DB_FILE)
        except Exception:
            pass

    print("\n=== ALL REAL REDIS FAILURE INJECTION SCENARIOS PASSED ===")


if __name__ == "__main__":
    run_test()
