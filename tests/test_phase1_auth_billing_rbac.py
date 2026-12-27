"""
SiteSecura — Phase 1 Regression Tests:
- Authentication Role Contract (/auth/me & /auth/sync separating subscription tier `role` from `membership_role`)
- Shared Billing Workspace-Member Authorization (all 4 roles across 6 operations)
- Onboarding Owner/Admin Protection (_require_billing_admin_role preserved)
- Tenant Isolation, Platform Admin & Missing Membership Boundaries
"""
import asyncio
import hmac
import hashlib
import json
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import MagicMock, AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

import apps.api.main as main_module
from apps.api.main import app as fastapi_app
import app.core.rate_limit as rate_limit_module
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.core.security import get_current_user_token
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, Subscription
from app.models.user import Organization, OrganizationMember, User


@pytest.fixture()
def isolated_env(monkeypatch, tmp_path: Path):
    db_file = tmp_path / f"phase1_rbac_{uuid.uuid4().hex[:8]}.sqlite3"
    async_url = f"sqlite+aiosqlite:///{db_file}"
    sync_url = f"sqlite:///{db_file}"

    async_engine = create_async_engine(
        async_url,
        echo=False,
        poolclass=NullPool,
        connect_args={"check_same_thread": False},
    )
    sync_engine = create_engine(
        sync_url,
        poolclass=NullPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(async_engine.sync_engine, "connect")
    def _fk_async(dbapi_connection, _):
        c = dbapi_connection.cursor()
        c.execute("PRAGMA foreign_keys=ON")
        c.close()

    @event.listens_for(sync_engine, "connect")
    def _fk_sync(dbapi_connection, _):
        c = dbapi_connection.cursor()
        c.execute("PRAGMA foreign_keys=ON")
        c.close()

    AsyncLocal = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)
    SyncLocal = sessionmaker(bind=sync_engine, expire_on_commit=False)

    async def _init():
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init())

    async def _override_get_db():
        async with AsyncLocal() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    def _override_get_sync_db():
        return SyncLocal()

    prev_overrides = dict(fastapi_app.dependency_overrides)
    fastapi_app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "async_engine", async_engine)
    monkeypatch.setattr(session_module, "AsyncSessionLocal", AsyncLocal)
    monkeypatch.setattr(session_module, "sync_engine", sync_engine)
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr("app.api.v1.billing.get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(main_module, "async_engine", async_engine)
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")

    class _DisposableTestRedis:
        def __init__(self) -> None:
            self._counts: dict[str, int] = {}
            self._expiries: dict[str, float] = {}

        async def incr(self, key: str) -> int:
            now = time.time()
            exp = self._expiries.get(key)
            if exp is not None and now >= exp:
                self._counts.pop(key, None)
                self._expiries.pop(key, None)
            val = self._counts.get(key, 0) + 1
            self._counts[key] = val
            return val

        async def expire(self, key: str, seconds: int) -> bool:
            self._expiries[key] = time.time() + max(0, int(seconds))
            return True

        async def ttl(self, key: str) -> int:
            exp = self._expiries.get(key)
            if exp is None:
                return -1
            return max(0, int(exp - time.time()))

    disposable_redis = _DisposableTestRedis()

    async def _get_disposable_redis():
        return disposable_redis

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _get_disposable_redis)
    rate_limit_module._memory_rate_limits.clear()

    with patch("app.api.v1.auth._dispatch_welcome_email_after_commit", return_value=None) if False else contextmanager(lambda: (yield))():
        with patch("app.services.auth_service._dispatch_welcome_email_after_commit", return_value=None):
            with TestClient(fastapi_app) as client:
                yield client, SyncLocal

    fastapi_app.dependency_overrides = prev_overrides
    asyncio.run(async_engine.dispose())
    sync_engine.dispose()


def _seed_org_and_users(SyncLocal):
    db = SyncLocal()
    org_a = Organization(id=uuid.uuid4(), name="Alpha Security", type="agency")
    org_b = Organization(id=uuid.uuid4(), name="Beta Corp", type="personal")
    db.add_all([org_a, org_b])
    db.flush()

    users = {}
    members = {}
    for idx, (m_role, plan_tier) in enumerate(
        [("owner", "pro"), ("admin", "free"), ("member", "basic"), ("viewer", "agency")]
    ):
        uid = uuid.uuid4()
        u = User(
            id=uid,
            firebase_uid=f"fb_{m_role}_{idx}",
            email=f"{m_role}@alpha.test",
            name=f"{m_role.title()} User",
            role=plan_tier,
            organization_id=org_a.id,
            is_active=True,
        )
        m = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=org_a.id,
            user_id=uid,
            role=m_role,
        )
        users[m_role] = u
        members[m_role] = m
        db.add_all([u, m])

    org_a.owner_id = users["owner"].id

    # Platform admin with valid owner membership in Org A
    padmin_id = uuid.uuid4()
    padmin = User(
        id=padmin_id,
        firebase_uid="fb_platform_admin",
        email="padmin@sitesecura.test",
        name="Platform Admin",
        role="admin",
        organization_id=org_a.id,
        is_active=True,
    )
    padmin_mem = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        user_id=padmin_id,
        role="owner",
    )
    users["platform_admin"] = padmin
    members["platform_admin"] = padmin_mem
    db.add_all([padmin, padmin_mem])

    # Foreign Org B owner
    foreign_id = uuid.uuid4()
    foreign_u = User(
        id=foreign_id,
        firebase_uid="fb_foreign_owner",
        email="owner@beta.test",
        name="Beta Owner",
        role="pro",
        organization_id=org_b.id,
        is_active=True,
    )
    org_b.owner_id = foreign_id
    foreign_m = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org_b.id,
        user_id=foreign_id,
        role="owner",
    )
    users["foreign_owner"] = foreign_u
    members["foreign_owner"] = foreign_m
    db.add_all([foreign_u, foreign_m])
    db.flush()

    # Active Razorpay subscription + payment transaction on Org A and Org B
    sub_a = Subscription(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        provider="razorpay",
        currency="inr",
        amount_cents=399900,
        billing_interval="month",
        plan="pro",
        status="active",
        razorpay_subscription_id="sub_rzp_alpha_1",
        provider_subscription_id="sub_rzp_alpha_1",
        current_period_end=datetime.now(timezone.utc) + timedelta(days=20),
    )
    tx_a = PaymentTransaction(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        provider="razorpay",
        provider_payment_id="pay_alpha_1",
        provider_subscription_id="sub_rzp_alpha_1",
        amount=399900,
        currency="inr",
        status="paid",
        plan="pro",
        billing_interval="month",
    )
    tx_b = PaymentTransaction(
        id=uuid.uuid4(),
        organization_id=org_b.id,
        provider="razorpay",
        provider_payment_id="pay_beta_secret",
        provider_subscription_id="sub_rzp_beta_1",
        amount=79900,
        currency="inr",
        status="paid",
        plan="basic",
        billing_interval="month",
    )
    audit_a = AuditLog(
        id=uuid.uuid4(),
        organization_id=org_a.id,
        user_id=users["owner"].id,
        action="CHECKOUT_INITIATED",
        entity_type="ONBOARDING",
        entity_id="sub_mock_alpha_1",
        metadata_json={"plan": "pro", "interval": "month", "provider": "razorpay"},
    )
    audit_b = AuditLog(
        id=uuid.uuid4(),
        organization_id=org_b.id,
        user_id=foreign_id,
        action="CHECKOUT_INITIATED",
        entity_type="ONBOARDING",
        entity_id="sub_mock_beta_secret",
        metadata_json={"plan": "basic", "interval": "month", "provider": "razorpay"},
    )
    db.add_all([sub_a, tx_a, tx_b, audit_a, audit_b])
    db.commit()
    db.close()
    return org_a, org_b, users, members


@pytest.mark.parametrize("expected_role,tier_role", [
    ("owner", "pro"),
    ("admin", "free"),
    ("member", "basic"),
    ("viewer", "agency"),
])
def test_auth_me_and_sync_return_authoritative_membership_role_and_preserve_tier(
    isolated_env, expected_role, tier_role
):
    client, SyncLocal = isolated_env
    org_a, _, users, _ = _seed_org_and_users(SyncLocal)
    u = users[expected_role]

    fastapi_app.dependency_overrides[get_current_user_token] = lambda: {
        "uid": u.firebase_uid,
        "email": u.email,
        "name": u.name,
        "email_verified": True,
        "role": "owner",  # Attempted claim override must not change server membership_role
    }

    me_res = client.get(
        "/api/v1/auth/me",
        headers={"X-Membership-Role": "owner"},  # Client header ignored
    )
    sync_res = client.post("/api/v1/auth/sync")

    assert me_res.status_code == 200
    assert sync_res.status_code == 200

    for payload in (me_res.json(), sync_res.json()):
        assert payload["user"]["role"] == tier_role
        assert payload["user"]["membership_role"] == expected_role
        assert payload["membership_role"] == expected_role
        assert payload["plan"] == "pro"  # Active org subscription plan
        assert payload["organization"]["id"] == str(org_a.id)


def test_auth_missing_membership_returns_none_even_for_platform_admin(isolated_env):
    client, SyncLocal = isolated_env
    db = SyncLocal()
    org = Organization(id=uuid.uuid4(), name="Orphan Org", type="personal")
    db.add(org)
    padmin = User(
        id=uuid.uuid4(),
        firebase_uid="fb_padmin_no_mem",
        email="padmin.nomem@sitesecura.test",
        name="Platform Admin No Mem",
        role="admin",
        organization_id=org.id,
        is_active=True,
    )
    org.owner_id = padmin.id
    db.add(padmin)
    db.commit()
    db.close()

    fastapi_app.dependency_overrides[get_current_user_token] = lambda: {
        "uid": padmin.firebase_uid,
        "email": padmin.email,
        "email_verified": True,
    }

    me_res = client.get("/api/v1/auth/me")
    sync_res = client.post("/api/v1/auth/sync")

    assert me_res.status_code == 200
    assert sync_res.status_code == 200
    for payload in (me_res.json(), sync_res.json()):
        assert payload["user"]["role"] == "admin"
        assert payload["user"]["membership_role"] is None
        assert payload["membership_role"] is None


@pytest.mark.parametrize("role", ["owner", "admin", "member", "viewer", "platform_admin"])
def test_all_six_shared_billing_operations_allow_all_workspace_roles(
    isolated_env, monkeypatch, role
):
    client, SyncLocal = isolated_env
    org_a, _, users, members = _seed_org_and_users(SyncLocal)
    u = users[role]
    m = members[role]

    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
        user=u,
        organization=org_a,
        membership=m,
        plan="pro",
        role=m.role,
    )

    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_phase1")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "rzp_secret_phase1")

    # 1. Session status
    r_status = client.get("/api/v1/billing/session-status?session_id=sub_mock_alpha_1")
    assert r_status.status_code == 200, r_status.text
    assert r_status.json()["plan"] == "pro"

    # 2. Checkout / change plan (server-trusted INR Razorpay mock)
    mock_rzp_client = MagicMock()
    mock_rzp_client.subscription.create.return_value = {
        "id": f"sub_rzp_new_{role}",
        "short_url": "https://rzp.io/i/mock",
    }
    from app.services.payment_providers import get_payment_provider
    rzp = get_payment_provider("razorpay")
    with patch.object(rzp, "_client", mock_rzp_client):
        r_chk = client.post(
            "/api/v1/billing/checkout",
            json={"plan": "agency", "interval": "month", "currency": "inr"},
        )
    assert r_chk.status_code == 200, r_chk.text
    assert r_chk.json()["provider"] == "razorpay"
    assert r_chk.json()["amount"] == 799900

    # 3. Verify payment using subscription_id created in step 2 (valid signature accepted; invalid signature still 400!)
    pay_id = f"pay_rzp_verified_{role}"
    sub_id = r_chk.json()["subscription_id"]
    valid_sig = hmac.new(
        b"rzp_secret_phase1",
        f"{pay_id}|{sub_id}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    r_bad_sig = client.post(
        "/api/v1/billing/verify-payment",
        json={
            "razorpay_payment_id": pay_id,
            "razorpay_subscription_id": sub_id,
            "razorpay_signature": "bad_sig",
        },
    )
    assert r_bad_sig.status_code == 400

    r_good_sig = client.post(
        "/api/v1/billing/verify-payment",
        json={
            "razorpay_payment_id": pay_id,
            "razorpay_subscription_id": sub_id,
            "razorpay_signature": valid_sig,
        },
    )
    assert r_good_sig.status_code == 200, r_good_sig.text
    assert r_good_sig.json()["is_active"] is True

    # 4. Customer portal
    r_portal = client.post("/api/v1/billing/portal")
    assert r_portal.status_code == 200, r_portal.text
    assert "portal_url" in r_portal.json()

    # 5. Payment history & /transactions (tenant-scoped to Alpha only)
    for hist_path in ("/api/v1/billing/history", "/api/v1/billing/transactions"):
        r_hist = client.get(hist_path)
        assert r_hist.status_code == 200, r_hist.text
        pay_ids = {item["provider_payment_id"] for item in r_hist.json()["items"]}
        assert "pay_alpha_1" in pay_ids
        assert "pay_beta_secret" not in pay_ids

    # 6. Cancel subscription (idempotent)
    mock_rzp_client.subscription.cancel.return_value = {"id": "sub_rzp_alpha_1", "status": "active"}
    with patch.object(rzp, "_client", mock_rzp_client):
        r_cancel1 = client.post("/api/v1/billing/cancel", json={"cancel_at_period_end": True})
        r_cancel2 = client.post("/api/v1/billing/cancel", json={"cancel_at_period_end": True})
    assert r_cancel1.status_code == 200, r_cancel1.text
    assert r_cancel1.json()["status"] == "pending_cancellation"
    assert r_cancel2.status_code == 200


def test_billing_workspace_guard_rejects_unauthenticated_invalid_and_foreign_tenants(
    isolated_env, monkeypatch
):
    client, SyncLocal = isolated_env
    org_a, org_b, users, members = _seed_org_and_users(SyncLocal)

    # Unauthenticated -> 401 across all shared endpoints
    assert client.get("/api/v1/billing/session-status?session_id=sub_mock_alpha_1").status_code == 401
    assert client.post("/api/v1/billing/checkout", json={"plan": "pro", "currency": "inr"}).status_code == 401
    assert client.post("/api/v1/billing/verify-payment", json={"razorpay_payment_id": "p", "razorpay_subscription_id": "s", "razorpay_signature": "x"}).status_code == 401
    assert client.post("/api/v1/billing/cancel", json={}).status_code == 401
    assert client.post("/api/v1/billing/portal").status_code == 401
    assert client.get("/api/v1/billing/history").status_code == 401
    assert client.get("/api/v1/billing/transactions").status_code == 401

    # Missing membership + user.role=="admin" -> 403 (does not rely on user.role=="admin" alone)
    padmin = users["platform_admin"]
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
        user=padmin,
        organization=org_a,
        membership=None,
        plan="pro",
        role="",
    )
    assert client.get("/api/v1/billing/history").status_code == 403
    assert client.post("/api/v1/billing/checkout", json={"plan": "pro", "currency": "inr"}).status_code == 403
    assert client.post("/api/v1/billing/cancel", json={}).status_code == 403
    assert client.post("/api/v1/billing/portal").status_code == 403

    # Foreign org membership attached to Org A context -> 403
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
        user=users["foreign_owner"],
        organization=org_a,
        membership=members["foreign_owner"],
        plan="pro",
        role="owner",
    )
    assert client.get("/api/v1/billing/history").status_code == 403

    # Foreign org cannot inspect Org A session or history
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
        user=users["foreign_owner"],
        organization=org_b,
        membership=members["foreign_owner"],
        plan="pro",
        role="owner",
    )
    assert client.get("/api/v1/billing/session-status?session_id=sub_mock_alpha_1").status_code == 404
    r_b_hist = client.get("/api/v1/billing/history")
    assert r_b_hist.status_code == 200
    assert all(item["provider_payment_id"] != "pay_alpha_1" for item in r_b_hist.json()["items"])
    assert client.post("/api/v1/billing/cancel", json={}).status_code == 400


def test_onboarding_endpoints_remain_strictly_owner_admin_only(isolated_env, monkeypatch):
    client, SyncLocal = isolated_env
    org_a, org_b, users, members = _seed_org_and_users(SyncLocal)

    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_onboard")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "rzp_sec_onboard")

    from app.services.payment_providers import get_payment_provider
    rzp = get_payment_provider("razorpay")
    mock_rzp_client = MagicMock()
    mock_rzp_client.subscription.create.return_value = {"id": "sub_rzp_onb_1", "short_url": "https://rzp.io/i/onb"}

    for allowed_role in ("owner", "admin"):
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda r=allowed_role: AuthContext(
            user=users[r],
            organization=org_a,
            membership=members[r],
            plan="pro",
            role=members[r].role,
        )
        with patch.object(rzp, "_client", mock_rzp_client):
            r_onb = client.post(
                "/api/v1/onboarding/checkout",
                json={"plan": "agency", "interval": "month", "currency": "inr"},
            )
        assert r_onb.status_code == 200, r_onb.text
        r_can = client.post("/api/v1/onboarding/cancel-checkout?session_id=sub_mock_alpha_1")
        assert r_can.status_code == 200, r_can.text

    for blocked_role in ("member", "viewer"):
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda r=blocked_role: AuthContext(
            user=users[r],
            organization=org_a,
            membership=members[r],
            plan="pro",
            role=members[r].role,
        )
        assert client.post(
            "/api/v1/onboarding/checkout",
            json={"plan": "pro", "interval": "month", "currency": "inr"},
        ).status_code == 403
        assert client.post("/api/v1/onboarding/cancel-checkout?session_id=sub_mock_alpha_1").status_code == 403
        assert client.post("/api/v1/onboarding/cancel-checkout").status_code == 403

    # Owner of Org B cannot cancel Org A onboarding session
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
        user=users["foreign_owner"],
        organization=org_b,
        membership=members["foreign_owner"],
        plan="pro",
        role="owner",
    )
    assert client.post("/api/v1/onboarding/cancel-checkout?session_id=sub_mock_alpha_1").status_code == 404


def test_secondary_viewer_rbac_and_staging_webhook_safety(isolated_env, monkeypatch):
    from app.models.scan import Scan, ScanCheck
    from app.models.website import Website
    from app.services.billing_service import process_stripe_webhook_event

    SyncSession = isolated_env[1]
    client = isolated_env[0]

    org_id = uuid.uuid4()
    viewer_id = uuid.uuid4()
    site_id = uuid.uuid4()
    scan_id = uuid.uuid4()
    chk_id = uuid.uuid4()

    with SyncSession() as db:
        viewer_u = User(
            id=viewer_id,
            firebase_uid=f"fb_view_{viewer_id.hex[:8]}",
            email="secviewer@example.com",
            name="Sec Viewer",
            role="agency",
        )
        org = Organization(id=org_id, name="Sec RBAC Org", owner_id=viewer_id)
        mem = OrganizationMember(id=uuid.uuid4(), organization_id=org_id, user_id=viewer_id, role="viewer")
        sub = Subscription(id=uuid.uuid4(), organization_id=org_id, plan="agency", status="active", provider="dodo")
        site = Website(
            id=site_id,
            organization_id=org_id,
            name="Viewer Test Site",
            domain="https://viewer-guard.example.com",
            normalized_domain="viewer-guard.example.com",
        )
        scan = Scan(
            id=scan_id,
            website_id=site_id,
            organization_id=org_id,
            domain="https://viewer-guard.example.com",
            normalized_domain="viewer-guard.example.com",
            status="completed",
            score=88,
            risk_level="Low Risk",
        )
        chk = ScanCheck(
            id=chk_id,
            scan_id=scan_id,
            check_type="csp",
            name="Content-Security-Policy",
            status="fail",
            severity="high",
            score_impact=-8,
            title="Missing CSP",
            summary="Missing CSP header.",
        )
        db.add_all([viewer_u, org, mem, sub, site, scan, chk])
        db.commit()

        viewer_ctx = AuthContext(user=viewer_u, organization=org, membership=mem, plan="agency", role="viewer")

    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: viewer_ctx

    # 1. Badges verify/revoke blocked for viewer
    assert client.post(f"/api/v1/websites/{site_id}/badge/verify").status_code == 403
    assert client.delete(f"/api/v1/websites/{site_id}/badge").status_code == 403

    # 2. Bulk CSV website import blocked for viewer
    res_bulk = client.post(
        "/api/v1/websites/bulk-import",
        files={"file": ("domains.csv", b"domain,name\nexample.org,Example Org\n", "text/csv")},
    )
    assert res_bulk.status_code == 403

    # 3. Mutating AI generation endpoints blocked for viewer
    monkeypatch.setattr(settings, "AI_ENABLED", True)
    assert client.post("/api/v1/ai/explain-finding", json={"scan_id": str(scan_id), "check_id": str(chk_id)}).status_code == 403
    assert client.post("/api/v1/ai/fix-guide", json={"scan_id": str(scan_id), "check_id": str(chk_id)}).status_code == 403
    assert client.post("/api/v1/ai/security-summary", json={"scan_id": str(scan_id)}).status_code == 403
    assert client.post("/api/v1/ai/security-plan", json={"scan_id": str(scan_id)}).status_code == 403
    assert client.post("/api/v1/ai/chat", json={"scan_id": str(scan_id), "message": "Help"}).status_code == 403

    # 4. Staging must reject unverified Stripe webhooks when secret is unconfigured
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "")
    with SyncSession() as db:
        with pytest.raises(ValueError, match="unconfigured in staging/production"):
            process_stripe_webhook_event(b'{"id": "evt_forged", "type": "invoice.paid"}', "", db)
