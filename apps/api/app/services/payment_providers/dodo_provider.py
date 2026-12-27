"""
Scanly API - Dodo Payments Provider Implementation
Implements PaymentProvider interface for USD international subscriptions via dodopayments SDK
and Standard Webhooks signature verification.
"""
import logging
import re
import uuid
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Mapping, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlparse, urlsplit, urlunsplit

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
import dodopayments
from dodopayments import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    DodoPayments,
    DodoPaymentsError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
    UnprocessableEntityError,
)
from standardwebhooks import Webhook, WebhookVerificationError

from app.core.config import settings
from app.core.pricing import (
    normalize_currency,
    resolve_provider_plan_id,
    resolve_trusted_pricing,
)
from app.models.billing import Subscription
from app.models.user import Organization, User
from app.services.payment_providers.base import (
    CheckoutSessionResult,
    NormalizedSubscriptionEvent,
    PaymentProvider,
    UnsupportedProviderOperationError,
    normalize_webhook_headers,
)

logger = logging.getLogger(__name__)

_PLACEHOLDER_MARKERS = ("placeholder", "your_", "your-", "changeme", "replace", "example")
_VALID_DODO_CUSTOMER_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,99}$")

_ZERO_DECIMAL_CURRENCIES = frozenset({
    "BIF", "CLP", "DJF", "GNF", "ISK", "JPY", "KMF", "KRW",
    "MGA", "PYG", "RWF", "UGX", "VND", "VUV", "XAF", "XOF", "XPF",
})
_THREE_DECIMAL_CURRENCIES = frozenset({"BHD", "IQD", "JOD", "KWD", "LYD", "OMR", "TND"})

# Authoritative classification of all 56 WebhookEventType values in dodopayments==1.127.0:
# Maps exact SDK event string -> (normalized_event_type, default_internal_status)
DODO_MUTATING_AND_AUDIT_EVENTS: Dict[str, Tuple[str, str]] = {
    # Subscription lifecycle
    "subscription.active": ("subscription_activated", "active"),
    "subscription.renewed": ("subscription_renewed", "active"),
    "subscription.on_hold": ("subscription_on_hold", "on_hold"),
    "subscription.past_due": ("subscription_past_due", "past_due"),
    "subscription.failed": ("subscription_failed", "incomplete_expired"),
    "subscription.cancelled": ("subscription_cancelled", "canceled"),
    "subscription.expired": ("subscription_expired", "expired"),
    "subscription.plan_changed": ("subscription_plan_changed", "active"),
    "subscription.paused": ("subscription_paused", "paused"),
    "subscription.unpaused": ("subscription_unpaused", "active"),
    "subscription.updated": ("subscription_updated", "updated"),
    "subscription.update_payment_method": ("subscription_payment_method_updated", "audit"),
    # Payment lifecycle
    "payment.succeeded": ("payment_succeeded", "active"),
    "payment.failed": ("payment_failed", "past_due"),
    "payment.processing": ("payment_processing", "pending"),
    "payment.cancelled": ("payment_cancelled", "canceled"),
    # Refund lifecycle
    "refund.succeeded": ("refund_succeeded", "refunded"),
    "refund.failed": ("refund_failed", "failed"),
    # Dispute lifecycle
    "dispute.opened": ("dispute_opened", "active"),
    "dispute.challenged": ("dispute_challenged", "active"),
    "dispute.accepted": ("dispute_lost", "dispute_lost"),
    "dispute.lost": ("dispute_lost", "dispute_lost"),
    "dispute.won": ("dispute_won", "active"),
    "dispute.cancelled": ("dispute_won", "active"),
    "dispute.expired": ("dispute_won", "active"),
    # Dunning lifecycle
    "dunning.started": ("dunning_started", "audit"),
    "dunning.recovered": ("dunning_recovered", "audit"),
}

# SDK-recognized informational or merchant-internal events safely ignored without subscription mutation
DODO_NON_MUTATING_SDK_EVENTS: frozenset[str] = frozenset({
    "abandoned_checkout.detected",
    "abandoned_checkout.recovered",
    "invoice.finalized",
    "invoice.sent",
    "invoice.paid",
    "invoice.payment_failed",
    "invoice.past_due",
    "invoice.reopened",
    "invoice.voided",
    "invoice.marked_uncollectable",
    "license_key.created",
    "credit.added",
    "credit.balance_low",
    "credit.deducted",
    "credit.expired",
    "credit.manual_adjustment",
    "credit.overage_charged",
    "credit.overage_reset",
    "credit.rolled_over",
    "credit.rollover_forfeited",
    "entitlement_grant.created",
    "entitlement_grant.delivered",
    "entitlement_grant.failed",
    "entitlement_grant.revoked",
    "payout.created",
    "payout.on_hold",
    "payout.in_progress",
    "payout.failed",
    "payout.success",
})


def _currency_minor_exponent(currency: Optional[str]) -> int:
    code = str(currency or "USD").strip().upper()
    if code in _ZERO_DECIMAL_CURRENCIES:
        return 0
    if code in _THREE_DECIMAL_CURRENCIES:
        return 3
    return 2


def parse_dodo_dispute_amount_minor(raw_amount: Any, currency: Optional[str] = "USD") -> Optional[int]:
    """
    Normalizes Dodo Dispute.amount (SDK v1.127.0 represents Dispute.amount as `str`)
    or integer minor-unit payloads into integer minor units (cents) without floating-point arithmetic.
    - None -> None
    - int (non-bool >= 0) -> minor integer directly (matches Dodo integer minor API payloads)
    - digit-only str (e.g. '4900', '0') -> int minor units
    - decimal str (e.g. '49.00', '100.50') -> exact Decimal * 10**exponent (verified against Dodo webhook docs)
    Raises ValueError('INVALID_DISPUTE_AMOUNT') on bool, float, negative, empty, non-numeric, or sub-minor precision.
    """
    if raw_amount is None:
        return None
    if isinstance(raw_amount, bool) or isinstance(raw_amount, float):
        raise ValueError("INVALID_DISPUTE_AMOUNT")
    if isinstance(raw_amount, int):
        if raw_amount < 0:
            raise ValueError("INVALID_DISPUTE_AMOUNT")
        return raw_amount
    if not isinstance(raw_amount, str):
        raise ValueError("INVALID_DISPUTE_AMOUNT")

    cleaned = raw_amount.strip()
    if not cleaned:
        raise ValueError("INVALID_DISPUTE_AMOUNT")
    if cleaned.startswith("+") or cleaned.startswith("-"):
        raise ValueError("INVALID_DISPUTE_AMOUNT")

    if "." in cleaned:
        if not re.fullmatch(r"\d+\.\d+", cleaned):
            raise ValueError("INVALID_DISPUTE_AMOUNT")
        try:
            dec = Decimal(cleaned)
        except (InvalidOperation, ValueError):
            raise ValueError("INVALID_DISPUTE_AMOUNT") from None
        if not dec.is_finite() or dec < 0:
            raise ValueError("INVALID_DISPUTE_AMOUNT")
        exp = _currency_minor_exponent(currency)
        scaled = dec * (Decimal(10) ** exp)
        if scaled != scaled.to_integral_value():
            raise ValueError("INVALID_DISPUTE_AMOUNT")
        return int(scaled)

    if not re.fullmatch(r"\d+", cleaned):
        raise ValueError("INVALID_DISPUTE_AMOUNT")
    return int(cleaned)


def _is_valid_dodo_customer_id(customer_id: Optional[str]) -> Optional[str]:
    if not customer_id or not isinstance(customer_id, str):
        return None
    cleaned = customer_id.strip()
    if _is_missing_or_placeholder(cleaned):
        return None
    if not _VALID_DODO_CUSTOMER_ID_RE.match(cleaned):
        return None
    lower = cleaned.lower()
    if lower.startswith(("sub_", "pay_", "cs_", "cust_mock_", "cus_mock_")):
        return None
    return cleaned


def _append_safe_query_params(
    base_url: str,
    updates: Dict[str, str],
    strip_keys: frozenset[str] = frozenset(),
) -> str:
    """Appends query parameters safely preserving existing params and avoiding duplicates."""
    split = urlsplit(base_url)
    kept_pairs: List[Tuple[str, str]] = [
        (k, v)
        for k, v in parse_qsl(split.query, keep_blank_values=False)
        if k not in strip_keys and k not in updates
    ]
    for k, v in updates.items():
        kept_pairs.append((k, v))
    new_query = urlencode(kept_pairs)
    return urlunsplit((split.scheme, split.netloc, split.path, new_query, split.fragment))


def _is_missing_or_placeholder(value: Optional[str]) -> bool:
    if not value or not str(value).strip():
        return True
    lowered = str(value).strip().lower()
    return any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def _is_valid_external_url(url_value: Optional[str], is_production: bool) -> bool:
    if not url_value or not isinstance(url_value, str):
        return False
    parsed = urlparse(url_value.strip())
    if not parsed.netloc:
        return False
    allowed_schemes = ("https",) if is_production else ("https", "http")
    return parsed.scheme.lower() in allowed_schemes


def _parse_iso_datetime(value: Any) -> Optional[datetime]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        raw = str(value).strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _extract_attr_or_key(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


class DodoPaymentProvider(PaymentProvider):
    """Dodo Payments implementation of PaymentProvider for USD subscriptions."""

    def __init__(self, client: Optional[DodoPayments] = None):
        self._client = client
        self._client_signature: Optional[tuple[str, str]] = None

    def get_provider_name(self) -> str:
        return "dodo"

    def supports_customer_portal(self) -> bool:
        return True

    def supports_checkout_callback_verification(self) -> bool:
        return False

    def _resolve_dodo_environment(self) -> str:
        dodo_env = (settings.DODO_ENVIRONMENT or "test_mode").strip().lower()
        if dodo_env not in ("test_mode", "live_mode"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"error": {"code": "DODO_CONFIG_INVALID", "message": "DODO_ENVIRONMENT configuration is invalid."}},
            )
        is_prod = settings.ENVIRONMENT.lower() in ("production", "prod")
        if is_prod and dodo_env != "live_mode":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "DODO_ENVIRONMENT_MISMATCH", "message": "Dodo Payments cannot operate in test mode in production."}},
            )
        if not is_prod and dodo_env == "live_mode":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "DODO_ENVIRONMENT_MISMATCH", "message": "Dodo live mode is disabled outside production."}},
            )
        return dodo_env

    def _get_client(self, *, require_enabled: bool = True) -> DodoPayments:
        if require_enabled and not settings.ENABLE_DODO:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "DODO_DISABLED", "message": "Dodo Payments gateway is currently disabled."}},
            )

        if self._client is not None:
            return self._client

        api_key = settings.DODO_API_KEY
        if _is_missing_or_placeholder(api_key):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Dodo Payments credentials are not configured."}},
            )

        dodo_env = self._resolve_dodo_environment()
        assert api_key is not None
        sig = (api_key.strip(), dodo_env)
        if self._client is None or self._client_signature != sig:
            self._client = DodoPayments(
                bearer_token=api_key.strip(),
                environment=dodo_env,  # type: ignore[arg-type]
                timeout=15.0,
                max_retries=2,
            )
            self._client_signature = sig
        return self._client

    def _translate_sdk_error(self, exc: Exception, operation: str) -> HTTPException:
        if isinstance(exc, HTTPException):
            return exc
        if isinstance(exc, (AuthenticationError, PermissionDeniedError)):
            logger.error("Dodo authentication/permission failure during %s (%s).", operation, type(exc).__name__)
            return HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"error": {"code": "DODO_AUTH_ERROR", "message": "Payment gateway authentication failed."}},
            )
        if isinstance(exc, (BadRequestError, UnprocessableEntityError)):
            logger.warning("Dodo rejected request during %s (%s).", operation, type(exc).__name__)
            return HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "DODO_INVALID_REQUEST", "message": "Payment gateway rejected checkout parameters."}},
            )
        if isinstance(exc, RateLimitError):
            logger.warning("Dodo rate limit hit during %s.", operation)
            return HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={"error": {"code": "DODO_RATE_LIMITED", "message": "Payment gateway rate limit exceeded. Please retry briefly."}},
            )
        if isinstance(exc, APITimeoutError):
            logger.error("Dodo API timeout during %s.", operation)
            return HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail={"error": {"code": "DODO_TIMEOUT", "message": "Payment gateway timed out while processing request."}},
            )
        if isinstance(exc, (APIConnectionError, APIStatusError, DodoPaymentsError)):
            logger.error("Dodo API failure during %s (%s).", operation, type(exc).__name__)
            return HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"error": {"code": "DODO_UNAVAILABLE", "message": "Payment gateway is temporarily unavailable."}},
            )
        logger.error("Unexpected error during Dodo %s (%s).", operation, type(exc).__name__)
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"error": {"code": "DODO_PROVIDER_ERROR", "message": "Payment gateway returned an unexpected error."}},
        )

    def create_checkout_session(
        self,
        organization: Organization,
        user: User,
        plan_name: str,
        interval: str = "month",
        currency: str = "usd",
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None,
        *,
        subscription: Optional[Subscription] = None,
    ) -> CheckoutSessionResult:
        """
        Creates a hosted Dodo Payments checkout session for USD subscriptions.
        Uses backend-authoritative pricing and Dodo product IDs only, reuses valid
        existing Dodo customer IDs safely, and correlates return_url via session_ref.
        """
        curr_norm = normalize_currency(currency)
        if curr_norm != "usd":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "CURRENCY_PROVIDER_MISMATCH", "message": "Dodo Payments supports USD checkouts only."}},
            )

        pricing = resolve_trusted_pricing(plan_name, interval, "usd")
        if pricing.plan == "free":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "FREE_PLAN_NO_CHECKOUT", "message": "Free plan does not require gateway checkout."}},
            )

        product_id = resolve_provider_plan_id(pricing.plan, pricing.interval, "usd", "dodo")
        client = self._get_client()

        from app.services.billing_service import sanitize_return_url

        correlation_id = f"dodo_ref_{uuid.uuid4().hex[:24]}"

        configured_return = getattr(settings, "DODO_RETURN_URL", None)
        raw_success_candidate = (
            configured_return
            if not _is_missing_or_placeholder(configured_return)
            else success_url
        )
        base_succ = sanitize_return_url(raw_success_candidate, "/billing/success?provider=dodo")
        succ_with_corr = _append_safe_query_params(
            base_succ,
            {"provider": "dodo", "session_ref": correlation_id},
            strip_keys=frozenset({"session_id", "session_ref", "provider"}),
        )
        succ_url = sanitize_return_url(succ_with_corr, f"/billing/success?provider=dodo&session_ref={correlation_id}")

        configured_cancel = getattr(settings, "DODO_CANCEL_URL", None)
        raw_cancel_candidate = (
            configured_cancel
            if not _is_missing_or_placeholder(configured_cancel)
            else cancel_url
        )
        base_canc = sanitize_return_url(raw_cancel_candidate, "/billing/cancel?provider=dodo")
        canc_with_prov = _append_safe_query_params(
            base_canc,
            {"provider": "dodo"},
            strip_keys=frozenset({"provider"}),
        )
        canc_url = sanitize_return_url(canc_with_prov, "/billing/cancel?provider=dodo")

        # Strict customer reuse: ONLY reuse provider_customer_id verified for THIS org and provider='dodo'
        existing_cust_id: Optional[str] = None
        if (
            subscription is not None
            and getattr(subscription, "organization_id", None) == organization.id
            and getattr(subscription, "provider", None) == "dodo"
        ):
            existing_cust_id = _is_valid_dodo_customer_id(getattr(subscription, "provider_customer_id", None))

        if existing_cust_id:
            customer_payload: Dict[str, Any] = {"customer_id": existing_cust_id}
        else:
            customer_payload = {"email": user.email}
            display_name = (user.name or organization.name or "").strip()
            if display_name:
                customer_payload["name"] = display_name[:120]

        metadata = {
            "organization_id": str(organization.id),
            "user_id": str(user.id),
            "plan": pricing.plan,
            "interval": pricing.interval,
            "currency": "usd",
            "checkout_correlation_id": correlation_id,
        }

        try:
            session = client.checkout_sessions.create(
                product_cart=[{"product_id": product_id, "quantity": 1}],
                billing_currency="USD",
                return_url=succ_url,
                cancel_url=canc_url,
                customer=customer_payload,  # type: ignore[arg-type]
                metadata=metadata,
            )
        except Exception as exc:
            raise self._translate_sdk_error(exc, "checkout_session_create")

        checkout_url = _extract_attr_or_key(session, "checkout_url")
        session_id = _extract_attr_or_key(session, "session_id")
        is_prod = settings.ENVIRONMENT.lower() in ("production", "prod")

        if not session_id or not _is_valid_external_url(checkout_url, is_production=is_prod):
            logger.error("Dodo returned invalid checkout session response (missing URL or session_id).")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"error": {"code": "INVALID_PROVIDER_RESPONSE", "message": "Payment gateway returned an invalid checkout session."}},
            )

        return CheckoutSessionResult(
            provider="dodo",
            plan=pricing.plan,
            interval=pricing.interval,
            currency="usd",
            amount=pricing.amount_subunits,
            checkout_url=str(checkout_url),
            session_id=str(session_id),
            notes=metadata,
        )

    def create_customer(
        self,
        organization: Organization,
        user: User,
    ) -> str:
        """Creates a Dodo customer explicitly using SDK customers.create and returns customer_id."""
        client = self._get_client()
        display_name = (user.name or organization.name or user.email.split("@")[0] or "Customer").strip()[:120]
        try:
            cust = client.customers.create(
                email=user.email,
                name=display_name,
                metadata={"organization_id": str(organization.id), "user_id": str(user.id)},
            )
        except Exception as exc:
            raise self._translate_sdk_error(exc, "customer_create")

        cust_id = _is_valid_dodo_customer_id(_extract_attr_or_key(cust, "customer_id"))
        if not cust_id:
            logger.error("Dodo customer creation returned missing or invalid customer_id.")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"error": {"code": "INVALID_PROVIDER_RESPONSE", "message": "Payment gateway returned an invalid customer identifier."}},
            )
        return cust_id

    def retrieve_payment(self, payment_id: str) -> Dict[str, Any]:
        """Retrieves authoritative payment state from Dodo Payments API."""
        if not payment_id or not str(payment_id).strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_PAYMENT_ID", "message": "Payment ID is required."}},
            )

        client = self._get_client()
        try:
            pay = client.payments.retrieve(payment_id.strip())
        except NotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "PAYMENT_NOT_FOUND", "message": "Dodo payment was not found."}},
            )
        except Exception as exc:
            raise self._translate_sdk_error(exc, "payment_retrieve")

        cust = _extract_attr_or_key(pay, "customer")
        cust_id = _extract_attr_or_key(cust, "customer_id") if cust else None
        raw_sub_id = _extract_attr_or_key(pay, "subscription_id")
        if not raw_sub_id:
            sub_ids = _extract_attr_or_key(pay, "subscription_ids")
            if isinstance(sub_ids, list) and sub_ids:
                raw_sub_id = sub_ids[0]

        raw_product_id = None
        product_cart = _extract_attr_or_key(pay, "product_cart")
        if isinstance(product_cart, list) and product_cart:
            raw_product_id = _extract_attr_or_key(product_cart[0], "product_id")

        return {
            "payment_id": _extract_attr_or_key(pay, "payment_id"),
            "status": _extract_attr_or_key(pay, "status"),
            "currency": _extract_attr_or_key(pay, "currency"),
            "total_amount": _extract_attr_or_key(pay, "total_amount"),
            "tax": _extract_attr_or_key(pay, "tax"),
            "subscription_id": raw_sub_id,
            "customer_id": cust_id,
            "checkout_session_id": _extract_attr_or_key(pay, "checkout_session_id"),
            "product_id": raw_product_id,
            "invoice_url": _extract_attr_or_key(pay, "invoice_url"),
            "payment_method": _extract_attr_or_key(pay, "payment_method") or _extract_attr_or_key(pay, "payment_method_type"),
            "metadata": _extract_attr_or_key(pay, "metadata") or {},
        }

    def create_customer_portal_session(
        self,
        organization: Organization,
        return_url: Optional[str] = None,
        subscription: Optional[Subscription] = None,
    ) -> str:
        """Creates an authorized Dodo Customer Portal session URL for an organization."""
        client = self._get_client()

        sub = subscription
        if sub is None:
            try:
                from sqlalchemy.orm import attributes

                state = attributes.instance_state(organization)
                if "subscription" in state.dict:
                    sub = state.dict["subscription"]
            except Exception:
                pass
        if sub is None and hasattr(organization, "subscription") and not hasattr(organization, "_sa_instance_state"):
            sub = organization.subscription

        if not sub:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "SUBSCRIPTION_NOT_FOUND", "message": "No active Dodo subscription found for this organization."}},
            )

        if sub.organization_id != organization.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "FORBIDDEN", "message": "Not authorized to access portal for another organization."}},
            )

        if getattr(sub, "provider", None) != "dodo":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_SUBSCRIPTION_PROVIDER", "message": "Subscription does not belong to Dodo Payments."}},
            )

        cust_id = sub.provider_customer_id
        if not cust_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "DODO_CUSTOMER_MISSING", "message": "No Dodo customer reference is associated with this subscription."}},
            )

        from app.services.billing_service import sanitize_return_url

        ret_url = sanitize_return_url(return_url, "/dashboard/billing")

        try:
            portal = client.customers.customer_portal.create(cust_id, return_url=ret_url)
        except Exception as exc:
            raise self._translate_sdk_error(exc, "customer_portal_create")

        link = _extract_attr_or_key(portal, "link")
        is_prod = settings.ENVIRONMENT.lower() in ("production", "prod")
        if not _is_valid_external_url(link, is_production=is_prod):
            logger.error("Dodo returned invalid customer portal URL.")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={"error": {"code": "INVALID_PROVIDER_RESPONSE", "message": "Payment gateway returned an invalid portal link."}},
            )
        return str(link)

    def retrieve_subscription(self, subscription_id: str) -> Dict[str, Any]:
        """Retrieves authoritative subscription state from Dodo Payments API."""
        if not subscription_id or not str(subscription_id).strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_SUBSCRIPTION_ID", "message": "Subscription ID is required."}},
            )

        client = self._get_client()
        try:
            sub = client.subscriptions.retrieve(subscription_id.strip())
        except NotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "SUBSCRIPTION_NOT_FOUND", "message": "Dodo subscription was not found."}},
            )
        except Exception as exc:
            raise self._translate_sdk_error(exc, "subscription_retrieve")

        cust = _extract_attr_or_key(sub, "customer")
        cust_id = _extract_attr_or_key(cust, "customer_id") if cust else None

        return {
            "subscription_id": _extract_attr_or_key(sub, "subscription_id"),
            "status": _extract_attr_or_key(sub, "status"),
            "product_id": _extract_attr_or_key(sub, "product_id"),
            "customer_id": cust_id,
            "currency": _extract_attr_or_key(sub, "currency"),
            "recurring_pre_tax_amount": _extract_attr_or_key(sub, "recurring_pre_tax_amount"),
            "cancel_at_next_billing_date": bool(_extract_attr_or_key(sub, "cancel_at_next_billing_date", False)),
            "next_billing_date": _parse_iso_datetime(_extract_attr_or_key(sub, "next_billing_date")),
            "previous_billing_date": _parse_iso_datetime(_extract_attr_or_key(sub, "previous_billing_date")),
            "metadata": _extract_attr_or_key(sub, "metadata") or {},
        }

    def retrieve_checkout_session(self, session_id: str) -> Dict[str, Any]:
        """Retrieves authoritative checkout session status from Dodo Payments API."""
        if not session_id or not str(session_id).strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_SESSION_ID", "message": "Checkout session ID is required."}},
            )

        client = self._get_client()
        try:
            session = client.checkout_sessions.retrieve(session_id.strip())
        except NotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Dodo checkout session was not found."}},
            )
        except Exception as exc:
            raise self._translate_sdk_error(exc, "checkout_session_retrieve")

        return {
            "id": _extract_attr_or_key(session, "id"),
            "payment_id": _extract_attr_or_key(session, "payment_id"),
            "payment_status": _extract_attr_or_key(session, "payment_status"),
            "customer_email": _extract_attr_or_key(session, "customer_email"),
            "customer_name": _extract_attr_or_key(session, "customer_name"),
            "created_at": _parse_iso_datetime(_extract_attr_or_key(session, "created_at")),
        }

    def cancel_subscription(
        self,
        subscription: Subscription,
        cancel_at_period_end: bool = True,
    ) -> bool:
        """
        Cancels a Dodo Payments subscription via client.subscriptions.update.
        Supports cycle-end cancellation (cancel_at_next_billing_date=True) and immediate cancellation.
        Mutates local subscription fields only after verified API call succeeds.
        """
        if getattr(subscription, "status", None) in ("canceled", "cancelled", "expired"):
            return True

        sub_id = subscription.provider_subscription_id
        if not sub_id or getattr(subscription, "provider", None) != "dodo":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_SUBSCRIPTION_PROVIDER", "message": "Valid Dodo subscription ID is required for cancellation."}},
            )

        client = self._get_client(require_enabled=False)
        try:
            if cancel_at_period_end:
                client.subscriptions.update(
                    sub_id,
                    cancel_at_next_billing_date=True,
                )
            else:
                client.subscriptions.update(
                    sub_id,
                    status="cancelled",
                    cancel_at_next_billing_date=False,
                )
        except NotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "DODO_SUBSCRIPTION_NOT_FOUND", "message": "Dodo subscription could not be found."}},
            )
        except Exception as exc:
            raise self._translate_sdk_error(exc, "subscription_cancel")

        # Update local state only after provider call succeeds
        if cancel_at_period_end:
            subscription.cancel_at_period_end = True
        else:
            subscription.cancel_at_period_end = False
            subscription.status = "canceled"
            subscription.plan = "free"
        return True

    def verify_webhook_signature(
        self,
        payload: bytes,
        signature_header: Optional[str] = None,
        *,
        headers: Optional[Mapping[str, str]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Cryptographically verifies incoming Dodo Standard Webhooks signatures against raw bytes.
        Requires webhook-id, webhook-timestamp, and webhook-signature headers.
        Never uses parsed JSON payloads for verification or accepts signatures inside the JSON body.
        """
        if not isinstance(payload, (bytes, bytearray)) or not payload:
            raise ValueError("Webhook payload must be non-empty raw bytes.")

        secret = settings.DODO_WEBHOOK_SECRET
        if _is_missing_or_placeholder(secret):
            raise ValueError("Dodo webhook secret is not configured.")
        assert secret is not None

        norm_headers = normalize_webhook_headers(headers)
        msg_id = norm_headers.get("webhook-id", "").strip()
        msg_ts = norm_headers.get("webhook-timestamp", "").strip()
        msg_sig = norm_headers.get("webhook-signature", "").strip()

        if not (msg_id and msg_ts and msg_sig):
            raise ValueError("Missing required Standard Webhooks headers (webhook-id, webhook-timestamp, webhook-signature).")

        verified_headers = {
            "webhook-id": msg_id,
            "webhook-timestamp": msg_ts,
            "webhook-signature": msg_sig,
        }

        try:
            verifier = Webhook(secret.strip())
            parsed = verifier.verify(bytes(payload), verified_headers, json_parse=True)
        except WebhookVerificationError as exc:
            logger.warning("Dodo Standard Webhooks verification rejected (%s).", str(exc)[:80])
            raise ValueError("Invalid Dodo webhook signature or expired timestamp.") from None
        except Exception as exc:
            logger.warning("Dodo webhook payload verification error (%s).", type(exc).__name__)
            raise ValueError("Invalid Dodo webhook payload or signature configuration.") from None

        if not isinstance(parsed, dict):
            raise ValueError("Webhook payload must decode to a JSON object.")

        return parsed

    def normalize_webhook_event(
        self,
        raw_event: Dict[str, Any],
        sync_db: Session,
        *,
        webhook_id: Optional[str] = None,
        webhook_timestamp: Optional[datetime] = None,
    ) -> NormalizedSubscriptionEvent:
        """
        Normalizes verified Dodo webhook events (SDK v1.127.0 schema) into NormalizedSubscriptionEvent.
        Unknown or unsupported events are safely marked 'unsupported'/'ignored' — never promoted to success.
        """
        if not isinstance(raw_event, dict):
            raise ValueError("Malformed webhook event: expected JSON object.")

        event_type = str(raw_event.get("type") or "").strip()
        data = raw_event.get("data")
        if not event_type or not isinstance(data, dict):
            raise ValueError("Malformed Dodo webhook event: missing 'type' or 'data' object.")

        metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        sub_id = data.get("subscription_id")
        if not sub_id and isinstance(data.get("subscription_ids"), list) and data["subscription_ids"]:
            sub_id = data["subscription_ids"][0]

        raw_product_id = data.get("product_id")
        if not raw_product_id and isinstance(data.get("product_cart"), list) and data["product_cart"]:
            first_item = data["product_cart"][0]
            if isinstance(first_item, dict):
                raw_product_id = first_item.get("product_id")

        refund_id = data.get("refund_id")
        dispute_id = data.get("dispute_id")
        pay_id = data.get("payment_id") or (
            refund_id
            if event_type not in ("refund.succeeded", "refund.failed") and not event_type.startswith("dispute.")
            else None
        )
        customer_obj = data.get("customer") if isinstance(data.get("customer"), dict) else {}
        customer_id = customer_obj.get("customer_id") or (
            str(data.get("customer_id")).strip() if data.get("customer_id") else None
        )

        org_id_str = metadata.get("organization_id")
        plan = metadata.get("plan")
        interval = metadata.get("interval")

        org_uuid: Optional[uuid.UUID] = None
        if org_id_str:
            try:
                org_uuid = uuid.UUID(str(org_id_str))
            except Exception:
                org_uuid = None

        if not org_uuid and sub_id:
            sub = sync_db.execute(
                select(Subscription).where(Subscription.provider_subscription_id == str(sub_id))
            ).scalar_one_or_none()
            if sub:
                org_uuid = sub.organization_id
                if not plan:
                    plan = sub.plan
                if not interval:
                    interval = sub.billing_interval

        raw_currency = data.get("currency")
        currency = str(raw_currency).strip().lower() if raw_currency else None
        raw_amount = data.get("total_amount")
        pre_tax_raw = data.get("recurring_pre_tax_amount")
        if raw_amount is None:
            raw_amount = pre_tax_raw
        if raw_amount is None:
            raw_amount = data.get("amount")
        amount: Optional[int] = raw_amount if isinstance(raw_amount, int) and not isinstance(raw_amount, bool) else None
        refund_amount: Optional[int] = (
            data.get("amount")
            if (event_type in ("refund.succeeded", "refund.failed") and isinstance(data.get("amount"), int) and not isinstance(data.get("amount"), bool))
            else None
        )
        disputed_amount: Optional[int] = (
            parse_dodo_dispute_amount_minor(data.get("amount"), currency or "USD")
            if event_type.startswith("dispute.")
            else None
        )
        tax_amount: Optional[int] = data.get("tax") if (isinstance(data.get("tax"), int) and not isinstance(data.get("tax"), bool)) else None
        raw_discount = data.get("discount") if (isinstance(data.get("discount"), int) and not isinstance(data.get("discount"), bool)) else data.get("discount_amount")
        discount_amount: Optional[int] = raw_discount if (isinstance(raw_discount, int) and not isinstance(raw_discount, bool) and raw_discount >= 0) else None

        gross_amount: Optional[int] = amount
        if isinstance(data.get("total_amount"), int) and not isinstance(data.get("total_amount"), bool) and gross_amount is not None:
            collected_net = max(0, gross_amount - max(0, tax_amount or 0))
            if isinstance(pre_tax_raw, int) and not isinstance(pre_tax_raw, bool) and pre_tax_raw >= 0:
                net_amount = min(pre_tax_raw, collected_net)
            else:
                net_amount = collected_net
        elif isinstance(pre_tax_raw, int) and not isinstance(pre_tax_raw, bool) and pre_tax_raw >= 0:
            net_amount = pre_tax_raw
        elif gross_amount is not None and tax_amount is not None:
            net_amount = max(0, gross_amount - max(0, tax_amount))
        else:
            net_amount = gross_amount

        period_start = _parse_iso_datetime(data.get("previous_billing_date"))
        period_end = _parse_iso_datetime(data.get("next_billing_date"))
        cancel_at_end = bool(data.get("cancel_at_next_billing_date", False))

        parsed_event_ts = (
            _parse_iso_datetime(raw_event.get("timestamp"))
            or _parse_iso_datetime(data.get("updated_at"))
            or _parse_iso_datetime(data.get("created_at"))
            or webhook_timestamp
        )

        event_id = (
            (webhook_id.strip() if isinstance(webhook_id, str) and webhook_id.strip() else None)
            or raw_event.get("id")
            or f"dodo_{event_type}_{pay_id or refund_id or dispute_id or sub_id or 'evt'}_{raw_event.get('timestamp') or ''}"
        )

        mapped = DODO_MUTATING_AND_AUDIT_EVENTS.get(event_type)
        if not mapped:
            is_known_non_mutating = event_type in DODO_NON_MUTATING_SDK_EVENTS
            return NormalizedSubscriptionEvent(
                provider="dodo",
                event_type="non_mutating_sdk_event" if is_known_non_mutating else "unsupported",
                raw_event_type=event_type,
                provider_event_id=str(event_id),
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                currency=currency or "usd",
                status="ignored",
                event_timestamp=parsed_event_ts,
                metadata={
                    "raw_event_type": event_type,
                    "sdk_classified": is_known_non_mutating,
                },
            )

        norm_type, norm_status = mapped
        resolved_plan = "free" if event_type in ("subscription.cancelled", "subscription.expired") else plan

        raw_dispute_status = str(data.get("dispute_status") or "").strip().lower() or None
        if norm_type == "dispute_opened":
            resolved_dispute_status = "open"
        elif norm_type == "dispute_challenged":
            resolved_dispute_status = "challenged"
        elif norm_type == "dispute_lost":
            resolved_dispute_status = "lost"
        elif norm_type == "dispute_won":
            resolved_dispute_status = "won"
        else:
            resolved_dispute_status = raw_dispute_status

        enriched_metadata = dict(metadata)
        if data.get("status") is not None:
            enriched_metadata["provider_status"] = str(data.get("status")).strip().lower()
        if data.get("trigger_state") is not None:
            enriched_metadata["trigger_state"] = str(data.get("trigger_state")).strip().lower()
        if data.get("reason") is not None:
            enriched_metadata["reason"] = str(data.get("reason")).strip()

        return NormalizedSubscriptionEvent(
            provider="dodo",
            event_type=norm_type,
            raw_event_type=event_type,
            provider_event_id=str(event_id),
            organization_id=org_uuid,
            provider_customer_id=customer_id,
            provider_subscription_id=sub_id,
            provider_payment_id=pay_id,
            plan=resolved_plan,
            interval=interval,
            currency=currency or "usd",
            amount=amount,
            gross_amount=gross_amount,
            discount_amount=discount_amount,
            net_amount=net_amount,
            status=norm_status,
            current_period_start=period_start,
            current_period_end=period_end,
            cancel_at_period_end=cancel_at_end if event_type not in ("subscription.cancelled", "subscription.expired") else False,
            metadata=enriched_metadata,
            product_id=str(raw_product_id).strip() if raw_product_id else None,
            checkout_session_id=str(data.get("checkout_session_id")).strip() if data.get("checkout_session_id") else None,
            event_timestamp=parsed_event_ts,
            refund_id=str(refund_id).strip() if refund_id else None,
            refund_amount=refund_amount,
            is_partial_refund=bool(data.get("is_partial")) if data.get("is_partial") is not None else None,
            dispute_id=str(dispute_id).strip() if dispute_id else None,
            dispute_status=resolved_dispute_status,
            disputed_amount=disputed_amount,
            error_code=str(data.get("error_code")).strip() if data.get("error_code") else None,
            error_description=str(data.get("error_message")).strip() if data.get("error_message") else None,
            payment_method=(
                str(data.get("payment_method") or data.get("payment_method_type")).strip()
                if (data.get("payment_method") or data.get("payment_method_type"))
                else None
            ),
            invoice_url=str(data.get("invoice_url")).strip() if data.get("invoice_url") else None,
            tax_amount=tax_amount,
        )

    def verify_checkout_signature(self, payment_id: str, subscription_id: str, signature: str) -> bool:
        """Dodo Payments verifies checkouts via session retrieval and Standard Webhooks, not client callback signatures."""
        raise UnsupportedProviderOperationError(
            "Dodo Payments does not support client-side checkout callback signature verification."
        )
