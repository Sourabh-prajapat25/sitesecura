"""
Scanly API - Payment Providers Factory & Module Exports
Enforces strict currency-to-provider routing:
  - INR -> Razorpay
  - USD -> Dodo Payments (when enabled; fails closed with 503 if disabled/unconfigured)
  - Legacy Stripe compatibility is preserved ONLY via explicit provider='stripe' paths
    for existing historical subscriptions and transitional local compatibility.
No cross-currency fallbacks are ever permitted.
"""
from typing import Optional
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.pricing import normalize_currency
from app.services.payment_providers.base import (
    PaymentProvider,
    CheckoutSessionResult,
    NormalizedSubscriptionEvent,
    UnsupportedProviderOperationError,
    normalize_webhook_headers,
)
from app.services.payment_providers.stripe_provider import StripePaymentProvider
from app.services.payment_providers.razorpay_provider import RazorpayPaymentProvider
from app.services.payment_providers.dodo_provider import DodoPaymentProvider, _is_missing_or_placeholder

_stripe_instance: Optional[StripePaymentProvider] = None
_razorpay_instance: Optional[RazorpayPaymentProvider] = None
_dodo_instance: Optional[DodoPaymentProvider] = None

SUPPORTED_ROUTING_PROVIDERS = ("razorpay", "dodo", "stripe")


def get_stripe_provider() -> StripePaymentProvider:
    global _stripe_instance
    if _stripe_instance is None:
        _stripe_instance = StripePaymentProvider()
    return _stripe_instance


def get_razorpay_provider() -> RazorpayPaymentProvider:
    global _razorpay_instance
    if _razorpay_instance is None:
        _razorpay_instance = RazorpayPaymentProvider()
    return _razorpay_instance


def get_dodo_provider() -> DodoPaymentProvider:
    global _dodo_instance
    if _dodo_instance is None:
        _dodo_instance = DodoPaymentProvider()
    return _dodo_instance


def _validate_razorpay_available() -> RazorpayPaymentProvider:
    if not settings.ENABLE_RAZORPAY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "RAZORPAY_DISABLED", "message": "Razorpay payments are currently disabled."}},
        )
    if settings.ENVIRONMENT.lower() in ("production", "prod"):
        if _is_missing_or_placeholder(settings.RAZORPAY_KEY_ID) or _is_missing_or_placeholder(settings.RAZORPAY_KEY_SECRET):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Razorpay payment credentials are not configured."}},
            )
    return get_razorpay_provider()


def _validate_dodo_available() -> DodoPaymentProvider:
    if not settings.ENABLE_DODO:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "DODO_DISABLED", "message": "Dodo Payments gateway is currently disabled."}},
        )
    if _is_missing_or_placeholder(settings.DODO_API_KEY):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Dodo Payments credentials are not configured."}},
        )
    dodo = get_dodo_provider()
    dodo._resolve_dodo_environment()
    return dodo


def _validate_stripe_available() -> StripePaymentProvider:
    if not settings.ENABLE_STRIPE:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "STRIPE_DISABLED", "message": "Legacy Stripe gateway is disabled."}},
        )
    return get_stripe_provider()


def get_cancellation_provider(
    provider_name: Optional[str],
    subscription: Optional[object] = None,
) -> PaymentProvider:
    """
    Resolves the payment provider adapter strictly for cancelling an EXISTING subscription.
    Allows draining/cancelling existing active subscriptions when a gateway's new-checkout flag
    (`ENABLE_DODO` / `ENABLE_RAZORPAY` / `ENABLE_STRIPE`) is disabled, while failing closed
    with HTTP 503 if real non-mock gateway credentials are missing/unconfigured.
    """
    prov_norm = (provider_name or "").strip().lower()
    is_non_dev = settings.ENVIRONMENT.lower() in ("production", "prod", "staging")
    sub_ref = ""
    if subscription is not None:
        sub_ref = (
            getattr(subscription, "provider_subscription_id", None)
            or getattr(subscription, "razorpay_subscription_id", None)
            or getattr(subscription, "stripe_subscription_id", None)
            or ""
        ).strip()
    is_mock_ref = sub_ref.startswith(("sub_mock_", "cs_mock_"))

    if prov_norm == "dodo":
        dodo = get_dodo_provider()
        if getattr(dodo, "_client", None) is None:
            if _is_missing_or_placeholder(settings.DODO_API_KEY):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Dodo Payments credentials are not configured; gateway cancellation unavailable."}},
                )
            dodo._resolve_dodo_environment()
        return dodo

    if prov_norm == "razorpay":
        rzp = get_razorpay_provider()
        if getattr(rzp, "_client", None) is None and (is_non_dev or not is_mock_ref):
            if _is_missing_or_placeholder(settings.RAZORPAY_KEY_ID) or _is_missing_or_placeholder(settings.RAZORPAY_KEY_SECRET):
                if is_non_dev:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Razorpay payment credentials are not configured; gateway cancellation unavailable."}},
                    )
        return rzp

    if prov_norm == "stripe":
        stripe_prov = get_stripe_provider()
        if is_non_dev and (_is_missing_or_placeholder(settings.STRIPE_SECRET_KEY) or is_mock_ref):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Stripe payment credentials are not configured; gateway cancellation unavailable."}},
            )
        return stripe_prov

    return get_payment_provider(prov_norm)


def get_payment_provider(
    provider_name: Optional[str] = None,
    currency: Optional[str] = None,
) -> PaymentProvider:
    """
    Strictly resolves the payment provider according to currency and explicit compatibility constraints.
      - currency='inr' -> 'razorpay' (rejects provider='dodo' or 'stripe' with 400)
      - currency='usd' -> 'dodo' (rejects provider='razorpay' with 400; allows explicit 'stripe' only for legacy compat)
      - Unknown currencies or unknown providers -> HTTP 400
      - Disabled or unconfigured target gateway -> HTTP 503 (never falls back across currencies)
    """
    prov_norm: Optional[str] = None
    if provider_name is not None and str(provider_name).strip():
        prov_norm = str(provider_name).strip().lower()
        if prov_norm not in SUPPORTED_ROUTING_PROVIDERS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "UNKNOWN_PAYMENT_PROVIDER", "message": f"Payment provider '{provider_name}' is not supported."}},
            )

    curr_norm: Optional[str] = None
    if currency is not None:
        curr_norm = normalize_currency(currency, strict=True)

    target: Optional[str] = None

    if curr_norm == "inr":
        if prov_norm and prov_norm != "razorpay":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "CURRENCY_PROVIDER_MISMATCH", "message": f"Currency 'inr' cannot use provider '{prov_norm}'; INR requires 'razorpay'."}},
            )
        target = "razorpay"

    elif curr_norm == "usd":
        if prov_norm == "razorpay":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "CURRENCY_PROVIDER_MISMATCH", "message": "Currency 'usd' cannot use provider 'razorpay'; USD requires 'dodo'."}},
            )
        if prov_norm == "stripe":
            # Explicit legacy compatibility path for historical Stripe USD records
            target = "stripe"
        else:
            target = "dodo"

    elif prov_norm:
        target = prov_norm
    else:
        target = (settings.DEFAULT_PAYMENT_PROVIDER or "razorpay").strip().lower()

    if target == "razorpay":
        return _validate_razorpay_available()
    elif target == "dodo":
        return _validate_dodo_available()
    elif target == "stripe":
        return _validate_stripe_available()

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"error": {"code": "UNKNOWN_PAYMENT_PROVIDER", "message": f"Payment provider '{target}' is not supported."}},
    )


def resolve_provider_for_currency(currency: Optional[str]) -> str:
    """
    Single authoritative currency -> provider policy resolver for customer billing:
      - INR -> razorpay
      - USD -> dodo
      - Anything else -> HTTP 400 UNSUPPORTED_CURRENCY
    Legacy Stripe is never selected by normal customer currency routing.
    """
    curr_norm = normalize_currency(currency, strict=True)
    if curr_norm == "inr":
        return "razorpay"
    if curr_norm == "usd":
        return "dodo"
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"error": {"code": "UNSUPPORTED_CURRENCY", "message": f"Currency '{currency}' is not supported."}},
    )


def resolve_payment_provider(
    currency: str,
    provider_name: Optional[str] = None,
) -> PaymentProvider:
    """
    Resolves and availability-checks the customer payment provider strictly from currency.
    Rejects untrusted frontend provider values that conflict with the currency policy
    (including legacy 'stripe' on customer checkout) and never falls back across gateways.
    """
    expected_provider = resolve_provider_for_currency(currency)
    if provider_name is not None and str(provider_name).strip():
        prov_norm = str(provider_name).strip().lower()
        if prov_norm == "stripe":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "LEGACY_PROVIDER_UNSUPPORTED",
                        "message": f"Legacy provider 'stripe' is disabled for customer checkout; currency '{normalize_currency(currency, strict=True)}' requires '{expected_provider}'.",
                    }
                },
            )
        if prov_norm != expected_provider:
            curr_norm = normalize_currency(currency, strict=True)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "CURRENCY_PROVIDER_MISMATCH",
                        "message": f"Currency '{curr_norm}' requires provider '{expected_provider}', not '{prov_norm}'.",
                    }
                },
            )
    if expected_provider == "razorpay":
        return _validate_razorpay_available()
    return _validate_dodo_available()


__all__ = [
    "PaymentProvider",
    "CheckoutSessionResult",
    "NormalizedSubscriptionEvent",
    "UnsupportedProviderOperationError",
    "normalize_webhook_headers",
    "StripePaymentProvider",
    "RazorpayPaymentProvider",
    "DodoPaymentProvider",
    "resolve_provider_for_currency",
    "resolve_payment_provider",
    "get_payment_provider",
    "get_cancellation_provider",
    "get_stripe_provider",
    "get_razorpay_provider",
    "get_dodo_provider",
]
