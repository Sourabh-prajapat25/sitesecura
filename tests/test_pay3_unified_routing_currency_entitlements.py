"""
SiteSecura PAY-3 — Unified Payment Routing, Stripe Legacy Cleanup,
Free-Plan Alignment, Subscription Currency Immutability,
White-Label PDF Downgrade Scrubbing, and Priority Scanning Queue Tests.
Runs in isolated SQLite + AsyncMock/mocked gateways with zero live network calls.
"""
import asyncio
import os
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app as fastapi_app
from app.core.authorization import AuthContext, get_current_auth_context, get_optional_auth_context
from app.core.config import Settings, settings
from app.core.permissions import can_use_priority_scanning, can_use_white_label
from app.core.pricing import normalize_currency
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db
import app.models  # noqa: F401
from app.models.alert import AuditLog
from app.models.billing import Subscription
from app.models.scan import Report, Scan
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Website
from app.services.admin_service import override_organization_plan
from app.services.auth_service import get_or_create_user
from app.services.billing_service import (
    cancel_subscription_service,
    create_checkout_session,
    create_customer_portal_session,
)
from app.services.entitlement_service import (
    SCAN_PRIORITY_FREE,
    SCAN_PRIORITY_HIGH,
    SCAN_PRIORITY_STANDARD,
    dispatch_scan_task,
    resolve_pdf_white_label_branding,
    resolve_scan_task_priority,
)
from app.services.onboarding_service import activate_free_plan
from app.services.payment_providers import (
    DodoPaymentProvider,
    RazorpayPaymentProvider,
    get_payment_provider,
    get_stripe_provider,
    resolve_payment_provider,
    resolve_provider_for_currency,
)
from app.services.pdf_service import generate_pdf_report
from app.schemas.shared import CreateCheckoutRequest, SubscriptionResponse


def _run(coro):
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@contextmanager
def _client_no_lifespan():
    """Creates a TestClient without entering FastAPI PG startup lifespan on stopped local PG."""
    yield TestClient(fastapi_app)


@pytest.fixture()
def async_sqlite_env(tmp_path):
    """Provides isolated async + sync SQLite sessions backed by the same DB file."""
    db_path = tmp_path / "pay3_test.sqlite3"
    sync_engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )
    Base.metadata.create_all(bind=sync_engine)
    SyncSessionLocal = sessionmaker(
        bind=sync_engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    async_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )
    AsyncSessionLocal = sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield SyncSessionLocal, AsyncSessionLocal
    finally:
        _run(async_engine.dispose())
        Base.metadata.drop_all(bind=sync_engine)
        sync_engine.dispose()


class _DisposableTestRedis:
    """Isolated per-test async Redis double for check_rate_limit without touching shared Redis."""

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


@pytest.fixture()
def clear_rate_limits(monkeypatch):
    disposable_redis = _DisposableTestRedis()

    async def _get_disposable_redis():
        return disposable_redis

    monkeypatch.setattr("app.core.rate_limit.get_redis_client", _get_disposable_redis)
    _memory_rate_limits.clear()
    yield
    _memory_rate_limits.clear()


def _make_org_user_sub(
    sync_db,
    *,
    plan: str = "free",
    status: str = "active",
    provider: str = "none",
    currency: str = "inr",
    amount_cents: int = 0,
    provider_sub_id: str | None = None,
    provider_cust_id: str | None = None,
    rzp_sub_id: str | None = None,
    stripe_sub_id: str | None = None,
    stripe_cust_id: str | None = None,
    user_role: str = "member",
    org_role: str = "owner",
    brand_name: str | None = None,
    footer_text: str | None = None,
    primary_color: str | None = None,
    logo_url: str | None = None,
):
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    org = Organization(
        id=org_id,
        name="PAY3 Org",
        brand_name=brand_name,
        footer_text=footer_text,
        primary_color=primary_color,
        logo_url=logo_url,
    )
    user = User(
        id=user_id,
        firebase_uid=f"fb_{user_id.hex[:16]}",
        organization_id=org_id,
        email=f"user-{user_id.hex[:8]}@sitesecura-test.com",
        name="PAY3 Tester",
        role=user_role,
    )
    member = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org_id,
        user_id=user_id,
        role=org_role,
    )
    sub = Subscription(
        id=uuid.uuid4(),
        organization_id=org_id,
        plan=plan,
        status=status,
        provider=provider,
        currency=currency,
        amount_cents=amount_cents,
        billing_interval="month",
        provider_subscription_id=provider_sub_id,
        provider_customer_id=provider_cust_id,
        razorpay_subscription_id=rzp_sub_id,
        stripe_subscription_id=stripe_sub_id,
        stripe_customer_id=stripe_cust_id,
    )
    sync_db.add_all([org, user, member, sub])
    sync_db.commit()
    return org, user, sub


# =========================================================================
# 1. Authoritative Currency-to-Provider Routing & No-Fallback Policy
# =========================================================================

def test_authoritative_currency_to_provider_mapping_and_invalid_currency_rejection(monkeypatch):
    assert resolve_provider_for_currency("inr") == "razorpay"
    assert resolve_provider_for_currency("INR") == "razorpay"
    assert resolve_provider_for_currency("usd") == "dodo"
    assert resolve_provider_for_currency(" USD ") == "dodo"

    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_key_pay3")
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    assert isinstance(resolve_payment_provider("inr"), RazorpayPaymentProvider)
    assert isinstance(resolve_payment_provider("usd"), DodoPaymentProvider)

    with pytest.raises(HTTPException) as bad_curr:
        resolve_provider_for_currency("eur")
    assert bad_curr.value.status_code == 400
    assert bad_curr.value.detail["error"]["code"] == "UNSUPPORTED_CURRENCY"

    with pytest.raises(HTTPException) as mismatch:
        resolve_payment_provider("inr", provider_name="dodo")
    assert mismatch.value.status_code == 400
    assert mismatch.value.detail["error"]["code"] == "CURRENCY_PROVIDER_MISMATCH"

    with pytest.raises(HTTPException) as stripe_req:
        resolve_payment_provider("usd", provider_name="stripe")
    assert stripe_req.value.status_code == 400
    assert stripe_req.value.detail["error"]["code"] == "LEGACY_PROVIDER_UNSUPPORTED"


def test_checkout_schema_rejects_stripe_and_mismatched_provider():
    with pytest.raises(ValueError, match="Legacy provider 'stripe'"):
        CreateCheckoutRequest(plan="basic", interval="month", currency="usd", provider="stripe")

    with pytest.raises(ValueError, match="must use provider 'razorpay'"):
        CreateCheckoutRequest(plan="basic", interval="month", currency="inr", provider="dodo")

    with pytest.raises(ValueError, match="must use provider 'dodo'"):
        CreateCheckoutRequest(plan="basic", interval="month", currency="usd", provider="razorpay")

    # Omitting currency defaults cleanly to INR
    req = CreateCheckoutRequest(plan="basic", interval="month")
    assert req.currency == "inr"


def test_disabled_or_unconfigured_provider_fails_closed_with_no_gateway_fallback(monkeypatch):
    org = Organization(id=uuid.uuid4(), name="NoFallback Org")
    user = User(id=uuid.uuid4(), email="nf@test.com", name="Tester", role="member")

    # Even if Razorpay + Stripe are enabled, USD checkout with ENABLE_DODO=False must 503 (never fallback to Stripe/Razorpay)
    monkeypatch.setattr(settings, "ENABLE_DODO", False)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)
    with pytest.raises(HTTPException) as exc_dodo_off:
        create_checkout_session(org, user, "pro", "month", currency="usd")
    assert exc_dodo_off.value.status_code == 503
    assert exc_dodo_off.value.detail["error"]["code"] == "DODO_DISABLED"

    # INR checkout with ENABLE_RAZORPAY=False must 503 (never fallback to Dodo or Stripe)
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", False)
    with pytest.raises(HTTPException) as exc_rzp_off:
        create_checkout_session(org, user, "basic", "month", currency="inr")
    assert exc_rzp_off.value.status_code == 503
    assert exc_rzp_off.value.detail["error"]["code"] == "RAZORPAY_DISABLED"

    # Production unconfigured Dodo credentials must 503 (no fallback)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_API_KEY", None)
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "live_mode")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_live_pro_m")
    with pytest.raises(HTTPException) as exc_prod_cfg:
        create_checkout_session(org, user, "pro", "month", currency="usd")
    assert exc_prod_cfg.value.status_code == 503

    monkeypatch.setattr(settings, "ENVIRONMENT", "development")


def test_explicit_stripe_checkout_blocked_even_if_enable_stripe_true(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)
    org = Organization(id=uuid.uuid4(), name="NoStripe Org")
    user = User(id=uuid.uuid4(), email="nostripe@test.com", name="Tester", role="member")

    with pytest.raises(HTTPException) as exc:
        create_checkout_session(org, user, "basic", "month", currency="usd", provider="stripe")
    assert exc.value.status_code == 400
    assert exc.value.detail["error"]["code"] == "LEGACY_PROVIDER_UNSUPPORTED"


# =========================================================================
# 2. Stripe Legacy Flags, Free Defaults & Historical Stripe Compatibility
# =========================================================================

def test_default_settings_disable_stripe_and_dodo_explicitly():
    fresh = Settings(_env_file=None)
    assert fresh.ENABLE_STRIPE is False
    assert fresh.ENABLE_DODO is False
    sub_resp = SubscriptionResponse(
        plan="free",
        status="active",
        max_websites=1,
        max_scans_per_month=10,
    )
    assert sub_resp.provider == "none"
    assert sub_resp.currency == "inr"


def test_new_user_and_free_activation_align_with_inr_none_defaults(async_sqlite_env):
    SyncSessionLocal, AsyncSessionLocal = async_sqlite_env

    async def _exercise():
        async with AsyncSessionLocal() as adb:
            user, org = await get_or_create_user(
                adb,
                {
                    "uid": f"fb_new_{uuid.uuid4().hex[:10]}",
                    "email": "newfree@sitesecura-test.com",
                    "name": "Free Owner",
                    "email_verified": True,
                },
            )
            sub_res = await adb.execute(select(Subscription).where(Subscription.organization_id == org.id))
            sub = sub_res.scalar_one()
            assert sub.plan == "free"
            assert sub.provider == "none"
            assert sub.currency == "inr"
            assert sub.amount_cents == 0
            assert sub.stripe_customer_id is None
            assert sub.provider_customer_id is None

            # Calling activate_free_plan keeps Free defaults consistent
            act_res = await activate_free_plan(adb, org, user)
            assert act_res["plan"] == "free"
            sub2_res = await adb.execute(select(Subscription).where(Subscription.organization_id == org.id))
            sub2 = sub2_res.scalar_one()
            assert sub2.provider == "none"
            assert sub2.currency == "inr"
            assert sub2.amount_cents == 0
            assert sub2.stripe_customer_id is None

            # Admin manual plan override for an org without prior subscription aligns Free/INR defaults cleanly
            bare_org = Organization(id=uuid.uuid4(), name="Bare Admin Override Org")
            admin_actor = User(
                id=uuid.uuid4(),
                firebase_uid=f"fb_admin_{uuid.uuid4().hex[:12]}",
                email="admin@sitesecura-test.com",
                name="Admin",
                role="admin",
                organization_id=org.id,
            )
            adb.add_all([bare_org, admin_actor])
            await adb.commit()
            updated_sub = await override_organization_plan(
                adb, admin_actor, bare_org.id, "free", reason="PAY-3 test"
            )
            assert updated_sub.plan == "free"
            assert updated_sub.provider == "none"
            assert updated_sub.currency == "inr"
            assert updated_sub.stripe_customer_id is None

    _run(_exercise())


def test_historical_stripe_subscription_remains_readable_and_cancellable_when_enable_stripe_false(
    async_sqlite_env, monkeypatch, clear_rate_limits
):
    SyncSessionLocal, AsyncSessionLocal = async_sqlite_env
    monkeypatch.setattr(settings, "ENABLE_STRIPE", False)

    with SyncSessionLocal() as sdb:
        org, user, sub = _make_org_user_sub(
            sdb,
            plan="pro",
            status="active",
            provider="stripe",
            currency="usd",
            amount_cents=2900,
            provider_sub_id="sub_legacy_stripe_123",
            provider_cust_id="cus_legacy_stripe_123",
            stripe_sub_id="sub_legacy_stripe_123",
            stripe_cust_id="cus_legacy_stripe_123",
        )

    async def _override_db():
        async with AsyncSessionLocal() as adb:
            yield adb

    async def _override_auth():
        return AuthContext(user=user, organization=org, membership=None, plan="pro", role="owner")

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_auth_context] = _override_auth
    try:
        with _client_no_lifespan() as client:
            # GET /api/v1/billing preserves historical Stripe metadata rather than masking it as Free/INR
            res = client.get("/api/v1/billing")
            assert res.status_code == 200
            data = res.json()
            assert data["plan"] == "pro"
            assert data["provider"] == "stripe"
            assert data["currency"] == "usd"
            assert data["stripe_subscription_id"] == "sub_legacy_stripe_123"
            assert data["provider_subscription_id"] == "sub_legacy_stripe_123"

            # Cancel still routes cleanly to legacy Stripe adapter without calling real Stripe API
            with patch("app.services.payment_providers.stripe_provider.stripe.Subscription.modify") as mock_mod:
                mock_mod.return_value = SimpleNamespace(status="active")
                monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_mock_legacy")
                cancel_res = client.post("/api/v1/billing/cancel")
                assert cancel_res.status_code == 200
                body = cancel_res.json()
                assert body["cancel_at_period_end"] is True
                mock_mod.assert_called_once()
    finally:
        fastapi_app.dependency_overrides.clear()

    # Legacy get_stripe_provider helper resolves explicitly for historical operations
    assert get_stripe_provider().__class__.__name__ == "StripePaymentProvider"
    with pytest.raises(HTTPException):
        get_payment_provider("stripe")


def test_billing_status_normalizes_legacy_free_stripe_row_and_exposes_plans_catalog(
    async_sqlite_env, monkeypatch, clear_rate_limits
):
    SyncSessionLocal, AsyncSessionLocal = async_sqlite_env
    # Simulate a legacy pre-PAY-3 Free row still marked provider='stripe', currency='usd'
    with SyncSessionLocal() as sdb:
        org, user, sub = _make_org_user_sub(
            sdb,
            plan="free",
            status="active",
            provider="stripe",
            currency="usd",
            amount_cents=0,
            stripe_cust_id="cus_mock_legacy_free",
        )

    async def _override_db():
        async with AsyncSessionLocal() as adb:
            yield adb

    async def _override_auth():
        return AuthContext(user=user, organization=org, membership=None, plan="free", role="owner")

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_auth_context] = _override_auth
    try:
        with _client_no_lifespan() as client:
            status_res = client.get("/api/v1/billing")
            assert status_res.status_code == 200
            status_data = status_res.json()
            assert status_data["plan"] == "free"
            assert status_data["provider"] == "none"
            assert status_data["currency"] == "inr"
            assert status_data["amount_cents"] == 0

            # Portal requested on Free/none org fails cleanly with 400 NO_ACTIVE_SUBSCRIPTION
            portal_res = client.post("/api/v1/billing/portal")
            assert portal_res.status_code == 400
            assert portal_res.json()["detail"]["error"]["code"] == "NO_ACTIVE_SUBSCRIPTION"

            # Plans endpoint INR & USD
            inr_plans = client.get("/api/v1/billing/plans?currency=inr")
            assert inr_plans.status_code == 200
            assert inr_plans.json()["provider"] == "razorpay"
            assert [p["provider"] for p in inr_plans.json()["plans"]] == [
                "none",
                "razorpay",
                "razorpay",
                "razorpay",
            ]

            usd_plans = client.get("/api/v1/billing/plans?currency=usd")
            assert usd_plans.status_code == 200
            assert usd_plans.json()["provider"] == "dodo"
            assert [p["provider"] for p in usd_plans.json()["plans"]] == [
                "none",
                "dodo",
                "dodo",
                "dodo",
            ]

            bad_plans = client.get("/api/v1/billing/plans?currency=gbp")
            assert bad_plans.status_code == 400
            assert bad_plans.json()["detail"]["error"]["code"] == "UNSUPPORTED_CURRENCY"
    finally:
        fastapi_app.dependency_overrides.clear()


# =========================================================================
# 3. HTTP Checkout Routing, Currency Immutability & Cross-Provider Safety
# =========================================================================

def test_http_checkout_rejects_cross_currency_switch_and_allows_free_and_same_currency_upgrades(
    async_sqlite_env, monkeypatch, clear_rate_limits
):
    SyncSessionLocal, AsyncSessionLocal = async_sqlite_env
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_placeholder")
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_key_pay3")
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_test_pro_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_MONTHLY", "pdt_test_ag_m")
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

    fake_dodo_client = MagicMock()
    fake_dodo_client.checkout_sessions.create.side_effect = lambda **kw: SimpleNamespace(
        session_id=f"dodo_cs_test_{uuid.uuid4().hex[:8]}",
        checkout_url="https://test.checkout.dodopayments.com/session/pay3_mock",
    )
    monkeypatch.setattr(DodoPaymentProvider, "_get_client", lambda self: fake_dodo_client)

    with SyncSessionLocal() as sdb:
        org_free, user_free, _ = _make_org_user_sub(
            sdb, plan="free", status="active", provider="none", currency="inr"
        )
        org_rzp, user_rzp, _ = _make_org_user_sub(
            sdb,
            plan="basic",
            status="active",
            provider="razorpay",
            currency="inr",
            amount_cents=79900,
            provider_sub_id="sub_rzp_live_1",
            provider_cust_id="cust_rzp_1",
            rzp_sub_id="sub_rzp_live_1",
        )
        org_dodo, user_dodo, _ = _make_org_user_sub(
            sdb,
            plan="pro",
            status="active",
            provider="dodo",
            currency="usd",
            amount_cents=2900,
            provider_sub_id="sub_dodo_live_1",
            provider_cust_id="cust_dodo_1",
        )
        org_canceled, user_canceled, _ = _make_org_user_sub(
            sdb,
            plan="basic",
            status="canceled",
            provider="razorpay",
            currency="inr",
            amount_cents=79900,
            provider_sub_id="sub_rzp_old_1",
            provider_cust_id="cust_rzp_old_1",
            rzp_sub_id="sub_rzp_old_1",
        )

    current_auth = {"ctx": None}

    async def _override_db():
        async with AsyncSessionLocal() as adb:
            yield adb

    async def _override_auth():
        return current_auth["ctx"]

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_auth_context] = _override_auth
    try:
        with _client_no_lifespan() as client:
            # A. Free org can upgrade in either INR (Razorpay) or USD (Dodo)
            current_auth["ctx"] = AuthContext(user=user_free, organization=org_free, membership=None, plan="free", role="owner")
            r_inr = client.post("/api/v1/billing/checkout", json={"plan": "basic", "interval": "month", "currency": "inr"})
            assert r_inr.status_code == 200
            assert r_inr.json()["provider"] == "razorpay"
            assert r_inr.json()["currency"] == "inr"

            r_usd = client.post("/api/v1/onboarding/checkout", json={"plan": "pro", "interval": "month", "currency": "usd"})
            assert r_usd.status_code == 200
            assert r_usd.json()["provider"] == "dodo"
            assert r_usd.json()["currency"] == "usd"

            # B. Active Razorpay INR org cannot start USD checkout (409)
            current_auth["ctx"] = AuthContext(user=user_rzp, organization=org_rzp, membership=None, plan="basic", role="owner")
            r_cross1 = client.post("/api/v1/billing/checkout", json={"plan": "pro", "interval": "month", "currency": "usd"})
            assert r_cross1.status_code == 409
            assert r_cross1.json()["detail"]["error"]["code"] == "CROSS_CURRENCY_SWITCH_NOT_ALLOWED"

            # Same-currency INR upgrade succeeds cleanly via Razorpay
            r_same1 = client.post("/api/v1/billing/checkout", json={"plan": "pro", "interval": "month", "currency": "inr"})
            assert r_same1.status_code == 200
            assert r_same1.json()["provider"] == "razorpay"

            # C. Active Dodo USD org cannot start INR checkout (409) on /onboarding/checkout too
            current_auth["ctx"] = AuthContext(user=user_dodo, organization=org_dodo, membership=None, plan="pro", role="owner")
            r_cross2 = client.post("/api/v1/onboarding/checkout", json={"plan": "agency", "interval": "month", "currency": "inr"})
            assert r_cross2.status_code == 409
            assert r_cross2.json()["detail"]["error"]["code"] == "CROSS_CURRENCY_SWITCH_NOT_ALLOWED"

            # Same-currency USD upgrade succeeds cleanly via Dodo
            r_same2 = client.post("/api/v1/billing/checkout", json={"plan": "agency", "interval": "month", "currency": "usd"})
            assert r_same2.status_code == 200
            assert r_same2.json()["provider"] == "dodo"

            # D. Canceled subscription is no longer active so switching to USD/Dodo is allowed
            current_auth["ctx"] = AuthContext(user=user_canceled, organization=org_canceled, membership=None, plan="free", role="owner")
            r_resub = client.post("/api/v1/billing/checkout", json={"plan": "pro", "interval": "month", "currency": "usd"})
            assert r_resub.status_code == 200
            assert r_resub.json()["provider"] == "dodo"
    finally:
        fastapi_app.dependency_overrides.clear()

    # Verify audit event was written and active Razorpay subscription was untouched
    with SyncSessionLocal() as sdb:
        sub_after = sdb.execute(
            select(Subscription).where(Subscription.organization_id == org_rzp.id)
        ).scalar_one()
        assert sub_after.provider == "razorpay"
        assert sub_after.currency == "inr"
        assert sub_after.provider_customer_id == "cust_rzp_1"

        audit_rej = sdb.execute(
            select(AuditLog).where(
                AuditLog.organization_id == org_rzp.id,
                AuditLog.action == "CROSS_CURRENCY_CHECKOUT_REJECTED",
            )
        ).scalar_one_or_none()
        assert audit_rej is not None


# =========================================================================
# 4. White-Label PDF Downgrade Scrubbing & Download Filename Enforcement
# =========================================================================

def test_white_label_pdf_entitlement_scrubbed_on_downgrade_and_allowed_on_agency(
    async_sqlite_env, tmp_path, clear_rate_limits
):
    assert can_use_white_label("agency") is True
    assert can_use_white_label("admin") is True
    assert can_use_white_label("pro") is False
    assert can_use_white_label("basic") is False
    assert can_use_white_label("free") is False

    org_custom = Organization(
        id=uuid.uuid4(),
        name="Client Org",
        brand_name="AcmeCyber Labs",
        footer_text="Confidential AcmeCyber Report",
        primary_color="#dc2626",
        logo_url="/api/v1/agency/branding/logo/test.png",
    )

    for downgraded_plan in ("free", "basic", "pro"):
        resolved = resolve_pdf_white_label_branding(org_custom, downgraded_plan)
        assert resolved["allow_white_label"] is False
        assert resolved["brand_name"] == "SiteSecura"
        assert resolved["footer_text"] == "Website Security Should Be Simple."
        assert resolved["primary_color"] == "#0284c7"

    agency_resolved = resolve_pdf_white_label_branding(org_custom, "agency")
    assert agency_resolved["allow_white_label"] is True
    assert agency_resolved["brand_name"] == "AcmeCyber Labs"
    assert agency_resolved["footer_text"] == "Confidential AcmeCyber Report"

    # End-to-end PDF generation & endpoint filename check when org downgraded to 'pro'
    SyncSessionLocal, AsyncSessionLocal = async_sqlite_env
    with SyncSessionLocal() as sdb:
        org, user, _ = _make_org_user_sub(
            sdb,
            plan="pro",
            status="active",
            provider="razorpay",
            currency="inr",
            amount_cents=249900,
            brand_name="AcmeCyber Labs",
            footer_text="Confidential AcmeCyber Report",
            primary_color="#dc2626",
            logo_url="/api/v1/agency/branding/logo/custom.png",
        )
        site = Website(
            id=uuid.uuid4(),
            organization_id=org.id,
            name="Example Site",
            domain="example.com",
            normalized_domain="example.com",
            status="active",
        )
        scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            requested_by_user_id=user.id,
            domain="example.com",
            normalized_domain="example.com",
            status="completed",
            score=88,
            risk_level="low",
        )
        sdb.add_all([site, scan])
        sdb.commit()

    storage_dir = os.path.abspath("storage/reports")
    os.makedirs(storage_dir, exist_ok=True)
    with patch("app.services.pdf_service._resolve_logo_flowable") as mock_logo_fn:
        mock_logo_fn.return_value = None
        pro_pdf = generate_pdf_report(
            scan=scan,
            checks=[],
            org=org,
            plan="pro",
            output_directory=storage_dir,
        )
        mock_logo_fn.assert_called_once_with(org, allow_white_label=False)

    with open(pro_pdf, "rb") as f:
        pro_pdf_bytes = f.read()
    assert pro_pdf_bytes.startswith(b"%PDF")
    assert b"AcmeCyber Labs" not in pro_pdf_bytes
    assert b"Confidential AcmeCyber Report" not in pro_pdf_bytes

    async def _override_db():
        async with AsyncSessionLocal() as adb:
            yield adb

    async def _override_auth():
        return AuthContext(user=user, organization=org, membership=None, plan="pro", role="owner")

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_auth_context] = _override_auth
    try:
        with _client_no_lifespan() as client:
            r_scan_pdf = client.get(f"/api/v1/scans/{scan.id}/pdf")
            assert r_scan_pdf.status_code == 200
            cd1 = r_scan_pdf.headers.get("content-disposition", "")
            assert "SiteSecura-Security-Report" in cd1
            assert "AcmeCyber" not in cd1

            r_site_pdf = client.get(f"/api/v1/websites/{site.id}/pdf")
            assert r_site_pdf.status_code == 200
            cd2 = r_site_pdf.headers.get("content-disposition", "")
            assert "SiteSecura-Security-Report" in cd2
            assert "AcmeCyber" not in cd2
    finally:
        fastapi_app.dependency_overrides.clear()
        try:
            if os.path.exists(pro_pdf):
                os.remove(pro_pdf)
        except OSError:
            pass


# =========================================================================
# 5. Priority Scanning Server-Side Enforcement & Queue Ordering
# =========================================================================

def test_priority_scanning_helper_and_celery_dispatch():
    assert can_use_priority_scanning("pro") is True
    assert can_use_priority_scanning("agency") is True
    assert can_use_priority_scanning("admin") is True
    assert can_use_priority_scanning("basic") is False
    assert can_use_priority_scanning("free") is False

    assert resolve_scan_task_priority("agency") == SCAN_PRIORITY_HIGH == 0
    assert resolve_scan_task_priority("pro") == SCAN_PRIORITY_HIGH == 0
    assert resolve_scan_task_priority("admin") == SCAN_PRIORITY_HIGH == 0
    assert resolve_scan_task_priority("basic") == SCAN_PRIORITY_STANDARD == 3
    assert resolve_scan_task_priority("free") == SCAN_PRIORITY_FREE == 6
    assert resolve_scan_task_priority(None) == SCAN_PRIORITY_FREE == 6
    assert SCAN_PRIORITY_HIGH < SCAN_PRIORITY_STANDARD < SCAN_PRIORITY_FREE

    class FakeCeleryTask:
        def __init__(self):
            self.calls = []
        def apply_async(self, *, args=None, kwargs=None, queue=None, priority=None):
            self.calls.append((args, kwargs, queue, priority))
        def delay(self, *args, **kwargs):
            raise AssertionError("Real Celery task should use apply_async with queue priority")

    fake_task = FakeCeleryTask()
    meta_pro = dispatch_scan_task(fake_task, args=["scan-1"], plan="pro")
    meta_free = dispatch_scan_task(fake_task, args=["scan-2"], plan="free")
    assert meta_pro == {"priority": 0, "priority_scanning": True, "queue": "celery", "dispatch_mode": "apply_async"}
    assert meta_free == {"priority": 6, "priority_scanning": False, "queue": "celery", "dispatch_mode": "apply_async"}
    assert fake_task.calls == [
        (["scan-1"], {}, "celery", 0),
        (["scan-2"], {}, "celery", 6),
    ]


def test_scan_endpoints_dispatch_authoritative_queue_priority_ignoring_client_payload(
    async_sqlite_env, monkeypatch, clear_rate_limits
):
    SyncSessionLocal, AsyncSessionLocal = async_sqlite_env
    with SyncSessionLocal() as sdb:
        org_free, user_free, _ = _make_org_user_sub(sdb, plan="free")
        org_pro, user_pro, _ = _make_org_user_sub(sdb, plan="pro")
        site_pro = Website(
            id=uuid.uuid4(),
            organization_id=org_pro.id,
            name="Pro Example",
            domain="pro-example.com",
            normalized_domain="pro-example.com",
            status="active",
        )
        sdb.add(site_pro)
        sdb.commit()

    captured_calls = []

    def _capture_apply_async(*, args=None, kwargs=None, queue=None, priority=None, **_extra):
        captured_calls.append({"args": args, "queue": queue, "priority": priority})

    monkeypatch.setattr("app.api.v1.scans.scan_website_task.apply_async", _capture_apply_async)
    monkeypatch.setattr("app.api.v1.websites.scan_website_task.apply_async", _capture_apply_async)
    monkeypatch.setattr("app.api.v1.websites.deep_scan_website_task.apply_async", _capture_apply_async)

    current_auth = {"ctx": None}

    async def _override_db():
        async with AsyncSessionLocal() as adb:
            yield adb

    async def _override_opt_auth():
        return current_auth["ctx"]

    async def _override_req_auth():
        return current_auth["ctx"]

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_optional_auth_context] = _override_opt_auth
    fastapi_app.dependency_overrides[get_current_auth_context] = _override_req_auth
    try:
        with _client_no_lifespan() as client:
            # Anonymous public scan -> priority 6 even if client sends forged priority fields
            current_auth["ctx"] = None
            r_pub = client.post(
                "/api/v1/scans",
                json={"domain": "public-example.com", "priority": 0, "priority_scanning": True},
            )
            assert r_pub.status_code == 201
            assert captured_calls[-1]["priority"] == SCAN_PRIORITY_FREE

            # Free user scan -> priority 6 even with forged priority flags
            current_auth["ctx"] = AuthContext(user=user_free, organization=org_free, membership=None, plan="free", role="owner")
            r_free = client.post(
                "/api/v1/scans",
                json={"domain": "free-example.com", "priority": 0, "priority_scanning": True},
            )
            assert r_free.status_code == 201
            assert captured_calls[-1]["priority"] == SCAN_PRIORITY_FREE

            # Pro user standard & deep website scan -> priority 0
            current_auth["ctx"] = AuthContext(user=user_pro, organization=org_pro, membership=None, plan="pro", role="owner")
            r_pro = client.post(f"/api/v1/websites/{site_pro.id}/scan")
            assert r_pro.status_code == 201
            assert captured_calls[-1]["priority"] == SCAN_PRIORITY_HIGH

            r_deep = client.post(f"/api/v1/websites/{site_pro.id}/deep-scan")
            assert r_deep.status_code == 201
            assert captured_calls[-1]["priority"] == SCAN_PRIORITY_HIGH
    finally:
        fastapi_app.dependency_overrides.clear()
