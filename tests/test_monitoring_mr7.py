"""
SiteSecura MR-7: Monitoring Reliability Audit Fixes & Edge-Case Verification Suite

Tests:
1. Phase D: Disabled/paused-in-flight protection during normal completion, scan exception,
   worker cleanup, and stale scan recovery (`monitoring_service.py`).
2. Phase D: `repair_orphaned_monitoring_records_sync` repairs enabled websites lacking a Monitoring row.
3. Phase C: `scripts/diagnose_monitoring_prod.sh` path alignment, strict exit codes (0/1/2),
   and log sanitization (`sanitize_logs`) verified via isolated mock-docker bash execution.
4. Phase H: `get_admin_system_health` telemetry fields, Redis queue depth & heartbeats,
   and non-false-healthy `unknown` reporting on DB diagnostic failure.
5. Phase G: Billing `cancel_at_period_end`, subscription lapse pause, renewal restore preserving
   manually disabled rows, and plan quota bounds.
6. Phase E/F: Real local Redis (`tools/redis/redis-server.exe`) + real Celery worker subprocess
   execution consuming `schedule_monitored_scans_task` enqueued messages and updating DB +
   Redis dispatcher heartbeat cleanly (offline/stubbed scanner; zero external network calls).
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import uuid
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import redis
import redis.connection
from redis.maint_notifications import MaintNotificationsConfig
from sqlalchemy import create_engine, event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))
sys.path.insert(0, str(ROOT_DIR / "apps" / "api"))

from app.core.config import settings
from app.db.base import Base
import app.db.session as session_module
from app.models.billing import Subscription, UsageRecord
from app.models.scan import Scan
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Monitoring, Website
from app.services.admin_service import get_admin_system_health
from app.services.billing_service import cancel_subscription_service
from app.services.monitoring_service import (
    MONITORING_SUBSCRIPTION_PAUSED_REASON,
    pause_organization_monitoring_for_lapse_sync,
    record_monitoring_failure_sync,
    repair_orphaned_monitoring_records_sync,
    restore_subscription_monitoring_sync,
    run_monitored_website_scan,
)
from app.tasks.celery_app import celery_app
from app.tasks.worker import recover_stale_scans_task, schedule_monitored_scans_task


# Redis 5.0.x (tools/redis/redis-server.exe on Windows) compatibility with redis-py >= 5
_ORIG_POOL_INIT = redis.connection.ConnectionPool.__init__
_ORIG_CONN_INIT = redis.connection.Connection.__init__


def _patch_resp2():
    def _pool_init(self, *args, **kwargs):
        kwargs["protocol"] = 2
        kwargs["maint_notifications_config"] = MaintNotificationsConfig(enabled=False)
        return _ORIG_POOL_INIT(self, *args, **kwargs)

    def _conn_init(self, *args, **kwargs):
        kwargs["protocol"] = 2
        kwargs["maint_notifications_config"] = MaintNotificationsConfig(enabled=False)
        return _ORIG_CONN_INIT(self, *args, **kwargs)

    redis.connection.ConnectionPool.__init__ = _pool_init
    redis.connection.Connection.__init__ = _conn_init


def _make_sync_session(tmp_path: Path, name: str = "mr7.sqlite3"):
    db_path = tmp_path / name
    engine = create_engine(
        f"sqlite:///{db_path}",
        echo=False,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _conn_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return db_path, engine, SessionLocal


async def _make_async_session(tmp_path: Path, name: str = "mr7_async.sqlite3"):
    db_path = tmp_path / name
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    return engine, SessionLocal


def _seed_org_website_monitoring(
    db,
    *,
    plan: str = "pro",
    sub_status: str = "active",
    domain: str = "mr7-example.invalid",
    enabled: bool = True,
    mon_status: str = "active",
    frequency: str = "daily",
    next_run_offset: timedelta = timedelta(minutes=-5),
    exec_state: str = "idle",
    exec_id=None,
    last_error=None,
):
    uid = uuid.uuid4()
    org_id = uuid.uuid4()
    user = User(
        id=uid,
        firebase_uid=f"mr7-{uid.hex}",
        email=f"owner-{uid.hex[:8]}@example.invalid",
        name="MR7 Owner",
        role=plan,
    )
    org = Organization(id=org_id, name=f"MR7 Org {uid.hex[:6]}", owner_id=uid)
    member = OrganizationMember(organization_id=org_id, user_id=uid, role="owner")
    sub = Subscription(
        id=uuid.uuid4(),
        organization_id=org_id,
        plan=plan,
        status=sub_status,
        current_period_start=datetime.now(timezone.utc) - timedelta(days=5),
        current_period_end=datetime.now(timezone.utc) + timedelta(days=25),
    )
    site = Website(
        id=uuid.uuid4(),
        organization_id=org_id,
        name=domain,
        domain=domain,
        normalized_domain=domain,
        status="active",
        monitoring_enabled=enabled,
        monitoring_frequency=frequency,
    )
    mon = Monitoring(
        id=uuid.uuid4(),
        website_id=site.id,
        organization_id=org_id,
        enabled=enabled,
        frequency=frequency,
        status=mon_status,
        execution_state=exec_state,
        current_execution_id=exec_id,
        last_error=last_error,
        next_run_at=datetime.now(timezone.utc) + next_run_offset,
    )
    db.add_all([user, org, member, sub, site, mon])
    db.commit()
    return user, org, sub, site, mon


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _find_git_bash() -> Path | None:
    candidates = [
        Path(r"C:\Program Files\Git\bin\bash.exe"),
        Path(r"C:\Program Files (x86)\Git\bin\bash.exe"),
    ]
    for p in candidates:
        if p.exists():
            return p
    return None


# ==============================================================================
# 1. Phase D — Disabled/Paused-in-Flight Protection & Orphan Repair
# ==============================================================================


def test_disabled_in_flight_completion_preserves_paused_state_no_alerts(tmp_path):
    _, engine, SessionLocal = _make_sync_session(tmp_path, "disabled_inflight_ok.sqlite3")
    db = SessionLocal()
    try:
        exec_id = uuid.uuid4()
        _, _, _, site, mon = _seed_org_website_monitoring(
            db, exec_state="running", exec_id=exec_id
        )
        now = datetime.now(timezone.utc)

        def fake_execute_scan_job(scan_id, sync_db):
            # Simulate operator disabling monitoring via API while scan was running
            m_row = sync_db.execute(select(Monitoring).where(Monitoring.id == mon.id)).scalar_one()
            w_row = sync_db.execute(select(Website).where(Website.id == site.id)).scalar_one()
            m_row.enabled = False
            m_row.status = "paused"
            m_row.execution_state = "idle"
            m_row.current_execution_id = None
            w_row.monitoring_enabled = False
            s_row = sync_db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
            s_row.status = "completed"
            s_row.score = 88
            s_row.risk_level = "low"
            s_row.completed_at = now
            sync_db.commit()
            return s_row

        with patch("app.services.monitoring_service.execute_scan_job", side_effect=fake_execute_scan_job), \
             patch("app.services.monitoring_service.check_and_dispatch_alerts") as mock_alerts:
            completed = run_monitored_website_scan(
                site.id, sync_db=db, execution_id=exec_id, simulated_now=now
            )

        db.refresh(mon)
        db.refresh(site)
        assert completed is not None
        assert completed.status == "completed"
        assert mon.enabled is False
        assert mon.status == "paused"
        assert mon.execution_state == "idle"
        assert mon.current_execution_id is None
        assert site.monitoring_enabled is False
        mock_alerts.assert_not_called()
    finally:
        db.close()
        engine.dispose()


def test_disabled_in_flight_exception_preserves_paused_state_not_failing(tmp_path):
    _, engine, SessionLocal = _make_sync_session(tmp_path, "disabled_inflight_err.sqlite3")
    db = SessionLocal()
    try:
        exec_id = uuid.uuid4()
        _, _, _, site, mon = _seed_org_website_monitoring(
            db, exec_state="running", exec_id=exec_id
        )
        now = datetime.now(timezone.utc)

        def failing_scan_after_disable(scan_id, sync_db):
            m_row = sync_db.execute(select(Monitoring).where(Monitoring.id == mon.id)).scalar_one()
            w_row = sync_db.execute(select(Website).where(Website.id == site.id)).scalar_one()
            m_row.enabled = False
            m_row.status = "paused"
            w_row.monitoring_enabled = False
            sync_db.commit()
            raise RuntimeError("transient network timeout")

        with patch("app.services.monitoring_service.execute_scan_job", side_effect=failing_scan_after_disable):
            with pytest.raises(RuntimeError, match="transient network timeout"):
                run_monitored_website_scan(
                    site.id, sync_db=db, execution_id=exec_id, simulated_now=now
                )

        db.refresh(mon)
        db.refresh(site)
        assert mon.enabled is False
        assert mon.status == "paused"
        assert mon.execution_state == "idle"
        assert mon.current_execution_id is None
        assert site.monitoring_enabled is False
    finally:
        db.close()
        engine.dispose()


def test_record_failure_and_watchdog_preserve_paused_monitoring(tmp_path):
    _, engine, SessionLocal = _make_sync_session(tmp_path, "watchdog_paused.sqlite3")
    db = SessionLocal()
    try:
        _, _, _, site, mon = _seed_org_website_monitoring(
            db, enabled=False, mon_status="paused", exec_state="idle", exec_id=None
        )
        stale_scan = Scan(
            id=uuid.uuid4(),
            organization_id=site.organization_id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            scan_type="monitoring",
            status="running",
            created_at=datetime.now(timezone.utc) - timedelta(minutes=30),
            started_at=datetime.now(timezone.utc) - timedelta(minutes=25),
        )
        mon.current_execution_id = stale_scan.id
        db.add(stale_scan)
        db.commit()

        record_monitoring_failure_sync(db, mon, site, "simulated error", datetime.now(timezone.utc))
        assert mon.status == "paused"
        assert mon.enabled is False
        assert mon.execution_state == "idle"
        assert mon.current_execution_id is None

        # Restore stale scan execution link and invoke real watchdog recovery
        mon.current_execution_id = stale_scan.id
        mon.execution_state = "running"
        db.commit()
        with patch("app.tasks.worker.get_sync_db", side_effect=SessionLocal), \
             patch("app.tasks.worker._record_monitoring_heartbeat"):
            result = recover_stale_scans_task(stale_threshold_minutes=15)

        db2 = SessionLocal()
        try:
            stale_scan_refreshed = db2.execute(select(Scan).where(Scan.id == stale_scan.id)).scalar_one()
            mon_refreshed = db2.execute(select(Monitoring).where(Monitoring.id == mon.id)).scalar_one()
            assert result["recovered_count"] >= 1
            assert stale_scan_refreshed.status == "failed"
            assert mon_refreshed.enabled is False
            assert mon_refreshed.status == "paused"
            assert mon_refreshed.execution_state == "idle"
            assert mon_refreshed.current_execution_id is None
        finally:
            db2.close()
    finally:
        db.close()
        engine.dispose()


def test_repair_orphaned_monitoring_records_creates_missing_row(tmp_path):
    _, engine, SessionLocal = _make_sync_session(tmp_path, "orphan_repair.sqlite3")
    db = SessionLocal()
    try:
        uid = uuid.uuid4()
        org_id = uuid.uuid4()
        user = User(id=uid, firebase_uid=f"mr7-o-{uid.hex}", email=f"u-{uid.hex[:6]}@example.invalid", name="U")
        org = Organization(id=org_id, name="Orphan Org", owner_id=uid)
        sub = Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active")
        orphan_site = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="orphan.invalid",
            domain="orphan.invalid",
            normalized_domain="orphan.invalid",
            status="active",
            monitoring_enabled=True,
            monitoring_frequency="daily",
        )
        db.add_all([user, org, sub, orphan_site])
        db.commit()

        repaired = repair_orphaned_monitoring_records_sync(db)
        assert repaired["created_missing"] == 1

        mon = db.execute(select(Monitoring).where(Monitoring.website_id == orphan_site.id)).scalar_one_or_none()
        assert mon is not None
        assert mon.enabled is True
        assert mon.status == "active"
        assert mon.frequency == "daily"
        assert mon.execution_state == "idle"
    finally:
        db.close()
        engine.dispose()


# ==============================================================================
# 2. Phase C — Production Diagnostic Script Path, Masking & Exit-Code Tests
# ==============================================================================


def test_diagnostic_script_paths_and_contract():
    script_text = (ROOT_DIR / "scripts" / "diagnose_monitoring_prod.sh").read_text(encoding="utf-8")
    assert "\r\n" not in script_text, "diagnose_monitoring_prod.sh must use Unix LF line endings"
    assert "/app/apps/api/app/services/monitoring_service.py" in script_text
    assert "/app/apps/api/app/tasks/worker.py" in script_text
    assert "/app/apps/api/alembic/versions/" in script_text
    assert "cd /app/apps/api" in script_text
    assert "/app/app/" not in script_text, "Stale MR-6 /app/app/ container path must be gone"
    assert "cd /app && alembic" not in script_text, "Stale MR-6 alembic cwd must be gone"
    for sym in [
        "schedule_monitored_scans_task",
        "run_monitoring_scan_task",
        "recover_stale_scans_task",
        "dispatcher_heartbeat",
        "sanitize_logs",
    ]:
        assert sym in script_text


def test_diagnostic_script_mock_docker_exit_codes_and_redaction(tmp_path):
    git_bash = _find_git_bash()
    if git_bash is None:
        pytest.skip("Git Bash not found on host; skipping mock-docker bash execution test")

    bin_dir = tmp_path / "mockbin"
    bin_dir.mkdir()
    mock_docker = bin_dir / "docker"
    # Mock docker behavior driven by MOCK_MODE: healthy | fail_beat | unknown_docker
    mock_docker.write_text(
        """#!/usr/bin/env bash
set -u
mode="${MOCK_MODE:-healthy}"
cmd="${1:-}"
shift || true

if [[ "${mode}" == "unknown_docker" && "${cmd}" == "inspect" ]]; then
    exit 1
fi

case "${cmd}" in
  compose)
    echo "NAME STATUS"
    echo "scanly-prod-api Up (healthy)"
    exit 0
    ;;
  inspect)
    if [[ "$*" == *"State.Running"* ]]; then
        echo "true"
    elif [[ "$*" == *"State.Health"* ]]; then
        echo "healthy"
    fi
    exit 0
    ;;
  exec)
    if [[ "${1:-}" == "-i" ]]; then
        shift
    fi
    container="${1:-}"
    shift || true
    args="$*"
    if [[ "${mode}" == "fail_beat" && "${container}" == "scanly-prod-beat" && ("${args}" == *"celery.*beat"* || "${args}" == *"/proc"*) ]]; then
        exit 0
    fi
    if [[ "${args}" == *"cd /app/apps/api && alembic heads"* ]]; then
        echo "018_nullable_ai_gen_website (head)"
        exit 0
    fi
    if [[ "${args}" == *"cd /app/apps/api && alembic current"* ]]; then
        echo "018_nullable_ai_gen_website (head)"
        exit 0
    fi
    if [[ "${args}" == *"default_transaction_read_only=on"* ]]; then
        sql="$(cat)"
        if [[ "${sql}" == *"SELECT version_num"* ]]; then
            echo "018_nullable_ai_gen_website|28"
        elif [[ "${sql}" == *"character_maximum_length"* ]]; then
            echo "128"
        elif [[ "${sql}" == *"WITH mon_agg AS"* ]]; then
            echo "2|2|0|2|0|0|0|0|2|0|0|0|0|2026-12-06T12:00:00Z|2026-12-07T12:00:00Z|0|0|2026-12-06T12:00:00Z"
        else
            echo "0"
        fi
        exit 0
    fi
    if [[ "${args}" == *"redis-cli PING"* ]]; then
        echo "PONG"
        exit 0
    fi
    if [[ "${args}" == *"redis-cli LLEN celery"* ]]; then
        echo "0"
        exit 0
    fi
    if [[ "${args}" == *"GET sitesecura:monitoring:dispatcher_heartbeat"* ]]; then
        now_iso="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
        printf '{"last_run_at":"%s","dispatched_count":0}\n' "${now_iso}"
        exit 0
    fi
    if [[ "${args}" == *"GET sitesecura:monitoring:watchdog_heartbeat"* ]]; then
        echo ""
        exit 0
    fi
    if [[ "${args}" == *"datetime.fromisoformat"* ]]; then
        echo "10"
        exit 0
    fi
    if [[ "${args}" == *"/app/apps/api/alembic/versions/"* ]]; then
        echo "018_nullable_ai_gen_website.py"
        exit 0
    fi
    if [[ "${args}" == *"import app.tasks.worker"* ]]; then
        echo "symbols: {'mr1_sync_helper': True}"
        exit 0
    fi
    if [[ "${args}" == *"inspect ping"* ]]; then
        echo "-> celery@worker1: OK pong"
        exit 0
    fi
    if [[ "${args}" == *"inspect active_queues"* ]]; then
        echo "-> celery@worker1: OK {'name': 'celery'}"
        exit 0
    fi
    if [[ "${args}" == *"inspect registered"* ]]; then
        echo "app.tasks.worker.schedule_monitored_scans_task"
        echo "app.tasks.worker.run_monitoring_scan_task"
        echo "app.tasks.worker.recover_stale_scans_task"
        exit 0
    fi
    if [[ "${args}" == *"celery.*beat"* || "${args}" == *"/proc"* ]]; then
        echo "pid=1 celery -A app.tasks.celery_app.celery_app beat"
        exit 0
    fi
    if [[ "${args}" == *"/api/v1/ready"* ]]; then
        echo '{"status":"ready"}'
        exit 0
    fi
    exit 0
    ;;
  logs)
    echo "INFO MONITORING_ sample domain=secret-customer.com user=alice@secret-customer.com url=postgres://admin:supersecret@db:5432/scanly"
    exit 0
    ;;
  ps)
    echo "scanly-prod-api healthy"
    exit 0
    ;;
  *)
    exit 0
    ;;
esac
""",
        encoding="utf-8",
        newline="\n",
    )
    script_rel = "scripts/diagnose_monitoring_prod.sh"

    def _run_diag(mode: str):
        env = os.environ.copy()
        posix_mock = str(bin_dir).replace("\\", "/")
        if ":" in posix_mock:
            drive, rest = posix_mock.split(":", 1)
            posix_mock = f"/{drive.lower()}{rest}"
        env["PATH"] = f"{posix_mock}:{env.get('PATH', '')}"
        env["MOCK_MODE"] = mode
        return subprocess.run(
            [str(git_bash), script_rel],
            cwd=str(ROOT_DIR),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )

    res_ok = _run_diag("healthy")
    assert res_ok.returncode == 0, f"stdout={res_ok.stdout}\nstderr={res_ok.stderr}"
    assert "secret-customer.com" not in res_ok.stdout
    assert "alice@" not in res_ok.stdout
    assert "supersecret" not in res_ok.stdout
    assert "[REDACTED]" in res_ok.stdout
    assert "[REDACTED_EMAIL]" in res_ok.stdout

    res_fail = _run_diag("fail_beat")
    assert res_fail.returncode == 1
    assert "[FAIL]" in res_fail.stderr

    res_unknown = _run_diag("unknown_docker")
    assert res_unknown.returncode == 2
    assert "[UNKNOWN]" in res_unknown.stderr


# ==============================================================================
# 3. Phase H — Admin System Health Telemetry & Unknown-State Accuracy
# ==============================================================================


@pytest.mark.asyncio
async def test_admin_system_health_reports_telemetry_and_unknown_on_db_error(tmp_path):
    engine, AsyncSessionLocal = await _make_async_session(tmp_path, "admin_health.sqlite3")
    now = datetime.now(timezone.utc)
    try:
        async with AsyncSessionLocal() as db:
            uid = uuid.uuid4()
            org_id = uuid.uuid4()
            db.add(User(id=uid, firebase_uid=f"mr7-a-{uid.hex}", email=f"adm-{uid.hex[:6]}@example.invalid", name="Adm"))
            db.add(Organization(id=org_id, name="Health Org", owner_id=uid))
            site = Website(
                id=uuid.uuid4(),
                organization_id=org_id,
                name="h.invalid",
                domain="h.invalid",
                normalized_domain="h.invalid",
                status="active",
                monitoring_enabled=True,
                monitoring_frequency="daily",
            )
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=site.id,
                enabled=True,
                frequency="daily",
                status="active",
                execution_state="idle",
                last_success_at=now - timedelta(hours=1),
                next_run_at=now + timedelta(hours=23),
            )
            completed_scan = Scan(
                id=uuid.uuid4(),
                organization_id=org_id,
                website_id=site.id,
                domain="h.invalid",
                normalized_domain="h.invalid",
                scan_type="monitoring",
                status="completed",
                created_at=now - timedelta(hours=2),
                completed_at=now - timedelta(hours=1),
            )
            stale_q_scan = Scan(
                id=uuid.uuid4(),
                organization_id=org_id,
                website_id=site.id,
                domain="h.invalid",
                normalized_domain="h.invalid",
                scan_type="monitoring",
                status="queued",
                created_at=now - timedelta(minutes=20),
            )
            db.add_all([site, mon, completed_scan, stale_q_scan])
            await db.commit()

            fake_redis = MagicMock()
            fake_redis.ping.return_value = True
            fake_redis.llen.return_value = 3
            fake_redis.get.side_effect = lambda key: {
                "sitesecura:monitoring:dispatcher_heartbeat": json.dumps(
                    {"last_run_at": (now - timedelta(seconds=25)).isoformat(), "dispatched_count": 1}
                ).encode("utf-8"),
                "sitesecura:monitoring:watchdog_heartbeat": json.dumps(
                    {"last_run_at": (now - timedelta(seconds=90)).isoformat(), "recovered_scans": 0}
                ).encode("utf-8"),
            }.get(key)

            mock_inspect = MagicMock()
            mock_inspect.active_queues.return_value = {"celery@w1": [{"name": "celery"}]}

            with patch("redis.from_url", return_value=fake_redis), \
                 patch.object(celery_app.control, "ping", return_value=[{"celery@w1": {"ok": "pong"}}]), \
                 patch.object(celery_app.control, "inspect", return_value=mock_inspect), \
                 patch("app.services.ai.orchestrator.orchestrator.get_provider_order", return_value=[]):
                health = await get_admin_system_health(db)

            assert health.redis["status"] == "connected"
            assert health.redis["queue_depth_celery"] == 3
            assert health.celery["beat_status"] == "operational"
            assert 20 <= health.celery["beat_heartbeat_age_seconds"] <= 40
            assert 85 <= health.celery["watchdog_heartbeat_age_seconds"] <= 110
            assert health.celery["redis_queue_depth"] == 3
            assert health.celery["stale_queued_scans"] == 1
            assert health.celery["stale_running_scans"] == 0
            assert health.celery["oldest_pending_task_age_seconds"] >= 1190
            assert health.celery["recent_completed_monitoring_scans_24h"] == 1
            assert health.celery["recent_failed_monitoring_scans_24h"] == 0
            # Degraded because stale_queued_scans == 1 even though worker + beat are alive
            assert health.celery["monitoring_status"] == "degraded"

            # Now simulate DB probe failure: must NEVER report false "healthy"
            broken_db = AsyncMock()
            broken_db.execute.side_effect = RuntimeError("db unavailable")
            with patch("redis.from_url", return_value=fake_redis), \
                 patch.object(celery_app.control, "ping", return_value=[{"celery@w1": {"ok": "pong"}}]), \
                 patch.object(celery_app.control, "inspect", return_value=mock_inspect), \
                 patch("app.services.ai.orchestrator.orchestrator.get_provider_order", return_value=[]):
                broken_health = await get_admin_system_health(broken_db)

            assert broken_health.database["status"].startswith("unhealthy")
            assert broken_health.celery["monitoring_status"] == "unknown"
            assert broken_health.celery["stale_queued_scans"] == "unknown"
            assert broken_health.celery["stale_running_scans"] == "unknown"
    finally:
        await engine.dispose()


# ==============================================================================
# 4. Phase G — Billing Cancel-at-Period-End, Lapse Pause & Renewal Restore
# ==============================================================================


def test_billing_cancel_at_period_end_preserves_monitoring_and_restore_respects_manual_pause(tmp_path):
    _, sync_engine, SyncSession = _make_sync_session(tmp_path, "billing_edge.sqlite3")
    sync_db = SyncSession()
    try:
        uid = uuid.uuid4()
        org_id = uuid.uuid4()
        user = User(id=uid, firebase_uid=f"mr7-b-{uid.hex}", email=f"bill-{uid.hex[:6]}@example.invalid", name="B")
        org = Organization(id=org_id, name="Billing Org", owner_id=uid)
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org_id,
            plan="pro",
            status="active",
            provider="stripe",
            stripe_subscription_id="sub_mr7_test",
            current_period_start=datetime.now(timezone.utc) - timedelta(days=5),
            current_period_end=datetime.now(timezone.utc) + timedelta(days=25),
        )
        site_active = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="active.invalid",
            domain="active.invalid",
            normalized_domain="active.invalid",
            status="active",
            monitoring_enabled=True,
            monitoring_frequency="daily",
        )
        site_manual_pause = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="manual.invalid",
            domain="manual.invalid",
            normalized_domain="manual.invalid",
            status="active",
            monitoring_enabled=False,
            monitoring_frequency="daily",
        )
        mon_active = Monitoring(
            id=uuid.uuid4(),
            website_id=site_active.id,
            organization_id=org_id,
            enabled=True,
            frequency="daily",
            status="active",
            execution_state="idle",
        )
        mon_manual = Monitoring(
            id=uuid.uuid4(),
            website_id=site_manual_pause.id,
            organization_id=org_id,
            enabled=False,
            frequency="daily",
            status="paused",
            execution_state="idle",
            last_error=None,
        )
        sync_db.add_all([user, org, sub, site_active, site_manual_pause, mon_active, mon_manual])
        sync_db.commit()

        # 1. Cancel at period end must NOT immediately pause active monitoring
        fake_provider = MagicMock()
        with patch("app.services.billing_service.get_payment_provider", return_value=fake_provider):
            res = cancel_subscription_service(org, cancel_at_period_end=True, sync_db=sync_db, subscription=sub)
        assert res["status"] == "pending_cancellation"
        assert res["cancel_at_period_end"] is True
        sync_db.refresh(mon_active)
        assert mon_active.enabled is True
        assert mon_active.status == "active"

        # 2. Actual subscription lapse pauses active monitoring with canonical reason
        paused_count = pause_organization_monitoring_for_lapse_sync(sync_db, org_id)
        sync_db.commit()
        assert paused_count == 1
        sync_db.refresh(mon_active)
        sync_db.refresh(mon_manual)
        assert mon_active.enabled is False
        assert mon_active.status == "paused"
        assert mon_active.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON
        # Manually disabled record retains None last_error
        assert mon_manual.enabled is False
        assert mon_manual.last_error is None

        # 3. Renewal restores ONLY lapsed record, leaving manually paused record disabled
        restored_count = restore_subscription_monitoring_sync(sync_db, org_id, "pro")
        sync_db.commit()
        assert restored_count == 1
        sync_db.refresh(mon_active)
        sync_db.refresh(mon_manual)
        assert mon_active.enabled is True
        assert mon_active.status == "active"
        assert mon_active.last_error is None
        assert mon_manual.enabled is False
        assert mon_manual.status == "paused"
    finally:
        sync_db.close()
        sync_engine.dispose()


# ==============================================================================
# 5. Phase E/F — Live Local Redis + Real Celery Worker Subprocess Integration
# ==============================================================================


def test_real_redis_and_celery_worker_subprocess_consumes_monitoring_scan(tmp_path):
    redis_exe = ROOT_DIR / "tools" / "redis" / "redis-server.exe"
    if not redis_exe.exists():
        pytest.skip("Local tools/redis/redis-server.exe not present")

    _patch_resp2()
    port = _find_free_port()
    redis_url = f"redis://127.0.0.1:{port}/14"
    redis_proc = subprocess.Popen(
        [str(redis_exe), "--port", str(port), "--save", "", "--appendonly", "no"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    worker_proc = None
    db_path, engine, SessionLocal = _make_sync_session(tmp_path, "real_redis_celery.sqlite3")
    orig_broker = celery_app.conf.broker_url
    orig_backend = celery_app.conf.result_backend
    orig_redis_url = settings.REDIS_URL
    orig_celery_broker = settings.CELERY_BROKER_URL

    try:
        # Wait for local Redis startup
        r_client = None
        for _ in range(25):
            try:
                c = redis.Redis.from_url(redis_url, protocol=2)
                if c.ping():
                    r_client = c
                    break
            except Exception:
                time.sleep(0.2)
        assert r_client is not None, "Local redis-server.exe failed to start"
        r_client.flushdb()

        db = SessionLocal()
        try:
            _, org, _, site, mon = _seed_org_website_monitoring(
                db,
                domain="celery-e2e.invalid",
                next_run_offset=timedelta(minutes=-5),
            )
            site_id = site.id
            mon_id = mon.id
        finally:
            db.close()

        # Enqueue via real schedule_monitored_scans_task in an isolated subprocess into live local Redis
        sched_script = tmp_path / "run_sched_mr7.py"
        sched_script.write_text(
            f"""
import json, sys
import redis.connection
from redis.maint_notifications import MaintNotificationsConfig
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, r"{ROOT_DIR}")
sys.path.insert(0, r"{ROOT_DIR / 'apps' / 'api'}")

orig_pool = redis.connection.ConnectionPool.__init__
orig_conn = redis.connection.Connection.__init__
def _p(self, *a, **k):
    k["protocol"] = 2
    k["maint_notifications_config"] = MaintNotificationsConfig(enabled=False)
    return orig_pool(self, *a, **k)
def _c(self, *a, **k):
    k["protocol"] = 2
    k["maint_notifications_config"] = MaintNotificationsConfig(enabled=False)
    return orig_conn(self, *a, **k)
redis.connection.ConnectionPool.__init__ = _p
redis.connection.Connection.__init__ = _c

from app.core.config import settings
import app.db.session as sess_mod
from app.tasks.celery_app import celery_app
import app.tasks.worker as worker_mod

settings.REDIS_URL = r"{redis_url}"
settings.CELERY_BROKER_URL = r"{redis_url}"
celery_app.conf.update(broker_url=r"{redis_url}", result_backend=r"{redis_url}", task_always_eager=False)

eng = create_engine(r"sqlite:///{db_path}", echo=False, connect_args={{"check_same_thread": False}})
Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
sess_mod.get_sync_db = lambda: Sess()
worker_mod.get_sync_db = lambda: Sess()

res = worker_mod.schedule_monitored_scans_task()
print("SCHED_JSON:" + json.dumps({{"scheduled_count": res["scheduled_count"], "dispatch_errors": res["dispatch_errors"]}}))
""",
            encoding="utf-8",
        )
        sub_env = os.environ.copy()
        sub_env["REDIS_URL"] = redis_url
        sub_env["CELERY_BROKER_URL"] = redis_url
        sub_env["CELERY_RESULT_BACKEND"] = redis_url
        sched_proc = subprocess.run(
            [sys.executable, str(sched_script)],
            cwd=str(ROOT_DIR),
            env=sub_env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert sched_proc.returncode == 0, f"Scheduler subprocess failed: {sched_proc.stdout}\n{sched_proc.stderr}"
        sched_line = next((ln for ln in sched_proc.stdout.splitlines() if ln.startswith("SCHED_JSON:")), "")
        assert sched_line, f"Missing SCHED_JSON in output: {sched_proc.stdout}\n{sched_proc.stderr}"
        sched_res = json.loads(sched_line.split("SCHED_JSON:", 1)[1])

        assert sched_res["scheduled_count"] == 1
        assert r_client.llen("celery") == 1
        hb_raw = r_client.get("sitesecura:monitoring:dispatcher_heartbeat")
        assert hb_raw is not None
        hb = json.loads(hb_raw.decode("utf-8"))
        assert hb["dispatched_count"] == 1

        # Start real Celery worker subprocess with offline execute_scan_job stub
        bootstrap = tmp_path / "run_worker_mr7.py"
        bootstrap.write_text(
            f"""
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
import redis.connection
from redis.maint_notifications import MaintNotificationsConfig
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, r"{ROOT_DIR}")
sys.path.insert(0, r"{ROOT_DIR / 'apps' / 'api'}")

orig_pool = redis.connection.ConnectionPool.__init__
orig_conn = redis.connection.Connection.__init__
def _p(self, *a, **k):
    k["protocol"] = 2
    k["maint_notifications_config"] = MaintNotificationsConfig(enabled=False)
    return orig_pool(self, *a, **k)
def _c(self, *a, **k):
    k["protocol"] = 2
    k["maint_notifications_config"] = MaintNotificationsConfig(enabled=False)
    return orig_conn(self, *a, **k)
redis.connection.ConnectionPool.__init__ = _p
redis.connection.Connection.__init__ = _c

from app.core.config import settings
import app.db.session as sess_mod
from app.models.scan import Scan
from app.tasks.celery_app import celery_app
import app.tasks.worker as worker_mod

settings.REDIS_URL = r"{redis_url}"
settings.CELERY_BROKER_URL = r"{redis_url}"
celery_app.conf.update(broker_url=r"{redis_url}", result_backend=r"{redis_url}")

eng = create_engine(r"sqlite:///{db_path}", echo=False, connect_args={{"check_same_thread": False}})
Sess = sessionmaker(bind=eng, autoflush=False, autocommit=False)
sess_mod.get_sync_db = lambda: Sess()
worker_mod.get_sync_db = lambda: Sess()

def _offline_exec(scan_id, sync_db):
    s = sync_db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
    s.status = "completed"
    s.score = 94
    s.risk_level = "low"
    s.completed_at = datetime.now(timezone.utc)
    sync_db.commit()
    return s

with patch("app.services.monitoring_service.execute_scan_job", side_effect=_offline_exec):
    celery_app.worker_main(["worker", "--pool=solo", "--loglevel=INFO", "-Q", "celery", "-n", "mr7@localhost"])
""",
            encoding="utf-8",
        )

        worker_proc = subprocess.Popen(
            [sys.executable, str(bootstrap)],
            cwd=str(ROOT_DIR),
            env=sub_env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )

        # Wait up to 20s for real Celery worker to dequeue and finish scan
        completed_state = None
        for _ in range(40):
            check_db = SessionLocal()
            try:
                m_curr = check_db.execute(select(Monitoring).where(Monitoring.id == mon_id)).scalar_one()
                if m_curr.execution_state == "completed":
                    completed_state = (m_curr.status, m_curr.execution_state, m_curr.current_execution_id, m_curr.last_scan_id, m_curr.next_run_at)
                    break
            finally:
                check_db.close()
            time.sleep(0.5)

        assert completed_state is not None, (
            f"Real Celery worker did not complete queued scan in time. Queue len={r_client.llen('celery')}"
        )
        assert completed_state[0] == "active"
        assert completed_state[1] == "completed"
        assert completed_state[2] is None
        assert completed_state[3] is not None
        assert r_client.llen("celery") == 0
    finally:
        from kombu import pools
        redis.connection.ConnectionPool.__init__ = _ORIG_POOL_INIT
        redis.connection.Connection.__init__ = _ORIG_CONN_INIT
        try:
            celery_app.close()
        except Exception:
            pass
        celery_app.conf.update(broker_url=orig_broker, result_backend=orig_backend)
        pools.reset()
        celery_app._pool = None
        celery_app.__dict__.pop("amqp", None)
        celery_app._backend_cache = None
        settings.REDIS_URL = orig_redis_url
        settings.CELERY_BROKER_URL = orig_celery_broker
        if worker_proc is not None:
            worker_proc.terminate()
            try:
                worker_proc.wait(timeout=5)
            except Exception:
                worker_proc.kill()
        redis_proc.terminate()
        try:
            redis_proc.wait(timeout=5)
        except Exception:
            redis_proc.kill()
        engine.dispose()
