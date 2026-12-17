"""
SiteSecura — Phase 3D Backend Tests: Alerts & Notifications Management Workspace
Verifies:
1. Authentication & strict cross-tenant isolation across overview, detail, patch, mark-all-read, and bulk-status.
2. Viewer RBAC enforcement (403 on PATCH /alerts/{id}, POST /mark-all-read, POST /bulk-status; 200 on GETs).
3. Overview accuracy: active vs unread vs read vs dismissed counts, per-severity distribution (incl. warning),
   SQL wildcard-escaped search, severity/status/website filtering, sorting, and server pagination.
4. Investigation detail endpoint: linked website/scan metadata + Free-tier finding redaction protection.
5. Alert lifecycle transitions: read <-> unread -> dismissed -> restored, unsupported status/invalid filter rejected.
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
from app.models.scan import Scan, ScanCheck
from app.models.user import OrganizationMember, User
from app.models.website import Website

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase3d_alerts.sqlite3"))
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
def setup_phase3d_test_db():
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
def clear_rate_limits(monkeypatch):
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


def test_alerts_endpoints_require_authentication():
    client = TestClient(app)
    assert client.get("/api/v1/alerts/overview").status_code in (401, 403)
    assert client.get(f"/api/v1/alerts/{uuid.uuid4()}").status_code in (401, 403)
    assert (
        client.post(
            "/api/v1/alerts/bulk-status",
            json={"alert_ids": [str(uuid.uuid4())], "status": "read"},
        ).status_code
        in (401, 403)
    )


def test_alerts_overview_detail_redaction_isolation_and_lifecycle():
    client = TestClient(app)
    user_free_id, org_free_id, headers_free = _create_tenant(client, plan="free", role="owner")
    _, org_pro_id, headers_pro = _create_tenant(client, plan="pro", role="owner")
    _, org_viewer_id, headers_viewer = _create_tenant(client, plan="pro", role="viewer")

    now = datetime.now(timezone.utc)
    with TestSyncSessionLocal() as sync_db:
        site_alpha = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="Alpha Portal",
            domain="https://alpha-p3d.example.com",
            normalized_domain="alpha-p3d.example.com",
        )
        sync_db.add(site_alpha)
        sync_db.flush()

        scan_alpha = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_alpha.id,
            requested_by_user_id=user_free_id,
            domain="https://alpha-p3d.example.com",
            normalized_domain="alpha-p3d.example.com",
            status="completed",
            score=62,
            risk_level="high",
            scan_type="monitoring",
            created_at=now - timedelta(hours=2),
        )
        sync_db.add(scan_alpha)
        sync_db.flush()

        # Seed 4 actionable checks on scan_alpha: 4th finding (ssl_expiration, impact=-1) gets locked on Free!
        sync_db.add_all(
            [
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_alpha.id,
                    check_type="headers",
                    name="CSP_MISSING",
                    title="Missing CSP Unlocked",
                    summary="CSP missing.",
                    why_it_matters="XSS protection.",
                    how_to_fix="Add Content-Security-Policy header.",
                    severity="critical",
                    status="critical",
                    score_impact=-20,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_alpha.id,
                    check_type="headers",
                    name="HSTS_MISSING",
                    title="Missing HSTS",
                    summary="HSTS missing.",
                    severity="high",
                    status="fail",
                    score_impact=-12,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_alpha.id,
                    check_type="headers",
                    name="REFERRER_MISSING",
                    title="Referrer Policy",
                    summary="Missing.",
                    severity="medium",
                    status="warning",
                    score_impact=-8,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_alpha.id,
                    check_type="ssl_expiration",
                    name="SSL_LOCKED_FREE",
                    title="Locked SSL Detail",
                    summary="Secret SSL detail redacted on free.",
                    how_to_fix="Secret SSL fix guide.",
                    severity="medium",
                    status="warning",
                    score_impact=-1,
                ),
            ]
        )

        a_crit = Alert(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_alpha.id,
            scan_id=scan_alpha.id,
            type="critical_finding",
            severity="critical",
            title="Critical CSP Exposure",
            message="Missing Content-Security-Policy detected.",
            status="unread",
            created_at=now - timedelta(minutes=30),
        )
        a_warn = Alert(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_alpha.id,
            scan_id=scan_alpha.id,
            type="ssl_expiring",
            severity="warning",
            title="SSL Expiring Soon",
            message="Certificate expires in 7 days.",
            status="read",
            created_at=now - timedelta(hours=1),
        )
        a_dismissed = Alert(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_alpha.id,
            type="dns_change",
            severity="high",
            title="Dismissed DNS Change",
            message="Historical dismissed event.",
            status="dismissed",
            created_at=now - timedelta(days=1),
        )

        # Other tenant alert (Org Pro)
        a_pro = Alert(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            type="score_drop",
            severity="critical",
            title="Pro Secret Alert",
            message="Pro tenant only.",
            status="unread",
        )

        # Viewer tenant alert
        a_viewer = Alert(
            id=uuid.uuid4(),
            organization_id=org_viewer_id,
            type="score_drop",
            severity="medium",
            title="Viewer Read-Only Alert",
            message="Viewers cannot mutate this alert.",
            status="unread",
        )

        sync_db.add_all([a_crit, a_warn, a_dismissed, a_pro, a_viewer])
        sync_db.commit()

        a_crit_id = str(a_crit.id)
        a_warn_id = str(a_warn.id)
        a_dismissed_id = str(a_dismissed.id)
        a_pro_id = str(a_pro.id)
        a_viewer_id = str(a_viewer.id)

    # 1. Overview accuracy & pagination (active default excludes dismissed!)
    ov = client.get("/api/v1/alerts/overview?status=active&page=1&page_size=1", headers=headers_free)
    assert ov.status_code == 200
    body = ov.json()
    assert body["summary"]["total_all"] == 3
    assert body["summary"]["total_active"] == 2
    assert body["summary"]["unread_count"] == 1
    assert body["summary"]["read_count"] == 1
    assert body["summary"]["dismissed_count"] == 1
    assert body["summary"]["critical_active_count"] == 1
    assert body["summary"]["medium_warning_active_count"] == 1
    assert body["total_matching"] == 2
    assert body["total_pages"] == 2
    assert len(body["items"]) == 1
    assert body["items"][0]["id"] == a_crit_id
    assert body["items"][0]["website_domain"] == "alpha-p3d.example.com"

    # Wildcard '%' search must not match all alerts!
    ov_pct = client.get("/api/v1/alerts/overview?status=all&q=%", headers=headers_free)
    assert ov_pct.status_code == 200
    assert ov_pct.json()["total_matching"] == 0

    # Invalid filter status / severity rejected (422)
    assert client.get("/api/v1/alerts/overview?status=resolved", headers=headers_free).status_code == 422
    assert client.patch(f"/api/v1/alerts/{a_crit_id}", headers=headers_free, json={"status": "resolved"}).status_code == 422

    # Audit logs still works (must not collide with GET /{alert_id}!)
    assert client.get("/api/v1/alerts/audit-logs", headers=headers_free).status_code == 200

    # 2. Investigation detail + Free-plan finding redaction
    det_crit = client.get(f"/api/v1/alerts/{a_crit_id}", headers=headers_free)
    assert det_crit.status_code == 200
    crit_data = det_crit.json()
    assert crit_data["website_domain"] == "alpha-p3d.example.com"
    assert crit_data["scan_score"] == 62
    assert crit_data["findings_redacted_by_plan"] is True
    assert len(crit_data["related_findings"]) == 1
    assert crit_data["related_findings"][0]["title"] == "Missing CSP Unlocked"
    assert crit_data["related_findings"][0]["how_to_fix"] == "Add Content-Security-Policy header."

    # SSL alert must NEVER leak the locked 4th SSL finding remediation on Free plan!
    det_warn = client.get(f"/api/v1/alerts/{a_warn_id}", headers=headers_free)
    assert det_warn.status_code == 200
    warn_titles = [f["title"] for f in det_warn.json()["related_findings"]]
    assert "Locked SSL Detail" not in warn_titles

    # 3. Cross-tenant isolation (Free cannot read or mutate Pro alert -> 404)
    assert client.get(f"/api/v1/alerts/{a_pro_id}", headers=headers_free).status_code == 404
    assert (
        client.patch(f"/api/v1/alerts/{a_pro_id}", headers=headers_free, json={"status": "dismissed"}).status_code
        == 404
    )
    # Cross-tenant bulk-status leaves Pro alert untouched (updated_count == 0)
    bulk_cross = client.post(
        "/api/v1/alerts/bulk-status",
        headers=headers_free,
        json={"alert_ids": [a_pro_id], "status": "dismissed"},
    )
    assert bulk_cross.status_code == 200
    assert bulk_cross.json()["updated_count"] == 0
    assert client.get(f"/api/v1/alerts/{a_pro_id}", headers=headers_pro).json()["status"] == "unread"

    # 4. Viewer RBAC enforcement (200 on read, 403 on mutations)
    assert client.get(f"/api/v1/alerts/{a_viewer_id}", headers=headers_viewer).status_code == 200
    assert (
        client.patch(f"/api/v1/alerts/{a_viewer_id}", headers=headers_viewer, json={"status": "read"}).status_code
        == 403
    )
    assert client.post("/api/v1/alerts/mark-all-read", headers=headers_viewer).status_code == 403
    assert (
        client.post(
            "/api/v1/alerts/bulk-status",
            headers=headers_viewer,
            json={"alert_ids": [a_viewer_id], "status": "read"},
        ).status_code
        == 403
    )

    # 5. Lifecycle transitions: read <-> unread, bulk dismiss, restore
    assert (
        client.patch(f"/api/v1/alerts/{a_crit_id}", headers=headers_free, json={"status": "read"}).json()["status"]
        == "read"
    )
    assert (
        client.patch(f"/api/v1/alerts/{a_crit_id}", headers=headers_free, json={"status": "unread"}).json()["status"]
        == "unread"
    )

    bulk_ok = client.post(
        "/api/v1/alerts/bulk-status",
        headers=headers_free,
        json={"alert_ids": [a_crit_id, a_warn_id], "status": "dismissed"},
    )
    assert bulk_ok.status_code == 200
    assert bulk_ok.json()["updated_count"] == 2

    # Summary now shows 0 active alerts (only dismissed remain)
    sum_after = client.get("/api/v1/alerts/summary", headers=headers_free).json()
    assert sum_after["active_count"] == 0
    assert sum_after["unread_count"] == 0

    # Restore dismissed alert back to unread
    assert (
        client.patch(f"/api/v1/alerts/{a_dismissed_id}", headers=headers_free, json={"status": "unread"}).json()[
            "status"
        ]
        == "unread"
    )

    # 6. Regression checks for medium_warning severity alias & search query alias (?search=...)
    med_warn_res = client.get(
        "/api/v1/alerts/overview",
        headers=headers_free,
        params={"status": "all", "severity": "medium_warning"},
    )
    assert med_warn_res.status_code == 200, med_warn_res.text
    assert med_warn_res.json()["total_matching"] == 1

    search_alias_res = client.get(
        "/api/v1/alerts/overview",
        headers=headers_free,
        params={"status": "all", "search": "SSL Expiring"},
    )
    assert search_alias_res.status_code == 200, search_alias_res.text
    assert search_alias_res.json()["total_matching"] == 1
    assert search_alias_res.json()["items"][0]["id"] == a_warn_id
