"""
SiteSecura EMAIL-17 — Production Email Readiness, Environment Contract, Validator CLI & Docker Compose Audit Suite.
Runs strictly offline/isolated without live credentials, real email sends, or production access.
"""
import base64
import json
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
API_ROOT = ROOT_DIR / "apps" / "api"
for p in (str(ROOT_DIR), str(API_ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.config import Settings
from app.repositories.email_ledger import EmailPrivacyConfigError, resolve_email_hash_key
from app.services.email_webhook_service import WebhookConfigurationError, verify_resend_webhook_signature
from app.tasks.celery_app import celery_app
from scripts.validate_email_production_config import (
    load_isolated_settings,
    main as validator_main,
    validate_email_production_settings,
)


def _sample_b64_secret(seed: bytes = b"0123456789abcdef0123456789abcdef") -> str:
    return "whsec_" + base64.b64encode(seed).decode("ascii")


def _valid_prod_settings(**overrides) -> Settings:
    wh = _sample_b64_secret()
    base = dict(
        ENVIRONMENT="production",
        SECRET_KEY="p" * 48,
        DATABASE_URL="postgresql+asyncpg://prod_u:strong_unique_pw_42@postgres:5432/scanly",
        DATABASE_URL_SYNC="postgresql://prod_u:strong_unique_pw_42@postgres:5432/scanly",
        REDIS_URL="redis://redis:6379/0",
        CELERY_BROKER_URL="redis://redis:6379/0",
        CELERY_RESULT_BACKEND="redis://redis:6379/0",
        FIREBASE_PROJECT_ID="sitesecura-prod",
        NEXT_PUBLIC_APP_URL="https://sitesecura.com",
        API_URL="https://sitesecura.com/api",
        EMAIL_PROVIDER="resend",
        RESEND_API_KEY="re_unit_test_fixture_not_live_987654321",
        RESEND_WEBHOOK_SECRET=wh,
        EMAIL_HASH_SECRET="h" * 48,
        EMAIL_APP_URL="https://sitesecura.com",
        EMAIL_FROM="SiteSecura <alerts@sitesecura.com>",
        EMAIL_FROM_NAME="SiteSecura",
        EMAIL_REPLY_TO="support@sitesecura.com",
    )
    base.update(overrides)
    return Settings.create_isolated(**base)


def test_env_production_example_has_complete_email_contract_and_no_local_urls():
    env_prod = ROOT_DIR / ".env.production.example"
    raw = env_prod.read_text(encoding="utf-8")
    for required_var in (
        "EMAIL_PROVIDER=resend",
        "RESEND_API_KEY=",
        "RESEND_API_BASE_URL=https://api.resend.com/emails",
        "RESEND_WEBHOOK_SECRET=",
        "EMAIL_HASH_SECRET=",
        "EMAIL_APP_URL=https://sitesecura.com",
        "EMAIL_FROM=",
        "EMAIL_FROM_NAME=",
        "EMAIL_REPLY_TO=",
        "EMAIL_SUPPORT_INBOX=",
        "EMAIL_TIMEOUT_SECONDS=",
        "EMAIL_MAX_RETRIES=",
        "EMAIL_RETRY_BACKOFF_SECONDS=",
    ):
        assert required_var in raw, f"{required_var} missing from .env.production.example"

    lowered = raw.lower()
    assert "localhost" not in lowered
    assert "127.0.0.1" not in lowered
    assert "trycloudflare" not in lowered

    # Example file must intentionally fail production validator because credentials are placeholders
    cfg = load_isolated_settings(env_prod)
    res = validate_email_production_settings(cfg)
    assert res["ok"] is False
    assert res["error_count"] >= 6


def test_validator_cli_passes_with_synthetic_prod_env_and_never_prints_secrets(tmp_path, capsys):
    wh_val = _sample_b64_secret(b"synthetic_svix_test_key_material_32")
    api_val = "re_synthetic_fixture_value_not_real_123"
    hash_val = "f9d8e7c6b5a4938271605f4e3d2c1b0a"
    sk_val = "a1b2c3d4e5f60718293a4b5c6d7e8f9011223344"

    env_file = tmp_path / ".env.production"
    env_file.write_text(
        "\n".join(
            [
                "ENVIRONMENT=production",
                f"SECRET_KEY={sk_val}",
                "DATABASE_URL=postgresql+asyncpg://prod_u:Str0ngPgPass!@postgres:5432/scanly",
                "DATABASE_URL_SYNC=postgresql://prod_u:Str0ngPgPass!@postgres:5432/scanly",
                "REDIS_URL=redis://redis:6379/0",
                "CELERY_BROKER_URL=redis://redis:6379/0",
                "CELERY_RESULT_BACKEND=redis://redis:6379/0",
                "FIREBASE_PROJECT_ID=sitesecura-prod",
                "NEXT_PUBLIC_APP_URL=https://sitesecura.com",
                "API_URL=https://sitesecura.com/api",
                "EMAIL_PROVIDER=resend",
                f"RESEND_API_KEY={api_val}",
                f"RESEND_WEBHOOK_SECRET={wh_val}",
                f"EMAIL_HASH_SECRET={hash_val}",
                "EMAIL_APP_URL=https://sitesecura.com",
                'EMAIL_FROM="SiteSecura <alerts@sitesecura.com>"',
                'EMAIL_FROM_NAME="SiteSecura"',
                'EMAIL_REPLY_TO="support@sitesecura.com"',
                "EMAIL_SUPPORT_INBOX=support@sitesecura.com",
                "EMAIL_TIMEOUT_SECONDS=10.0",
                "EMAIL_MAX_RETRIES=3",
                "EMAIL_RETRY_BACKOFF_SECONDS=2.0",
            ]
        ),
        encoding="utf-8",
    )

    rc = validator_main(["--env-file", str(env_file), "--format", "json"])
    out = capsys.readouterr().out
    assert rc == 0, out
    parsed = json.loads(out)
    assert parsed["ok"] is True
    assert parsed["error_count"] == 0
    for secret in (wh_val, api_val, hash_val, sk_val, "Str0ngPgPass!"):
        assert secret not in out


def test_email_hash_secret_placeholder_fails_closed():
    cfg = _valid_prod_settings(EMAIL_HASH_SECRET="generate_a_unique_random_secret")
    with pytest.raises(ValueError, match="EMAIL_HASH_SECRET must be a strong non-placeholder secret"):
        cfg.validate_production_configuration()

    # Even in ledger privacy helper when SECRET_KEY is default dev key, placeholder EMAIL_HASH_SECRET is rejected
    dev_cfg = Settings.create_isolated(
        ENVIRONMENT="development",
        SECRET_KEY="development-secret-key-scanly-replace-in-production",
        EMAIL_HASH_SECRET="generate_a_unique_random_secret",
    )
    with pytest.raises(EmailPrivacyConfigError):
        resolve_email_hash_key(dev_cfg)


def test_production_email_failure_gates():
    # Console provider prohibited in production
    res_console = validate_email_production_settings(_valid_prod_settings(EMAIL_PROVIDER="console"))
    assert res_console["ok"] is False

    # Missing RESEND_API_KEY fails
    res_key = validate_email_production_settings(_valid_prod_settings(RESEND_API_KEY=""))
    assert res_key["ok"] is False

    # Missing RESEND_WEBHOOK_SECRET fails strict validator & webhook verifier
    res_wh = validate_email_production_settings(_valid_prod_settings(RESEND_WEBHOOK_SECRET=""))
    assert res_wh["ok"] is False
    with pytest.raises(WebhookConfigurationError):
        verify_resend_webhook_signature(
            raw_body=b'{"type":"email.sent"}',
            headers={"svix-id": "msg_1", "svix-timestamp": "1700000000", "svix-signature": "v1,abc"},
            cfg=_valid_prod_settings(RESEND_WEBHOOK_SECRET=""),
        )

    # Localhost URL rejected in production
    res_url = validate_email_production_settings(_valid_prod_settings(EMAIL_APP_URL="http://localhost:3000"))
    assert res_url["ok"] is False


def test_docker_compose_prod_queue_and_shared_env_contract():
    compose_raw = (ROOT_DIR / "docker-compose.prod.yml").read_text(encoding="utf-8")
    for svc in ("api:", "worker:", "email_worker:", "beat:", "web:", "nginx:"):
        assert svc in compose_raw

    # Worker & Email Worker isolation
    assert '"-Q", "celery"' in compose_raw
    assert '"-Q", "email"' in compose_raw
    # All backend/worker services load shared ENV_FILE (.env.production)
    assert compose_raw.count("${ENV_FILE:-.env.production}") >= 4

    # Verify Celery routes and Beat recovery schedules
    routes = celery_app.conf.task_routes
    for task_name in (
        "app.tasks.email_tasks.send_email_task",
        "app.tasks.email_tasks.process_email_delivery_task",
        "app.tasks.email_tasks.send_weekly_security_digest_task",
        "app.tasks.email_tasks.recover_pending_email_deliveries_task",
        "app.tasks.email_tasks.process_email_webhook_event_task",
        "app.tasks.email_tasks.recover_pending_email_webhook_events_task",
    ):
        assert routes[task_name]["queue"] == "email"

    beat_sched = celery_app.conf.beat_schedule
    assert beat_sched["email-recovery-reconciler"]["options"]["queue"] == "email"
    assert beat_sched["email-webhook-recovery-reconciler"]["options"]["queue"] == "email"
    assert beat_sched["weekly-security-digest"]["options"]["queue"] == "email"
