"""
SiteSecura MR-13 — Dodo Payments Provider Adapter Unit Tests
Verifies checkout session creation, error handling & secret redaction,
customer portal authorization, subscription retrieval/cancellation,
Standard Webhooks signature verification, and verified event normalization.
All SDK network calls are mocked; zero live API requests.
"""
import base64
import json
import uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from dodopayments import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from fastapi import HTTPException
from standardwebhooks import Webhook

from app.core.config import settings
from app.models.billing import Subscription
from app.models.user import Organization, User
from app.services.payment_providers.base import UnsupportedProviderOperationError
from app.services.payment_providers.dodo_provider import DodoPaymentProvider


TEST_WH_SECRET = "whsec_" + base64.b64encode(b"super-secret-unit-key-32-bytes!!").decode("ascii")


def _configure_dodo(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_secret_api_key_abc123")
    monkeypatch.setattr(settings, "DODO_WEBHOOK_SECRET", TEST_WH_SECRET)
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_MONTHLY", "pdt_basic_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_YEARLY", "pdt_basic_y")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_pro_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_YEARLY", "pdt_pro_y")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_MONTHLY", "pdt_agency_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_YEARLY", "pdt_agency_y")


def _make_org_user():
    org = Organization(id=uuid.uuid4(), name="Acme Global")
    user = User(id=uuid.uuid4(), email="buyer@acme.com", name="Global Buyer", role="owner")
    return org, user


def _make_httpx_response(status_code: int = 400) -> httpx.Response:
    req = httpx.Request("POST", "https://test.dodopayments.com/checkouts")
    return httpx.Response(status_code=status_code, request=req, json={"message": "error"})


def test_dodo_checkout_creation_success(monkeypatch):
    _configure_dodo(monkeypatch)
    org, user = _make_org_user()

    mock_client = MagicMock()
    mock_client.checkout_sessions.create.return_value = SimpleNamespace(
        session_id="cs_dodo_12345",
        checkout_url="https://checkout.dodopayments.com/session/cs_dodo_12345",
    )

    provider = DodoPaymentProvider(client=mock_client)
    res = provider.create_checkout_session(
        organization=org,
        user=user,
        plan_name="pro",
        interval="year",
        currency="usd",
        success_url="/billing/success?provider=dodo",
        cancel_url="/billing/cancel?provider=dodo",
    )

    assert res.provider == "dodo"
    assert res.plan == "pro"
    assert res.interval == "year"
    assert res.currency == "usd"
    assert res.amount == 49000
    assert res.session_id == "cs_dodo_12345"
    assert res.checkout_url == "https://checkout.dodopayments.com/session/cs_dodo_12345"

    kwargs = mock_client.checkout_sessions.create.call_args.kwargs
    assert kwargs["product_cart"] == [{"product_id": "pdt_pro_y", "quantity": 1}]
    assert kwargs["billing_currency"] == "USD"
    assert kwargs["customer"] == {"email": "buyer@acme.com", "name": "Global Buyer"}
    assert kwargs["metadata"]["organization_id"] == str(org.id)
    assert kwargs["metadata"]["plan"] == "pro"


def test_dodo_checkout_missing_product_mapping_fails(monkeypatch):
    _configure_dodo(monkeypatch)
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "")
    org, user = _make_org_user()
    provider = DodoPaymentProvider(client=MagicMock())

    with pytest.raises(HTTPException) as exc:
        provider.create_checkout_session(org, user, "pro", "month", "usd")
    assert exc.value.status_code == 500
    assert exc.value.detail["error"]["code"] == "DODO_PRODUCT_NOT_CONFIGURED"


def test_dodo_checkout_rejects_invalid_checkout_url(monkeypatch):
    _configure_dodo(monkeypatch)
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    org, user = _make_org_user()

    mock_client = MagicMock()
    mock_client.checkout_sessions.create.return_value = SimpleNamespace(
        session_id="cs_dodo_bad",
        checkout_url="javascript:alert(1)",
    )
    provider = DodoPaymentProvider(client=mock_client)

    with pytest.raises(HTTPException) as exc:
        provider.create_checkout_session(org, user, "basic", "month", "usd")
    assert exc.value.status_code == 502
    assert exc.value.detail["error"]["code"] == "INVALID_PROVIDER_RESPONSE"


@pytest.mark.parametrize(
    "exc_factory,expected_status,expected_code",
    [
        (lambda: APITimeoutError(request=httpx.Request("POST", "https://test.dodopayments.com")), 504, "DODO_TIMEOUT"),
        (
            lambda: AuthenticationError(
                message="Invalid dodo_test_secret_api_key_abc123",
                response=_make_httpx_response(401),
                body={"error": "invalid_key"},
            ),
            502,
            "DODO_AUTH_ERROR",
        ),
        (
            lambda: BadRequestError(
                message="Invalid product",
                response=_make_httpx_response(400),
                body={"error": "bad_request"},
            ),
            400,
            "DODO_INVALID_REQUEST",
        ),
        (
            lambda: RateLimitError(
                message="Rate limit",
                response=_make_httpx_response(429),
                body={"error": "rate_limit"},
            ),
            429,
            "DODO_RATE_LIMITED",
        ),
        (lambda: APIConnectionError(request=httpx.Request("POST", "https://test.dodopayments.com")), 502, "DODO_UNAVAILABLE"),
    ],
)
def test_dodo_sdk_error_translation_and_secret_redaction(monkeypatch, exc_factory, expected_status, expected_code):
    _configure_dodo(monkeypatch)
    org, user = _make_org_user()
    mock_client = MagicMock()
    mock_client.checkout_sessions.create.side_effect = exc_factory()

    provider = DodoPaymentProvider(client=mock_client)
    with pytest.raises(HTTPException) as exc:
        provider.create_checkout_session(org, user, "basic", "month", "usd")

    assert exc.value.status_code == expected_status
    assert exc.value.detail["error"]["code"] == expected_code
    assert "dodo_test_secret_api_key_abc123" not in str(exc.value.detail)


def test_dodo_customer_portal_authorization(monkeypatch):
    _configure_dodo(monkeypatch)
    org, _ = _make_org_user()
    other_org = Organization(id=uuid.uuid4(), name="Other Org")

    mock_client = MagicMock()
    mock_client.customers.customer_portal.create.return_value = SimpleNamespace(
        link="https://customer.dodopayments.com/portal/sess_123"
    )
    provider = DodoPaymentProvider(client=mock_client)

    sub = Subscription(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider="dodo",
        provider_customer_id="cus_dodo_123",
        plan="pro",
        status="active",
    )

    portal_url = provider.create_customer_portal_session(org, "/dashboard/billing", subscription=sub)
    assert portal_url == "https://customer.dodopayments.com/portal/sess_123"
    mock_client.customers.customer_portal.create.assert_called_once()

    # Cross-tenant subscription rejected
    with pytest.raises(HTTPException) as exc_forbidden:
        provider.create_customer_portal_session(other_org, "/dashboard/billing", subscription=sub)
    assert exc_forbidden.value.status_code == 403

    # Missing customer ID rejected
    sub_no_cust = Subscription(id=uuid.uuid4(), organization_id=org.id, provider="dodo", plan="pro", status="active")
    with pytest.raises(HTTPException) as exc_missing:
        provider.create_customer_portal_session(org, "/dashboard/billing", subscription=sub_no_cust)
    assert exc_missing.value.status_code == 400


def test_dodo_subscription_cancellation_and_idempotency(monkeypatch):
    _configure_dodo(monkeypatch)
    org, _ = _make_org_user()
    mock_client = MagicMock()
    provider = DodoPaymentProvider(client=mock_client)

    sub = Subscription(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider="dodo",
        provider_subscription_id="sub_dodo_999",
        plan="pro",
        status="active",
        cancel_at_period_end=False,
    )

    assert provider.cancel_subscription(sub, cancel_at_period_end=True) is True
    assert sub.cancel_at_period_end is True
    mock_client.subscriptions.update.assert_called_with("sub_dodo_999", cancel_at_next_billing_date=True)

    # API failure must NOT mutate local state
    sub.cancel_at_period_end = False
    mock_client.subscriptions.update.side_effect = APIConnectionError(
        request=httpx.Request("PATCH", "https://test.dodopayments.com/subscriptions/sub_dodo_999")
    )
    with pytest.raises(HTTPException) as exc:
        provider.cancel_subscription(sub, cancel_at_period_end=False)
    assert exc.value.status_code == 502
    assert sub.status == "active"
    assert sub.plan == "pro"

    # Already canceled returns True idempotently without calling provider
    mock_client.reset_mock()
    sub.status = "canceled"
    assert provider.cancel_subscription(sub, cancel_at_period_end=True) is True
    mock_client.subscriptions.update.assert_not_called()


def test_dodo_retrieve_subscription_and_checkout_session(monkeypatch):
    _configure_dodo(monkeypatch)
    mock_client = MagicMock()
    mock_client.subscriptions.retrieve.return_value = SimpleNamespace(
        subscription_id="sub_dodo_123",
        status="active",
        product_id="pdt_pro_m",
        customer=SimpleNamespace(customer_id="cus_dodo_1"),
        currency="USD",
        recurring_pre_tax_amount=4900,
        cancel_at_next_billing_date=False,
        next_billing_date="2026-12-31T00:00:00Z",
        previous_billing_date="2026-12-01T00:00:00Z",
        metadata={"plan": "pro"},
    )
    mock_client.checkout_sessions.retrieve.return_value = SimpleNamespace(
        id="cs_dodo_1",
        payment_id="pay_dodo_1",
        payment_status="succeeded",
        customer_email="buyer@acme.com",
        customer_name="Global Buyer",
        created_at="2026-12-07T00:00:00Z",
    )

    provider = DodoPaymentProvider(client=mock_client)
    sub_data = provider.retrieve_subscription("sub_dodo_123")
    assert sub_data["subscription_id"] == "sub_dodo_123"
    assert sub_data["customer_id"] == "cus_dodo_1"
    assert sub_data["recurring_pre_tax_amount"] == 4900

    sess_data = provider.retrieve_checkout_session("cs_dodo_1")
    assert sess_data["payment_status"] == "succeeded"
    assert sess_data["payment_id"] == "pay_dodo_1"


def test_dodo_standard_webhook_verification_and_security_guards(monkeypatch):
    _configure_dodo(monkeypatch)
    provider = DodoPaymentProvider(client=MagicMock())

    event_obj = {"type": "payment.succeeded", "data": {"payment_id": "pay_1", "total_amount": 4900, "currency": "USD"}}
    raw_bytes = json.dumps(event_obj).encode("utf-8")

    now_dt = datetime.now(timezone.utc)
    msg_id = "msg_valid_001"
    wh = Webhook(TEST_WH_SECRET)
    sig = wh.sign(msg_id, now_dt, raw_bytes.decode("utf-8"))

    # Case-insensitive headers pass
    verified = provider.verify_webhook_signature(
        raw_bytes,
        headers={
            "Webhook-Id": msg_id,
            "Webhook-Timestamp": str(int(now_dt.timestamp())),
            "Webhook-Signature": sig,
        },
    )
    assert verified["type"] == "payment.succeeded"

    # Tampered raw bytes (e.g., extra space simulating altered/re-serialized JSON) must fail
    tampered_bytes = raw_bytes + b" "
    with pytest.raises(ValueError):
        provider.verify_webhook_signature(
            tampered_bytes,
            headers={
                "webhook-id": msg_id,
                "webhook-timestamp": str(int(now_dt.timestamp())),
                "webhook-signature": sig,
            },
        )

    # Invalid signature fails without leaking secret
    with pytest.raises(ValueError) as exc_bad_sig:
        provider.verify_webhook_signature(
            raw_bytes,
            headers={
                "webhook-id": msg_id,
                "webhook-timestamp": str(int(now_dt.timestamp())),
                "webhook-signature": "v1,invalidsignature==",
            },
        )
    assert TEST_WH_SECRET not in str(exc_bad_sig.value)

    # Missing header fails
    with pytest.raises(ValueError, match="Missing required Standard Webhooks headers"):
        provider.verify_webhook_signature(
            raw_bytes,
            headers={"webhook-id": msg_id, "webhook-timestamp": str(int(now_dt.timestamp()))},
        )

    # Expired timestamp (>10 minutes old) fails
    old_dt = now_dt - timedelta(minutes=10)
    old_sig = wh.sign(msg_id, old_dt, raw_bytes.decode("utf-8"))
    with pytest.raises(ValueError):
        provider.verify_webhook_signature(
            raw_bytes,
            headers={
                "webhook-id": msg_id,
                "webhook-timestamp": str(int(old_dt.timestamp())),
                "webhook-signature": old_sig,
            },
        )

    # Missing webhook secret fails closed
    monkeypatch.setattr(settings, "DODO_WEBHOOK_SECRET", "")
    with pytest.raises(ValueError, match="not configured"):
        provider.verify_webhook_signature(
            raw_bytes,
            headers={
                "webhook-id": msg_id,
                "webhook-timestamp": str(int(now_dt.timestamp())),
                "webhook-signature": sig,
            },
        )


def test_dodo_webhook_event_normalization_and_unknown_guard():
    provider = DodoPaymentProvider(client=MagicMock())
    sync_db = MagicMock()
    org_id = uuid.uuid4()

    active_ev = provider.normalize_webhook_event(
        {
            "type": "subscription.active",
            "data": {
                "subscription_id": "sub_dodo_1",
                "payment_id": "pay_dodo_1",
                "currency": "USD",
                "recurring_pre_tax_amount": 4900,
                "customer": {"customer_id": "cus_1"},
                "previous_billing_date": "2026-12-01T00:00:00Z",
                "next_billing_date": "2027-01-01T00:00:00Z",
                "cancel_at_next_billing_date": False,
                "metadata": {"organization_id": str(org_id), "plan": "pro", "interval": "month"},
            },
        },
        sync_db,
    )
    assert active_ev.event_type == "subscription_activated"
    assert active_ev.status == "active"
    assert active_ev.organization_id == org_id
    assert active_ev.amount == 4900

    renewed_ev = provider.normalize_webhook_event(
        {
            "type": "subscription.renewed",
            "data": {
                "subscription_id": "sub_dodo_1",
                "payment_id": "pay_dodo_2",
                "currency": "USD",
                "recurring_pre_tax_amount": 4900,
                "customer": {"customer_id": "cus_1"},
                "metadata": {"organization_id": str(org_id), "plan": "pro", "interval": "month"},
            },
        },
        sync_db,
    )
    assert renewed_ev.event_type == "subscription_renewed"
    assert renewed_ev.status == "active"

    refund_ev = provider.normalize_webhook_event(
        {
            "type": "refund.succeeded",
            "data": {
                "refund_id": "ref_dodo_1",
                "payment_id": "pay_dodo_2",
                "currency": "USD",
                "amount": 4900,
                "customer": {"customer_id": "cus_1"},
                "metadata": {"organization_id": str(org_id)},
            },
        },
        sync_db,
    )
    assert refund_ev.event_type == "refund_succeeded"
    assert refund_ev.status == "refunded"

    # Unknown event must never be treated as active or paid
    unknown_ev = provider.normalize_webhook_event(
        {"type": "custom.unknown.event", "data": {"metadata": {"organization_id": str(org_id)}}},
        sync_db,
    )
    assert unknown_ev.event_type == "unsupported"
    assert unknown_ev.status == "ignored"

    # Malformed payload raises ValueError
    with pytest.raises(ValueError):
        provider.normalize_webhook_event({"data": {}}, sync_db)

    # Unsupported checkout callback verification explicitly raises UnsupportedProviderOperationError
    with pytest.raises(UnsupportedProviderOperationError):
        provider.verify_checkout_signature("pay_1", "sub_1", "sig_1")
