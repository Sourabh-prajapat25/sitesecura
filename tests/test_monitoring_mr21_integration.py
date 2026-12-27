"""
SiteSecura - Phase MR-2.1: Real PostgreSQL, Redis, Celery & Migration 017 Integration Suite

Requires isolated test environment variables:
  TEST_POSTGRES_URL = postgresql+psycopg2://...
  TEST_POSTGRES_ASYNC_URL = postgresql+asyncpg://...
  TEST_REDIS_URL = redis://127.0.0.1:56379/1

Never points at production databases or sends external network/email/payment traffic.
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import pytest
import redis
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))


def _integration_env_ready() -> bool:
    pg_url = os.getenv("TEST_POSTGRES_URL")
    redis_url = os.getenv("TEST_REDIS_URL")
    if not pg_url or not redis_url:
        return False
    try:
        import psycopg2
        raw_pg = pg_url.replace("postgresql+psycopg2://", "postgresql://")
        c = psycopg2.connect(raw_pg, connect_timeout=2)
        c.close()
        r = redis.from_url(redis_url, socket_connect_timeout=2)
        r.ping()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _integration_env_ready(),
    reason="Isolated TEST_POSTGRES_URL and TEST_REDIS_URL services not available",
)


def _run_alembic(sync_url: str, async_url: str, *args: str):
    """Runs real Alembic CLI in an isolated subprocess (matching production migration invocation)."""
    api_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api"))
    env = os.environ.copy()
    env["DATABASE_URL_SYNC"] = sync_url
    env["DATABASE_URL"] = async_url
    env["ENVIRONMENT"] = "test"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=api_dir,
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"alembic {' '.join(args)} failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    return res


def _reset_schema_and_upgrade_to_revision(engine, sync_url: str, async_url: str, revision: str):
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
        # Widen version_num before running chain because pre-existing 014 is 36 chars (> default 32)
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(128) NOT NULL PRIMARY KEY);"))
    _run_alembic(sync_url, async_url, "upgrade", revision)
    return (sync_url, async_url)


def _reset_schema_and_upgrade_to_016(engine, sync_url: str, async_url: str):
    return _reset_schema_and_upgrade_to_revision(engine, sync_url, async_url, "016_monitoring_reliability")


def _reset_schema_and_upgrade_to_head(engine, sync_url: str, async_url: str):
    return _reset_schema_and_upgrade_to_revision(engine, sync_url, async_url, "head")


def _current_alembic_head() -> str:
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    cfg = Config(os.path.join(repo_root, "apps", "api", "alembic.ini"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    assert head is not None
    return head


def _get_pg_urls():
    sync_url = os.environ["TEST_POSTGRES_URL"]
    async_url = os.getenv("TEST_POSTGRES_ASYNC_URL") or sync_url.replace(
        "postgresql+psycopg2://", "postgresql+asyncpg://"
    ).replace("postgresql://", "postgresql+asyncpg://")
    return sync_url, async_url


def _bind_app_to_isolated_services(sync_url: str, async_url: str, redis_url: str):
    import app.db.session as session_module
    import app.tasks.worker as worker_module
    from app.core.config import settings
    from app.tasks.celery_app import celery_app

    engine = create_engine(sync_url, pool_size=10, max_overflow=10)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    async_engine = create_async_engine(async_url, poolclass=NullPool)
    AsyncSessionLocal = async_sessionmaker(
        bind=async_engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False
    )

    session_module.sync_engine = engine
    session_module.SyncSessionLocal = SessionLocal
    session_module.async_engine = async_engine
    session_module.AsyncSessionLocal = AsyncSessionLocal
    worker_module.get_sync_db = lambda: SessionLocal()

    settings.DATABASE_URL = async_url
    settings.DATABASE_URL_SYNC = sync_url
    settings.REDIS_URL = redis_url
    settings.CELERY_BROKER_URL = redis_url
    settings.CELERY_RESULT_BACKEND = redis_url

    celery_app.conf.broker_url = redis_url
    celery_app.conf.result_backend = redis_url
    return engine, SessionLocal, async_engine, AsyncSessionLocal, celery_app


# =========================================================================
# PHASE 3: Migration 017 Against Real PostgreSQL (All 12 Required Scenarios)
# =========================================================================
def test_phase3_migration_017_all_legacy_scenarios_on_postgres():
    sync_url, async_url = _get_pg_urls()
    engine = create_engine(sync_url)
    cfg = _reset_schema_and_upgrade_to_016(engine, sync_url, async_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    from sqlalchemy import Boolean, Column, DateTime, MetaData, String, Table, Uuid, Integer, select as sa_select
    from app.models.user import User, Organization, OrganizationMember
    from app.models.website import Website, Monitoring
    from app.models.scan import Scan, ScanCheck

    # Historical 016/017 Core table definitions matching revisions prior to 019 (last_webhook_event_at)
    # and 021 (availability_status, consecutive_down_count) so legacy migration compatibility is
    # verified without relying on later ORM columns.
    legacy_meta = MetaData()
    legacy_subscriptions = Table(
        "subscriptions",
        legacy_meta,
        Column("id", Uuid(as_uuid=True), primary_key=True),
        Column("organization_id", Uuid(as_uuid=True), nullable=False),
        Column("plan", String, nullable=False),
        Column("status", String, nullable=False),
        Column("provider", String, nullable=False),
        Column("currency", String, nullable=False),
        Column("billing_interval", String, nullable=False),
        Column("cancel_at_period_end", Boolean, nullable=False),
    )
    legacy_websites = Table(
        "websites",
        legacy_meta,
        Column("id", Uuid(as_uuid=True), primary_key=True),
        Column("monitoring_enabled", Boolean, nullable=False),
        Column("monitoring_frequency", String, nullable=True),
    )
    legacy_monitoring = Table(
        "monitoring",
        legacy_meta,
        Column("id", Uuid(as_uuid=True), primary_key=True),
        Column("website_id", Uuid(as_uuid=True), nullable=False),
        Column("organization_id", Uuid(as_uuid=True), nullable=True),
        Column("enabled", Boolean, nullable=False),
        Column("frequency", String, nullable=False),
        Column("status", String, nullable=False),
        Column("execution_state", String, nullable=False),
        Column("next_run_at", DateTime(timezone=True), nullable=True),
        Column("last_error", String, nullable=True),
        Column("retry_count", Integer, nullable=True),
    )

    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        u1 = User(id=uuid.uuid4(), email="org1@example.com", firebase_uid="u1", name="Org 1", role="owner")
        u2 = User(id=uuid.uuid4(), email="org2@example.com", firebase_uid="u2", name="Org 2", role="owner")
        u3 = User(id=uuid.uuid4(), email="org3@example.com", firebase_uid="u3", name="Org 3", role="owner")
        db.add_all([u1, u2, u3])

        org_pro = Organization(id=uuid.uuid4(), name="Org Pro")
        org_basic = Organization(id=uuid.uuid4(), name="Org Basic")
        org_inactive = Organization(id=uuid.uuid4(), name="Org Canceled")
        db.add_all([org_pro, org_basic, org_inactive])
        db.flush()

        db.add_all([
            OrganizationMember(id=uuid.uuid4(), organization_id=org_pro.id, user_id=u1.id, role="owner"),
            OrganizationMember(id=uuid.uuid4(), organization_id=org_basic.id, user_id=u2.id, role="owner"),
            OrganizationMember(id=uuid.uuid4(), organization_id=org_inactive.id, user_id=u3.id, role="owner"),
        ])
        db.execute(
            legacy_subscriptions.insert(),
            [
                {
                    "id": uuid.uuid4(), "organization_id": org_pro.id, "plan": "pro", "status": "active",
                    "provider": "none", "currency": "inr", "billing_interval": "month", "cancel_at_period_end": False,
                },
                {
                    "id": uuid.uuid4(), "organization_id": org_basic.id, "plan": "basic", "status": "active",
                    "provider": "none", "currency": "inr", "billing_interval": "month", "cancel_at_period_end": False,
                },
                {
                    "id": uuid.uuid4(), "organization_id": org_inactive.id, "plan": "pro", "status": "canceled",
                    "provider": "none", "currency": "inr", "billing_interval": "month", "cancel_at_period_end": False,
                },
            ],
        )

        # 1. Website enabled, NO Monitoring row (org_pro)
        w_missing = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="missing-mon.com", domain="missing-mon.com",
            normalized_domain="missing-mon.com", status="active", monitoring_enabled=True, monitoring_frequency="daily"
        )
        # 2. Website with valid existing Monitoring row (org_pro)
        w_valid = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="valid-mon.com", domain="valid-mon.com",
            normalized_domain="valid-mon.com", status="active", monitoring_enabled=True, monitoring_frequency="weekly"
        )
        # 3. Monitoring row with NULL organization_id
        w_null_org = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="null-org.com", domain="null-org.com",
            normalized_domain="null-org.com", status="active", monitoring_enabled=True, monitoring_frequency="weekly"
        )
        # 4. Monitoring row with CONFLICTING organization_id + legacy 'error' status
        w_conflict_org = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="conflict-org.com", domain="conflict-org.com",
            normalized_domain="conflict-org.com", status="active", monitoring_enabled=True, monitoring_frequency="weekly"
        )
        # 5. Website belonging to INACTIVE subscription (enabled=True before 017)
        w_inactive = Website(
            id=uuid.uuid4(), organization_id=org_inactive.id, name="inactive-sub.com", domain="inactive-sub.com",
            normalized_domain="inactive-sub.com", status="active", monitoring_enabled=True, monitoring_frequency="daily"
        )
        # 6a. User explicitly disabled cleanly
        w_user_off = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="user-off.com", domain="user-off.com",
            normalized_domain="user-off.com", status="active", monitoring_enabled=False, monitoring_frequency="weekly"
        )
        # 6b. User disabled via legacy PATCH (Website.monitoring_enabled=False, Monitoring.enabled=True!)
        w_legacy_off = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="legacy-off.com", domain="legacy-off.com",
            normalized_domain="legacy-off.com", status="active", monitoring_enabled=False, monitoring_frequency="weekly"
        )
        # 7. Basic plan website with daily frequency
        w_basic_daily = Website(
            id=uuid.uuid4(), organization_id=org_basic.id, name="basic-daily.com", domain="basic-daily.com",
            normalized_domain="basic-daily.com", status="active", monitoring_enabled=True, monitoring_frequency="daily"
        )
        # 8. Invalid legacy frequency ("hourly")
        w_bad_freq = Website(
            id=uuid.uuid4(), organization_id=org_pro.id, name="bad-freq.com", domain="bad-freq.com",
            normalized_domain="bad-freq.com", status="active", monitoring_enabled=True, monitoring_frequency="hourly"
        )
        db.add_all([w_missing, w_valid, w_null_org, w_conflict_org, w_inactive, w_user_off, w_legacy_off, w_basic_daily, w_bad_freq])
        db.flush()

        existing_next = now + timedelta(days=4)
        db.execute(
            legacy_monitoring.insert(),
            [
                {
                    "id": uuid.uuid4(), "website_id": w_valid.id, "organization_id": org_pro.id, "enabled": True,
                    "frequency": "weekly", "status": "active", "execution_state": "idle", "next_run_at": existing_next,
                },
                {
                    "id": uuid.uuid4(), "website_id": w_null_org.id, "organization_id": None, "enabled": True,
                    "frequency": "weekly", "status": "active", "execution_state": "idle", "next_run_at": None,
                },
                {
                    "id": uuid.uuid4(), "website_id": w_conflict_org.id, "organization_id": org_inactive.id, "enabled": True,
                    "frequency": "weekly", "status": "error", "execution_state": "idle", "next_run_at": None,
                },
                {
                    "id": uuid.uuid4(), "website_id": w_user_off.id, "organization_id": org_pro.id, "enabled": False,
                    "frequency": "weekly", "status": "paused", "execution_state": "idle", "next_run_at": None,
                },
                {
                    "id": uuid.uuid4(), "website_id": w_legacy_off.id, "organization_id": org_pro.id, "enabled": True,
                    "frequency": "weekly", "status": "active", "execution_state": "idle", "next_run_at": now + timedelta(days=2),
                },
                {
                    "id": uuid.uuid4(), "website_id": w_basic_daily.id, "organization_id": org_basic.id, "enabled": True,
                    "frequency": "daily", "status": "active", "execution_state": "idle", "next_run_at": now + timedelta(hours=12),
                },
                {
                    "id": uuid.uuid4(), "website_id": w_bad_freq.id, "organization_id": org_pro.id, "enabled": True,
                    "frequency": "hourly", "status": "active", "execution_state": "idle", "next_run_at": None,
                },
            ],
        )

        # Existing historical scan & check that MUST remain untouched
        hist_scan = Scan(
            id=uuid.uuid4(), organization_id=org_pro.id, website_id=w_valid.id,
            domain="valid-mon.com", normalized_domain="valid-mon.com",
            status="completed", scan_type="manual", score=88, risk_level="Good",
            passed_checks_count=10, total_checks_count=12, completed_at=now - timedelta(days=3),
        )
        db.add(hist_scan)
        db.flush()
        hist_check = ScanCheck(
            id=uuid.uuid4(), scan_id=hist_scan.id, check_type="ssl_tls", name="TLS Check",
            status="pass", severity="info", score_impact=0, title="Valid TLS", summary="OK",
        )
        db.add(hist_check)
        db.flush()

        ids = {
            "org_pro": org_pro.id, "org_basic": org_basic.id, "org_inactive": org_inactive.id,
            "w_missing": w_missing.id, "w_valid": w_valid.id, "w_null_org": w_null_org.id,
            "w_conflict": w_conflict_org.id, "w_inactive": w_inactive.id,
            "w_user_off": w_user_off.id, "w_legacy_off": w_legacy_off.id,
            "w_basic": w_basic_daily.id, "w_bad_freq": w_bad_freq.id,
            "hist_scan": hist_scan.id, "hist_check": hist_check.id,
        }
        db.commit()

    # Execute Alembic upgrade to 017
    _run_alembic(*cfg, "upgrade", "017_repair_orphaned_monitoring")

    # Verify head revision
    with engine.connect() as conn:
        rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        assert rev == "017_repair_orphaned_monitoring"

    with SessionLocal() as db:
        # 1. Missing Monitoring created cleanly & staggered in future
        m_miss = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_missing"])).mappings().all()
        assert len(m_miss) == 1
        assert m_miss[0]["organization_id"] == ids["org_pro"]
        assert m_miss[0]["enabled"] is True
        assert m_miss[0]["frequency"] == "daily"
        assert m_miss[0]["next_run_at"] >= datetime.now(timezone.utc) + timedelta(minutes=4)

        # 2. Valid row preserved cleanly
        m_val = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_valid"])).mappings().one()
        assert abs((m_val["next_run_at"] - existing_next).total_seconds()) < 1

        # 3. NULL org_id backfilled from Website
        m_no = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_null_org"])).mappings().one()
        assert m_no["organization_id"] == ids["org_pro"]
        assert m_no["next_run_at"] is not None

        # 4. Conflicting org_id corrected from Website & 'error' -> 'failing'
        m_conf = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_conflict"])).mappings().one()
        assert m_conf["organization_id"] == ids["org_pro"]
        assert m_conf["status"] == "failing"

        # 5. Inactive subscription website NOT enabled
        s_inact = db.execute(sa_select(legacy_websites).where(legacy_websites.c.id == ids["w_inactive"])).mappings().one()
        m_inact = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_inactive"])).mappings().one_or_none()
        assert s_inact["monitoring_enabled"] is False
        assert m_inact is None

        # 6a & 6b. Owner-disabled and legacy-disabled remain disabled
        for key in ("w_user_off", "w_legacy_off"):
            s_off = db.execute(sa_select(legacy_websites).where(legacy_websites.c.id == ids[key])).mappings().one()
            m_off = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids[key])).mappings().one()
            assert s_off["monitoring_enabled"] is False
            assert m_off["enabled"] is False
            assert m_off["status"] == "paused"

        # 7. Basic daily clamped to weekly
        m_bas = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_basic"])).mappings().one()
        s_bas = db.execute(sa_select(legacy_websites).where(legacy_websites.c.id == ids["w_basic"])).mappings().one()
        assert m_bas["frequency"] == "weekly"
        assert s_bas["monitoring_frequency"] == "weekly"

        # 8. Invalid frequency normalized to weekly
        m_bf = db.execute(sa_select(legacy_monitoring).where(legacy_monitoring.c.website_id == ids["w_bad_freq"])).mappings().one()
        s_bf = db.execute(sa_select(legacy_websites).where(legacy_websites.c.id == ids["w_bad_freq"])).mappings().one()
        assert m_bf["frequency"] == "weekly"
        assert s_bf["monitoring_frequency"] == "weekly"

        # 9. Historical scan & check untouched
        s_hist = db.execute(select(Scan).where(Scan.id == ids["hist_scan"])).scalar_one()
        c_hist = db.execute(select(ScanCheck).where(ScanCheck.id == ids["hist_check"])).scalar_one()
        assert s_hist.score == 88
        assert c_hist.name == "TLS Check"

        # Staggered times: ensure missing-mon was staggered (> now+3m); invalid freq/null-org/conflict-org also staggered
        assert m_miss[0]["next_run_at"] >= datetime.now(timezone.utc) + timedelta(minutes=3)
        staggered_times = [m_miss[0]["next_run_at"], m_no["next_run_at"], m_conf["next_run_at"], m_bf["next_run_at"]]
        assert len({t.isoformat() for t in staggered_times}) == 4

    # Safe downgrade + re-upgrade verification (plus second idempotent upgrade)
    _run_alembic(*cfg, "downgrade", "016_monitoring_reliability")
    _run_alembic(*cfg, "upgrade", "017_repair_orphaned_monitoring")
    _run_alembic(*cfg, "upgrade", "head")
    # Repeat idempotent repair check: zero duplicates created
    with SessionLocal() as db:
        assert len(db.execute(select(Monitoring)).scalars().all()) == 8

    engine.dispose()


# =========================================================================
# PHASE 4: Real PostgreSQL SKIP LOCKED Row Contention & Rollback Release
# =========================================================================
def test_phase4_postgres_skip_locked_lock_contention_and_rollback():
    sync_url, async_url = _get_pg_urls()
    redis_url = os.environ["TEST_REDIS_URL"]
    engine, SessionLocal, async_engine, _, _ = _bind_app_to_isolated_services(sync_url, async_url, redis_url)
    _reset_schema_and_upgrade_to_head(engine, sync_url, async_url)

    from app.models.user import User, Organization
    from app.models.billing import Subscription
    from app.models.website import Website, Monitoring
    from app.tasks.worker import schedule_monitored_scans_task

    now = datetime.now(timezone.utc)
    org_id = uuid.uuid4()
    s1_id, s2_id = uuid.uuid4(), uuid.uuid4()

    with SessionLocal() as db:
        db.add(User(id=uuid.uuid4(), email="locktest@example.com", firebase_uid="locktest", name="Lock", role="owner"))
        db.add(Organization(id=org_id, name="Lock Org"))
        db.add(Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active"))
        db.add_all([
            Website(id=s1_id, organization_id=org_id, name="lock1.example.com", domain="lock1.example.com", normalized_domain="lock1.example.com", status="active", monitoring_enabled=True),
            Website(id=s2_id, organization_id=org_id, name="lock2.example.com", domain="lock2.example.com", normalized_domain="lock2.example.com", status="active", monitoring_enabled=True),
            Monitoring(id=uuid.uuid4(), website_id=s1_id, organization_id=org_id, frequency="weekly", enabled=True, status="active", execution_state="idle", next_run_at=now - timedelta(minutes=10)),
            Monitoring(id=uuid.uuid4(), website_id=s2_id, organization_id=org_id, frequency="weekly", enabled=True, status="active", execution_state="idle", next_run_at=now - timedelta(minutes=5)),
        ])
        db.commit()

    # Session A locks Monitoring row for s1 via FOR UPDATE without committing yet
    sess_a = SessionLocal()
    try:
        locked_m1 = sess_a.execute(
            select(Monitoring).where(Monitoring.website_id == s1_id).with_for_update()
        ).scalar_one()
        assert locked_m1.website_id == s1_id

        # Dispatcher running concurrently MUST NOT block on s1, and MUST claim & dispatch s2 via SKIP LOCKED!
        dispatched = []
        with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=lambda w, e=None: dispatched.append(w)):
            res = schedule_monitored_scans_task()

        assert res["scheduled_count"] == 1
        assert dispatched == [str(s2_id)]

        # Failed transaction rollback in Session A releases lock cleanly without leaving false queued state
        locked_m1.execution_state = "queued"
        sess_a.rollback()
    finally:
        sess_a.close()

    with SessionLocal() as db:
        m1_after_rb = db.execute(select(Monitoring).where(Monitoring.website_id == s1_id)).scalar_one()
        assert m1_after_rb.execution_state == "idle"
        assert m1_after_rb.current_execution_id is None

    # Now next dispatcher claims s1 cleanly
    dispatched2 = []
    with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=lambda w, e=None: dispatched2.append(w)):
        res2 = schedule_monitored_scans_task()
    assert res2["scheduled_count"] == 1
    assert dispatched2 == [str(s1_id)]

    engine.dispose()


# =========================================================================
# PHASES 5, 6 & 8: Live Redis + Real Celery Worker E2E + Admin Health
# =========================================================================
def test_phase5_6_8_live_redis_celery_worker_e2e_and_admin_health():
    sync_url, async_url = _get_pg_urls()
    redis_url = os.environ["TEST_REDIS_URL"]
    engine, SessionLocal, _, AsyncSessionLocal, celery_app = _bind_app_to_isolated_services(
        sync_url, async_url, redis_url
    )
    _reset_schema_and_upgrade_to_head(engine, sync_url, async_url)

    # Flush ONLY isolated test Redis DB
    r = redis.from_url(redis_url)
    r.flushdb()

    # Phase 5 checks: Beat schedule, worker task registration & routing
    beat_sched = celery_app.conf.beat_schedule
    assert "periodic-monitoring-scheduler" in beat_sched
    assert beat_sched["periodic-monitoring-scheduler"]["task"] == "app.tasks.worker.schedule_monitored_scans_task"
    assert "stale-scan-watchdog" in beat_sched
    assert beat_sched["stale-scan-watchdog"]["task"] == "app.tasks.worker.recover_stale_scans_task"
    assert "app.tasks.worker.schedule_monitored_scans_task" in celery_app.tasks
    assert "app.tasks.worker.run_monitoring_scan_task" in celery_app.tasks

    from app.models.user import User, Organization, OrganizationMember
    from app.models.billing import Subscription, UsageRecord
    from app.models.website import Website, Monitoring
    from app.models.scan import Scan
    from app.tasks.worker import schedule_monitored_scans_task
    from app.services.admin_service import get_admin_system_health

    org_id = uuid.uuid4()
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        u = User(id=uuid.uuid4(), email="e2e-user@example.com", firebase_uid="e2e", name="E2E", role="owner")
        db.add(u)
        db.add(Organization(id=org_id, name="E2E Org"))
        db.flush()
        db.add(OrganizationMember(id=uuid.uuid4(), organization_id=org_id, user_id=u.id, role="owner"))
        db.add(Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active"))
        db.add(Website(id=site_id, organization_id=org_id, name="e2e-safe.example.com", domain="e2e-safe.example.com", normalized_domain="e2e-safe.example.com", status="active", monitoring_enabled=True, monitoring_frequency="daily"))
        db.add(Monitoring(id=uuid.uuid4(), website_id=site_id, organization_id=org_id, frequency="daily", enabled=True, status="active", execution_state="idle", next_run_at=now - timedelta(minutes=5)))
        db.commit()

    worker_script = """
import os, sys
from datetime import datetime, timezone
root = os.environ["MR21_REPO_ROOT"]
api_root = os.path.join(root, "apps", "api")
sys.path.insert(0, root)
sys.path.insert(0, api_root)

import scanner.runner as sr
import app.services.scan_service as ss
from scanner.models import ScanResult, RiskLevel

def fake_safe_scan(domain, timeout_seconds=30, config=None):
    now = datetime.now(timezone.utc)
    return ScanResult(
        domain=domain,
        normalized_domain=domain.lower(),
        target_ip="93.184.216.34",
        score=94,
        risk_level=RiskLevel.EXCELLENT,
        score_breakdown={"ssl": {"score": 100}},
        findings=[],
        passed_checks_count=10,
        total_checks_count=10,
        scan_duration_ms=45,
        started_at=now,
        completed_at=now,
    )

sr.run_security_scan = fake_safe_scan
ss.run_security_scan = fake_safe_scan

from app.tasks.celery_app import celery_app
celery_app.worker_main(["worker", "-P", "solo", "-Q", "celery", "--loglevel=info", "-n", "mr21-worker@%h"])
"""

    worker_proc = None
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "run_mr21_worker.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(worker_script)

        env = os.environ.copy()
        env["MR21_REPO_ROOT"] = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        env["DATABASE_URL"] = async_url
        env["DATABASE_URL_SYNC"] = sync_url
        env["REDIS_URL"] = redis_url
        env["CELERY_BROKER_URL"] = redis_url
        env["CELERY_RESULT_BACKEND"] = redis_url
        env["ENVIRONMENT"] = "test"
        env["STORAGE_PATH"] = os.path.join(tmpdir, "storage")
        os.makedirs(env["STORAGE_PATH"], exist_ok=True)

        worker_proc = subprocess.Popen(
            [sys.executable, script_path],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        try:
            # Wait for real Celery worker to register, answer ping, and subscribe to 'celery' queue (max 20s)
            worker_up = False
            deadline = time.time() + 20
            while time.time() < deadline:
                if worker_proc.poll() is not None:
                    out, _ = worker_proc.communicate(timeout=2)
                    raise AssertionError(f"Worker exited prematurely:\n{out}")
                q_check = celery_app.control.inspect(timeout=0.5).active_queues()
                if q_check:
                    worker_up = True
                    break
                time.sleep(0.3)
            assert worker_up, "Celery worker failed to report active_queues within 20s"

            # Phase 6: Real scheduler dispatches into real Redis -> real Celery Worker runs task
            sched_res = schedule_monitored_scans_task()
            assert sched_res["scheduled_count"] == 1
            exec_id = sched_res["claimed_items"][0]["execution_id"]

            # Poll Postgres until worker completes scan (max 20s)
            completed_mon = None
            poll_deadline = time.time() + 20
            while time.time() < poll_deadline:
                with SessionLocal() as db:
                    mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
                    if mon.execution_state == "completed":
                        completed_mon = mon
                        break
                time.sleep(0.25)

            assert completed_mon is not None, "Celery worker did not complete monitoring scan within 20s"

            with SessionLocal() as db:
                mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
                scans = db.execute(select(Scan).where(Scan.website_id == site_id)).scalars().all()
                usage = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one()

                assert len(scans) == 1
                assert scans[0].id == exec_id
                assert scans[0].status == "completed"
                assert scans[0].score == 94
                assert mon.execution_state == "completed"
                assert mon.current_execution_id is None
                assert mon.status == "active"
                assert mon.last_run_at is not None
                assert mon.last_success_at is not None
                assert mon.next_run_at > datetime.now(timezone.utc) + timedelta(hours=20)
                assert usage.scans_count == 1

            # Running scheduler again must NOT duplicate completed execution
            sched_again = schedule_monitored_scans_task()
            assert sched_again["scheduled_count"] == 0

            # Phase 8: Operational Health endpoint against live Postgres + Redis + Celery Worker
            import asyncio

            async def _run_health_checks():
                async with AsyncSessionLocal() as adb:
                    h_ok = await get_admin_system_health(adb)
                r.delete("sitesecura:monitoring:dispatcher_heartbeat")
                async with AsyncSessionLocal() as adb:
                    h_no_beat = await get_admin_system_health(adb)
                return h_ok, h_no_beat

            health, health_no_beat = asyncio.run(_run_health_checks())
            assert health.database["status"] == "healthy"
            assert health.database["migration_head"] == _current_alembic_head()
            assert health.redis["status"] == "connected"
            assert health.redis["broker_reachable"] is True
            assert health.celery["status"] == "operational"
            assert health.celery["active_workers"] >= 1
            assert health.celery["consuming_expected_queue"] is True
            assert "celery" in health.celery["queues"]
            assert health.celery["beat_status"] == "operational"
            assert health.celery["monitoring_status"] == "healthy"
            assert health.celery["overdue_monitored_websites"] == 0
            assert health.celery["stuck_monitoring_records"] == 0
            assert health.celery["last_successful_monitoring_scan_at"] is not None

            # Verify no secrets or emails leaked in health output
            health_json = health.model_dump_json()
            assert "mr21_test_pw" not in health_json
            assert "e2e-user@example.com" not in health_json

            # If Beat heartbeat disappears -> must NOT report monitoring as healthy!
            assert health_no_beat.celery["beat_status"] == "no_heartbeat_recorded"
            assert health_no_beat.celery["monitoring_status"] == "unavailable"
        finally:
            if worker_proc and worker_proc.poll() is None:
                worker_proc.terminate()
                try:
                    worker_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    worker_proc.kill()
            r.flushdb()
            engine.dispose()


# =========================================================================
# PHASE 7: Failure & Recovery Paths on Real PostgreSQL + Closed Broker
# =========================================================================
def test_phase7_broker_outage_and_failure_recovery_on_postgres():
    sync_url, async_url = _get_pg_urls()
    redis_url = os.environ["TEST_REDIS_URL"]
    engine, SessionLocal, _, _, celery_app = _bind_app_to_isolated_services(sync_url, async_url, redis_url)
    _reset_schema_and_upgrade_to_head(engine, sync_url, async_url)

    from app.models.user import User, Organization
    from app.models.billing import Subscription, UsageRecord
    from app.models.website import Website, Monitoring
    from app.models.scan import Scan
    from app.tasks.worker import schedule_monitored_scans_task, recover_stale_scans_task, run_monitoring_scan_task
    from app.services.monitoring_service import run_monitored_website_scan

    org_id = uuid.uuid4()
    site_id = uuid.uuid4()
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        db.add(User(id=uuid.uuid4(), email="p7@example.com", firebase_uid="p7", name="P7", role="owner"))
        db.add(Organization(id=org_id, name="P7 Org"))
        db.add(Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active"))
        db.add(Website(id=site_id, organization_id=org_id, name="p7.example.com", domain="p7.example.com", normalized_domain="p7.example.com", status="active", monitoring_enabled=True))
        db.add(Monitoring(id=uuid.uuid4(), website_id=site_id, organization_id=org_id, frequency="weekly", enabled=True, status="active", execution_state="idle", next_run_at=now - timedelta(minutes=10)))
        db.commit()

    # 1. Real broker unreachable (closed localhost port 59999) during dispatch -> cleanly reverts claim
    from kombu import pools
    from celery.exceptions import SoftTimeLimitExceeded, MaxRetriesExceededError
    from app.services.billing_service import cancel_subscription_service, process_stripe_webhook_event
    from app.services.monitoring_service import (
        MONITORING_SUBSCRIPTION_PAUSED_REASON,
        sync_website_monitoring_state,
    )

    orig_broker = celery_app.conf.broker_url
    orig_opts = celery_app.conf.broker_transport_options
    celery_app.conf.broker_url = "redis://127.0.0.1:59999/1"
    celery_app.conf.broker_transport_options = {"max_retries": 0, "socket_connect_timeout": 0.2, "retry_on_timeout": False}
    celery_app.conf.task_publish_retry_policy = {"max_retries": 0}
    pools.reset()
    try:
        res_outage = schedule_monitored_scans_task()
    finally:
        celery_app.conf.broker_url = orig_broker
        celery_app.conf.broker_transport_options = orig_opts
        pools.reset()

    assert res_outage["scheduled_count"] == 0
    assert res_outage["dispatch_errors"] == 1
    with SessionLocal() as db:
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m.execution_state == "idle"
        assert m.current_execution_id is None
        assert "failed" in (m.last_error or "").lower()
        assert m.next_run_at <= datetime.now(timezone.utc)

    # 2. Linked Scan already completed / already failed recovery & terminal cleanup
    for terminal_status in ("completed", "failed"):
        term_scan_id = uuid.uuid4()
        with SessionLocal() as db:
            db.add(Scan(id=term_scan_id, organization_id=org_id, website_id=site_id, domain="p7.example.com", normalized_domain="p7.example.com", status=terminal_status, scan_type="monitoring"))
            m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            m.execution_state = "running"
            m.current_execution_id = term_scan_id
            db.commit()

        rec = recover_stale_scans_task()
        assert rec["recovered_count"] >= 1
        with SessionLocal() as db:
            m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
            assert m.execution_state == "failed"
            assert m.status == "failing"
            assert m.current_execution_id is None

    # 3. Missing dispatch timestamp, missing execution_id, queued > 10m, running > 15m (with quota refund)
    old_run_scan = uuid.uuid4()
    with SessionLocal() as db:
        db.add(UsageRecord(id=uuid.uuid4(), organization_id=org_id, period_month=now.strftime("%Y-%m"), scans_count=3))
        db.add(Scan(id=old_run_scan, organization_id=org_id, website_id=site_id, domain="p7.example.com", normalized_domain="p7.example.com", status="running", scan_type="monitoring", started_at=now - timedelta(minutes=20)))
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        m.execution_state = "running"
        m.current_execution_id = old_run_scan
        m.last_scan_started_at = now - timedelta(minutes=20)
        m.retry_count = 0
        db.commit()

    recover_stale_scans_task(stale_threshold_minutes=15)
    with SessionLocal() as db:
        u = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one()
        s = db.execute(select(Scan).where(Scan.id == old_run_scan)).scalar_one()
        assert s.status == "failed"
        assert u.scans_count == 2  # Refunded once

    # Missing timestamp + missing execution_id
    with SessionLocal() as db:
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        m.execution_state = "queued"
        m.last_dispatched_at = None
        m.current_execution_id = None
        db.commit()
    recover_stale_scans_task(stale_threshold_minutes=15)
    with SessionLocal() as db:
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m.execution_state == "failed"
        assert m.current_execution_id is None

    # 4. Scanner exception, SoftTimeLimitExceeded, MaxRetriesExceededError & Quota exhaustion
    exc_exec = uuid.uuid4()
    with patch("app.services.monitoring_service.execute_scan_job", side_effect=RuntimeError("boom")):
        with pytest.raises(RuntimeError):
            run_monitored_website_scan(site_id, SessionLocal(), execution_id=exc_exec)
    with SessionLocal() as db:
        s = db.execute(select(Scan).where(Scan.id == exc_exec)).scalar_one()
        u = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one()
        assert s.status == "failed"
        assert u.scans_count == 2  # Consumed and refunded cleanly

    with patch("app.tasks.worker.run_monitored_website_scan", side_effect=SoftTimeLimitExceeded()):
        soft = run_monitoring_scan_task(str(site_id))
        assert soft["error"] == "SOFT_TIME_LIMIT_EXCEEDED"

    with patch("app.tasks.worker.run_monitored_website_scan", side_effect=MaxRetriesExceededError("max")):
        with pytest.raises(MaxRetriesExceededError):
            run_monitoring_scan_task(str(site_id))

    # Quota exhaustion (Pro cap = 500)
    with SessionLocal() as db:
        u = db.execute(select(UsageRecord).where(UsageRecord.organization_id == org_id)).scalar_one()
        u.scans_count = 500
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        m.execution_state = "idle"
        m.status = "active"
        m.next_run_at = now - timedelta(minutes=5)
        db.commit()

    q_res = schedule_monitored_scans_task()
    assert q_res["scheduled_count"] == 0
    with SessionLocal() as db:
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert m.status == "failing"
        assert "quota" in (m.last_error or "").lower()

    # 5. Subscription lapse, manual disable during pause, and renewal
    s_manual_id = uuid.uuid4()
    with SessionLocal() as db:
        org = db.execute(select(Organization).where(Organization.id == org_id)).scalar_one()
        sub = db.execute(select(Subscription).where(Subscription.organization_id == org_id)).scalar_one()
        sub.stripe_subscription_id = "sub_pg_p7"
        m = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        m.enabled = True
        m.status = "active"
        s1 = db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        s1.monitoring_enabled = True
        # Second site that user manually disables AFTER subscription lapse
        db.add(Website(id=s_manual_id, organization_id=org_id, name="p7-manual.example.com", domain="p7-manual.example.com", normalized_domain="p7-manual.example.com", status="active", monitoring_enabled=True))
        db.add(Monitoring(id=uuid.uuid4(), website_id=s_manual_id, organization_id=org_id, frequency="weekly", enabled=True, status="active", execution_state="idle", next_run_at=now + timedelta(days=7)))
        db.commit()

        with patch("app.services.billing_service.get_payment_provider"):
            cancel_subscription_service(org, cancel_at_period_end=False, sync_db=db, subscription=sub)

        # Simulate user explicitly disabling s_manual while subscription is paused (clears lapse marker)
        m_man = db.execute(select(Monitoring).where(Monitoring.website_id == s_manual_id)).scalar_one()
        assert m_man.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON
        m_man.last_error = None
        db.commit()

        # Renew via invoice.paid -> restores site_id ONLY, NOT s_manual_id!
        sub.plan = "pro"
        db.commit()
        evt = json.dumps({"id": f"evt_p7_{uuid.uuid4().hex[:6]}", "type": "invoice.paid", "data": {"object": {"id": "in_p7", "subscription": "sub_pg_p7", "amount_paid": 4900}}}).encode("utf-8")
        with patch("app.services.billing_service.settings.STRIPE_WEBHOOK_SECRET", ""):
            process_stripe_webhook_event(evt, "", db)

        m1_ren = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        m2_ren = db.execute(select(Monitoring).where(Monitoring.website_id == s_manual_id)).scalar_one()
        assert m1_ren.enabled is True
        assert m1_ren.status == "active"
        assert m2_ren.enabled is False
        assert m2_ren.status == "paused"

    engine.dispose()
