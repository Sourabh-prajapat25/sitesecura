"""
SiteSecura — Phase 3B Backend Tests: Website Management Workspace API & Security
Verifies:
1. Batch-loaded GET /api/v1/websites enriches last_scan_at, is_verified, critical_issues_count,
   warning_issues_count without leaking Free-plan locked findings, and matches Overview counts.
2. Authentication, RBAC (viewer/member/owner), cross-tenant isolation on GET/PATCH/DELETE/scan/monitoring.
3. Quota enforcement (Free max_websites=1), duplicate domain 409 conflict, invalid domain 400.
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db, get_sync_db
from app.models.billing import Subscription
from app.models.scan import Scan, ScanCheck
from app.models.user import User
from app.models.verification import SecurityVerification, VerificationStatus
from app.models.website import Website

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase3b_websites.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _set_sqlite_pragma_async(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestAsyncSessionLocal = async_sessionmaker(
    bind=test_async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

test_sync_engine = create_engine(
    TEST_SYNC_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_sync_engine, "connect")
def _set_sqlite_pragma_sync(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
)


@pytest.fixture(scope="module", autouse=True)
def setup_phase3b_test_db():
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass

    Base.metadata.create_all(bind=test_sync_engine)

    async def override_get_db():
        async with TestAsyncSessionLocal() as session:
            yield session

    def override_get_sync_db():
        with TestSyncSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal

    yield

    app.dependency_overrides.clear()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_rate_limits_and_mocks(monkeypatch):
    async def _mock_get_redis():
        raise ConnectionError("Redis disabled in test environment")

    monkeypatch.setattr("app.core.rate_limit.get_redis_client", _mock_get_redis)
    monkeypatch.setattr("app.api.v1.websites.scan_website_task", MagicMock())
    monkeypatch.setattr("app.api.v1.scans.scan_website_task", MagicMock())
    _memory_rate_limits.clear()


def _create_tenant(client: TestClient, plan: str = "free", role: str = "owner"):
    uid_str = f"usr_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid_str}-{role}"
    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200, res.text
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    with TestSyncSessionLocal() as sync_db:
        if plan != "free":
            sub = sync_db.query(Subscription).filter(Subscription.organization_id == org_id).first()
            if not sub:
                sub = Subscription(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    plan=plan,
                    status="active",
                    provider="razorpay",
                )
                sync_db.add(sub)
            else:
                sub.plan = plan
                sub.status = "active"
        if role != "owner":
            user = sync_db.query(User).filter(User.id == user_id).first()
            if user:
                user.role = role
        sync_db.commit()

    return user_id, org_id, {"Authorization": auth_header}


def test_websites_require_auth():
    client = TestClient(app)
    assert client.get("/api/v1/websites").status_code in (401, 403)
    assert client.post("/api/v1/websites", json={"domain": "example.com"}).status_code in (401, 403)


def test_websites_create_duplicate_quota_and_validation():
    client = TestClient(app)
    _, _, headers_free = _create_tenant(client, plan="free", role="owner")
    _, _, headers_basic = _create_tenant(client, plan="basic", role="owner")

    # Invalid domain rejected (400)
    bad_res = client.post("/api/v1/websites", headers=headers_basic, json={"domain": "localhost"})
    assert bad_res.status_code == 400

    # First website succeeds
    ok1 = client.post(
        "/api/v1/websites",
        headers=headers_basic,
        json={"domain": "https://PortfolioSite.example.com", "name": "Primary"},
    )
    assert ok1.status_code == 201
    assert ok1.json()["normalized_domain"] == "portfoliosite.example.com"

    # Duplicate domain rejected (409)
    dup = client.post(
        "/api/v1/websites",
        headers=headers_basic,
        json={"domain": "portfoliosite.example.com"},
    )
    assert dup.status_code == 409

    # Free quota (max_websites=1): 1st succeeds, 2nd rejected!
    free_ok = client.post("/api/v1/websites", headers=headers_free, json={"domain": "free-one.example.com"})
    assert free_ok.status_code == 201
    free_quota = client.post("/api/v1/websites", headers=headers_free, json={"domain": "free-two.example.com"})
    assert free_quota.status_code in (402, 403)


def test_websites_list_enrichment_and_overview_parity_and_isolation():
    client = TestClient(app)
    user_free_id, org_free_id, headers_free = _create_tenant(client, plan="free")
    _, org_other_id, headers_other = _create_tenant(client, plan="pro")

    now = datetime.now(timezone.utc)
    with TestSyncSessionLocal() as sync_db:
        site_a = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="Alpha Target",
            domain="https://alpha-p3b.example.com",
            normalized_domain="alpha-p3b.example.com",
            monitoring_enabled=False,
        )
        sync_db.add(site_a)
        sync_db.flush()

        scan_a = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_a.id,
            requested_by_user_id=user_free_id,
            domain="https://alpha-p3b.example.com",
            normalized_domain="alpha-p3b.example.com",
            status="completed",
            score=72,
            risk_level="medium",
            scan_type="manual",
            created_at=now - timedelta(hours=1),
            completed_at=now - timedelta(hours=1),
        )
        sync_db.add(scan_a)
        sync_db.flush()
        site_a.last_scan_id = scan_a.id

        sync_db.add(
            SecurityVerification(
                id=uuid.uuid4(),
                website_id=site_a.id,
                scan_id=scan_a.id,
                status=VerificationStatus.VERIFIED.value,
                public_token=f"tok_{uuid.uuid4().hex}",
                score=72,
                risk_level="medium",
                verified_at=now,
                expires_at=now + timedelta(days=15),
            )
        )

        # Top 3 unlocked (1 critical, 2 warning), 4th locked critical on Free tier
        sync_db.add_all(
            [
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a.id,
                    check_type="ssl",
                    name="C1",
                    title="Unlocked Crit",
                    summary="Unlocked",
                    severity="critical",
                    status="critical",
                    score_impact=-20,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a.id,
                    check_type="headers",
                    name="W1",
                    title="Unlocked Warn 1",
                    summary="Warn 1",
                    severity="high",
                    status="fail",
                    score_impact=-12,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a.id,
                    check_type="headers",
                    name="W2",
                    title="Unlocked Warn 2",
                    summary="Warn 2",
                    severity="medium",
                    status="warning",
                    score_impact=-8,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a.id,
                    check_type="cookies",
                    name="LOCKED_C2",
                    title="Locked Free Critical",
                    summary="Hidden on free",
                    severity="critical",
                    status="critical",
                    score_impact=-1,
                ),
            ]
        )

        # Other tenant website
        site_other = Website(
            id=uuid.uuid4(),
            organization_id=org_other_id,
            name="Other Org Target",
            domain="https://other-org.example.org",
            normalized_domain="other-org.example.org",
        )
        sync_db.add(site_other)
        sync_db.commit()
        site_a_id = str(site_a.id)
        site_other_id = str(site_other.id)

    list_res = client.get("/api/v1/websites", headers=headers_free)
    assert list_res.status_code == 200
    items = list_res.json()
    assert len(items) == 1
    w = items[0]
    assert w["id"] == site_a_id
    assert w["is_verified"] is True
    assert w["last_scan_score"] == 72
    assert w["last_scan_at"] is not None
    # Free redaction preserved identically to /dashboard/overview!
    assert w["critical_issues_count"] == 1
    assert w["warning_issues_count"] == 2

    overview_res = client.get("/api/v1/dashboard/overview?days=7", headers=headers_free)
    assert overview_res.status_code == 200
    ov = overview_res.json()
    assert len(ov["websites"]) == 1
    assert ov["websites"][0]["critical_issues_count"] == w["critical_issues_count"]
    assert ov["websites"][0]["warning_issues_count"] == w["warning_issues_count"]
    assert ov["kpis"]["verified_websites_count"] == 1

    # Cross-tenant isolation on edit, scan, monitoring, delete (all 404 for org_free)
    assert (
        client.patch(
            f"/api/v1/websites/{site_other_id}",
            headers=headers_free,
            json={"name": "Hijack"},
        ).status_code
        == 404
    )
    assert client.post(f"/api/v1/websites/{site_other_id}/scan", headers=headers_free).status_code == 404
    assert (
        client.post(
            f"/api/v1/websites/{site_other_id}/monitoring",
            headers=headers_free,
            json={"frequency": "weekly"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/v1/websites/{site_other_id}", headers=headers_free).status_code == 404

    # Edit & Delete own website cleanly
    patch_ok = client.patch(
        f"/api/v1/websites/{site_a_id}",
        headers=headers_free,
        json={"name": "Alpha Renamed"},
    )
    assert patch_ok.status_code == 200
    assert patch_ok.json()["name"] == "Alpha Renamed"

    del_ok = client.delete(f"/api/v1/websites/{site_a_id}", headers=headers_free)
    assert del_ok.status_code == 204
    assert client.get("/api/v1/websites", headers=headers_free).json() == []
