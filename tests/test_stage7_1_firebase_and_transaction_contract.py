"""
Stage 7.1 — Firebase Configuration Closure & PostgreSQL Transaction Contract Tests.
Uses ephemeral synthetic RSA keys generated at runtime in tmp_path (zero production secrets)
and SQLite/PostgreSQL isolated fixtures to verify fail-closed config & transaction contracts.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from google.auth.exceptions import DefaultCredentialsError
from sqlalchemy import create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parent.parent
API_DIR = ROOT_DIR / "apps" / "api"
for _p in (str(ROOT_DIR), str(API_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from apps.api.main import app  # noqa: E402
from app.core.config import Settings, settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models.scan import Scan  # noqa: E402
from app.models.user import Organization  # noqa: E402
from app.models.website import Monitoring, MonitoringIncident, Website  # noqa: E402
from app.services.firebase_admin import (  # noqa: E402
    FirebaseConfigurationError,
    get_firebase_app,
    reset_firebase_app_state,
    verify_firebase_token_payload,
)
from app.services.monitoring_incident_service import record_availability_probe_result  # noqa: E402


def _generate_ephemeral_test_sa_json(project_id: str) -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("ascii")
    return json.dumps(
        {
            "type": "service_account",
            "project_id": project_id,
            "private_key_id": "stage71-ephemeral-test-key-id",
            "private_key": pem,
            "client_email": f"firebase-adminsdk@{project_id}.iam.gserviceaccount.com",
            "client_id": "100000000000000000001",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    )


def _base_prod_kwargs(**overrides) -> dict:
    base = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": "stage71-prod-test-secret-key-at-least-32-chars",
        "DATABASE_URL": "postgresql+asyncpg://prod_u:strong_pass_99@postgres:5432/scanly",
        "DATABASE_URL_SYNC": "postgresql+psycopg2://prod_u:strong_pass_99@postgres:5432/scanly",
        "REDIS_URL": "redis://redis:6379/0",
        "FIREBASE_PROJECT_ID": "sitesecura-prod",
        "FIREBASE_AUTH_DOMAIN": "sitesecura-prod.firebaseapp.com",
        "NEXT_PUBLIC_FIREBASE_PROJECT_ID": "sitesecura-prod",
        "NEXT_PUBLIC_APP_URL": "https://sitesecura.com",
        "API_URL": "https://sitesecura.com/api",
        "RESEND_API_KEY": "re_live_valid_test_fixture_123456",
        "EMAIL_FROM": "SiteSecura <alerts@sitesecura.com>",
        "EMAIL_APP_URL": "https://sitesecura.com",
    }
    base.update(overrides)
    return base


def test_firebase_prod_config_rejects_empty_and_mismatched_project_id():
    cfg_empty = Settings.create_isolated(**_base_prod_kwargs(FIREBASE_PROJECT_ID="  ", NEXT_PUBLIC_FIREBASE_PROJECT_ID=None))
    with pytest.raises(ValueError, match="FIREBASE_PROJECT_ID must be specified in production"):
        cfg_empty.validate_production_configuration()

    cfg_mismatch = Settings.create_isolated(
        **_base_prod_kwargs(
            FIREBASE_PROJECT_ID="scanly-user",
            NEXT_PUBLIC_FIREBASE_PROJECT_ID="sitesecura-prod",
        )
    )
    with pytest.raises(ValueError, match="must match FIREBASE_PROJECT_ID"):
        cfg_mismatch.validate_production_configuration()

    cfg_domain_conflict = Settings.create_isolated(
        **_base_prod_kwargs(
            FIREBASE_PROJECT_ID="sitesecura-prod",
            FIREBASE_AUTH_DOMAIN="scanly-user.firebaseapp.com",
            NEXT_PUBLIC_FIREBASE_PROJECT_ID="sitesecura-prod",
        )
    )
    with pytest.raises(ValueError, match="FIREBASE_AUTH_DOMAIN"):
        cfg_domain_conflict.validate_production_configuration()


def test_firebase_staging_config_rejects_frontend_backend_mismatch():
    cfg = Settings.create_isolated(
        ENVIRONMENT="staging",
        SECRET_KEY="stage71-staging-secret-key-longer-than-32-chars",
        DATABASE_URL="postgresql+asyncpg://stg:StrongStg99@postgres:5432/scanly_staging",
        DATABASE_URL_SYNC="postgresql+psycopg2://stg:StrongStg99@postgres:5432/scanly_staging",
        REDIS_URL="redis://redis:6379/0",
        FIREBASE_PROJECT_ID="sitesecura-staging",
        NEXT_PUBLIC_FIREBASE_PROJECT_ID="sitesecura-prod",
        NEXT_PUBLIC_APP_URL="https://staging.sitesecura.com",
        API_URL="https://staging.sitesecura.com/api",
        EMAIL_APP_URL="https://staging.sitesecura.com",
        EMAIL_PROVIDER="console",
        EMAIL_FROM="SiteSecura Staging <alerts@staging.sitesecura.com>",
    )
    with pytest.raises(ValueError, match="must match FIREBASE_PROJECT_ID"):
        cfg.validate_production_configuration()


def test_firebase_prod_config_warns_on_legacy_default_and_missing_creds():
    cfg = Settings.create_isolated(
        **_base_prod_kwargs(
            FIREBASE_PROJECT_ID="scanly-user",
            FIREBASE_AUTH_DOMAIN="scanly-user.firebaseapp.com",
            NEXT_PUBLIC_FIREBASE_PROJECT_ID="scanly-user",
        )
    )
    warnings = cfg.validate_production_configuration()
    assert any("legacy default 'scanly-user'" in w for w in warnings)
    assert any("Explicit Firebase Admin service account credentials are not configured" in w for w in warnings)


def test_firebase_admin_ephemeral_test_sa_init_mismatch_and_503_fail_closed(monkeypatch, tmp_path: Path):
    reset_firebase_app_state()
    try:
        sa_path = tmp_path / "ephemeral-test-sa.json"
        sa_path.write_text(_generate_ephemeral_test_sa_json("sitesecura-prod"), encoding="utf-8")

        monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", None)
        monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)
        monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", str(sa_path))
        monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
        monkeypatch.setattr(settings, "GOOGLE_APPLICATION_CREDENTIALS", None)
        monkeypatch.setattr(settings, "FIREBASE_PROJECT_ID", "sitesecura-prod")

        fb_app = get_firebase_app()
        assert fb_app.project_id == "sitesecura-prod"

        with patch("app.services.firebase_admin.firebase_auth.verify_id_token", side_effect=DefaultCredentialsError("adc gone")):
            with pytest.raises(FirebaseConfigurationError, match="Application Default Credentials"):
                verify_firebase_token_payload("synthetic.jwt.token")

        # Mismatched project_id must fail closed
        reset_firebase_app_state()
        monkeypatch.setattr(settings, "FIREBASE_PROJECT_ID", "other-project")
        with pytest.raises(FirebaseConfigurationError, match="mismatch"):
            get_firebase_app()

        # Missing file must yield HTTP 503 FIREBASE_NOT_CONFIGURED on API
        reset_firebase_app_state()
        monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", str(tmp_path / "missing.json"))
        tc = TestClient(app)
        res = tc.get("/api/v1/websites", headers={"Authorization": "Bearer real.looking.jwt"})
        assert res.status_code == 503
        assert res.json()["detail"]["error"]["code"] == "FIREBASE_NOT_CONFIGURED"
    finally:
        reset_firebase_app_state()


def test_monitoring_probe_transaction_contract_internal_commit_and_rollback_safety(tmp_path: Path):
    db_file = tmp_path / "tx_contract.sqlite3"
    eng = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(eng)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)

    with SessionLocal() as db:
        org = Organization(id=uuid.uuid4(), name="Tx Org", type="personal")
        db.add(org)
        db.flush()
        site = Website(
            id=uuid.uuid4(),
            organization_id=org.id,
            name="Tx Site",
            domain="tx-contract.example.com",
            normalized_domain="tx-contract.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        db.flush()
        mon = Monitoring(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            enabled=True,
            status="active",
            frequency="daily",
        )
        down_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={"availability_probe": {"ssrf_rejected": False, "http_available": False, "https_available": False}},
        )
        db.add_all([mon, down_scan])
        # Mimic production caller (monitoring_service.py): commit scan state BEFORE calling helper
        db.commit()
        db.refresh(mon)

        # Simulated OperationalError on commit must roll back cleanly leaving 0 incidents & consecutive_down_count=0
        state = {"tripped": False}

        def _fail_once(session):
            if not state["tripped"]:
                state["tripped"] = True
                raise OperationalError("SIMULATED", {}, Exception("transient"))

        event.listen(SessionLocal, "before_commit", _fail_once)
        with pytest.raises(OperationalError):
            record_availability_probe_result(
                db, website=site, mon=mon, scan=down_scan, confirmation_threshold=1, dispatch_emails=False
            )
        db.rollback()
        event.remove(SessionLocal, "before_commit", _fail_once)

        with SessionLocal() as verify_db:
            assert verify_db.query(MonitoringIncident).count() == 0
            assert verify_db.get(Monitoring, mon.id).consecutive_down_count == 0

        # Clean invocation commits internally and leaves db outside uncommitted transaction
        db.refresh(mon)
        inc = record_availability_probe_result(
            db, website=site, mon=mon, scan=down_scan, confirmation_threshold=1, dispatch_emails=False
        )
        assert inc is not None and inc.status == "open"
        assert db.in_transaction() is False
        # Outer rollback after internal commit must not undo persisted incident
        db.rollback()
        with SessionLocal() as verify_db:
            assert verify_db.query(MonitoringIncident).filter_by(status="open").count() == 1
            assert verify_db.get(Monitoring, mon.id).consecutive_down_count == 1

    eng.dispose()
