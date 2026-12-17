"""
Scanly - Firebase Authentication Phase 2 Comprehensive Test Suite
Tests token verification, /auth/sync, /auth/me, idempotency, multi-tenant organization isolation, and RBAC.
Uses isolated per-test NullPool SQLAlchemy engines and TestClient context managers so async DB connections
never outlive owning event loops on Windows ProactorEventLoop or Linux runners.
"""
import asyncio
from pathlib import Path
from unittest.mock import patch
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

import apps.api.main as main_module
from apps.api.main import app
import app.api.v1.scans as scans_module
import app.core.rate_limit as rate_limit_module
import app.db.session as session_module
from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db


@pytest.fixture
def isolated_client(monkeypatch, tmp_path: Path):
    """
    Provides an isolated per-test FastAPI TestClient backed by a NullPool async/sync SQLite database.
    Guarantees clean event-loop & connection pool disposal after every test without mutating local PG dev data.
    """
    db_file = tmp_path / f"firebase_phase2_{uuid.uuid4().hex[:8]}.sqlite3"
    async_url = f"sqlite+aiosqlite:///{db_file}"
    sync_url = f"sqlite:///{db_file}"

    test_async_engine = create_async_engine(
        async_url,
        echo=False,
        poolclass=NullPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_async_engine.sync_engine, "connect")
    def _enable_sqlite_fk_async(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    test_sync_engine = create_engine(
        sync_url,
        poolclass=NullPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(test_sync_engine, "connect")
    def _enable_sqlite_fk_sync(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingAsyncSessionLocal = async_sessionmaker(
        bind=test_async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    TestingSyncSessionLocal = sessionmaker(
        bind=test_sync_engine,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    async def _override_get_db():
        async with TestingAsyncSessionLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    def _override_get_sync_db():
        return TestingSyncSessionLocal()

    async def _init_schema():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init_schema())

    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "async_engine", test_async_engine)
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "sync_engine", test_sync_engine)
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(main_module, "async_engine", test_async_engine)
    monkeypatch.setattr(scans_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "SCANNER_MODE", "fixture")
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    rate_limit_module._memory_rate_limits.clear()

    # Keep scan persistence real while preventing Celery/Redis side effects from mutating dev queues
    with patch("app.api.v1.scans.scan_website_task.delay", return_value=None):
        with patch("app.api.v1.scans.check_rate_limit", return_value=True):
            with TestClient(app) as client:
                yield client

    app.dependency_overrides = prev_overrides
    asyncio.run(test_async_engine.dispose())
    test_sync_engine.dispose()


def test_missing_authorization_returns_401(isolated_client: TestClient):
    """1. Missing Authorization header produces 401 with clean error detail."""
    res = isolated_client.get("/api/v1/auth/me")
    assert res.status_code == 401
    data = res.json()
    assert "error" in data.get("detail", {})
    assert data["detail"]["error"]["code"] == "AUTHENTICATION_REQUIRED"


def test_invalid_bearer_token_returns_401(isolated_client: TestClient):
    """2. Malformed or invalid Bearer token produces 401."""
    res = isolated_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer "})
    assert res.status_code == 401
    assert res.json()["detail"]["error"]["code"] == "AUTHENTICATION_REQUIRED"

    with patch("app.core.security.firebase_admin_service.verify_firebase_token_payload", side_effect=Exception("Invalid signature")):
        res2 = isolated_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.fake.token"})
        assert res2.status_code == 401
        assert res2.json()["detail"]["error"]["code"] == "INVALID_AUTH_TOKEN"


def test_expired_firebase_token_returns_401(isolated_client: TestClient):
    """3. Expired Firebase token produces 401."""
    with patch("app.core.security.firebase_admin_service.verify_firebase_token_payload", side_effect=Exception("Token has expired")):
        res = isolated_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer expired.firebase.jwt"})
        assert res.status_code == 401
        assert res.json()["detail"]["error"]["code"] == "INVALID_AUTH_TOKEN"


def test_valid_firebase_token_verification(isolated_client: TestClient):
    """4. Valid Firebase ID token is verified and returns authenticated user context."""
    mock_payload = {
        "uid": "fb_uid_test_101",
        "email": "sarah.connor@example.com",
        "name": "Sarah Connor",
        "email_verified": True,
        "iss": "https://securetoken.google.com/scanly-user",
        "aud": "scanly-user",
    }
    with patch("app.core.security.firebase_admin_service.verify_firebase_token_payload", return_value=mock_payload):
        res = isolated_client.get("/api/v1/auth/me", headers={"Authorization": "Bearer mock.valid.firebase.token"})
        assert res.status_code == 200
        data = res.json()
        assert "user" in data
        assert "organization" in data
        assert "plan" in data
        assert data["plan"] == "free"
        assert data["user"]["email"] == "sarah.connor@example.com"
        assert data["user"]["name"] == "Sarah Connor"
        assert data["user"]["firebase_uid"] == "fb_uid_test_101"
        assert "Sarah Connor's Workspace" in data["organization"]["name"]


def test_auth_sync_idempotency(isolated_client: TestClient):
    """5, 6, 7, 8. /auth/sync provisions user & org on first call and is strictly idempotent on repeated calls."""
    unique_uid = f"fb_sync_uid_{uuid.uuid4().hex[:8]}"
    mock_payload = {
        "uid": unique_uid,
        "email": f"{unique_uid}@domain.com",
        "name": "Alex Mercer",
        "email_verified": True,
    }

    with patch("app.core.security.firebase_admin_service.verify_firebase_token_payload", return_value=mock_payload):
        headers = {"Authorization": f"Bearer token_for_{unique_uid}"}

        # First sync call -> creates user and personal organization
        res1 = isolated_client.post("/api/v1/auth/sync", headers=headers)
        assert res1.status_code == 200
        data1 = res1.json()
        user_id_1 = data1["user"]["id"]
        org_id_1 = data1["organization"]["id"]
        assert data1["status"] == "synced"
        assert data1["plan"] == "free"
        assert data1["user"]["name"] == "Alex Mercer"

        # Second sync call -> must return exact same user and org (no duplicate creation)
        res2 = isolated_client.post("/api/v1/auth/sync", headers=headers)
        assert res2.status_code == 200
        data2 = res2.json()
        assert data2["user"]["id"] == user_id_1
        assert data2["organization"]["id"] == org_id_1
        assert data2["plan"] == "free"

        # Third call -> idempotent /me lookup
        res3 = isolated_client.get("/api/v1/auth/me", headers=headers)
        assert res3.status_code == 200
        data3 = res3.json()
        assert data3["user"]["id"] == user_id_1
        assert data3["organization"]["id"] == org_id_1
        assert data3["plan"] == "free"


def test_organization_data_isolation(isolated_client: TestClient):
    """10. User A cannot view, modify, or delete User B's websites or data."""
    headers_user_a = {"Authorization": "Bearer dev-token-usera-pro"}
    headers_user_b = {"Authorization": "Bearer dev-token-userb-pro"}

    # User A creates website
    create_res = isolated_client.post(
        "/api/v1/websites",
        headers=headers_user_a,
        json={"domain": "usera-secure-app.com", "name": "User A App"},
    )
    assert create_res.status_code == 201
    site_a_id = create_res.json()["id"]

    # User A can view website A
    get_res_a = isolated_client.get(f"/api/v1/websites/{site_a_id}", headers=headers_user_a)
    assert get_res_a.status_code == 200

    # User B CANNOT view website A -> 404
    get_res_b = isolated_client.get(f"/api/v1/websites/{site_a_id}", headers=headers_user_b)
    assert get_res_b.status_code == 404

    # User B CANNOT update website A -> 404
    patch_res_b = isolated_client.patch(
        f"/api/v1/websites/{site_a_id}",
        headers=headers_user_b,
        json={"name": "Hacked App"},
    )
    assert patch_res_b.status_code == 404

    # User B CANNOT delete website A -> 404
    del_res_b = isolated_client.delete(f"/api/v1/websites/{site_a_id}", headers=headers_user_b)
    assert del_res_b.status_code == 404


def test_admin_rbac_protection(isolated_client: TestClient):
    """18. Non-admin users cannot access admin endpoints."""
    headers_regular = {"Authorization": "Bearer dev-token-regularuser-pro"}
    headers_admin = {"Authorization": "Bearer dev-token-superadmin-admin"}

    # Regular user receives 403 Forbidden
    res_regular = isolated_client.get("/api/v1/admin/metrics", headers=headers_regular)
    assert res_regular.status_code == 403
    assert "ADMIN_ACCESS_REQUIRED" in str(res_regular.json())

    # Admin user receives 200 OK
    res_admin = isolated_client.get("/api/v1/admin/metrics", headers=headers_admin)
    assert res_admin.status_code == 200
    assert "total_users" in res_admin.json()


def test_public_scan_remains_unauthenticated(isolated_client: TestClient):
    """11. Public anonymous scan works with no Authorization header."""
    res = isolated_client.post("/api/v1/scans", json={"domain": "public-test-site.org"})
    assert res.status_code == 201
    data = res.json()
    assert data["domain"] == "public-test-site.org"
    assert data["scan_type"] == "public"


def test_authenticated_scan_associates_with_user(isolated_client: TestClient):
    """12. Authenticated user scan associates with the user's account."""
    headers = {"Authorization": "Bearer dev-token-scanneruser-pro"}
    res = isolated_client.post("/api/v1/scans", headers=headers, json={"domain": "auth-test-site.org"})
    assert res.status_code == 201
    data = res.json()
    assert data["domain"] == "auth-test-site.org"
    assert data["scan_type"] == "manual"


def test_bearer_header_edge_cases_and_optional_token(isolated_client: TestClient):
    """Verifies empty Bearer, whitespace-only, duplicate empty Bearer, and non-Bearer schemes."""
    from app.core.security import get_optional_user_token

    for bad_header in [
        "Bearer",
        "Bearer ",
        "Bearer   \t ",
        "Bearer Bearer",
        "Bearer Bearer ",
        "Basic dXNlcjpwYXNz",
        "Token some_api_token",
    ]:
        res = isolated_client.get("/api/v1/auth/me", headers={"Authorization": bad_header})
        assert res.status_code == 401, f"Expected 401 for {bad_header!r}, got {res.status_code}"
        assert res.json()["detail"]["error"]["code"] == "AUTHENTICATION_REQUIRED"
        assert res.headers.get("www-authenticate") == "Bearer"
        assert asyncio.run(get_optional_user_token(credentials=None, authorization=bad_header)) is None
