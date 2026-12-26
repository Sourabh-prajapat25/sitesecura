"""
Scanly API - Multi-Gateway Billing & Subscription Service (Razorpay & Stripe)
Handles checkout sessions, customer portal creation, payment verification, in-app cancellation,
and idempotent webhook processing for both Razorpay and Stripe.
Preserves strict open-redirect sanitization and RBAC user roles.
"""
import ipaddress
import uuid
import logging
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Mapping, Tuple
from urllib.parse import urlparse
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import stripe

from app.core.config import settings
from app.core.pricing import (
    normalize_currency,
    normalize_interval,
    resolve_trusted_pricing,
    resolve_provider_plan_id,
)
from app.models.billing import Subscription, PaymentTransaction, PaymentWebhookEvent
from app.models.user import Organization, User
from app.models.alert import AuditLog
from app.services.audit_service import record_audit_event_sync
from app.services.billing_email_service import (
    BillingNotificationSpec,
    build_payment_failed_spec,
    build_payment_success_spec,
    build_refund_processed_spec,
    build_subscription_activated_spec,
    build_subscription_canceled_spec,
    dispatch_billing_notifications_batch,
)
from app.services.monitoring_service import (
    pause_organization_monitoring_for_lapse_sync,
    restore_subscription_monitoring_sync,
)
from app.services.partner_commission_service import (
    CommissionProcessResult,
    dispatch_commission_notifications_batch,
    process_dispute_for_commission,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
)
from app.services.payment_providers import (
    get_payment_provider,
    get_stripe_provider,
    get_razorpay_provider,
    resolve_payment_provider,
    resolve_provider_for_currency,
    normalize_webhook_headers,
)
from app.services.payment_providers.razorpay_provider import validate_razorpay_event_id

logger = logging.getLogger(__name__)

if settings.STRIPE_SECRET_KEY:
    stripe.api_key = settings.STRIPE_SECRET_KEY


def _ensure_utc_dt(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _select_subscription_for_update(sync_db: Session, org_id: uuid.UUID) -> Optional[Subscription]:
    stmt = select(Subscription).where(Subscription.organization_id == org_id)
    try:
        bind = sync_db.get_bind()
        dialect_name = getattr(getattr(bind, "dialect", None), "name", None)
        if isinstance(dialect_name, str) and dialect_name != "sqlite":
            stmt = stmt.with_for_update()
    except Exception:
        pass
    return sync_db.execute(stmt).scalar_one_or_none()


def sanitize_return_url(raw_url: Optional[str], default_path: str) -> str:
    """
    Validates and sanitizes return URLs to prevent open redirect / XSS vulnerabilities (CWE-601).
    Enforces strict scheme checks, rejects userinfo (@) / control chars / backslashes,
    blocks private/internal IPs, and strips localhost outside development/test.
    """
    app_url = (settings.NEXT_PUBLIC_APP_URL or "http://localhost:3000").strip().rstrip("/")
    safe_default_path = default_path if (default_path.startswith("/") and not default_path.startswith("//")) else "/dashboard/billing"
    fallback_url = f"{app_url}{safe_default_path}"

    if not raw_url or not isinstance(raw_url, str):
        return fallback_url

    cleaned = raw_url.strip()
    if not cleaned:
        return fallback_url

    # Reject control characters, newlines, null bytes, and backslashes (e.g., /\evil.com)
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in cleaned) or "\\" in cleaned:
        logger.warning("Rejected return URL containing control chars or backslashes.")
        return fallback_url

    # Relative paths like '/billing/success' or '/dashboard/billing' are safe
    if cleaned.startswith("/"):
        if cleaned.startswith("//"):
            logger.warning("Rejected protocol-relative return URL.")
            return fallback_url
        return f"{app_url}{cleaned}"

    is_restricted_env = settings.ENVIRONMENT.lower() in ("production", "prod", "staging")
    allowed_schemes = ("https",) if is_restricted_env else ("https", "http")

    try:
        parsed = urlparse(cleaned)
        scheme = (parsed.scheme or "").lower()
        if scheme not in allowed_schemes:
            logger.warning("Rejected return URL with disallowed scheme.")
            return fallback_url

        # Strictly reject userinfo (username/password/@) e.g. javascript://sitesecura.com or https://sitesecura.com@evil.com
        if parsed.username is not None or parsed.password is not None or "@" in (parsed.netloc or ""):
            logger.warning("Rejected return URL containing userinfo.")
            return fallback_url

        # Validate port parsing safely
        _ = parsed.port

        hostname = (parsed.hostname or "").strip().rstrip(".").lower()
        if not hostname:
            return fallback_url

        # Reject private, loopback, link-local, internal, or arbitrary IP literals
        try:
            ip_obj = ipaddress.ip_address(hostname)
            if is_restricted_env:
                logger.warning("Rejected IP literal return URL in restricted environment.")
                return fallback_url
            is_allowed_dev_loopback = str(ip_obj) in ("127.0.0.1", "::1")
            if not is_allowed_dev_loopback or ip_obj.is_link_local or ip_obj.is_multicast:
                logger.warning("Rejected non-loopback IP return URL.")
                return fallback_url
        except ValueError:
            pass

        if is_restricted_env and hostname in ("localhost", "127.0.0.1", "::1"):
            logger.warning("Rejected localhost return URL in restricted environment.")
            return fallback_url

        if hostname.endswith(".local") or hostname.endswith(".internal") or hostname.endswith(".localhost"):
            logger.warning("Rejected internal hostname return URL.")
            return fallback_url

        allowed_hosts = {"sitesecura.com", "app.sitesecura.com", "scanly.io", "app.scanly.io"}
        if not is_restricted_env:
            allowed_hosts.update({"localhost", "127.0.0.1"})

        for origin in [app_url, *list(getattr(settings, "CORS_ORIGINS", []) or [])]:
            if not origin:
                continue
            p_origin = urlparse(origin)
            if p_origin.hostname:
                origin_host = p_origin.hostname.strip().rstrip(".").lower()
                if is_restricted_env and origin_host in ("localhost", "127.0.0.1", "::1"):
                    continue
                allowed_hosts.add(origin_host)

        if hostname in allowed_hosts:
            return cleaned
    except Exception as e:
        logger.warning(f"Error parsing return URL ({type(e).__name__}).")

    logger.warning(f"Rejected open redirect attempt with unapproved URL. Using default '{safe_default_path}'.")
    return fallback_url


def create_checkout_session(
    organization: Organization,
    user: User,
    plan_name: str,
    interval: str = "month",
    currency: Optional[str] = None,
    provider: Optional[str] = None,
    success_url: Optional[str] = None,
    cancel_url: Optional[str] = None,
    subscription: Optional[Subscription] = None,
    *,
    allow_cross_provider_switch: bool = True,
) -> Dict[str, Any]:
    """
    Creates a checkout session strictly aligned to currency-provider policy:
      - INR -> Razorpay
      - USD -> Dodo Payments
    Stripe is never selected for customer checkout.
    """
    # Resolve preloaded subscription safely without triggering MissingGreenlet
    sub = subscription
    if sub is None:
        try:
            from sqlalchemy.orm import attributes
            state = attributes.instance_state(organization)
            if "subscription" in state.dict:
                sub = state.dict["subscription"]
            elif hasattr(organization, "subscription") and not hasattr(organization, "_sa_instance_state"):
                sub = organization.subscription
        except Exception:
            pass

    target_currency = normalize_currency(currency, strict=True) if currency is not None else "inr"
    expected_provider = resolve_provider_for_currency(target_currency)

    if provider is not None and str(provider).strip():
        prov_clean = str(provider).strip().lower()
        if prov_clean == "stripe":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "LEGACY_PROVIDER_UNSUPPORTED",
                        "message": f"Legacy provider 'stripe' is disabled for customer checkout; currency '{target_currency}' requires '{expected_provider}'.",
                    }
                },
            )
        if prov_clean != expected_provider:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "CURRENCY_PROVIDER_MISMATCH",
                        "message": f"Currency '{target_currency}' requires provider '{expected_provider}', not '{prov_clean}'.",
                    }
                },
            )

    target_interval = normalize_interval(interval)

    if sub and getattr(sub, "status", None) in ("active", "trialing", "past_due", "on_hold", "paused"):
        existing_plan = str(getattr(sub, "plan", "") or "").lower()
        existing_interval = normalize_interval(getattr(sub, "billing_interval", None) or "month")
        raw_sub_provider = str(getattr(sub, "provider", "") or "").lower()
        raw_sub_currency = getattr(sub, "currency", None)
        if raw_sub_provider == "razorpay":
            existing_currency = "inr"
        elif raw_sub_provider in ("dodo", "stripe"):
            existing_currency = "usd"
        elif raw_sub_currency:
            existing_currency = str(raw_sub_currency).lower()
        else:
            existing_currency = target_currency

        if (
            not allow_cross_provider_switch
            and existing_plan not in ("", "free")
            and (
                existing_currency != target_currency
                or (raw_sub_provider in ("razorpay", "dodo", "stripe") and raw_sub_provider != expected_provider)
            )
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "CROSS_CURRENCY_SWITCH_NOT_ALLOWED",
                        "message": (
                            f"Active {existing_currency.upper()} ({raw_sub_provider}) subscription cannot be switched "
                            f"to {target_currency.upper()} ({expected_provider}) in place. Preserve or cancel your existing "
                            "subscription cleanly first."
                        ),
                    }
                },
            )

        # Same plan, same interval, and same currency -> already subscribed cleanly
        if (
            getattr(sub, "status", None) in ("active", "trialing")
            and existing_plan == plan_name.lower()
            and existing_interval == target_interval
            and existing_currency == target_currency
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "ACTIVE_SUBSCRIPTION_EXISTS",
                        "message": f"Organization is already subscribed to the {plan_name} ({target_interval}) plan.",
                    }
                },
            )

    target_provider = get_payment_provider(provider_name=expected_provider, currency=target_currency)
    target_provider_name = target_provider.get_provider_name()

    # Verify old subscription state when switching providers/intervals without cancelling it yet!
    replaces_provider: Optional[str] = None
    replaces_subscription_id: Optional[str] = None
    if sub and getattr(sub, "status", None) in ("active", "trialing", "past_due", "on_hold") and str(getattr(sub, "plan", "free")).lower() != "free":
        old_sub_id = (
            getattr(sub, "provider_subscription_id", None)
            or getattr(sub, "razorpay_subscription_id", None)
            or getattr(sub, "stripe_subscription_id", None)
        )
        if old_sub_id:
            replaces_provider = getattr(sub, "provider", None)
            replaces_subscription_id = old_sub_id

    checkout_kwargs: Dict[str, Any] = {
        "organization": organization,
        "user": user,
        "plan_name": plan_name,
        "interval": interval,
        "currency": target_currency,
        "success_url": success_url,
        "cancel_url": cancel_url,
    }
    if target_provider_name == "dodo" and sub is not None:
        checkout_kwargs["subscription"] = sub

    result = target_provider.create_checkout_session(**checkout_kwargs)

    resolved_product_id: Optional[str] = None
    try:
        resolved_product_id = resolve_provider_plan_id(result.plan, result.interval, result.currency, result.provider)
    except Exception:
        resolved_product_id = None

    notes_dict = result.notes if isinstance(getattr(result, "notes", None), dict) else {}

    return {
        "checkout_url": result.checkout_url or "",
        "session_id": result.session_id or result.subscription_id or "",
        "provider": result.provider,
        "subscription_id": result.subscription_id,
        "key_id": result.key_id,
        "amount": result.amount,
        "currency": result.currency,
        "plan": result.plan,
        "interval": result.interval,
        "product_id": resolved_product_id,
        "replaces_provider": replaces_provider,
        "replaces_subscription_id": replaces_subscription_id,
        "checkout_correlation_id": notes_dict.get("checkout_correlation_id"),
    }


def reconcile_dodo_checkout_session_status(
    *,
    session_id: str,
    organization: Organization,
    sync_db: Session,
    subscription: Optional[Subscription] = None,
    require_dodo_context: bool = True,
    commit: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Reconciles a Dodo Payments checkout session via authoritative Dodo SDK retrieval.
    Supports correlation by either provider checkout_session_id or server-generated session_ref
    (`checkout_correlation_id`) stored in CHECKOUT_INITIATED audit records.
    Enforces strict organization ownership, fail-closed payment verification, and idempotency.
    """
    clean_session_id = (session_id or "").strip()
    if not clean_session_id:
        return None

    org_id = organization.id

    # 1. Locate matching CHECKOUT_INITIATED audit by exact entity_id or checkout_correlation_id
    matched_audit: Optional[AuditLog] = sync_db.execute(
        select(AuditLog)
        .where(
            AuditLog.action == "CHECKOUT_INITIATED",
            AuditLog.entity_id == clean_session_id,
        )
        .order_by(AuditLog.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    if matched_audit is None:
        recent_audits = sync_db.execute(
            select(AuditLog)
            .where(AuditLog.action == "CHECKOUT_INITIATED")
            .order_by(AuditLog.created_at.desc())
            .limit(200)
        ).scalars().all()
        for candidate in recent_audits:
            c_meta = candidate.metadata_json or {}
            if c_meta.get("checkout_correlation_id") == clean_session_id:
                matched_audit = candidate
                break

    if matched_audit is not None:
        if matched_audit.organization_id != org_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Checkout session was not found."}},
            )
        audit_provider = str((matched_audit.metadata_json or {}).get("provider") or "").lower()
        if audit_provider != "dodo":
            return None
    else:
        # Unknown/foreign/uncorrelated Dodo session tokens must fail closed
        if clean_session_id.startswith(("cks_", "dodo_ref_")):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Checkout session was not found."}},
            )
        if require_dodo_context:
            return None

    audit_meta = (matched_audit.metadata_json or {}) if matched_audit else {}
    dodo_session_id = str(matched_audit.entity_id) if (matched_audit and matched_audit.entity_id) else clean_session_id

    sub = subscription
    if sub is None:
        sub = sync_db.execute(
            select(Subscription).where(Subscription.organization_id == org_id).limit(1)
        ).scalar_one_or_none()

    # Fast idempotent path if webhook/prior poll already recorded succeeded tx for this Dodo session
    existing_session_txs = sync_db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.organization_id == org_id,
            PaymentTransaction.provider == "dodo",
            PaymentTransaction.status == "succeeded",
        )
        .order_by(PaymentTransaction.created_at.desc())
        .limit(25)
    ).scalars().all()
    for tx in existing_session_txs:
        tx_meta = tx.metadata_json or {}
        if tx_meta.get("checkout_session_id") == dodo_session_id:
            if sub and sub.status in ("active", "trialing") and sub.provider == "dodo" and sub.plan != "free":
                return {
                    "session_id": clean_session_id,
                    "checkout_session_id": dodo_session_id,
                    "status": "complete",
                    "plan": sub.plan,
                    "is_active": True,
                    "provider": "dodo",
                    "payment_status": "succeeded",
                    "billing_interval": sub.billing_interval or "month",
                    "currency": sub.currency or "usd",
                    "amount": tx.amount if tx.amount is not None else sub.amount_cents,
                    "subscription_status": sub.status,
                }

    from app.core.pricing import resolve_plan_from_dodo_product_id
    from app.services.dodo_webhook_service import _cancel_replaced_subscription_safely, _sync_monitoring_restore_if_eligible
    from app.services.payment_providers import get_dodo_provider
    from app.services.payment_providers.dodo_provider import _is_valid_dodo_customer_id

    dodo = get_dodo_provider()
    sess = dodo.retrieve_checkout_session(dodo_session_id)
    payment_status = str(sess.get("payment_status") or "").strip().lower()
    current_plan = sub.plan if sub else "free"

    if payment_status == "failed":
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "failed",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": "failed",
        }
    if payment_status in ("cancelled", "canceled"):
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "canceled",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": payment_status,
        }
    if payment_status == "expired":
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "expired",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": "expired",
        }

    if payment_status != "succeeded":
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "pending",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": payment_status or "unknown",
        }

    payment_id = str(sess.get("payment_id") or "").strip()
    if not payment_id:
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "pending",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": "succeeded",
        }

    payment_data = dodo.retrieve_payment(payment_id)
    auth_pay_status = str(payment_data.get("status") or "").strip().lower()
    if auth_pay_status == "failed":
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "failed",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": "failed",
        }
    if auth_pay_status in ("cancelled", "canceled"):
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "canceled",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": auth_pay_status,
        }
    if auth_pay_status != "succeeded":
        return {
            "session_id": clean_session_id,
            "checkout_session_id": dodo_session_id,
            "status": "pending",
            "plan": current_plan,
            "is_active": False,
            "provider": "dodo",
            "payment_status": auth_pay_status or "unknown",
        }

    pay_meta = payment_data.get("metadata") if isinstance(payment_data.get("metadata"), dict) else {}
    pay_org = pay_meta.get("organization_id")
    if pay_org and str(pay_org) != str(org_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Checkout session was not found."}},
        )

    pay_currency = str(payment_data.get("currency") or "usd").strip().lower()
    if pay_currency != "usd":
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"error": {"code": "CURRENCY_MISMATCH", "message": "Dodo payment currency did not match expected USD billing."}},
        )

    intended_plan = str(audit_meta.get("plan") or pay_meta.get("plan") or "").strip().lower()
    intended_interval = normalize_interval(str(audit_meta.get("interval") or pay_meta.get("interval") or "month"))

    raw_product_id = payment_data.get("product_id") or audit_meta.get("product_id")
    if raw_product_id:
        mapped = resolve_plan_from_dodo_product_id(str(raw_product_id))
        if not mapped:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "UNKNOWN_DODO_PRODUCT", "message": "Dodo payment product could not be mapped to a trusted plan."}},
            )
        plan, interval = mapped
        if intended_plan and intended_plan != plan:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "CHECKOUT_PLAN_MISMATCH", "message": "Checkout session plan mismatch."}},
            )
    else:
        plan = intended_plan
        interval = intended_interval

    if plan not in ("basic", "pro", "agency"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_RESOLVED_PLAN", "message": "Unable to resolve a valid paid plan from Dodo checkout."}},
        )

    pricing = resolve_trusted_pricing(plan, interval, "usd")
    raw_total = payment_data.get("total_amount")
    raw_tax = payment_data.get("tax") if isinstance(payment_data.get("tax"), int) and not isinstance(payment_data.get("tax"), bool) else 0
    if isinstance(raw_total, int) and not isinstance(raw_total, bool):
        if raw_total <= 0 or (raw_total - max(0, raw_tax)) < pricing.amount_subunits:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "PAYMENT_AMOUNT_UNDERPAID", "message": "Paid amount was lower than authoritative plan pricing."}},
            )

    existing_tx = sync_db.execute(
        select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == payment_id).limit(1)
    ).scalar_one_or_none()
    if existing_tx and existing_tx.organization_id != org_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Checkout session was not found."}},
        )

    now_utc = datetime.now(timezone.utc)
    dodo_sub_id = str(payment_data.get("subscription_id") or "").strip() or None
    dodo_cust_id = _is_valid_dodo_customer_id(payment_data.get("customer_id"))

    # Safely cancel previous subscription if switching providers or upgrading across subscriptions
    effective_new_sub_id = dodo_sub_id or dodo_session_id
    if sub and sub.plan not in (None, "free") and sub.status not in ("canceled", "expired", "incomplete_expired"):
        old_sub_id = sub.provider_subscription_id or sub.razorpay_subscription_id or sub.stripe_subscription_id
        if old_sub_id and old_sub_id != effective_new_sub_id and (sub.provider != "dodo" or (dodo_sub_id and old_sub_id != dodo_sub_id)):
            _cancel_replaced_subscription_safely(sync_db, sub, "dodo", effective_new_sub_id, plan)

    was_sub_already_active = False
    state_changed = False
    if sub:
        was_sub_already_active = (
            sub.provider == "dodo"
            and sub.status == "active"
            and sub.plan == plan
            and sub.billing_interval == interval
            and (not dodo_sub_id or sub.provider_subscription_id == dodo_sub_id)
        )
        if not was_sub_already_active:
            state_changed = True
        sub.provider = "dodo"
        sub.currency = "usd"
        sub.plan = plan
        sub.billing_interval = interval
        sub.amount_cents = pricing.amount_subunits
        sub.status = "active"
        sub.cancel_at_period_end = False
        sub.razorpay_subscription_id = None
        sub.stripe_subscription_id = None
        if dodo_sub_id:
            sub.provider_subscription_id = dodo_sub_id
        elif not sub.provider_subscription_id:
            sub.provider_subscription_id = dodo_session_id
        if dodo_cust_id:
            sub.provider_customer_id = dodo_cust_id
        sub.last_payment_succeeded_at = sub.last_payment_succeeded_at or now_utc
    else:
        state_changed = True
        sub = Subscription(
            organization_id=org_id,
            provider="dodo",
            provider_customer_id=dodo_cust_id,
            provider_subscription_id=dodo_sub_id or dodo_session_id,
            currency="usd",
            billing_interval=interval,
            amount_cents=pricing.amount_subunits,
            plan=plan,
            status="active",
            cancel_at_period_end=False,
            last_payment_succeeded_at=now_utc,
        )
        sync_db.add(sub)
        sync_db.flush()

    created_new_tx = False
    tx = existing_tx
    gross_minor = raw_total if isinstance(raw_total, int) and not isinstance(raw_total, bool) else pricing.amount_subunits
    net_minor = max(0, gross_minor - max(0, raw_tax))
    if tx is None:
        tx = PaymentTransaction(
            organization_id=org_id,
            provider="dodo",
            provider_payment_id=payment_id,
            provider_subscription_id=dodo_sub_id or dodo_session_id,
            provider_event_id=f"dodo_session_reconcile:{payment_id}",
            amount=gross_minor,
            gross_amount_minor=gross_minor,
            tax_amount_minor=raw_tax,
            discount_amount_minor=0,
            net_amount_minor=net_minor,
            currency="usd",
            status="succeeded",
            plan=plan,
            billing_interval=interval,
            payment_method=payment_data.get("payment_method"),
            payment_succeeded_at=now_utc,
            metadata_json={
                "source": "dodo_session_status_reconciliation",
                "checkout_session_id": dodo_session_id,
                **({"invoice_url": payment_data["invoice_url"]} if payment_data.get("invoice_url") else {}),
            },
        )
        try:
            with sync_db.begin_nested():
                sync_db.add(tx)
                sync_db.flush()
            created_new_tx = True
        except IntegrityError:
            tx = sync_db.execute(
                select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == payment_id).limit(1)
            ).scalar_one_or_none()
    else:
        tx_meta_upd = dict(tx.metadata_json or {})
        meta_dirty = False
        if not tx_meta_upd.get("checkout_session_id"):
            tx_meta_upd["checkout_session_id"] = dodo_session_id
            meta_dirty = True
        if payment_data.get("invoice_url") and not tx_meta_upd.get("invoice_url"):
            tx_meta_upd["invoice_url"] = payment_data["invoice_url"]
            meta_dirty = True
        if raw_tax > 0 and (tx.tax_amount_minor in (None, 0)):
            tx.amount = gross_minor
            tx.gross_amount_minor = gross_minor
            tx.tax_amount_minor = raw_tax
            tx.net_amount_minor = net_minor
            tx_meta_upd["tax_amount_minor"] = raw_tax
            meta_dirty = True
        if not tx.payment_method and payment_data.get("payment_method"):
            tx.payment_method = payment_data.get("payment_method")
        if meta_dirty:
            tx.metadata_json = tx_meta_upd

    pending_notifications: List[CommissionProcessResult] = []
    pending_billing_emails: List[BillingNotificationSpec] = []
    if created_new_tx and tx is not None:
        try:
            with sync_db.begin_nested():
                comm_res = process_payment_transaction_for_commission(
                    sync_db,
                    payment_tx_id=tx.id,
                    provider_event_id=f"dodo_session_reconcile:{payment_id}",
                    payment_timestamp=now_utc,
                )
            pending_notifications.append(comm_res)
        except Exception as exc:
            logger.warning("dodo_session_commission_hook_failed tx_id=%s error_type=%s", tx.id, type(exc).__name__)

    if state_changed or created_new_tx:
        _sync_monitoring_restore_if_eligible(sync_db, org_id, plan, now_utc)
        record_audit_event_sync(
            db=sync_db,
            action="PLAN_CHANGED",
            entity_type="SUBSCRIPTION",
            organization_id=org_id,
            entity_id=str(sub.id),
            metadata={"new_plan": plan, "interval": interval, "source": "dodo_session_status", "checkout_session_id": dodo_session_id},
        )
        record_audit_event_sync(
            db=sync_db,
            action="PLAN_SELECTION_COMPLETED",
            entity_type="ONBOARDING",
            organization_id=org_id,
            entity_id=str(org_id),
            metadata={"plan": plan, "source": "dodo_session_status"},
        )
        if not was_sub_already_active:
            act_spec = build_subscription_activated_spec(
                organization_id=org_id,
                provider="dodo",
                plan=plan,
                interval=interval,
                currency="usd",
                subscription_ref=dodo_sub_id or dodo_session_id,
                activated_at=now_utc,
                current_period_end=sub.current_period_end if sub else None,
            )
            if act_spec is not None:
                pending_billing_emails.append(act_spec)
        if created_new_tx and tx is not None:
            pay_spec = build_payment_success_spec(
                organization_id=org_id,
                provider="dodo",
                plan=plan,
                amount_minor=tx.amount,
                currency="usd",
                payment_id=payment_id,
                paid_at=now_utc,
                billing_interval=interval,
                invoice_url=payment_data.get("invoice_url"),
            )
            if pay_spec is not None:
                pending_billing_emails.append(pay_spec)

    if commit:
        sync_db.commit()
    else:
        sync_db.flush()

    if pending_notifications and commit:
        dispatch_commission_notifications_batch(pending_notifications, sync_db=sync_db)
    if pending_billing_emails and commit:
        dispatch_billing_notifications_batch(pending_billing_emails, sync_db=sync_db)

    res_payload: Dict[str, Any] = {
        "session_id": clean_session_id,
        "checkout_session_id": dodo_session_id,
        "status": "complete",
        "plan": plan,
        "is_active": True,
        "provider": "dodo",
        "payment_status": "succeeded",
        "billing_interval": interval,
        "currency": "usd",
        "amount": raw_total if isinstance(raw_total, int) and not isinstance(raw_total, bool) else pricing.amount_subunits,
        "subscription_status": sub.status if sub else "active",
    }
    if not commit and pending_notifications:
        res_payload["_pending_commission_notifications"] = pending_notifications
    if not commit and pending_billing_emails:
        res_payload["_pending_billing_notifications"] = pending_billing_emails
    return res_payload


def create_customer_portal_session(
    organization: Organization,
    return_url: Optional[str] = None,
    subscription: Optional[Subscription] = None,
) -> str:
    """
    Generates a billing management session.
    Routes Stripe customers to Stripe Billing Portal and Razorpay customers to in-app billing.
    Safely resolves subscription without triggering MissingGreenlet.
    """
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

    prov = str(getattr(sub, "provider", "") or "").strip().lower() if sub else ""
    is_synthetic_free = (
        sub is None
        or (
            getattr(sub, "plan", "free") == "free"
            and not getattr(sub, "provider_subscription_id", None)
            and not getattr(sub, "stripe_subscription_id", None)
            and not getattr(sub, "razorpay_subscription_id", None)
            and (getattr(sub, "amount_cents", None) in (None, 0))
            and prov in ("", "stripe", "none")
        )
    )
    if is_synthetic_free or prov not in ("razorpay", "dodo", "stripe"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "NO_ACTIVE_SUBSCRIPTION",
                    "message": "Free plan accounts do not have a gateway billing portal.",
                }
            },
        )

    provider_instance = get_stripe_provider() if prov == "stripe" else get_payment_provider(prov)
    return provider_instance.create_customer_portal_session(organization, return_url, subscription=sub)


def cancel_subscription_service(
    organization: Organization,
    cancel_at_period_end: bool = True,
    sync_db: Optional[Session] = None,
    subscription: Optional[Subscription] = None,
) -> Dict[str, Any]:
    """
    Cancels the organization's subscription at the provider gateway and updates local record.
    Safely handles both async and sync execution contexts without triggering MissingGreenlet.
    """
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
        # Plain/mock Python object (e.g., in unit tests)
        sub = organization.subscription

    if sub is None and sync_db is not None:
        stmt = select(Subscription).where(Subscription.organization_id == organization.id)
        sub = sync_db.execute(stmt).scalar_one_or_none()

    allowed_cancel_statuses = (
        ("active", "trialing", "past_due", "on_hold")
        if (sub and getattr(sub, "provider", None) == "dodo")
        else ("active", "trialing", "past_due")
    )
    if not sub or sub.plan == "free" or sub.status not in allowed_cancel_statuses:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "NO_ACTIVE_SUBSCRIPTION", "message": "Organization has no active paid subscription to cancel."}},
        )

    # Idempotency check: Already canceled or already scheduled
    if sub.status == "canceled":
        return {
            "status": "canceled",
            "cancel_at_period_end": False,
            "message": "Subscription is already canceled.",
        }
    if cancel_at_period_end and sub.cancel_at_period_end:
        return {
            "status": "pending_cancellation",
            "cancel_at_period_end": True,
            "message": "Subscription cancellation is already scheduled for the end of the billing period.",
        }

    old_plan = sub.plan
    old_provider = sub.provider
    old_sub_ref = sub.provider_subscription_id or sub.razorpay_subscription_id or sub.stripe_subscription_id or str(sub.id)
    old_access_end = sub.current_period_end
    try:
        provider_instance = (
            get_stripe_provider() if getattr(sub, "provider", None) == "stripe" else get_payment_provider(sub.provider)
        )
    except HTTPException as prov_exc:
        err_code = prov_exc.detail.get("error", {}).get("code") if isinstance(prov_exc.detail, dict) else None
        if prov_exc.status_code == 503 and err_code in ("DODO_DISABLED", "RAZORPAY_DISABLED", "STRIPE_DISABLED"):
            from app.services.payment_providers import get_cancellation_provider

            provider_instance = get_cancellation_provider(sub.provider, sub)
        else:
            raise
    provider_instance.cancel_subscription(sub, cancel_at_period_end)

    sub.cancel_at_period_end = cancel_at_period_end
    if not cancel_at_period_end:
        sub.status = "canceled"
        sub.plan = "free"

    if sync_db:
        if not cancel_at_period_end:
            pause_organization_monitoring_for_lapse_sync(sync_db, organization.id, new_plan="free")
        record_audit_event_sync(
            db=sync_db,
            action="SUBSCRIPTION_CANCEL_REQUESTED",
            entity_type="SUBSCRIPTION",
            organization_id=organization.id,
            entity_id=str(sub.id),
            metadata={"provider": sub.provider, "cancel_at_period_end": cancel_at_period_end},
        )
        sync_db.commit()
        cancel_spec = build_subscription_canceled_spec(
            organization_id=organization.id,
            provider=old_provider,
            plan=old_plan,
            subscription_ref=old_sub_ref,
            cancellation_mode=("scheduled_period_end" if cancel_at_period_end else "immediate"),
            confirmation_at=datetime.now(timezone.utc),
            access_end_at=old_access_end if cancel_at_period_end else None,
        )
        if cancel_spec is not None:
            dispatch_billing_notifications_batch([cancel_spec], sync_db=sync_db)

    return {
        "status": "pending_cancellation" if cancel_at_period_end else "canceled",
        "cancel_at_period_end": cancel_at_period_end,
        "message": "Subscription cancellation scheduled successfully." if cancel_at_period_end else "Subscription canceled immediately.",
    }


def _acquire_razorpay_webhook_ledger_slot(
    sync_db: Session,
    *,
    event_id: str,
    raw_event_type: str,
    event: Any,
    event_ts: Optional[datetime],
    now_utc: datetime,
) -> Tuple[PaymentWebhookEvent, str]:
    """
    Concurrency-safe Razorpay webhook ledger acquisition reusing PaymentWebhookEvent
    with UNIQUE(provider, provider_event_id).
    Returns (ledger_row, mode) in {'new', 'retry', 'duplicate', 'in_flight'}.
    """
    safe_meta = {
        k: v
        for k, v in {
            "plan": getattr(event, "plan", None),
            "interval": getattr(event, "interval", None),
            "currency": getattr(event, "currency", None),
            "subscription_id": getattr(event, "provider_subscription_id", None),
        }.items()
        if v is not None
    }

    ledger_row = PaymentWebhookEvent(
        id=uuid.uuid4(),
        provider="razorpay",
        provider_event_id=event_id[:255],
        event_type=(raw_event_type or getattr(event, "event_type", "unknown"))[:120],
        organization_id=getattr(event, "organization_id", None),
        provider_customer_id=getattr(event, "provider_customer_id", None),
        provider_subscription_id=getattr(event, "provider_subscription_id", None),
        provider_payment_id=getattr(event, "provider_payment_id", None),
        processing_status="processing",
        received_at=now_utc,
        provider_event_created_at=event_ts,
        attempt_count=1,
        safe_metadata=safe_meta or None,
    )

    try:
        with sync_db.begin_nested():
            sync_db.add(ledger_row)
            sync_db.flush()
        return ledger_row, "new"
    except IntegrityError:
        stmt = select(PaymentWebhookEvent).where(
            PaymentWebhookEvent.provider == "razorpay",
            PaymentWebhookEvent.provider_event_id == event_id[:255],
        )
        try:
            bind = sync_db.get_bind()
            dialect_name = getattr(getattr(bind, "dialect", None), "name", None)
            if isinstance(dialect_name, str) and dialect_name != "sqlite":
                stmt = stmt.with_for_update()
        except Exception:
            pass
        existing = sync_db.execute(stmt).scalar_one_or_none()
        if not existing:
            raise
        if existing.processing_status in ("processed", "ignored"):
            return existing, "duplicate"
        if existing.processing_status == "processing":
            return existing, "in_flight"

        existing.attempt_count = (existing.attempt_count or 0) + 1
        existing.processing_status = "processing"
        existing.last_error_code = None
        existing.received_at = now_utc
        sync_db.flush()
        return existing, "retry"


def _persist_razorpay_failed_ledger(
    sync_db: Session,
    *,
    event_id: str,
    raw_event_type: str,
    error_code: str,
    event: Optional[Any],
    event_ts: Optional[datetime],
    now_utc: datetime,
) -> None:
    """Best-effort recording of failed Razorpay webhook state for safe recovery."""
    try:
        sync_db.rollback()
        existing = sync_db.execute(
            select(PaymentWebhookEvent).where(
                PaymentWebhookEvent.provider == "razorpay",
                PaymentWebhookEvent.provider_event_id == event_id[:255],
            ).limit(1)
        ).scalar_one_or_none()
        if existing:
            if existing.processing_status in ("processed", "ignored"):
                return
            existing.processing_status = "failed"
            existing.last_error_code = error_code[:100]
            existing.processed_at = None
        else:
            row = PaymentWebhookEvent(
                id=uuid.uuid4(),
                provider="razorpay",
                provider_event_id=event_id[:255],
                event_type=(raw_event_type or "unknown")[:120],
                organization_id=getattr(event, "organization_id", None) if event else None,
                provider_customer_id=getattr(event, "provider_customer_id", None) if event else None,
                provider_subscription_id=getattr(event, "provider_subscription_id", None) if event else None,
                provider_payment_id=getattr(event, "provider_payment_id", None) if event else None,
                processing_status="failed",
                received_at=now_utc,
                provider_event_created_at=event_ts,
                processed_at=None,
                attempt_count=1,
                last_error_code=error_code[:100],
            )
            sync_db.add(row)
        sync_db.commit()
    except Exception as inner_exc:
        logger.warning("Failed persisting Razorpay failed webhook state (%s).", type(inner_exc).__name__)
        try:
            sync_db.rollback()
        except Exception:
            pass


def _is_razorpay_subscription_superseded(
    sync_db: Session,
    org_id: uuid.UUID,
    incoming_sub_id: Optional[str],
    current_sub_id: Optional[str],
) -> bool:
    """Checks whether an incoming Razorpay subscription ID was already canceled/replaced."""
    if not incoming_sub_id:
        return False

    cancelled_evt = sync_db.execute(
        select(PaymentWebhookEvent).where(
            PaymentWebhookEvent.provider == "razorpay",
            PaymentWebhookEvent.provider_subscription_id == incoming_sub_id,
            PaymentWebhookEvent.processing_status == "processed",
            PaymentWebhookEvent.event_type.in_(["subscription.cancelled", "subscription_cancelled"]),
        ).limit(1)
    ).scalar_one_or_none()
    if cancelled_evt is not None:
        return True

    # Check checkout initiation order when switching away from an active subscription
    recent_checkouts = sync_db.execute(
        select(AuditLog).where(
            AuditLog.organization_id == org_id,
            AuditLog.action == "CHECKOUT_INITIATED",
        ).order_by(AuditLog.created_at.desc()).limit(20)
    ).scalars().all()
    incoming_idx = None
    current_idx = None
    for idx, row in enumerate(recent_checkouts):
        if row.entity_id == incoming_sub_id and incoming_idx is None:
            incoming_idx = idx
        if current_sub_id and row.entity_id == current_sub_id and current_idx is None:
            current_idx = idx
    if incoming_idx is not None and current_idx is not None and incoming_idx > current_idx:
        # incoming checkout is older than current active subscription's checkout
        return True
    return False


def _validate_razorpay_negative_event_target(
    sub: Optional[Subscription],
    event: Any,
    rzp_event_ts: Optional[datetime],
) -> Optional[str]:
    """
    Validates strict provider + subscription ID isolation, terminal-state protection,
    and monotonic timestamp ordering for halted/cancelled/payment_failed events.
    Returns None if valid to mutate, or ignore reason string.
    """
    if not sub:
        return "subscription_not_found"
    if getattr(sub, "provider", None) != "razorpay":
        return "provider_mismatch"

    incoming_sub_id = getattr(event, "provider_subscription_id", None)
    stored_sub_id = getattr(sub, "razorpay_subscription_id", None) or getattr(sub, "provider_subscription_id", None)
    if not incoming_sub_id or not stored_sub_id or incoming_sub_id != stored_sub_id:
        return "subscription_id_mismatch"

    sub_status = str(getattr(sub, "status", "") or "").lower()
    sub_plan = str(getattr(sub, "plan", "free") or "free").lower()
    if sub_status in ("canceled", "expired") and sub_plan == "free":
        return "already_terminated"

    if rzp_event_ts is not None:
        last_paid = _ensure_utc_dt(getattr(sub, "last_payment_succeeded_at", None))
        if last_paid and rzp_event_ts < last_paid:
            return "stale_before_last_payment"
        last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
        if last_evt and rzp_event_ts < last_evt:
            return "stale_out_of_order_event"

    return None


def verify_razorpay_checkout_signature_and_activate(
    organization_id: uuid.UUID,
    payment_id: str,
    subscription_id: str,
    signature: str,
    sync_db: Session,
) -> Dict[str, Any]:
    """
    Cryptographically verifies the Razorpay payment callback signature and
    activates the subscription immediately for the organization inside a row-locked
    transaction resilient to concurrent callback + webhook races.
    """
    provider = get_razorpay_provider()
    is_valid = provider.verify_checkout_signature(
        payment_id=payment_id,
        subscription_id=subscription_id,
        signature=signature,
    )
    if not is_valid:
        logger.error(f"Invalid Razorpay payment signature for org {organization_id}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_PAYMENT_SIGNATURE", "message": "Razorpay payment signature verification failed."}},
        )

    sub = _select_subscription_for_update(sync_db, organization_id)

    # Locate checkout audit log to determine intended plan and interval — FAIL CLOSED if missing!
    audit = sync_db.execute(
        select(AuditLog).where(
            AuditLog.organization_id == organization_id,
            AuditLog.action == "CHECKOUT_INITIATED",
            AuditLog.entity_id == subscription_id,
        ).order_by(AuditLog.created_at.desc()).limit(1)
    ).scalar_one_or_none()

    if not audit:
        logger.warning(f"Razorpay verification failed closed: missing CHECKOUT_INITIATED audit for org {organization_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "CHECKOUT_RECORD_NOT_FOUND",
                    "message": "No initiated checkout record was found for this organization and subscription.",
                }
            },
        )

    audit_meta = audit.metadata_json or {}
    if audit_meta.get("provider") and audit_meta.get("provider") != "razorpay":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "CHECKOUT_PROVIDER_MISMATCH", "message": "Checkout session does not belong to Razorpay."}},
        )
    if audit_meta.get("currency") and str(audit_meta.get("currency")).lower() != "inr":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "CHECKOUT_CURRENCY_MISMATCH", "message": "Razorpay verification requires INR checkout currency."}},
        )

    intended_plan = str(audit_meta.get("plan") or "").strip().lower()
    if intended_plan not in ("basic", "pro", "agency"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_CHECKOUT_PLAN", "message": "Checkout record does not contain a valid paid plan."}},
        )
    intended_interval = normalize_interval(audit_meta.get("interval", "month"))

    pricing = resolve_trusted_pricing(intended_plan, intended_interval, "inr")
    if audit_meta.get("amount_cents") is not None and int(audit_meta["amount_cents"]) != pricing.amount_subunits:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "CHECKOUT_AMOUNT_MISMATCH", "message": "Checkout amount validation failed."}},
        )

    # Guard against stale callback arriving after a newer subscription replaced this checkout
    if sub and sub.status in ("active", "trialing", "past_due", "on_hold") and sub.plan != "free":
        current_sub_id = sub.provider_subscription_id or sub.razorpay_subscription_id or sub.stripe_subscription_id
        if current_sub_id and current_sub_id != subscription_id:
            if _is_razorpay_subscription_superseded(sync_db, organization_id, subscription_id, current_sub_id):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={"error": {"code": "CHECKOUT_SESSION_SUPERSEDED", "message": "This checkout session has been superseded by a newer subscription."}},
                )

    now_utc = datetime.now(timezone.utc)
    rzp_cb_sub_newly_created = sub is None

    if not sub:
        new_sub = Subscription(
            organization_id=organization_id,
            provider="razorpay",
            provider_subscription_id=subscription_id,
            razorpay_subscription_id=subscription_id,
            currency="inr",
            billing_interval=intended_interval,
            amount_cents=pricing.amount_subunits,
            plan=intended_plan,
            status="active",
            last_webhook_event_at=now_utc,
            last_payment_succeeded_at=now_utc,
        )
        try:
            with sync_db.begin_nested():
                sync_db.add(new_sub)
                sync_db.flush()
            sub = new_sub
        except IntegrityError:
            # Refresh snapshot & acquire row lock after concurrent insert committed
            sync_db.rollback()
            sub = _select_subscription_for_update(sync_db, organization_id)
            if not sub:
                raise

    old_sub_id = sub.provider_subscription_id or sub.razorpay_subscription_id or sub.stripe_subscription_id
    if (
        old_sub_id
        and old_sub_id != subscription_id
        and sub.status in ("active", "trialing", "past_due", "on_hold")
        and sub.plan != "free"
    ):
        from app.services.dodo_webhook_service import _cancel_replaced_subscription_safely

        _cancel_replaced_subscription_safely(sync_db, sub, "razorpay", subscription_id, intended_plan)

    already_same_active = (
        sub.provider == "razorpay"
        and (sub.razorpay_subscription_id == subscription_id or sub.provider_subscription_id == subscription_id)
        and sub.status == "active"
        and sub.plan == intended_plan
    )

    sub.provider = "razorpay"
    sub.provider_subscription_id = subscription_id
    sub.razorpay_subscription_id = subscription_id
    sub.currency = "inr"
    sub.billing_interval = intended_interval
    sub.amount_cents = pricing.amount_subunits
    sub.plan = intended_plan
    sub.status = "active"
    sub.cancel_at_period_end = False
    existing_last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
    if not existing_last_evt or now_utc > existing_last_evt:
        sub.last_webhook_event_at = now_utc
    existing_last_paid = _ensure_utc_dt(getattr(sub, "last_payment_succeeded_at", None))
    if not existing_last_paid or now_utc > existing_last_paid:
        sub.last_payment_succeeded_at = now_utc

    # Concurrency-safe Idempotent Transaction Ledger Entry
    raced_on_concurrent_cb = False
    existing_tx = sync_db.execute(
        select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == payment_id).limit(1)
    ).scalar_one_or_none()

    if not existing_tx:
        tx = PaymentTransaction(
            organization_id=organization_id,
            provider="razorpay",
            provider_payment_id=payment_id,
            provider_subscription_id=subscription_id,
            amount=pricing.amount_subunits,
            gross_amount_minor=pricing.amount_subunits,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=pricing.amount_subunits,
            currency="inr",
            status="succeeded",
            plan=intended_plan,
            billing_interval=intended_interval,
            payment_succeeded_at=now_utc,
            metadata_json={"source": "checkout_callback_verification"},
        )
        try:
            with sync_db.begin_nested():
                sync_db.add(tx)
                sync_db.flush()
        except IntegrityError:
            tx = sync_db.execute(
                select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == payment_id).limit(1)
            ).scalar_one_or_none()
            if tx is None:
                sync_db.rollback()
                sub = _select_subscription_for_update(sync_db, organization_id) or sub
                tx = sync_db.execute(
                    select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == payment_id).limit(1)
                ).scalar_one()
            if (tx.metadata_json or {}).get("source") == "checkout_callback_verification":
                raced_on_concurrent_cb = True
    else:
        tx = existing_tx
        if tx.gross_amount_minor is None:
            tx.gross_amount_minor = tx.amount
        if tx.tax_amount_minor is None:
            tx.tax_amount_minor = 0
        if tx.discount_amount_minor is None:
            tx.discount_amount_minor = 0
        if tx.net_amount_minor is None:
            tx.net_amount_minor = tx.amount
        if tx.payment_succeeded_at is None:
            tx.payment_succeeded_at = now_utc

    pending_comm_results: List[CommissionProcessResult] = []
    try:
        with sync_db.begin_nested():
            comm_res = process_payment_transaction_for_commission(
                sync_db,
                payment_tx_id=tx.id,
                payment_timestamp=tx.payment_succeeded_at or now_utc,
            )
        pending_comm_results.append(comm_res)
    except Exception as exc:
        logger.warning(f"Razorpay checkout commission hook failed for tx {tx.id}: {type(exc).__name__}")

    # Check if this checkout was already verified to prevent duplicate audit events
    already_verified = raced_on_concurrent_cb or bool(
        sync_db.execute(
            select(AuditLog).where(
                AuditLog.organization_id == organization_id,
                AuditLog.action == "RAZORPAY_CHECKOUT_VERIFIED",
                AuditLog.entity_id == payment_id,
            ).limit(1)
        ).scalar_one_or_none()
    )

    if not already_verified:
        if not already_same_active:
            record_audit_event_sync(
                db=sync_db,
                action="PLAN_CHANGED",
                entity_type="SUBSCRIPTION",
                organization_id=organization_id,
                entity_id=str(sub.id) if getattr(sub, "id", None) else str(organization_id),
                metadata={"new_plan": intended_plan, "source": "razorpay_checkout", "subscription_id": subscription_id},
            )
            record_audit_event_sync(
                db=sync_db,
                action="PLAN_SELECTION_COMPLETED",
                entity_type="ONBOARDING",
                organization_id=organization_id,
                entity_id=str(organization_id),
                metadata={"plan": intended_plan, "source": "razorpay_checkout"},
            )
        record_audit_event_sync(
            db=sync_db,
            action="RAZORPAY_CHECKOUT_VERIFIED",
            entity_type="PAYMENT",
            organization_id=organization_id,
            entity_id=payment_id,
            metadata={"subscription_id": subscription_id, "plan": intended_plan},
        )

    restore_subscription_monitoring_sync(sync_db, organization_id, intended_plan)
    pending_rzp_cb_emails: List[BillingNotificationSpec] = []
    if rzp_cb_sub_newly_created or not already_same_active:
        act_spec = build_subscription_activated_spec(
            organization_id=organization_id,
            provider="razorpay",
            plan=intended_plan,
            interval=intended_interval,
            currency="inr",
            subscription_ref=subscription_id,
            activated_at=now_utc,
            current_period_end=getattr(sub, "current_period_end", None),
        )
        if act_spec is not None:
            pending_rzp_cb_emails.append(act_spec)
    if not existing_tx and not raced_on_concurrent_cb:
        pay_spec = build_payment_success_spec(
            organization_id=organization_id,
            provider="razorpay",
            plan=intended_plan,
            amount_minor=tx.amount,
            currency="inr",
            payment_id=payment_id,
            paid_at=now_utc,
            billing_interval=intended_interval,
        )
        if pay_spec is not None:
            pending_rzp_cb_emails.append(pay_spec)
    sync_db.commit()
    dispatch_commission_notifications_batch(pending_comm_results, sync_db=sync_db)
    dispatch_billing_notifications_batch(pending_rzp_cb_emails, sync_db=sync_db)
    logger.info(f"Razorpay subscription verified & activated for org {organization_id}, plan {intended_plan}")
    return {
        "status": "complete",
        "plan": intended_plan,
        "is_active": True,
        "subscription_id": subscription_id,
    }


def process_razorpay_webhook_event(
    payload: bytes,
    sig_header: str,
    sync_db: Session,
    *,
    headers: Optional[Mapping[str, str]] = None,
) -> Dict[str, Any]:
    """
    Fail-closed verification, PaymentWebhookEvent ledger idempotency, strict
    cross-provider/cross-subscription isolation, and out-of-order state protection
    for Razorpay webhook events.
    """
    provider = get_razorpay_provider()
    norm_headers = normalize_webhook_headers(headers) if headers is not None else {}

    if headers is not None:
        raw_header_evt_id = norm_headers.get("x-razorpay-event-id")
        header_evt_id = validate_razorpay_event_id(raw_header_evt_id)
        if not header_evt_id:
            raise ValueError("Missing or malformed X-Razorpay-Event-Id header.")
    else:
        header_evt_id = None

    if headers is not None:
        raw_event = provider.verify_webhook_signature(payload, sig_header, headers=norm_headers)
    else:
        raw_event = provider.verify_webhook_signature(payload, sig_header)
    if header_evt_id is not None:
        event = provider.normalize_webhook_event(raw_event, sync_db, webhook_event_id=header_evt_id)
    else:
        event = provider.normalize_webhook_event(raw_event, sync_db)

    event_id = getattr(event, "provider_event_id", None)
    event_type = getattr(event, "event_type", "unknown")
    raw_event_type = getattr(event, "raw_event_type", None) or (raw_event.get("event") if isinstance(raw_event, dict) else None) or event_type
    rzp_event_ts = _ensure_utc_dt(getattr(event, "event_timestamp", None))
    now_utc = datetime.now(timezone.utc)

    logger.info(f"Processing normalized Razorpay webhook: {event_type} (event_id: {event_id})")

    # Persistent ledger idempotency + backward-compatible AuditLog duplicate check
    ledger_row: Optional[PaymentWebhookEvent] = None
    if event_id:
        ledger_row, mode = _acquire_razorpay_webhook_ledger_slot(
            sync_db=sync_db,
            event_id=str(event_id),
            raw_event_type=str(raw_event_type),
            event=event,
            event_ts=rzp_event_ts,
            now_utc=now_utc,
        )
        if mode in ("duplicate", "in_flight"):
            logger.info(f"Duplicate Razorpay webhook event ignored via ledger: {event_id}")
            return {
                "status": "ignored",
                "reason": "duplicate" if mode == "duplicate" else "duplicate_in_flight",
                "event": event_type,
                "event_id": event_id,
            }

        existing_evt = sync_db.execute(
            select(AuditLog).where(
                AuditLog.action == "RAZORPAY_WEBHOOK_PROCESSED",
                AuditLog.entity_id == str(event_id),
            ).limit(1)
        ).scalar_one_or_none()
        if existing_evt:
            ledger_row.processing_status = "ignored"
            ledger_row.processed_at = now_utc
            sync_db.commit()
            logger.info(f"Duplicate Razorpay webhook event ignored: {event_id}")
            return {"status": "ignored", "reason": "duplicate", "event": event_type, "event_id": event_id}

    target_org_id = getattr(event, "organization_id", None)
    sub_id_in = getattr(event, "provider_subscription_id", None)

    try:
        if event_type in ("subscription_activated", "subscription_charged"):
            if target_org_id:
                sub = _select_subscription_for_update(sync_db, target_org_id)
                if sub and sub.plan != "free" and sub.status in ("active", "trialing", "past_due", "on_hold"):
                    stored_sub_id = sub.razorpay_subscription_id or sub.provider_subscription_id
                    last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
                    is_same_rzp = (sub.provider == "razorpay" and stored_sub_id == sub_id_in)

                    if is_same_rzp:
                        if rzp_event_ts and last_evt and rzp_event_ts < last_evt:
                            if ledger_row:
                                ledger_row.organization_id = target_org_id
                                ledger_row.processing_status = "ignored"
                                ledger_row.processed_at = now_utc
                            sync_db.commit()
                            return {"status": "ignored", "reason": "stale_out_of_order_event", "event": event_type, "event_id": event_id}
                    else:
                        if rzp_event_ts and last_evt and rzp_event_ts < last_evt:
                            if ledger_row:
                                ledger_row.organization_id = target_org_id
                                ledger_row.processing_status = "ignored"
                                ledger_row.processed_at = now_utc
                            sync_db.commit()
                            return {"status": "ignored", "reason": "stale_out_of_order_event", "event": event_type, "event_id": event_id}
                        if _is_razorpay_subscription_superseded(sync_db, target_org_id, sub_id_in, stored_sub_id):
                            if ledger_row:
                                ledger_row.organization_id = target_org_id
                                ledger_row.processing_status = "ignored"
                                ledger_row.processed_at = now_utc
                            sync_db.commit()
                            return {"status": "ignored", "reason": "superseded_subscription_event", "event": event_type, "event_id": event_id}
                        if sub.provider != "razorpay":
                            has_checkout = sync_db.execute(
                                select(AuditLog).where(
                                    AuditLog.organization_id == target_org_id,
                                    AuditLog.action == "CHECKOUT_INITIATED",
                                    AuditLog.entity_id == (sub_id_in or ""),
                                ).limit(1)
                            ).scalar_one_or_none()
                            if not has_checkout:
                                if ledger_row:
                                    ledger_row.organization_id = target_org_id
                                    ledger_row.processing_status = "ignored"
                                    ledger_row.processed_at = now_utc
                                sync_db.commit()
                                return {"status": "ignored", "reason": "cross_provider_stale_event", "event": event_type, "event_id": event_id}
                elif sub and sub.provider == "razorpay" and sub.status in ("canceled", "expired") and sub.plan == "free":
                    stored_sub_id = sub.razorpay_subscription_id or sub.provider_subscription_id
                    last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
                    if stored_sub_id == sub_id_in and (rzp_event_ts is None or (last_evt and rzp_event_ts <= last_evt)):
                        if ledger_row:
                            ledger_row.organization_id = target_org_id
                            ledger_row.processing_status = "ignored"
                            ledger_row.processed_at = now_utc
                        sync_db.commit()
                        return {"status": "ignored", "reason": "stale_reactivation_after_cancel", "event": event_type, "event_id": event_id}

                rzp_wh_sub_newly_created = sub is None
                if not sub:
                    sub = Subscription(
                        organization_id=target_org_id,
                        provider="razorpay",
                        provider_customer_id=getattr(event, "provider_customer_id", None),
                        provider_subscription_id=sub_id_in,
                        razorpay_customer_id=getattr(event, "provider_customer_id", None),
                        razorpay_subscription_id=sub_id_in,
                        currency="inr",
                        plan=getattr(event, "plan", None) or "basic",
                        status="active",
                    )
                    try:
                        with sync_db.begin_nested():
                            sync_db.add(sub)
                            sync_db.flush()
                    except IntegrityError:
                        sub = _select_subscription_for_update(sync_db, target_org_id)
                        if not sub:
                            raise

                old_sub_id = sub.provider_subscription_id or sub.razorpay_subscription_id or sub.stripe_subscription_id
                was_already_active_rzp = (
                    not rzp_wh_sub_newly_created
                    and sub.provider == "razorpay"
                    and (sub.razorpay_subscription_id == sub_id_in or sub.provider_subscription_id == sub_id_in)
                    and sub.status == "active"
                    and sub.plan != "free"
                )
                if (
                    old_sub_id
                    and sub_id_in
                    and old_sub_id != sub_id_in
                    and sub.status in ("active", "trialing", "past_due", "on_hold")
                    and sub.plan != "free"
                ):
                    from app.services.dodo_webhook_service import _cancel_replaced_subscription_safely

                    _cancel_replaced_subscription_safely(
                        sync_db, sub, "razorpay", sub_id_in, getattr(event, "plan", None) or "basic"
                    )

                sub.provider = "razorpay"
                if getattr(event, "plan", None):
                    sub.plan = event.plan
                sub.status = "active"
                sub.currency = "inr"
                sub.cancel_at_period_end = False
                if getattr(event, "provider_customer_id", None):
                    sub.provider_customer_id = event.provider_customer_id
                    sub.razorpay_customer_id = event.provider_customer_id
                if sub_id_in:
                    sub.razorpay_subscription_id = sub_id_in
                    sub.provider_subscription_id = sub_id_in
                if getattr(event, "current_period_start", None):
                    sub.current_period_start = event.current_period_start
                if getattr(event, "current_period_end", None):
                    sub.current_period_end = event.current_period_end
                if getattr(event, "amount", None):
                    sub.amount_cents = event.amount
                if rzp_event_ts:
                    cur_last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
                    if not cur_last_evt or rzp_event_ts >= cur_last_evt:
                        sub.last_webhook_event_at = rzp_event_ts
                    if getattr(event, "provider_payment_id", None):
                        cur_last_paid = _ensure_utc_dt(getattr(sub, "last_payment_succeeded_at", None))
                        if not cur_last_paid or rzp_event_ts >= cur_last_paid:
                            sub.last_payment_succeeded_at = rzp_event_ts

                # Record transaction in ledger
                pending_rzp_notifications: List[CommissionProcessResult] = []
                pay_id_in = getattr(event, "provider_payment_id", None)
                if pay_id_in:
                    existing_tx = sync_db.execute(
                        select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == pay_id_in).limit(1)
                    ).scalar_one_or_none()
                    paid_amt = getattr(event, "amount", None) or (sub.amount_cents or 0)
                    gross_val = getattr(event, "gross_amount", None) if getattr(event, "gross_amount", None) is not None else paid_amt
                    tax_val = getattr(event, "tax_amount", None) if getattr(event, "tax_amount", None) is not None else 0
                    disc_val = getattr(event, "discount_amount", None) if getattr(event, "discount_amount", None) is not None else 0
                    net_val = getattr(event, "net_amount", None) if getattr(event, "net_amount", None) is not None else max(0, gross_val - max(0, tax_val))
                    paid_ts = rzp_event_ts or now_utc
                    if not existing_tx:
                        tx = PaymentTransaction(
                            organization_id=target_org_id,
                            provider="razorpay",
                            provider_payment_id=pay_id_in,
                            provider_subscription_id=sub_id_in,
                            provider_event_id=event_id,
                            amount=paid_amt,
                            gross_amount_minor=gross_val,
                            tax_amount_minor=tax_val,
                            discount_amount_minor=disc_val,
                            net_amount_minor=net_val,
                            currency="inr",
                            status="succeeded",
                            plan=sub.plan,
                            billing_interval=sub.billing_interval,
                            payment_succeeded_at=paid_ts,
                            metadata_json=getattr(event, "metadata", None),
                        )
                        try:
                            with sync_db.begin_nested():
                                sync_db.add(tx)
                                sync_db.flush()
                        except IntegrityError:
                            tx = sync_db.execute(
                                select(PaymentTransaction).where(
                                    PaymentTransaction.provider_payment_id == pay_id_in
                                ).limit(1)
                            ).scalar_one()
                    else:
                        tx = existing_tx
                        if not tx.provider_event_id and event_id:
                            tx.provider_event_id = event_id
                        if tx.gross_amount_minor is None:
                            tx.gross_amount_minor = gross_val
                        if tx.tax_amount_minor is None:
                            tx.tax_amount_minor = tax_val
                        if tx.discount_amount_minor is None:
                            tx.discount_amount_minor = disc_val
                        if tx.net_amount_minor is None:
                            tx.net_amount_minor = net_val
                        if tx.payment_succeeded_at is None:
                            tx.payment_succeeded_at = paid_ts

                    try:
                        with sync_db.begin_nested():
                            comm_res = process_payment_transaction_for_commission(
                                sync_db,
                                payment_tx_id=tx.id,
                                provider_event_id=event_id,
                                payment_timestamp=paid_ts,
                            )
                        pending_rzp_notifications.append(comm_res)
                    except Exception as exc:
                        logger.warning(f"Razorpay webhook commission hook failed for tx {tx.id}: {type(exc).__name__}")

                record_audit_event_sync(
                    db=sync_db,
                    action="PLAN_CHANGED",
                    entity_type="SUBSCRIPTION",
                    organization_id=target_org_id,
                    entity_id=str(sub.id) if getattr(sub, "id", None) else str(target_org_id),
                    metadata={"new_plan": sub.plan, "source": f"razorpay_{event_type}", "subscription_id": sub_id_in},
                )
                record_audit_event_sync(
                    db=sync_db,
                    action="PLAN_SELECTION_COMPLETED",
                    entity_type="ONBOARDING",
                    organization_id=target_org_id,
                    entity_id=str(target_org_id),
                    metadata={"plan": sub.plan, "source": "razorpay_webhook"},
                )
                restore_subscription_monitoring_sync(sync_db, target_org_id, sub.plan)
                if event_id:
                    record_audit_event_sync(
                        db=sync_db,
                        action="RAZORPAY_WEBHOOK_PROCESSED",
                        entity_type="RAZORPAY_EVENT",
                        organization_id=target_org_id,
                        entity_id=str(event_id),
                        metadata={"event_type": event_type},
                    )
                if ledger_row:
                    ledger_row.organization_id = target_org_id
                    ledger_row.processing_status = "processed"
                    ledger_row.processed_at = now_utc
                pending_rzp_billing_emails: List[BillingNotificationSpec] = []
                if not was_already_active_rzp:
                    act_spec = build_subscription_activated_spec(
                        organization_id=target_org_id,
                        provider="razorpay",
                        plan=sub.plan,
                        interval=sub.billing_interval or "month",
                        currency="inr",
                        subscription_ref=sub_id_in or str(sub.id),
                        activated_at=rzp_event_ts or now_utc,
                        current_period_end=sub.current_period_end,
                    )
                    if act_spec is not None:
                        pending_rzp_billing_emails.append(act_spec)
                if pay_id_in:
                    pay_spec = build_payment_success_spec(
                        organization_id=target_org_id,
                        provider="razorpay",
                        plan=sub.plan,
                        amount_minor=paid_amt,
                        currency="inr",
                        payment_id=pay_id_in,
                        paid_at=paid_ts,
                        billing_interval=sub.billing_interval,
                    )
                    if pay_spec is not None:
                        pending_rzp_billing_emails.append(pay_spec)
                sync_db.commit()
                dispatch_commission_notifications_batch(pending_rzp_notifications, sync_db=sync_db)
                dispatch_billing_notifications_batch(pending_rzp_billing_emails, sync_db=sync_db)
                logger.info(f"Razorpay webhook: upgraded org {target_org_id} to plan {sub.plan}")
                return {"status": "processed", "event": event_type, "event_id": event_id}

        elif event_type == "refund_succeeded":
            pending_refund_notifications: List[CommissionProcessResult] = []
            pending_refund_billing_emails: List[BillingNotificationSpec] = []
            pay_id_in = getattr(event, "provider_payment_id", None)
            if pay_id_in:
                tx = sync_db.execute(
                    select(PaymentTransaction).where(
                        PaymentTransaction.provider_payment_id == pay_id_in
                    ).limit(1)
                ).scalar_one_or_none()
                if tx is None:
                    logger.warning(
                        "Razorpay refund arrived before payment tx; deferring without marking processed (payment_id=%s, event_id=%s)",
                        pay_id_in,
                        event_id,
                    )
                    if ledger_row:
                        ledger_row.processing_status = "failed"
                        ledger_row.last_error_code = "DEFERRED_PAYMENT_NOT_FOUND"
                        ledger_row.processed_at = None
                        sync_db.commit()
                    return {
                        "status": "deferred_payment_not_found",
                        "event": event_type,
                        "event_id": event_id,
                    }
                if tx and tx.provider == "razorpay":
                    target_org_id = target_org_id or tx.organization_id
                    refund_id = getattr(event, "refund_id", None) or f"rzp_ref_{event_id}"
                    meta = dict(tx.metadata_json or {})
                    recorded_refund_ids = meta.get("refund_ids") if isinstance(meta.get("refund_ids"), list) else []
                    if tx.refund_id != refund_id and refund_id not in recorded_refund_ids:
                        inc_refund = getattr(event, "refund_amount", None) if getattr(event, "refund_amount", None) is not None else tx.amount
                        if inc_refund > 0 and (tx.refund_amount or 0) + inc_refund <= tx.amount:
                            tx.refund_id = refund_id
                            tx.refund_amount = (tx.refund_amount or 0) + inc_refund
                            tx.status = "refunded"
                            meta["refund_ids"] = [*recorded_refund_ids, refund_id][-50:]
                            tx.metadata_json = meta
                            try:
                                with sync_db.begin_nested():
                                    rev_res = process_refund_for_commission(
                                        sync_db,
                                        payment_tx_id=tx.id,
                                        refund_id=refund_id,
                                        incremental_refund_minor=inc_refund,
                                        provider_event_id=event_id,
                                        reason="Razorpay refund processed",
                                    )
                                pending_refund_notifications.append(rev_res)
                            except Exception as exc:
                                logger.warning(f"Razorpay refund commission hook failed for tx {tx.id}: {type(exc).__name__}")
                            record_audit_event_sync(
                                db=sync_db,
                                action="PAYMENT_REFUNDED",
                                entity_type="PAYMENT",
                                organization_id=tx.organization_id,
                                entity_id=tx.provider_payment_id,
                                metadata={"provider": "razorpay", "refund_id": refund_id, "refund_amount": tx.refund_amount},
                            )
                            ref_spec = build_refund_processed_spec(
                                organization_id=tx.organization_id,
                                provider="razorpay",
                                refund_amount_minor=inc_refund,
                                currency=tx.currency or "inr",
                                refund_id=refund_id,
                                payment_id=tx.provider_payment_id,
                                is_partial=(tx.refund_amount < tx.amount),
                                refunded_at=rzp_event_ts or now_utc,
                            )
                            if ref_spec is not None:
                                pending_refund_billing_emails.append(ref_spec)
            if event_id:
                record_audit_event_sync(
                    db=sync_db,
                    action="RAZORPAY_WEBHOOK_PROCESSED",
                    entity_type="RAZORPAY_EVENT",
                    organization_id=target_org_id,
                    entity_id=str(event_id),
                    metadata={"event_type": event_type},
                )
            if ledger_row:
                ledger_row.organization_id = target_org_id
                ledger_row.processing_status = "processed"
                ledger_row.processed_at = now_utc
            sync_db.commit()
            dispatch_commission_notifications_batch(pending_refund_notifications, sync_db=sync_db)
            dispatch_billing_notifications_batch(pending_refund_billing_emails, sync_db=sync_db)
            return {"status": "processed", "event": event_type, "event_id": event_id}

        elif event_type in ("dispute_opened", "dispute_lost", "dispute_won"):
            pending_disp_notifications: List[CommissionProcessResult] = []
            pay_id_in = getattr(event, "provider_payment_id", None)
            dispute_id_in = getattr(event, "dispute_id", None)
            if pay_id_in and dispute_id_in:
                tx = sync_db.execute(
                    select(PaymentTransaction).where(
                        PaymentTransaction.provider_payment_id == pay_id_in
                    ).limit(1)
                ).scalar_one_or_none()
                if tx and tx.provider == "razorpay":
                    target_org_id = target_org_id or tx.organization_id
                    disp_status = getattr(event, "dispute_status", None) or "open"
                    tx.dispute_id = dispute_id_in
                    tx.dispute_status = disp_status
                    if getattr(event, "disputed_amount", None) is not None:
                        tx.disputed_amount_minor = event.disputed_amount
                    try:
                        with sync_db.begin_nested():
                            disp_res = process_dispute_for_commission(
                                sync_db,
                                payment_tx_id=tx.id,
                                dispute_id=dispute_id_in,
                                dispute_status=disp_status,
                                disputed_amount_minor=getattr(event, "disputed_amount", None),
                                provider_event_id=event_id,
                            )
                        pending_disp_notifications.append(disp_res)
                    except Exception as exc:
                        logger.warning(f"Razorpay dispute commission hook failed for tx {tx.id}: {type(exc).__name__}")
                    record_audit_event_sync(
                        db=sync_db,
                        action="PAYMENT_DISPUTE_UPDATED",
                        entity_type="PAYMENT",
                        organization_id=tx.organization_id,
                        entity_id=tx.provider_payment_id,
                        metadata={"provider": "razorpay", "dispute_id": dispute_id_in, "dispute_status": disp_status},
                    )
            if event_id:
                record_audit_event_sync(
                    db=sync_db,
                    action="RAZORPAY_WEBHOOK_PROCESSED",
                    entity_type="RAZORPAY_EVENT",
                    organization_id=target_org_id,
                    entity_id=str(event_id),
                    metadata={"event_type": event_type},
                )
            if ledger_row:
                ledger_row.organization_id = target_org_id
                ledger_row.processing_status = "processed"
                ledger_row.processed_at = now_utc
            sync_db.commit()
            dispatch_commission_notifications_batch(pending_disp_notifications, sync_db=sync_db)
            return {"status": "processed", "event": event_type, "event_id": event_id}

        elif event_type == "subscription_halted":
            pending_rzp_neg_billing_emails: List[BillingNotificationSpec] = []
            if target_org_id:
                sub = _select_subscription_for_update(sync_db, target_org_id)
                ignore_reason = _validate_razorpay_negative_event_target(sub, event, rzp_event_ts)
                if ignore_reason:
                    if ledger_row:
                        ledger_row.organization_id = target_org_id
                        ledger_row.processing_status = "ignored"
                        ledger_row.processed_at = now_utc
                    sync_db.commit()
                    return {"status": "ignored", "reason": ignore_reason, "event": event_type, "event_id": event_id}
                assert sub is not None
                if str(sub.status or "").lower() != "past_due":
                    sub.status = "past_due"
                    pause_organization_monitoring_for_lapse_sync(sync_db, target_org_id, new_plan="free")
                    record_audit_event_sync(
                        db=sync_db,
                        action="SUBSCRIPTION_HALTED",
                        entity_type="SUBSCRIPTION",
                        organization_id=target_org_id,
                        entity_id=str(sub.id),
                        metadata={"provider": "razorpay", "subscription_id": sub_id_in},
                    )
                    fail_spec = build_payment_failed_spec(
                        organization_id=target_org_id,
                        provider="razorpay",
                        plan=sub.plan,
                        failure_ref=f"sub:{sub_id_in or sub.id}:evt:{event_id or 'halted'}",
                        failed_at=rzp_event_ts or now_utc,
                        subscription_status=sub.status,
                        amount_minor=sub.amount_cents,
                        currency="inr",
                    )
                    if fail_spec is not None:
                        pending_rzp_neg_billing_emails.append(fail_spec)
                if rzp_event_ts:
                    cur_last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
                    if not cur_last_evt or rzp_event_ts >= cur_last_evt:
                        sub.last_webhook_event_at = rzp_event_ts
                logger.warning(f"Razorpay subscription halted for org {target_org_id}")

        elif event_type == "subscription_cancelled":
            pending_rzp_neg_billing_emails = []
            if target_org_id:
                sub = _select_subscription_for_update(sync_db, target_org_id)
                ignore_reason = _validate_razorpay_negative_event_target(sub, event, rzp_event_ts)
                if ignore_reason:
                    if ledger_row:
                        ledger_row.organization_id = target_org_id
                        ledger_row.processing_status = "ignored"
                        ledger_row.processed_at = now_utc
                    sync_db.commit()
                    return {"status": "ignored", "reason": ignore_reason, "event": event_type, "event_id": event_id}
                assert sub is not None
                old_plan = sub.plan
                sub.status = "canceled"
                sub.plan = "free"
                sub.cancel_at_period_end = False
                if rzp_event_ts:
                    cur_last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
                    if not cur_last_evt or rzp_event_ts >= cur_last_evt:
                        sub.last_webhook_event_at = rzp_event_ts
                pause_organization_monitoring_for_lapse_sync(sync_db, target_org_id, new_plan="free")
                record_audit_event_sync(
                    db=sync_db,
                    action="SUBSCRIPTION_DELETED",
                    entity_type="SUBSCRIPTION",
                    organization_id=target_org_id,
                    entity_id=str(sub.id),
                    metadata={"old_plan": old_plan, "new_plan": "free", "provider": "razorpay"},
                )
                if old_plan != "free":
                    cancel_spec = build_subscription_canceled_spec(
                        organization_id=target_org_id,
                        provider="razorpay",
                        plan=old_plan,
                        subscription_ref=sub_id_in or sub.razorpay_subscription_id or str(sub.id),
                        cancellation_mode="immediate",
                        confirmation_at=rzp_event_ts or now_utc,
                        access_end_at=rzp_event_ts or now_utc,
                    )
                    if cancel_spec is not None:
                        pending_rzp_neg_billing_emails.append(cancel_spec)
                logger.info(f"Razorpay subscription canceled, org {target_org_id} downgraded to free")

        elif event_type == "payment_failed":
            pending_rzp_neg_billing_emails = []
            if target_org_id:
                sub = _select_subscription_for_update(sync_db, target_org_id)
                ignore_reason = _validate_razorpay_negative_event_target(sub, event, rzp_event_ts)
                if ignore_reason:
                    if ledger_row:
                        ledger_row.organization_id = target_org_id
                        ledger_row.processing_status = "ignored"
                        ledger_row.processed_at = now_utc
                    sync_db.commit()
                    return {"status": "ignored", "reason": ignore_reason, "event": event_type, "event_id": event_id}
                assert sub is not None
                if str(sub.status or "").lower() != "past_due":
                    sub.status = "past_due"
                    pause_organization_monitoring_for_lapse_sync(sync_db, target_org_id, new_plan="free")
                    record_audit_event_sync(
                        db=sync_db,
                        action="INVOICE_PAYMENT_FAILED",
                        entity_type="PAYMENT",
                        organization_id=target_org_id,
                        entity_id=getattr(event, "provider_payment_id", None) or str(target_org_id),
                        metadata=getattr(event, "metadata", None),
                    )
                if rzp_event_ts:
                    cur_last_evt = _ensure_utc_dt(getattr(sub, "last_webhook_event_at", None))
                    if not cur_last_evt or rzp_event_ts >= cur_last_evt:
                        sub.last_webhook_event_at = rzp_event_ts
                pay_id_in = getattr(event, "provider_payment_id", None)
                if pay_id_in:
                    existing_tx = sync_db.execute(
                        select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == pay_id_in).limit(1)
                    ).scalar_one_or_none()
                    if not existing_tx:
                        meta = getattr(event, "metadata", None) or {}
                        tx = PaymentTransaction(
                            organization_id=target_org_id,
                            provider="razorpay",
                            provider_payment_id=pay_id_in,
                            provider_subscription_id=sub_id_in,
                            provider_event_id=event_id,
                            amount=getattr(event, "amount", None) or 0,
                            currency="inr",
                            status="failed",
                            plan=sub.plan if sub else None,
                            error_code=meta.get("error_code"),
                            error_description=meta.get("error_description"),
                            metadata_json=meta,
                        )
                        try:
                            with sync_db.begin_nested():
                                sync_db.add(tx)
                                sync_db.flush()
                        except IntegrityError:
                            pass
                fail_spec = build_payment_failed_spec(
                    organization_id=target_org_id,
                    provider="razorpay",
                    plan=sub.plan,
                    failure_ref=(f"pay:{pay_id_in}" if pay_id_in else f"sub:{sub_id_in or sub.id}:evt:{event_id or 'payment_failed'}"),
                    failed_at=rzp_event_ts or now_utc,
                    subscription_status=sub.status,
                    amount_minor=getattr(event, "amount", None) or sub.amount_cents,
                    currency="inr",
                )
                if fail_spec is not None:
                    pending_rzp_neg_billing_emails.append(fail_spec)
        else:
            pending_rzp_neg_billing_emails = []

        # Persist processed audit log and webhook ledger status for deduplication
        if event_id:
            record_audit_event_sync(
                db=sync_db,
                action="RAZORPAY_WEBHOOK_PROCESSED",
                entity_type="RAZORPAY_EVENT",
                organization_id=target_org_id,
                entity_id=str(event_id),
                metadata={"event_type": event_type},
            )
            if ledger_row:
                ledger_row.organization_id = target_org_id
                ledger_row.processing_status = "processed"
                ledger_row.processed_at = now_utc

        sync_db.commit()
        if pending_rzp_neg_billing_emails:
            dispatch_billing_notifications_batch(pending_rzp_neg_billing_emails, sync_db=sync_db)
        return {"status": "processed", "event": event_type, "event_id": event_id}
    except Exception as exc:
        if event_id:
            _persist_razorpay_failed_ledger(
                sync_db=sync_db,
                event_id=str(event_id),
                raw_event_type=str(raw_event_type),
                error_code=type(exc).__name__,
                event=event,
                event_ts=rzp_event_ts,
                now_utc=now_utc,
            )
        raise


def _get_or_create_sub(
    sync_db: Session,
    org_id: uuid.UUID,
    customer_id: Optional[str],
    subscription_id: Optional[str],
    plan: str,
    provider: str = "stripe",
    currency: str = "usd",
) -> Subscription:
    """Helper to retrieve or initialize an organization's subscription record."""
    stmt = select(Subscription).where(Subscription.organization_id == org_id)
    sub = sync_db.execute(stmt).scalar_one_or_none()
    if not sub:
        sub = Subscription(
            organization_id=org_id,
            provider=provider,
            provider_customer_id=customer_id,
            provider_subscription_id=subscription_id,
            currency=currency,
            stripe_customer_id=customer_id if provider == "stripe" else None,
            stripe_subscription_id=subscription_id if provider == "stripe" else None,
            razorpay_customer_id=customer_id if provider == "razorpay" else None,
            razorpay_subscription_id=subscription_id if provider == "razorpay" else None,
            plan=plan,
            status="active",
        )
        sync_db.add(sub)
    return sub


def process_stripe_webhook_event(payload: bytes, sig_header: str, sync_db: Session) -> Dict[str, Any]:
    """
    Verifies Stripe signature, deduplicates replays via AuditLog, and idempotently
    processes the complete 8-event subscription lifecycle:
    - checkout.session.completed
    - checkout.session.async_payment_succeeded
    - checkout.session.async_payment_failed
    - customer.subscription.created
    - customer.subscription.updated
    - customer.subscription.deleted
    - invoice.paid
    - invoice.payment_failed

    Guarantees:
    1. Unpaid or pending checkout sessions never prematurely activate paid tiers.
    2. RBAC roles (User.role and OrganizationMember.role) are strictly preserved.
    3. Replay attacks and duplicate events are safely ignored.
    """
    event = None
    if settings.STRIPE_WEBHOOK_SECRET and not settings.STRIPE_WEBHOOK_SECRET.startswith("whsec_placeholder"):
        try:
            event = stripe.Webhook.construct_event(payload, sig_header, settings.STRIPE_WEBHOOK_SECRET)
        except Exception as e:
            logger.error(f"Stripe webhook signature verification failed: {e}")
            raise
    else:
        if settings.ENVIRONMENT.lower() in ("production", "prod", "staging"):
            logger.error("STRIPE_WEBHOOK_SECRET is unconfigured in %s. Rejecting unverified webhook.", settings.ENVIRONMENT)
            raise ValueError("Stripe webhook secret is unconfigured in staging/production.")
        import json
        event = json.loads(payload.decode("utf-8"))

    event_id = event.get("id")
    event_type = event.get("type")
    data_object = event.get("data", {}).get("object", {})

    logger.info(f"Received Stripe webhook event: {event_type} (id: {event_id})")

    # Idempotency / replay protection check
    if event_id:
        existing_evt = sync_db.execute(
            select(AuditLog).where(
                AuditLog.action == "STRIPE_WEBHOOK_PROCESSED",
                AuditLog.entity_id == str(event_id),
            ).limit(1)
        ).scalar_one_or_none()
        if existing_evt:
            logger.info(f"Duplicate Stripe webhook event ignored: {event_id} ({event_type})")
            return {"status": "ignored", "reason": "duplicate", "event": event_type, "event_id": event_id}

    target_org_id: Optional[uuid.UUID] = None
    pending_stripe_billing_emails: List[BillingNotificationSpec] = []

    # 1. checkout.session.completed
    if event_type == "checkout.session.completed":
        org_id_str = data_object.get("client_reference_id") or data_object.get("metadata", {}).get("organization_id")
        plan = data_object.get("metadata", {}).get("plan", "basic")
        customer_id = data_object.get("customer")
        subscription_id = data_object.get("subscription")
        payment_status = data_object.get("payment_status")

        # Guard: Unpaid or deferred checkout sessions must not prematurely activate entitlements
        if payment_status not in ("paid", "no_payment_required"):
            logger.info(
                f"Checkout session {data_object.get('id')} completed with unpaid status '{payment_status}'. Awaiting payment."
            )
            if org_id_str:
                try:
                    target_org_id = uuid.UUID(org_id_str)
                    record_audit_event_sync(
                        db=sync_db,
                        action="CHECKOUT_PAYMENT_PENDING",
                        entity_type="CHECKOUT",
                        organization_id=target_org_id,
                        entity_id=str(data_object.get("id")),
                        metadata={"payment_status": payment_status, "plan": plan},
                    )
                except Exception:
                    pass
            if event_id:
                record_audit_event_sync(
                    db=sync_db,
                    action="STRIPE_WEBHOOK_PROCESSED",
                    entity_type="STRIPE_EVENT",
                    organization_id=target_org_id,
                    entity_id=str(event_id),
                    metadata={"event_type": event_type, "status": "deferred_payment_pending"},
                )
            sync_db.commit()
            return {"status": "deferred", "reason": "payment_pending", "event": event_type, "event_id": event_id}

        if org_id_str:
            try:
                target_org_id = uuid.UUID(org_id_str)
                sub = _get_or_create_sub(sync_db, target_org_id, customer_id, subscription_id, plan, provider="stripe", currency="usd")
                sub.provider = "stripe"
                sub.plan = plan
                sub.status = "active"
                sub.currency = "usd"
                if customer_id:
                    sub.stripe_customer_id = customer_id
                    sub.provider_customer_id = customer_id
                if subscription_id:
                    sub.stripe_subscription_id = subscription_id
                    sub.provider_subscription_id = subscription_id

                record_audit_event_sync(
                    db=sync_db,
                    action="PLAN_CHANGED",
                    entity_type="SUBSCRIPTION",
                    organization_id=target_org_id,
                    entity_id=str(sub.id) if getattr(sub, "id", None) else str(target_org_id),
                    metadata={"new_plan": plan, "source": "stripe_checkout", "subscription_id": subscription_id},
                )
                record_audit_event_sync(
                    db=sync_db,
                    action="PLAN_SELECTION_COMPLETED",
                    entity_type="ONBOARDING",
                    organization_id=target_org_id,
                    entity_id=str(target_org_id),
                    metadata={"plan": plan, "source": "stripe_checkout"},
                )
                restore_subscription_monitoring_sync(sync_db, target_org_id, sub.plan)
                act_spec = build_subscription_activated_spec(
                    organization_id=target_org_id,
                    provider="stripe",
                    plan=plan,
                    interval=sub.billing_interval or "month",
                    currency="usd",
                    subscription_ref=subscription_id or str(data_object.get("id") or sub.id),
                    activated_at=datetime.now(timezone.utc),
                    current_period_end=sub.current_period_end,
                )
                if act_spec is not None:
                    pending_stripe_billing_emails.append(act_spec)
                logger.info(f"Upgraded organization {target_org_id} to plan {plan} (RBAC role preserved)")
            except Exception as e:
                logger.error(f"Failed to process checkout.session.completed for {org_id_str}: {e}")

    # 2. checkout.session.async_payment_succeeded
    elif event_type == "checkout.session.async_payment_succeeded":
        org_id_str = data_object.get("client_reference_id") or data_object.get("metadata", {}).get("organization_id")
        plan = data_object.get("metadata", {}).get("plan", "basic")
        customer_id = data_object.get("customer")
        subscription_id = data_object.get("subscription")

        if org_id_str:
            try:
                target_org_id = uuid.UUID(org_id_str)
                sub = _get_or_create_sub(sync_db, target_org_id, customer_id, subscription_id, plan, provider="stripe", currency="usd")
                sub.provider = "stripe"
                sub.plan = plan
                sub.status = "active"
                if customer_id:
                    sub.stripe_customer_id = customer_id
                    sub.provider_customer_id = customer_id
                if subscription_id:
                    sub.stripe_subscription_id = subscription_id
                    sub.provider_subscription_id = subscription_id

                record_audit_event_sync(
                    db=sync_db,
                    action="ASYNC_PAYMENT_SUCCEEDED",
                    entity_type="SUBSCRIPTION",
                    organization_id=target_org_id,
                    entity_id=str(sub.id) if getattr(sub, "id", None) else str(target_org_id),
                    metadata={"new_plan": plan, "subscription_id": subscription_id},
                )
                record_audit_event_sync(
                    db=sync_db,
                    action="PLAN_CHANGED",
                    entity_type="SUBSCRIPTION",
                    organization_id=target_org_id,
                    entity_id=str(sub.id) if getattr(sub, "id", None) else str(target_org_id),
                    metadata={"new_plan": plan, "source": "async_payment_succeeded", "subscription_id": subscription_id},
                )
                record_audit_event_sync(
                    db=sync_db,
                    action="PLAN_SELECTION_COMPLETED",
                    entity_type="ONBOARDING",
                    organization_id=target_org_id,
                    entity_id=str(target_org_id),
                    metadata={"plan": plan, "source": "async_payment"},
                )
                restore_subscription_monitoring_sync(sync_db, target_org_id, sub.plan)
                act_spec = build_subscription_activated_spec(
                    organization_id=target_org_id,
                    provider="stripe",
                    plan=plan,
                    interval=sub.billing_interval or "month",
                    currency="usd",
                    subscription_ref=subscription_id or str(data_object.get("id") or sub.id),
                    activated_at=datetime.now(timezone.utc),
                    current_period_end=sub.current_period_end,
                )
                if act_spec is not None:
                    pending_stripe_billing_emails.append(act_spec)
                logger.info(f"Async payment succeeded for org {target_org_id}, plan {plan} activated")
            except Exception as e:
                logger.error(f"Failed to process async_payment_succeeded for {org_id_str}: {e}")

    # 3. checkout.session.async_payment_failed
    elif event_type == "checkout.session.async_payment_failed":
        org_id_str = data_object.get("client_reference_id") or data_object.get("metadata", {}).get("organization_id")
        plan = data_object.get("metadata", {}).get("plan", "basic")
        if org_id_str:
            try:
                target_org_id = uuid.UUID(org_id_str)
                stmt = select(Subscription).where(Subscription.organization_id == target_org_id)
                sub = sync_db.execute(stmt).scalar_one_or_none()
                if sub and sub.plan != "free" and sub.status != "active":
                    sub.status = "incomplete_expired"
                    sub.plan = "free"
                    pause_organization_monitoring_for_lapse_sync(sync_db, target_org_id, new_plan="free")

                record_audit_event_sync(
                    db=sync_db,
                    action="ASYNC_PAYMENT_FAILED",
                    entity_type="CHECKOUT",
                    organization_id=target_org_id,
                    entity_id=str(data_object.get("id")),
                    metadata={"reason": "async_payment_failed", "plan": plan},
                )
                fail_spec = build_payment_failed_spec(
                    organization_id=target_org_id,
                    provider="stripe",
                    plan=plan,
                    failure_ref=f"cs:{data_object.get('id') or event_id or 'async_failed'}",
                    failed_at=datetime.now(timezone.utc),
                    subscription_status=(sub.status if sub else "incomplete_expired"),
                    amount_minor=data_object.get("amount_total"),
                    currency=data_object.get("currency") or "usd",
                )
                if fail_spec is not None:
                    pending_stripe_billing_emails.append(fail_spec)
                logger.warning(f"Async payment failed for organization {target_org_id}")
            except Exception as e:
                logger.error(f"Failed to process async_payment_failed for {org_id_str}: {e}")

    # 4. customer.subscription.created
    elif event_type == "customer.subscription.created":
        sub_id = data_object.get("id")
        customer_id = data_object.get("customer")
        status_val = data_object.get("status", "active")
        meta_org = data_object.get("metadata", {}).get("organization_id")

        sub = None
        if sub_id:
            sub = sync_db.execute(select(Subscription).where(Subscription.stripe_subscription_id == sub_id)).scalar_one_or_none()
        if not sub and customer_id:
            sub = sync_db.execute(select(Subscription).where(Subscription.stripe_customer_id == customer_id)).scalar_one_or_none()
        if not sub and meta_org:
            try:
                sub = sync_db.execute(select(Subscription).where(Subscription.organization_id == uuid.UUID(meta_org))).scalar_one_or_none()
            except Exception:
                pass

        if sub:
            target_org_id = sub.organization_id
            sub.stripe_subscription_id = sub_id
            sub.provider_subscription_id = sub_id
            if customer_id:
                sub.stripe_customer_id = customer_id
                sub.provider_customer_id = customer_id
            sub.status = status_val
            if status_val in ("active", "trialing"):
                restore_subscription_monitoring_sync(sync_db, sub.organization_id, sub.plan)
            elif status_val in ("canceled", "unpaid", "past_due", "incomplete_expired"):
                pause_organization_monitoring_for_lapse_sync(sync_db, sub.organization_id, new_plan="free")
            record_audit_event_sync(
                db=sync_db,
                action="SUBSCRIPTION_CREATED",
                entity_type="SUBSCRIPTION",
                organization_id=sub.organization_id,
                entity_id=str(sub.id),
                metadata={"stripe_subscription_id": sub_id, "status": status_val},
            )
            logger.info(f"Subscription {sub_id} linked to org {sub.organization_id} with status {status_val}")

    # 5. customer.subscription.updated
    elif event_type == "customer.subscription.updated":
        sub_id = data_object.get("id")
        status_val = data_object.get("status")
        cancel_at_end = data_object.get("cancel_at_period_end", False)

        stmt = select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
        sub = sync_db.execute(stmt).scalar_one_or_none()
        if sub:
            target_org_id = sub.organization_id
            old_plan = sub.plan
            was_cancel_at_end = bool(sub.cancel_at_period_end)
            sub.status = status_val
            sub.cancel_at_period_end = cancel_at_end
            if status_val in ("canceled", "unpaid"):
                sub.plan = "free"

            if status_val in ("active", "trialing"):
                restore_subscription_monitoring_sync(sync_db, sub.organization_id, sub.plan)
            elif status_val in ("canceled", "unpaid", "past_due", "incomplete_expired"):
                pause_organization_monitoring_for_lapse_sync(sync_db, sub.organization_id, new_plan="free")

            record_audit_event_sync(
                db=sync_db,
                action="SUBSCRIPTION_UPDATED",
                entity_type="SUBSCRIPTION",
                organization_id=sub.organization_id,
                entity_id=str(sub.id),
                metadata={"old_plan": old_plan, "new_plan": sub.plan, "status": status_val, "cancel_at_period_end": cancel_at_end},
            )
            if not was_cancel_at_end and cancel_at_end and old_plan != "free":
                sched_spec = build_subscription_canceled_spec(
                    organization_id=sub.organization_id,
                    provider="stripe",
                    plan=old_plan,
                    subscription_ref=sub_id or str(sub.id),
                    cancellation_mode="scheduled_period_end",
                    confirmation_at=datetime.now(timezone.utc),
                    access_end_at=sub.current_period_end,
                )
                if sched_spec is not None:
                    pending_stripe_billing_emails.append(sched_spec)
            elif status_val in ("canceled", "unpaid") and old_plan != "free":
                term_spec = build_subscription_canceled_spec(
                    organization_id=sub.organization_id,
                    provider="stripe",
                    plan=old_plan,
                    subscription_ref=sub_id or str(sub.id),
                    cancellation_mode="immediate",
                    confirmation_at=datetime.now(timezone.utc),
                )
                if term_spec is not None:
                    pending_stripe_billing_emails.append(term_spec)
            logger.info(f"Subscription {sub_id} updated: status={status_val}, plan={sub.plan} (RBAC role preserved)")

    # 6. customer.subscription.deleted
    elif event_type == "customer.subscription.deleted":
        sub_id = data_object.get("id")
        stmt = select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
        sub = sync_db.execute(stmt).scalar_one_or_none()
        if sub:
            target_org_id = sub.organization_id
            old_plan = sub.plan
            sub.status = "canceled"
            sub.plan = "free"
            sub.cancel_at_period_end = False
            pause_organization_monitoring_for_lapse_sync(sync_db, sub.organization_id, new_plan="free")

            record_audit_event_sync(
                db=sync_db,
                action="SUBSCRIPTION_DELETED",
                entity_type="SUBSCRIPTION",
                organization_id=sub.organization_id,
                entity_id=str(sub.id),
                metadata={"old_plan": old_plan, "new_plan": "free", "status": "canceled"},
            )
            if old_plan != "free":
                del_spec = build_subscription_canceled_spec(
                    organization_id=sub.organization_id,
                    provider="stripe",
                    plan=old_plan,
                    subscription_ref=sub_id or str(sub.id),
                    cancellation_mode="immediate",
                    confirmation_at=datetime.now(timezone.utc),
                )
                if del_spec is not None:
                    pending_stripe_billing_emails.append(del_spec)
            logger.info(f"Subscription {sub_id} canceled and downgraded to free for org {sub.organization_id}")

    # 7. invoice.paid
    elif event_type == "invoice.paid":
        sub_id = data_object.get("subscription")
        if sub_id:
            stmt = select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
            sub = sync_db.execute(stmt).scalar_one_or_none()
            if sub:
                target_org_id = sub.organization_id
                sub.status = "active"
                restore_subscription_monitoring_sync(sync_db, sub.organization_id, sub.plan)

                payment_intent = data_object.get("payment_intent")
                pending_stripe_notifications: List[CommissionProcessResult] = []
                if payment_intent:
                    existing_tx = sync_db.execute(
                        select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == payment_intent).limit(1)
                    ).scalar_one_or_none()
                    amount_paid = int(data_object.get("amount_paid", 0) or 0)
                    tax_val = int(data_object.get("tax", 0) or 0)
                    net_val = max(0, amount_paid - max(0, tax_val))
                    paid_ts = datetime.now(timezone.utc)
                    if not existing_tx:
                        tx = PaymentTransaction(
                            organization_id=target_org_id,
                            provider="stripe",
                            provider_payment_id=payment_intent,
                            provider_subscription_id=sub_id,
                            provider_event_id=event_id,
                            amount=amount_paid,
                            gross_amount_minor=amount_paid,
                            tax_amount_minor=tax_val,
                            discount_amount_minor=0,
                            net_amount_minor=net_val,
                            currency=str(data_object.get("currency") or "usd").lower(),
                            status="succeeded",
                            plan=sub.plan,
                            billing_interval=sub.billing_interval,
                            payment_succeeded_at=paid_ts,
                            metadata_json={"invoice_id": data_object.get("id"), "tax_amount_minor": tax_val},
                        )
                        sync_db.add(tx)
                        sync_db.flush()
                    else:
                        tx = existing_tx
                    if settings.ENABLE_STRIPE:
                        try:
                            with sync_db.begin_nested():
                                s_res = process_payment_transaction_for_commission(
                                    sync_db,
                                    payment_tx_id=tx.id,
                                    provider_event_id=event_id,
                                    payment_timestamp=tx.payment_succeeded_at or paid_ts,
                                )
                            pending_stripe_notifications.append(s_res)
                        except Exception as exc:
                            logger.warning(f"Stripe commission hook failed for tx {tx.id}: {type(exc).__name__}")

                record_audit_event_sync(
                    db=sync_db,
                    action="INVOICE_PAID",
                    entity_type="INVOICE",
                    organization_id=sub.organization_id,
                    entity_id=str(data_object.get("id")),
                    metadata={"amount_paid": data_object.get("amount_paid"), "subscription_id": sub_id},
                )
                if event_id:
                    record_audit_event_sync(
                        db=sync_db,
                        action="STRIPE_WEBHOOK_PROCESSED",
                        entity_type="STRIPE_EVENT",
                        organization_id=target_org_id,
                        entity_id=str(event_id),
                        metadata={"event_type": event_type},
                    )
                sync_db.commit()
                dispatch_commission_notifications_batch(pending_stripe_notifications, sync_db=sync_db)
                inv_amt = int(data_object.get("amount_paid", 0) or 0)
                inv_curr = str(data_object.get("currency") or sub.currency or "usd").lower()
                inv_pay_ref = payment_intent or str(data_object.get("id") or "")
                if inv_pay_ref and inv_amt > 0:
                    inv_spec = build_payment_success_spec(
                        organization_id=sub.organization_id,
                        provider="stripe",
                        plan=sub.plan,
                        amount_minor=inv_amt,
                        currency=inv_curr,
                        payment_id=inv_pay_ref,
                        paid_at=datetime.now(timezone.utc),
                        billing_interval=sub.billing_interval,
                        invoice_url=data_object.get("hosted_invoice_url"),
                    )
                    if inv_spec is not None:
                        pending_stripe_billing_emails.append(inv_spec)
                dispatch_billing_notifications_batch(pending_stripe_billing_emails, sync_db=sync_db)
                logger.info(f"Invoice paid for org {sub.organization_id}, subscription {sub_id} active")
                return {"status": "processed", "event": event_type, "event_id": event_id}

    # 8. invoice.payment_failed
    elif event_type == "invoice.payment_failed":
        sub_id = data_object.get("subscription")
        if sub_id:
            stmt = select(Subscription).where(Subscription.stripe_subscription_id == sub_id)
            sub = sync_db.execute(stmt).scalar_one_or_none()
            if sub:
                target_org_id = sub.organization_id
                sub.status = "past_due"
                pause_organization_monitoring_for_lapse_sync(sync_db, sub.organization_id, new_plan="free")
                attempt_count = data_object.get("attempt_count", 1)
                record_audit_event_sync(
                    db=sync_db,
                    action="INVOICE_PAYMENT_FAILED",
                    entity_type="INVOICE",
                    organization_id=sub.organization_id,
                    entity_id=str(data_object.get("id")),
                    metadata={
                        "attempt_count": attempt_count,
                        "amount_due": data_object.get("amount_due"),
                        "subscription_id": sub_id,
                    },
                )
                fail_spec = build_payment_failed_spec(
                    organization_id=sub.organization_id,
                    provider="stripe",
                    plan=sub.plan,
                    failure_ref=f"inv:{data_object.get('id') or event_id}:att:{attempt_count}",
                    failed_at=datetime.now(timezone.utc),
                    subscription_status=sub.status,
                    amount_minor=data_object.get("amount_due") or sub.amount_cents,
                    currency=data_object.get("currency") or sub.currency or "usd",
                )
                if fail_spec is not None:
                    pending_stripe_billing_emails.append(fail_spec)
                logger.warning(
                    f"Invoice payment failed for org {sub.organization_id}, marked past_due (attempt {attempt_count})"
                )

    # Persist processed event ID for deduplication / idempotency
    if event_id:
        record_audit_event_sync(
            db=sync_db,
            action="STRIPE_WEBHOOK_PROCESSED",
            entity_type="STRIPE_EVENT",
            organization_id=target_org_id,
            entity_id=str(event_id),
            metadata={"event_type": event_type},
        )

    sync_db.commit()
    dispatch_billing_notifications_batch(pending_stripe_billing_emails, sync_db=sync_db)
    return {"status": "processed", "event": event_type, "event_id": event_id}
