"""SiteSecura Phase 1I — Staging Environment Isolation & Safety Validation Suite."""
import os
import re
import sys
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "apps" / "api"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from app.core.config import Settings  # noqa: E402
from scripts.validate_staging_config import validate_staging_settings  # noqa: E402


def _valid_staging_settings(**overrides) -> Settings:
    base = {
        "ENVIRONMENT": "staging",
        "SECRET_KEY": "staging-secret-key-unique-and-longer-than-32-chars",
        "DATABASE_URL": "postgresql+asyncpg://postgres_staging:staging_pass@postgres:5432/scanly_staging",
        "DATABASE_URL_SYNC": "postgresql+psycopg2://postgres_staging:staging_pass@postgres:5432/scanly_staging",
        "REDIS_URL": "redis://redis:6379/0",
        "FIREBASE_PROJECT_ID": "sitesecura-staging",
        "NEXT_PUBLIC_APP_URL": "https://staging.sitesecura.com",
        "API_URL": "https://staging.sitesecura.com/api",
        "EMAIL_APP_URL": "https://staging.sitesecura.com",
        "EMAIL_PROVIDER": "console",
        "EMAIL_FROM": "SiteSecura Staging <alerts@staging.sitesecura.com>",
        "DODO_ENVIRONMENT": "test_mode",
        "ENABLE_DODO": False,
        "RAZORPAY_KEY_ID": "rzp_test_staging123456",
        "STRIPE_SECRET_KEY": None,
        "PARTNER_PAYOUT_ENCRYPTION_KEY": Fernet.generate_key().decode("ascii"),
        "PARTNER_COMMISSION_HOLD_DAYS": None,
    }
    base.update(overrides)
    return Settings.create_isolated(**base)


def test_valid_isolated_staging_configuration_passes():
    cfg = _valid_staging_settings()
    warnings = cfg.validate_production_configuration()
    assert any("PARTNER_COMMISSION_HOLD_DAYS is None" in w for w in warnings)
    report = validate_staging_settings(cfg)
    assert report["ok"] is True
    assert report["errors"] == []
    assert report["unresolved_policy_flags"]["PARTNER_COMMISSION_HOLD_DAYS"] is None


@pytest.mark.parametrize(
    "overrides,expected_substr",
    [
        ({"EMAIL_APP_URL": "https://sitesecura.com"}, "cannot target production host"),
        ({"NEXT_PUBLIC_APP_URL": "https://app.sitesecura.com"}, "cannot target production host"),
        ({"FIREBASE_PROJECT_ID": "sitesecura-prod"}, "isolated from production Firebase project"),
        ({"DATABASE_URL": "sqlite+aiosqlite:///./staging.db"}, "cannot be SQLite"),
        ({"DATABASE_URL": "postgresql+asyncpg://u:scanly_dev_password@pg:5432/scanly_staging"}, "scanly_dev_password"),
        ({"RAZORPAY_KEY_ID": "rzp_live_abc123"}, "live-mode prefix ('rzp_live_')"),
        ({"STRIPE_SECRET_KEY": "sk_live_abc123"}, "live-mode prefix ('sk_live_')"),
        ({"DODO_ENVIRONMENT": "live_mode", "ENABLE_DODO": True, "DODO_API_KEY": "d_test", "DODO_WEBHOOK_SECRET": "w_test",
          "DODO_PRODUCT_BASIC_MONTHLY": "p1", "DODO_PRODUCT_BASIC_YEARLY": "p2", "DODO_PRODUCT_PRO_MONTHLY": "p3",
          "DODO_PRODUCT_PRO_YEARLY": "p4", "DODO_PRODUCT_AGENCY_MONTHLY": "p5", "DODO_PRODUCT_AGENCY_YEARLY": "p6"},
         "cannot be 'live_mode' outside production"),
        ({"ALLOWED_ORIGINS": "*"}, "CORS wildcard '*' is prohibited"),
        ({"SECRET_KEY": "short"}, "at least 32 characters"),
        ({"PARTNER_PAYOUT_ENCRYPTION_KEY": "invalid-key"}, "valid 32-byte URL-safe base64 Fernet key"),
        ({"PARTNER_PAYOUT_ENCRYPTION_KEY": "staging-secret-key-unique-and-longer-than-32-chars"}, "distinct from SECRET_KEY"),
    ],
)
def test_staging_configuration_rejects_unsafe_or_production_values(overrides, expected_substr):
    cfg = _valid_staging_settings(**overrides)
    with pytest.raises(ValueError, match=re.escape(expected_substr)):
        cfg.validate_production_configuration()


def test_cross_env_collision_detection_blocks_shared_secrets_without_leaking():
    shared_fernet = Fernet.generate_key().decode("ascii")
    prod_cfg = Settings.create_isolated(
        ENVIRONMENT="production",
        SECRET_KEY="prod-unique-secret-key-at-least-32-characters-long",
        DATABASE_URL="postgresql+asyncpg://prod:ProdSecret123@prod-db:5432/scanly",
        DATABASE_URL_SYNC="postgresql+psycopg2://prod:ProdSecret123@prod-db:5432/scanly",
        REDIS_URL="redis://prod-redis:6379/0",
        FIREBASE_PROJECT_ID="sitesecura-prod",
        RESEND_API_KEY="re_prod_secret_key_value_999",
        PARTNER_PAYOUT_ENCRYPTION_KEY=shared_fernet,
    )
    staging_cfg = _valid_staging_settings(PARTNER_PAYOUT_ENCRYPTION_KEY=shared_fernet)
    report = validate_staging_settings(staging_cfg, prod_cfg=prod_cfg)
    assert report["ok"] is False
    joined = "\n".join(report["errors"])
    assert "PARTNER_PAYOUT_ENCRYPTION_KEY in staging matches" in joined
    assert shared_fernet not in joined
    assert "ProdSecret123" not in joined


def test_og6a_revalidation_and_placeholder_isolation_validation():
    # Reusing BLOG_REVALIDATE_SECRET across prod and staging must fail
    prod_cfg = Settings.create_isolated(
        ENVIRONMENT="production",
        SECRET_KEY="prod-unique-secret-key-at-least-32-characters-long",
        DATABASE_URL="postgresql+asyncpg://prod:ProdSecret123@prod-db:5432/scanly",
        DATABASE_URL_SYNC="postgresql+psycopg2://prod:ProdSecret123@prod-db:5432/scanly",
        REDIS_URL="redis://prod-redis:6379/0",
        FIREBASE_PROJECT_ID="sitesecura-prod",
        BLOG_REVALIDATE_SECRET="shared-revalidate-secret-value-12345",
    )
    stg_shared = _valid_staging_settings(
        NEXT_REVALIDATE_URL="http://web:3000/api/revalidate/blog",
        BLOG_REVALIDATE_SECRET="shared-revalidate-secret-value-12345",
    )
    rep_shared = validate_staging_settings(stg_shared, prod_cfg=prod_cfg)
    assert rep_shared["ok"] is False
    assert any("BLOG_REVALIDATE_SECRET in staging matches" in e for e in rep_shared["errors"])
    assert "shared-revalidate-secret-value-12345" not in "\n".join(rep_shared["errors"])

    # Pointing NEXT_REVALIDATE_URL to production host must fail
    stg_prod_reval = _valid_staging_settings(
        NEXT_REVALIDATE_URL="https://sitesecura.com/api/revalidate/blog",
        BLOG_REVALIDATE_SECRET="staging-only-revalidate-secret-9999",
    )
    rep_prod_host = validate_staging_settings(stg_prod_reval)
    assert rep_prod_host["ok"] is False
    assert any("NEXT_REVALIDATE_URL cannot target production host" in e for e in rep_prod_host["errors"])

    # Template placeholders must fail closed
    stg_placeholder = _valid_staging_settings(
        SECRET_KEY="REPLACE_WITH_UNIQUE_STAGING_64_HEX_SECRET_NEVER_REUSE_PROD",
        BLOG_REVALIDATE_SECRET="REPLACE_WITH_UNIQUE_STAGING_REVALIDATE_SECRET",
    )
    rep_ph = validate_staging_settings(
        stg_placeholder,
        raw_env={"NEXT_PUBLIC_SITE_URL": "https://staging.sitesecura.com", "POSTGRES_PASSWORD": "REPLACE_WITH_PASSWORD"},
    )
    assert rep_ph["ok"] is False
    assert any("SECRET_KEY still contains a placeholder" in e for e in rep_ph["errors"])
    assert any("BLOG_REVALIDATE_SECRET still contains a placeholder" in e for e in rep_ph["errors"])
    assert any("POSTGRES_PASSWORD still contains a placeholder" in e for e in rep_ph["errors"])
