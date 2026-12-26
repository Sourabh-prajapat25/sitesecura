"""
SiteSecura MR-10 — Local Deployment Safety, Image-Based Rollback,
PostgreSQL 16 Backup/Restore, Redis/Celery Recovery & Log Privacy Verification Suite.

Uses ONLY uniquely named isolated `sitesecura-mr10-*` Docker resources.
Never touches production, `.env.production`, or pre-existing `scanly-postgres` / `scanly-redis`.
"""
import json
import logging
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "apps" / "api"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.sanitization import sanitize_monitoring_error  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models.billing import Subscription  # noqa: E402
from app.models.scan import Scan  # noqa: E402
from app.models.user import Organization, User  # noqa: E402
from app.models.website import Monitoring, Website  # noqa: E402
from app.services.monitoring_service import run_monitored_website_scan  # noqa: E402
from app.services.scan_service import execute_scan_job  # noqa: E402
from app.tasks import worker as worker_module  # noqa: E402

BASH_BIN = r"C:\Program Files\Git\bin\bash.exe" if os.name == "nt" else "bash"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _run_bash(script_or_cmd: str, *, cwd: Path = ROOT_DIR, env: dict | None = None, check: bool = False) -> subprocess.CompletedProcess:
    merged_env = os.environ.copy()
    # Exclude only container-internal /app prefix from MSYS2 POSIX->Win translation
    # while allowing host /c/... paths to convert properly for docker.exe.
    merged_env.setdefault("MSYS2_ARG_CONV_EXCL", "/app")
    if env:
        merged_env.update(env)
    return subprocess.run(
        [BASH_BIN, "-c", script_or_cmd],
        cwd=str(cwd),
        env=merged_env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        check=check,
    )


def _to_posix(p: Path) -> str:
    """Converts Windows path C:\\foo\\bar to /c/foo/bar for Git Bash."""
    s = str(p.resolve()).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return f"/{s[0].lower()}{s[2:]}"
    return s


def _wait_pg_ready(container_name: str, user: str = "postgres", db: str = "scanly", timeout_s: int = 30) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        res = subprocess.run(
            ["docker", "exec", container_name, "pg_isready", "-U", user, "-d", db],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            return
        time.sleep(1)
    raise RuntimeError(f"PostgreSQL container {container_name} did not become ready within {timeout_s}s")


def _wait_redis_ready(container_name: str, timeout_s: int = 20) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        res = subprocess.run(
            ["docker", "exec", container_name, "redis-cli", "ping"],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0 and "PONG" in res.stdout:
            return
        time.sleep(0.5)
    raise RuntimeError(f"Redis container {container_name} did not respond to PING within {timeout_s}s")


# ==============================================================================
# PHASE E: LOG PRIVACY & ERROR SANITIZATION TESTS
# ==============================================================================

def test_sanitize_monitoring_error_redacts_sensitive_tokens_urls_and_queries():
    raw = (
        "Upstream fetch error for https://svc:supersecret99@tenant-private.example.com/webhook"
        "?token=tok_live_123&code=abc987#secret_fragment with Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig "
        "and password=db_pw_42 email=admin@tenant-private.example.com"
    )
    sanitized = sanitize_monitoring_error(raw)

    for forbidden in (
        "supersecret99",
        "tenant-private.example.com",
        "tok_live_123",
        "abc987",
        "secret_fragment",
        "eyJhbGciOiJIUzI1NiJ9",
        "db_pw_42",
        "admin@tenant-private.example.com",
    ):
        assert forbidden not in sanitized, f"Sensitive token leaked: {forbidden} in {sanitized}"

    assert "[REDACTED_URL]" in sanitized
    assert "[REDACTED]" in sanitized


def test_sanitize_monitoring_error_preserves_safe_operational_messages():
    assert sanitize_monitoring_error("Target host refused connection") == "Target host refused connection"
    assert sanitize_monitoring_error("DNS NXDOMAIN failure during scan") == "DNS NXDOMAIN failure during scan"
    assert sanitize_monitoring_error("Gateway timeout during TLS handshake") == "Gateway timeout during TLS handshake"


def test_monitoring_worker_and_scan_logs_omit_raw_customer_domain_and_urls(monkeypatch, caplog):
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()

    secret_domain = "secret-mr10-customer.example"
    try:
        org = Organization(id=uuid.uuid4(), name="Privacy Org", type="agency")
        user = User(id=uuid.uuid4(), firebase_uid=f"uid-{uuid.uuid4().hex[:8]}", email="owner@privorg.local", is_active=True)
        site = Website(
            id=uuid.uuid4(),
            organization_id=org.id,
            name="Privacy Test Site",
            domain=secret_domain,
            normalized_domain=secret_domain,
            status="active",
            monitoring_enabled=True,
        )
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site.id,
            enabled=True,
            status="active",
            frequency="daily",
            execution_state="idle",
            next_run_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        )
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            plan="pro",
            status="active",
        )
        db.add_all([org, user, site, mon, sub])
        db.commit()

        # 1) Failing monitoring scan containing full URL, credentials, query, fragment, Bearer token
        def fake_fail_scan(scan_id, sync_db):
            raise RuntimeError(
                f"Failed connecting to https://svc:secretpw@{secret_domain}/auth?token=secret_tok#frag_42 "
                "Authorization Bearer header_secret_jwt"
            )

        monkeypatch.setattr("app.services.monitoring_service.execute_scan_job", fake_fail_scan)

        with caplog.at_level(logging.INFO):
            with pytest.raises(RuntimeError):
                run_monitored_website_scan(site.id, db, execution_id=uuid.uuid4())

        # 2) Direct scan failure inside execute_scan_job
        failing_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=secret_domain,
            normalized_domain=secret_domain,
            status="queued",
            scan_type="manual",
        )
        db.add(failing_scan)
        db.commit()

        monkeypatch.setattr(
            "app.services.scan_service.run_security_scan",
            lambda *a, **kw: (_ for _ in ()).throw(
                RuntimeError(f"Socket reset on https://{secret_domain}/cb?api_key=k123#hash9")
            ),
        )
        with caplog.at_level(logging.INFO):
            res_scan = execute_scan_job(failing_scan.id, db)

        assert res_scan.status == "failed"
        log_output = caplog.text

        for sensitive in (
            secret_domain,
            "secretpw",
            "secret_tok",
            "frag_42",
            "header_secret_jwt",
            "k123",
            "hash9",
        ):
            assert sensitive not in log_output, f"Sensitive fragment {sensitive!r} appeared in logs"
            assert sensitive not in (mon.last_error or ""), f"Sensitive fragment {sensitive!r} in mon.last_error"
            assert sensitive not in (res_scan.error_message or ""), f"Sensitive fragment {sensitive!r} in scan.error_message"

        # Correlation IDs must still be preserved for operators
        assert str(site.id) in log_output
        assert str(mon.id) in log_output
    finally:
        db.close()
        engine.dispose()


# ==============================================================================
# PHASE F3: DISPOSABLE POSTGRESQL 16 BACKUP, VERIFICATION & RESTORE DRILL
# ==============================================================================

def test_mr10_postgres16_backup_test_restore_and_manual_restore_safety(tmp_path):
    suffix = uuid.uuid4().hex[:8]
    pg_container = f"sitesecura-mr10-pg-{suffix}"
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    host_port = _free_port()
    env_file = tmp_path / "test.env"
    env_file.write_text(
        "POSTGRES_USER=postgres\nPOSTGRES_PASSWORD=mr10_pg_test_pw\nPOSTGRES_DB=scanly\n",
        encoding="utf-8",
    )

    try:
        subprocess.run(
            [
                "docker", "run", "-d",
                "--name", pg_container,
                "-e", "POSTGRES_USER=postgres",
                "-e", "POSTGRES_PASSWORD=mr10_pg_test_pw",
                "-e", "POSTGRES_DB=scanly",
                "-p", f"127.0.0.1:{host_port}:5432",
                "postgres:16-alpine",
            ],
            check=True,
            capture_output=True,
        )
        _wait_pg_ready(pg_container)

        # Apply real Alembic migrations 001 -> 018 inside disposable container via scanly-api:a10-rc
        sync_db_url = "postgresql+psycopg2://postgres:mr10_pg_test_pw@127.0.0.1:{}/scanly".format(host_port)
        async_db_url = "postgresql+asyncpg://postgres:mr10_pg_test_pw@127.0.0.1:{}/scanly".format(host_port)
        mig_env = os.environ.copy()
        mig_env["DATABASE_URL"] = async_db_url
        mig_env["DATABASE_URL_SYNC"] = sync_db_url
        mig_res = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(API_DIR),
            env=mig_env,
            capture_output=True,
            text=True,
        )
        assert mig_res.returncode == 0, f"Alembic upgrade head failed: {mig_res.stderr}"

        # Seed synthetic domain & monitoring row
        engine = create_engine(sync_db_url)
        with engine.begin() as conn:
            org_id = uuid.uuid4()
            site_id = uuid.uuid4()
            mon_id = uuid.uuid4()
            conn.exec_driver_sql(
                "INSERT INTO organizations (id, name, type, created_at) VALUES (%s, %s, %s, NOW())",
                (str(org_id), "MR10 Restore Drill Org", "agency"),
            )
            conn.exec_driver_sql(
                "INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at) "
                "VALUES (%s, %s, %s, %s, %s, 'active', true, NOW())",
                (str(site_id), str(org_id), "MR10 Drill Site", "mr10-drill.example", "mr10-drill.example"),
            )
            conn.exec_driver_sql(
                "INSERT INTO monitoring (id, website_id, enabled, status, frequency, execution_state, next_run_at, retry_count, created_at) "
                "VALUES (%s, %s, true, 'active', 'daily', 'idle', NOW(), 0, NOW())",
                (str(mon_id), str(site_id)),
            )
        engine.dispose()

        posix_root = _to_posix(ROOT_DIR)
        posix_env = _to_posix(env_file)
        posix_bdir = _to_posix(backup_dir)

        # 1) Create verified backup via scripts/backup_postgres.sh
        bkp = _run_bash(
            f"ENV_FILE='{posix_env}' BACKUP_DIR='{posix_bdir}' PG_CONTAINER='{pg_container}' "
            f"bash '{posix_root}/scripts/backup_postgres.sh'"
        )
        assert bkp.returncode == 0, f"backup_postgres.sh failed:\n{bkp.stdout}\n{bkp.stderr}"

        dumps = list(backup_dir.glob("scanly_db_*.sql.gz"))
        assert len(dumps) == 1
        dump_file = dumps[0]
        sha_file = Path(f"{dump_file}.sha256")
        meta_file = Path(f"{dump_file}.meta")
        assert sha_file.is_file()
        assert meta_file.is_file()

        meta_text = meta_file.read_text(encoding="utf-8")
        from alembic.config import Config
        from alembic.script import ScriptDirectory

        expected_head = ScriptDirectory.from_config(Config(str(API_DIR / "alembic.ini"))).get_current_head()
        assert expected_head == "031_featured_badges"
        assert f"ALEMBIC_REVISION='{expected_head}'" in meta_text
        assert "DUMP_FORMAT='plain_sql_gzip'" in meta_text
        assert "mr10-drill.example" not in meta_text  # zero table row data in metadata
        assert "mr10_pg_test_pw" not in meta_text     # zero passwords in metadata

        # 2) Run real scripts/test_restore.sh against disposable ephemeral container
        tr = _run_bash(
            f"BACKUP_DIR='{posix_bdir}' bash '{posix_root}/scripts/test_restore.sh' '{_to_posix(dump_file)}'"
        )
        assert tr.returncode == 0, f"test_restore.sh failed:\n{tr.stdout}\n{tr.stderr}"
        assert f"Alembic revision = {expected_head}" in tr.stdout

        # 3) Tampered checksum MUST fail test_restore.sh
        orig_sha = sha_file.read_text(encoding="utf-8")
        sha_file.write_text("0" * 64 + f"  {dump_file.name}\n", encoding="utf-8")
        bad_sha = _run_bash(
            f"BACKUP_DIR='{posix_bdir}' bash '{posix_root}/scripts/test_restore.sh' '{_to_posix(dump_file)}'"
        )
        assert bad_sha.returncode != 0
        assert "mismatch" in bad_sha.stderr.lower()

        # Restore original checksum, test missing checksum fails
        sha_file.unlink()
        missing_sha = _run_bash(
            f"BACKUP_DIR='{posix_bdir}' bash '{posix_root}/scripts/test_restore.sh' '{_to_posix(dump_file)}'"
        )
        assert missing_sha.returncode != 0
        sha_file.write_text(orig_sha, encoding="utf-8")

        # 4) Corrupted gzip archive fails test_restore.sh cleanly
        corrupt_dump = backup_dir / "corrupt_test.sql.gz"
        corrupt_dump.write_bytes(b"NOT_A_VALID_GZIP_STREAM_0123456789")
        corrupt_sha = _run_bash(f"sha256sum '{_to_posix(corrupt_dump)}' | awk '{{print $1}}'")
        Path(f"{corrupt_dump}.sha256").write_text(
            f"{corrupt_sha.stdout.strip()}  {corrupt_dump.name}\n", encoding="utf-8"
        )
        bad_gz = _run_bash(
            f"BACKUP_DIR='{posix_bdir}' bash '{posix_root}/scripts/test_restore.sh' '{_to_posix(corrupt_dump)}'"
        )
        assert bad_gz.returncode != 0
        assert "gzip integrity" in bad_gz.stderr.lower()

        # 5) KEEP_MIN_BACKUPS=1 protects newest backup even when RETENTION_DAYS=0
        bkp2 = _run_bash(
            f"ENV_FILE='{posix_env}' BACKUP_DIR='{posix_bdir}' PG_CONTAINER='{pg_container}' "
            f"RETENTION_DAYS=0 KEEP_MIN_BACKUPS=1 bash '{posix_root}/scripts/backup_postgres.sh'"
        )
        assert bkp2.returncode == 0
        assert len(list(backup_dir.glob("scanly_db_*.sql.gz"))) >= 1

        # 6) Manual restore script refuses missing confirmation / wrong DB name, succeeds only when authorized
        refused = _run_bash(
            f"bash '{posix_root}/scripts/restore_postgres.sh' --backup '{_to_posix(dump_file)}' "
            f"--target-container '{pg_container}' --confirm-restore wrong_db --yes"
        )
        assert refused.returncode != 0

        # Simulate destructive post-backup change on isolated test DB, then recover using restore_postgres.sh
        subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "postgres", "-d", "scanly", "-c", "DELETE FROM monitoring;"],
            check=True,
            capture_output=True,
        )
        authorized = _run_bash(
            f"POSTGRES_USER=postgres POSTGRES_DB=scanly bash '{posix_root}/scripts/restore_postgres.sh' "
            f"--backup '{_to_posix(dump_file)}' --target-container '{pg_container}' --confirm-restore scanly --yes"
        )
        assert authorized.returncode == 0, f"Authorized manual restore failed:\n{authorized.stdout}\n{authorized.stderr}"

        row_count = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "postgres", "-d", "scanly", "-tAc", "SELECT count(*) FROM monitoring;"],
            check=True,
            capture_output=True,
            text=True,
        )
        assert row_count.stdout.strip() == "1"

        restored_rev = subprocess.run(
            ["docker", "exec", pg_container, "psql", "-U", "postgres", "-d", "scanly", "-tAc", "SELECT version_num FROM alembic_version;"],
            check=True,
            capture_output=True,
            text=True,
        )
        assert restored_rev.stdout.strip() == expected_head
    finally:
        subprocess.run(["docker", "rm", "-f", pg_container], capture_output=True)


# ==============================================================================
# PHASE F4: ISOLATED REDIS 7 + CELERY WORKER & BEAT RECOVERY
# ==============================================================================

def test_mr10_redis7_celery_worker_and_beat_queue_preservation_and_recovery(tmp_path, monkeypatch):
    suffix = uuid.uuid4().hex[:8]
    net_name = f"sitesecura-mr10-net-{suffix}"
    pg_name = f"sitesecura-mr10-pg-f4-{suffix}"
    redis_name = f"sitesecura-mr10-redis-f4-{suffix}"
    worker_name = f"sitesecura-mr10-worker-f4-{suffix}"
    pg_port = _free_port()
    redis_port = _free_port()

    try:
        subprocess.run(["docker", "network", "create", net_name], check=True, capture_output=True)
        subprocess.run(
            [
                "docker", "run", "-d", "--name", pg_name, "--network", net_name, "--network-alias", "postgres",
                "-e", "POSTGRES_USER=postgres", "-e", "POSTGRES_PASSWORD=mr10_pw", "-e", "POSTGRES_DB=scanly",
                "-p", f"127.0.0.1:{pg_port}:5432", "postgres:16-alpine",
            ],
            check=True,
            capture_output=True,
        )
        subprocess.run(
            [
                "docker", "run", "-d", "--name", redis_name, "--network", net_name, "--network-alias", "redis",
                "-p", f"127.0.0.1:{redis_port}:6379", "redis:7-alpine", "redis-server", "--appendonly", "yes",
            ],
            check=True,
            capture_output=True,
        )
        _wait_pg_ready(pg_name)
        _wait_redis_ready(redis_name)

        sync_url = f"postgresql+psycopg2://postgres:mr10_pw@127.0.0.1:{pg_port}/scanly"
        async_url = f"postgresql+asyncpg://postgres:mr10_pw@127.0.0.1:{pg_port}/scanly"
        redis_url = f"redis://127.0.0.1:{redis_port}/0"

        mig_env = os.environ.copy()
        mig_env["DATABASE_URL"] = async_url
        mig_env["DATABASE_URL_SYNC"] = sync_url
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=str(API_DIR), env=mig_env, check=True, capture_output=True)

        # Configure worker container backed by isolated PG & Redis
        subprocess.run(
            [
                "docker", "run", "-d", "--name", worker_name, "--network", net_name,
                "-e", "DATABASE_URL=postgresql+asyncpg://postgres:mr10_pw@postgres:5432/scanly",
                "-e", "DATABASE_URL_SYNC=postgresql+psycopg2://postgres:mr10_pw@postgres:5432/scanly",
                "-e", "REDIS_URL=redis://redis:6379/0",
                "-e", "CELERY_BROKER_URL=redis://redis:6379/0",
                "-e", "CELERY_RESULT_BACKEND=redis://redis:6379/0",
                "scanly-worker:a10-rc",
            ],
            check=True,
            capture_output=True,
        )

        # Wait until Celery worker responds to ping
        pong_ok = False
        for _ in range(20):
            p = subprocess.run(
                ["docker", "exec", worker_name, "celery", "-A", "app.tasks.celery_app.celery_app", "inspect", "ping", "--timeout=3"],
                capture_output=True, text=True,
            )
            if p.returncode == 0 and "pong" in p.stdout:
                pong_ok = True
                break
            time.sleep(1)
        assert pong_ok, "Isolated Celery worker container failed to respond to ping"

        # Stop worker (simulating rollback swap) -> enqueue monitoring task into Redis -> verify Redis preserves queue!
        subprocess.run(["docker", "stop", "-t", "5", worker_name], check=True, capture_output=True)

        # Seed due monitoring website in isolated PG & run schedule_monitored_scans_task pointed at isolated PG+Redis
        engine = create_engine(sync_url)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        import redis as redis_lib
        from app.tasks.celery_app import celery_app
        from app.core.config import settings

        monkeypatch.setattr(settings, "REDIS_URL", redis_url)
        monkeypatch.setattr(settings, "CELERY_BROKER_URL", redis_url)
        monkeypatch.setattr(settings, "CELERY_RESULT_BACKEND", redis_url)
        celery_app.conf.update(broker_url=redis_url, result_backend=redis_url)
        monkeypatch.setattr(worker_module, "get_sync_db", lambda: SessionLocal())

        with SessionLocal() as s:
            org = Organization(id=uuid.uuid4(), name="MR10 Redis Recovery Org", type="agency")
            site = Website(
                id=uuid.uuid4(),
                organization_id=org.id,
                name="MR10 Queue Site",
                domain="mr10-queue.example",
                normalized_domain="mr10-queue.example",
                status="active",
                monitoring_enabled=True,
            )
            mon = Monitoring(
                id=uuid.uuid4(),
                website_id=site.id,
                enabled=True,
                status="active",
                frequency="daily",
                execution_state="idle",
                next_run_at=datetime.now(timezone.utc) - timedelta(minutes=2),
            )
            sub = Subscription(id=uuid.uuid4(), organization_id=org.id, plan="pro", status="active")
            s.add_all([org, site, mon, sub])
            s.commit()

        dispatch_res = worker_module.schedule_monitored_scans_task()
        assert dispatch_res["scheduled_count"] == 1

        r = redis_lib.Redis.from_url(redis_url)
        qlen = r.llen("celery")
        assert qlen >= 1, f"Expected queued Celery message in Redis, got LLEN={qlen}"
        hb_raw = r.get("sitesecura:monitoring:dispatcher_heartbeat")
        assert hb_raw is not None
        assert json.loads(hb_raw)["claimed_count"] == 1

        # Restart Celery worker (same Redis & PG volumes) -> verify worker recovers ping and consumes/acknowledges queued message
        subprocess.run(["docker", "start", worker_name], check=True, capture_output=True)
        drained = False
        for _ in range(25):
            if r.llen("celery") == 0:
                drained = True
                break
            time.sleep(1)
        assert drained, "Restarted Celery worker failed to drain preserved Redis queue"

        p2 = subprocess.run(
            ["docker", "exec", worker_name, "celery", "-A", "app.tasks.celery_app.celery_app", "inspect", "ping", "--timeout=5"],
            capture_output=True, text=True,
        )
        assert p2.returncode == 0 and "pong" in p2.stdout
        r.close()
        engine.dispose()
    finally:
        subprocess.run(["docker", "rm", "-f", worker_name, redis_name, pg_name], capture_output=True)
        subprocess.run(["docker", "network", "rm", net_name], capture_output=True)


# ==============================================================================
# PHASE F1 & F2: FULL DOCKER COMPOSE DEPLOY, FAILURE GATES & IMAGE ROLLBACK
# ==============================================================================

def test_mr10_full_deploy_and_fast_image_rollback_e2e_and_failure_gates(tmp_path):
    suffix = uuid.uuid4().hex[:6]
    project_name = f"sitesecura_mr10_e2e_{suffix}"
    image_prefix = f"sitesecura-mr10-{suffix}"
    repo_dir = tmp_path / "repo"
    scripts_copy = repo_dir / "scripts"
    rel_dir = tmp_path / "releases"
    bkp_dir = tmp_path / "backups"
    lock_file = tmp_path / "deploy.lock"
    repo_dir.mkdir(parents=True)
    bkp_dir.mkdir(parents=True)
    shutil.copytree(ROOT_DIR / "scripts", scripts_copy)

    nginx_port = _free_port()
    version_file = repo_dir / "VERSION"
    version_file.write_text("v1\n", encoding="utf-8")

    # Lightweight Dockerfiles built directly from already-cached local base images (<2s)
    (repo_dir / "Dockerfile.api").write_text(
        "FROM scanly-api:a10-rc\nARG APP_VER=v1\nCOPY VERSION /app/MR10_VERSION\nLABEL com.sitesecura.ver=\"${APP_VER}\"\n",
        encoding="utf-8",
    )
    (repo_dir / "Dockerfile.worker").write_text(
        "FROM scanly-worker:a10-rc\nARG APP_VER=v1\nCOPY VERSION /app/MR10_VERSION\nLABEL com.sitesecura.ver=\"${APP_VER}\"\n",
        encoding="utf-8",
    )
    (repo_dir / "web.nginx.conf").write_text(
        "events {}\nhttp { server { listen 3000; listen [::]:3000; location / { return 200 'web ok'; } } }\n",
        encoding="utf-8",
    )
    (repo_dir / "Dockerfile.web").write_text(
        "FROM nginx:1.27-alpine\nARG APP_VER=v1\nCOPY VERSION /tmp/MR10_VERSION\nCOPY web.nginx.conf /etc/nginx/nginx.conf\nLABEL com.sitesecura.ver=\"${APP_VER}\"\n",
        encoding="utf-8",
    )
    (repo_dir / "proxy.nginx.conf").write_text(
        "events {}\nhttp {\n  server {\n    listen 80;\n    listen [::]:80;\n    location = /nginx-health { return 200 'healthy'; }\n"
        "    location /api/ { proxy_pass http://api:8000; }\n    location / { proxy_pass http://web:3000; }\n  }\n}\n",
        encoding="utf-8",
    )

    env_file = repo_dir / ".env.mr10"
    env_file.write_text(
        "ENVIRONMENT=development\n"
        "POSTGRES_USER=postgres\n"
        "POSTGRES_PASSWORD=mr10_compose_pw\n"
        "POSTGRES_DB=scanly\n"
        "DATABASE_URL=postgresql+asyncpg://postgres:mr10_compose_pw@postgres:5432/scanly\n"
        "DATABASE_URL_SYNC=postgresql+psycopg2://postgres:mr10_compose_pw@postgres:5432/scanly\n"
        "REDIS_URL=redis://redis:6379/0\n"
        "CELERY_BROKER_URL=redis://redis:6379/0\n"
        "CELERY_RESULT_BACKEND=redis://redis:6379/0\n"
        "SECRET_KEY=mr10-local-compose-test-secret-key\n"
        f"RELEASE_TAG=latest\n",
        encoding="utf-8",
    )

    compose_file = repo_dir / "docker-compose.mr10.yml"
    compose_file.write_text(
        f"""
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: mr10_compose_pw
      POSTGRES_DB: scanly
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d scanly"]
      interval: 5s
      timeout: 3s
      retries: 10
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
  api:
    image: {image_prefix}-api:${{RELEASE_TAG:-latest}}
    build:
      context: .
      dockerfile: Dockerfile.api
      args:
        APP_VER: ${{APP_VER:-v1}}
    env_file:
      - .env.mr10
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
  worker:
    image: {image_prefix}-worker:${{RELEASE_TAG:-latest}}
    build:
      context: .
      dockerfile: Dockerfile.worker
      args:
        APP_VER: ${{APP_VER:-v1}}
    env_file:
      - .env.mr10
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
  beat:
    image: {image_prefix}-worker:${{RELEASE_TAG:-latest}}
    env_file:
      - .env.mr10
    command: ["celery", "-A", "app.tasks.celery_app.celery_app", "beat", "--loglevel=info", "--schedule=/tmp/celerybeat-schedule"]
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
  web:
    image: {image_prefix}-web:${{RELEASE_TAG:-latest}}
    build:
      context: .
      dockerfile: Dockerfile.web
      args:
        APP_VER: ${{APP_VER:-v1}}
    depends_on:
      - api
  nginx:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:{nginx_port}:80"
    volumes:
      - ./proxy.nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      - web
      - api
""",
        encoding="utf-8",
    )

    # Initialize an isolated git repo inside tmp_path so real host git repo is never modified
    _run_bash("git init -q && git config user.email mr10@local && git config user.name MR10 && git add -A && git commit -q -m v1", cwd=repo_dir, check=True)

    common_env = {
        "COMPOSE_PROJECT_NAME": project_name,
        "COMPOSE_FILE": _to_posix(compose_file),
        "ENV_FILE": _to_posix(env_file),
        "IMAGE_PREFIX": image_prefix,
        "RELEASE_TAG": "latest",
        "BACKUP_DIR": _to_posix(bkp_dir),
        "RELEASE_STATE_DIR": _to_posix(rel_dir),
        "LOCK_FILE": _to_posix(lock_file),
        "NGINX_URL": f"http://127.0.0.1:{nginx_port}/nginx-health",
        "DEPLOY_SKIP_GIT_PULL": "1",
        "HEALTHCHECK_RETRIES": "5",
        "HEALTHCHECK_INTERVAL": "2",
    }

    try:
        # ---- F2 check 1: dirty git repo rejected when DEPLOY_ALLOW_DIRTY!=1 ----
        dirty_file = repo_dir / "untracked_dirty.txt"
        dirty_file.write_text("dirty", encoding="utf-8")
        dirty_res = _run_bash("bash scripts/deploy.sh", cwd=repo_dir, env=common_env)
        assert dirty_res.returncode != 0
        assert "uncommitted changes" in dirty_res.stderr.lower()
        dirty_file.unlink()

        # ---- F2 check 2: failed git pull rejected cleanly ----
        pull_fail_res = _run_bash(
            "bash scripts/deploy.sh",
            cwd=repo_dir,
            env={**common_env, "DEPLOY_SKIP_GIT_PULL": "0"},
        )
        assert pull_fail_res.returncode != 0
        assert "git pull --ff-only" in pull_fail_res.stderr.lower()

        # ---- F1 check 1: Rollback before any last_known_good MUST refuse ----
        no_meta_rb = _run_bash("bash scripts/rollback.sh -y", cwd=repo_dir, env=common_env)
        assert no_meta_rb.returncode != 0
        assert "not found" in no_meta_rb.stderr.lower()

        # ---- Deploy Release v1 (0-table fresh PG -> full Alembic 001..018 -> healthy stack) ----
        dep_v1 = _run_bash("bash scripts/deploy.sh", cwd=repo_dir, env={**common_env, "APP_VER": "v1"})
        assert dep_v1.returncode == 0, f"v1 deploy failed:\n{dep_v1.stdout}\n{dep_v1.stderr}"

        current_v1 = json.loads((rel_dir / "current.json").read_text(encoding="utf-8"))
        assert current_v1["status"] == "deployed"
        assert current_v1["alembic_after"] == "018_nullable_ai_gen_website"
        assert current_v1["worker_image_id"] == current_v1["beat_image_id"]
        v1_rel_id = current_v1["release_id"]
        v1_api_id = current_v1["api_image_id"]
        v1_worker_id = current_v1["worker_image_id"]
        v1_web_id = current_v1["web_image_id"]

        # Seed PG & Redis data under v1/v2 to confirm preservation across deploy & rollback
        pg_cid = subprocess.run(
            ["docker", "compose", "-p", project_name, "-f", str(compose_file), "ps", "-q", "postgres"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        redis_cid = subprocess.run(
            ["docker", "compose", "-p", project_name, "-f", str(compose_file), "ps", "-q", "redis"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        subprocess.run(
            ["docker", "exec", pg_cid, "psql", "-U", "postgres", "-d", "scanly", "-c",
             "INSERT INTO organizations (id, name, type, created_at) VALUES ('11111111-1111-1111-1111-111111111111', 'PersistOrg', 'agency', NOW());"],
            check=True, capture_output=True,
        )
        subprocess.run(
            ["docker", "exec", redis_cid, "redis-cli", "LPUSH", "mr10_queued_jobs", "job_keep_1"],
            check=True, capture_output=True,
        )

        # Wait >=1s so RELEASE_ID timestamp differs cleanly, commit v2
        time.sleep(1.1)
        version_file.write_text("v2\n", encoding="utf-8")
        _run_bash("git add VERSION && git commit -q -m v2", cwd=repo_dir, check=True)

        # ---- Deploy Release v2 ----
        dep_v2 = _run_bash("bash scripts/deploy.sh", cwd=repo_dir, env={**common_env, "APP_VER": "v2"})
        assert dep_v2.returncode == 0, f"v2 deploy failed:\n{dep_v2.stdout}\n{dep_v2.stderr}"

        current_v2 = json.loads((rel_dir / "current.json").read_text(encoding="utf-8"))
        lkg_meta = json.loads((rel_dir / "last_known_good.json").read_text(encoding="utf-8"))
        assert lkg_meta["release_id"] == v1_rel_id
        assert current_v2["release_id"] != v1_rel_id
        assert current_v2["api_image_id"] != v1_api_id
        assert current_v2["worker_image_id"] != v1_worker_id
        assert current_v2["web_image_id"] != v1_web_id
        assert len(list(bkp_dir.glob("scanly_db_*.sql.gz"))) >= 1  # pre-deploy backup ran on non-empty DB

        # ---- F1 negative gate: tamper web release tag to point to v2 while rolling back to v1 -> MUST reject! ----
        subprocess.run(["docker", "tag", current_v2["web_image_id"], f"{image_prefix}-web:release-{v1_rel_id}"], check=True)
        bad_web_rb = _run_bash("bash scripts/rollback.sh -y", cwd=repo_dir, env=common_env)
        assert bad_web_rb.returncode != 0
        assert "expected" in bad_web_rb.stderr.lower()
        # Restore true v1 web release tag
        subprocess.run(["docker", "tag", v1_web_id, f"{image_prefix}-web:release-{v1_rel_id}"], check=True)

        # ---- F1 negative gate: break Dockerfile.api so ANY unintended `docker build` during rollback fails loudly ----
        orig_df_api = (repo_dir / "Dockerfile.api").read_text(encoding="utf-8")
        (repo_dir / "Dockerfile.api").write_text("FROM nonexistent-broken-base:999\nRUN exit 1\n", encoding="utf-8")

        # ---- Fast Image-Based Rollback from v2 -> v1 (NO git checkout, NO docker build) ----
        rb_res = _run_bash("bash scripts/rollback.sh -y", cwd=repo_dir, env=common_env)
        assert rb_res.returncode == 0, f"Image-based rollback failed:\n{rb_res.stdout}\n{rb_res.stderr}"

        # Assert git commit remained on v2 (zero git checkout performed)
        head_msg = _run_bash("git log -1 --pretty=%s", cwd=repo_dir, check=True).stdout.strip()
        assert head_msg == "v2", f"rollback.sh unexpectedly altered git HEAD: {head_msg}"

        # Assert live containers restored to EXACT v1 image IDs (and worker==beat)
        for svc, exp_id in (("api", v1_api_id), ("worker", v1_worker_id), ("beat", v1_worker_id), ("web", v1_web_id)):
            cid = subprocess.run(
                ["docker", "compose", "-p", project_name, "-f", str(compose_file), "ps", "-q", svc],
                check=True, capture_output=True, text=True,
            ).stdout.strip()
            live_img = subprocess.run(
                ["docker", "inspect", "-f", "{{.Image}}", cid],
                check=True, capture_output=True, text=True,
            ).stdout.strip()
            assert live_img == exp_id, f"Service {svc} image {live_img} != rolled back v1 {exp_id}"

        # Assert PG & Redis state preserved seamlessly across rollback
        org_check = subprocess.run(
            ["docker", "exec", pg_cid, "psql", "-U", "postgres", "-d", "scanly", "-tAc",
             "SELECT name FROM organizations WHERE id='11111111-1111-1111-1111-111111111111';"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        assert org_check == "PersistOrg"
        redis_check = subprocess.run(
            ["docker", "exec", redis_cid, "redis-cli", "LRANGE", "mr10_queued_jobs", "0", "-1"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        assert "job_keep_1" in redis_check

        # ---- F2 check 3: image build failure preserves current & last_known_good ----
        time.sleep(1.1)
        fail_build = _run_bash("bash scripts/deploy.sh", cwd=repo_dir, env={**common_env, "DEPLOY_ALLOW_DIRTY": "1"})
        assert fail_build.returncode != 0
        assert json.loads((rel_dir / "last_known_good.json").read_text(encoding="utf-8"))["release_id"] == v1_rel_id

        # Restore Dockerfile.api & verify failed healthcheck gate leaves last_known_good untouched
        (repo_dir / "Dockerfile.api").write_text(orig_df_api, encoding="utf-8")
        time.sleep(1.1)
        version_file.write_text("v3\n", encoding="utf-8")
        (scripts_copy / "always_fail_hc.sh").write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
        hc_fail_dep = _run_bash(
            "bash scripts/deploy.sh",
            cwd=repo_dir,
            env={
                **common_env,
                "DEPLOY_ALLOW_DIRTY": "1",
                "APP_VER": "v3",
                "HEALTHCHECK_SCRIPT": _to_posix(scripts_copy / "always_fail_hc.sh"),
                "HEALTHCHECK_RETRIES": "1",
                "HEALTHCHECK_INTERVAL": "1",
            },
        )
        assert hc_fail_dep.returncode != 0
        assert json.loads((rel_dir / "last_known_good.json").read_text(encoding="utf-8"))["release_id"] == v1_rel_id

        # Check latest failed history entry recorded failure reason without wiping last_known_good
        failed_histories = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in (rel_dir / "history").glob("*.json")
        ]
        assert any(h["status"] == "failed" and h["failure_reason"] == "healthcheck_failed" for h in failed_histories)

        # ---- F1 negative gate: missing worker image ID prevents rollback ----
        # First overwrite target v1_worker_id? Only test after tearing down containers or removing tag+image on an unused release
        dummy_bad_meta = rel_dir / "history" / "missing_img_release.meta"
        dummy_bad_meta.write_text(
            f"RELEASE_ID='missing_img_release'\n"
            f"IMAGE_PREFIX='{image_prefix}'\n"
            f"RELEASE_TAG='latest'\n"
            f"ALEMBIC_AFTER='018_nullable_ai_gen_website'\n"
            f"API_IMAGE_ID='{v1_api_id}'\n"
            f"API_IMAGE_REF='{image_prefix}-api:release-{v1_rel_id}'\n"
            f"WORKER_IMAGE_ID='sha256:0000000000000000000000000000000000000000000000000000000000000000'\n"
            f"WORKER_IMAGE_REF='{image_prefix}-worker:release-missing'\n"
            f"BEAT_IMAGE_ID='sha256:0000000000000000000000000000000000000000000000000000000000000000'\n"
            f"BEAT_IMAGE_REF='{image_prefix}-worker:release-missing'\n"
            f"WEB_IMAGE_ID='{v1_web_id}'\n"
            f"WEB_IMAGE_REF='{image_prefix}-web:release-{v1_rel_id}'\n",
            encoding="utf-8",
        )
        missing_worker_rb = _run_bash(
            "bash scripts/rollback.sh --release missing_img_release -y",
            cwd=repo_dir,
            env=common_env,
        )
        assert missing_worker_rb.returncode != 0
        assert "missing" in missing_worker_rb.stderr.lower()

        # ---- F1 extra check: Rollback emits non-destructive schema compatibility notice when DB Alembic differs ----
        hist_v1_meta = rel_dir / "history" / f"{v1_rel_id}.meta"
        orig_v1_meta = hist_v1_meta.read_text(encoding="utf-8")
        hist_v1_meta.write_text(
            re.sub(r"ALEMBIC_AFTER=.*", "ALEMBIC_AFTER='016_older_revision'", orig_v1_meta),
            encoding="utf-8",
        )
        drift_rb = _run_bash(
            f"bash scripts/rollback.sh --release {v1_rel_id} -y",
            cwd=repo_dir,
            env=common_env,
        )
        assert drift_rb.returncode == 0, f"Drift notice rollback failed:\n{drift_rb.stdout}\n{drift_rb.stderr}"
        assert "schema compatibility notice" in drift_rb.stderr.lower()
        # Live DB alembic_version must NOT be auto-downgraded
        alembic_live = subprocess.run(
            ["docker", "exec", pg_cid, "psql", "-U", "postgres", "-d", "scanly", "-tAc", "SELECT version_num FROM alembic_version;"],
            check=True, capture_output=True, text=True,
        ).stdout.strip()
        assert alembic_live == "018_nullable_ai_gen_website"
    finally:
        # Strict isolated cleanup: remove ONLY sitesecura_mr10_e2e_* containers, networks, volumes & mr10 test images
        subprocess.run(
            ["docker", "compose", "-p", project_name, "-f", str(compose_file), "down", "-v", "--remove-orphans"],
            capture_output=True,
        )
        imgs = subprocess.run(
            ["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"],
            capture_output=True, text=True,
        )
        if imgs.returncode == 0:
            to_rmi = [line.strip() for line in imgs.stdout.splitlines() if line.strip().startswith(image_prefix)]
            if to_rmi:
                subprocess.run(["docker", "rmi", "-f", *to_rmi], capture_output=True)


def test_mr10_deploy_psql_table_count_error_and_alembic_failure_gates(tmp_path):
    """F2 fast failure gates: psql TABLE_COUNT error & Alembic upgrade failure never silent-pass."""
    work = tmp_path / "work"
    bin_dir = tmp_path / "bin"
    rel_dir = tmp_path / "releases"
    bkp_dir = tmp_path / "backups"
    work.mkdir()
    bin_dir.mkdir()
    shutil.copytree(ROOT_DIR / "scripts", work / "scripts")
    env_file = work / ".env.test"
    compose_file = work / "compose.yml"
    env_file.write_text("POSTGRES_USER=postgres\nPOSTGRES_DB=scanly\n", encoding="utf-8")
    compose_file.write_text("services: {}\n", encoding="utf-8")

    # Seed pre-existing last_known_good to verify failures never corrupt it
    rel_dir.mkdir(parents=True)
    lkg_before = '{"release_id": "prior_good_rel", "status": "deployed"}'
    (rel_dir / "last_known_good.json").write_text(lkg_before, encoding="utf-8")
    (rel_dir / "last_known_good.meta").write_text("RELEASE_ID='prior_good_rel'\n", encoding="utf-8")

    docker_shim = bin_dir / "docker"
    docker_shim.write_text(
        """#!/usr/bin/env bash
ARGS="$*"
if [[ "$ARGS" == *"pg_isready"* ]]; then exit 0; fi
if [[ "$ARGS" == *"redis-cli ping"* ]]; then echo "PONG"; exit 0; fi
if [[ "$ARGS" == *"ps -q postgres"* ]]; then echo "fake_pg_cid"; exit 0; fi
if [[ "$ARGS" == *"information_schema.tables"* && "${SIMULATE_PSQL_FAIL:-0}" == "1" ]]; then
    echo "psql fatal connection loss" >&2
    exit 2
fi
if [[ "$ARGS" == *"information_schema.tables"* ]]; then
    echo "0"
    exit 0
fi
if [[ "$ARGS" == *"image inspect"* ]]; then
    echo "sha256:1111111111111111111111111111111111111111111111111111111111111111"
    exit 0
fi
if [[ "$ARGS" == *"alembic upgrade head"* ]]; then
    echo "FAILED: simulated migration error" >&2
    exit 1
fi
if [[ "$ARGS" == *"alembic downgrade"* ]]; then
    echo "UNEXPECTED AUTO DOWNGRADE EXECUTED" >&2
    exit 99
fi
exit 0
""",
        encoding="utf-8",
    )
    docker_shim.write_bytes(docker_shim.read_bytes().replace(b"\r\n", b"\n"))

    base_env = {
        "PATH": f"{_to_posix(bin_dir)}:{os.environ.get('PATH', '')}",
        "COMPOSE_FILE": _to_posix(compose_file),
        "ENV_FILE": _to_posix(env_file),
        "BACKUP_DIR": _to_posix(bkp_dir),
        "RELEASE_STATE_DIR": _to_posix(rel_dir),
        "LOCK_FILE": _to_posix(tmp_path / "lock"),
        "DEPLOY_SKIP_GIT_PULL": "1",
        "DEPLOY_ALLOW_DIRTY": "1",
    }

    # Case 1: psql TABLE_COUNT error MUST abort deploy immediately
    res_psql = _run_bash(
        "bash scripts/deploy.sh",
        cwd=work,
        env={**base_env, "SIMULATE_PSQL_FAIL": "1"},
    )
    assert res_psql.returncode != 0
    assert "inspection failed" in res_psql.stderr.lower()
    assert (rel_dir / "last_known_good.json").read_text(encoding="utf-8") == lkg_before

    # Case 2: Alembic upgrade head failure MUST abort deploy, record failure, never auto-downgrade
    res_alembic = _run_bash("bash scripts/deploy.sh", cwd=work, env=base_env)
    assert res_alembic.returncode != 0
    assert "migration failed" in res_alembic.stderr.lower()
    assert "auto downgrade" not in res_alembic.stderr.lower()
    assert (rel_dir / "last_known_good.json").read_text(encoding="utf-8") == lkg_before
    failed = [json.loads(p.read_text(encoding="utf-8")) for p in (rel_dir / "history").glob("*.json")]
    assert any(h["status"] == "failed" and h["failure_reason"] == "alembic_migration_failed" for h in failed)

