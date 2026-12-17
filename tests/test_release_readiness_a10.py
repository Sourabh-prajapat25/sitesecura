"""
SiteSecura AI-A10 Production Release Readiness Regression Tests.

Verifies the deployment, container, configuration, backup/restore, and security fixes
implemented during the AI-A10 production release preparation audit.
"""
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from apps.api.main import lifespan, app
from app.core.config import Settings

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_a10_dockerignore_blocks_nested_dotenv_files():
    content = (ROOT_DIR / ".dockerignore").read_text(encoding="utf-8")
    assert "**/.env" in content
    assert "**/.env.*" in content
    assert "!.env.example" in content
    assert "!.env.production.example" in content


def test_a10_dockerfile_web_and_compose_prod_build_args_volumes_and_healthchecks():
    dockerfile_web = (ROOT_DIR / "infra" / "Dockerfile.web").read_text(encoding="utf-8")
    for var in (
        "NEXT_PUBLIC_API_URL",
        "NEXT_PUBLIC_APP_URL",
        "NEXT_PUBLIC_SITE_URL",
        "NEXT_PUBLIC_FIREBASE_API_KEY",
        "NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN",
        "NEXT_PUBLIC_FIREBASE_PROJECT_ID",
        "NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET",
        "NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID",
        "NEXT_PUBLIC_FIREBASE_APP_ID",
    ):
        assert f"ARG {var}" in dockerfile_web
        assert f"ENV {var}=${var}" in dockerfile_web

    compose_prod = (ROOT_DIR / "docker-compose.prod.yml").read_text(encoding="utf-8")
    assert "storage_media:" in compose_prod
    assert "storage_media:/app/storage/media" in compose_prod
    assert "MEDIA_ROOT: /app/storage/media" in compose_prod
    assert "inspect ping" in compose_prod
    assert "pathlib.Path('/proc')" in compose_prod
    assert "condition: service_healthy" in compose_prod
    for var in (
        "NEXT_PUBLIC_FIREBASE_API_KEY:",
        "NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN:",
        "NEXT_PUBLIC_FIREBASE_PROJECT_ID:",
        "NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET:",
        "NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID:",
        "NEXT_PUBLIC_FIREBASE_APP_ID:",
    ):
        assert var in compose_prod


def test_a10_config_cors_and_firebase_credentials_path_consistency():
    prod_settings = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        ALLOWED_ORIGINS="https://sitesecura.com, https://admin.sitesecura.com, http://localhost:3000",
        FIREBASE_CREDENTIALS_PATH="/app/secrets/firebase-service-account.json",
    )
    origins = prod_settings.cors_origins
    assert "https://admin.sitesecura.com" in origins
    assert "https://sitesecura.com" in origins
    assert "http://localhost:3000" not in origins
    assert "http://127.0.0.1:3000" not in origins
    assert prod_settings.FIREBASE_CREDENTIALS_PATH == "/app/secrets/firebase-service-account.json"


def test_a10_nginx_proxy_timeouts_support_ai_failover_budget():
    nginx_prod = (ROOT_DIR / "infra" / "nginx.prod.conf").read_text(encoding="utf-8")
    assert "proxy_read_timeout 120s;" in nginx_prod
    assert "proxy_send_timeout 120s;" in nginx_prod


def test_a10_scripts_hardening_env_file_rollback_tags_and_on_error_stop():
    deploy_sh = (ROOT_DIR / "scripts" / "deploy.sh").read_text(encoding="utf-8")
    assert "--env-file" in deploy_sh
    assert "set -a" in deploy_sh
    assert ":rollback" in deploy_sh
    assert "--workdir /app/apps/api" in deploy_sh

    backup_sh = (ROOT_DIR / "scripts" / "backup_postgres.sh").read_text(encoding="utf-8")
    assert 'ENV_FILE="${ENV_FILE:-.env.production}"' in backup_sh

    restore_sh = (ROOT_DIR / "scripts" / "test_restore.sh").read_text(encoding="utf-8")
    assert "ON_ERROR_STOP=1" in restore_sh
    for table in ("monitoring", "subscriptions", "ai_generations", "alembic_version"):
        assert table in restore_sh

    health_sh = (ROOT_DIR / "scripts" / "healthcheck.sh").read_text(encoding="utf-8")
    assert "http://localhost:3000/" in health_sh
    assert "FAILURES=$((FAILURES + 1))" in health_sh

    rollback_sh = (ROOT_DIR / "scripts" / "rollback.sh").read_text(encoding="utf-8")
    assert "--env-file" in rollback_sh


@pytest.mark.asyncio
async def test_a10_production_lifespan_skips_create_all():
    prod_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        SECRET_KEY="a" * 64,
        DATABASE_URL="postgresql+asyncpg://pguser:strongpass@postgres:5432/scanly",
        DATABASE_URL_SYNC="postgresql+psycopg2://pguser:strongpass@postgres:5432/scanly",
        REDIS_URL="redis://redis:6379/0",
        FIREBASE_PROJECT_ID="sitesecura-prod",
        NEXT_PUBLIC_APP_URL="https://sitesecura.com",
        RESEND_API_KEY="re_live_synthetic_validation_key",
        EMAIL_FROM="SiteSecura <alerts@sitesecura.com>",
    )

    fake_conn = AsyncMock()
    fake_begin_ctx = AsyncMock()
    fake_begin_ctx.__aenter__.return_value = fake_conn
    fake_begin_ctx.__aexit__.return_value = False

    fake_engine = AsyncMock()
    fake_engine.begin = lambda: fake_begin_ctx

    with patch("apps.api.main.settings", prod_cfg), \
         patch("apps.api.main.async_engine", fake_engine), \
         patch("app.core.rate_limit.close_redis_client", new_callable=AsyncMock), \
         patch("app.services.ai.orchestrator.orchestrator.close", new_callable=AsyncMock):
        async with lifespan(app):
            pass

    fake_engine.dispose.assert_awaited_once()
    fake_conn.run_sync.assert_not_called()
