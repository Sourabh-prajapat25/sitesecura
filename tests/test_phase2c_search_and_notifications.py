"""
SiteSecura — Phase 2C Backend Tests:
Global Search (/api/v1/search) & Notification Center (/api/v1/alerts/summary, /mark-all-read)
Verifies authentication, multi-tenant isolation, SQL wildcard escaping, retention limits,
Free-plan finding redaction, unread/read/dismissed counting, and ssl_expiring compatibility.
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
from app.models.scan import Report, Scan, ScanCheck
from app.models.user import User
from app.models.website import Website

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase2c_search_notifications.sqlite3"))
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
def setup_phase2c_test_db():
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
    monkeypatch.setattr("app.api.v1.scans.scan_website_task", MagicMock())
    _memory_rate_limits.clear()


def _create_tenant(client: TestClient, plan: str = "free"):
    uid_str = f"usr_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid_str}-owner"
    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200, res.text
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    if plan != "free":
        free_report_num = f"SEC-FREE-{uuid.uuid4().hex[:6].upper()}"
    pro_report_num = f"SEC-PRO-{uuid.uuid4().hex[:6].upper()}"

    with TestSyncSessionLocal() as sync_db:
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
            sync_db.commit()

    return user_id, org_id, {"Authorization": auth_header}


@pytest.fixture
def phase2c_tenants():
    client = TestClient(app)
    user_free_id, org_free_id, headers_free = _create_tenant(client, plan="free")
    user_pro_id, org_pro_id, headers_pro = _create_tenant(client, plan="pro")

    free_report_num = f"SEC-FREE-{uuid.uuid4().hex[:6].upper()}"
    pro_report_num = f"SEC-PRO-{uuid.uuid4().hex[:6].upper()}"

    with TestSyncSessionLocal() as sync_db:
        # Org Free data: 1 website, 2 scans (1 recent, 1 outside 7-day retention), 5 findings (only top 3 unlocked!)
        site_free = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="FreeAlpha Portal",
            domain="https://freealpha.example.com",
            normalized_domain="freealpha.example.com",
        )
        sync_db.add(site_free)
        sync_db.flush()

        scan_free_recent = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_free.id,
            requested_by_user_id=user_free_id,
            domain="https://freealpha.example.com",
            normalized_domain="freealpha.example.com",
            status="completed",
            score=58,
            risk_level="high",
            scan_type="manual",
            created_at=datetime.now(timezone.utc) - timedelta(days=1),
        )
        scan_free_expired = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_free.id,
            requested_by_user_id=user_free_id,
            domain="https://freealpha-archive.example.com",
            normalized_domain="freealpha-archive.example.com",
            status="completed",
            score=90,
            risk_level="low",
            scan_type="manual",
            created_at=datetime.now(timezone.utc) - timedelta(days=15),
        )
        sync_db.add_all([scan_free_recent, scan_free_expired])
        sync_db.flush()

        site_free.last_scan_id = scan_free_recent.id

        report_free = Report(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            scan_id=scan_free_recent.id,
            website_id=site_free.id,
            report_number=free_report_num,
            pdf_path="reports/free.pdf",
            file_size_bytes=1024,
        )
        sync_db.add(report_free)

        # 5 actionable issues + 1 pass on free scan -> top 3 unlocked, lowest-impact 2 locked
        free_checks = [
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_free_recent.id,
                check_type="ssl",
                name="TLS_CRITICAL_WEAK",
                title="Unlocked Critical TLS Finding",
                summary="Weak TLS cipher detected on freealpha.",
                severity="critical",
                status="fail",
                score_impact=-20,
            ),
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_free_recent.id,
                check_type="headers",
                name="CSP_MISSING",
                title="Unlocked High CSP Finding",
                summary="Content-Security-Policy header missing.",
                severity="high",
                status="fail",
                score_impact=-12,
            ),
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_free_recent.id,
                check_type="headers",
                name="HSTS_MISSING",
                title="Unlocked Medium HSTS Finding",
                summary="HSTS header missing.",
                severity="medium",
                status="warning",
                score_impact=-8,
            ),
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_free_recent.id,
                check_type="cookies",
                name="COOKIE_LOCKED_SECRET",
                title="LockedFourthFindingToken",
                summary="Sensitive Fourth Cookie Detail Must Be Redacted.",
                severity="low",
                status="warning",
                score_impact=-2,
            ),
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_free_recent.id,
                check_type="dns",
                name="DNS_LOCKED_SECRET",
                title="LockedFifthFindingToken",
                summary="Sensitive Fifth DNS Detail Must Be Redacted.",
                severity="low",
                status="warning",
                score_impact=-1,
            ),
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_free_recent.id,
                check_type="ssl",
                name="SSL_VALID",
                title="Valid SSL Certificate Pass",
                summary="Certificate is valid and should not appear as issue.",
                severity="info",
                status="pass",
                score_impact=0,
            ),
        ]
        sync_db.add_all(free_checks)

        # Free org alerts: 2 unread (incl. ssl_expiring), 1 read, 1 dismissed
        sync_db.add_all(
            [
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_free.id,
                    scan_id=scan_free_recent.id,
                    type="ssl_expiring",
                    severity="warning",
                    title="SSL Expiring Soon",
                    message="Certificate expires in 7 days.",
                    status="unread",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_free.id,
                    scan_id=scan_free_recent.id,
                    type="score_drop",
                    severity="critical",
                    title="Critical Score Drop",
                    message="Security score dropped by 15 points.",
                    status="unread",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_free.id,
                    type="monitoring_down",
                    severity="high",
                    title="Already Read Alert",
                    message="Site recovered after brief outage.",
                    status="read",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_free.id,
                    type="score_drop",
                    severity="medium",
                    title="Dismissed Alert",
                    message="Dismissed alert must not appear in active summary.",
                    status="dismissed",
                ),
            ]
        )

        # Org Pro data: isolated tenant with secret domain & finding + unread alert
        site_pro = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="ProOmega Secret Corp",
            domain="https://proomega-secret.example.org",
            normalized_domain="proomega-secret.example.org",
        )
        sync_db.add(site_pro)
        sync_db.flush()

        scan_pro = Scan(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            website_id=site_pro.id,
            requested_by_user_id=user_pro_id,
            domain="https://proomega-secret.example.org",
            normalized_domain="proomega-secret.example.org",
            status="completed",
            score=76,
            risk_level="medium",
            scan_type="deep",
        )
        sync_db.add(scan_pro)
        sync_db.flush()
        site_pro.last_scan_id = scan_pro.id

        sync_db.add(
            Report(
                id=uuid.uuid4(),
                organization_id=org_pro_id,
                scan_id=scan_pro.id,
                website_id=site_pro.id,
                report_number=pro_report_num,
                pdf_path="reports/pro.pdf",
                file_size_bytes=2048,
            )
        )
        sync_db.add(
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_pro.id,
                check_type="headers",
                name="PRO_SECRET_FINDING",
                title="ProSecretHeaderLeak",
                summary="Secret detail for Org Pro only.",
                severity="high",
                status="fail",
                score_impact=-10,
            )
        )
        sync_db.add(
            Alert(
                id=uuid.uuid4(),
                organization_id=org_pro_id,
                website_id=site_pro.id,
                scan_id=scan_pro.id,
                type="new_issue",
                severity="high",
                title="Pro Unread Alert",
                message="Should stay unread when Free tenant marks all read.",
                status="unread",
            )
        )

        sync_db.commit()

    return {
        "client": client,
        "headers_free": headers_free,
        "headers_pro": headers_pro,
        "org_free_id": org_free_id,
        "org_pro_id": org_pro_id,
        "pro_report_num": pro_report_num,
    }


def test_phase2c_endpoints_require_authentication():
    client = TestClient(app)
    assert client.get("/api/v1/search?q=alpha").status_code in (401, 403)
    assert client.get("/api/v1/alerts/summary").status_code in (401, 403)
    assert client.post("/api/v1/alerts/mark-all-read").status_code in (401, 403)


def test_search_is_strictly_tenant_isolated_and_wildcard_safe(phase2c_tenants):
    client = phase2c_tenants["client"]
    headers_free = phase2c_tenants["headers_free"]
    headers_pro = phase2c_tenants["headers_pro"]

    # Free tenant searching for Pro tenant's domain/report/finding gets nothing
    res = client.get("/api/v1/search?q=proomega", headers=headers_free)
    assert res.status_code == 200
    body = res.json()
    assert body["websites"] == []
    assert body["reports"] == []
    assert body["issues"] == []

    res_finding = client.get("/api/v1/search?q=ProSecretHeaderLeak", headers=headers_free)
    assert res_finding.status_code == 200
    assert res_finding.json()["issues"] == []

    # SQL wildcard '%' must NOT match everything
    res_wild = client.get("/api/v1/search?q=%", headers=headers_free)
    assert res_wild.status_code == 200
    wild_body = res_wild.json()
    assert wild_body["websites"] == []
    assert wild_body["reports"] == []
    assert wild_body["issues"] == []

    # Pro tenant finds its own site, deep scan report, and finding
    res_pro = client.get("/api/v1/search?q=proomega", headers=headers_pro)
    assert res_pro.status_code == 200
    pro_body = res_pro.json()
    assert len(pro_body["websites"]) == 1
    assert pro_body["websites"][0]["normalized_domain"] == "proomega-secret.example.org"
    assert len(pro_body["reports"]) == 1
    assert pro_body["reports"][0]["report_number"] == phase2c_tenants["pro_report_num"]


def test_search_enforces_free_tier_retention_and_finding_redaction(phase2c_tenants):
    client = phase2c_tenants["client"]
    headers_free = phase2c_tenants["headers_free"]

    # Retention check: scan from 15 days ago (> 7-day free retention) must NOT be returned
    res_old = client.get("/api/v1/search?q=freealpha-archive", headers=headers_free)
    assert res_old.status_code == 200
    assert res_old.json()["reports"] == []

    # Locked 4th/5th findings must NOT leak in search results for Free users
    res_locked = client.get("/api/v1/search?q=LockedFourthFindingToken", headers=headers_free)
    assert res_locked.status_code == 200
    assert res_locked.json()["issues"] == []

    res_locked_summary = client.get("/api/v1/search?q=Sensitive%20Fifth%20DNS", headers=headers_free)
    assert res_locked_summary.status_code == 200
    assert res_locked_summary.json()["issues"] == []

    # Unlocked top-3 finding DOES match
    res_unlocked = client.get("/api/v1/search?q=Unlocked%20Critical%20TLS", headers=headers_free)
    assert res_unlocked.status_code == 200
    issues = res_unlocked.json()["issues"]
    assert len(issues) == 1
    assert issues[0]["title"] == "Unlocked Critical TLS Finding"

    # Passing checks must NEVER appear as issues
    res_pass = client.get("/api/v1/search?q=Valid%20SSL%20Certificate%20Pass", headers=headers_free)
    assert res_pass.status_code == 200
    assert res_pass.json()["issues"] == []


def test_alerts_summary_and_mark_all_read_tenant_isolated(phase2c_tenants):
    client = phase2c_tenants["client"]
    headers_free = phase2c_tenants["headers_free"]
    headers_pro = phase2c_tenants["headers_pro"]

    # Free summary: 2 unread (ssl_expiring + score_drop), 1 read, dismissed excluded => active_count=3
    sum_res = client.get("/api/v1/alerts/summary?limit=15", headers=headers_free)
    assert sum_res.status_code == 200
    summary = sum_res.json()
    assert summary["unread_count"] == 2
    assert summary["active_count"] == 3
    assert len(summary["alerts"]) == 3
    statuses = [a["status"] for a in summary["alerts"]]
    assert "dismissed" not in statuses
    # Unread alerts ordered before read alerts
    assert statuses[:2] == ["unread", "unread"]
    assert any(a["type"] == "ssl_expiring" for a in summary["alerts"])

    # Mark all read for Free org
    mark_res = client.post("/api/v1/alerts/mark-all-read", headers=headers_free)
    assert mark_res.status_code == 200
    assert mark_res.json()["status"] == "ok"
    assert mark_res.json()["updated_count"] == 2

    # Subsequent Free summary shows 0 unread, active still 3
    sum_after = client.get("/api/v1/alerts/summary?limit=15", headers=headers_free)
    assert sum_after.status_code == 200
    assert sum_after.json()["unread_count"] == 0
    assert sum_after.json()["active_count"] == 3

    # Pro org unread alert must remain completely untouched
    pro_sum = client.get("/api/v1/alerts/summary?limit=15", headers=headers_pro)
    assert pro_sum.status_code == 200
    assert pro_sum.json()["unread_count"] == 1
    assert pro_sum.json()["alerts"][0]["title"] == "Pro Unread Alert"
