"""
SiteSecura — Phase 3C Backend Tests: Monitoring Management Workspace
Verifies:
1. Authentication, strict cross-tenant isolation (404/empty), viewer RBAC (403 on mutations).
2. Plan entitlements: Free blocked from enabling/resuming monitoring (403); Basic/Pro frequency rules.
3. Operations lifecycle: Enable (POST), Pause without deleting config (PATCH is_active=false),
   Resume (PATCH is_active=true), Frequency update (PATCH frequency), idempotent duplicate POST,
   invalid frequency (422), missing/unknown website (404).
4. Monitoring overview summary accuracy: Total configured vs Active vs Paused vs Upcoming (strictly
   future next_run_at), Coverage percent, Activity feed separates scheduled monitoring scans from
   manual scans, Alerts exclude dismissed alerts.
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
from app.models.alert import Alert
from app.models.billing import Subscription
from app.models.scan import Scan
from app.models.user import OrganizationMember, User
from app.models.website import Monitoring, Website

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase3c_monitoring.sqlite3"))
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
def setup_phase3c_test_db():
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
            member = (
                sync_db.query(OrganizationMember)
                .filter(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.user_id == user_id,
                )
                .first()
            )
            if member:
                member.role = role
        sync_db.commit()

    return user_id, org_id, {"Authorization": auth_header}


def test_monitoring_overview_requires_auth():
    client = TestClient(app)
    assert client.get("/api/v1/monitoring/overview").status_code in (401, 403)


def test_monitoring_rbac_entitlements_and_tenant_isolation():
    client = TestClient(app)
    _, org_free_id, headers_free = _create_tenant(client, plan="free", role="owner")
    _, org_pro_id, headers_pro = _create_tenant(client, plan="pro", role="owner")
    _, org_viewer_id, headers_viewer = _create_tenant(client, plan="pro", role="viewer")

    # Seed 1 site for Free org, 1 site for Pro org, 1 site for Viewer org
    with TestSyncSessionLocal() as sync_db:
        site_free = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="Free Domain",
            domain="https://free-mon.example.com",
            normalized_domain="free-mon.example.com",
        )
        site_pro = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="Pro Domain",
            domain="https://pro-mon.example.org",
            normalized_domain="pro-mon.example.org",
        )
        site_viewer = Website(
            id=uuid.uuid4(),
            organization_id=org_viewer_id,
            name="Viewer Org Domain",
            domain="https://viewer-mon.example.net",
            normalized_domain="viewer-mon.example.net",
        )
        sync_db.add_all([site_free, site_pro, site_viewer])
        sync_db.commit()
        site_free_id = str(site_free.id)
        site_pro_id = str(site_pro.id)
        site_viewer_id = str(site_viewer.id)

    # Free user gets monitoring_allowed=False and cannot enable monitoring (403)
    ov_free = client.get("/api/v1/monitoring/overview", headers=headers_free)
    assert ov_free.status_code == 200
    assert ov_free.json()["monitoring_allowed"] is False
    assert ov_free.json()["summary"]["coverage_percent"] == 0

    en_free = client.post(
        f"/api/v1/websites/{site_free_id}/monitoring",
        headers=headers_free,
        json={"frequency": "weekly"},
    )
    assert en_free.status_code == 403

    # Viewer role gets 200 on overview, 403 on mutations against their org website
    assert client.get("/api/v1/monitoring/overview", headers=headers_viewer).status_code == 200
    assert (
        client.post(
            f"/api/v1/websites/{site_viewer_id}/monitoring",
            headers=headers_viewer,
            json={"frequency": "weekly"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/websites/{site_viewer_id}/monitoring",
            headers=headers_viewer,
            json={"is_active": False},
        ).status_code
        == 403
    )

    # Cross-tenant isolation: Free owner cannot touch Pro website monitoring (404)
    assert (
        client.get(f"/api/v1/websites/{site_pro_id}/monitoring", headers=headers_free).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/websites/{site_pro_id}/monitoring",
            headers=headers_free,
            json={"frequency": "weekly"},
        ).status_code
        == 404
    )
    assert (
        client.patch(
            f"/api/v1/websites/{site_pro_id}/monitoring",
            headers=headers_free,
            json={"is_active": False},
        ).status_code
        == 404
    )

    # Invalid frequency rejected (422)
    assert (
        client.post(
            f"/api/v1/websites/{site_pro_id}/monitoring",
            headers=headers_pro,
            json={"frequency": "hourly"},
        ).status_code
        == 422
    )
    # Non-existent website returns 404
    assert (
        client.post(
            f"/api/v1/websites/{uuid.uuid4()}/monitoring",
            headers=headers_pro,
            json={"frequency": "weekly"},
        ).status_code
        == 404
    )


def test_monitoring_lifecycle_pause_resume_and_activity_accuracy():
    client = TestClient(app)
    user_pro_id, org_pro_id, headers_pro = _create_tenant(client, plan="pro", role="owner")
    _, org_other_id, _ = _create_tenant(client, plan="pro", role="owner")

    now = datetime.now(timezone.utc)
    with TestSyncSessionLocal() as sync_db:
        site_active = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="Active Target",
            domain="https://active-p3c.example.com",
            normalized_domain="active-p3c.example.com",
        )
        site_not_enrolled = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="Unenrolled Target",
            domain="https://unenrolled-p3c.example.com",
            normalized_domain="unenrolled-p3c.example.com",
        )
        sync_db.add_all([site_active, site_not_enrolled])
        sync_db.flush()

        # Seed a manual scan (MUST NOT appear in scheduled monitoring activity) and a scheduled scan
        sync_db.add_all(
            [
                Scan(
                    id=uuid.uuid4(),
                    organization_id=org_pro_id,
                    website_id=site_active.id,
                    requested_by_user_id=user_pro_id,
                    domain="https://active-p3c.example.com",
                    normalized_domain="active-p3c.example.com",
                    status="completed",
                    score=88,
                    risk_level="low",
                    scan_type="manual",
                    completed_at=now - timedelta(hours=2),
                ),
                Scan(
                    id=uuid.uuid4(),
                    organization_id=org_pro_id,
                    website_id=site_active.id,
                    requested_by_user_id=user_pro_id,
                    domain="https://active-p3c.example.com",
                    normalized_domain="active-p3c.example.com",
                    status="completed",
                    score=91,
                    risk_level="low",
                    scan_type="monitoring",
                    completed_at=now - timedelta(hours=1),
                ),
            ]
        )

        # Alerts: 1 active unread monitoring alert, 1 dismissed alert (must be excluded), 1 other-org alert
        sync_db.add_all(
            [
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_pro_id,
                    website_id=site_active.id,
                    type="ssl_expiring",
                    severity="warning",
                    title="Active SSL Warning",
                    message="SSL expires in 10 days.",
                    status="unread",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_pro_id,
                    website_id=site_active.id,
                    type="score_drop",
                    severity="high",
                    title="Dismissed Score Alert",
                    message="Should be excluded.",
                    status="dismissed",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_other_id,
                    type="ssl_expiring",
                    severity="critical",
                    title="Other Tenant SSL Alert",
                    message="Must never leak.",
                    status="unread",
                ),
            ]
        )
        sync_db.commit()
        site_active_id = str(site_active.id)

    # 1. Enable monitoring (POST) -> idempotent repeat POST keeps single config
    r1 = client.post(
        f"/api/v1/websites/{site_active_id}/monitoring",
        headers=headers_pro,
        json={"frequency": "daily"},
    )
    assert r1.status_code == 201
    assert r1.json()["is_active"] is True
    assert r1.json()["frequency"] == "daily"
    assert r1.json()["next_run_at"] is not None

    r_dup = client.post(
        f"/api/v1/websites/{site_active_id}/monitoring",
        headers=headers_pro,
        json={"frequency": "daily"},
    )
    assert r_dup.status_code == 201
    assert r_dup.json()["id"] == r1.json()["id"]

    # Overview check while active
    ov1 = client.get("/api/v1/monitoring/overview", headers=headers_pro).json()
    assert ov1["summary"]["total_registered_websites"] == 2
    assert ov1["summary"]["total_monitored_configured"] == 1
    assert ov1["summary"]["monitoring_active"] == 1
    assert ov1["summary"]["monitoring_paused"] == 0
    assert ov1["summary"]["not_enrolled"] == 1
    assert ov1["summary"]["upcoming_scheduled_scans"] == 1
    assert ov1["summary"]["coverage_percent"] == 50

    # Activity contains monitoring scan & MONITORING_ENABLED, NOT manual scan score 88!
    activity_titles = [ev["title"] for ev in ov1["recent_activity"]]
    activity_details = [ev.get("detail") or "" for ev in ov1["recent_activity"]]
    assert "Scheduled scan completed" in activity_titles
    assert "Monitoring enabled" in activity_titles
    assert all("88/100" not in d for d in activity_details)

    # Alerts exclude dismissed & other tenant
    alert_titles = [a["title"] for a in ov1["monitoring_alerts"]]
    assert alert_titles == ["Active SSL Warning"]

    # 2. Pause monitoring WITHOUT deleting config (PATCH is_active=false)
    pause_res = client.patch(
        f"/api/v1/websites/{site_active_id}/monitoring",
        headers=headers_pro,
        json={"is_active": False},
    )
    assert pause_res.status_code == 200
    assert pause_res.json()["is_active"] is False
    assert pause_res.json()["status"] == "paused"

    ov2 = client.get("/api/v1/monitoring/overview", headers=headers_pro).json()
    assert ov2["summary"]["total_monitored_configured"] == 1
    assert ov2["summary"]["monitoring_active"] == 0
    assert ov2["summary"]["monitoring_paused"] == 1
    assert ov2["summary"]["upcoming_scheduled_scans"] == 0
    assert ov2["summary"]["coverage_percent"] == 0

    # 3. Resume monitoring (PATCH is_active=true) & update frequency (PATCH frequency="weekly")
    resume_res = client.patch(
        f"/api/v1/websites/{site_active_id}/monitoring",
        headers=headers_pro,
        json={"is_active": True, "frequency": "weekly"},
    )
    assert resume_res.status_code == 200
    assert resume_res.json()["is_active"] is True
    assert resume_res.json()["frequency"] == "weekly"
    assert resume_res.json()["next_run_at"] is not None
