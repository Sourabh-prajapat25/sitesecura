"""
Scanly API - Razorpay Payment Provider Implementation
Implements PaymentProvider interface for Razorpay Subscriptions, Checkout Signature Verification,
and Webhook Normalization.
"""
import hmac
import hashlib
import json
import re
import uuid
import logging
from datetime import datetime, timezone
from typing import Dict, Any, Mapping, Optional
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import HTTPException, status
import razorpay

from app.core.config import settings
from app.core.pricing import normalize_currency, resolve_trusted_pricing, resolve_provider_plan_id
from app.models.billing import Subscription
from app.models.user import Organization, User
from app.services.payment_providers.base import (
    PaymentProvider,
    CheckoutSessionResult,
    NormalizedSubscriptionEvent,
    normalize_webhook_headers,
)

logger = logging.getLogger(__name__)

_PLACEHOLDER_SECRET_MARKERS = (
    "placeholder",
    "your_",
    "your-",
    "changeme",
    "replace",
    "example",
    "never_use",
)
_RAZORPAY_EVENT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,254}$")


def _is_missing_or_placeholder_secret(value: Optional[str]) -> bool:
    if not value or not isinstance(value, str):
        return True
    cleaned = value.strip()
    if not cleaned or any(ch.isspace() for ch in cleaned):
        return True
    lowered = cleaned.lower()
    return any(marker in lowered for marker in _PLACEHOLDER_SECRET_MARKERS)


def validate_razorpay_event_id(raw_event_id: Any) -> Optional[str]:
    """Validates Razorpay X-Razorpay-Event-Id format; returns normalized ID or None."""
    if not isinstance(raw_event_id, str):
        return None
    cleaned = raw_event_id.strip()
    if not cleaned or not _RAZORPAY_EVENT_ID_RE.match(cleaned):
        return None
    return cleaned


class RazorpayPaymentProvider(PaymentProvider):
    """Razorpay implementation of PaymentProvider."""

    def __init__(self):
        self._client = None
        if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
            try:
                self._client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            except Exception as e:
                logger.warning(f"Failed to initialize Razorpay Client: {e}")

    def get_provider_name(self) -> str:
        return "razorpay"

    def supports_customer_portal(self) -> bool:
        return False

    def supports_checkout_callback_verification(self) -> bool:
        return True

    def create_checkout_session(
        self,
        organization: Organization,
        user: User,
        plan_name: str,
        interval: str = "month",
        currency: str = "inr",
        success_url: Optional[str] = None,
        cancel_url: Optional[str] = None,
    ) -> CheckoutSessionResult:
        """
        Creates a Razorpay Subscription session.
        Uses authoritative server-side plan ID and price resolution for INR only.
        """
        if not settings.ENABLE_RAZORPAY:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "RAZORPAY_DISABLED", "message": "Razorpay payments are currently disabled."}},
            )
        curr_norm = normalize_currency(currency)
        if curr_norm != "inr":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "CURRENCY_PROVIDER_MISMATCH", "message": "Razorpay only supports INR currency checkouts."}},
            )
        pricing = resolve_trusted_pricing(plan_name, interval, "inr")
        plan_id = resolve_provider_plan_id(plan_name, interval, "inr", "razorpay")

        is_mock = (
            not settings.RAZORPAY_KEY_ID
            or not settings.RAZORPAY_KEY_SECRET
            or settings.RAZORPAY_KEY_ID.startswith("rzp_test_placeholder")
        )

        if is_mock:
            if settings.ENVIRONMENT.lower() in ("production", "prod", "staging"):
                logger.error("Razorpay keys are unconfigured in %s.", settings.ENVIRONMENT)
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail={"error": {"code": "PAYMENT_NOT_CONFIGURED", "message": "Live payment processing via Razorpay is currently deferred and unconfigured."}},
                )

            mock_subscription_id = f"sub_mock_rzp_{uuid.uuid4().hex[:12]}"
            return CheckoutSessionResult(
                provider="razorpay",
                plan=pricing.plan,
                interval=pricing.interval,
                currency="inr",
                amount=pricing.amount_subunits,
                subscription_id=mock_subscription_id,
                key_id=settings.RAZORPAY_KEY_ID or "rzp_test_placeholder",
                notes={
                    "organization_id": str(organization.id),
                    "user_id": str(user.id),
                    "plan": plan_name,
                    "interval": pricing.interval,
                    "currency": "inr",
                },
            )

        if settings.ENVIRONMENT.lower() in ("production", "prod") and str(settings.RAZORPAY_KEY_ID or "").strip().startswith("rzp_test_"):
            logger.error("Razorpay test-mode key cannot be used for checkout in production.")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"error": {"code": "PAYMENT_ENVIRONMENT_MISMATCH", "message": "Razorpay test-mode credentials are prohibited in production."}},
            )

        try:
            total_count = 120 if pricing.interval == "month" else 10
            subscription_payload = {
                "plan_id": plan_id,
                "total_count": total_count,
                "quantity": 1,
                "customer_notify": 1,
                "notes": {
                    "organization_id": str(organization.id),
                    "user_id": str(user.id),
                    "plan": plan_name,
                    "interval": pricing.interval,
                    "currency": "inr",
                },
            }
            rzp_sub = self._client.subscription.create(data=subscription_payload)
            return CheckoutSessionResult(
                provider="razorpay",
                plan=pricing.plan,
                interval=pricing.interval,
                currency="inr",
                amount=pricing.amount_subunits,
                subscription_id=rzp_sub["id"],
                key_id=settings.RAZORPAY_KEY_ID,
                checkout_url=rzp_sub.get("short_url"),
                notes=subscription_payload["notes"],
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.error("Razorpay subscription creation failed (%s).", type(e).__name__)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "error": {
                        "code": "RAZORPAY_SESSION_FAILED",
                        "message": "Failed to initiate Razorpay subscription checkout. Please try again or contact support.",
                    }
                },
            )

    def create_customer_portal_session(
        self,
        organization: Organization,
        return_url: Optional[str] = None,
        subscription: Optional[Subscription] = None,
    ) -> str:
        """
        Razorpay does not host an external billing portal.
        Redirects users to the in-app subscription and billing settings.
        """
        from app.services.billing_service import sanitize_return_url
        return sanitize_return_url(return_url, "/dashboard/billing?provider=razorpay")

    def cancel_subscription(
        self,
        subscription: Subscription,
        cancel_at_period_end: bool = True,
    ) -> bool:
        """
        Cancels a Razorpay subscription via API.
        """
        sub_id = subscription.razorpay_subscription_id or subscription.provider_subscription_id
        if not sub_id:
            logger.warning(f"No Razorpay subscription ID for subscription {subscription.id}")
            return False

        client = self._client
        if client is None and not _is_missing_or_placeholder_secret(settings.RAZORPAY_KEY_ID) and not _is_missing_or_placeholder_secret(settings.RAZORPAY_KEY_SECRET):
            try:
                client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
            except Exception as e:
                logger.warning(f"Failed to initialize Razorpay Client: {e}")
                client = None

        is_mock = (
            sub_id.startswith("sub_mock_")
            or (
                client is None
                and (
                    _is_missing_or_placeholder_secret(settings.RAZORPAY_KEY_ID)
                    or _is_missing_or_placeholder_secret(settings.RAZORPAY_KEY_SECRET)
                )
            )
        )

        if client is None or is_mock:
            if settings.ENVIRONMENT.lower() in ("production", "prod", "staging"):
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail={
                        "error": {
                            "code": "PAYMENT_NOT_CONFIGURED",
                            "message": "Razorpay credentials are not configured; gateway cancellation unavailable.",
                        }
                    },
                )
            subscription.cancel_at_period_end = cancel_at_period_end
            if not cancel_at_period_end:
                subscription.status = "canceled"
                subscription.plan = "free"
            return True

        try:
            cancel_data = {"cancel_at_cycle_end": 1 if cancel_at_period_end else 0}
            client.subscription.cancel(sub_id, cancel_data)
            subscription.cancel_at_period_end = cancel_at_period_end
            if not cancel_at_period_end:
                subscription.status = "canceled"
                subscription.plan = "free"
            return True
        except HTTPException:
            raise
        except Exception as e:
            logger.error("Failed to cancel Razorpay subscription %s (%s).", sub_id, type(e).__name__)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail={
                    "error": {
                        "code": "RAZORPAY_CANCELLATION_FAILED",
                        "message": "Could not cancel subscription with payment gateway. Please retry or contact support.",
                    }
                },
            )

    def verify_webhook_signature(
        self,
        payload: bytes,
        signature_header: Optional[str] = None,
        *,
        headers: Optional[Mapping[str, str]] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Fail-closed cryptographic verification of Razorpay webhook signatures via HMAC-SHA256.
        Rejects missing/placeholder RAZORPAY_WEBHOOK_SECRET across all environments
        (development, staging, and production). Never exposes secrets or raw errors.
        """
        if not isinstance(payload, (bytes, bytearray)) or not payload:
            raise ValueError("Webhook payload must be non-empty bytes.")

        norm_headers = normalize_webhook_headers(headers)
        effective_sig = (norm_headers.get("x-razorpay-signature") or (signature_header or "")).strip()
        secret = settings.RAZORPAY_WEBHOOK_SECRET

        if _is_missing_or_placeholder_secret(secret):
            logger.error("RAZORPAY_WEBHOOK_SECRET is unconfigured or placeholder. Rejecting webhook.")
            raise ValueError("Razorpay webhook secret is not configured.")
        assert secret is not None

        if not effective_sig or any(ch.isspace() for ch in effective_sig):
            raise ValueError("Missing or malformed X-Razorpay-Signature header.")

        # Validate hex format safely before timing-safe digest compare
        sig_lower = effective_sig.lower()
        if len(sig_lower) != 64 or any(c not in "0123456789abcdef" for c in sig_lower):
            logger.warning("Malformed Razorpay webhook signature format.")
            raise ValueError("Invalid Razorpay webhook signature.")

        expected_sig = hmac.new(
            secret.strip().encode("utf-8"),
            bytes(payload),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(expected_sig, sig_lower):
            logger.warning("Razorpay webhook HMAC signature verification failed.")
            raise ValueError("Invalid Razorpay webhook signature.")

        try:
            parsed = json.loads(bytes(payload).decode("utf-8"))
        except Exception:
            raise ValueError("Malformed Razorpay webhook JSON payload.") from None

        if not isinstance(parsed, dict):
            raise ValueError("Webhook payload must decode to a JSON object.")

        return parsed

    def verify_checkout_signature(self, payment_id: str, subscription_id: str, signature: str) -> bool:
        """
        Fail-closed verification of Razorpay Checkout signature for subscription authorization.
        Formula: HMAC-SHA256(payment_id + "|" + subscription_id, RAZORPAY_KEY_SECRET)
        Rejects mock_sig_/sub_mock_, missing/placeholder secrets, and malformed inputs in all environments.
        """
        if not isinstance(payment_id, str) or not isinstance(subscription_id, str) or not isinstance(signature, str):
            return False

        pay_clean = payment_id.strip()
        sub_clean = subscription_id.strip()
        sig_clean = signature.strip()

        if not pay_clean or not sub_clean or not sig_clean:
            return False
        if any(ch.isspace() for ch in pay_clean) or any(ch.isspace() for ch in sub_clean) or any(ch.isspace() for ch in sig_clean):
            return False

        # Never permit synthetic mock signatures or mock subscription IDs in signature verification
        if sub_clean.lower().startswith("sub_mock_") or sig_clean.lower().startswith("mock_sig_"):
            logger.warning("Rejected synthetic mock Razorpay checkout signature or subscription ID.")
            return False

        secret = settings.RAZORPAY_KEY_SECRET
        if _is_missing_or_placeholder_secret(secret):
            logger.error("RAZORPAY_KEY_SECRET is unconfigured or placeholder. Checkout signature verification failed closed.")
            return False
        assert secret is not None

        sig_lower = sig_clean.lower()
        if len(sig_lower) != 64 or any(c not in "0123456789abcdef" for c in sig_lower):
            return False

        message = f"{pay_clean}|{sub_clean}".encode("utf-8")
        expected_sig = hmac.new(secret.strip().encode("utf-8"), message, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected_sig, sig_lower)

    def normalize_webhook_event(
        self,
        raw_event: Dict[str, Any],
        sync_db: Session,
        *,
        webhook_event_id: Optional[str] = None,
    ) -> NormalizedSubscriptionEvent:
        """
        Normalizes Razorpay subscription, payment, refund, and dispute webhook events.
        Handled events:
        - subscription.authenticated
        - subscription.activated
        - subscription.charged
        - subscription.halted
        - subscription.cancelled
        - payment.failed
        - refund.processed / refund.created / payment.refunded
        - payment.dispute.created / payment.dispute.under_review / payment.dispute.lost / payment.dispute.won / payment.dispute.closed
        """
        event_name = raw_event.get("event", "")
        payload = raw_event.get("payload", {})
        sub_entity = payload.get("subscription", {}).get("entity", {})
        pay_entity = payload.get("payment", {}).get("entity", {})
        refund_entity = payload.get("refund", {}).get("entity", {})
        dispute_entity = payload.get("dispute", {}).get("entity", {})

        sub_id = sub_entity.get("id") or pay_entity.get("subscription_id")
        pay_id = pay_entity.get("id") or refund_entity.get("payment_id") or dispute_entity.get("payment_id")
        customer_id = sub_entity.get("customer_id") or pay_entity.get("customer_id")
        notes = sub_entity.get("notes") or pay_entity.get("notes") or {}

        org_id_str = notes.get("organization_id")
        plan = notes.get("plan")
        interval = notes.get("interval", "month")

        def _opt_int(val: Any) -> Optional[int]:
            if isinstance(val, int):
                return val
            if isinstance(val, str) and val.strip().isdigit():
                return int(val.strip())
            return None

        # NOTE: Razorpay payment.entity.fee and payment.entity.tax are gateway processing fees
        # (MDR + GST on MDR) deducted from merchant settlement, NOT customer indirect sales tax.
        # Only deduct explicit customer tax fields if passed in notes.
        raw_pay_amount = pay_entity.get("amount") if isinstance(pay_entity.get("amount"), int) else None
        customer_tax_amount = _opt_int(notes.get("tax_amount_minor") or notes.get("customer_tax_amount_minor")) or 0
        discount_amount = _opt_int(notes.get("discount_amount_minor")) or 0
        net_amount = max(0, raw_pay_amount - customer_tax_amount) if raw_pay_amount is not None else None

        raw_created_ts = raw_event.get("created_at")
        event_ts: Optional[datetime] = None
        if isinstance(raw_created_ts, (int, float)) and not isinstance(raw_created_ts, bool):
            try:
                if raw_created_ts > 0:
                    event_ts = datetime.fromtimestamp(float(raw_created_ts), tz=timezone.utc)
            except Exception:
                event_ts = None
        elif isinstance(raw_created_ts, str) and raw_created_ts.strip().isdigit():
            try:
                ts_num = int(raw_created_ts.strip())
                if ts_num > 0:
                    event_ts = datetime.fromtimestamp(ts_num, tz=timezone.utc)
            except Exception:
                event_ts = None

        refund_id = refund_entity.get("id")
        dispute_id = dispute_entity.get("id")

        if webhook_event_id is not None:
            validated_header_id = validate_razorpay_event_id(webhook_event_id)
            if not validated_header_id:
                raise ValueError("Invalid X-Razorpay-Event-Id header format.")
            event_id = validated_header_id
        elif raw_event.get("id") is not None:
            validated_body_id = validate_razorpay_event_id(raw_event.get("id"))
            if not validated_body_id:
                raise ValueError("Invalid Razorpay event identifier format.")
            event_id = validated_body_id
        else:
            canonical_basis = json.dumps(
                {
                    "event": event_name,
                    "sub_id": sub_id,
                    "pay_id": pay_id,
                    "refund_id": refund_id,
                    "dispute_id": dispute_id,
                    "created_at": raw_created_ts,
                },
                sort_keys=True,
                default=str,
            ).encode("utf-8")
            event_id = f"rzp_digest_{hashlib.sha256(canonical_basis).hexdigest()[:32]}"

        org_uuid: Optional[uuid.UUID] = None
        if org_id_str:
            try:
                org_uuid = uuid.UUID(org_id_str)
            except Exception:
                pass

        # If org not found in payload notes, lookup active subscription record in database
        if not org_uuid and sub_id:
            sub = sync_db.execute(
                select(Subscription).where(
                    (Subscription.razorpay_subscription_id == sub_id)
                    | (Subscription.provider_subscription_id == sub_id)
                )
            ).scalar_one_or_none()
            if sub:
                org_uuid = sub.organization_id
                if not plan:
                    plan = sub.plan
                if not interval:
                    interval = sub.billing_interval

        # Extract period timestamps
        period_start = None
        period_end = None
        if sub_entity.get("current_start"):
            try:
                period_start = datetime.fromtimestamp(sub_entity["current_start"], tz=timezone.utc)
            except Exception:
                pass
        if sub_entity.get("current_end"):
            try:
                period_end = datetime.fromtimestamp(sub_entity["current_end"], tz=timezone.utc)
            except Exception:
                pass

        # Event type normalization
        if event_name in ("subscription.activated", "subscription.authenticated"):
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type="subscription_activated",
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                plan=plan or "basic",
                interval=interval,
                currency="inr",
                amount=raw_pay_amount,
                gross_amount=raw_pay_amount,
                tax_amount=customer_tax_amount,
                discount_amount=discount_amount,
                net_amount=net_amount,
                status="active",
                current_period_start=period_start,
                current_period_end=period_end,
                event_timestamp=event_ts,
                metadata=notes,
            )

        elif event_name == "subscription.charged":
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type="subscription_charged",
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                plan=plan or "basic",
                interval=interval,
                currency="inr",
                amount=raw_pay_amount,
                gross_amount=raw_pay_amount,
                tax_amount=customer_tax_amount,
                discount_amount=discount_amount,
                net_amount=net_amount,
                status="active",
                current_period_start=period_start,
                current_period_end=period_end,
                event_timestamp=event_ts,
                metadata=notes,
            )

        elif event_name in ("refund.processed", "refund.created", "payment.refunded"):
            refund_amt = refund_entity.get("amount")
            if not isinstance(refund_amt, int):
                refund_amt = pay_entity.get("amount_refunded") if isinstance(pay_entity.get("amount_refunded"), int) else None
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type="refund_succeeded",
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                currency="inr",
                amount=raw_pay_amount,
                refund_id=str(refund_id).strip() if refund_id else None,
                refund_amount=refund_amt,
                status="refunded",
                event_timestamp=event_ts,
                metadata={"refund_id": refund_id},
            )

        elif event_name in (
            "payment.dispute.created",
            "payment.dispute.under_review",
            "payment.dispute.lost",
            "payment.dispute.won",
            "payment.dispute.closed",
        ):
            raw_disp_status = str(dispute_entity.get("status") or "").strip().lower()
            if event_name == "payment.dispute.lost" or raw_disp_status == "lost":
                norm_type = "dispute_lost"
                disp_status = "lost"
            elif event_name in ("payment.dispute.won", "payment.dispute.closed") or raw_disp_status in ("won", "closed"):
                norm_type = "dispute_won"
                disp_status = "won"
            else:
                norm_type = "dispute_opened"
                disp_status = "open"
            disp_amt = dispute_entity.get("amount") if isinstance(dispute_entity.get("amount"), int) else None
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type=norm_type,
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                currency="inr",
                dispute_id=str(dispute_id).strip() if dispute_id else None,
                dispute_status=disp_status,
                disputed_amount=disp_amt,
                status=norm_type,
                event_timestamp=event_ts,
                metadata={"dispute_id": dispute_id, "dispute_status": disp_status},
            )

        elif event_name == "subscription.halted":
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type="subscription_halted",
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                plan=plan,
                interval=interval,
                currency="inr",
                status="past_due",
                event_timestamp=event_ts,
                metadata={"reason": "mandate_halted"},
            )

        elif event_name == "subscription.cancelled":
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type="subscription_cancelled",
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                plan="free",
                status="canceled",
                cancel_at_period_end=False,
                event_timestamp=event_ts,
            )

        elif event_name == "payment.failed":
            return NormalizedSubscriptionEvent(
                provider="razorpay",
                event_type="payment_failed",
                raw_event_type=event_name,
                provider_event_id=event_id,
                organization_id=org_uuid,
                provider_customer_id=customer_id,
                provider_subscription_id=sub_id,
                provider_payment_id=pay_id,
                currency="inr",
                amount=raw_pay_amount,
                status="past_due",
                event_timestamp=event_ts,
                metadata={
                    "error_code": pay_entity.get("error_code"),
                    "error_description": pay_entity.get("error_description"),
                },
            )

        return NormalizedSubscriptionEvent(
            provider="razorpay",
            event_type=event_name,
            raw_event_type=event_name,
            provider_event_id=event_id,
            organization_id=org_uuid,
            provider_customer_id=customer_id,
            provider_subscription_id=sub_id,
            status="active" if "active" in event_name else "pending",
            event_timestamp=event_ts,
            metadata=raw_event,
        )
