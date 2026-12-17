"""
SiteSecura MR-8: Real PostgreSQL 16, Redis 7, Migrations, Concurrency & Admin Telemetry Suite

Requires isolated disposable test services (e.g. Docker containers on dedicated ports):
  TEST_POSTGRES_URL       = postgresql+psycopg2://mr8:mr8_test_password@127.0.0.1:58432/mr8_scanly
  TEST_POSTGRES_ASYNC_URL = postgresql+asyncpg://mr8:mr8_test_password@127.0.0.1:58432/mr8_scanly
  TEST_REDIS_URL          = redis://127.0.0.1:58379/3

Never points at production or sends external requests/emails/payments.
"""

import json
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import pytest
import redis
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "apps" / "api"
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(API_DIR))


def _mr8_env_ready() -> bool:
    pg_url = os.getenv("TEST_POSTGRES_URL")
    redis_url = os.getenv("TEST_REDIS_URL")
    if not pg_url or not redis_url:
        return False
    try:
        conn = psycopg2.connect(pg_url.replace("postgresql+psycopg2://", "postgresql://"), connect_timeout=2)
        conn.close()
        r = redis.from_url(redis_url, socket_connect_timeout=2)
        r.ping()
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _mr8_env_ready(),
    reason="Isolated MR-8 TEST_POSTGRES_URL and TEST_REDIS_URL not available",
)


def _replace_db_name(url: str, db_name: str) -> str:
    prefix, _ = url.rsplit("/", 1)
    return f"{prefix}/{db_name}"


def _create_temp_pg_db(admin_sync_url: str, db_name: str) -> tuple[str, str]:
    raw = admin_sync_url.replace("postgresql+psycopg2://", "postgresql://")
    conn = psycopg2.connect(raw)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute(
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()",
        (db_name,),
    )
    cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
    cur.execute(f'CREATE DATABASE "{db_name}"')
    cur.close()
    conn.close()

    sync_url = _replace_db_name(admin_sync_url, db_name)
    async_url = sync_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://")
    return sync_url, async_url


def _drop_temp_pg_db(admin_sync_url: str, db_name: str) -> None:
    raw = admin_sync_url.replace("postgresql+psycopg2://", "postgresql://")
    conn = psycopg2.connect(raw)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute(
        "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid()",
        (db_name,),
    )
    cur.execute(f'DROP DATABASE IF EXISTS "{db_name}"')
    cur.close()
    conn.close()


def _run_alembic(sync_url: str, async_url: str, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["DATABASE_URL_SYNC"] = sync_url
    env["DATABASE_URL"] = async_url
    env["ENVIRONMENT"] = "test"
    res = subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(API_DIR),
        env=env,
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"alembic {' '.join(args)} failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    return res


# ==============================================================================
# MR8-B — Real PostgreSQL 16 Migration Scenarios 1..5
# ==============================================================================


def test_mr8_b_postgres16_fresh_legacy_idempotency_and_integrity():
    admin_sync = os.environ["TEST_POSTGRES_URL"]
    created_dbs: list[str] = []

    try:
        # ------------------------------------------------------------------
        # Scenario 1: Fresh DB 001 -> head (018)
        # ------------------------------------------------------------------
        fresh_db = f"mr8_mig_fresh_{uuid.uuid4().hex[:8]}"
        created_dbs.append(fresh_db)
        s_fresh, a_fresh = _create_temp_pg_db(admin_sync, fresh_db)

        heads_res = _run_alembic(s_fresh, a_fresh, "heads")
        head_lines = [ln.strip() for ln in heads_res.stdout.splitlines() if "(head)" in ln]
        assert len(head_lines) == 1
        assert "018_nullable_ai_gen_website" in head_lines[0]

        _run_alembic(s_fresh, a_fresh, "upgrade", "head")
        cur_res = _run_alembic(s_fresh, a_fresh, "current")
        assert "018_nullable_ai_gen_website (head)" in cur_res.stdout

        eng = create_engine(s_fresh)
        try:
            insp = inspect(eng)
            tables = set(insp.get_table_names())
            expected_tables = {
                "users",
                "organizations",
                "organization_members",
                "subscriptions",
                "websites",
                "monitoring",
                "scans",
                "scan_checks",
                "alerts",
                "payment_transactions",
                "ai_generations",
                "audit_logs",
                "alembic_version",
            }
            assert expected_tables.issubset(tables), f"Missing tables: {expected_tables - tables}"

            ai_cols = {c["name"]: c for c in insp.get_columns("ai_generations")}
            assert ai_cols["website_id"]["nullable"] is True
            ai_fks = {fk["constrained_columns"][0]: fk for fk in insp.get_foreign_keys("ai_generations") if fk.get("constrained_columns")}
            assert ai_fks["website_id"]["referred_table"] == "websites"

            mon_indexes = {ix["name"] for ix in insp.get_indexes("monitoring")}
            assert "ix_monitoring_due_lookup" in mon_indexes

            with eng.connect() as conn:
                ver_rows = conn.execute(text("SELECT version_num FROM alembic_version")).fetchall()
                assert len(ver_rows) == 1
                assert ver_rows[0][0] == "018_nullable_ai_gen_website"
                width = conn.execute(
                    text(
                        "SELECT character_maximum_length FROM information_schema.columns "
                        "WHERE table_schema = current_schema() AND table_name = 'alembic_version' AND column_name = 'version_num'"
                    )
                ).scalar()
                assert width >= 128, f"Expected widened alembic_version >= 128, got {width}"

                # Confirm 014 revision ID length exceeds Alembic's default 32-char limit
                assert len("014_add_payment_provider_abstraction") == 36
                assert len("017_repair_orphaned_monitoring") == 30
        finally:
            eng.dispose()

        # ------------------------------------------------------------------
        # Scenario 2: Legacy DB at 013 with narrow VARCHAR(32) alembic_version
        # ------------------------------------------------------------------
        db_013 = f"mr8_mig_013_{uuid.uuid4().hex[:8]}"
        created_dbs.append(db_013)
        s_013, a_013 = _create_temp_pg_db(admin_sync, db_013)
        eng_013 = create_engine(s_013)
        try:
            with eng_013.begin() as conn:
                conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);"))
            _run_alembic(s_013, a_013, "upgrade", "013_add_onboarding_status")

            uid = uuid.uuid4()
            oid = uuid.uuid4()
            wid = uuid.uuid4()
            sid = uuid.uuid4()
            aid = uuid.uuid4()
            with eng_013.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, firebase_uid, email, role, is_active, created_at, updated_at) "
                        "VALUES (:id, :fuid, :email, 'owner', true, now(), now())"
                    ),
                    {"id": uid, "fuid": f"mr8-{uid.hex}", "email": f"u-{uid.hex[:6]}@example.invalid"},
                )
                conn.execute(
                    text("INSERT INTO organizations (id, name, type, owner_id, created_at, updated_at) VALUES (:id, 'Org13', 'personal', :owner, now(), now())"),
                    {"id": oid, "owner": uid},
                )
                conn.execute(
                    text(
                        "INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, monitoring_frequency, created_at, updated_at) "
                        "VALUES (:id, :oid, 'w13', 'w13.invalid', 'w13.invalid', 'active', true, 'daily', now(), now())"
                    ),
                    {"id": wid, "oid": oid},
                )
                conn.execute(
                    text(
                        "INSERT INTO scans (id, organization_id, website_id, domain, normalized_domain, status, scan_type, passed_checks_count, total_checks_count, created_at, updated_at) "
                        "VALUES (:id, :oid, :wid, 'w13.invalid', 'w13.invalid', 'completed', 'monitoring', 1, 1, now(), now())"
                    ),
                    {"id": sid, "oid": oid, "wid": wid},
                )
                conn.execute(
                    text(
                        "INSERT INTO ai_generations (id, organization_id, user_id, website_id, scan_id, feature_type, provider, model, prompt_version, request_status, response_content, latency_ms, fallback_used, created_at, updated_at) "
                        "VALUES (:id, :oid, :uid, :wid, :sid, 'security_summary', 'groq1', 'llama', 'v1', 'success', '{}', 10, false, now(), now())"
                    ),
                    {"id": aid, "oid": oid, "uid": uid, "wid": wid, "sid": sid},
                )

            _run_alembic(s_013, a_013, "upgrade", "head")
            with eng_013.connect() as conn:
                width_after = conn.execute(
                    text(
                        "SELECT character_maximum_length FROM information_schema.columns "
                        "WHERE table_schema = current_schema() AND table_name = 'alembic_version' AND column_name = 'version_num'"
                    )
                ).scalar()
                assert width_after >= 128
                assert conn.execute(text("SELECT count(*) FROM organizations WHERE id = :id"), {"id": oid}).scalar() == 1
                assert conn.execute(text("SELECT website_id FROM ai_generations WHERE id = :id"), {"id": aid}).scalar() == wid
        finally:
            eng_013.dispose()

        # ------------------------------------------------------------------
        # Scenario 3, 4 & 5: DB at 016 -> head (018), Idempotency & Data Integrity
        # ------------------------------------------------------------------
        db_016 = f"mr8_mig_016_{uuid.uuid4().hex[:8]}"
        created_dbs.append(db_016)
        s_016, a_016 = _create_temp_pg_db(admin_sync, db_016)
        _run_alembic(s_016, a_016, "upgrade", "016_monitoring_reliability")

        eng_016 = create_engine(s_016)
        try:
            uid = uuid.uuid4()
            oid = uuid.uuid4()
            w_active = uuid.uuid4()
            w_paused = uuid.uuid4()
            w_disabled = uuid.uuid4()
            w_orphan = uuid.uuid4()
            w_inflight = uuid.uuid4()
            scan_failed = uuid.uuid4()
            scan_inflight = uuid.uuid4()
            with eng_016.begin() as conn:
                conn.execute(
                    text("INSERT INTO users (id, firebase_uid, email, role, is_active, created_at, updated_at) VALUES (:id, :f, :e, 'owner', true, now(), now())"),
                    {"id": uid, "f": f"mr8-16-{uid.hex}", "e": f"u16-{uid.hex[:6]}@example.invalid"},
                )
                conn.execute(
                    text("INSERT INTO organizations (id, name, type, owner_id, created_at, updated_at) VALUES (:id, 'Org16', 'personal', :u, now(), now())"),
                    {"id": oid, "u": uid},
                )
                conn.execute(
                    text("INSERT INTO subscriptions (id, organization_id, provider, currency, billing_interval, plan, status, cancel_at_period_end, created_at, updated_at) VALUES (:id, :oid, 'stripe', 'usd', 'month', 'pro', 'active', false, now(), now())"),
                    {"id": uuid.uuid4(), "oid": oid},
                )
                for wid, dom, en, st in [
                    (w_active, "active16.invalid", True, "active"),
                    (w_paused, "paused16.invalid", False, "active"),
                    (w_disabled, "disabled16.invalid", False, "inactive"),
                    (w_orphan, "orphan16.invalid", True, "active"),
                    (w_inflight, "inflight16.invalid", True, "active"),
                ]:
                    conn.execute(
                        text(
                            "INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, monitoring_frequency, created_at, updated_at) "
                            "VALUES (:id, :oid, :dom, :dom, :dom, :st, :en, 'daily', now(), now())"
                        ),
                        {"id": wid, "oid": oid, "dom": dom, "st": st, "en": en},
                    )
                # Failed scan & running in-flight scan
                conn.execute(
                    text(
                        "INSERT INTO scans (id, organization_id, website_id, domain, normalized_domain, status, scan_type, passed_checks_count, total_checks_count, created_at, updated_at) "
                        "VALUES (:id, :oid, :wid, 'active16.invalid', 'active16.invalid', 'failed', 'monitoring', 0, 1, now(), now())"
                    ),
                    {"id": scan_failed, "oid": oid, "wid": w_active},
                )
                conn.execute(
                    text(
                        "INSERT INTO scans (id, organization_id, website_id, domain, normalized_domain, status, scan_type, passed_checks_count, total_checks_count, created_at, updated_at) "
                        "VALUES (:id, :oid, :wid, 'inflight16.invalid', 'inflight16.invalid', 'running', 'monitoring', 0, 0, now(), now())"
                    ),
                    {"id": scan_inflight, "oid": oid, "wid": w_inflight},
                )
                # Monitoring rows: active, paused, disabled, and in-flight
                conn.execute(
                    text(
                        "INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, execution_state, retry_count, created_at, updated_at) "
                        "VALUES (:id1, :wa, :oid, true, 'daily', 'active', 'idle', 0, now(), now()), "
                        "(:id2, :wp, :oid, false, 'daily', 'paused', 'idle', 0, now(), now()), "
                        "(:id3, :wd, :oid, false, 'daily', 'paused', 'idle', 0, now(), now())"
                    ),
                    {"id1": uuid.uuid4(), "wa": w_active, "id2": uuid.uuid4(), "wp": w_paused, "id3": uuid.uuid4(), "wd": w_disabled, "oid": oid},
                )
                conn.execute(
                    text(
                        "INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, execution_state, current_execution_id, retry_count, created_at, updated_at) "
                        "VALUES (:id, :wi, :oid, true, 'daily', 'active', 'running', :exec_id, 0, now(), now())"
                    ),
                    {"id": uuid.uuid4(), "wi": w_inflight, "oid": oid, "exec_id": scan_inflight},
                )
                # Note w_orphan has NO Monitoring row — 017 should repair it!

            _run_alembic(s_016, a_016, "upgrade", "head")
            # Scenario 4: Idempotency — second run succeeds without duplicate version or error
            _run_alembic(s_016, a_016, "upgrade", "head")

            with eng_016.begin() as conn:
                ver_count = conn.execute(text("SELECT count(*) FROM alembic_version")).scalar()
                assert ver_count == 1
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == "018_nullable_ai_gen_website"

                # Active/paused/disabled/in-flight preserved; orphan created
                assert conn.execute(text("SELECT status FROM monitoring WHERE website_id = :w"), {"w": w_active}).scalar() == "active"
                assert conn.execute(text("SELECT enabled FROM monitoring WHERE website_id = :w"), {"w": w_paused}).scalar() is False
                assert conn.execute(text("SELECT enabled FROM monitoring WHERE website_id = :w"), {"w": w_disabled}).scalar() is False
                assert conn.execute(text("SELECT current_execution_id FROM monitoring WHERE website_id = :w"), {"w": w_inflight}).scalar() == scan_inflight
                assert conn.execute(text("SELECT enabled FROM monitoring WHERE website_id = :w"), {"w": w_orphan}).scalar() is True

                # Scenario 5: AIGeneration with website_id IS NULL works after 018
                standalone_ai_id = uuid.uuid4()
                conn.execute(
                    text(
                        "INSERT INTO ai_generations (id, organization_id, user_id, website_id, scan_id, feature_type, provider, model, prompt_version, request_status, response_content, latency_ms, fallback_used, created_at, updated_at) "
                        "VALUES (:id, :oid, :uid, NULL, :sid, 'security_summary', 'gemini', 'gemini-flash', 'v1', 'success', '{}', 25, false, now(), now())"
                    ),
                    {"id": standalone_ai_id, "oid": oid, "uid": uid, "sid": scan_failed},
                )
                assert conn.execute(text("SELECT website_id FROM ai_generations WHERE id = :id"), {"id": standalone_ai_id}).scalar() is None
        finally:
            eng_016.dispose()
    finally:
        for d in created_dbs:
            try:
                _drop_temp_pg_db(admin_sync, d)
            except Exception:
                pass


# ==============================================================================
# MR8-C — Real PostgreSQL 16 10-Worker Concurrency & Race Scenarios
# ==============================================================================


def test_mr8_c_postgres16_10_workers_and_races():
    admin_sync = os.environ["TEST_POSTGRES_URL"]
    redis_url = os.environ["TEST_REDIS_URL"]
    db_name = f"mr8_conc_{uuid.uuid4().hex[:8]}"
    sync_url, async_url = _create_temp_pg_db(admin_sync, db_name)

    from app.core.config import settings
    import app.db.session as session_module
    import app.tasks.worker as worker_module
    from app.models.billing import Subscription, UsageRecord
    from app.models.scan import Scan
    from app.models.user import Organization, User
    from app.models.website import Monitoring, Website
    from app.services.monitoring_service import (
        MONITORING_SUBSCRIPTION_PAUSED_REASON,
        pause_organization_monitoring_for_lapse_sync,
        run_monitored_website_scan,
    )
    from app.tasks.celery_app import celery_app
    from app.tasks.worker import schedule_monitored_scans_task

    _run_alembic(sync_url, async_url, "upgrade", "head")

    engine = create_engine(sync_url, pool_size=20, max_overflow=20)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    orig_sync_engine = session_module.sync_engine
    orig_sync_session = session_module.SyncSessionLocal
    orig_get_sync_db = worker_module.get_sync_db
    orig_redis_url = settings.REDIS_URL
    orig_broker_url = settings.CELERY_BROKER_URL
    orig_conf_broker = celery_app.conf.broker_url

    try:
        session_module.sync_engine = engine
        session_module.SyncSessionLocal = SessionLocal
        worker_module.get_sync_db = lambda: SessionLocal()
        settings.REDIS_URL = redis_url
        settings.CELERY_BROKER_URL = redis_url
        celery_app.conf.broker_url = redis_url

        now = datetime.now(timezone.utc)
        seeded_site_ids = []
        db = SessionLocal()
        try:
            for t in range(4):
                uid = uuid.uuid4()
                oid = uuid.uuid4()
                db.add(User(id=uid, firebase_uid=f"mr8-c-{uid.hex}", email=f"c-{t}-{uid.hex[:4]}@example.invalid", role="owner"))
                db.add(Organization(id=oid, name=f"Conc Org {t}", owner_id=uid))
                db.add(Subscription(id=uuid.uuid4(), organization_id=oid, plan="pro", status="active", current_period_start=now - timedelta(days=5), current_period_end=now + timedelta(days=25)))
                for s_idx in range(5):
                    sid = uuid.uuid4()
                    seeded_site_ids.append((sid, oid))
                    dom = f"c-{t}-{s_idx}.invalid"
                    db.add(Website(id=sid, organization_id=oid, name=dom, domain=dom, normalized_domain=dom, status="active", monitoring_enabled=True, monitoring_frequency="daily"))
                    db.add(Monitoring(id=uuid.uuid4(), website_id=sid, organization_id=oid, enabled=True, frequency="daily", status="active", execution_state="idle", next_run_at=now - timedelta(minutes=10)))
            db.commit()
        finally:
            db.close()

        # Test 2: 10 concurrent scheduler invocations competing for 20 due sites across 4 tenants
        dispatched = []
        import threading
        lock = threading.Lock()

        def _capture_delay(site_id_str, execution_id_str=None, *a, **k):
            with lock:
                dispatched.append((site_id_str, execution_id_str))

        with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=_capture_delay):
            with ThreadPoolExecutor(max_workers=10) as pool:
                futs = [pool.submit(schedule_monitored_scans_task) for _ in range(10)]
                [f.result() for f in futs]

        assert len(dispatched) == 20, f"Expected 20 total dispatches, got {len(dispatched)}"
        assert len({d[0] for d in dispatched}) == 20
        assert len({d[1] for d in dispatched}) == 20

        with engine.connect() as conn:
            blocked_locks = conn.execute(text("SELECT count(*) FROM pg_locks WHERE NOT granted")).scalar()
            assert blocked_locks == 0
            q_count = conn.execute(text("SELECT count(*) FROM monitoring WHERE execution_state = 'queued' AND current_execution_id IS NOT NULL")).scalar()
            assert q_count == 20

        # Test 3: Dispatch failure reverts claim safely without double retry_count, allowing retry dispatch
        uid_d3 = uuid.uuid4()
        oid_d3 = uuid.uuid4()
        sid_d3 = uuid.uuid4()
        db3 = SessionLocal()
        try:
            db3.add(User(id=uid_d3, firebase_uid=f"mr8-d3-{uid_d3.hex}", email=f"d3-{uid_d3.hex[:6]}@example.invalid", role="owner"))
            db3.add(Organization(id=oid_d3, name="FailBroker Org", owner_id=uid_d3))
            db3.add(Subscription(id=uuid.uuid4(), organization_id=oid_d3, plan="pro", status="active", current_period_start=now - timedelta(days=2), current_period_end=now + timedelta(days=28)))
            db3.add(Website(id=sid_d3, organization_id=oid_d3, name="brokerfail.invalid", domain="brokerfail.invalid", normalized_domain="brokerfail.invalid", status="active", monitoring_enabled=True, monitoring_frequency="daily"))
            db3.add(Monitoring(id=uuid.uuid4(), website_id=sid_d3, organization_id=oid_d3, enabled=True, frequency="daily", status="active", execution_state="idle", next_run_at=now - timedelta(minutes=5)))
            db3.commit()
        finally:
            db3.close()

        with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=ConnectionError("redis broker down")):
            res_fail = schedule_monitored_scans_task()
        assert res_fail["dispatch_errors"] == 1

        db3_check = SessionLocal()
        try:
            m3 = db3_check.execute(select(Monitoring).where(Monitoring.website_id == sid_d3)).scalar_one()
            assert m3.execution_state == "idle"
            assert m3.current_execution_id is None
            assert m3.retry_count == 0
        finally:
            db3_check.close()

        ok_calls = []
        with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=lambda sid_s, exec_s=None, *a, **k: ok_calls.append((sid_s, exec_s))):
            res_ok = schedule_monitored_scans_task()
        assert res_ok["scheduled_count"] == 1
        assert len(ok_calls) == 1

        # Test 4: Worker Execution-ID fencing race
        db4 = SessionLocal()
        try:
            m4 = db4.execute(select(Monitoring).where(Monitoring.website_id == sid_d3)).scalar_one()
            newer_exec = uuid.uuid4()
            stale_exec = uuid.uuid4()
            m4.current_execution_id = newer_exec
            m4.execution_state = "running"
            db4.commit()

            def _exec_stub(scan_id, sync_db):
                s = sync_db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
                s.status = "completed"
                s.score = 91
                s.risk_level = "low"
                s.completed_at = now
                sync_db.commit()
                return s

            with patch("app.services.monitoring_service.execute_scan_job", side_effect=_exec_stub), \
                 patch("app.services.monitoring_service.check_and_dispatch_alerts"):
                run_monitored_website_scan(sid_d3, sync_db=db4, execution_id=stale_exec, simulated_now=now)
            db4.refresh(m4)
            assert m4.current_execution_id == newer_exec
            assert m4.execution_state == "running"
        finally:
            db4.close()

        # Test 5: Deactivating website during in-flight scan preserves paused/idle state
        db5 = SessionLocal()
        try:
            uid5 = uuid.uuid4()
            oid5 = uuid.uuid4()
            sid5 = uuid.uuid4()
            exec5 = uuid.uuid4()
            db5.add(User(id=uid5, firebase_uid=f"mr8-d5-{uid5.hex}", email=f"d5-{uid5.hex[:6]}@example.invalid", role="owner"))
            db5.add(Organization(id=oid5, name="Deact Org", owner_id=uid5))
            db5.add(Subscription(id=uuid.uuid4(), organization_id=oid5, plan="pro", status="active"))
            db5.add(Website(id=sid5, organization_id=oid5, name="deact.invalid", domain="deact.invalid", normalized_domain="deact.invalid", status="active", monitoring_enabled=True, monitoring_frequency="daily"))
            db5.add(Monitoring(id=uuid.uuid4(), website_id=sid5, organization_id=oid5, enabled=True, frequency="daily", status="active", execution_state="running", current_execution_id=exec5))
            db5.commit()

            def _deact_during_scan(scan_id, sync_db):
                w = sync_db.execute(select(Website).where(Website.id == sid5)).scalar_one()
                w.status = "inactive"
                w.monitoring_enabled = False
                s = sync_db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
                s.status = "completed"
                s.score = 80
                s.completed_at = now
                sync_db.commit()
                return s

            with patch("app.services.monitoring_service.execute_scan_job", side_effect=_deact_during_scan), \
                 patch("app.services.monitoring_service.check_and_dispatch_alerts") as mock_a5:
                run_monitored_website_scan(sid5, sync_db=db5, execution_id=exec5, simulated_now=now)

            m5 = db5.execute(select(Monitoring).where(Monitoring.website_id == sid5)).scalar_one()
            assert m5.enabled is False
            assert m5.status == "paused"
            assert m5.execution_state == "idle"
            assert m5.current_execution_id is None
            mock_a5.assert_not_called()
        finally:
            db5.close()

        # Test 6: Billing lapse during in-flight scan preserves lapsed paused state
        db6 = SessionLocal()
        try:
            uid6 = uuid.uuid4()
            oid6 = uuid.uuid4()
            sid6 = uuid.uuid4()
            exec6 = uuid.uuid4()
            db6.add(User(id=uid6, firebase_uid=f"mr8-d6-{uid6.hex}", email=f"d6-{uid6.hex[:6]}@example.invalid", role="owner"))
            db6.add(Organization(id=oid6, name="LapseRace Org", owner_id=uid6))
            db6.add(Subscription(id=uuid.uuid4(), organization_id=oid6, plan="pro", status="active"))
            db6.add(Website(id=uuid.uuid4() if False else sid6, organization_id=oid6, name="lapserace.invalid", domain="lapserace.invalid", normalized_domain="lapserace.invalid", status="active", monitoring_enabled=True, monitoring_frequency="daily"))
            db6.add(Monitoring(id=uuid.uuid4(), website_id=sid6, organization_id=oid6, enabled=True, frequency="daily", status="active", execution_state="running", current_execution_id=exec6))
            db6.commit()

            def _lapse_during_scan(scan_id, sync_db):
                pause_organization_monitoring_for_lapse_sync(sync_db, oid6)
                s = sync_db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
                s.status = "completed"
                s.score = 77
                s.completed_at = now
                sync_db.commit()
                return s

            with patch("app.services.monitoring_service.execute_scan_job", side_effect=_lapse_during_scan), \
                 patch("app.services.monitoring_service.check_and_dispatch_alerts") as mock_a6:
                run_monitored_website_scan(sid6, sync_db=db6, execution_id=exec6, simulated_now=now)

            m6 = db6.execute(select(Monitoring).where(Monitoring.website_id == sid6)).scalar_one()
            assert m6.enabled is False
            assert m6.status == "paused"
            assert m6.execution_state == "idle"
            assert m6.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON
            mock_a6.assert_not_called()
        finally:
            db6.close()
    finally:
        session_module.sync_engine = orig_sync_engine
        session_module.SyncSessionLocal = orig_sync_session
        worker_module.get_sync_db = orig_get_sync_db
        settings.REDIS_URL = orig_redis_url
        settings.CELERY_BROKER_URL = orig_broker_url
        celery_app.conf.broker_url = orig_conf_broker
        engine.dispose()
        _drop_temp_pg_db(admin_sync, db_name)


# ==============================================================================
# MR8-F & MR8-I — State Machine, Watchdog Boundary & Admin Telemetry on PG 16 + Redis 7
# ==============================================================================


@pytest.mark.asyncio
async def test_mr8_f_and_i_state_machine_watchdog_and_admin_telemetry():
    admin_sync = os.environ["TEST_POSTGRES_URL"]
    redis_url = os.environ["TEST_REDIS_URL"]
    db_name = f"mr8_state_{uuid.uuid4().hex[:8]}"
    sync_url, async_url = _create_temp_pg_db(admin_sync, db_name)

    from app.core.config import settings
    from app.core.security import get_current_user_token
    import app.db.session as session_module
    import app.tasks.worker as worker_module
    from app.models.billing import Subscription, UsageRecord
    from app.models.scan import Scan
    from app.models.user import Organization, User
    from app.models.website import Monitoring, Website
    from app.services.admin_service import get_admin_system_health
    from app.services.entitlement_service import get_current_usage_period
    from app.services.monitoring_service import MONITORING_QUOTA_EXHAUSTED_PREFIX
    from app.tasks.celery_app import celery_app
    from app.tasks.worker import recover_stale_scans_task, schedule_monitored_scans_task
    from apps.api.main import app

    _run_alembic(sync_url, async_url, "upgrade", "head")

    sync_engine = create_engine(sync_url, pool_size=10, max_overflow=10)
    SyncSession = sessionmaker(bind=sync_engine, autoflush=False, autocommit=False)
    async_engine = create_async_engine(async_url, poolclass=NullPool)
    AsyncSessionLocal = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)

    orig_sync_engine = session_module.sync_engine
    orig_sync_session = session_module.SyncSessionLocal
    orig_get_sync_db = worker_module.get_sync_db
    orig_redis_url = settings.REDIS_URL
    orig_broker_url = settings.CELERY_BROKER_URL
    orig_conf_broker = celery_app.conf.broker_url
    orig_db_url = settings.DATABASE_URL

    r_client = redis.from_url(redis_url)

    try:
        session_module.sync_engine = sync_engine
        session_module.SyncSessionLocal = SyncSession
        worker_module.get_sync_db = lambda: SyncSession()
        settings.REDIS_URL = redis_url
        settings.CELERY_BROKER_URL = redis_url
        settings.DATABASE_URL = async_url
        celery_app.conf.broker_url = redis_url
        r_client.flushdb()

        now = datetime.now(timezone.utc)
        db = SyncSession()
        try:
            # Active Pro Org (eligible + non-eligible rows)
            u1, o1 = uuid.uuid4(), uuid.uuid4()
            db.add(User(id=u1, firebase_uid=f"f1-{u1.hex}", email=f"f1-{u1.hex[:5]}@example.invalid", role="owner"))
            db.add(Organization(id=o1, name="MR8 State Org", owner_id=u1))
            db.add(Subscription(id=uuid.uuid4(), organization_id=o1, plan="pro", status="active", current_period_start=now - timedelta(days=5), current_period_end=now + timedelta(days=25)))

            def _add_site(dom, mon_en=True, w_status="active", m_en=True, m_status="active", exec_state="idle", exec_id=None, next_off=timedelta(minutes=-5), retry_cnt=0, last_disp=None):
                sid = uuid.uuid4()
                db.add(Website(id=sid, organization_id=o1, name=dom, domain=dom, normalized_domain=dom, status=w_status, monitoring_enabled=mon_en, monitoring_frequency="daily"))
                db.add(Monitoring(id=uuid.uuid4(), website_id=sid, organization_id=o1, enabled=m_en, frequency="daily", status=m_status, execution_state=exec_state, current_execution_id=exec_id, next_run_at=now + next_off if next_off is not None else None, retry_count=retry_cnt, last_dispatched_at=last_disp))
                return sid

            s_due = _add_site("due.invalid", next_off=timedelta(minutes=-5))
            s_future = _add_site("future.invalid", next_off=timedelta(hours=4))
            s_disabled = _add_site("disabled.invalid", mon_en=False, m_en=False, m_status="paused")
            s_paused = _add_site("paused.invalid", mon_en=True, m_en=False, m_status="paused")
            s_inactive = _add_site("inactive.invalid", w_status="inactive")
            s_missing_exec = _add_site("noexec.invalid", exec_state="queued", exec_id=None, last_disp=now - timedelta(minutes=20))
            s_perm_fail = _add_site("permfail.invalid", m_status="failing", exec_state="failed", retry_cnt=3, next_off=timedelta(hours=5))

            # Stale queued (>10m), Stale running (>15m), Healthy long-running (5m — must NOT be recovered!)
            sc_stale_q_id, sc_stale_r_id, sc_healthy_r_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
            s_stale_q = _add_site("staleq.invalid", exec_state="queued", exec_id=sc_stale_q_id, next_off=timedelta(minutes=-20), last_disp=now - timedelta(minutes=20))
            s_stale_r = _add_site("staler.invalid", exec_state="running", exec_id=sc_stale_r_id, next_off=timedelta(minutes=-30), last_disp=now - timedelta(minutes=25))
            s_healthy_r = _add_site("healthyr.invalid", exec_state="running", exec_id=sc_healthy_r_id, next_off=timedelta(minutes=-10), last_disp=now - timedelta(minutes=5))

            db.add_all([
                Scan(id=sc_stale_q_id, organization_id=o1, website_id=s_stale_q, domain="staleq.invalid", normalized_domain="staleq.invalid", scan_type="monitoring", status="queued", created_at=now - timedelta(minutes=20)),
                Scan(id=sc_stale_r_id, organization_id=o1, website_id=s_stale_r, domain="staler.invalid", normalized_domain="staler.invalid", scan_type="monitoring", status="running", created_at=now - timedelta(minutes=25), started_at=now - timedelta(minutes=20)),
                Scan(id=sc_healthy_r_id, organization_id=o1, website_id=s_healthy_r, domain="healthyr.invalid", normalized_domain="healthyr.invalid", scan_type="monitoring", status="running", created_at=now - timedelta(minutes=5), started_at=now - timedelta(minutes=4)),
            ])

            # Quota-exhausted & billing-lapsed orgs
            u2, o2 = uuid.uuid4(), uuid.uuid4()
            s_quota = uuid.uuid4()
            db.add(User(id=u2, firebase_uid=f"f2-{u2.hex}", email=f"f2-{u2.hex[:5]}@example.invalid", role="owner"))
            db.add(Organization(id=o2, name="QuotaExhaust Org", owner_id=u2))
            db.flush()
            db.add(Subscription(id=uuid.uuid4(), organization_id=o2, plan="basic", status="active", current_period_start=now - timedelta(days=5), current_period_end=now + timedelta(days=25)))
            db.add(UsageRecord(id=uuid.uuid4(), organization_id=o2, period_month=get_current_usage_period()[0], scans_count=999))
            db.add(Website(id=s_quota, organization_id=o2, name="quota.invalid", domain="quota.invalid", normalized_domain="quota.invalid", status="active", monitoring_enabled=True, monitoring_frequency="weekly"))
            db.flush()
            db.add(Monitoring(id=uuid.uuid4(), website_id=s_quota, organization_id=o2, enabled=True, frequency="weekly", status="active", execution_state="idle", next_run_at=now - timedelta(minutes=5)))

            u3, o3 = uuid.uuid4(), uuid.uuid4()
            s_lapsed = uuid.uuid4()
            db.add(User(id=u3, firebase_uid=f"f3-{u3.hex}", email=f"f3-{u3.hex[:5]}@example.invalid", role="owner"))
            db.add(Organization(id=o3, name="Lapsed Org", owner_id=u3))
            db.flush()
            db.add(Subscription(id=uuid.uuid4(), organization_id=o3, plan="pro", status="past_due", current_period_start=now - timedelta(days=35), current_period_end=now - timedelta(days=5)))
            db.add(Website(id=s_lapsed, organization_id=o3, name="lapsed.invalid", domain="lapsed.invalid", normalized_domain="lapsed.invalid", status="active", monitoring_enabled=True, monitoring_frequency="daily"))
            db.flush()
            db.add(Monitoring(id=uuid.uuid4(), website_id=s_lapsed, organization_id=o3, enabled=True, frequency="daily", status="active", execution_state="idle", next_run_at=now - timedelta(minutes=5)))
            db.commit()
        finally:
            db.close()

        # 1. Admin Telemetry sees degraded stale scans BEFORE watchdog recovery
        # Seed a fresh Beat dispatcher heartbeat in Redis so beat_status is operational
        r_client.set(
            "sitesecura:monitoring:dispatcher_heartbeat",
            json.dumps({"last_run_at": now.isoformat(), "dispatched_count": 0}),
            ex=900,
        )
        async with AsyncSessionLocal() as adb:
            with patch.object(celery_app.control, "ping", return_value=[{"celery@mr8": {"ok": "pong"}}]), \
                 patch.object(celery_app.control, "inspect", return_value=MagicMock(active_queues=MagicMock(return_value={"celery@mr8": [{"name": "celery"}]}))), \
                 patch("app.services.ai.orchestrator.orchestrator.get_provider_order", return_value=[]):
                h_degraded = await get_admin_system_health(adb)
                assert h_degraded.redis["status"] == "connected"
                assert h_degraded.celery["beat_status"] == "operational"
                assert h_degraded.celery["stale_queued_scans"] >= 1
                assert h_degraded.celery["stale_running_scans"] >= 1
                assert h_degraded.celery["oldest_pending_task_age_seconds"] >= 600
                assert h_degraded.celery["monitoring_status"] == "degraded"

            # Redis unavailable scenario -> monitoring_status == "unavailable"
            with patch.object(settings, "REDIS_URL", "redis://127.0.0.1:59998/9"), \
                 patch.object(celery_app.control, "ping", return_value=[]), \
                 patch("app.services.ai.orchestrator.orchestrator.get_provider_order", return_value=[]):
                h_no_redis = await get_admin_system_health(adb)
                assert h_no_redis.redis["status"] == "disconnected"
                assert h_no_redis.celery["monitoring_status"] == "unavailable"
                assert "59998" not in json.dumps(h_no_redis.model_dump())

        # DB failure scenario -> monitoring_status == "unknown"
        broken_db = AsyncMock()
        broken_db.execute.side_effect = RuntimeError("postgres password=secret_leak failed")
        with patch.object(celery_app.control, "ping", return_value=[{"celery@mr8": {"ok": "pong"}}]), \
             patch("app.services.ai.orchestrator.orchestrator.get_provider_order", return_value=[]):
            h_db_err = await get_admin_system_health(broken_db)
            assert h_db_err.celery["monitoring_status"] == "unknown"
            assert h_db_err.celery["stale_queued_scans"] == "unknown"
            assert "secret_leak" not in json.dumps(h_db_err.model_dump())

        # 2. Verify Watchdog recovers stale_q, stale_r, and missing_exec, while preserving healthy 4-min scan
        wd_res = recover_stale_scans_task(stale_threshold_minutes=15)
        assert wd_res["recovered_count"] >= 3
        db_wd = SyncSession()
        try:
            assert db_wd.execute(select(Scan).where(Scan.id == sc_stale_q_id)).scalar_one().status == "failed"
            assert db_wd.execute(select(Scan).where(Scan.id == sc_stale_r_id)).scalar_one().status == "failed"
            assert db_wd.execute(select(Scan).where(Scan.id == sc_healthy_r_id)).scalar_one().status == "running"
            assert db_wd.execute(select(Monitoring).where(Monitoring.website_id == s_missing_exec)).scalar_one().execution_state in ("failed", "retry_pending")
        finally:
            db_wd.close()

        # 3. Verify Scheduler now dispatches ONLY s_due (skipping future, disabled, paused, inactive, lapsed, quota, perm_fail, healthy_r, and recovered +6h rows)
        dispatched_sites = []
        with patch("app.tasks.worker.run_monitoring_scan_task.delay", side_effect=lambda sid_s, *a, **k: dispatched_sites.append(sid_s)):
            sched_res = schedule_monitored_scans_task()

        assert dispatched_sites == [str(s_due)], f"Expected ONLY [due], got {dispatched_sites}"
        assert sched_res["scheduled_count"] == 1

        # Verify quota-exhausted was postponed with clear message and lapsed org was paused
        db_chk = SyncSession()
        try:
            mq = db_chk.execute(select(Monitoring).where(Monitoring.website_id == s_quota)).scalar_one()
            assert MONITORING_QUOTA_EXHAUSTED_PREFIX in (mq.last_error or "")
            ml = db_chk.execute(select(Monitoring).where(Monitoring.website_id == s_lapsed)).scalar_one()
            assert ml.enabled is False and ml.status == "paused"
        finally:
            db_chk.close()

        # 4. Verify Admin endpoint RBAC rejects unauthenticated (401) & non-admin user (403)
        with TestClient(app) as client:
            unauth = client.get("/api/v1/admin/system/health")
            assert unauth.status_code in (401, 403)
            app.dependency_overrides[get_current_user_token] = lambda: {"uid": f"f1-{u1.hex}", "email": f"f1-{u1.hex[:5]}@example.invalid"}
            try:
                non_admin = client.get("/api/v1/admin/system/health")
                assert non_admin.status_code == 403
            finally:
                app.dependency_overrides.pop(get_current_user_token, None)
    finally:
        session_module.sync_engine = orig_sync_engine
        session_module.SyncSessionLocal = orig_sync_session
        worker_module.get_sync_db = orig_get_sync_db
        settings.REDIS_URL = orig_redis_url
        settings.CELERY_BROKER_URL = orig_broker_url
        settings.DATABASE_URL = orig_db_url
        celery_app.conf.broker_url = orig_conf_broker
        sync_engine.dispose()
        await async_engine.dispose()
        _drop_temp_pg_db(admin_sync, db_name)
