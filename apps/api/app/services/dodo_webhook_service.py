"""
SiteSecura - Dodo Payments Webhook & Subscription Lifecycle Service (MR-14)
Handles idempotent webhook ledger ingestion, strict checkout-to-subscription correlation,
out-of-order state precedence, activation, renewals, failures, refunds,
cross-gateway switch safety, and quota-aware monitoring restoration.
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.permissions import get_plan_config, normalize_plan_name
from app.core.pricing import (
    normalize_interval,
    resolve_plan_from_dodo_product_id,
    resolve_trusted_pricing,
)
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription, UsageRecord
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
    MONITORING_SUBSCRIPTION_PAUSED_REASON,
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
from app.services.payment_providers import get_dodo_provider, get_payment_provider
from app.services.payment_providers.base import NormalizedSubscriptionEvent, normalize_webhook_headers

logger = logging.getLogger(__name__)


class DodoWebhookValidationError(ValueError):
    """Raised when webhook headers, signature, timestamp, or schema validation fails."""


class DodoWebhookCorrelationError(ValueError):
    """Raised when webhook payload fails checkout/organization/product/amount correlation."""


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _parse_header_timestamp(headers: Mapping[str, str]) -> Optional[datetime]:
    raw_ts = headers.get("webhook-timestamp")
    if not raw_ts:
        return None
    try:
        return datetime.fromtimestamp(int(str(raw_ts).strip()), tz=timezone.utc)
    except Exception:
        return None


def _log_billing_metric(metric: str, **fields: Any) -> None:
    safe_fields = {k: v for k, v in fields.items() if v is not None}
    logger.info("billing_metric=%s details=%s", metric, safe_fields)


def _event_precedence_rank(event_type: str) -> int:
    ranks = {
        "payment_failed": 1,
        "subscription_on_hold": 1,
        "subscription_past_due": 1,
        "subscription_failed": 1,
        "subscription_paused": 2,
        "subscription_activated": 3,
        "subscription_renewed": 3,
        "subscription_unpaused": 3,
        "subscription_plan_changed": 3,
        "subscription_updated": 3,
        "payment_succeeded": 3,
        "refund_succeeded": 3,
        "subscription_cancelled": 4,
        "subscription_expired": 5,
    }
    return ranks.get(event_type, 0)


def _current_subscription_rank(sub: Subscription) -> int:
    status_val = (sub.status or "").lower()
    if status_val == "expired":
        return 5
    if status_val == "canceled":
        return 4
    if status_val in ("active", "trialing"):
        return 3
    if status_val == "paused":
        return 2
    if status_val in ("past_due", "on_hold", "incomplete_expired"):
        return 1
    return 0


def _is_stale_out_of_order(
    sub: Optional[Subscription],
    event: NormalizedSubscriptionEvent,
    event_ts: datetime,
) -> Tuple[bool, str]:
    """
    Determines whether an incoming webhook event is stale relative to persisted subscription state.
    Applies strict monotonic UTC timestamp checks and deterministic equal-timestamp precedence.
    """
    if not sub:
        return False, ""
    if sub.provider != "dodo":
        return False, ""
    if sub.provider_subscription_id and event.provider_subscription_id and sub.provider_subscription_id != event.provider_subscription_id:
        return False, ""

    last_evt = _ensure_utc(sub.last_webhook_event_at)
    last_paid = _ensure_utc(sub.last_payment_succeeded_at)

    is_negative_lifecycle = event.event_type in (
        "payment_failed",
        "subscription_on_hold",
        "subscription_past_due",
        "subscription_failed",
        "subscription_cancelled",
        "subscription_expired",
    )

    if is_negative_lifecycle and last_paid and event_ts < last_paid:
        return True, "stale_before_last_payment"

    if last_evt:
        if event_ts < last_evt:
            return True, "stale_out_of_order_event"
        if event_ts == last_evt:
            incoming_rank = _event_precedence_rank(event.event_type)
            current_rank = _current_subscription_rank(sub)
            if incoming_rank < current_rank:
                return True, "stale_equal_timestamp_precedence"

    return False, ""


def _acquire_webhook_ledger_slot(
    sync_db: Session,
    event_id: str,
    raw_event_type: str,
    event: NormalizedSubscriptionEvent,
    event_ts: datetime,
    now_utc: datetime,
) -> Tuple[PaymentWebhookEvent, str]:
    """
    Concurrency-safe ledger acquisition using UNIQUE(provider, provider_event_id).
    Returns (ledger_row, mode) where mode is 'new', 'retry', 'duplicate', or 'in_flight'.
    """
    safe_meta = {
        "plan": event.plan,
        "interval": event.interval,
        "currency": event.currency,
        "product_id": event.product_id,
        "checkout_session_id": event.checkout_session_id,
        "subscription_id": event.provider_subscription_id,
    }

    ledger_row = PaymentWebhookEvent(
        id=uuid.uuid4(),
        provider="dodo",
        provider_event_id=event_id,
        event_type=raw_event_type,
        organization_id=event.organization_id,
        provider_customer_id=event.provider_customer_id,
        provider_subscription_id=event.provider_subscription_id,
        provider_payment_id=event.provider_payment_id,
        processing_status="processing",
        received_at=now_utc,
        provider_event_created_at=event_ts,
        attempt_count=1,
        safe_metadata={k: v for k, v in safe_meta.items() if v is not None},
    )

    try:
        with sync_db.begin_nested():
            sync_db.add(ledger_row)
            sync_db.flush()
        return ledger_row, "new"
    except IntegrityError:
        stmt = select(PaymentWebhookEvent).where(
            PaymentWebhookEvent.provider == "dodo",
            PaymentWebhookEvent.provider_event_id == event_id,
        )
        bind = sync_db.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            stmt = stmt.with_for_update()

        existing = sync_db.execute(stmt).scalar_one_or_none()
        if not existing:
            raise

        if existing.processing_status in ("processed", "ignored"):
            return existing, "duplicate"
        if existing.processing_status == "processing":
            return existing, "in_flight"

        # Retry previously failed event safely
        existing.attempt_count = (existing.attempt_count or 0) + 1
        existing.processing_status = "processing"
        existing.last_error_code = None
        existing.received_at = now_utc
        sync_db.flush()
        return existing, "retry"


def _persist_failed_ledger_state(
    sync_db: Session,
    event_id: str,
    raw_event_type: str,
    error_code: str,
    event: Optional[NormalizedSubscriptionEvent],
    event_ts: Optional[datetime],
    now_utc: datetime,
) -> None:
    """Best-effort recording of failed webhook attempt after rolling back failed TX."""
    try:
        sync_db.rollback()
        existing = sync_db.execute(
            select(PaymentWebhookEvent).where(
                PaymentWebhookEvent.provider == "dodo",
                PaymentWebhookEvent.provider_event_id == event_id,
            ).limit(1)
        ).scalar_one_or_none()

        if existing:
            if existing.processing_status in ("processed", "ignored"):
                return
            existing.processing_status = "failed"
            existing.last_error_code = error_code[:100]
            existing.attempt_count = (existing.attempt_count or 0) + (0 if existing.processing_status == "failed" else 1)
            existing.processed_at = None
        else:
            row = PaymentWebhookEvent(
                id=uuid.uuid4(),
                provider="dodo",
                provider_event_id=event_id,
                event_type=raw_event_type[:120],
                organization_id=event.organization_id if event else None,
                provider_customer_id=event.provider_customer_id if event else None,
                provider_subscription_id=event.provider_subscription_id if event else None,
                provider_payment_id=event.provider_payment_id if event else None,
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
        logger.warning("Failed persisting failed webhook ledger state (%s).", type(inner_exc).__name__)
        try:
            sync_db.rollback()
        except Exception:
            pass


def _record_dodo_payment_tx(
    sync_db: Session,
    org_id: uuid.UUID,
    event: NormalizedSubscriptionEvent,
    status_val: str,
    amount_val: int,
    plan_val: Optional[str],
    interval_val: Optional[str],
    event_id: str,
    event_ts: Optional[datetime] = None,
) -> Optional[PaymentTransaction]:
    """Idempotently inserts or enriches a PaymentTransaction row without overwriting unrelated charges."""
    if not event.provider_payment_id:
        return None

    gross_val = event.gross_amount if event.gross_amount is not None else amount_val
    tax_val = event.tax_amount if event.tax_amount is not None else 0
    disc_val = event.discount_amount if event.discount_amount is not None else 0
    net_val = event.net_amount if event.net_amount is not None else max(0, gross_val - max(0, tax_val))
    succeeded_at = _ensure_utc(event_ts) if status_val == "succeeded" else None

    existing_tx = sync_db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.provider_payment_id == event.provider_payment_id
        ).limit(1)
    ).scalar_one_or_none()

    if existing_tx:
        existing_gross = existing_tx.gross_amount_minor if existing_tx.gross_amount_minor is not None else existing_tx.amount
        has_authoritative_breakdown = (
            (event.tax_amount is not None and (existing_tx.tax_amount_minor in (None, 0)) and (event.tax_amount > 0 or gross_val > (existing_gross or 0)))
            or (event.event_type == "payment_succeeded" and status_val == "succeeded" and gross_val > (existing_gross or 0))
        )
        if event.provider_event_id and (not existing_tx.provider_event_id or has_authoritative_breakdown):
            existing_tx.provider_event_id = event_id
        if existing_tx.gross_amount_minor is None or has_authoritative_breakdown:
            existing_tx.gross_amount_minor = gross_val
            if status_val == "succeeded" and (existing_tx.amount or 0) < gross_val:
                existing_tx.amount = gross_val
        if existing_tx.tax_amount_minor is None or has_authoritative_breakdown:
            existing_tx.tax_amount_minor = tax_val
        if existing_tx.discount_amount_minor is None or (has_authoritative_breakdown and event.discount_amount is not None):
            existing_tx.discount_amount_minor = disc_val
        if existing_tx.net_amount_minor is None or has_authoritative_breakdown:
            existing_tx.net_amount_minor = net_val
        if not existing_tx.payment_method and event.payment_method:
            existing_tx.payment_method = event.payment_method
        if status_val == "succeeded" and existing_tx.payment_succeeded_at is None:
            existing_tx.payment_succeeded_at = succeeded_at or datetime.now(timezone.utc)
        existing_meta = dict(existing_tx.metadata_json or {})
        meta_updated = False
        if event.invoice_url and not existing_meta.get("invoice_url"):
            existing_meta["invoice_url"] = event.invoice_url
            meta_updated = True
        if event.checkout_session_id and not existing_meta.get("checkout_session_id"):
            existing_meta["checkout_session_id"] = event.checkout_session_id
            meta_updated = True
        if event.tax_amount is not None and (has_authoritative_breakdown or "tax_amount_minor" not in existing_meta):
            existing_meta["tax_amount_minor"] = event.tax_amount
            meta_updated = True
        if event.discount_amount is not None and (has_authoritative_breakdown or "discount_amount_minor" not in existing_meta):
            existing_meta["discount_amount_minor"] = event.discount_amount
            meta_updated = True
        if has_authoritative_breakdown:
            existing_meta["enriched_source"] = f"dodo_{event.event_type}"
            meta_updated = True
        if meta_updated:
            existing_tx.metadata_json = existing_meta
        return existing_tx

    tx_meta: Dict[str, Any] = {"source": f"dodo_{event.event_type}"}
    if event.invoice_url:
        tx_meta["invoice_url"] = event.invoice_url
    if event.checkout_session_id:
        tx_meta["checkout_session_id"] = event.checkout_session_id
    if event.tax_amount is not None:
        tx_meta["tax_amount_minor"] = event.tax_amount
    if event.discount_amount is not None:
        tx_meta["discount_amount_minor"] = event.discount_amount

    tx = PaymentTransaction(
        organization_id=org_id,
        provider="dodo",
        provider_payment_id=event.provider_payment_id,
        provider_subscription_id=event.provider_subscription_id,
        provider_event_id=event_id,
        amount=amount_val,
        gross_amount_minor=gross_val,
        tax_amount_minor=tax_val,
        discount_amount_minor=disc_val,
        net_amount_minor=net_val,
        currency="usd",
        status=status_val,
        plan=plan_val,
        billing_interval=interval_val,
        payment_method=event.payment_method,
        error_code=event.error_code,
        error_description=(event.error_description[:500] if event.error_description else None),
        payment_succeeded_at=succeeded_at,
        metadata_json=tx_meta,
    )
    try:
        with sync_db.begin_nested():
            sync_db.add(tx)
            sync_db.flush()
        return tx
    except IntegrityError:
        raced_tx = sync_db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.provider_payment_id == event.provider_payment_id
            ).limit(1)
        ).scalar_one_or_none()
        if raced_tx and not raced_tx.provider_event_id:
            raced_tx.provider_event_id = event_id
        return raced_tx


def _safely_process_dodo_commission(
    sync_db: Session,
    *,
    tx: Optional[PaymentTransaction],
    event_id: str,
    payment_ts: Optional[datetime],
    pending_notifications: List[CommissionProcessResult],
) -> None:
    if not tx or tx.status != "succeeded":
        return
    try:
        with sync_db.begin_nested():
            res = process_payment_transaction_for_commission(
                sync_db,
                payment_tx_id=tx.id,
                provider_event_id=event_id,
                payment_timestamp=payment_ts or tx.payment_succeeded_at or tx.created_at,
            )
        pending_notifications.append(res)
    except Exception as exc:
        logger.warning(
            "commission_metric=dodo_commission_hook_failed tx_id=%s event_id=%s error_type=%s",
            getattr(tx, "id", None),
            event_id,
            type(exc).__name__,
        )


def _sync_monitoring_restore_if_eligible(
    sync_db: Session,
    organization_id: uuid.UUID,
    plan: str,
    now_dt: datetime,
) -> int:
    """
    Restores lapsed monitoring strictly if the plan allows monitoring and monthly
    scan quota is not already exhausted. Never re-enables user-disabled websites.
    """
    norm_plan = normalize_plan_name(plan)
    plan_cfg = get_plan_config(norm_plan)
    if not plan_cfg.get("monitoring_allowed", False):
        return 0

    period_month = now_dt.strftime("%Y-%m")
    usage = sync_db.execute(
        select(UsageRecord).where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        ).limit(1)
    ).scalar_one_or_none()

    max_scans = int(plan_cfg.get("max_scans_per_month") or 0)
    if usage and usage.scans_count >= max_scans:
        _log_billing_metric(
            "monitoring_restore_skipped_quota_exhausted",
            organization_id=str(organization_id),
            plan=norm_plan,
        )
        return 0

    return restore_subscription_monitoring_sync(
        sync_db=sync_db,
        organization_id=organization_id,
        new_plan=norm_plan,
        now=now_dt,
        commit=False,
    )


def _find_checkout_audit_for_dodo(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
) -> Optional[AuditLog]:
    """Resolves trusted CHECKOUT_INITIATED audit record via checkout_session_id or org correlation."""
    if event.checkout_session_id:
        audit = sync_db.execute(
            select(AuditLog).where(
                AuditLog.action == "CHECKOUT_INITIATED",
                AuditLog.entity_id == event.checkout_session_id,
            ).order_by(AuditLog.created_at.desc()).limit(1)
        ).scalar_one_or_none()
        return audit

    if event.organization_id:
        candidates = sync_db.execute(
            select(AuditLog).where(
                AuditLog.organization_id == event.organization_id,
                AuditLog.action == "CHECKOUT_INITIATED",
            ).order_by(AuditLog.created_at.desc()).limit(10)
        ).scalars().all()
        for row in candidates:
            meta = row.metadata_json or {}
            prov = meta.get("provider")
            if prov and prov != "dodo":
                continue
            if event.product_id and meta.get("product_id") and meta.get("product_id") != event.product_id:
                continue
            return row
    return None


def _cancel_replaced_subscription_safely(
    sync_db: Session,
    old_sub: Subscription,
    new_provider: str,
    new_subscription_id: str,
    new_plan: str,
) -> None:
    """Cancels previous active gateway subscription ONLY after new Dodo payment/activation is verified."""
    old_provider = old_sub.provider
    old_sub_id = old_sub.provider_subscription_id or old_sub.razorpay_subscription_id or old_sub.stripe_subscription_id
    if not old_sub_id or old_sub_id == new_subscription_id:
        return
    if old_sub.status in ("canceled", "expired", "incomplete_expired") or old_sub.plan == "free":
        return

    old_proxy = Subscription(
        id=old_sub.id,
        organization_id=old_sub.organization_id,
        provider=old_provider,
        provider_customer_id=old_sub.provider_customer_id,
        provider_subscription_id=old_sub_id,
        razorpay_subscription_id=old_sub.razorpay_subscription_id,
        stripe_subscription_id=old_sub.stripe_subscription_id,
        plan=old_sub.plan,
        status=old_sub.status,
    )

    try:
        try:
            old_adapter = get_payment_provider(old_provider)
        except HTTPException as prov_exc:
            err_code = prov_exc.detail.get("error", {}).get("code") if isinstance(prov_exc.detail, dict) else None
            if prov_exc.status_code == 503 and err_code in ("DODO_DISABLED", "RAZORPAY_DISABLED", "STRIPE_DISABLED"):
                from app.services.payment_providers import get_cancellation_provider

                old_adapter = get_cancellation_provider(old_provider, old_proxy)
            else:
                raise
        old_adapter.cancel_subscription(old_proxy, cancel_at_period_end=False)
        record_audit_event_sync(
            db=sync_db,
            action="PREVIOUS_SUBSCRIPTION_CANCELLED",
            entity_type="SUBSCRIPTION",
            organization_id=old_sub.organization_id,
            entity_id=str(old_sub.id),
            metadata={
                "old_provider": old_provider,
                "old_subscription_id": old_sub_id,
                "new_provider": new_provider,
                "new_subscription_id": new_subscription_id,
                "new_plan": new_plan,
            },
        )
    except Exception as cancel_exc:
        logger.warning(
            "Failed cancelling replaced subscription %s on %s (%s).",
            old_sub_id,
            old_provider,
            type(cancel_exc).__name__,
        )
        record_audit_event_sync(
            db=sync_db,
            action="PREVIOUS_SUBSCRIPTION_CANCEL_FAILED",
            entity_type="SUBSCRIPTION",
            organization_id=old_sub.organization_id,
            entity_id=str(old_sub.id),
            metadata={
                "old_provider": old_provider,
                "old_subscription_id": old_sub_id,
                "new_provider": new_provider,
                "new_subscription_id": new_subscription_id,
                "error_type": type(cancel_exc).__name__,
            },
        )


def _validate_dodo_currency_product_and_amount(
    event: NormalizedSubscriptionEvent,
    checkout_audit: Optional[AuditLog],
    existing_sub: Optional[Subscription],
    *,
    require_product: bool = True,
) -> Tuple[str, str, int]:
    """
    Validates USD currency, configured Dodo product ID, plan/interval alignment,
    and authoritative USD pricing against pre-tax payment amounts.
    """
    if (event.currency or "").lower() != "usd":
        raise DodoWebhookCorrelationError("CURRENCY_MISMATCH")

    audit_meta = (checkout_audit.metadata_json or {}) if checkout_audit else {}
    if audit_meta.get("provider") and audit_meta.get("provider") != "dodo":
        raise DodoWebhookCorrelationError("CHECKOUT_PROVIDER_MISMATCH")
    if audit_meta.get("currency") and str(audit_meta.get("currency")).lower() != "usd":
        raise DodoWebhookCorrelationError("CHECKOUT_CURRENCY_MISMATCH")

    mapped_product: Optional[Tuple[str, str]] = None
    if event.product_id:
        mapped_product = resolve_plan_from_dodo_product_id(event.product_id)
        if not mapped_product:
            raise DodoWebhookCorrelationError("UNKNOWN_DODO_PRODUCT")
    elif require_product and not (existing_sub and existing_sub.plan not in (None, "free")):
        raise DodoWebhookCorrelationError("MISSING_DODO_PRODUCT")

    plan: Optional[str] = mapped_product[0] if mapped_product else (audit_meta.get("plan") or event.plan or (existing_sub.plan if existing_sub else None))
    interval_raw: Optional[str] = mapped_product[1] if mapped_product else (audit_meta.get("interval") or event.interval or (existing_sub.billing_interval if existing_sub else "month"))

    if not plan or plan not in ("basic", "pro", "agency"):
        raise DodoWebhookCorrelationError("INVALID_RESOLVED_PLAN")

    interval = normalize_interval(interval_raw)

    # Cross-check metadata / checkout audit agreement if present
    if mapped_product and audit_meta.get("plan") and audit_meta["plan"] != mapped_product[0]:
        raise DodoWebhookCorrelationError("CHECKOUT_PLAN_MISMATCH")
    if mapped_product and audit_meta.get("interval") and normalize_interval(audit_meta["interval"]) != mapped_product[1]:
        raise DodoWebhookCorrelationError("CHECKOUT_INTERVAL_MISMATCH")
    if mapped_product and event.metadata.get("plan") and str(event.metadata["plan"]).lower() != mapped_product[0]:
        raise DodoWebhookCorrelationError("METADATA_PLAN_MISMATCH")

    pricing = resolve_trusted_pricing(plan, interval, "usd")
    expected_subunits = pricing.amount_subunits

    if audit_meta.get("amount_cents") is not None and int(audit_meta["amount_cents"]) != expected_subunits:
        raise DodoWebhookCorrelationError("CHECKOUT_AMOUNT_MISMATCH")

    if event.amount is not None:
        comparable_amount = event.amount - (event.tax_amount or 0) if event.tax_amount is not None else event.amount
        if comparable_amount < expected_subunits or event.amount <= 0:
            raise DodoWebhookCorrelationError("PAYMENT_AMOUNT_UNDERPAID")

    return plan, interval, expected_subunits


def _verify_checkout_reference_not_reused(
    sync_db: Session,
    checkout_session_id: Optional[str],
    sub_id: Optional[str],
) -> None:
    if not checkout_session_id:
        return
    prior_events = sync_db.execute(
        select(PaymentWebhookEvent).where(
            PaymentWebhookEvent.provider == "dodo",
            PaymentWebhookEvent.processing_status == "processed",
            PaymentWebhookEvent.event_type.in_(["subscription.active", "payment.succeeded"]),
        )
    ).scalars().all()
    for evt in prior_events:
        meta = evt.safe_metadata or {}
        if meta.get("checkout_session_id") == checkout_session_id:
            if sub_id and evt.provider_subscription_id and evt.provider_subscription_id != sub_id:
                raise DodoWebhookCorrelationError("CHECKOUT_REFERENCE_REUSED")


def process_dodo_webhook_event(
    payload: bytes,
    headers: Mapping[str, str],
    sync_db: Session,
) -> Dict[str, Any]:
    """
    Full verified, idempotent, concurrency-safe Dodo webhook processor:
      1. Raw body & Standard Webhooks signature verification.
      2. Persistent PaymentWebhookEvent ledger deduplication.
      3. Checkout / subscription / product / currency / amount correlation.
      4. Lifecycle handlers (activate, renew, failure/on_hold/past_due, cancel/expire, refund).
      5. Out-of-order protection and quota-aware monitoring sync.
    """
    norm_headers = normalize_webhook_headers(headers)
    dodo = get_dodo_provider()

    try:
        raw_event = dodo.verify_webhook_signature(payload, headers=norm_headers)
    except ValueError as exc:
        _log_billing_metric("webhook_signature_invalid", provider="dodo")
        raise DodoWebhookValidationError(str(exc)) from None

    webhook_id = (norm_headers.get("webhook-id") or "").strip()
    if not webhook_id:
        _log_billing_metric("webhook_missing_event_id", provider="dodo")
        raise DodoWebhookValidationError("Missing webhook-id header.")

    raw_type = raw_event.get("type")
    if not raw_type or not isinstance(raw_event.get("data"), dict):
        raise DodoWebhookValidationError("Invalid Dodo webhook event payload structure.")

    header_ts = _parse_header_timestamp(norm_headers)
    try:
        event = dodo.normalize_webhook_event(
            raw_event,
            sync_db,
            webhook_id=webhook_id,
            webhook_timestamp=header_ts,
        )
    except ValueError as norm_exc:
        err_code = str(norm_exc) or "INVALID_WEBHOOK_PAYLOAD"
        _log_billing_metric("webhook_normalization_failed", provider="dodo", event_id=webhook_id, error_code=err_code)
        _persist_failed_ledger_state(sync_db, webhook_id, str(raw_type), err_code, None, header_ts, datetime.now(timezone.utc))
        raise DodoWebhookValidationError(err_code) from None
    event_ts = _ensure_utc(event.event_timestamp) or header_ts or datetime.now(timezone.utc)
    now_utc = datetime.now(timezone.utc)

    _log_billing_metric("webhook_received", provider="dodo", event_id=webhook_id, event_type=event.event_type)

    ledger_row, mode = _acquire_webhook_ledger_slot(
        sync_db=sync_db,
        event_id=webhook_id,
        raw_event_type=str(raw_type),
        event=event,
        event_ts=event_ts,
        now_utc=now_utc,
    )

    if mode in ("duplicate", "in_flight"):
        _log_billing_metric("webhook_duplicate_ignored", provider="dodo", event_id=webhook_id, mode=mode)
        return {
            "status": "ignored",
            "reason": "duplicate" if mode == "duplicate" else "duplicate_in_flight",
            "event": event.event_type,
            "event_id": webhook_id,
        }

    # Unsupported or explicitly classified non-mutating SDK event -> safely record 'ignored' and return 200
    if event.event_type in ("unsupported", "non_mutating_sdk_event"):
        ledger_row.organization_id = event.organization_id
        ledger_row.processing_status = "ignored"
        ledger_row.processed_at = now_utc
        sync_db.commit()
        reason = "non_mutating_sdk_event" if event.event_type == "non_mutating_sdk_event" else "unsupported_event"
        _log_billing_metric("webhook_unsupported_ignored", provider="dodo", event_id=webhook_id, raw_type=str(raw_type), reason=reason)
        return {
            "status": "ignored",
            "reason": reason,
            "event": str(raw_type),
            "event_id": webhook_id,
        }

    resolved_org_id: Optional[uuid.UUID] = event.organization_id
    pending_commission_notifications: List[CommissionProcessResult] = []
    pending_billing_emails: List[BillingNotificationSpec] = []

    try:
        # 1. Refund & Dispute handling resolves strictly via PaymentTransaction ownership
        if event.event_type == "refund_succeeded":
            resolved_org_id = _handle_dodo_refund(
                sync_db,
                event,
                webhook_id,
                pending_notifications=pending_commission_notifications,
                pending_billing_emails=pending_billing_emails,
            )
        elif event.event_type in ("dispute_opened", "dispute_challenged", "dispute_lost", "dispute_won"):
            resolved_org_id = _handle_dodo_dispute(
                sync_db, event, webhook_id, pending_notifications=pending_commission_notifications
            )

        # 2. Initial Subscription Activation (`subscription.active`)
        elif event.event_type == "subscription_activated":
            resolved_org_id = _handle_dodo_activation(
                sync_db,
                event,
                webhook_id,
                event_ts,
                dodo,
                ledger_row,
                pending_notifications=pending_commission_notifications,
                pending_billing_emails=pending_billing_emails,
            )

        # 3. Renewal / Payment Succeeded
        elif event.event_type in ("subscription_renewed", "payment_succeeded"):
            resolved_org_id, outcome = _handle_dodo_renewal_or_payment(
                sync_db,
                event,
                webhook_id,
                event_ts,
                pending_notifications=pending_commission_notifications,
                pending_billing_emails=pending_billing_emails,
            )
            if outcome == "ignored_stale":
                ledger_row.organization_id = resolved_org_id
                ledger_row.processing_status = "ignored"
                ledger_row.processed_at = now_utc
                sync_db.commit()
                return {"status": "ignored", "reason": "stale_out_of_order_event", "event": event.event_type, "event_id": webhook_id}

        # 4. Plan change / Pause / Unpause / Update lifecycle events
        elif event.event_type == "subscription_plan_changed":
            resolved_org_id, outcome = _handle_dodo_plan_changed(sync_db, event, webhook_id, event_ts)
            if outcome in ("ignored_stale", "ignored_superseded"):
                ledger_row.organization_id = resolved_org_id
                ledger_row.processing_status = "ignored"
                ledger_row.processed_at = now_utc
                sync_db.commit()
                reason = "superseded_subscription" if outcome == "ignored_superseded" else "stale_out_of_order_event"
                return {"status": "ignored", "reason": reason, "event": event.event_type, "event_id": webhook_id}

        elif event.event_type in ("subscription_paused", "subscription_unpaused"):
            resolved_org_id, outcome = _handle_dodo_pause_or_unpause(sync_db, event, webhook_id, event_ts)
            if outcome in ("ignored_stale", "ignored_terminated", "ignored_superseded"):
                ledger_row.organization_id = resolved_org_id
                ledger_row.processing_status = "ignored"
                ledger_row.processed_at = now_utc
                sync_db.commit()
                reason = "superseded_subscription" if outcome == "ignored_superseded" else outcome
                return {"status": "ignored", "reason": reason, "event": event.event_type, "event_id": webhook_id}

        elif event.event_type == "subscription_updated":
            resolved_org_id, outcome = _handle_dodo_subscription_updated(
                sync_db,
                event,
                webhook_id,
                event_ts,
                pending_billing_emails=pending_billing_emails,
            )
            if outcome in ("ignored_stale", "ignored_superseded"):
                ledger_row.organization_id = resolved_org_id
                ledger_row.processing_status = "ignored"
                ledger_row.processed_at = now_utc
                sync_db.commit()
                reason = "superseded_subscription" if outcome == "ignored_superseded" else "stale_out_of_order_event"
                return {"status": "ignored", "reason": reason, "event": event.event_type, "event_id": webhook_id}

        # 5. Non-activating / audit-only lifecycle events (dunning, payment processing/cancelled, refund failed, payment method updated)
        elif event.event_type in (
            "subscription_payment_method_updated",
            "dunning_started",
            "dunning_recovered",
            "payment_processing",
            "payment_cancelled",
            "refund_failed",
        ):
            resolved_org_id = _handle_dodo_informational_audit(sync_db, event, webhook_id, event_ts)

        # 6. Negative lifecycle & failure events
        elif event.event_type in (
            "payment_failed",
            "subscription_on_hold",
            "subscription_past_due",
            "subscription_failed",
            "subscription_cancelled",
            "subscription_expired",
        ):
            resolved_org_id, outcome = _handle_dodo_failure_or_termination(
                sync_db,
                event,
                webhook_id,
                event_ts,
                pending_billing_emails=pending_billing_emails,
            )
            if outcome in ("ignored_stale", "ignored_superseded"):
                ledger_row.organization_id = resolved_org_id
                ledger_row.processing_status = "ignored"
                ledger_row.processed_at = now_utc
                sync_db.commit()
                reason = "superseded_subscription" if outcome == "ignored_superseded" else "stale_out_of_order_event"
                return {"status": "ignored", "reason": reason, "event": event.event_type, "event_id": webhook_id}

        ledger_row.organization_id = resolved_org_id
        ledger_row.processing_status = "processed"
        ledger_row.processed_at = now_utc
        ledger_row.last_error_code = None
        sync_db.commit()

        dispatch_commission_notifications_batch(pending_commission_notifications, sync_db=sync_db)
        dispatch_billing_notifications_batch(pending_billing_emails, sync_db=sync_db)

        _log_billing_metric(
            "webhook_processed",
            provider="dodo",
            event_id=webhook_id,
            event_type=event.event_type,
            organization_id=str(resolved_org_id) if resolved_org_id else None,
        )
        return {"status": "processed", "event": event.event_type, "event_id": webhook_id}

    except DodoWebhookCorrelationError as corr_exc:
        err_code = str(corr_exc) or "CORRELATION_FAILED"
        _log_billing_metric("webhook_correlation_failed", provider="dodo", event_id=webhook_id, error_code=err_code)
        _persist_failed_ledger_state(sync_db, webhook_id, str(raw_type), err_code, event, event_ts, now_utc)
        raise
    except HTTPException as http_exc:
        _log_billing_metric("webhook_provider_retryable_error", provider="dodo", event_id=webhook_id, status_code=http_exc.status_code)
        _persist_failed_ledger_state(sync_db, webhook_id, str(raw_type), f"HTTP_{http_exc.status_code}", event, event_ts, now_utc)
        raise
    except Exception as exc:
        _log_billing_metric("webhook_processing_error", provider="dodo", event_id=webhook_id, error_type=type(exc).__name__)
        _persist_failed_ledger_state(sync_db, webhook_id, str(raw_type), type(exc).__name__, event, event_ts, now_utc)
        raise


def _handle_dodo_activation(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
    dodo_provider: Any,
    ledger_row: PaymentWebhookEvent,
    pending_notifications: Optional[List[CommissionProcessResult]] = None,
    pending_billing_emails: Optional[List[BillingNotificationSpec]] = None,
) -> uuid.UUID:
    sub_id = event.provider_subscription_id
    if not sub_id:
        raise DodoWebhookCorrelationError("MISSING_SUBSCRIPTION_ID")

    bound_sub = sync_db.execute(
        select(Subscription).where(Subscription.provider_subscription_id == sub_id).limit(1)
    ).scalar_one_or_none()

    if bound_sub and bound_sub.provider != "dodo":
        raise DodoWebhookCorrelationError("PROVIDER_MISMATCH_ON_EXISTING_SUB")

    checkout_audit = _find_checkout_audit_for_dodo(sync_db, event)

    # Reject unknown/uncorrelatable subscriptions without a trusted checkout record
    if not bound_sub and not checkout_audit:
        raise DodoWebhookCorrelationError("MISSING_CHECKOUT_RECORD")

    # Determine authoritative organization ID
    if bound_sub:
        if event.organization_id and event.organization_id != bound_sub.organization_id:
            raise DodoWebhookCorrelationError("FORGED_ORG_METADATA")
        org_id = bound_sub.organization_id
    else:
        assert checkout_audit is not None
        if event.organization_id and checkout_audit.organization_id != event.organization_id:
            raise DodoWebhookCorrelationError("FORGED_CHECKOUT_ORG")
        org_id = checkout_audit.organization_id

    _verify_checkout_reference_not_reused(sync_db, checkout_audit.entity_id if checkout_audit else event.checkout_session_id, sub_id)

    # Confirm subscription state/payment eligibility if no payment_id was included in subscription.active
    if not event.provider_payment_id:
        prior_paid_tx = sync_db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.provider == "dodo",
                PaymentTransaction.provider_subscription_id == sub_id,
                PaymentTransaction.status == "succeeded",
            ).limit(1)
        ).scalar_one_or_none()
        if not prior_paid_tx:
            # Verify directly with provider API when available & configured; raise temporary HTTPException if unreachable
            remote = dodo_provider.retrieve_subscription(sub_id)
            if str(remote.get("status") or "").lower() != "active":
                raise DodoWebhookCorrelationError("SUBSCRIPTION_NOT_ACTIVE_AT_PROVIDER")
            if not event.product_id and remote.get("product_id"):
                event.product_id = str(remote["product_id"])
            if not event.provider_customer_id and remote.get("customer_id"):
                event.provider_customer_id = str(remote["customer_id"])
            if event.amount is None and isinstance(remote.get("recurring_pre_tax_amount"), int):
                event.amount = remote["recurring_pre_tax_amount"]

    plan, interval, authoritative_amount = _validate_dodo_currency_product_and_amount(
        event, checkout_audit, bound_sub, require_product=True
    )

    org_sub = bound_sub or sync_db.execute(
        select(Subscription).where(Subscription.organization_id == org_id).limit(1)
    ).scalar_one_or_none()

    if org_sub:
        stale, reason = _is_stale_out_of_order(org_sub, event, event_ts)
        if stale:
            _log_billing_metric("webhook_stale_ignored", provider="dodo", event_id=webhook_id, reason=reason)
            return org_id

        # Cross-gateway or interval switch: cancel old active provider subscription ONLY after verified activation
        if (
            org_sub.provider_subscription_id
            and org_sub.provider_subscription_id != sub_id
            and org_sub.status in ("active", "trialing", "past_due")
            and org_sub.plan != "free"
        ):
            _cancel_replaced_subscription_safely(sync_db, org_sub, "dodo", sub_id, plan)

        org_sub.provider = "dodo"
        org_sub.provider_customer_id = event.provider_customer_id or org_sub.provider_customer_id
        org_sub.provider_subscription_id = sub_id
        org_sub.currency = "usd"
        org_sub.billing_interval = interval
        org_sub.amount_cents = authoritative_amount
        org_sub.plan = plan
        org_sub.status = "active"
        org_sub.cancel_at_period_end = event.cancel_at_period_end
        if event.current_period_start:
            org_sub.current_period_start = event.current_period_start
        if event.current_period_end:
            org_sub.current_period_end = event.current_period_end
        org_sub.last_webhook_event_at = event_ts
        if event.provider_payment_id:
            org_sub.last_payment_succeeded_at = event_ts
    else:
        org_sub = Subscription(
            organization_id=org_id,
            provider="dodo",
            provider_customer_id=event.provider_customer_id,
            provider_subscription_id=sub_id,
            currency="usd",
            billing_interval=interval,
            amount_cents=authoritative_amount,
            plan=plan,
            status="active",
            current_period_start=event.current_period_start,
            current_period_end=event.current_period_end,
            cancel_at_period_end=event.cancel_at_period_end,
            last_webhook_event_at=event_ts,
            last_payment_succeeded_at=event_ts if event.provider_payment_id else None,
        )
        sync_db.add(org_sub)
        sync_db.flush()

    if event.checkout_session_id and ledger_row.safe_metadata is not None:
        ledger_row.safe_metadata = {**ledger_row.safe_metadata, "checkout_session_id": event.checkout_session_id}

    if event.provider_payment_id:
        tx = _record_dodo_payment_tx(
            sync_db=sync_db,
            org_id=org_id,
            event=event,
            status_val="succeeded",
            amount_val=event.amount if event.amount is not None else authoritative_amount,
            plan_val=plan,
            interval_val=interval,
            event_id=webhook_id,
            event_ts=event_ts,
        )
        if pending_notifications is not None:
            _safely_process_dodo_commission(
                sync_db,
                tx=tx,
                event_id=webhook_id,
                payment_ts=event_ts,
                pending_notifications=pending_notifications,
            )

    record_audit_event_sync(
        db=sync_db,
        action="PLAN_CHANGED",
        entity_type="SUBSCRIPTION",
        organization_id=org_id,
        entity_id=str(org_sub.id),
        metadata={"new_plan": plan, "interval": interval, "source": "dodo_subscription_active", "subscription_id": sub_id},
    )
    record_audit_event_sync(
        db=sync_db,
        action="PLAN_SELECTION_COMPLETED",
        entity_type="ONBOARDING",
        organization_id=org_id,
        entity_id=str(org_id),
        metadata={"plan": plan, "source": "dodo_webhook"},
    )
    _sync_monitoring_restore_if_eligible(sync_db, org_id, plan, event_ts)
    if pending_billing_emails is not None:
        act_spec = build_subscription_activated_spec(
            organization_id=org_id,
            provider="dodo",
            plan=plan,
            interval=interval,
            currency="usd",
            subscription_ref=sub_id,
            activated_at=event_ts,
            current_period_end=org_sub.current_period_end,
        )
        if act_spec is not None:
            pending_billing_emails.append(act_spec)
        if event.provider_payment_id:
            pay_spec = build_payment_success_spec(
                organization_id=org_id,
                provider="dodo",
                plan=plan,
                amount_minor=event.amount if event.amount is not None else authoritative_amount,
                currency="usd",
                payment_id=event.provider_payment_id,
                paid_at=event_ts,
                billing_interval=interval,
                invoice_url=event.invoice_url,
            )
            if pay_spec is not None:
                pending_billing_emails.append(pay_spec)
    _log_billing_metric("subscription_activated", provider="dodo", organization_id=str(org_id), plan=plan, interval=interval)
    return org_id


def _handle_dodo_renewal_or_payment(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
    pending_notifications: Optional[List[CommissionProcessResult]] = None,
    pending_billing_emails: Optional[List[BillingNotificationSpec]] = None,
) -> Tuple[Optional[uuid.UUID], str]:
    sub_id = event.provider_subscription_id
    sub: Optional[Subscription] = None
    if sub_id:
        sub = sync_db.execute(
            select(Subscription).where(Subscription.provider_subscription_id == sub_id).limit(1)
        ).scalar_one_or_none()

    if sub and sub.provider != "dodo":
        raise DodoWebhookCorrelationError("PROVIDER_MISMATCH_ON_SUBSCRIPTION")

    if sub and event.organization_id and event.organization_id != sub.organization_id:
        raise DodoWebhookCorrelationError("FORGED_ORG_METADATA")

    checkout_audit = _find_checkout_audit_for_dodo(sync_db, event) if not sub else None

    if not sub:
        # Uncorrelated standalone payment.succeeded / subscription.renewed without an existing Dodo sub
        if event.event_type == "subscription_renewed":
            raise DodoWebhookCorrelationError("UNKNOWN_SUBSCRIPTION_FOR_RENEWAL")
        if not checkout_audit:
            raise DodoWebhookCorrelationError("MISSING_CHECKOUT_RECORD_FOR_PAYMENT")

        if event.organization_id and checkout_audit.organization_id != event.organization_id:
            raise DodoWebhookCorrelationError("FORGED_CHECKOUT_ORG")
        org_id = checkout_audit.organization_id
        _verify_checkout_reference_not_reused(sync_db, checkout_audit.entity_id, sub_id)

        plan, interval, authoritative_amount = _validate_dodo_currency_product_and_amount(
            event, checkout_audit, None, require_product=False
        )
        # Record payment ledger accurately ONLY; do not prematurely activate an unrelated subscription
        tx = _record_dodo_payment_tx(
            sync_db=sync_db,
            org_id=org_id,
            event=event,
            status_val="succeeded",
            amount_val=event.amount if event.amount is not None else authoritative_amount,
            plan_val=plan,
            interval_val=interval,
            event_id=webhook_id,
            event_ts=event_ts,
        )
        if pending_notifications is not None:
            _safely_process_dodo_commission(
                sync_db,
                tx=tx,
                event_id=webhook_id,
                payment_ts=event_ts,
                pending_notifications=pending_notifications,
            )
        if pending_billing_emails is not None and tx is not None:
            pay_spec = build_payment_success_spec(
                organization_id=org_id,
                provider="dodo",
                plan=plan,
                amount_minor=tx.amount,
                currency="usd",
                payment_id=event.provider_payment_id,
                paid_at=event_ts,
                billing_interval=interval,
                invoice_url=event.invoice_url,
            )
            if pay_spec is not None:
                pending_billing_emails.append(pay_spec)
        _log_billing_metric("payment_succeeded", provider="dodo", organization_id=str(org_id))
        return org_id, "processed"

    # Existing Dodo subscription matched
    stale, _ = _is_stale_out_of_order(sub, event, event_ts)
    if stale:
        return sub.organization_id, "ignored_stale"

    plan, interval, authoritative_amount = _validate_dodo_currency_product_and_amount(
        event, None, sub, require_product=False
    )

    if event.event_type == "subscription_renewed":
        sub.status = "active"
        sub.plan = plan
        sub.billing_interval = interval
        sub.currency = "usd"
        sub.amount_cents = authoritative_amount
        sub.cancel_at_period_end = event.cancel_at_period_end
        if event.current_period_start:
            sub.current_period_start = event.current_period_start
        if event.current_period_end:
            sub.current_period_end = event.current_period_end
        sub.last_webhook_event_at = event_ts
        if event.provider_payment_id:
            sub.last_payment_succeeded_at = event_ts

        if event.provider_payment_id:
            tx = _record_dodo_payment_tx(
                sync_db=sync_db,
                org_id=sub.organization_id,
                event=event,
                status_val="succeeded",
                amount_val=event.amount if event.amount is not None else authoritative_amount,
                plan_val=plan,
                interval_val=interval,
                event_id=webhook_id,
                event_ts=event_ts,
            )
            if pending_notifications is not None:
                _safely_process_dodo_commission(
                    sync_db,
                    tx=tx,
                    event_id=webhook_id,
                    payment_ts=event_ts,
                    pending_notifications=pending_notifications,
                )
            has_authoritative_receipt_details = (
                event.tax_amount is not None
                or bool(event.invoice_url)
                or (
                    event.gross_amount is not None
                    and event.net_amount is not None
                    and event.gross_amount != event.net_amount
                )
            )
            if pending_billing_emails is not None and tx is not None and has_authoritative_receipt_details:
                ren_pay_spec = build_payment_success_spec(
                    organization_id=sub.organization_id,
                    provider="dodo",
                    plan=plan,
                    amount_minor=tx.amount,
                    currency="usd",
                    payment_id=event.provider_payment_id,
                    paid_at=event_ts,
                    billing_interval=interval,
                    invoice_url=event.invoice_url,
                )
                if ren_pay_spec is not None:
                    pending_billing_emails.append(ren_pay_spec)

        record_audit_event_sync(
            db=sync_db,
            action="SUBSCRIPTION_RENEWED",
            entity_type="SUBSCRIPTION",
            organization_id=sub.organization_id,
            entity_id=str(sub.id),
            metadata={"plan": plan, "interval": interval, "subscription_id": sub.provider_subscription_id},
        )
        _sync_monitoring_restore_if_eligible(sync_db, sub.organization_id, sub.plan, event_ts)
        _log_billing_metric("subscription_renewed", provider="dodo", organization_id=str(sub.organization_id), plan=plan)
        return sub.organization_id, "processed"

    # payment.succeeded tied to existing Dodo subscription
    tx = _record_dodo_payment_tx(
        sync_db=sync_db,
        org_id=sub.organization_id,
        event=event,
        status_val="succeeded",
        amount_val=event.amount if event.amount is not None else authoritative_amount,
        plan_val=sub.plan,
        interval_val=sub.billing_interval,
        event_id=webhook_id,
        event_ts=event_ts,
    )
    if pending_notifications is not None:
        _safely_process_dodo_commission(
            sync_db,
            tx=tx,
            event_id=webhook_id,
            payment_ts=event_ts,
            pending_notifications=pending_notifications,
        )
    if pending_billing_emails is not None and tx is not None and event.provider_payment_id:
        sub_pay_spec = build_payment_success_spec(
            organization_id=sub.organization_id,
            provider="dodo",
            plan=sub.plan,
            amount_minor=tx.amount,
            currency="usd",
            payment_id=event.provider_payment_id,
            paid_at=event_ts,
            billing_interval=sub.billing_interval,
            invoice_url=event.invoice_url,
        )
        if sub_pay_spec is not None:
            pending_billing_emails.append(sub_pay_spec)
    sub.last_webhook_event_at = event_ts
    sub.last_payment_succeeded_at = event_ts
    if sub.status in ("past_due", "on_hold") and sub.plan != "free":
        sub.status = "active"
        _sync_monitoring_restore_if_eligible(sync_db, sub.organization_id, sub.plan, event_ts)
    _log_billing_metric("payment_succeeded", provider="dodo", organization_id=str(sub.organization_id))
    return sub.organization_id, "processed"


def _handle_dodo_failure_or_termination(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
    pending_billing_emails: Optional[List[BillingNotificationSpec]] = None,
) -> Tuple[Optional[uuid.UUID], str]:
    sub_id = event.provider_subscription_id
    sub: Optional[Subscription] = None
    if sub_id:
        sub = sync_db.execute(
            select(Subscription).where(Subscription.provider_subscription_id == sub_id).limit(1)
        ).scalar_one_or_none()

    if sub and sub.provider != "dodo":
        raise DodoWebhookCorrelationError("PROVIDER_MISMATCH_ON_SUBSCRIPTION")
    if sub and event.organization_id and event.organization_id != sub.organization_id:
        raise DodoWebhookCorrelationError("FORGED_ORG_METADATA")

    # Failed payment during switch checkout before new sub replaced old active sub,
    # OR asynchronous cancellation/update webhooks for an already-superseded Dodo subscription:
    if not sub:
        superseded, superseded_org_id = _is_superseded_dodo_subscription(sync_db, sub_id, event.organization_id)
        if superseded:
            _log_billing_metric(
                "webhook_superseded_subscription_ignored",
                provider="dodo",
                event_type=event.event_type,
                organization_id=str(superseded_org_id) if superseded_org_id else None,
            )
            return superseded_org_id, "ignored_superseded"

        checkout_audit = _find_checkout_audit_for_dodo(sync_db, event)
        org_id = checkout_audit.organization_id if checkout_audit else event.organization_id
        if not org_id:
            raise DodoWebhookCorrelationError("UNKNOWN_SUBSCRIPTION_FOR_FAILURE")
        if event.event_type == "payment_failed" and event.provider_payment_id:
            _record_dodo_payment_tx(
                sync_db=sync_db,
                org_id=org_id,
                event=event,
                status_val="failed",
                amount_val=event.amount or 0,
                plan_val=event.plan,
                interval_val=event.interval,
                event_id=webhook_id,
            )
        record_audit_event_sync(
            db=sync_db,
            action="DODO_CHECKOUT_OR_SUBSCRIPTION_FAILED",
            entity_type="PAYMENT",
            organization_id=org_id,
            entity_id=event.provider_payment_id or sub_id or str(org_id),
            metadata={"event_type": event.event_type, "error_code": event.error_code},
        )
        if pending_billing_emails is not None and event.event_type not in ("subscription_cancelled", "subscription_expired"):
            existing_org_sub = sync_db.execute(
                select(Subscription).where(Subscription.organization_id == org_id).limit(1)
            ).scalar_one_or_none()
            fail_spec = build_payment_failed_spec(
                organization_id=org_id,
                provider="dodo",
                plan=event.plan or (existing_org_sub.plan if existing_org_sub else "basic"),
                failure_ref=(f"pay:{event.provider_payment_id}" if event.provider_payment_id else f"evt:{webhook_id}"),
                failed_at=event_ts,
                subscription_status=(existing_org_sub.status if existing_org_sub else "past_due"),
                amount_minor=event.amount,
                currency="usd",
            )
            if fail_spec is not None:
                pending_billing_emails.append(fail_spec)
        _log_billing_metric("payment_failed_unactivated_preserved", provider="dodo", organization_id=str(org_id))
        return org_id, "processed"

    stale, _ = _is_stale_out_of_order(sub, event, event_ts)
    if stale:
        return sub.organization_id, "ignored_stale"

    org_id = sub.organization_id
    sub.last_webhook_event_at = event_ts

    if event.event_type in ("payment_failed", "subscription_on_hold", "subscription_past_due"):
        sub.status = "on_hold" if event.event_type == "subscription_on_hold" else "past_due"
        pause_organization_monitoring_for_lapse_sync(sync_db, org_id, new_plan="free", now=event_ts)
        if event.provider_payment_id:
            _record_dodo_payment_tx(
                sync_db=sync_db,
                org_id=org_id,
                event=event,
                status_val="failed",
                amount_val=event.amount or (sub.amount_cents or 0),
                plan_val=sub.plan,
                interval_val=sub.billing_interval,
                event_id=webhook_id,
            )
        record_audit_event_sync(
            db=sync_db,
            action="INVOICE_PAYMENT_FAILED" if event.event_type == "payment_failed" else "SUBSCRIPTION_RESTRICTED",
            entity_type="SUBSCRIPTION",
            organization_id=org_id,
            entity_id=str(sub.id),
            metadata={"provider": "dodo", "event_type": event.event_type, "status": sub.status},
        )
        if pending_billing_emails is not None:
            fail_spec = build_payment_failed_spec(
                organization_id=org_id,
                provider="dodo",
                plan=sub.plan,
                failure_ref=(f"pay:{event.provider_payment_id}" if event.provider_payment_id else f"sub:{sub_id or sub.id}:evt:{webhook_id}"),
                failed_at=event_ts,
                subscription_status=sub.status,
                amount_minor=event.amount or sub.amount_cents,
                currency="usd",
            )
            if fail_spec is not None:
                pending_billing_emails.append(fail_spec)
        _log_billing_metric("payment_failure_restricted", provider="dodo", organization_id=str(org_id), status=sub.status)
        return org_id, "processed"

    if event.event_type == "subscription_failed":
        failed_plan = sub.plan if sub.plan != "free" else (event.plan or "basic")
        sub.status = "incomplete_expired"
        sub.plan = "free"
        pause_organization_monitoring_for_lapse_sync(sync_db, org_id, new_plan="free", now=event_ts)
        record_audit_event_sync(
            db=sync_db,
            action="SUBSCRIPTION_FAILED",
            entity_type="SUBSCRIPTION",
            organization_id=org_id,
            entity_id=str(sub.id),
            metadata={"provider": "dodo"},
        )
        if pending_billing_emails is not None:
            fail_spec = build_payment_failed_spec(
                organization_id=org_id,
                provider="dodo",
                plan=failed_plan,
                failure_ref=f"sub:{sub_id or sub.id}:evt:{webhook_id}",
                failed_at=event_ts,
                subscription_status=sub.status,
                amount_minor=event.amount or sub.amount_cents,
                currency="usd",
            )
            if fail_spec is not None:
                pending_billing_emails.append(fail_spec)
        return org_id, "processed"

    # Cancellation / Expiration
    old_plan = sub.plan
    is_expired = event.event_type == "subscription_expired"
    sub.status = "expired" if is_expired else "canceled"
    sub.plan = "free"
    sub.cancel_at_period_end = False
    pause_organization_monitoring_for_lapse_sync(sync_db, org_id, new_plan="free", now=event_ts)
    record_audit_event_sync(
        db=sync_db,
        action="SUBSCRIPTION_EXPIRED" if is_expired else "SUBSCRIPTION_DELETED",
        entity_type="SUBSCRIPTION",
        organization_id=org_id,
        entity_id=str(sub.id),
        metadata={"old_plan": old_plan, "new_plan": "free", "provider": "dodo", "status": sub.status},
    )
    if pending_billing_emails is not None and old_plan != "free":
        cancel_spec = build_subscription_canceled_spec(
            organization_id=org_id,
            provider="dodo",
            plan=old_plan,
            subscription_ref=sub.provider_subscription_id or str(sub.id),
            cancellation_mode="expired" if is_expired else "immediate",
            confirmation_at=event_ts,
            access_end_at=event_ts,
        )
        if cancel_spec is not None:
            pending_billing_emails.append(cancel_spec)
    _log_billing_metric("subscription_terminated", provider="dodo", organization_id=str(org_id), status=sub.status)
    return org_id, "processed"


def _handle_dodo_refund(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    pending_notifications: Optional[List[CommissionProcessResult]] = None,
    pending_billing_emails: Optional[List[BillingNotificationSpec]] = None,
) -> uuid.UUID:
    if not event.provider_payment_id or not event.refund_id:
        raise DodoWebhookCorrelationError("MISSING_REFUND_IDENTIFIERS")

    tx = sync_db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.provider_payment_id == event.provider_payment_id
        ).limit(1)
    ).scalar_one_or_none()

    if not tx:
        raise DodoWebhookCorrelationError("UNKNOWN_PAYMENT_FOR_REFUND")

    if tx.provider != "dodo":
        raise DodoWebhookCorrelationError("REFUND_PROVIDER_MISMATCH")

    if event.organization_id and event.organization_id != tx.organization_id:
        raise DodoWebhookCorrelationError("FORGED_ORG_METADATA")

    meta = dict(tx.metadata_json or {})
    recorded_refund_ids = meta.get("refund_ids") if isinstance(meta.get("refund_ids"), list) else []
    if tx.refund_id == event.refund_id or event.refund_id in recorded_refund_ids:
        return tx.organization_id

    refund_amt = event.refund_amount if event.refund_amount is not None else tx.amount
    if refund_amt <= 0 or (tx.refund_amount or 0) + refund_amt > tx.amount:
        raise DodoWebhookCorrelationError("INVALID_REFUND_AMOUNT")

    tx.refund_id = event.refund_id
    tx.refund_amount = (tx.refund_amount or 0) + refund_amt
    tx.status = "refunded"

    meta["is_partial_refund"] = bool(event.is_partial_refund or (tx.refund_amount < tx.amount))
    meta["refund_event_id"] = webhook_id
    meta["refund_ids"] = [*recorded_refund_ids, event.refund_id][-50:]
    tx.metadata_json = meta

    try:
        with sync_db.begin_nested():
            rev_res = process_refund_for_commission(
                sync_db,
                payment_tx_id=tx.id,
                refund_id=event.refund_id,
                incremental_refund_minor=refund_amt,
                provider_event_id=webhook_id,
                reason="Dodo payment refund processed",
            )
        if pending_notifications is not None:
            pending_notifications.append(rev_res)
    except Exception as exc:
        logger.warning(
            "commission_metric=dodo_refund_commission_hook_failed tx_id=%s refund_id=%s error_type=%s",
            tx.id,
            event.refund_id,
            type(exc).__name__,
        )

    record_audit_event_sync(
        db=sync_db,
        action="PAYMENT_REFUNDED",
        entity_type="PAYMENT",
        organization_id=tx.organization_id,
        entity_id=tx.provider_payment_id,
        metadata={
            "provider": "dodo",
            "refund_id": event.refund_id,
            "refund_amount": tx.refund_amount,
            "currency": tx.currency,
            "partial": meta["is_partial_refund"],
        },
    )
    if pending_billing_emails is not None:
        ref_spec = build_refund_processed_spec(
            organization_id=tx.organization_id,
            provider="dodo",
            refund_amount_minor=refund_amt,
            currency=tx.currency or "usd",
            refund_id=event.refund_id,
            payment_id=tx.provider_payment_id,
            is_partial=bool(meta["is_partial_refund"]),
            refunded_at=event.event_timestamp or datetime.now(timezone.utc),
        )
        if ref_spec is not None:
            pending_billing_emails.append(ref_spec)
    _log_billing_metric("refund_processed", provider="dodo", organization_id=str(tx.organization_id), refund_amount=tx.refund_amount)
    return tx.organization_id


def _handle_dodo_dispute(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    pending_notifications: Optional[List[CommissionProcessResult]] = None,
) -> uuid.UUID:
    if not event.provider_payment_id or not event.dispute_id:
        raise DodoWebhookCorrelationError("MISSING_DISPUTE_IDENTIFIERS")

    tx = sync_db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.provider_payment_id == event.provider_payment_id
        ).limit(1)
    ).scalar_one_or_none()
    if not tx:
        raise DodoWebhookCorrelationError("UNKNOWN_PAYMENT_FOR_DISPUTE")
    if tx.provider != "dodo":
        raise DodoWebhookCorrelationError("DISPUTE_PROVIDER_MISMATCH")

    disp_status = event.dispute_status or "open"
    commission_disp_status = "open" if disp_status == "challenged" else disp_status
    tx.dispute_id = event.dispute_id
    tx.dispute_status = disp_status
    if event.disputed_amount is not None:
        tx.disputed_amount_minor = event.disputed_amount

    try:
        with sync_db.begin_nested():
            disp_res = process_dispute_for_commission(
                sync_db,
                payment_tx_id=tx.id,
                dispute_id=event.dispute_id,
                dispute_status=commission_disp_status,
                disputed_amount_minor=event.disputed_amount,
                provider_event_id=webhook_id,
            )
        if pending_notifications is not None:
            pending_notifications.append(disp_res)
        tx.dispute_status = disp_status
    except Exception as exc:
        logger.warning(
            "commission_metric=dodo_dispute_commission_hook_failed tx_id=%s dispute_id=%s error_type=%s",
            tx.id,
            event.dispute_id,
            type(exc).__name__,
        )

    record_audit_event_sync(
        db=sync_db,
        action="PAYMENT_DISPUTE_UPDATED",
        entity_type="PAYMENT",
        organization_id=tx.organization_id,
        entity_id=tx.provider_payment_id,
        metadata={
            "provider": "dodo",
            "dispute_id": event.dispute_id,
            "dispute_status": disp_status,
            "disputed_amount": event.disputed_amount,
        },
    )
    _log_billing_metric("dispute_processed", provider="dodo", organization_id=str(tx.organization_id), status=disp_status)
    return tx.organization_id


def _is_superseded_dodo_subscription(
    sync_db: Session,
    sub_id: Optional[str],
    candidate_org_id: Optional[uuid.UUID] = None,
) -> Tuple[bool, Optional[uuid.UUID]]:
    """
    Returns (True, organization_id) when `sub_id` belongs to a previous Dodo subscription
    that was cleanly replaced/cancelled during a plan/provider switch for an organization.
    """
    if not sub_id:
        return False, candidate_org_id

    audit_stmt = select(AuditLog).where(AuditLog.action == "PREVIOUS_SUBSCRIPTION_CANCELLED")
    if candidate_org_id:
        audit_stmt = audit_stmt.where(AuditLog.organization_id == candidate_org_id)
    audit_stmt = audit_stmt.order_by(AuditLog.created_at.desc()).limit(50)
    for row in sync_db.execute(audit_stmt).scalars().all():
        meta = row.metadata_json or {}
        if meta.get("old_subscription_id") == sub_id:
            return True, row.organization_id

    prior_tx = sync_db.execute(
        select(PaymentTransaction)
        .where(
            PaymentTransaction.provider == "dodo",
            PaymentTransaction.provider_subscription_id == sub_id,
        )
        .limit(1)
    ).scalar_one_or_none()
    if prior_tx:
        org_sub = sync_db.execute(
            select(Subscription).where(Subscription.organization_id == prior_tx.organization_id).limit(1)
        ).scalar_one_or_none()
        if org_sub and org_sub.provider_subscription_id != sub_id:
            return True, prior_tx.organization_id

    return False, candidate_org_id


def _resolve_dodo_subscription_for_lifecycle(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
) -> Optional[Subscription]:
    sub_id = event.provider_subscription_id
    sub: Optional[Subscription] = None
    if sub_id:
        sub = sync_db.execute(
            select(Subscription).where(Subscription.provider_subscription_id == sub_id).limit(1)
        ).scalar_one_or_none()

    if sub and sub.provider != "dodo":
        raise DodoWebhookCorrelationError("PROVIDER_MISMATCH_ON_SUBSCRIPTION")
    if sub and event.organization_id and event.organization_id != sub.organization_id:
        raise DodoWebhookCorrelationError("FORGED_ORG_METADATA")
    return sub


def _handle_dodo_plan_changed(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
) -> Tuple[Optional[uuid.UUID], str]:
    sub = _resolve_dodo_subscription_for_lifecycle(sync_db, event)
    if not sub:
        superseded, superseded_org_id = _is_superseded_dodo_subscription(sync_db, event.provider_subscription_id, event.organization_id)
        if superseded:
            return superseded_org_id, "ignored_superseded"
        raise DodoWebhookCorrelationError("UNKNOWN_SUBSCRIPTION_FOR_PLAN_CHANGE")

    stale, _ = _is_stale_out_of_order(sub, event, event_ts)
    if stale:
        return sub.organization_id, "ignored_stale"

    if sub.status in ("canceled", "expired", "incomplete_expired"):
        return sub.organization_id, "ignored_stale"

    if event.currency and event.currency.lower() != "usd":
        raise DodoWebhookCorrelationError("CURRENCY_MISMATCH")

    if not event.product_id:
        raise DodoWebhookCorrelationError("MISSING_DODO_PRODUCT")

    mapped_product = resolve_plan_from_dodo_product_id(event.product_id)
    if not mapped_product:
        raise DodoWebhookCorrelationError("UNKNOWN_DODO_PRODUCT")

    new_plan, new_interval = mapped_product
    pricing = resolve_trusted_pricing(new_plan, new_interval, "usd")
    old_plan = sub.plan
    old_interval = sub.billing_interval

    sub.plan = new_plan
    sub.billing_interval = new_interval
    sub.amount_cents = pricing.amount_subunits
    sub.currency = "usd"
    sub.cancel_at_period_end = bool(event.cancel_at_period_end)
    if event.current_period_start:
        sub.current_period_start = event.current_period_start
    if event.current_period_end:
        sub.current_period_end = event.current_period_end
    sub.last_webhook_event_at = event_ts

    if sub.status in ("active", "trialing"):
        _sync_monitoring_restore_if_eligible(sync_db, sub.organization_id, new_plan, event_ts)

    record_audit_event_sync(
        db=sync_db,
        action="PLAN_CHANGED",
        entity_type="SUBSCRIPTION",
        organization_id=sub.organization_id,
        entity_id=str(sub.id),
        metadata={
            "provider": "dodo",
            "source": "dodo_subscription_plan_changed",
            "old_plan": old_plan,
            "old_interval": old_interval,
            "new_plan": new_plan,
            "new_interval": new_interval,
            "product_id": event.product_id,
            "webhook_id": webhook_id,
        },
    )
    _log_billing_metric(
        "subscription_plan_changed",
        provider="dodo",
        organization_id=str(sub.organization_id),
        old_plan=old_plan,
        new_plan=new_plan,
        interval=new_interval,
    )
    return sub.organization_id, "processed"


def _handle_dodo_pause_or_unpause(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
) -> Tuple[Optional[uuid.UUID], str]:
    sub = _resolve_dodo_subscription_for_lifecycle(sync_db, event)
    if not sub:
        superseded, superseded_org_id = _is_superseded_dodo_subscription(sync_db, event.provider_subscription_id, event.organization_id)
        if superseded:
            return superseded_org_id, "ignored_superseded"
        raise DodoWebhookCorrelationError("UNKNOWN_SUBSCRIPTION_FOR_LIFECYCLE")

    stale, _ = _is_stale_out_of_order(sub, event, event_ts)
    if stale:
        return sub.organization_id, "ignored_stale"

    if sub.status in ("canceled", "expired", "incomplete_expired"):
        return sub.organization_id, "ignored_terminated"

    sub.last_webhook_event_at = event_ts

    if event.event_type == "subscription_paused":
        sub.status = "paused"
        pause_organization_monitoring_for_lapse_sync(sync_db, sub.organization_id, new_plan="free", now=event_ts)
        record_audit_event_sync(
            db=sync_db,
            action="SUBSCRIPTION_PAUSED",
            entity_type="SUBSCRIPTION",
            organization_id=sub.organization_id,
            entity_id=str(sub.id),
            metadata={"provider": "dodo", "plan": sub.plan, "webhook_id": webhook_id},
        )
        _log_billing_metric("subscription_paused", provider="dodo", organization_id=str(sub.organization_id))
        return sub.organization_id, "processed"

    # subscription_unpaused: preserve existing plan & dates unless explicitly supplied by provider
    if sub.plan == "free":
        return sub.organization_id, "ignored_terminated"

    sub.status = "active"
    sub.cancel_at_period_end = bool(event.cancel_at_period_end)
    if event.current_period_start:
        sub.current_period_start = event.current_period_start
    if event.current_period_end:
        sub.current_period_end = event.current_period_end

    _sync_monitoring_restore_if_eligible(sync_db, sub.organization_id, sub.plan, event_ts)
    record_audit_event_sync(
        db=sync_db,
        action="SUBSCRIPTION_UNPAUSED",
        entity_type="SUBSCRIPTION",
        organization_id=sub.organization_id,
        entity_id=str(sub.id),
        metadata={"provider": "dodo", "plan": sub.plan, "webhook_id": webhook_id},
    )
    _log_billing_metric("subscription_unpaused", provider="dodo", organization_id=str(sub.organization_id), plan=sub.plan)
    return sub.organization_id, "processed"


def _handle_dodo_subscription_updated(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
    pending_billing_emails: Optional[List[BillingNotificationSpec]] = None,
) -> Tuple[Optional[uuid.UUID], str]:
    sub = _resolve_dodo_subscription_for_lifecycle(sync_db, event)
    if not sub:
        superseded, superseded_org_id = _is_superseded_dodo_subscription(sync_db, event.provider_subscription_id, event.organization_id)
        if superseded:
            _log_billing_metric("webhook_superseded_subscription_ignored", provider="dodo", event_type=event.event_type, organization_id=str(superseded_org_id) if superseded_org_id else None)
            return superseded_org_id, "ignored_superseded"
        raise DodoWebhookCorrelationError("UNKNOWN_SUBSCRIPTION_FOR_UPDATE")

    stale, _ = _is_stale_out_of_order(sub, event, event_ts)
    if stale:
        return sub.organization_id, "ignored_stale"

    if sub.status in ("canceled", "expired", "incomplete_expired"):
        return sub.organization_id, "ignored_stale"

    was_cancel_scheduled = bool(sub.cancel_at_period_end)
    if event.product_id:
        mapped_product = resolve_plan_from_dodo_product_id(event.product_id)
        if not mapped_product:
            raise DodoWebhookCorrelationError("UNKNOWN_DODO_PRODUCT")
        new_plan, new_interval = mapped_product
        pricing = resolve_trusted_pricing(new_plan, new_interval, "usd")
        sub.plan = new_plan
        sub.billing_interval = new_interval
        sub.amount_cents = pricing.amount_subunits
        if sub.status in ("active", "trialing"):
            _sync_monitoring_restore_if_eligible(sync_db, sub.organization_id, new_plan, event_ts)

    sub.cancel_at_period_end = bool(event.cancel_at_period_end)
    if event.current_period_start:
        sub.current_period_start = event.current_period_start
    if event.current_period_end:
        sub.current_period_end = event.current_period_end
    sub.last_webhook_event_at = event_ts

    if (
        pending_billing_emails is not None
        and not was_cancel_scheduled
        and sub.cancel_at_period_end
        and sub.plan != "free"
    ):
        sched_spec = build_subscription_canceled_spec(
            organization_id=sub.organization_id,
            provider="dodo",
            plan=sub.plan,
            subscription_ref=sub.provider_subscription_id or str(sub.id),
            cancellation_mode="scheduled_period_end",
            confirmation_at=event_ts,
            access_end_at=sub.current_period_end,
        )
        if sched_spec is not None:
            pending_billing_emails.append(sched_spec)

    record_audit_event_sync(
        db=sync_db,
        action="SUBSCRIPTION_UPDATED",
        entity_type="SUBSCRIPTION",
        organization_id=sub.organization_id,
        entity_id=str(sub.id),
        metadata={
            "provider": "dodo",
            "cancel_at_period_end": sub.cancel_at_period_end,
            "product_id": event.product_id,
            "provider_status": event.metadata.get("provider_status"),
            "webhook_id": webhook_id,
        },
    )
    return sub.organization_id, "processed"


def _handle_dodo_informational_audit(
    sync_db: Session,
    event: NormalizedSubscriptionEvent,
    webhook_id: str,
    event_ts: datetime,
) -> Optional[uuid.UUID]:
    sub = _resolve_dodo_subscription_for_lifecycle(sync_db, event)
    org_id = sub.organization_id if sub else event.organization_id

    if not org_id and event.provider_payment_id:
        tx = sync_db.execute(
            select(PaymentTransaction).where(
                PaymentTransaction.provider_payment_id == event.provider_payment_id
            ).limit(1)
        ).scalar_one_or_none()
        if tx:
            if tx.provider != "dodo":
                raise DodoWebhookCorrelationError("PROVIDER_MISMATCH_ON_PAYMENT")
            org_id = tx.organization_id

    if not org_id and event.provider_customer_id:
        cust_sub = sync_db.execute(
            select(Subscription).where(
                Subscription.provider == "dodo",
                Subscription.provider_customer_id == event.provider_customer_id,
            ).limit(1)
        ).scalar_one_or_none()
        if cust_sub:
            org_id = cust_sub.organization_id

    if not org_id:
        checkout_audit = _find_checkout_audit_for_dodo(sync_db, event)
        if checkout_audit:
            org_id = checkout_audit.organization_id

    action_map = {
        "subscription_payment_method_updated": "PAYMENT_METHOD_UPDATED",
        "dunning_started": "DUNNING_STARTED",
        "dunning_recovered": "DUNNING_RECOVERED",
        "payment_processing": "PAYMENT_PROCESSING_OBSERVED",
        "payment_cancelled": "PAYMENT_CANCELLED_OBSERVED",
        "refund_failed": "PAYMENT_REFUND_FAILED",
    }

    entity_type = "PAYMENT" if event.event_type in ("payment_processing", "payment_cancelled", "refund_failed") else "SUBSCRIPTION"
    entity_id = (
        event.provider_payment_id
        or event.refund_id
        or event.provider_subscription_id
        or (str(sub.id) if sub else None)
        or (str(org_id) if org_id else webhook_id)
    )

    record_audit_event_sync(
        db=sync_db,
        action=action_map.get(event.event_type, "DODO_LIFECYCLE_EVENT"),
        entity_type=entity_type,
        organization_id=org_id,
        entity_id=str(entity_id),
        metadata={
            "provider": "dodo",
            "raw_event_type": event.raw_event_type,
            "payment_id": event.provider_payment_id,
            "refund_id": event.refund_id,
            "subscription_id": event.provider_subscription_id,
            "trigger_state": event.metadata.get("trigger_state"),
            "provider_status": event.metadata.get("provider_status"),
            "reason": event.metadata.get("reason"),
            "webhook_id": webhook_id,
            "event_ts": event_ts.isoformat(),
        },
    )
    _log_billing_metric(
        "dodo_informational_audit",
        provider="dodo",
        event_type=event.event_type,
        organization_id=str(org_id) if org_id else None,
    )
    return org_id
