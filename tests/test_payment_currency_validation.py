"""
SiteSecura MR-13 — Authoritative Pricing & Currency Validation Tests
Verifies backend-authoritative INR and USD pricing, interval validation,
strict rejection of unknown currencies, plan/provider product mapping,
and tamper resistance against client-supplied amounts/product IDs.
"""
import uuid
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.core.pricing import (
    normalize_currency,
    normalize_interval,
    resolve_provider_plan_id,
    resolve_trusted_pricing,
)
from app.models.user import Organization, User
from app.services.billing_service import create_checkout_session


def test_inr_pricing_unchanged():
    basic_m = resolve_trusted_pricing("basic", "month", "inr")
    basic_y = resolve_trusted_pricing("basic", "year", "inr")
    pro_m = resolve_trusted_pricing("pro", "month", "inr")
    pro_y = resolve_trusted_pricing("pro", "year", "inr")
    agency_m = resolve_trusted_pricing("agency", "month", "inr")
    agency_y = resolve_trusted_pricing("agency", "year", "inr")

    assert basic_m.amount_subunits == 79900
    assert basic_y.amount_subunits == 799000
    assert pro_m.amount_subunits == 399900
    assert pro_y.amount_subunits == 3999000
    assert agency_m.amount_subunits == 799900
    assert agency_y.amount_subunits == 7999000


def test_usd_pricing_mapping():
    basic_m = resolve_trusted_pricing("basic", "month", "usd")
    basic_y = resolve_trusted_pricing("basic", "year", "usd")
    pro_m = resolve_trusted_pricing("pro", "month", "usd")
    pro_y = resolve_trusted_pricing("pro", "year", "usd")
    agency_m = resolve_trusted_pricing("agency", "month", "usd")
    agency_y = resolve_trusted_pricing("agency", "year", "usd")

    assert basic_m.amount_subunits == 900
    assert basic_y.amount_subunits == 9000
    assert pro_m.amount_subunits == 4900
    assert pro_y.amount_subunits == 49000
    assert agency_m.amount_subunits == 9900
    assert agency_y.amount_subunits == 99000


def test_interval_validation():
    assert normalize_interval("month") == "month"
    assert normalize_interval("monthly") == "month"
    assert normalize_interval("year") == "year"
    assert normalize_interval("yearly") == "year"
    assert normalize_interval("annual") == "year"

    for invalid_int in ("weekly", "daily", "", "quarter"):
        with pytest.raises(HTTPException) as exc:
            normalize_interval(invalid_int)
        assert exc.value.status_code == 400
        assert exc.value.detail["error"]["code"] == "INVALID_BILLING_INTERVAL"


def test_unknown_currency_rejected_not_coerced_to_inr():
    assert normalize_currency("INR") == "inr"
    assert normalize_currency("USD") == "usd"

    for bad in ("eur", "gbp", "cad", "", "unknown"):
        with pytest.raises(HTTPException) as exc:
            normalize_currency(bad)
        assert exc.value.status_code == 400
        assert exc.value.detail["error"]["code"] == "UNSUPPORTED_CURRENCY"

    with pytest.raises(HTTPException) as exc_none:
        normalize_currency(None, strict=True)
    assert exc_none.value.status_code == 400

    with pytest.raises(HTTPException):
        resolve_trusted_pricing("pro", "month", "eur")


def test_unknown_plan_rejected():
    for bad_plan in ("enterprise", "admin", ""):
        with pytest.raises(HTTPException) as exc:
            resolve_trusted_pricing(bad_plan, "month", "usd")
        assert exc.value.status_code == 400
        assert exc.value.detail["error"]["code"] == "INVALID_PLAN"


def test_provider_product_id_mapping_and_tamper_resistance(monkeypatch):
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_MONTHLY", "pdt_dodo_b_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_YEARLY", "pdt_dodo_a_y")

    assert resolve_provider_plan_id("basic", "month", "usd", "dodo") == "pdt_dodo_b_m"
    assert resolve_provider_plan_id("agency", "year", "usd", "dodo") == "pdt_dodo_a_y"
    assert resolve_provider_plan_id("pro", "month", "inr", "razorpay") == settings.RAZORPAY_PLAN_PRO_MONTHLY
    assert resolve_provider_plan_id("basic", "month", "usd", "stripe") == settings.STRIPE_BASIC_PRICE_ID

    with pytest.raises(HTTPException) as exc:
        resolve_provider_plan_id("pro", "month", "inr", "dodo")
    assert exc.value.status_code == 400
    assert exc.value.detail["error"]["code"] == "CURRENCY_PROVIDER_MISMATCH"

    with pytest.raises(HTTPException) as exc_rzp:
        resolve_provider_plan_id("pro", "month", "usd", "razorpay")
    assert exc_rzp.value.status_code == 400
    assert exc_rzp.value.detail["error"]["code"] == "CURRENCY_PROVIDER_MISMATCH"


def test_checkout_ignores_client_amount_or_product_id(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_placeholder_unit")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "")

    org = Organization(id=uuid.uuid4(), name="Test India")
    user = User(id=uuid.uuid4(), email="owner@test.in", role="owner")

    # Even if an API payload includes extra tampered fields, CreateCheckoutRequest ignores them
    from app.schemas.shared import CreateCheckoutRequest

    parsed = CreateCheckoutRequest.model_validate(
        {"plan": "pro", "interval": "month", "currency": "inr", "amount": 1, "product_id": "pdt_evil"}
    )
    assert not hasattr(parsed, "amount")
    assert not hasattr(parsed, "product_id")

    res = create_checkout_session(org, user, parsed.plan, parsed.interval, currency=parsed.currency)
    assert res["amount"] == 399900
    assert res["currency"] == "inr"
    assert res["provider"] == "razorpay"
