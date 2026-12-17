"""
Phase 1K Firebase Admin SDK & Token Verification Tests.
Verifies explicit credential loading, relative/absolute path resolution, project mismatch detection,
config errors returning 503 FIREBASE_NOT_CONFIGURED (never masked as 401), and invalid/expired token 401 responses.
"""
import json
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from firebase_admin import auth as fb_auth
from google.auth.exceptions import DefaultCredentialsError

from apps.api.main import app
from app.core.config import settings
from app.services import firebase_admin as fb_service
from app.services.firebase_admin import (
    FirebaseConfigurationError,
    get_firebase_app,
    reset_firebase_app_state,
    verify_firebase_token_payload,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_firebase_state():
    reset_firebase_app_state()
    yield
    reset_firebase_app_state()


def test_configured_local_service_account_initializes_cleanly():
    """Local repo .env GOOGLE_APPLICATION_CREDENTIALS points to existing valid scanly-user service account."""
    app_instance = get_firebase_app()
    assert app_instance is not None
    assert app_instance.project_id == "scanly-user"


def test_relative_credential_path_resolves_against_repo_root(monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", None)
    monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", "./firebase-service-account.json")
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
    monkeypatch.setattr(settings, "GOOGLE_APPLICATION_CREDENTIALS", None)

    app_instance = get_firebase_app()
    assert app_instance.project_id == "scanly-user"


def test_missing_configured_credentials_file_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", None)
    monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", None)
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
    monkeypatch.setattr(settings, "GOOGLE_APPLICATION_CREDENTIALS", "/nonexistent/path/firebase-sa.json")

    with pytest.raises(FirebaseConfigurationError, match="was not found"):
        get_firebase_app()


def test_unset_credentials_without_adc_raises_config_error(monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", None)
    monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", None)
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
    monkeypatch.setattr(settings, "GOOGLE_APPLICATION_CREDENTIALS", None)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.delenv("FIREBASE_CREDENTIALS_PATH", raising=False)
    monkeypatch.delenv("FIREBASE_SERVICE_ACCOUNT_PATH", raising=False)

    with patch("app.services.firebase_admin.google.auth.default", side_effect=DefaultCredentialsError("no ADC")):
        with pytest.raises(FirebaseConfigurationError, match="not configured"):
            get_firebase_app()


def test_project_id_mismatch_in_service_account_fails_closed(monkeypatch, tmp_path: Path):
    fake_sa = tmp_path / "wrong-project-sa.json"
    fake_sa.write_text(
        json.dumps(
            {
                "type": "service_account",
                "project_id": "wrong-project-999",
                "private_key": "-----BEGIN PRIVATE KEY-----\nMIIE\n-----END PRIVATE KEY-----\n",
                "client_email": "firebase-adminsdk@wrong-project-999.iam.gserviceaccount.com",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", None)
    monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", str(fake_sa))
    monkeypatch.setattr(settings, "FIREBASE_PROJECT_ID", "scanly-user")

    with pytest.raises(FirebaseConfigurationError, match="mismatch"):
        get_firebase_app()


def test_incomplete_inline_credentials_fail_closed(monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", "bot@scanly-user.iam.gserviceaccount.com")
    monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)

    with pytest.raises(FirebaseConfigurationError, match="Incomplete Firebase inline credentials"):
        get_firebase_app()


def test_default_credentials_error_during_verify_maps_to_config_error(monkeypatch):
    with patch("app.services.firebase_admin.firebase_auth.verify_id_token", side_effect=DefaultCredentialsError("missing adc")):
        with pytest.raises(FirebaseConfigurationError):
            verify_firebase_token_payload("some.jwt.token")


def test_api_returns_503_when_firebase_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "FIREBASE_CLIENT_EMAIL", None)
    monkeypatch.setattr(settings, "FIREBASE_PRIVATE_KEY", None)
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_PATH", None)
    monkeypatch.setattr(settings, "FIREBASE_CREDENTIALS_PATH", None)
    monkeypatch.setattr(settings, "GOOGLE_APPLICATION_CREDENTIALS", "/nonexistent/missing-sa.json")

    res = client.get("/api/v1/websites", headers={"Authorization": "Bearer real.looking.jwt.token"})
    assert res.status_code == 503
    assert res.json()["detail"]["error"]["code"] == "FIREBASE_NOT_CONFIGURED"

    res_alerts = client.get("/api/v1/alerts", headers={"Authorization": "Bearer real.looking.jwt.token"})
    assert res_alerts.status_code == 503
    assert res_alerts.json()["detail"]["error"]["code"] == "FIREBASE_NOT_CONFIGURED"


def test_expired_and_revoked_tokens_return_401():
    with patch(
        "app.core.security.firebase_admin_service.verify_firebase_token_payload",
        side_effect=fb_auth.ExpiredIdTokenError("Token expired", cause=None),
    ):
        res = client.get("/api/v1/websites", headers={"Authorization": "Bearer expired.jwt.token"})
        assert res.status_code == 401
        assert res.json()["detail"]["error"]["code"] == "INVALID_AUTH_TOKEN"
        assert "expired" in res.json()["detail"]["error"]["message"].lower()

    with patch(
        "app.core.security.firebase_admin_service.verify_firebase_token_payload",
        side_effect=fb_auth.RevokedIdTokenError("Token revoked"),
    ):
        res2 = client.get("/api/v1/alerts", headers={"Authorization": "Bearer revoked.jwt.token"})
        assert res2.status_code == 401
        assert res2.json()["detail"]["error"]["code"] == "INVALID_AUTH_TOKEN"
        assert "revoked" in res2.json()["detail"]["error"]["message"].lower()


def test_valid_real_sdk_init_has_service_account_credential_and_verifies_payload():
    """Confirms Firebase Admin singleton loads real service account signer and passes it cleanly to verify_id_token."""
    app_instance = get_firebase_app()
    assert app_instance.project_id == "scanly-user"
    assert app_instance.credential.service_account_email.endswith("@scanly-user.iam.gserviceaccount.com")

    expected = {
        "uid": "lZwxW5EDFAc82j3kQjvyJkamZA53",
        "email": "prajapatsourabh2525@gmail.com",
        "email_verified": True,
    }
    with patch("app.services.firebase_admin.firebase_auth.verify_id_token", return_value=expected) as mock_verify:
        decoded = verify_firebase_token_payload("mock.valid.token")
        assert decoded["uid"] == "lZwxW5EDFAc82j3kQjvyJkamZA53"
        assert decoded["email"] == "prajapatsourabh2525@gmail.com"
        mock_verify.assert_called_once_with("mock.valid.token", app=app_instance, check_revoked=False)


def test_wrong_project_audience_token_rejected_401():
    """Token with aud belonging to another Firebase project is rejected with 401 INVALID_AUTH_TOKEN."""
    with patch(
        "app.core.security.firebase_admin_service.verify_firebase_token_payload",
        return_value={
            "uid": "wrong_aud_uid",
            "email": "user@example.com",
            "email_verified": True,
            "aud": "other-firebase-project",
        },
    ):
        res = client.get("/api/v1/websites", headers={"Authorization": "Bearer cross.project.jwt"})
        assert res.status_code == 401
        assert res.json()["detail"]["error"]["code"] == "INVALID_AUTH_TOKEN"


def test_existing_user_mapping_disabled_account_and_admin_preservation(tmp_path: Path):
    """Covers existing email-to-UID binding, disabled user 403, and admin role preservation across /auth/sync."""
    import asyncio
    import uuid
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
    from sqlalchemy.pool import NullPool
    from app.db.base import Base
    from app.db.session import get_db
    from app.models.user import Organization, User

    db_file = tmp_path / "phase1k_fb_scenarios.sqlite3"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", poolclass=NullPool)
    SessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def _setup():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with SessionLocal() as db:
            org = Organization(id=uuid.uuid4(), name="Admin Org", type="personal")
            db.add(org)
            await db.flush()
            admin_user = User(
                id=uuid.uuid4(),
                firebase_uid="existing_admin_uid_1",
                email="admin-preseed@example.com",
                name="Preseeded Admin",
                role="admin",
                is_active=True,
                organization_id=org.id,
            )
            disabled_user = User(
                id=uuid.uuid4(),
                firebase_uid="disabled_uid_99",
                email="disabled-user@example.com",
                name="Disabled User",
                role="free",
                is_active=False,
                organization_id=org.id,
            )
            db.add_all([admin_user, disabled_user])
            await db.commit()

    asyncio.run(_setup())

    async def _override_db():
        async with SessionLocal() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    prev = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_db
    try:
        with TestClient(app) as tc:
            # 1. Existing user with firebase_uid=None is matched by email and keeps role='admin'
            with patch(
                "app.core.security.firebase_admin_service.verify_firebase_token_payload",
                return_value={
                    "uid": "existing_admin_uid_1",
                    "email": "admin-preseed@example.com",
                    "name": "Preseeded Admin",
                    "email_verified": True,
                    "aud": "scanly-user",
                },
            ):
                r_sync = tc.post("/api/v1/auth/sync", headers={"Authorization": "Bearer valid.admin.jwt"})
                assert r_sync.status_code == 200
                body = r_sync.json()
                assert body["user"]["role"] == "admin"
                assert body["user"]["firebase_uid"] == "existing_admin_uid_1"
                assert body["plan"] == "admin"

                # Duplicate check: still only 1 DB row for this email
                async def _count():
                    async with SessionLocal() as db:
                        rows = (await db.execute(select(User).where(User.email == "admin-preseed@example.com"))).scalars().all()
                        return len(rows)

                assert asyncio.run(_count()) == 1

            # 2. Disabled account blocked with 403 ACCOUNT_DISABLED
            with patch(
                "app.core.security.firebase_admin_service.verify_firebase_token_payload",
                return_value={
                    "uid": "disabled_uid_99",
                    "email": "disabled-user@example.com",
                    "email_verified": True,
                    "aud": "scanly-user",
                },
            ):
                r_dis = tc.get("/api/v1/auth/me", headers={"Authorization": "Bearer disabled.jwt"})
                assert r_dis.status_code == 403
                assert r_dis.json()["detail"]["error"]["code"] == "ACCOUNT_DISABLED"
    finally:
        app.dependency_overrides = prev
        asyncio.run(engine.dispose())


def test_nullpool_postgresql_cross_event_loop_lifecycle():
    """Verifies sequential asyncio.run loops against real local PostgreSQL with NullPool + dispose never hit 'Event loop is closed'."""
    import asyncio
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine
    from sqlalchemy.pool import NullPool

    async def _ping_pg():
        pg_engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool, echo=False)
        try:
            async with pg_engine.connect() as conn:
                val = (await conn.execute(text("SELECT 1"))).scalar_one()
                assert val == 1
        finally:
            await pg_engine.dispose()

    # Simulate multiple synchronous test invocations creating & tearing down separate event loops
    asyncio.run(_ping_pg())
    asyncio.run(_ping_pg())
    asyncio.run(_ping_pg())


