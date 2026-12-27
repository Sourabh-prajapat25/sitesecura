"""
SiteSecura PAY-2 — Dodo Payments Backend Completion & SDK 1.127.0 Alignment Test Suite.

Validates:
  - PAY-2A/2B: Authoritative Dodo session-status reconciliation & return URL session_ref correlation
  - PAY-2C: Existing Dodo customer reuse & create_customer helper
  - PAY-2D: Dispute.amount Decimal/string/int normalization & fail-closed validation
  - PAY-2E: Exhaustive 56-event dodopayments==1.127.0 WebhookEventType inventory & classification
  - PAY-2F: Full Dodo lifecycle handlers (plan_changed, paused/unpaused, updated, dunning, payment processing/cancelled, refund failed, dispute challenged) + worker reconciliation
  - PAY-2G: Cancellation from on_hold strictly for provider='dodo'
  - PAY-2H: Webhook retry recovery & concurrent duplicate delivery
"""
import base64
import json
import os
import sys
import typing
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from typing import get_args
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from dodopayments import APIError, APITimeoutError, NotFoundError
from dodopayments.types.dispute import Dispute as SdkDispute
from dodopayments.types.webhook_event_type import WebhookEventType
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from standardwebhooks import Webhook

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app as fastapi_app
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.models  # noqa: F401
from app.models import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerReferral,
)
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Monitoring, Website
from app.services.billing_service import (
    cancel_subscription_service,
    create_checkout_session,
    reconcile_dodo_checkout_session_status,
)
from app.services.dodo_webhook_service import (
    DodoWebhookCorrelationError,
    DodoWebhookValidationError,
    process_dodo_webhook_event,
)
from app.services.monitoring_service import MONITORING_SUBSCRIPTION_PAUSED_REASON
from app.services.payment_providers.dodo_provider import (
    DODO_MUTATING_AND_AUDIT_EVENTS,
    DODO_NON_MUTATING_SDK_EVENTS,
    DodoPaymentProvider,
    parse_dodo_dispute_amount_minor,
)
from app.tasks.worker import reconcile_active_subscriptions_task

TEST_DODO_WH_SECRET = "whsec_" + base64.b64encode(b"pay2-dodo-webhook-secret-32byte!").decode("ascii")


def _extract_sdk_webhook_event_types() -> set[str]:
    found: set[str] = set()

    def _walk(tp) -> None:
        origin = typing.get_origin(tp)
        args = get_args(tp)
        if not args:
            return
        if str(origin) == "typing.Literal" or getattr(origin, "_name", "") == "Literal":
            for val in args:
                if isinstance(val, str):
                    found.add(val)
            return
        for a in args:
            _walk(a)

    _walk(WebhookEventType)
    return found


@pytest.fixture()
def isolated_db(tmp_path):
    db_file = tmp_path / "pay2_dodo.sqlite3"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    try:
        yield SessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def pay2_settings(monkeypatch):
    _memory_rate_limits.clear()
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    monkeypatch.setattr(settings, "CORS_ORIGINS", ["https://sitesecura.com", "https://app.sitesecura.com"])
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_key_pay2_unit")
    monkeypatch.setattr(settings, "DODO_WEBHOOK_SECRET", TEST_DODO_WH_SECRET)
    monkeypatch.setattr(settings, "DODO_RETURN_URL", None)
    monkeypatch.setattr(settings, "DODO_CANCEL_URL", None)
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_MONTHLY", "pdt_dodo_basic_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_YEARLY", "pdt_dodo_basic_y")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_dodo_pro_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_YEARLY", "pdt_dodo_pro_y")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_MONTHLY", "pdt_dodo_agency_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_YEARLY", "pdt_dodo_agency_y")
    yield
    fastapi_app.dependency_overrides.clear()


def _sign_dodo(
    payload_dict: dict | bytes,
    msg_id: str = "msg_pay2_001",
    ts: datetime | None = None,
) -> tuple[bytes, dict]:
    raw_bytes = payload_dict if isinstance(payload_dict, bytes) else json.dumps(payload_dict).encode("utf-8")
    sign_dt = ts or datetime.now(timezone.utc)
    sig = Webhook(TEST_DODO_WH_SECRET).sign(msg_id, sign_dt, raw_bytes.decode("utf-8"))
    return raw_bytes, {
        "webhook-id": msg_id,
        "webhook-timestamp": str(int(sign_dt.timestamp())),
        "webhook-signature": sig,
    }


def _seed_org_and_user(sync_db, *, plan="free", status="active", provider="stripe", customer_id=None, subscription_id=None):
    org = Organization(id=uuid.uuid4(), name="PAY2 Org")
    user = User(
        id=uuid.uuid4(),
        firebase_uid=f"fb_{uuid.uuid4().hex[:10]}",
        email=f"owner_{uuid.uuid4().hex[:6]}@acme.io",
        name="Owner User",
        role="owner",
        organization_id=org.id,
    )
    sync_db.add_all([org, user])
    sync_db.flush()
    sub = Subscription(
        organization_id=org.id,
        provider=provider,
        provider_customer_id=customer_id,
        provider_subscription_id=subscription_id,
        currency="usd" if provider in ("dodo", "stripe") else "inr",
        billing_interval="month",
        amount_cents=0 if plan == "free" else 4900,
        plan=plan,
        status=status,
    )
    sync_db.add(sub)
    sync_db.commit()
    return org, user, sub


def _seed_approved_attribution(sync_db, org_id: uuid.UUID, owner_user):
    attr_ts = datetime.now(timezone.utc) - timedelta(days=5)
    partner_email = f"partner_{uuid.uuid4().hex[:6]}@agency.io"
    partner_user = User(
        id=uuid.uuid4(),
        firebase_uid=f"fb_part_{uuid.uuid4().hex[:8]}",
        email=partner_email,
        name="Partner Owner",
        role="user",
        is_active=True,
    )
    admin_user = User(
        id=uuid.uuid4(),
        firebase_uid=f"fb_adm_{uuid.uuid4().hex[:8]}",
        email=f"adm_{uuid.uuid4().hex[:6]}@sitesecura.com",
        name="SiteSecura Admin",
        role="admin",
        is_active=True,
    )
    sync_db.add_all([partner_user, admin_user])
    sync_db.flush()

    app_row = AgencyPartnerApplication(
        id=uuid.uuid4(),
        application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
        full_name="Partner Test",
        business_email=partner_email,
        phone_country_code="+1",
        phone_number="5550101010",
        country="United States",
        business_name="Partner Agency LLC",
        business_type="Web Development Agency",
        city="Austin",
        region="Texas",
        client_website_count="6-20",
        client_categories=["SaaS"],
        partnership_interests=["Earn commission"],
        submission_fingerprint=uuid.uuid4().hex,
        status="approved",
    )
    sync_db.add(app_row)
    sync_db.flush()

    partner = AgencyPartner(
        id=uuid.uuid4(),
        partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
        application_id=app_row.id,
        user_id=partner_user.id,
        status="active",
        activated_at=attr_ts - timedelta(days=10),
    )
    sync_db.add(partner)
    sync_db.flush()

    referral = AgencyPartnerReferral(
        id=uuid.uuid4(),
        partner_id=partner.id,
        referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
        customer_business_name="Acme Corp",
        customer_contact_name="Client Owner",
        customer_email_normalized=owner_user.email.lower(),
        submitted_website_url="https://acme.io",
        normalized_website_domain="acme.io",
        partner_consent_confirmed=True,
        status="approved",
        selected_organization_id=org_id,
        customer_user_id=owner_user.id,
        expires_at=attr_ts + timedelta(days=14),
        customer_confirmed_at=attr_ts - timedelta(days=1),
        reviewed_by_admin_id=admin_user.id,
        admin_reviewed_at=attr_ts,
    )
    sync_db.add(referral)
    sync_db.flush()

    attr = AgencyPartnerAttribution(
        id=uuid.uuid4(),
        partner_id=partner.id,
        referral_id=referral.id,
        organization_id=org_id,
        customer_user_id=owner_user.id,
        status="active",
        attributed_at=attr_ts,
    )
    sync_db.add(attr)
    sync_db.commit()
    return partner, attr


def _make_async_db_override(sync_session):
    async def _override():
        class _AsyncWrapper:
            async def execute(self, stmt):
                return sync_session.execute(stmt)

            async def commit(self):
                sync_session.commit()

            def add(self, obj):
                sync_session.add(obj)

            async def flush(self):
                sync_session.flush()

            async def refresh(self, obj):
                sync_session.refresh(obj)

            @asynccontextmanager
            async def begin_nested(self):
                with sync_session.begin_nested() as sp:
                    yield sp

            async def run_sync(self, fn):
                return fn(sync_session)

        yield _AsyncWrapper()

    return _override


# ---------------------------------------------------------------------------
# PAY-2E: Complete 56-Event SDK 1.127.0 Inventory & Non-Mutating Classification
# ---------------------------------------------------------------------------


def test_dodo_sdk_1_127_0_all_56_webhook_events_classified_and_disjoint():
    sdk_events = _extract_sdk_webhook_event_types()
    assert len(sdk_events) == 56

    handled = set(DODO_MUTATING_AND_AUDIT_EVENTS.keys())
    non_mutating = set(DODO_NON_MUTATING_SDK_EVENTS)

    assert len(handled) == 27
    assert len(non_mutating) == 29
    assert handled.isdisjoint(non_mutating)
    assert (handled | non_mutating) == sdk_events


def test_dodo_all_29_non_mutating_sdk_events_ignored_safely(isolated_db):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        org, _, sub = _seed_org_and_user(db, plan="basic", status="active", provider="dodo", subscription_id="sub_dodo_nm")

        for idx, evt_name in enumerate(sorted(DODO_NON_MUTATING_SDK_EVENTS)):
            raw, headers = _sign_dodo(
                {
                    "type": evt_name,
                    "timestamp": "2026-12-15T10:00:00Z",
                    "data": {
                        "subscription_id": "sub_dodo_nm",
                        "customer": {"customer_id": "cus_dodo_nm"},
                        "currency": "USD",
                    },
                },
                msg_id=f"msg_nm_{idx}",
            )
            with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
                res = process_dodo_webhook_event(raw, headers, db)
            assert res == {
                "status": "ignored",
                "reason": "non_mutating_sdk_event",
                "event": evt_name,
                "event_id": f"msg_nm_{idx}",
            }
            ledger = db.execute(
                select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == f"msg_nm_{idx}")
            ).scalar_one()
            assert ledger.processing_status == "ignored"

        db.refresh(sub)
        assert sub.plan == "basic"
        assert sub.status == "active"


def test_dodo_truly_unknown_event_normalized_unsupported_and_ignored(isolated_db):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        raw, headers = _sign_dodo(
            {"type": "vendor.custom.unmapped_event", "data": {"foo": "bar"}},
            msg_id="msg_unknown_evt_1",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            res = process_dodo_webhook_event(raw, headers, db)
        assert res["status"] == "ignored"
        assert res["reason"] == "unsupported_event"


# ---------------------------------------------------------------------------
# PAY-2D: Dispute.amount String/Decimal/Int Normalization
# ---------------------------------------------------------------------------


def test_sdk_dispute_model_annotation_uses_string_amount():
    field = SdkDispute.model_fields["amount"]
    assert field.annotation is str


@pytest.mark.parametrize(
    ("raw_val", "currency", "expected"),
    [
        ("49.00", "USD", 4900),
        ("100.50", "USD", 10050),
        ("0.00", "USD", 0),
        ("0.01", "USD", 1),
        ("4900", "USD", 4900),
        ("0", "USD", 0),
        (4900, "USD", 4900),
        (0, "USD", 0),
        (None, "USD", None),
        ("123456.78", "USD", 12345678),
        ("1500", "JPY", 1500),
        ("1500.0", "JPY", 1500),
        ("12.345", "BHD", 12345),
    ],
)
def test_parse_dodo_dispute_amount_minor_valid_cases(raw_val, currency, expected):
    assert parse_dodo_dispute_amount_minor(raw_val, currency) == expected


@pytest.mark.parametrize(
    ("bad_val", "currency"),
    [
        ("", "USD"),
        ("   ", "USD"),
        ("-100", "USD"),
        ("-10.00", "USD"),
        ("+10.00", "USD"),
        ("abc", "USD"),
        ("19.999", "USD"),
        ("1500.5", "JPY"),
        ("12.3456", "BHD"),
        (12.34, "USD"),
        (True, "USD"),
        (False, "USD"),
        (-1, "USD"),
        ({"amount": 100}, "USD"),
    ],
)
def test_parse_dodo_dispute_amount_minor_rejects_malformed_and_floats(bad_val, currency):
    with pytest.raises(ValueError, match="INVALID_DISPUTE_AMOUNT"):
        parse_dodo_dispute_amount_minor(bad_val, currency)


def test_dispute_webhook_accepts_decimal_string_and_fails_closed_on_malformed(isolated_db):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        org, user, _ = _seed_org_and_user(db, plan="pro", status="active", provider="dodo", subscription_id="sub_disp_1")
        _seed_approved_attribution(db, org.id, user)
        tx = PaymentTransaction(
            organization_id=org.id,
            provider="dodo",
            provider_payment_id="pay_disp_1",
            provider_subscription_id="sub_disp_1",
            amount=4900,
            gross_amount_minor=4900,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            billing_interval="month",
        )
        db.add(tx)
        db.commit()

        raw_ok, hdr_ok = _sign_dodo(
            {
                "type": "dispute.opened",
                "timestamp": "2026-12-15T11:00:00Z",
                "data": {
                    "dispute_id": "dsp_sdk_1",
                    "payment_id": "pay_disp_1",
                    "dispute_status": "dispute_opened",
                    "dispute_stage": "pre_dispute",
                    "amount": "49.00",
                    "currency": "USD",
                    "created_at": "2026-12-15T11:00:00Z",
                    "is_resolved": False,
                },
            },
            msg_id="msg_disp_str_ok",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            res = process_dodo_webhook_event(raw_ok, hdr_ok, db)
        assert res["status"] == "processed"
        db.refresh(tx)
        assert tx.dispute_id == "dsp_sdk_1"
        assert tx.dispute_status == "open"
        assert tx.disputed_amount_minor == 4900

        # dispute.challenged holds status cleanly without chargeback reversal
        raw_ch, hdr_ch = _sign_dodo(
            {
                "type": "dispute.challenged",
                "timestamp": "2026-12-15T11:05:00Z",
                "data": {
                    "dispute_id": "dsp_sdk_1",
                    "payment_id": "pay_disp_1",
                    "amount": "49.00",
                    "currency": "USD",
                },
            },
            msg_id="msg_disp_challenged",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            res_ch = process_dodo_webhook_event(raw_ch, hdr_ch, db)
        assert res_ch["status"] == "processed"
        db.refresh(tx)
        assert tx.dispute_status == "challenged"

        # Malformed amount fails closed + records failed ledger row
        raw_bad, hdr_bad = _sign_dodo(
            {
                "type": "dispute.opened",
                "timestamp": "2026-12-15T11:10:00Z",
                "data": {
                    "dispute_id": "dsp_bad_1",
                    "payment_id": "pay_disp_1",
                    "amount": "not_a_number",
                    "currency": "USD",
                },
            },
            msg_id="msg_disp_bad_amt",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            with pytest.raises(DodoWebhookValidationError, match="INVALID_DISPUTE_AMOUNT"):
                process_dodo_webhook_event(raw_bad, hdr_bad, db)

        failed_ledger = db.execute(
            select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "msg_disp_bad_amt")
        ).scalar_one()
        assert failed_ledger.processing_status == "failed"
        assert failed_ledger.last_error_code == "INVALID_DISPUTE_AMOUNT"


# ---------------------------------------------------------------------------
# PAY-2C: Existing Dodo Customer Reuse & create_customer Helper
# ---------------------------------------------------------------------------


def test_dodo_checkout_reuses_valid_dodo_customer_and_isolates_others(monkeypatch):
    org_id = uuid.uuid4()
    other_org_id = uuid.uuid4()
    org = SimpleNamespace(id=org_id, name="Acme Cloud")
    user = SimpleNamespace(id=uuid.uuid4(), email="buyer@acme.io", name="Alice Buyer")

    mock_client = MagicMock()
    mock_client.checkout_sessions.create.return_value = SimpleNamespace(
        session_id="cks_reuse_1",
        checkout_url="https://checkout.dodopayments.com/session/cks_reuse_1",
    )
    provider = DodoPaymentProvider(client=mock_client)

    # 1. Valid Dodo subscription for same org -> AttachExistingCustomerParam
    sub_dodo = SimpleNamespace(organization_id=org_id, provider="dodo", provider_customer_id="cus_dodo_existing_1")
    provider.create_checkout_session(org, user, "pro", "month", "usd", subscription=sub_dodo)
    kwargs1 = mock_client.checkout_sessions.create.call_args.kwargs
    assert kwargs1["customer"] == {"customer_id": "cus_dodo_existing_1"}

    # 2. Razorpay customer MUST NOT be reused in Dodo
    mock_client.reset_mock()
    sub_rzp = SimpleNamespace(organization_id=org_id, provider="razorpay", provider_customer_id="cust_rzp_999")
    provider.create_checkout_session(org, user, "pro", "month", "usd", subscription=sub_rzp)
    assert mock_client.checkout_sessions.create.call_args.kwargs["customer"] == {"email": "buyer@acme.io", "name": "Alice Buyer"}

    # 3. Stripe customer MUST NOT be reused in Dodo
    mock_client.reset_mock()
    sub_stripe = SimpleNamespace(organization_id=org_id, provider="stripe", provider_customer_id="cus_stripe_999")
    provider.create_checkout_session(org, user, "pro", "month", "usd", subscription=sub_stripe)
    assert mock_client.checkout_sessions.create.call_args.kwargs["customer"] == {"email": "buyer@acme.io", "name": "Alice Buyer"}

    # 4. Cross-org Dodo subscription MUST NOT be reused
    mock_client.reset_mock()
    sub_other = SimpleNamespace(organization_id=other_org_id, provider="dodo", provider_customer_id="cus_dodo_other")
    provider.create_checkout_session(org, user, "pro", "month", "usd", subscription=sub_other)
    assert mock_client.checkout_sessions.create.call_args.kwargs["customer"] == {"email": "buyer@acme.io", "name": "Alice Buyer"}

    # 5. Empty / placeholder / sub_ ID MUST NOT be reused
    for bad_id in ("", "   ", "cus_mock_123", "sub_not_cust"):
        mock_client.reset_mock()
        sub_bad = SimpleNamespace(organization_id=org_id, provider="dodo", provider_customer_id=bad_id)
        provider.create_checkout_session(org, user, "pro", "month", "usd", subscription=sub_bad)
        assert mock_client.checkout_sessions.create.call_args.kwargs["customer"] == {"email": "buyer@acme.io", "name": "Alice Buyer"}

    # 6. create_customer helper creates customer cleanly & translates errors
    mock_client.customers.create.return_value = SimpleNamespace(customer_id="cus_created_777")
    assert provider.create_customer(org, user) == "cus_created_777"

    req = httpx.Request("POST", "https://api.dodopayments.com/customers")
    mock_client.customers.create.side_effect = APITimeoutError(request=req)
    with pytest.raises(Exception) as exc:
        provider.create_customer(org, user)
    assert exc.value.status_code == 504


# ---------------------------------------------------------------------------
# PAY-2B: Return URL Server-Side Config Precedence & session_ref Correlation
# ---------------------------------------------------------------------------


def test_dodo_return_url_session_ref_and_server_override(monkeypatch):
    org = SimpleNamespace(id=uuid.uuid4(), name="URL Org")
    user = SimpleNamespace(id=uuid.uuid4(), email="u@acme.io", name="User")

    mock_client = MagicMock()
    mock_client.checkout_sessions.create.return_value = SimpleNamespace(
        session_id="cks_url_1",
        checkout_url="https://checkout.dodopayments.com/session/cks_url_1",
    )
    provider = DodoPaymentProvider(client=mock_client)

    # Configured DODO_RETURN_URL and DODO_CANCEL_URL override untrusted caller URLs
    monkeypatch.setattr(settings, "DODO_RETURN_URL", "https://sitesecura.com/dashboard/billing?tab=overview&provider=stripe")
    monkeypatch.setattr(settings, "DODO_CANCEL_URL", "https://sitesecura.com/billing/cancel?from=checkout")

    res = provider.create_checkout_session(
        org,
        user,
        "basic",
        "month",
        "usd",
        success_url="https://evil.example/phish",
        cancel_url="https://evil.example/cancel",
    )
    kwargs = mock_client.checkout_sessions.create.call_args.kwargs
    ret_url = kwargs["return_url"]
    canc_url = kwargs["cancel_url"]
    corr_id = res.notes["checkout_correlation_id"]

    assert ret_url.startswith("https://sitesecura.com/dashboard/billing?")
    assert "tab=overview" in ret_url
    assert ret_url.count("provider=") == 1
    assert "provider=dodo" in ret_url
    assert f"session_ref={corr_id}" in ret_url
    assert canc_url.startswith("https://sitesecura.com/billing/cancel?")
    assert "from=checkout" in canc_url
    assert "provider=dodo" in canc_url
    assert "evil.example" not in ret_url and "evil.example" not in canc_url


# ---------------------------------------------------------------------------
# PAY-2A/2B: Authoritative Session-Status Reconciliation via Service & HTTP API
# ---------------------------------------------------------------------------


def test_session_status_dodo_reconciliation_idempotent_and_safe(isolated_db):
    with isolated_db() as db:
        org, user, sub = _seed_org_and_user(db, plan="free", status="active", provider="stripe")
        partner, _ = _seed_approved_attribution(db, org.id, user)
        db.add(
            Website(
                id=uuid.uuid4(),
                organization_id=org.id,
                name="Acme",
                domain="acme.io",
                normalized_domain="acme.io",
                status="active",
            )
        )
        db.commit()

        mock_client = MagicMock()
        mock_client.checkout_sessions.create.return_value = SimpleNamespace(
            session_id="cks_pay2_reconcile_1",
            checkout_url="https://checkout.dodopayments.com/session/cks_pay2_reconcile_1",
        )
        mock_client.checkout_sessions.retrieve.return_value = SimpleNamespace(
            id="cks_pay2_reconcile_1",
            payment_id="pay_pay2_reconcile_1",
            payment_status="succeeded",
            customer_email=user.email,
            customer_name=user.name,
            created_at="2026-12-15T12:00:00Z",
        )
        mock_client.payments.retrieve.return_value = SimpleNamespace(
            payment_id="pay_pay2_reconcile_1",
            status="succeeded",
            currency="USD",
            total_amount=4900,
            tax=0,
            subscription_id="sub_dodo_reconciled_1",
            customer=SimpleNamespace(customer_id="cus_dodo_reconciled_1"),
            checkout_session_id="cks_pay2_reconcile_1",
            product_cart=[{"product_id": "pdt_dodo_pro_m"}],
            invoice_url="https://invoices.dodopayments.com/inv_1",
            payment_method="card",
            metadata={"organization_id": str(org.id), "plan": "pro", "interval": "month"},
        )
        dodo_provider = DodoPaymentProvider(client=mock_client)

        with patch("app.services.payment_providers.get_dodo_provider", return_value=dodo_provider):
            # Test via HTTP endpoint with real checkout + session_ref polling
            owner_ctx = AuthContext(
                user=user,
                organization=org,
                membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"),
                plan="free",
                role="owner",
            )
            fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_ctx
            fastapi_app.dependency_overrides[
                __import__("app.db.session", fromlist=["get_db"]).get_db
            ] = _make_async_db_override(db)
            client = TestClient(fastapi_app)

            with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")), patch(
                "app.services.payment_providers.get_payment_provider", return_value=dodo_provider
            ):
                chk_resp = client.post(
                    "/api/v1/billing/checkout",
                    json={"plan": "pro", "interval": "month", "currency": "usd", "provider": "dodo"},
                )
            assert chk_resp.status_code == 200
            assert chk_resp.json()["session_id"] == "cks_pay2_reconcile_1"

            # Extract persisted server-generated session_ref correlation ID from CHECKOUT_INITIATED audit
            audit_row = db.execute(
                select(AuditLog).where(
                    AuditLog.organization_id == org.id,
                    AuditLog.action == "CHECKOUT_INITIATED",
                    AuditLog.entity_id == "cks_pay2_reconcile_1",
                )
            ).scalar_one()
            session_ref = audit_row.metadata_json["checkout_correlation_id"]

            # Poll 3 times using opaque session_ref -> activates ONCE with zero duplicates!
            with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
                for _ in range(3):
                    poll = client.get(f"/api/v1/billing/session-status?session_id={session_ref}")
                    assert poll.status_code == 200
                    body = poll.json()
                    assert body["status"] == "complete"
                    assert body["plan"] == "pro"
                    assert body["is_active"] is True
                    assert body["provider"] == "dodo"

            db.refresh(sub)
            assert sub.provider == "dodo"
            assert sub.plan == "pro"
            assert sub.status == "active"
            assert sub.provider_subscription_id == "sub_dodo_reconciled_1"
            assert sub.provider_customer_id == "cus_dodo_reconciled_1"

            txs = db.execute(
                select(PaymentTransaction).where(PaymentTransaction.organization_id == org.id)
            ).scalars().all()
            assert len(txs) == 1
            assert txs[0].amount == 4900

            commissions = db.execute(
                select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.partner_id == partner.id)
            ).scalars().all()
            assert len(commissions) == 1
            assert commissions[0].commission_amount_minor == 2450


@pytest.mark.parametrize(
    ("payment_status", "expected_status"),
    [
        ("processing", "pending"),
        ("requires_customer_action", "pending"),
        ("failed", "failed"),
        ("cancelled", "canceled"),
        ("expired", "expired"),
        ("unknown", "pending"),
    ],
)
def test_session_status_non_success_states_preserve_existing_paid_sub(isolated_db, payment_status, expected_status):
    with isolated_db() as db:
        org, user, sub = _seed_org_and_user(
            db, plan="basic", status="active", provider="dodo", customer_id="cus_keep", subscription_id="sub_keep"
        )
        db.add(
            AuditLog(
                organization_id=org.id,
                user_id=user.id,
                action="CHECKOUT_INITIATED",
                entity_type="CHECKOUT",
                entity_id="cks_non_succ_1",
                metadata_json={"provider": "dodo", "plan": "pro", "interval": "month", "currency": "usd"},
            )
        )
        db.commit()

        mock_client = MagicMock()
        mock_client.checkout_sessions.retrieve.return_value = SimpleNamespace(
            id="cks_non_succ_1",
            payment_id=None,
            payment_status=payment_status,
            customer_email=user.email,
            customer_name=user.name,
            created_at="2026-12-15T12:00:00Z",
        )
        dodo_provider = DodoPaymentProvider(client=mock_client)
        with patch("app.services.payment_providers.get_dodo_provider", return_value=dodo_provider):
            res = reconcile_dodo_checkout_session_status(
                session_id="cks_non_succ_1",
                organization=org,
                sync_db=db,
                subscription=sub,
            )

        assert res["status"] == expected_status
        assert res["is_active"] is False
        db.refresh(sub)
        assert sub.plan == "basic"
        assert sub.status == "active"


def test_session_status_security_errors_rbac_and_timeout(isolated_db, monkeypatch):
    with isolated_db() as db:
        org_a, user_a, _ = _seed_org_and_user(db)
        org_b, user_b, _ = _seed_org_and_user(db)
        db.add(
            AuditLog(
                organization_id=org_a.id,
                user_id=user_a.id,
                action="CHECKOUT_INITIATED",
                entity_type="CHECKOUT",
                entity_id="cks_secret_org_a",
                metadata_json={"provider": "dodo", "plan": "basic", "interval": "month", "checkout_correlation_id": "dodo_ref_org_a"},
            )
        )
        db.commit()

        from app.db.session import get_db

        fastapi_app.dependency_overrides[get_db] = _make_async_db_override(db)
        client = TestClient(fastapi_app)

        # 1. Ordinary workspace member passes shared billing authorization (reaches Dodo gate -> 503 when disabled)
        member_ctx = AuthContext(
            user=user_a,
            organization=org_a,
            membership=OrganizationMember(id=uuid.uuid4(), organization_id=org_a.id, user_id=user_a.id, role="member"),
            plan="free",
            role="member",
        )
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: member_ctx
        monkeypatch.setattr(settings, "ENABLE_DODO", False)
        assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 503

        # 1b. Missing membership is rejected with 403
        no_member_ctx = AuthContext(
            user=user_a,
            organization=org_a,
            membership=None,
            plan="free",
            role="",
        )
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: no_member_ctx
        assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 403

        # 2. Foreign organization gets 404 (on both cks_ and session_ref)
        owner_b_ctx = AuthContext(
            user=user_b,
            organization=org_b,
            membership=OrganizationMember(id=uuid.uuid4(), organization_id=org_b.id, user_id=user_b.id, role="owner"),
            plan="free",
            role="owner",
        )
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_b_ctx
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
            assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 404
            assert client.get("/api/v1/billing/session-status?session_id=dodo_ref_org_a").status_code == 404
            assert client.get("/api/v1/billing/session-status?session_id=cks_nonexistent").status_code == 404

        # 3. Owner A when ENABLE_DODO=False -> 503
        owner_a_ctx = AuthContext(
            user=user_a,
            organization=org_a,
            membership=OrganizationMember(id=uuid.uuid4(), organization_id=org_a.id, user_id=user_a.id, role="owner"),
            plan="free",
            role="owner",
        )
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_a_ctx
        monkeypatch.setattr(settings, "ENABLE_DODO", False)
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
            assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 503

        # 4. Missing DODO_API_KEY -> 503
        monkeypatch.setattr(settings, "ENABLE_DODO", True)
        monkeypatch.setattr(settings, "DODO_API_KEY", None)
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
            assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 503

        # 5. Timeout -> 504, APIError -> 502
        monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_key_pay2_unit")
        req = httpx.Request("GET", "https://api.dodopayments.com/checkouts/cks_secret_org_a")
        mock_client = MagicMock()
        dodo_provider = DodoPaymentProvider(client=mock_client)
        with patch("app.services.payment_providers.get_dodo_provider", return_value=dodo_provider), patch(
            "app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")
        ):
            mock_client.checkout_sessions.retrieve.side_effect = APITimeoutError(request=req)
            assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 504

            mock_client.checkout_sessions.retrieve.side_effect = APIError("upstream 500", request=req, body=None)
            assert client.get("/api/v1/billing/session-status?session_id=cks_secret_org_a").status_code == 502


# ---------------------------------------------------------------------------
# PAY-2F: Full Lifecycle Handlers & Worker Sync
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("product_id", "expected_plan", "expected_interval", "expected_cents"),
    [
        ("pdt_dodo_basic_m", "basic", "month", 900),
        ("pdt_dodo_basic_y", "basic", "year", 9000),
        ("pdt_dodo_pro_m", "pro", "month", 4900),
        ("pdt_dodo_pro_y", "pro", "year", 49000),
        ("pdt_dodo_agency_m", "agency", "month", 9900),
        ("pdt_dodo_agency_y", "agency", "year", 99000),
    ],
)
def test_webhook_subscription_plan_changed_maps_all_6_products(
    isolated_db, product_id, expected_plan, expected_interval, expected_cents
):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        org, _, sub = _seed_org_and_user(
            db, plan="basic", status="active", provider="dodo", customer_id="cus_pc", subscription_id="sub_pc_1"
        )
        raw, hdrs = _sign_dodo(
            {
                "type": "subscription.plan_changed",
                "timestamp": "2026-12-15T12:00:00Z",
                "data": {
                    "subscription_id": "sub_pc_1",
                    "product_id": product_id,
                    "currency": "USD",
                    "customer": {"customer_id": "cus_pc"},
                    "previous_billing_date": "2026-12-01T00:00:00Z",
                    "next_billing_date": "2027-01-01T00:00:00Z",
                },
            },
            msg_id=f"msg_pc_{product_id}",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            res = process_dodo_webhook_event(raw, hdrs, db)
        assert res["status"] == "processed"
        db.refresh(sub)
        assert sub.plan == expected_plan
        assert sub.billing_interval == expected_interval
        assert sub.amount_cents == expected_cents


def test_webhook_plan_changed_unknown_product_fails_closed(isolated_db):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        org, _, sub = _seed_org_and_user(
            db, plan="basic", status="active", provider="dodo", customer_id="cus_unk", subscription_id="sub_unk_1"
        )
        raw, hdrs = _sign_dodo(
            {
                "type": "subscription.plan_changed",
                "timestamp": "2026-12-15T12:00:00Z",
                "data": {
                    "subscription_id": "sub_unk_1",
                    "product_id": "pdt_unconfigured_evil",
                    "currency": "USD",
                },
            },
            msg_id="msg_pc_unknown",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            with pytest.raises(DodoWebhookCorrelationError, match="UNKNOWN_DODO_PRODUCT"):
                process_dodo_webhook_event(raw, hdrs, db)
        db.refresh(sub)
        assert sub.plan == "basic"
        assert sub.status == "active"


def test_webhook_pause_unpause_updated_and_audit_only_events(isolated_db):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        org, _, sub = _seed_org_and_user(
            db, plan="pro", status="active", provider="dodo", customer_id="cus_life", subscription_id="sub_life_1"
        )
        orig_end = datetime(2026, 12, 31, tzinfo=timezone.utc)
        sub.current_period_end = orig_end
        site = Website(
            id=uuid.uuid4(),
            organization_id=org.id,
            name="Life",
            domain="life.io",
            normalized_domain="life.io",
            status="active",
            monitoring_enabled=True,
            monitoring_frequency="daily",
        )
        db.add(site)
        db.flush()
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site.id,
            organization_id=org.id,
            enabled=True,
            status="active",
            frequency="daily",
            execution_state="idle",
            last_error=None,
        )
        db.add(mon)
        db.commit()

        # 1. subscription.paused pauses monitoring & preserves plan
        raw_p, hdr_p = _sign_dodo(
            {
                "type": "subscription.paused",
                "timestamp": "2026-12-15T12:00:00Z",
                "data": {"subscription_id": "sub_life_1", "status": "paused", "currency": "USD"},
            },
            msg_id="msg_pause_1",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            process_dodo_webhook_event(raw_p, hdr_p, db)
        db.refresh(sub)
        db.refresh(mon)
        assert sub.status == "paused"
        assert sub.plan == "pro"
        assert mon.enabled is False
        assert mon.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON

        # 2. subscription.unpaused restores active without inventing period end
        raw_u, hdr_u = _sign_dodo(
            {
                "type": "subscription.unpaused",
                "timestamp": "2026-12-15T12:05:00Z",
                "data": {"subscription_id": "sub_life_1", "status": "active", "currency": "USD"},
            },
            msg_id="msg_unpause_1",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            process_dodo_webhook_event(raw_u, hdr_u, db)
        db.refresh(sub)
        db.refresh(mon)
        assert sub.status == "active"
        assert sub.current_period_end.replace(tzinfo=timezone.utc) == orig_end
        assert mon.enabled is True

        # 3. Informational audit events (dunning, payment processing/cancelled, refund failed, payment method)
        for idx, (etype, payload_data) in enumerate(
            [
                ("dunning.started", {"subscription_id": "sub_life_1", "customer_id": "cus_life", "trigger_state": "on_hold"}),
                ("dunning.recovered", {"subscription_id": "sub_life_1", "customer_id": "cus_life", "status": "recovered"}),
                ("payment.processing", {"payment_id": "pay_proc_1", "subscription_id": "sub_life_1", "total_amount": 4900, "currency": "USD"}),
                ("payment.cancelled", {"payment_id": "pay_canc_1", "subscription_id": "sub_life_1", "currency": "USD"}),
                ("refund.failed", {"refund_id": "ref_fail_1", "payment_id": "pay_ok_1", "subscription_id": "sub_life_1", "currency": "USD"}),
                ("subscription.update_payment_method", {"subscription_id": "sub_life_1", "currency": "USD"}),
            ]
        ):
            raw_i, hdr_i = _sign_dodo(
                {"type": etype, "timestamp": f"2026-12-15T12:{10 + idx:02d}:00Z", "data": payload_data},
                msg_id=f"msg_info_{idx}",
            )
            with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
                r = process_dodo_webhook_event(raw_i, hdr_i, db)
            assert r["status"] == "processed"

        db.refresh(sub)
        assert sub.status == "active"
        assert sub.plan == "pro"
        # No premature payment or refund tx created by processing/cancelled/refund_failed
        assert db.execute(select(PaymentTransaction)).scalars().all() == []

        # 4. subscription.unpaused MUST NOT reactivate already canceled subscription
        sub.status = "canceled"
        sub.plan = "free"
        db.commit()
        raw_u2, hdr_u2 = _sign_dodo(
            {
                "type": "subscription.unpaused",
                "timestamp": "2026-12-15T12:30:00Z",
                "data": {"subscription_id": "sub_life_1", "currency": "USD"},
            },
            msg_id="msg_unpause_canceled",
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            res_u2 = process_dodo_webhook_event(raw_u2, hdr_u2, db)
        assert res_u2["status"] == "ignored"
        db.refresh(sub)
        assert sub.status == "canceled"
        assert sub.plan == "free"


def test_worker_reconcile_dodo_paused_and_product_plan_sync(isolated_db):
    with isolated_db() as db:
        org, _, sub = _seed_org_and_user(
            db, plan="basic", status="paused", provider="dodo", customer_id="cus_w1", subscription_id="sub_w1"
        )
        site = Website(
            id=uuid.uuid4(),
            organization_id=org.id,
            name="Worker",
            domain="worker.io",
            normalized_domain="worker.io",
            status="active",
            monitoring_enabled=False,
            monitoring_frequency="daily",
        )
        db.add(site)
        db.flush()
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site.id,
            organization_id=org.id,
            enabled=False,
            status="paused",
            frequency="daily",
            execution_state="idle",
            last_error=MONITORING_SUBSCRIPTION_PAUSED_REASON,
        )
        db.add(mon)
        db.commit()

        mock_client = MagicMock()
        mock_client.subscriptions.retrieve.return_value = SimpleNamespace(
            subscription_id="sub_w1",
            status="active",
            product_id="pdt_dodo_agency_y",
            customer=SimpleNamespace(customer_id="cus_w1"),
            currency="USD",
            recurring_pre_tax_amount=99000,
            cancel_at_next_billing_date=False,
            next_billing_date="2027-12-15T00:00:00Z",
            previous_billing_date="2026-12-15T00:00:00Z",
            metadata={},
        )
        dodo_provider = DodoPaymentProvider(client=mock_client)
        with patch("app.services.payment_providers.get_dodo_provider", return_value=dodo_provider), patch(
            "app.tasks.worker.get_sync_db", return_value=db
        ):
            # Call Celery task body directly with sync_db override via close no-op
            orig_close = db.close
            db.close = lambda: None
            try:
                res_w = reconcile_active_subscriptions_task()
                assert res_w["reconciled_count"] == 1
                db.refresh(sub)
                db.refresh(mon)
                assert sub.status == "active"
                assert sub.plan == "agency"
                assert sub.billing_interval == "year"
                assert sub.amount_cents == 99000
                assert mon.enabled is True

                # Remote transition -> paused pauses monitoring cleanly
                mock_client.subscriptions.retrieve.return_value = SimpleNamespace(
                    subscription_id="sub_w1",
                    status="paused",
                    product_id="pdt_dodo_agency_y",
                    customer=SimpleNamespace(customer_id="cus_w1"),
                    currency="USD",
                    recurring_pre_tax_amount=99000,
                    cancel_at_next_billing_date=False,
                    next_billing_date="2027-12-15T00:00:00Z",
                    previous_billing_date="2026-12-15T00:00:00Z",
                    metadata={},
                )
                res_p = reconcile_active_subscriptions_task()
                assert res_p["reconciled_count"] == 1
                db.refresh(sub)
                db.refresh(mon)
                assert sub.status == "paused"
                assert sub.plan == "agency"
                assert mon.enabled is False
            finally:
                db.close = orig_close


# ---------------------------------------------------------------------------
# PAY-2G: on_hold Cancellation Strictly for Dodo
# ---------------------------------------------------------------------------


def test_on_hold_cancellation_allowed_for_dodo_only_and_sdk_failure_preserves_state(isolated_db):
    with isolated_db() as db:
        org_dodo, user_dodo, sub_dodo = _seed_org_and_user(
            db, plan="pro", status="on_hold", provider="dodo", customer_id="cus_oh", subscription_id="sub_oh_1"
        )
        org_rzp, _, sub_rzp = _seed_org_and_user(
            db, plan="pro", status="on_hold", provider="razorpay", customer_id="cust_oh", subscription_id="sub_rzp_oh"
        )

        # 1. Razorpay/Stripe on_hold remains disallowed
        with pytest.raises(Exception) as exc_rzp:
            cancel_subscription_service(org_rzp, cancel_at_period_end=False, sync_db=db, subscription=sub_rzp)
        assert exc_rzp.value.status_code == 400

        # 2. Dodo SDK failure leaves sub untouched
        req = httpx.Request("PATCH", "https://api.dodopayments.com/subscriptions/sub_oh_1")
        mock_client = MagicMock()
        mock_client.subscriptions.update.side_effect = APIError("boom", request=req, body=None)
        dodo_provider = DodoPaymentProvider(client=mock_client)
        with patch("app.services.billing_service.get_payment_provider", return_value=dodo_provider):
            with pytest.raises(Exception) as exc_dodo:
                cancel_subscription_service(org_dodo, cancel_at_period_end=False, sync_db=db, subscription=sub_dodo)
            assert exc_dodo.value.status_code == 502
        db.refresh(sub_dodo)
        assert sub_dodo.status == "on_hold"
        assert sub_dodo.plan == "pro"

        # 3. Dodo SDK success on on_hold cancels immediately via API endpoint too
        mock_client.subscriptions.update.side_effect = None
        mock_client.subscriptions.update.return_value = SimpleNamespace(subscription_id="sub_oh_1", status="cancelled")
        from app.db.session import get_db

        fastapi_app.dependency_overrides[get_db] = _make_async_db_override(db)
        owner_ctx = AuthContext(
            user=user_dodo,
            organization=org_dodo,
            membership=OrganizationMember(id=uuid.uuid4(), organization_id=org_dodo.id, user_id=user_dodo.id, role="owner"),
            plan="pro",
            role="owner",
        )
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_ctx
        client = TestClient(fastapi_app)
        with patch("app.api.v1.billing.get_payment_provider", return_value=dodo_provider), patch(
            "app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")
        ):
            r = client.post("/api/v1/billing/cancel", json={"cancel_at_period_end": False})
        assert r.status_code == 200
        assert r.json()["status"] == "canceled"
        db.refresh(sub_dodo)
        assert sub_dodo.status == "canceled"
        assert sub_dodo.plan == "free"


# ---------------------------------------------------------------------------
# PAY-2H: Webhook Retry Recovery & Concurrent Duplicate Delivery
# ---------------------------------------------------------------------------


def test_webhook_retry_recovery_and_concurrent_duplicate_delivery(isolated_db):
    provider = DodoPaymentProvider(client=MagicMock())
    with isolated_db() as db:
        org, user, sub = _seed_org_and_user(db, plan="free", status="active", provider="stripe")

        raw_evt, hdr_evt = _sign_dodo(
            {
                "type": "subscription.active",
                "timestamp": "2026-12-15T13:00:00Z",
                "data": {
                    "subscription_id": "sub_retry_1",
                    "payment_id": "pay_retry_1",
                    "checkout_session_id": "cks_retry_1",
                    "product_id": "pdt_dodo_basic_m",
                    "currency": "USD",
                    "total_amount": 900,
                    "customer": {"customer_id": "cus_retry_1"},
                    "metadata": {"organization_id": str(org.id), "plan": "basic", "interval": "month"},
                },
            },
            msg_id="msg_retry_recover_1",
        )

        # Attempt 1: Missing CHECKOUT_INITIATED audit fails correlation -> ledger status='failed'
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            with pytest.raises(DodoWebhookCorrelationError, match="MISSING_CHECKOUT_RECORD"):
                process_dodo_webhook_event(raw_evt, hdr_evt, db)

        row_failed = db.execute(
            select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "msg_retry_recover_1")
        ).scalar_one()
        assert row_failed.processing_status == "failed"

        # Seed matching CHECKOUT_INITIATED audit and retry SAME webhook-id -> recovers cleanly
        db.add(
            AuditLog(
                organization_id=org.id,
                user_id=user.id,
                action="CHECKOUT_INITIATED",
                entity_type="CHECKOUT",
                entity_id="cks_retry_1",
                metadata_json={"provider": "dodo", "plan": "basic", "interval": "month", "currency": "usd", "amount_cents": 900},
            )
        )
        db.commit()

        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
            res_ok = process_dodo_webhook_event(raw_evt, hdr_evt, db)
        assert res_ok["status"] == "processed"
        db.refresh(row_failed)
        assert row_failed.processing_status == "processed"
        assert row_failed.attempt_count == 2

    # Concurrent duplicate webhook delivery against independent sessions on shared SQLite DB
    with isolated_db() as s0:
        org2, user2, _ = _seed_org_and_user(s0, plan="free", status="active", provider="stripe")
        s0.add(
            AuditLog(
                organization_id=org2.id,
                user_id=user2.id,
                action="CHECKOUT_INITIATED",
                entity_type="CHECKOUT",
                entity_id="cks_conc_1",
                metadata_json={"provider": "dodo", "plan": "pro", "interval": "month", "currency": "usd", "amount_cents": 4900},
            )
        )
        s0.commit()

    raw_c, hdr_c = _sign_dodo(
        {
            "type": "subscription.active",
            "timestamp": "2026-12-15T13:05:00Z",
            "data": {
                "subscription_id": "sub_conc_1",
                "payment_id": "pay_conc_1",
                "checkout_session_id": "cks_conc_1",
                "product_id": "pdt_dodo_pro_m",
                "currency": "USD",
                "total_amount": 4900,
                "customer": {"customer_id": "cus_conc_1"},
                "metadata": {"organization_id": str(org2.id), "plan": "pro", "interval": "month"},
            },
        },
        msg_id="msg_conc_dup_1",
    )

    def _worker():
        with isolated_db() as s:
            try:
                with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=provider):
                    return process_dodo_webhook_event(raw_c, hdr_c, s)
            except Exception as exc:
                return {"status": "error", "error": type(exc).__name__}

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [f.result() for f in [pool.submit(_worker), pool.submit(_worker)]]

    statuses = [o.get("status") for o in outcomes]
    assert "processed" in statuses
    assert all(st in ("processed", "ignored") for st in statuses)

    with isolated_db() as verify_db:
        txs = verify_db.execute(
            select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_conc_1")
        ).scalars().all()
        assert len(txs) == 1
