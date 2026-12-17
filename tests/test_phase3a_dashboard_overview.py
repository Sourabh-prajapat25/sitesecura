"""
SiteSecura — Phase 3A Backend Tests: Security Overview Aggregation Endpoint
Verifies authentication, cross-tenant isolation, historical double-counting prevention,
unscored site exclusion from average score, Free-tier retention clamping & finding redaction,
SSL alert deduplication & dismissed exclusion, and verified badge counting.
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
from app.models.verification import SecurityVerification, VerificationStatus
from app.models.website import Website

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase3a_dashboard.sqlite3"))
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
def setup_phase3a_test_db():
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


def test_overview_requires_authentication():
    client = TestClient(app)
    res = client.get("/api/v1/dashboard/overview?days=30")
    assert res.status_code in (401, 403)


def test_overview_empty_tenant_returns_clean_null_score_and_zero_counts():
    client = TestClient(app)
    _, _, headers = _create_tenant(client, plan="free")

    res = client.get("/api/v1/dashboard/overview?days=7", headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["kpis"]["average_score"] is None
    assert body["kpis"]["scored_websites_count"] == 0
    assert body["kpis"]["registered_websites_count"] == 0
    assert body["kpis"]["monitored_websites_count"] == 0
    assert body["kpis"]["active_critical_issues_count"] == 0
    assert body["kpis"]["ssl_expiring_alerts_count"] == 0
    assert body["health"]["total_evaluated"] == 0
    assert body["trend_points"] == []
    assert body["websites"] == []
    assert body["recent_alerts"] == []


def test_overview_calculations_isolation_retention_and_entitlements():
    client = TestClient(app)
    user_free_id, org_free_id, headers_free = _create_tenant(client, plan="free")
    user_pro_id, org_pro_id, headers_pro = _create_tenant(client, plan="pro")

    now = datetime.now(timezone.utc)
    today_date = now.strftime("%Y-%m-%d")
    yesterday_ts = now - timedelta(days=1)
    yesterday_date = yesterday_ts.strftime("%Y-%m-%d")
    outside_free_retention_ts = now - timedelta(days=14)

    with TestSyncSessionLocal() as sync_db:
        # Org Free:
        # - site_a: scored 80 today (replaced older 40 today & older 50 yesterday), monitored=True, verified=True
        # - site_b: scored 60 yesterday, monitored=False
        # - site_c: unscored (no completed scan), MUST NOT be counted as 0 in average!
        site_a = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="Alpha App",
            domain="https://alpha.example.com",
            normalized_domain="alpha.example.com",
            monitoring_enabled=True,
        )
        site_b = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="Beta Blog",
            domain="https://beta.example.com",
            normalized_domain="beta.example.com",
            monitoring_enabled=False,
        )
        site_c = Website(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            name="Gamma Unscanned",
            domain="https://gamma.example.com",
            normalized_domain="gamma.example.com",
            monitoring_enabled=False,
        )
        sync_db.add_all([site_a, site_b, site_c])
        sync_db.flush()

        scan_a_old_window = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_a.id,
            requested_by_user_id=user_free_id,
            domain="https://alpha.example.com",
            normalized_domain="alpha.example.com",
            status="completed",
            score=45,
            risk_level="high",
            scan_type="manual",
            created_at=outside_free_retention_ts,
            completed_at=outside_free_retention_ts,
        )
        scan_a_yday = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_a.id,
            requested_by_user_id=user_free_id,
            domain="https://alpha.example.com",
            normalized_domain="alpha.example.com",
            status="completed",
            score=50,
            risk_level="high",
            scan_type="manual",
            created_at=yesterday_ts,
            completed_at=yesterday_ts,
        )
        scan_a_today_early = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_a.id,
            requested_by_user_id=user_free_id,
            domain="https://alpha.example.com",
            normalized_domain="alpha.example.com",
            status="completed",
            score=40,
            risk_level="critical",
            scan_type="manual",
            created_at=now - timedelta(hours=3),
            completed_at=now - timedelta(hours=3),
        )
        scan_a_today_latest = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_a.id,
            requested_by_user_id=user_free_id,
            domain="https://alpha.example.com",
            normalized_domain="alpha.example.com",
            status="completed",
            score=80,
            risk_level="low",
            scan_type="manual",
            created_at=now - timedelta(minutes=15),
            completed_at=now - timedelta(minutes=15),
        )
        scan_b_latest = Scan(
            id=uuid.uuid4(),
            organization_id=org_free_id,
            website_id=site_b.id,
            requested_by_user_id=user_free_id,
            domain="https://beta.example.com",
            normalized_domain="beta.example.com",
            status="completed",
            score=60,
            risk_level="medium",
            scan_type="manual",
            created_at=yesterday_ts,
            completed_at=yesterday_ts,
        )
        sync_db.add_all([scan_a_old_window, scan_a_yday, scan_a_today_early, scan_a_today_latest, scan_b_latest])
        sync_db.flush()

        site_a.last_scan_id = scan_a_today_latest.id
        site_b.last_scan_id = scan_b_latest.id

        # Verified badge for site_a
        sync_db.add(
            SecurityVerification(
                id=uuid.uuid4(),
                website_id=site_a.id,
                scan_id=scan_a_today_latest.id,
                status=VerificationStatus.VERIFIED.value,
                public_token=f"tok_{uuid.uuid4().hex}",
                score=80,
                risk_level="low",
                verified_at=now,
                expires_at=now + timedelta(days=30),
            )
        )

        # Old historical scan checks MUST NOT be counted in health or critical issues!
        sync_db.add(
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_a_today_early.id,
                check_type="headers",
                name="OLD_CRITICAL",
                title="Old Critical Resolved",
                summary="Old scan issue must not double count.",
                severity="critical",
                status="critical",
                score_impact=-20,
            )
        )

        # Latest scan checks on site_a: 5 actionable issues + 1 passing + 1 SSL expiry info check
        # On Free plan, ONLY top 3 actionable issues unlock; the 4th critical issue (impact=-1) MUST remain locked!
        sync_db.add_all(
            [
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a_today_latest.id,
                    check_type="ssl_expiration",
                    name="SSL_EXPIRY",
                    title="Certificate Expires in 9 Days",
                    summary="Renew SSL certificate.",
                    severity="critical",
                    status="critical",
                    score_impact=-20,
                    technical_details={"days_remaining": 9},
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a_today_latest.id,
                    check_type="headers",
                    name="CSP_MISSING",
                    title="Missing CSP Header",
                    summary="CSP missing.",
                    severity="high",
                    status="fail",
                    score_impact=-12,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a_today_latest.id,
                    check_type="headers",
                    name="HSTS_MISSING",
                    title="Missing HSTS",
                    summary="HSTS missing.",
                    severity="medium",
                    status="warning",
                    score_impact=-8,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a_today_latest.id,
                    check_type="cookies",
                    name="LOCKED_CRIT_4",
                    title="Fourth Critical Finding Redacted On Free",
                    summary="Locked finding must stay excluded on Free tier.",
                    severity="critical",
                    status="critical",
                    score_impact=-1,
                ),
                ScanCheck(
                    id=uuid.uuid4(),
                    scan_id=scan_a_today_latest.id,
                    check_type="dns",
                    name="SPF_PASS",
                    title="SPF Record Valid",
                    summary="Valid SPF.",
                    severity="info",
                    status="pass",
                    score_impact=0,
                ),
            ]
        )

        # Active alerts on Org Free:
        # 2 unread/read ssl_expiring on SAME site_a -> deduplicated count = 1
        # 1 dismissed ssl_expiring on site_b -> excluded!
        sync_db.add_all(
            [
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_a.id,
                    scan_id=scan_a_today_latest.id,
                    type="ssl_expiring",
                    severity="warning",
                    title="Alpha SSL Expiring (Unread)",
                    message="Expires in 9 days.",
                    status="unread",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_a.id,
                    scan_id=scan_a_today_early.id,
                    type="ssl_expiry",
                    severity="warning",
                    title="Alpha SSL Duplicate Alert (Read)",
                    message="Duplicate alert for same domain.",
                    status="read",
                ),
                Alert(
                    id=uuid.uuid4(),
                    organization_id=org_free_id,
                    website_id=site_b.id,
                    type="ssl_expiring",
                    severity="warning",
                    title="Dismissed SSL Alert",
                    message="Must be excluded from active counts and recent alerts.",
                    status="dismissed",
                ),
            ]
        )

        # Org Pro isolated website & critical findings + alert (must NEVER bleed into Org Free)
        site_pro = Website(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            name="Pro Isolated",
            domain="https://pro-secret.example.org",
            normalized_domain="pro-secret.example.org",
            monitoring_enabled=True,
        )
        sync_db.add(site_pro)
        sync_db.flush()

        scan_pro = Scan(
            id=uuid.uuid4(),
            organization_id=org_pro_id,
            website_id=site_pro.id,
            requested_by_user_id=user_pro_id,
            domain="https://pro-secret.example.org",
            normalized_domain="pro-secret.example.org",
            status="completed",
            score=95,
            risk_level="low",
            scan_type="manual",
            created_at=now - timedelta(days=20),
            completed_at=now - timedelta(days=20),
        )
        sync_db.add(scan_pro)
        sync_db.flush()
        site_pro.last_scan_id = scan_pro.id

        sync_db.add(
            ScanCheck(
                id=uuid.uuid4(),
                scan_id=scan_pro.id,
                check_type="headers",
                name="PRO_CRIT",
                title="Pro Critical Must Not Leak",
                summary="Pro tenant only.",
                severity="critical",
                status="critical",
                score_impact=-20,
            )
        )
        sync_db.add(
            Alert(
                id=uuid.uuid4(),
                organization_id=org_pro_id,
                website_id=site_pro.id,
                type="ssl_expiring",
                severity="critical",
                title="Pro Tenant Alert",
                message="Must not leak to Free tenant.",
                status="unread",
            )
        )

        sync_db.commit()

    # Verify Org Free overview when requesting days=30 -> retention capped to 7 days!
    res_free = client.get("/api/v1/dashboard/overview?days=30", headers=headers_free)
    assert res_free.status_code == 200
    body = res_free.json()

    assert body["plan"] == "free"
    assert body["retention_days"] == 7
    assert body["requested_days"] == 30
    assert body["effective_days"] == 7
    assert body["retention_restricted"] is True

    kpis = body["kpis"]
    # Average of site_a (80) and site_b (60) => 70 (site_c unscored NOT counted as 0!)
    assert kpis["average_score"] == 70
    assert kpis["scored_websites_count"] == 2
    assert kpis["score_status_label"] == "Moderate"
    assert kpis["registered_websites_count"] == 3
    assert kpis["monitored_websites_count"] == 1
    assert kpis["verified_websites_count"] == 1
    # Only 1 unlocked critical finding on site_a (LOCKED_CRIT_4 excluded cleanly!)
    assert kpis["active_critical_issues_count"] == 1
    assert kpis["locked_findings_hidden"] is True
    # Deduplicated ssl_expiring alert on site_a = 1 (dismissed excluded!)
    assert kpis["ssl_expiring_alerts_count"] == 1
    assert kpis["nearest_ssl_days_remaining"] == 9

    # Security Health: 1 secure (SPF_PASS), 2 warnings (CSP high, HSTS medium), 1 critical (SSL_EXPIRY)
    health = body["health"]
    assert health["secure"] == 1
    assert health["warnings"] == 2
    assert health["critical"] == 1
    assert health["locked_findings_excluded"] == 1

    # Trend points: outside 7d excluded; yesterday = avg(50, 60)=55; today = 80 (40 earlier same day deduplicated!)
    trend_by_date = {p["date"]: p for p in body["trend_points"]}
    assert len(trend_by_date) == 2
    assert trend_by_date[yesterday_date]["average_score"] == 55
    assert trend_by_date[yesterday_date]["website_count"] == 2
    assert trend_by_date[today_date]["average_score"] == 80
    assert trend_by_date[today_date]["website_count"] == 1

    # Recent alerts exclude dismissed & Pro alerts
    alert_titles = [a["title"] for a in body["recent_alerts"]]
    assert "Dismissed SSL Alert" not in alert_titles
    assert "Pro Tenant Alert" not in alert_titles
    assert len(alert_titles) == 2

    # Pro tenant sees ONLY its own 20-day-old scan (Pro retention 90d allows 30d window!)
    res_pro = client.get("/api/v1/dashboard/overview?days=30", headers=headers_pro)
    assert res_pro.status_code == 200
    pro_body = res_pro.json()
    assert pro_body["retention_restricted"] is False
    assert pro_body["kpis"]["average_score"] == 95
    assert pro_body["kpis"]["registered_websites_count"] == 1
    assert len(pro_body["trend_points"]) == 1
    assert pro_body["recent_alerts"][0]["title"] == "Pro Tenant Alert"
