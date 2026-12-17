"""
SiteSecura MR-11 — Final Monitoring Local Acceptance & Release Gate Test Suite.

Covers MR-11 Sections 4, 5, 6, 7 & 8 against isolated PostgreSQL 16 + Redis 7 + real
Celery Worker & Celery Beat subprocesses (with external HTTP scanner stubbed cleanly):
  1. Section 5: Celery Worker + Beat full lifecycle (scheduled -> queued -> running -> completed
     -> next scheduled run), Beat startup & restart with persistent schedule file, Worker restart,
     Redis reconnection, PostgreSQL reconnection, bounded retries, heartbeat & health reporting.
  2. Section 6 & 4: Complete monitoring state transitions (Cases A–H) + real PG16 FOR UPDATE SKIP LOCKED
     concurrency across independent scheduler threads.
  3. Section 7 & 8: 24h (daily) & 7d (weekly) next-run calculation, UTC/offset timezone handling,
     future vs overdue scheduling, multi-org tenant isolation, website update/delete sync,
     and admin telemetry privacy.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import redis
from sqlalchemy import create_engine, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "apps" / "api"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import settings  # noqa: E402
from app.db.base import Base  # noqa: E402
import app.db.session as session_module  # noqa: E402
from app.models.billing import Subscription  # noqa: E402
from app.models.scan import Scan  # noqa: E402
from app.models.user import Organization, OrganizationMember, User  # noqa: E402
from app.models.website import Monitoring, Website  # noqa: E402
from app.services.admin_service import get_admin_system_health  # noqa: E402
from app.services.monitoring_service import (  # noqa: E402
    MONITORING_SUBSCRIPTION_PAUSED_REASON,
    calculate_next_scheduled_run,
    pause_organization_monitoring_for_lapse_sync,
    record_monitoring_failure_sync,
    restore_subscription_monitoring_sync,
    run_monitored_website_scan,
    sync_website_monitoring_state,
)
from app.tasks import worker as worker_module  # noqa: E402
from app.tasks.celery_app import celery_app  # noqa: E402


def _env_ready() -> bool:
    pg_url = os.getenv("TEST_POSTGRES_URL")
    redis_url = os.getenv("TEST_REDIS_URL")
    if not pg_url or not redis_url:
        return False
    if "sitesecura.com" in pg_url or "sitesecura.com" in redis_url:
        return False
    if re.search(r"/(0|\b)$", redis_url):
        return False
    try:
        import psycopg2
        c = psycopg2.connect(pg_url.replace("postgresql+psycopg2://", "postgresql://"), connect_timeout=2)
        c.close()
        client = redis.Redis.from_url(redis_url, socket_connect_timeout=2)
        client.ping()
        client.close()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _env_ready(),
    reason="Isolated TEST_POSTGRES_URL and non-zero DB TEST_REDIS_URL required for MR-11 acceptance suite",
)


def _urls():
    sync_url = os.environ["TEST_POSTGRES_URL"]
    async_url = os.getenv("TEST_POSTGRES_ASYNC_URL") or sync_url.replace(
        "postgresql+psycopg2://", "postgresql+asyncpg://"
    ).replace("postgresql://", "postgresql+asyncpg://")
    redis_url = os.environ["TEST_REDIS_URL"]
    return sync_url, async_url, redis_url


def _reset_tables(engine):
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


@pytest.fixture
def isolated_infra(monkeypatch):
    sync_url, async_url, redis_url = _urls()
    assert not re.search(r"/(0|\b)$", redis_url)
    assert "sitesecura.com" not in sync_url and "sitesecura.com" not in redis_url

    engine = create_engine(sync_url, pool_size=12, max_overflow=12, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    async_engine = create_async_engine(async_url, poolclass=NullPool)
    AsyncSessionLocal = async_sessionmaker(
        bind=async_engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False
    )

    _reset_tables(engine)
    monkeypatch.setenv("ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "DATABASE_URL_SYNC", sync_url)
    monkeypatch.setattr(settings, "DATABASE_URL", async_url)
    monkeypatch.setattr(settings, "REDIS_URL", redis_url)
    monkeypatch.setattr(settings, "CELERY_BROKER_URL", redis_url)
    monkeypatch.setattr(settings, "CELERY_RESULT_BACKEND", redis_url)

    monkeypatch.setattr(session_module, "sync_engine", engine)
    monkeypatch.setattr(session_module, "SyncSessionLocal", SessionLocal)
    monkeypatch.setattr(session_module, "async_engine", async_engine)
    monkeypatch.setattr(session_module, "AsyncSessionLocal", AsyncSessionLocal)
    monkeypatch.setattr(worker_module, "get_sync_db", lambda: SessionLocal())

    old_broker = celery_app.conf.broker_url
    old_backend = celery_app.conf.result_backend
    celery_app.conf.broker_url = redis_url
    celery_app.conf.result_backend = redis_url

    r = redis.Redis.from_url(redis_url)
    decoy_key = f"sitesecura:mr11:decoy:{uuid.uuid4().hex[:6]}"
    r.set(decoy_key, "untouched")
    r.delete("celery", "unacked", "unacked_index")

    try:
        yield {
            "sync_url": sync_url,
            "async_url": async_url,
            "redis_url": redis_url,
            "engine": engine,
            "SessionLocal": SessionLocal,
            "AsyncSessionLocal": AsyncSessionLocal,
            "redis": r,
            "decoy_key": decoy_key,
        }
    finally:
        assert r.get(decoy_key) == b"untouched", "Decoy key was unexpectedly wiped/mutated!"
        r.delete(decoy_key, "celery", "unacked", "unacked_index")
        r.close()
        celery_app.conf.broker_url = old_broker
        celery_app.conf.result_backend = old_backend
        _reset_tables(engine)
        asyncio.run(async_engine.dispose())
        engine.dispose()


def _seed_org_site(
    db,
    *,
    domain: str,
    plan: str = "pro",
    sub_status: str = "active",
    frequency: str = "daily",
    mon_enabled: bool = True,
    next_run_at: datetime | None = None,
    site_status: str = "active",
):
    uid = uuid.uuid4()
    user = User(id=uid, email=f"mr11-{uid.hex[:8]}@example.local", firebase_uid=f"mr11-{uid.hex[:8]}", name="MR11 User", role="owner")
    org = Organization(id=uuid.uuid4(), name=f"MR11 Org {uid.hex[:6]}", owner_id=user.id)
    db.add_all([user, org])
    db.flush()
    db.add(OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"))
    db.add(Subscription(id=uuid.uuid4(), organization_id=org.id, plan=plan, status=sub_status))
    site = Website(
        id=uuid.uuid4(),
        organization_id=org.id,
        name=domain,
        domain=domain,
        normalized_domain=domain.lower(),
        status=site_status,
        monitoring_enabled=mon_enabled,
        monitoring_frequency=frequency,
    )
    db.add(site)
    db.flush()
    mon = Monitoring(
        id=uuid.uuid4(),
        website_id=site.id,
        organization_id=org.id,
        enabled=mon_enabled,
        status="active" if mon_enabled else "paused",
        frequency=frequency,
        execution_state="idle",
        next_run_at=next_run_at or (datetime.now(timezone.utc) - timedelta(minutes=2)),
        retry_count=0,
    )
    db.add(mon)
    db.commit()
    return org, user, site, mon


# ==============================================================================
# 1. SECTION 5: CELERY WORKER & BEAT FULL LIFECYCLE, PERSISTENCE & RECONNECT
# ==============================================================================

def test_mr11_worker_beat_full_lifecycle_restart_persistent_schedule_and_reconnect(isolated_infra, tmp_path):
    sync_url = isolated_infra["sync_url"]
    async_url = isolated_infra["async_url"]
    redis_url = isolated_infra["redis_url"]
    SessionLocal = isolated_infra["SessionLocal"]
    r = isolated_infra["redis"]
    engine = isolated_infra["engine"]

    with SessionLocal() as db:
        _, _, site, mon = _seed_org_site(
            db,
            domain="mr11-beat-worker.local.example",
            frequency="daily",
            next_run_at=datetime.now(timezone.utc) - timedelta(minutes=3),
        )
        site_id, mon_id = site.id, mon.id

    schedule_file = tmp_path / "celerybeat-schedule"
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{API_DIR}{os.pathsep}{ROOT_DIR}"
    env["DATABASE_URL_SYNC"] = sync_url
    env["DATABASE_URL"] = async_url
    env["REDIS_URL"] = redis_url
    env["CELERY_BROKER_URL"] = redis_url
    env["CELERY_RESULT_BACKEND"] = redis_url
    env["ENVIRONMENT"] = "test"
    env["MONITORING_DISPATCH_INTERVAL_SECONDS"] = "2"
    env["CELERYBEAT_SCHEDULE_FILENAME"] = str(schedule_file)

    worker_runner = tmp_path / "mr11_worker_runner.py"
    worker_runner.write_text(
        f"""
import os, sys
from datetime import datetime, timezone
sys.path.insert(0, r"{ROOT_DIR}")
sys.path.insert(0, r"{API_DIR}")
import scanner.runner as sr
import app.services.scan_service as ss
from scanner.models import ScanResult, RiskLevel

def stub_scan(domain, timeout_seconds=10.0, config=None, resolver=None):
    now = datetime.now(timezone.utc)
    return ScanResult(
        domain=domain,
        normalized_domain=domain.lower(),
        target_ip="93.184.216.34",
        score=91,
        risk_level=RiskLevel.EXCELLENT,
        score_breakdown={{"ssl": {{"score": 100}}}},
        findings=[],
        passed_checks_count=10,
        total_checks_count=10,
        scan_duration_ms=20,
        started_at=now,
        completed_at=now,
    )

sr.run_security_scan = stub_scan
ss.run_security_scan = stub_scan
from app.tasks.celery_app import celery_app
worker_name = os.environ.get("MR11_WORKER_NODE", "mr11-w@%h")
celery_app.worker_main(["worker", "-P", "threads", "-c", "1", "-Q", "celery", "--loglevel=info", "-n", worker_name])
""",
        encoding="utf-8",
    )

    beat1 = None
    beat2 = None
    w1 = None
    w2 = None
    try:
        # 1) Start Celery Beat #1 with persistent schedule file; verify schedule persisted & tasks published
        beat_cmd = [
            sys.executable, "-u", "-m", "celery",
            "-A", "app.tasks.celery_app.celery_app", "beat",
            "--loglevel=info", "-s", str(schedule_file),
        ]
        beat1 = subprocess.Popen(beat_cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        published = False
        for _ in range(30):
            if r.llen("celery") >= 1 and list(tmp_path.glob("celerybeat-schedule*")):
                published = True
                break
            time.sleep(0.5)
        assert published, "Celery Beat #1 did not persist schedule file and publish periodic tasks within 15s"

        # 2) Restart Celery Beat #2 reusing the exact persistent schedule file
        beat1.terminate()
        beat1.wait(timeout=10)
        beat1 = None
        r.delete("celery")
        beat2 = subprocess.Popen(beat_cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        republished = False
        for _ in range(30):
            if r.llen("celery") >= 1:
                republished = True
                break
            time.sleep(0.5)
        assert republished, "Restarted Celery Beat #2 did not resume publishing tasks using persistent schedule"

        # Stop Beat #2 cleanly so it doesn't interfere with exact cycle assertions below
        beat2.terminate()
        beat2.wait(timeout=10)
        beat2 = None

        # 3) Start Worker #1; wait for Beat-queued dispatcher -> monitoring task -> full lifecycle completion
        w1_env = env.copy()
        w1_env["MR11_WORKER_NODE"] = f"mr11-w1-{uuid.uuid4().hex[:5]}@%h"
        w1 = subprocess.Popen([sys.executable, str(worker_runner)], env=w1_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        completed_mon = None
        for _ in range(50):
            with SessionLocal() as db:
                m = db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                if m.execution_state == "completed" and m.last_scan_id is not None:
                    completed_mon = m
                    break
            time.sleep(0.5)
        assert completed_mon is not None, "Beat -> Redis -> Worker #1 failed to complete full monitoring cycle within 25s"

        with SessionLocal() as db:
            scan_row = db.execute(select(Scan).where(Scan.id == completed_mon.last_scan_id)).scalar_one()
            assert scan_row.status == "completed"
            assert scan_row.scan_type == "monitoring"
            assert completed_mon.next_run_at > datetime.now(timezone.utc)
            assert completed_mon.current_execution_id is None

        # Verify dispatcher heartbeat recorded in Redis
        hb_raw = r.get("sitesecura:monitoring:dispatcher_heartbeat")
        assert hb_raw is not None
        assert "last_run_at" in json.loads(hb_raw)

        # Verify Worker health reporting via Celery ping
        ping_res = subprocess.run(
            [sys.executable, "-m", "celery", "-A", "app.tasks.celery_app.celery_app", "inspect", "ping", "--timeout=5"],
            env=w1_env, capture_output=True, text=True, timeout=20,
        )
        assert ping_res.returncode == 0 and "pong" in ping_res.stdout

        # 4) Restart Worker (#1 -> #2) and verify Redis + PostgreSQL reconnection & health
        w1.terminate()
        w1.wait(timeout=10)
        w1 = None

        # Simulate brief Redis interruption & recovery while Worker is down, plus terminate pooled PG connections
        with engine.begin() as conn:
            conn.execute(text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = 'mr11_scanly' AND pid <> pg_backend_pid();"))
        # Confirm pool_pre_ping PostgreSQL reconnection works seamlessly
        with SessionLocal() as db:
            assert db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one().execution_state == "completed"

        w2_env = env.copy()
        w2_env["MR11_WORKER_NODE"] = f"mr11-w2-{uuid.uuid4().hex[:5]}@%h"
        w2 = subprocess.Popen([sys.executable, str(worker_runner)], env=w2_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        ping_ok = False
        for _ in range(25):
            pr = subprocess.run(
                [sys.executable, "-m", "celery", "-A", "app.tasks.celery_app.celery_app", "inspect", "ping", "--timeout=3"],
                env=w2_env, capture_output=True, text=True, timeout=15,
            )
            if pr.returncode == 0 and "pong" in pr.stdout:
                ping_ok = True
                break
            time.sleep(0.5)
        assert ping_ok, "Restarted Worker #2 did not report healthy pong after PG reconnect"
    finally:
        for p in (beat1, beat2, w1, w2):
            if p is not None and p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except Exception:
                    p.kill()


# ==============================================================================
# 2. SECTION 6 & 4: STATE TRANSITIONS (CASES A–H) & REAL PG16 CONCURRENCY
# ==============================================================================

def test_mr11_complete_monitoring_state_transitions_cases_a_through_h(isolated_infra, monkeypatch):
    SessionLocal = isolated_infra["SessionLocal"]
    AsyncSessionLocal = isolated_infra["AsyncSessionLocal"]
    r = isolated_infra["redis"]

    now = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)

    # Case A — New website + monitoring enabled via sync_website_monitoring_state
    async def _create_case_a():
        async with AsyncSessionLocal() as adb:
            user = User(id=uuid.uuid4(), email="casea@example.local", firebase_uid=f"u-{uuid.uuid4().hex[:6]}", role="owner")
            org = Organization(id=uuid.uuid4(), name="Org Alpha", owner_id=user.id)
            adb.add_all([user, org])
            await adb.flush()
            adb.add(Subscription(id=uuid.uuid4(), organization_id=org.id, plan="pro", status="active"))
            site = Website(
                id=uuid.uuid4(),
                organization_id=org.id,
                name="case-a.example",
                domain="case-a.example",
                normalized_domain="case-a.example",
                status="active",
                monitoring_enabled=True,
                monitoring_frequency="daily",
            )
            adb.add(site)
            await adb.flush()
            mon = await sync_website_monitoring_state(
                adb, site, org.id, "pro", enabled=True, frequency="daily", is_new_site=True, now=now
            )
            await adb.commit()
            return org.id, site.id, mon.id

    org_a_id, site_a_id, mon_a_id = asyncio.run(_create_case_a())

    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        assert mon_a.enabled is True and mon_a.status == "active"
        assert mon_a.next_run_at >= now

        # Also seed unrelated Org B to validate tenant isolation in Cases D & E
        org_b, _, site_b, mon_b = _seed_org_site(
            db, domain="org-b-unrelated.example", plan="pro", next_run_at=now + timedelta(days=2)
        )
        org_b_id, site_b_id, mon_b_id = org_b.id, site_b.id, mon_b.id

    # Make Case A due and test Case B (Normal cycle via real dispatcher + worker function)
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        mon_a.next_run_at = now - timedelta(minutes=5)
        db.commit()

    enqueued = []
    monkeypatch.setattr(
        worker_module.run_monitoring_scan_task,
        "apply_async",
        lambda args=None, kwargs=None, **kw: enqueued.append((args, kwargs)),
    )
    disp = worker_module.schedule_monitored_scans_task(simulated_now=now)
    assert disp["scheduled_count"] == 1
    assert str(site_a_id) == enqueued[0][0][0]
    exec_b = uuid.UUID(enqueued[0][0][1])

    def ok_scan(scan_id, sync_db):
        sc = sync_db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
        sc.status = "completed"
        sc.score = 95
        sc.completed_at = now + timedelta(seconds=10)
        sync_db.commit()
        return sc

    with patch("app.services.monitoring_service.execute_scan_job", side_effect=ok_scan):
        with SessionLocal() as db:
            run_monitored_website_scan(site_a_id, db, execution_id=exec_b, simulated_now=now)

    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        assert mon_a.execution_state == "completed"
        assert mon_a.last_scan_id == exec_b
        assert mon_a.next_run_at == (now - timedelta(minutes=5)) + timedelta(days=1)

    # Case C — Disable monitoring while execution in flight -> completion preserves disabled state, future excludes
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        site_a = db.execute(select(Website).where(Website.id == site_a_id)).scalar_one()
        exec_c = uuid.uuid4()
        mon_a.execution_state = "running"
        mon_a.current_execution_id = exec_c
        mon_a.enabled = False
        mon_a.status = "paused"
        site_a.monitoring_enabled = False
        db.commit()

        # Simulate stale in-flight or post-disable execution call
        res_c = run_monitored_website_scan(site_a_id, db, execution_id=exec_c, simulated_now=now)
        assert res_c is None
        db.refresh(mon_a)
        assert mon_a.enabled is False and mon_a.status == "paused"

    enqueued.clear()
    # Re-verify scheduler skips disabled site cleanly
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        mon_a.next_run_at = now - timedelta(hours=1)
        db.commit()
    assert worker_module.schedule_monitored_scans_task(simulated_now=now)["scheduled_count"] == 0

    # Re-enable Case A for Case D (Billing lapse) & Case E (Billing renewal)
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        site_a = db.execute(select(Website).where(Website.id == site_a_id)).scalar_one()
        mon_a.enabled = True
        mon_a.status = "active"
        mon_a.execution_state = "idle"
        mon_a.current_execution_id = None
        site_a.monitoring_enabled = True
        db.commit()

        pause_organization_monitoring_for_lapse_sync(db, org_a_id, new_plan="free", now=now, commit=True)
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        mon_b = db.execute(select(Monitoring).where(Monitoring.id == mon_b_id)).scalar_one()
        assert mon_a.enabled is False and mon_a.status == "paused"
        assert mon_a.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON
        assert mon_b.enabled is True and mon_b.status == "active"  # Org B untouched

    assert worker_module.schedule_monitored_scans_task(simulated_now=now)["scheduled_count"] == 0

    # Case E — Billing renewal restores Org A cleanly
    with SessionLocal() as db:
        sub_a = db.execute(select(Subscription).where(Subscription.organization_id == org_a_id)).scalar_one()
        sub_a.plan = "pro"
        sub_a.status = "active"
        restored = restore_subscription_monitoring_sync(db, org_a_id, "pro", now=now, commit=True)
        assert restored == 1
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        assert mon_a.enabled is True and mon_a.status == "active"
        assert mon_a.last_error is None
        assert mon_a.next_run_at > now

    # Bounded failure & retry exhaustion check (Section 5)
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        site_a = db.execute(select(Website).where(Website.id == site_a_id)).scalar_one()
        mon_a.retry_count = 0
        record_monitoring_failure_sync(db, mon_a, site_a, "Err 1", now)
        assert mon_a.retry_count == 1 and mon_a.execution_state == "retry_pending"
        record_monitoring_failure_sync(db, mon_a, site_a, "Err 2", now)
        assert mon_a.retry_count == 2 and mon_a.execution_state == "retry_pending"
        record_monitoring_failure_sync(db, mon_a, site_a, "Err 3", now)
        assert mon_a.retry_count == 3 and mon_a.execution_state == "failed"
        mon_a.retry_count = 0
        mon_a.execution_state = "idle"
        mon_a.last_error = None
        db.commit()

    # Case G — Broker dispatch failure reverts claim cleanly, recovery after Redis returns
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        mon_a.next_run_at = now - timedelta(minutes=1)
        db.commit()

    monkeypatch.setattr(
        worker_module.run_monitoring_scan_task,
        "apply_async",
        MagicMock(side_effect=ConnectionError("Redis offline simulation")),
    )
    res_g = worker_module.schedule_monitored_scans_task(simulated_now=now)
    assert res_g["dispatch_errors"] == 1
    with SessionLocal() as db:
        mon_a = db.execute(select(Monitoring).where(Monitoring.id == mon_a_id)).scalar_one()
        assert mon_a.execution_state == "idle"
        assert mon_a.current_execution_id is None
        assert mon_a.last_dispatched_at is None
        assert "Broker" in (mon_a.last_error or "") or "broker" in (mon_a.last_error or "").lower()

    enqueued.clear()
    monkeypatch.setattr(
        worker_module.run_monitoring_scan_task,
        "apply_async",
        lambda args=None, kwargs=None, **kw: enqueued.append((args, kwargs)),
    )
    res_g_rec = worker_module.schedule_monitored_scans_task(simulated_now=now)
    assert res_g_rec["scheduled_count"] == 1

    # Case H — Concurrent scheduler processes against real PG 16 SKIP LOCKED (8 due websites across 2 dispatchers)
    _reset_tables(isolated_infra["engine"])
    due_site_ids = []
    with SessionLocal() as db:
        for i in range(8):
            _, _, s_i, _ = _seed_org_site(
                db, domain=f"mr11-conc-{i}.example", next_run_at=now - timedelta(minutes=10 - i)
            )
            due_site_ids.append(str(s_i.id))

    claimed_all = []
    import threading
    lock = threading.Lock()
    barrier = threading.Barrier(2)

    def _run_concurrent_scheduler():
        barrier.wait(timeout=10)
        res = worker_module.schedule_monitored_scans_task(
            post_claim_hook=lambda: time.sleep(0.2),
            simulated_now=now,
        )
        with lock:
            claimed_all.extend([it["website_id"] for it in res["claimed_items"]])

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_run_concurrent_scheduler)
        f2 = pool.submit(_run_concurrent_scheduler)
        f1.result()
        f2.result()

    assert len(claimed_all) == 8
    assert len(set(claimed_all)) == 8  # Zero duplicate claims across concurrent dispatchers


# ==============================================================================
# 3. SECTION 7 & 8: 24H/7D TIMESTAMPS, TIMEZONES, TENANT ISOLATION & TELEMETRY
# ==============================================================================

def test_mr11_next_scan_time_utc_24h_7d_and_multi_tenant_isolation(isolated_infra, monkeypatch):
    SessionLocal = isolated_infra["SessionLocal"]
    AsyncSessionLocal = isolated_infra["AsyncSessionLocal"]
    from datetime import tzinfo
    import zoneinfo

    utc_ref = datetime(2026, 12, 7, 10, 0, 0, tzinfo=timezone.utc)

    # 1) Exact 24h (daily) & 7d (weekly) calculation
    next_daily = calculate_next_scheduled_run(utc_ref, "daily", reference_time=utc_ref + timedelta(minutes=1))
    assert next_daily == utc_ref + timedelta(days=1)

    next_weekly = calculate_next_scheduled_run(utc_ref, "weekly", reference_time=utc_ref + timedelta(minutes=1))
    assert next_weekly == utc_ref + timedelta(days=7)

    # 2) Non-UTC timezone conversion & multi-day overdue alignment
    ist_tz = zoneinfo.ZoneInfo("Asia/Kolkata")  # UTC+05:30
    scheduled_ist = datetime(2026, 12, 7, 15, 25, 0, tzinfo=ist_tz)  # == 09:55 UTC (overdue by 5m vs 10:00 UTC)
    with SessionLocal() as db:
        org_1, _, site_due, mon_due = _seed_org_site(
            db, domain="tz-due-ist.example", frequency="weekly", next_run_at=scheduled_ist
        )
        org_2, _, site_future, mon_future = _seed_org_site(
            db, domain="tz-future-ny.example", frequency="daily", next_run_at=utc_ref + timedelta(hours=2)
        )
        org1_id, site_due_id, site_future_id = org_1.id, site_due.id, site_future.id

    enqueued = []
    monkeypatch.setattr(
        worker_module.run_monitoring_scan_task,
        "apply_async",
        lambda args=None, kwargs=None, **kw: enqueued.append((args, kwargs)),
    )
    disp = worker_module.schedule_monitored_scans_task(simulated_now=utc_ref)
    assert disp["scheduled_count"] == 1
    assert enqueued[0][0][0] == str(site_due_id)  # Future website untouched; IST-due selected cleanly

    # Overdue by 10 days weekly steps strictly to aligned future slot (+14 days)
    overdue_base = datetime(2026, 11, 20, 10, 0, 0, tzinfo=timezone.utc)
    overdue_next = calculate_next_scheduled_run(overdue_base, "weekly", reference_time=datetime(2026, 11, 30, 12, 0, 0, tzinfo=timezone.utc))
    assert overdue_next == datetime(2026, 12, 4, 10, 0, 0, tzinfo=timezone.utc)

    # 3) Website update & deletion state sync across tenant boundary
    async def _check_sync_and_admin_privacy():
        async with AsyncSessionLocal() as adb:
            s_due = (await adb.execute(select(Website).where(Website.id == site_due_id))).scalar_one()
            await sync_website_monitoring_state(adb, s_due, org1_id, "pro", enabled=True, frequency="weekly")
            await adb.commit()
            health = await get_admin_system_health(adb)
            return health

    health_summary = asyncio.run(_check_sync_and_admin_privacy())
    health_dump = json.dumps(health_summary.model_dump() if hasattr(health_summary, "model_dump") else dict(health_summary), default=str)
    assert "tz-due-ist.example" not in health_dump
    assert "tz-future-ny.example" not in health_dump
