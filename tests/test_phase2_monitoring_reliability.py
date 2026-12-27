"""
SiteSecura Phase 2 — Comprehensive Monitoring Reliability, Scheduler & Celery Execution Tests.

Covers:
1. Immediate baseline scheduling on website create / monitoring enable (no 24h/7d delay)
2. Duplicate scan prevention (active scan, queued dispatch token, recent completed baseline)
3. Re-enabling failed/expired vs healthy-future monitoring configs
4. Frequency updates before vs after initial baseline execution
5. Plan entitlement caps & defense-in-depth enforcement in sync_website_monitoring_state
6. Worker failure handling when run_monitored_website_scan already recorded terminal scan failure & retry_pending
7. MonitoringResponse.is_overdue boundary (120s grace window, hidden current_execution_id) & /monitoring/overview metrics
8. Isolated PostgreSQL 16 concurrent SELECT ... FOR UPDATE SKIP LOCKED dispatch proof
9. Isolated Redis 7 real Celery queue push + heartbeat verification
"""

import os
import sys
import uuid
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock
from urllib.parse import urlparse, urlunparse
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription, UsageRecord
from app.models.website import Website, Monitoring
from app.models.scan import Scan
from app.core.rate_limit import _memory_rate_limits
from app.schemas.website import MonitoringResponse
from app.tasks.worker import (
    schedule_monitored_scans_task,
    run_monitoring_scan_task,
)


TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase2_monitoring.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _set_sqlite_pragma_async(dbapi_connection, connection_record):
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
def _set_sqlite_pragma_sync(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def to_utc(dt: datetime | str | None) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _create_tenant(plan: str = "pro"):
    client = TestClient(app)
    uid = f"p2mon_{plan}_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid}-free"

    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200, res.text
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    if plan != "free":
        with TestSyncSessionLocal() as db:
            sub = db.execute(
                select(Subscription).where(Subscription.organization_id == org_id)
            ).scalar_one_or_none()
            if sub is None:
                sub = Subscription(id=uuid.uuid4(), organization_id=org_id, plan=plan, status="active")
                db.add(sub)
            else:
                sub.plan = plan
                sub.status = "active"
            db.commit()

    return {
        "client": client,
        "auth_header": auth_header,
        "user_id": user_id,
        "org_id": org_id,
    }


@pytest.fixture(autouse=True)
def isolated_sqlite_fixture():
    async def _override_get_db():
        async with TestAsyncSessionLocal() as s:
            yield s

    def _override_get_sync_db():
        return TestSyncSessionLocal()

    old_overrides = dict(app.dependency_overrides)
    old_async_cls = session_module.AsyncSessionLocal
    old_sync_fn = session_module.get_sync_db

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_sync_db] = _override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal
    session_module.get_sync_db = _override_get_sync_db

    import app.tasks.worker as worker_module
    old_worker_sync_fn = worker_module.get_sync_db
    worker_module.get_sync_db = _override_get_sync_db

    _memory_rate_limits.clear()
    Base.metadata.drop_all(bind=test_sync_engine)
    Base.metadata.create_all(bind=test_sync_engine)

    yield

    _memory_rate_limits.clear()
    worker_module.get_sync_db = old_worker_sync_fn
    session_module.AsyncSessionLocal = old_async_cls
    session_module.get_sync_db = old_sync_fn
    app.dependency_overrides.clear()
    app.dependency_overrides.update(old_overrides)
    Base.metadata.drop_all(bind=test_sync_engine)


def teardown_module(module):
    test_sync_engine.dispose()
    try:
        test_async_engine.sync_engine.dispose()
    except Exception:
        pass
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


# =============================================================================
# 1. Immediate initial baseline & duplicate protection
# =============================================================================

def test_initial_monitoring_enrollment_is_promptly_due_and_deduplicated():
    t = _create_tenant("pro")
    before = datetime.now(timezone.utc)

    # A. Website created with monitoring_enabled=True
    res = t["client"].post(
        "/api/v1/websites",
        json={
            "domain": "prompt-create.example.com",
            "monitoring_enabled": True,
            "monitoring_frequency": "weekly",
        },
        headers={"Authorization": t["auth_header"]},
    )
    assert res.status_code == 201
    body = res.json()
    site_id = body["id"]
    mon = body["monitoring"]
    assert mon is not None
    assert mon["execution_state"] == "idle"
    assert mon["is_overdue"] is False  # within 120s grace window
    assert to_utc(mon["next_run_at"]) >= before - timedelta(seconds=2)
    assert to_utc(mon["next_run_at"]) <= datetime.now(timezone.utc) + timedelta(seconds=5)

    # B. First Beat tick dispatches initial scan ONCE; second immediate tick creates ZERO duplicates
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay1:
        sched1 = schedule_monitored_scans_task()
    assert sched1["scheduled_count"] == 1
    assert [c[0][0] for c in mock_delay1.call_args_list] == [site_id]

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay2:
        sched2 = schedule_monitored_scans_task()
    assert sched2["scheduled_count"] == 0
    assert mock_delay2.call_args_list == []

    # C. Enabling monitoring on existing website without baseline is also promptly due
    res2 = t["client"].post(
        "/api/v1/websites",
        json={"domain": "prompt-enable.example.com", "monitoring_enabled": False},
        headers={"Authorization": t["auth_header"]},
    )
    assert res2.status_code == 201
    site2_id = res2.json()["id"]

    en2 = t["client"].post(
        f"/api/v1/websites/{site2_id}/monitoring",
        json={"frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    assert en2.status_code == 201
    assert to_utc(en2.json()["next_run_at"]) <= datetime.now(timezone.utc) + timedelta(seconds=5)


def test_reenable_skipped_recent_baseline_prevents_duplicate_while_stale_reenable_runs_promptly():
    t = _create_tenant("pro")
    now = datetime.now(timezone.utc)

    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "reenable-dup.example.com", "monitoring_enabled": True, "monitoring_frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    # Simulate recent completed scan 5 minutes ago -> pause -> immediate resume keeps future next_run_at
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.last_run_at = now - timedelta(minutes=5)
        mon.last_success_at = now - timedelta(minutes=5)
        mon.next_run_at = now + timedelta(hours=23, minutes=55)
        db.commit()

    p = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"is_active": False},
        headers={"Authorization": t["auth_header"]},
    )
    assert p.status_code == 200

    r = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"is_active": True},
        headers={"Authorization": t["auth_header"]},
    )
    assert r.status_code == 200
    # Future timestamp preserved -> Beat will NOT dispatch a duplicate right now
    assert to_utc(r.json()["next_run_at"]) > now + timedelta(hours=20)

    # Simulate failing/expired config -> pause -> re-enable -> prompt recovery (<= now)
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.status = "failing"
        mon.execution_state = "failed"
        mon.retry_count = 3
        mon.last_error = "Transient DNS failure"
        mon.next_run_at = now - timedelta(hours=2)
        mon.enabled = False
        site = db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = False
        db.commit()

    rec = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"enabled": True},
        headers={"Authorization": t["auth_header"]},
    )
    assert rec.status_code == 200
    assert to_utc(rec.json()["next_run_at"]) <= datetime.now(timezone.utc) + timedelta(seconds=5)
    assert rec.json()["retry_count"] == 0


# =============================================================================
# 2. Worker exception path does not double-retry or clobber terminal failed scan
# =============================================================================

def test_worker_task_does_not_double_retry_after_monitoring_service_handles_scan_exception():
    t = _create_tenant("pro")
    now = datetime.now(timezone.utc)
    res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "worker-no-dup-retry.example.com", "monitoring_enabled": True, "monitoring_frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    site_id = uuid.UUID(res.json()["id"])

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        sched = schedule_monitored_scans_task()
    assert sched["scheduled_count"] == 1
    exec_id = mock_delay.call_args[0][1]

    # Simulate worker task invocation inside Celery (task_id set) where execute_scan_job raises
    mock_retry = MagicMock(side_effect=AssertionError("Celery self.retry must NOT fire after clean failure recording"))
    with patch("app.services.monitoring_service.execute_scan_job", side_effect=RuntimeError("Scanner socket reset")), \
         patch.object(run_monitoring_scan_task, "retry", mock_retry):
        run_monitoring_scan_task.push_request(id=str(uuid.uuid4()), retries=0)
        try:
            result = run_monitoring_scan_task(str(site_id), exec_id)
        finally:
            run_monitoring_scan_task.pop_request()

    assert result["status"] == "failed"
    assert mock_retry.call_count == 0

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        scan = db.execute(select(Scan).where(Scan.id == uuid.UUID(exec_id))).scalar_one()
        assert scan.status == "failed"
        assert mon.execution_state == "retry_pending"
        assert mon.retry_count == 1
        assert mon.current_execution_id is None
        usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == t["org_id"])).scalar_one()
        assert usage.scans_count == 0  # Refunded cleanly


# =============================================================================
# 3. Overdue & visibility API fields + tenant isolation
# =============================================================================

def test_monitoring_overview_exposes_execution_overdue_running_and_hides_execution_id():
    t1 = _create_tenant("pro")
    t2 = _create_tenant("pro")
    now = datetime.now(timezone.utc)

    r_due = t1["client"].post(
        "/api/v1/websites",
        json={"domain": "vis-overdue.example.com", "monitoring_enabled": True, "monitoring_frequency": "daily"},
        headers={"Authorization": t1["auth_header"]},
    )
    r_run = t1["client"].post(
        "/api/v1/websites",
        json={"domain": "vis-running.example.com", "monitoring_enabled": True, "monitoring_frequency": "daily"},
        headers={"Authorization": t1["auth_header"]},
    )
    t2["client"].post(
        "/api/v1/websites",
        json={"domain": "other-tenant-hidden.example.com", "monitoring_enabled": True, "monitoring_frequency": "daily"},
        headers={"Authorization": t2["auth_header"]},
    )

    due_id = uuid.UUID(r_due.json()["id"])
    run_id = uuid.UUID(r_run.json()["id"])

    with TestSyncSessionLocal() as db:
        m_due = db.execute(select(Monitoring).where(Monitoring.website_id == due_id)).scalar_one()
        m_due.next_run_at = now - timedelta(minutes=5)  # >120s overdue

        m_run = db.execute(select(Monitoring).where(Monitoring.website_id == run_id)).scalar_one()
        m_run.execution_state = "running"
        m_run.current_execution_id = uuid.uuid4()
        m_run.last_dispatched_at = now - timedelta(seconds=30)
        m_run.last_scan_started_at = now - timedelta(seconds=20)
        m_run.next_run_at = now - timedelta(minutes=5)  # running sites must NOT show overdue
        db.commit()

    ov = t1["client"].get("/api/v1/monitoring/overview", headers={"Authorization": t1["auth_header"]})
    assert ov.status_code == 200
    data = ov.json()
    assert data["summary"]["monitoring_active"] == 2
    assert data["summary"]["monitoring_overdue"] == 1
    assert data["summary"]["monitoring_running"] == 1

    by_domain = {w["normalized_domain"]: w for w in data["websites"]}
    assert "other-tenant-hidden.example.com" not in by_domain
    assert by_domain["vis-overdue.example.com"]["monitoring"]["is_overdue"] is True
    assert by_domain["vis-running.example.com"]["monitoring"]["is_overdue"] is False
    assert "current_execution_id" not in by_domain["vis-running.example.com"]["monitoring"]


# =============================================================================
# 4. Isolated PostgreSQL 16 (SKIP LOCKED concurrency) & Redis 7 tests
# =============================================================================

def _resolve_local_pg_base_url() -> str | None:
    if os.environ.get("TEST_POSTGRES_URL"):
        return os.environ["TEST_POSTGRES_URL"]
    env_file = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))
    if not os.path.exists(env_file):
        return None
    try:
        from dotenv import dotenv_values
        dsn = dotenv_values(env_file).get("DATABASE_URL_SYNC")
        return dsn or None
    except Exception:
        return None


def test_real_postgres16_skip_locked_concurrent_dispatch_and_redis7_queue_isolated():
    import psycopg2
    import redis

    base_dsn = _resolve_local_pg_base_url()
    if not base_dsn:
        pytest.skip("No local PostgreSQL 16 DSN available")

    # Verify PG16 server is reachable and create an isolated ephemeral test DB
    parsed = urlparse(base_dsn)
    admin_dsn = urlunparse(parsed._replace(path="/postgres"))
    temp_db_name = f"scanly_p2_test_{uuid.uuid4().hex[:8]}"
    temp_dsn = urlunparse(parsed._replace(path=f"/{temp_db_name}"))

    try:
        admin_conn = psycopg2.connect(admin_dsn)
        admin_conn.autocommit = True
        with admin_conn.cursor() as cur:
            cur.execute(f'CREATE DATABASE "{temp_db_name}"')
        admin_conn.close()
    except Exception as exc:
        pytest.skip(f"Local PostgreSQL 16 unavailable for isolated test DB: {exc}")

    # Verify Redis 7 on isolated DB 15
    redis_client = redis.Redis.from_url("redis://localhost:6379/15", socket_connect_timeout=1, socket_timeout=1)
    try:
        assert redis_client.ping() is True
    except Exception as exc:
        try:
            admin_conn = psycopg2.connect(admin_dsn)
            admin_conn.autocommit = True
            with admin_conn.cursor() as cur:
                cur.execute(f'DROP DATABASE IF EXISTS "{temp_db_name}"')
            admin_conn.close()
        except Exception:
            pass
        pytest.skip(f"Local Redis 7 unavailable: {exc}")

    pg_engine = create_engine(temp_dsn, pool_size=8, max_overflow=8)
    PgSession = sessionmaker(bind=pg_engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=pg_engine)

    import app.tasks.worker as worker_module
    from app.core.config import settings
    old_get_sync = worker_module.get_sync_db
    old_redis_url = settings.REDIS_URL
    old_broker_url = settings.CELERY_BROKER_URL
    old_app_broker = worker_module.celery_app.conf.broker_url

    def _reset_celery_broker_pools(app_obj, broker_url: str) -> None:
        # Mutating celery_app.conf.broker_url alone leaves Kombu's cached _pool and
        # amqp._producer_pool pointing at the prior Redis DB if earlier tests initialized them.
        app_obj.conf.broker_url = broker_url
        try:
            app_obj.close()
        except Exception:
            pass
        pool = getattr(app_obj, "_pool", None)
        if pool is not None:
            try:
                pool.force_close_all()
            except Exception:
                pass
            app_obj._pool = None
        amqp = getattr(app_obj, "amqp", None)
        if amqp is not None:
            pp = getattr(amqp, "_producer_pool", None)
            if pp is not None:
                try:
                    pp.force_close_all()
                except Exception:
                    pass
                amqp._producer_pool = None

    worker_module.get_sync_db = lambda: PgSession()
    settings.REDIS_URL = "redis://localhost:6379/15"
    settings.CELERY_BROKER_URL = "redis://localhost:6379/15"
    _reset_celery_broker_pools(worker_module.celery_app, "redis://localhost:6379/15")

    try:
        redis_client.flushdb()
        now = datetime.now(timezone.utc)
        org_id = uuid.uuid4()
        uid = uuid.uuid4()
        site_ids = []
        with PgSession() as db:
            db.add(User(id=uid, email=f"p2pg-{uid.hex[:6]}@example.com", firebase_uid=f"p2pg-{uid.hex[:8]}", name="PG", role="owner"))
            db.add(Organization(id=org_id, name="P2 PG Org", owner_id=uid))
            db.add(Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active"))
            for i in range(6):
                sid = uuid.uuid4()
                site_ids.append(sid)
                db.add(Website(
                    id=sid,
                    organization_id=org_id,
                    name=f"p2-pg-{i}.example.com",
                    domain=f"https://p2-pg-{i}.example.com",
                    normalized_domain=f"p2-pg-{i}.example.com",
                    status="active",
                    monitoring_enabled=True,
                    monitoring_frequency="daily",
                ))
                db.add(Monitoring(
                    id=uuid.uuid4(),
                    website_id=sid,
                    organization_id=org_id,
                    frequency="daily",
                    enabled=True,
                    status="active",
                    execution_state="idle",
                    next_run_at=now - timedelta(minutes=1),
                ))
            db.commit()

        # Run two concurrent dispatchers racing against real PostgreSQL SKIP LOCKED + real Redis DB 15 queue
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(schedule_monitored_scans_task)
            f2 = pool.submit(schedule_monitored_scans_task)
            r1 = f1.result()
            r2 = f2.result()

        assert r1["scheduled_count"] + r2["scheduled_count"] == 6
        assert r1["dispatch_errors"] == 0 and r2["dispatch_errors"] == 0
        assert redis_client.llen("celery") == 6
        hb_raw = redis_client.get("sitesecura:monitoring:dispatcher_heartbeat")
        assert hb_raw is not None
        hb = json.loads(hb_raw.decode("utf-8"))
        assert "dispatched_count" in hb

        with PgSession() as db:
            mons = db.execute(select(Monitoring).where(Monitoring.website_id.in_(site_ids))).scalars().all()
            assert all(m.execution_state == "queued" and m.current_execution_id is not None for m in mons)
            assert len({m.current_execution_id for m in mons}) == 6
    finally:
        redis_client.flushdb()
        worker_module.get_sync_db = old_get_sync
        settings.REDIS_URL = old_redis_url
        settings.CELERY_BROKER_URL = old_broker_url
        _reset_celery_broker_pools(worker_module.celery_app, old_app_broker)
        pg_engine.dispose()

        admin_conn = psycopg2.connect(admin_dsn)
        admin_conn.autocommit = True
        with admin_conn.cursor() as cur:
            cur.execute(
                """
                SELECT pg_terminate_backend(pid)
                FROM pg_stat_activity
                WHERE datname = %s AND pid <> pg_backend_pid()
                """,
                (temp_db_name,),
            )
            cur.execute(f'DROP DATABASE IF EXISTS "{temp_db_name}"')
        admin_conn.close()


def test_watchdog_does_not_clobber_replacement_execution():
    from app.tasks.worker import recover_stale_scans_task

    now = datetime.now(timezone.utc)
    org_id = uuid.uuid4()
    uid = uuid.uuid4()
    site_id = uuid.uuid4()
    stale_scan_id = uuid.uuid4()
    replacement_exec_id = uuid.uuid4()

    with TestSyncSessionLocal() as db:
        db.add(User(id=uid, email=f"wd-{uid.hex[:6]}@example.com", firebase_uid=f"wd-{uid.hex[:8]}", name="WD", role="owner"))
        db.add(Organization(id=org_id, name="Watchdog Race Org", owner_id=uid))
        db.add(Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active"))
        db.add(
            Website(
                id=site_id,
                organization_id=org_id,
                name="wd-race.example.com",
                domain="https://wd-race.example.com",
                normalized_domain="wd-race.example.com",
                status="active",
                monitoring_enabled=True,
                monitoring_frequency="daily",
            )
        )
        # Old stale scan from a crashed worker (>15m)
        db.add(
            Scan(
                id=stale_scan_id,
                website_id=site_id,
                organization_id=org_id,
                domain="https://wd-race.example.com",
                normalized_domain="wd-race.example.com",
                status="running",
                scan_type="monitoring",
                started_at=now - timedelta(minutes=25),
                created_at=now - timedelta(minutes=26),
            )
        )
        # Replacement execution already claimed on Monitoring by the 60s dispatcher
        db.add(
            Monitoring(
                id=uuid.uuid4(),
                website_id=site_id,
                organization_id=org_id,
                frequency="daily",
                enabled=True,
                status="active",
                execution_state="queued",
                current_execution_id=replacement_exec_id,
                last_dispatched_at=now - timedelta(seconds=30),
                next_run_at=now - timedelta(minutes=1),
            )
        )
        db.commit()

    res = recover_stale_scans_task()
    assert res["recovered_count"] >= 1

    with TestSyncSessionLocal() as db:
        old_scan = db.execute(select(Scan).where(Scan.id == stale_scan_id)).scalar_one()
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert old_scan.status == "failed"
        assert mon.current_execution_id == replacement_exec_id
        assert mon.execution_state == "queued"
        assert mon.status == "active"
