"""
SiteSecura MR-13 — Payment Provider Routing, Validation & Compatibility Tests
Verifies strict currency-to-provider routing, fail-closed disabled states,
startup payment config validation, schema constraints, and legacy Stripe preservation.
All external SDKs are mocked; zero live API calls or secrets.
"""
import pytest
from pydantic import ValidationError
from fastapi import HTTPException

from app.core.config import Settings, settings
from app.schemas.shared import CreateCheckoutRequest
from app.services.payment_providers import (
    DodoPaymentProvider,
    RazorpayPaymentProvider,
    StripePaymentProvider,
    UnsupportedProviderOperationError,
    get_payment_provider,
)


def _enable_dodo_test_mode(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_unit_test_secret_key")
    monkeypatch.setattr(settings, "DODO_WEBHOOK_SECRET", "whsec_dGVzdF9zZWNyZXRfMTIzNDU2Nzg5MDEyMzQ1Ng==")


def test_inr_selects_razorpay(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    prov = get_payment_provider(currency="inr")
    assert isinstance(prov, RazorpayPaymentProvider)
    assert prov.get_provider_name() == "razorpay"

    prov_explicit = get_payment_provider(provider_name="razorpay", currency="inr")
    assert isinstance(prov_explicit, RazorpayPaymentProvider)


def test_usd_selects_dodo_when_enabled(monkeypatch):
    _enable_dodo_test_mode(monkeypatch)
    prov = get_payment_provider(currency="usd")
    assert isinstance(prov, DodoPaymentProvider)
    assert prov.get_provider_name() == "dodo"

    prov_explicit = get_payment_provider(provider_name="dodo", currency="usd")
    assert isinstance(prov_explicit, DodoPaymentProvider)


@pytest.mark.parametrize(
    "provider_name,currency",
    [
        ("dodo", "inr"),
        ("razorpay", "usd"),
        ("stripe", "inr"),
    ],
)
def test_provider_currency_mismatch_rejected(monkeypatch, provider_name, currency):
    _enable_dodo_test_mode(monkeypatch)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)
    with pytest.raises(HTTPException) as exc:
        get_payment_provider(provider_name=provider_name, currency=currency)
    assert exc.value.status_code == 400
    assert exc.value.detail["error"]["code"] == "CURRENCY_PROVIDER_MISMATCH"


@pytest.mark.parametrize("bad_currency", ["eur", "gbp", "", "jpy"])
def test_unknown_currency_rejected(bad_currency):
    with pytest.raises(HTTPException) as exc:
        get_payment_provider(currency=bad_currency)
    assert exc.value.status_code == 400
    assert exc.value.detail["error"]["code"] == "UNSUPPORTED_CURRENCY"


def test_disabled_dodo_fails_closed_no_fallback(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_DODO", False)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)

    with pytest.raises(HTTPException) as exc:
        get_payment_provider(currency="usd")
    assert exc.value.status_code == 503
    assert exc.value.detail["error"]["code"] == "DODO_DISABLED"


def test_missing_dodo_credentials_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_API_KEY", None)

    with pytest.raises(HTTPException) as exc:
        get_payment_provider(currency="usd")
    assert exc.value.status_code == 503
    assert exc.value.detail["error"]["code"] == "PAYMENT_NOT_CONFIGURED"


def test_disabled_razorpay_fails_closed_no_fallback(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", False)
    _enable_dodo_test_mode(monkeypatch)

    with pytest.raises(HTTPException) as exc:
        get_payment_provider(currency="inr")
    assert exc.value.status_code == 503
    assert exc.value.detail["error"]["code"] == "RAZORPAY_DISABLED"


def test_missing_razorpay_credentials_fail_in_production(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_placeholder_key")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "")

    with pytest.raises(HTTPException) as exc:
        get_payment_provider(currency="inr")
    assert exc.value.status_code == 503
    assert exc.value.detail["error"]["code"] == "PAYMENT_NOT_CONFIGURED"


def test_legacy_stripe_compatibility_preserved(monkeypatch):
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)
    prov = get_payment_provider(provider_name="stripe")
    assert isinstance(prov, StripePaymentProvider)

    prov_usd = get_payment_provider(provider_name="stripe", currency="usd")
    assert isinstance(prov_usd, StripePaymentProvider)

    monkeypatch.setattr(settings, "ENABLE_STRIPE", False)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    with pytest.raises(HTTPException) as exc:
        get_payment_provider(provider_name="stripe")
    assert exc.value.status_code == 503
    assert exc.value.detail["error"]["code"] == "STRIPE_DISABLED"


def test_unsupported_operations_fail_explicitly():
    dodo = DodoPaymentProvider()
    stripe_prov = StripePaymentProvider()
    rzp = RazorpayPaymentProvider()

    with pytest.raises(UnsupportedProviderOperationError):
        dodo.verify_checkout_signature("pay_1", "sub_1", "sig_1")

    with pytest.raises(UnsupportedProviderOperationError):
        stripe_prov.verify_checkout_signature("pay_1", "sub_1", "sig_1")

    with pytest.raises(UnsupportedProviderOperationError):
        rzp.retrieve_subscription("sub_1")


def test_checkout_request_schema_routing_validation():
    req_inr = CreateCheckoutRequest(plan="basic", interval="month", currency="INR")
    assert req_inr.currency == "inr"

    req_usd_dodo = CreateCheckoutRequest(plan="pro", interval="yearly", currency="usd", provider="dodo")
    assert req_usd_dodo.currency == "usd"
    assert req_usd_dodo.provider == "dodo"

    with pytest.raises(ValidationError):
        CreateCheckoutRequest(plan="pro", interval="month", currency="inr", provider="dodo")

    with pytest.raises(ValidationError):
        CreateCheckoutRequest(plan="pro", interval="month", currency="usd", provider="razorpay")

    with pytest.raises(ValidationError):
        CreateCheckoutRequest(plan="pro", interval="month", currency="eur")


def test_config_validation_for_dodo_and_environment_modes():
    # Disabled Dodo does not fail unrelated Razorpay or dev config
    dev_cfg = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        ENABLE_DODO=False,
        DODO_API_KEY=None,
    )
    assert dev_cfg.validate_payment_configuration() == []

    # Enabled Dodo with missing credentials/products fails clearly without printing secrets
    bad_dodo = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        ENABLE_DODO=True,
        DODO_ENVIRONMENT="test_mode",
        DODO_API_KEY="my_super_secret_dodo_api_key_value",
        DODO_WEBHOOK_SECRET="",
    )
    with pytest.raises(ValueError) as exc:
        bad_dodo.validate_payment_configuration()
    msg = str(exc.value)
    assert "DODO_WEBHOOK_SECRET" in msg
    assert "DODO_PRODUCT_BASIC_MONTHLY" in msg
    assert "my_super_secret_dodo_api_key_value" not in msg

    # Production with DODO_ENVIRONMENT='test_mode' fails fast
    prod_test_dodo = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        ENABLE_DODO=True,
        DODO_ENVIRONMENT="test_mode",
        DODO_API_KEY="dodo_live_real_key_123456",
        DODO_WEBHOOK_SECRET="whsec_live_real_secret_123456",
        DODO_PRODUCT_BASIC_MONTHLY="pdt_1",
        DODO_PRODUCT_BASIC_YEARLY="pdt_2",
        DODO_PRODUCT_PRO_MONTHLY="pdt_3",
        DODO_PRODUCT_PRO_YEARLY="pdt_4",
        DODO_PRODUCT_AGENCY_MONTHLY="pdt_5",
        DODO_PRODUCT_AGENCY_YEARLY="pdt_6",
    )
    with pytest.raises(ValueError, match="DODO_ENVIRONMENT must be 'live_mode'"):
        prod_test_dodo.validate_payment_configuration()

    # Non-production with DODO_ENVIRONMENT='live_mode' fails fast
    dev_live_dodo = Settings(
        _env_file=None,
        ENVIRONMENT="development",
        ENABLE_DODO=True,
        DODO_ENVIRONMENT="live_mode",
        DODO_API_KEY="dodo_live_key_123456",
        DODO_WEBHOOK_SECRET="whsec_live_secret_123456",
        DODO_PRODUCT_BASIC_MONTHLY="pdt_1",
        DODO_PRODUCT_BASIC_YEARLY="pdt_2",
        DODO_PRODUCT_PRO_MONTHLY="pdt_3",
        DODO_PRODUCT_PRO_YEARLY="pdt_4",
        DODO_PRODUCT_AGENCY_MONTHLY="pdt_5",
        DODO_PRODUCT_AGENCY_YEARLY="pdt_6",
    )
    with pytest.raises(ValueError, match="cannot be 'live_mode' outside production"):
        dev_live_dodo.validate_payment_configuration()
