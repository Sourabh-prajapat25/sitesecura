"""
SiteSecura - Agency Partner Commission Calculation, Attribution & Ledger Service (Phase 1F)

Responsibilities:
- Deterministic integer minor-unit / Decimal basis-point commission math (`5000` bps first, `2000` bps recurring)
- Tax-excluded eligible revenue resolution & strict currency isolation (`inr`, `usd`, etc.)
- Transaction-safe first-payment vs recurring identification under attribution row lock
- Idempotent ledger insertion (`uq_apcl_first_payment_attr`, `uq_apcl_payment_tx_earn`)
- Proportional & full refund reversals + confirmed chargeback reversals (`uq_apcl_reversal_ref`)
- Open dispute hold flagging and non-forfeiture partner suspension policy preservation
- Append-only admin adjustments & post-commit partner email notifications
- Scoped async query helpers for Partner Workspace & Admin Commission views
"""
from __future__ import annotations

import logging
import math
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, asc, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_sync_db
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, Subscription
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerReferral,
    PARTNER_COMMISSION_ENTRY_TYPES,
    PARTNER_COMMISSION_STATUSES,
)
from app.models.user import Organization, User
from app.services.audit_service import record_audit_event, record_audit_event_sync
from app.services.email_dispatch_service import EmailDispatchService

logger = logging.getLogger(__name__)

FIRST_PAYMENT_RATE_BPS = 5000  # 50.00%
RECURRING_PAYMENT_RATE_BPS = 2000  # 20.00%

CURRENCY_MINOR_EXPONENTS: Dict[str, int] = {
    "inr": 2,
    "usd": 2,
    "eur": 2,
    "gbp": 2,
    "jpy": 0,
    "kwd": 3,
}
CURRENCY_SYMBOLS: Dict[str, str] = {
    "inr": "₹",
    "usd": "$",
    "eur": "€",
    "gbp": "£",
    "jpy": "¥",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_currency_exponent(currency: Optional[str]) -> int:
    code = (currency or "usd").strip().lower()
    return CURRENCY_MINOR_EXPONENTS.get(code, 2)


def format_minor_currency(amount_minor: int, currency: Optional[str]) -> str:
    """Formats signed integer minor units deterministically without floating point math."""
    code = (currency or "usd").strip().lower()
    exp = get_currency_exponent(code)
    symbol = CURRENCY_SYMBOLS.get(code, f"{code.upper()} ")
    sign = "-" if amount_minor < 0 else ""
    abs_val = abs(int(amount_minor))
    if exp == 0:
        return f"{sign}{symbol}{abs_val:,}"
    scale = 10 ** exp
    major = abs_val // scale
    frac = abs_val % scale
    return f"{sign}{symbol}{major:,}.{frac:0{exp}d}"


def calculate_commission_minor(eligible_amount_minor: int, rate_bps: int) -> int:
    """
    Calculates commission in integer minor units using Decimal arithmetic and ROUND_HALF_UP.
    Example:
      - 101 minor units * 5000 bps -> 50.5 -> 51 minor units
      - 101 minor units * 2000 bps -> 20.2 -> 20 minor units
      - 999 minor units * 5000 bps -> 499.5 -> 500 minor units
      - 999 minor units * 2000 bps -> 199.8 -> 200 minor units
    """
    if eligible_amount_minor <= 0 or rate_bps <= 0:
        return 0
    raw = (Decimal(int(eligible_amount_minor)) * Decimal(int(rate_bps))) / Decimal(10000)
    return int(raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def resolve_tx_financial_breakdown(tx: PaymentTransaction) -> Tuple[int, int, int, int]:
    """
    Returns `(gross_amount_minor, tax_amount_minor, discount_amount_minor, eligible_net_amount_minor)`.
    Excludes applicable statutory taxes (`tax_amount_minor`) cleanly without deducting gateway processing fees.
    """
    meta = tx.metadata_json if isinstance(tx.metadata_json, dict) else {}

    gross = tx.gross_amount_minor
    if gross is None:
        raw_meta_gross = meta.get("gross_amount_minor")
        gross = int(raw_meta_gross) if isinstance(raw_meta_gross, int) else int(tx.amount or 0)

    tax = tx.tax_amount_minor
    if tax is None:
        raw_meta_tax = meta.get("tax_amount_minor")
        if raw_meta_tax is None:
            raw_meta_tax = meta.get("customer_tax_amount_minor")
        tax = int(raw_meta_tax) if isinstance(raw_meta_tax, int) and raw_meta_tax >= 0 else 0

    discount = tx.discount_amount_minor
    if discount is None:
        raw_meta_disc = meta.get("discount_amount_minor")
        discount = int(raw_meta_disc) if isinstance(raw_meta_disc, int) and raw_meta_disc >= 0 else 0

    if tx.net_amount_minor is not None:
        net = int(tx.net_amount_minor)
    else:
        raw_meta_net = meta.get("net_amount_minor")
        if isinstance(raw_meta_net, int):
            net = raw_meta_net
        else:
            net = max(0, int(gross) - int(tax) - int(discount))

    return int(gross), int(tax), int(discount), int(net)


def _generate_unique_commission_reference(sync_db: Session, now: datetime) -> str:
    year = now.strftime("%Y")
    for _ in range(10):
        candidate = f"COMM-{year}-{secrets.token_hex(4).upper()}"
        exists = sync_db.execute(
            select(AgencyPartnerCommissionLedger.id).where(
                AgencyPartnerCommissionLedger.entry_reference == candidate
            )
        ).scalar_one_or_none()
        if exists is None:
            return candidate
    return f"COMM-{year}-{uuid.uuid4().hex[:8].upper()}"


@dataclass
class CommissionProcessResult:
    created: bool
    outcome: str
    entry: Optional[AgencyPartnerCommissionLedger] = None
    notify_template_id: Optional[str] = None
    notify_payload: Optional[Dict[str, Any]] = None


def dispatch_commission_notification_after_commit(
    *,
    template_id: str,
    partner_email: str,
    event_key: str,
    template_context: Dict[str, Any],
    partner_user_id: Optional[uuid.UUID] = None,
    organization_id: Optional[uuid.UUID] = None,
    sync_db: Optional[Session] = None,
) -> Optional[str]:
    """Dispatches non-blocking partner commission email strictly after ledger commit."""
    if not partner_email or not template_id:
        return None
    owns_session = sync_db is None
    db_sess = sync_db if sync_db is not None else get_sync_db()
    try:
        res = EmailDispatchService.dispatch_email(
            db_sess,
            recipient_email=partner_email.strip().lower(),
            subject="SiteSecura Partner Commission Update",
            text_content=f"Partner commission update: {template_context.get('entry_reference', '')}",
            category="support",
            scope=template_id,
            event_key=event_key,
            template_id=template_id,
            template_context=template_context,
            user_id=partner_user_id,
            organization_id=organization_id,
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(db_sess, res.delivery_id):
                enqueued = True
        return "queued" if enqueued else "deferred"
    except Exception as exc:
        logger.warning(
            "commission_metric=email_dispatch_failed template=%s ref=%s error_type=%s",
            template_id,
            template_context.get("entry_reference"),
            type(exc).__name__,
        )
        return "deferred"
    finally:
        if owns_session:
            db_sess.close()


def dispatch_commission_notifications_batch(
    results: List[CommissionProcessResult],
    *,
    sync_db: Optional[Session] = None,
) -> None:
    """Dispatches collected post-commit commission email notifications safely."""
    for res in results:
        if res and res.created and res.notify_template_id and res.notify_payload:
            dispatch_commission_notification_after_commit(
                template_id=res.notify_template_id,
                partner_email=res.notify_payload["partner_email"],
                event_key=res.notify_payload["event_key"],
                template_context=res.notify_payload["template_context"],
                partner_user_id=res.notify_payload.get("partner_user_id"),
                organization_id=res.notify_payload.get("organization_id"),
                sync_db=sync_db,
            )


def _load_partner_notify_info(
    sync_db: Session,
    partner: AgencyPartner,
) -> Tuple[str, str, Optional[uuid.UUID]]:
    app_row = sync_db.execute(
        select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
    ).scalar_one_or_none()
    user_row = (
        sync_db.execute(select(User).where(User.id == partner.user_id)).scalar_one_or_none()
        if partner.user_id
        else None
    )
    email = (user_row.email if user_row else (app_row.business_email if app_row else "")) or ""
    name = (app_row.full_name if app_row else (user_row.name if user_row else "Partner")) or "Partner"
    return email.strip().lower(), name, partner.user_id


def _is_tx_eligible_for_commission(
    tx: PaymentTransaction,
    sub: Optional[Subscription],
    *,
    allow_refunded_for_reconciliation: bool = False,
) -> Tuple[bool, str]:
    """Validates payment eligibility rules strictly server-side before attribution checks."""
    allowed_statuses = ("succeeded", "refunded") if allow_refunded_for_reconciliation else ("succeeded",)
    if tx.status not in allowed_statuses:
        return False, f"payment_status_{tx.status}"

    # Free plans and zero/negative amounts never earn commission
    tx_plan = (tx.plan or (sub.plan if sub else None) or "").strip().lower()
    if tx_plan in ("free", ""):
        return False, "free_or_missing_plan"

    # Legacy Stripe: do not earn commissions if integration is disabled
    if (tx.provider or "").lower() == "stripe" and not settings.ENABLE_STRIPE:
        return False, "stripe_integration_disabled"

    meta = tx.metadata_json if isinstance(tx.metadata_json, dict) else {}
    charge_type = str(meta.get("charge_type") or "").strip().lower()
    if charge_type in ("one_time", "setup_fee", "addon_one_time", "non_subscription"):
        return False, f"ineligible_charge_type_{charge_type}"
    if meta.get("is_one_time") is True or meta.get("is_setup_fee") is True:
        return False, "one_time_charge_excluded"
    if str(meta.get("invoice_status") or "").strip().lower() in ("unpaid", "open", "draft", "void"):
        return False, "unpaid_invoice_excluded"
    if meta.get("is_mock") is True and settings.ENVIRONMENT.strip().lower() in ("production", "prod"):
        return False, "mock_tx_in_production"

    # Disqualifying chargeback / full refund (reconciliation skips these so it records original + linked reversal ledger pair)
    if not allow_refunded_for_reconciliation and (tx.dispute_status or "").lower() == "lost":
        return False, "dispute_lost"

    gross, tax, _, net = resolve_tx_financial_breakdown(tx)
    if gross <= 0 or net <= 0:
        return False, "non_positive_eligible_amount"

    if not allow_refunded_for_reconciliation and tx.refund_amount and tx.refund_amount >= gross:
        return False, "fully_refunded_payment"

    curr = (tx.currency or "").strip().lower()
    if not curr or len(curr) > 10:
        return False, "invalid_currency"

    # Must be linked to a subscription payment (not non-subscription checkout)
    if not tx.provider_subscription_id and not (sub and sub.plan not in (None, "free")):
        return False, "missing_subscription_context"

    return True, "eligible"


def process_payment_transaction_for_commission(
    sync_db: Session,
    *,
    payment_tx_id: uuid.UUID,
    provider_event_id: Optional[str] = None,
    payment_timestamp: Optional[datetime] = None,
    actor_user_id: Optional[uuid.UUID] = None,
    allow_refunded_for_reconciliation: bool = False,
) -> CommissionProcessResult:
    """
    Evaluates a persisted `PaymentTransaction`, locks any approved `AgencyPartnerAttribution`,
    identifies `first_payment` (5000 bps) vs `recurring_payment` (2000 bps), and inserts
    an immutable `AgencyPartnerCommissionLedger` entry idempotently inside a savepoint.

    Does NOT commit the outer transaction (so webhook callers keep PaymentTransaction atomic);
    returns `notify_template_id` and `notify_payload` for post-commit dispatch.
    """
    tx = sync_db.execute(
        select(PaymentTransaction).where(PaymentTransaction.id == payment_tx_id).limit(1)
    ).scalar_one_or_none()
    if tx is None:
        return CommissionProcessResult(created=False, outcome="payment_transaction_not_found")

    # Idempotency check if this PaymentTransaction already has an earning ledger row
    existing_earn = sync_db.execute(
        select(AgencyPartnerCommissionLedger).where(
            AgencyPartnerCommissionLedger.payment_transaction_id == tx.id,
            AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
        ).limit(1)
    ).scalar_one_or_none()
    if existing_earn is not None:
        return CommissionProcessResult(
            created=False,
            outcome="already_processed",
            entry=existing_earn,
        )

    sub = sync_db.execute(
        select(Subscription).where(Subscription.organization_id == tx.organization_id).limit(1)
    ).scalar_one_or_none()

    ok, reason = _is_tx_eligible_for_commission(
        tx,
        sub,
        allow_refunded_for_reconciliation=allow_refunded_for_reconciliation,
    )
    if not ok:
        return CommissionProcessResult(created=False, outcome=reason)

    # Retrieve approved active attribution strictly from backend organization record (never client input)
    attr_stmt = select(AgencyPartnerAttribution).where(
        AgencyPartnerAttribution.organization_id == tx.organization_id,
        AgencyPartnerAttribution.status == "active",
    )
    bind = sync_db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        attr_stmt = attr_stmt.with_for_update()

    attribution = sync_db.execute(attr_stmt).scalar_one_or_none()
    if attribution is None:
        return CommissionProcessResult(created=False, outcome="no_active_attribution")

    # Strict non-retroactivity check: payment must NOT precede approved attribution timestamp
    tx_time = (
        _ensure_utc(payment_timestamp)
        or _ensure_utc(tx.payment_succeeded_at)
        or _ensure_utc(tx.created_at)
        or _utc_now()
    )
    attr_time = _ensure_utc(attribution.attributed_at)
    if attr_time and tx_time < attr_time:
        return CommissionProcessResult(created=False, outcome="payment_before_attribution")

    partner = sync_db.execute(
        select(AgencyPartner).where(AgencyPartner.id == attribution.partner_id).limit(1)
    ).scalar_one_or_none()
    if partner is None:
        return CommissionProcessResult(created=False, outcome="partner_not_found")
    if partner.status == "invited":
        return CommissionProcessResult(created=False, outcome="partner_not_activated")

    # Re-check inside attribution lock (prevents concurrent payment race awarding 50% twice)
    raced_tx_entry = sync_db.execute(
        select(AgencyPartnerCommissionLedger).where(
            AgencyPartnerCommissionLedger.payment_transaction_id == tx.id,
            AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
        ).limit(1)
    ).scalar_one_or_none()
    if raced_tx_entry is not None:
        return CommissionProcessResult(created=False, outcome="already_processed", entry=raced_tx_entry)

    # First-payment vs recurring check based on persisted attribution ledger history (never webhook order)
    prior_first = sync_db.execute(
        select(AgencyPartnerCommissionLedger.id).where(
            AgencyPartnerCommissionLedger.attribution_id == attribution.id,
            AgencyPartnerCommissionLedger.entry_type == "first_payment",
        ).limit(1)
    ).scalar_one_or_none()

    # Also guard if attribution had an earlier earning entry (e.g. if adjusted/voided scenario existed)
    prior_any_earning = sync_db.execute(
        select(AgencyPartnerCommissionLedger.id).where(
            AgencyPartnerCommissionLedger.attribution_id == attribution.id,
            AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
        ).limit(1)
    ).scalar_one_or_none()

    if prior_first is None and prior_any_earning is None:
        entry_type = "first_payment"
        rate_bps = FIRST_PAYMENT_RATE_BPS
    else:
        entry_type = "recurring_payment"
        rate_bps = RECURRING_PAYMENT_RATE_BPS

    gross_minor, tax_minor, discount_minor, eligible_net_minor = resolve_tx_financial_breakdown(tx)

    # Partial refund prior to initial ledger insertion reduces remaining eligible base proportionally
    # (Reconciliation records the full original earning entry so the linked reversal entry reconciles net to exact remainder)
    if not allow_refunded_for_reconciliation and tx.refund_amount and tx.refund_amount > 0 and gross_minor > 0:
        unrefunded_gross = max(0, gross_minor - int(tx.refund_amount))
        if unrefunded_gross <= 0:
            return CommissionProcessResult(created=False, outcome="fully_refunded_payment")
        eligible_net_minor = int(
            ((Decimal(unrefunded_gross) * Decimal(eligible_net_minor)) / Decimal(gross_minor)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )

    commission_minor = calculate_commission_minor(eligible_net_minor, rate_bps)
    if commission_minor <= 0:
        return CommissionProcessResult(created=False, outcome="zero_calculated_commission")

    now_utc = _utc_now()
    hold_days = settings.get_valid_partner_commission_hold_days()
    hold_until: Optional[datetime] = (
        now_utc + timedelta(days=int(hold_days))
        if hold_days is not None
        else None
    )
    requires_review = False
    entry_status = "pending"
    policy_note = "pending_hold_policy_unresolved"

    if (tx.dispute_status or "").lower() == "open":
        entry_status = "held"
        requires_review = True
        policy_note = "open_dispute_hold"
    elif partner.status in ("suspended", "deactivated"):
        # Preserve ledger & attribution history without auto-forfeiting or releasing payouts
        entry_status = "held"
        requires_review = True
        policy_note = f"partner_{partner.status}_admin_review_required"
    elif hold_days is not None:
        entry_status = "held"
        policy_note = f"configured_hold_{hold_days}_days"

    currency_norm = (tx.currency or "usd").strip().lower()
    entry_ref = _generate_unique_commission_reference(sync_db, now_utc)
    ledger_entry = AgencyPartnerCommissionLedger(
        id=uuid.uuid4(),
        entry_reference=entry_ref,
        partner_id=partner.id,
        attribution_id=attribution.id,
        organization_id=tx.organization_id,
        subscription_id=sub.id if sub else None,
        payment_transaction_id=tx.id,
        original_ledger_entry_id=None,
        entry_type=entry_type,
        status=entry_status,
        commission_rate_bps=rate_bps,
        eligible_amount_minor=eligible_net_minor,
        commission_amount_minor=commission_minor,
        currency=currency_norm,
        provider=tx.provider,
        provider_payment_reference=tx.provider_payment_id,
        provider_event_reference=provider_event_id or tx.provider_event_id,
        provider_reversal_reference=None,
        hold_until=hold_until,
        created_at=now_utc,
        partner_status_at_creation=partner.status,
        requires_admin_review=requires_review,
        reason=(
            f"Partner status was '{partner.status}' at payment time; held for admin policy review."
            if partner.status != "active"
            else None
        ),
        calculation_metadata={
            "gross_amount_minor": gross_minor,
            "tax_amount_minor": tax_minor,
            "discount_amount_minor": discount_minor,
            "eligible_net_amount_minor": eligible_net_minor,
            "rate_bps": rate_bps,
            "rounding_mode": "ROUND_HALF_UP",
            "currency_exponent": get_currency_exponent(currency_norm),
            "subscription_plan": tx.plan or (sub.plan if sub else None),
            "billing_interval": tx.billing_interval or (sub.billing_interval if sub else None),
            "hold_policy": policy_note,
        },
        created_by_user_id=actor_user_id,
    )

    try:
        with sync_db.begin_nested():
            sync_db.add(ledger_entry)
            sync_db.flush()
    except IntegrityError:
        existing_race = sync_db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.payment_transaction_id == tx.id,
                AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
            ).limit(1)
        ).scalar_one_or_none()
        return CommissionProcessResult(
            created=False,
            outcome="concurrent_duplicate_prevented",
            entry=existing_race,
        )

    record_audit_event_sync(
        db=sync_db,
        action="PARTNER_COMMISSION_RECORDED",
        entity_type="AGENCY_PARTNER_COMMISSION",
        user_id=actor_user_id,
        organization_id=tx.organization_id,
        entity_id=str(ledger_entry.id),
        metadata={
            "entry_reference": entry_ref,
            "partner_id": str(partner.id),
            "attribution_id": str(attribution.id),
            "payment_transaction_id": str(tx.id),
            "entry_type": entry_type,
            "rate_bps": rate_bps,
            "eligible_amount_minor": eligible_net_minor,
            "commission_amount_minor": commission_minor,
            "currency": currency_norm,
            "status": entry_status,
            "partner_status_at_creation": partner.status,
        },
    )

    partner_email, partner_name, partner_user_id = _load_partner_notify_info(sync_db, partner)
    org = sync_db.execute(
        select(Organization).where(Organization.id == tx.organization_id)
    ).scalar_one_or_none()
    tmpl = "partner_commission_first" if entry_type == "first_payment" else "partner_commission_recurring"
    notify_ctx = {
        "partner_name": partner_name,
        "entry_reference": entry_ref,
        "customer_organization_name": org.name if org else "Customer Organization",
        "eligible_amount_display": format_minor_currency(eligible_net_minor, currency_norm),
        "commission_amount_display": format_minor_currency(commission_minor, currency_norm),
        "commission_rate_percent": f"{rate_bps / 100:.0f}%",
        "currency": currency_norm.upper(),
        "status_label": entry_status,
    }
    return CommissionProcessResult(
        created=True,
        outcome="created",
        entry=ledger_entry,
        notify_template_id=tmpl if partner_email else None,
        notify_payload={
            "partner_email": partner_email,
            "partner_user_id": partner_user_id,
            "organization_id": None,
            "event_key": f"partner_comm:{ledger_entry.id}",
            "template_context": notify_ctx,
        }
        if partner_email
        else None,
    )


def process_refund_for_commission(
    sync_db: Session,
    *,
    payment_tx_id: uuid.UUID,
    refund_id: str,
    incremental_refund_minor: int,
    provider_event_id: Optional[str] = None,
    reason: Optional[str] = None,
) -> CommissionProcessResult:
    """
    Appends an immutable negative `refund_reversal` entry proportional to refunded eligible pre-tax revenue.
    Prevents duplicate refund reversals via `uq_apcl_reversal_ref` and ensures cumulative reversals never
    exceed the original earned commission amount.
    """
    clean_ref_id = (refund_id or "").strip()
    if not clean_ref_id or incremental_refund_minor <= 0:
        return CommissionProcessResult(created=False, outcome="invalid_refund_parameters")

    tx = sync_db.execute(
        select(PaymentTransaction).where(PaymentTransaction.id == payment_tx_id).limit(1)
    ).scalar_one_or_none()
    if tx is None:
        return CommissionProcessResult(created=False, outcome="payment_transaction_not_found")

    orig_stmt = select(AgencyPartnerCommissionLedger).where(
        AgencyPartnerCommissionLedger.payment_transaction_id == tx.id,
        AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
    )
    bind = sync_db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        orig_stmt = orig_stmt.with_for_update()

    orig_entry = sync_db.execute(orig_stmt).scalar_one_or_none()
    if orig_entry is None:
        return CommissionProcessResult(created=False, outcome="no_commission_to_reverse")

    dup_rev = sync_db.execute(
        select(AgencyPartnerCommissionLedger).where(
            AgencyPartnerCommissionLedger.original_ledger_entry_id == orig_entry.id,
            AgencyPartnerCommissionLedger.entry_type == "refund_reversal",
            AgencyPartnerCommissionLedger.provider_reversal_reference == clean_ref_id,
        ).limit(1)
    ).scalar_one_or_none()
    if dup_rev is not None:
        return CommissionProcessResult(created=False, outcome="duplicate_refund_reversal", entry=dup_rev)

    prior_sums = sync_db.execute(
        select(
            func.coalesce(func.sum(AgencyPartnerCommissionLedger.commission_amount_minor), 0),
            func.coalesce(func.sum(AgencyPartnerCommissionLedger.eligible_amount_minor), 0),
        ).where(
            AgencyPartnerCommissionLedger.original_ledger_entry_id == orig_entry.id,
            AgencyPartnerCommissionLedger.entry_type.in_(("refund_reversal", "chargeback_reversal")),
        )
    ).one()
    already_reversed_abs = abs(int(prior_sums[0] or 0))
    already_reversed_eligible_abs = abs(int(prior_sums[1] or 0))
    remaining_reversible = max(0, int(orig_entry.commission_amount_minor) - already_reversed_abs)
    if remaining_reversible <= 0:
        return CommissionProcessResult(created=False, outcome="commission_already_fully_reversed")

    orig_gross, _, _, orig_eligible = resolve_tx_financial_breakdown(tx)
    orig_gross = max(orig_gross, 1)
    remaining_eligible = max(0, int(orig_eligible) - already_reversed_eligible_abs)

    total_refund_recorded = int(tx.refund_amount or incremental_refund_minor)
    if total_refund_recorded >= orig_gross or int(incremental_refund_minor) >= orig_gross:
        prop_eligible_refund = remaining_eligible
        reversal_abs = remaining_reversible
    else:
        prop_eligible_refund = int(
            ((Decimal(int(incremental_refund_minor)) * Decimal(orig_eligible)) / Decimal(orig_gross)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        prop_eligible_refund = max(1, min(remaining_eligible, prop_eligible_refund)) if remaining_eligible > 0 else 0
        reversal_abs = calculate_commission_minor(prop_eligible_refund, orig_entry.commission_rate_bps)
        reversal_abs = max(1, min(remaining_reversible, reversal_abs))

    now_utc = _utc_now()
    rev_ref = _generate_unique_commission_reference(sync_db, now_utc)
    partner = sync_db.execute(
        select(AgencyPartner).where(AgencyPartner.id == orig_entry.partner_id)
    ).scalar_one()

    rev_entry = AgencyPartnerCommissionLedger(
        id=uuid.uuid4(),
        entry_reference=rev_ref,
        partner_id=orig_entry.partner_id,
        attribution_id=orig_entry.attribution_id,
        organization_id=orig_entry.organization_id,
        subscription_id=orig_entry.subscription_id,
        payment_transaction_id=tx.id,
        original_ledger_entry_id=orig_entry.id,
        entry_type="refund_reversal",
        status="reversed",
        commission_rate_bps=orig_entry.commission_rate_bps,
        eligible_amount_minor=-int(prop_eligible_refund),
        commission_amount_minor=-int(reversal_abs),
        currency=orig_entry.currency,
        provider=tx.provider,
        provider_payment_reference=tx.provider_payment_id,
        provider_event_reference=provider_event_id,
        provider_reversal_reference=clean_ref_id,
        hold_until=None,
        partner_status_at_creation=partner.status,
        requires_admin_review=False,
        reason=(reason or f"Refund reversal for refund {clean_ref_id}").strip()[:1000],
        calculation_metadata={
            "refund_id": clean_ref_id,
            "incremental_refund_gross_minor": int(incremental_refund_minor),
            "original_gross_minor": orig_gross,
            "proportional_eligible_refund_minor": int(prop_eligible_refund),
            "original_entry_reference": orig_entry.entry_reference,
            "full_reversal": reversal_abs >= remaining_reversible,
        },
    )

    try:
        with sync_db.begin_nested():
            sync_db.add(rev_entry)
            new_total_reversed = already_reversed_abs + reversal_abs
            if orig_entry.status == "settled":
                # Preserve finalized settled commission state; flag both records for post-payout recovery review.
                orig_entry.requires_admin_review = True
                rev_entry.requires_admin_review = True
            else:
                orig_entry.status = "reversed" if new_total_reversed >= int(orig_entry.commission_amount_minor) else "adjusted"
            sync_db.flush()
    except IntegrityError:
        raced = sync_db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.original_ledger_entry_id == orig_entry.id,
                AgencyPartnerCommissionLedger.entry_type == "refund_reversal",
                AgencyPartnerCommissionLedger.provider_reversal_reference == clean_ref_id,
            ).limit(1)
        ).scalar_one_or_none()
        return CommissionProcessResult(created=False, outcome="duplicate_refund_reversal", entry=raced)

    record_audit_event_sync(
        db=sync_db,
        action="PARTNER_COMMISSION_REFUND_REVERSED",
        entity_type="AGENCY_PARTNER_COMMISSION",
        organization_id=tx.organization_id,
        entity_id=str(rev_entry.id),
        metadata={
            "entry_reference": rev_ref,
            "original_entry_id": str(orig_entry.id),
            "original_entry_reference": orig_entry.entry_reference,
            "refund_id": clean_ref_id,
            "reversal_amount_minor": -int(reversal_abs),
            "currency": orig_entry.currency,
        },
    )

    partner_email, partner_name, partner_user_id = _load_partner_notify_info(sync_db, partner)
    org = sync_db.execute(
        select(Organization).where(Organization.id == tx.organization_id)
    ).scalar_one_or_none()
    return CommissionProcessResult(
        created=True,
        outcome="created",
        entry=rev_entry,
        notify_template_id="partner_commission_reversed" if partner_email else None,
        notify_payload={
            "partner_email": partner_email,
            "partner_user_id": partner_user_id,
            "organization_id": None,
            "event_key": f"partner_comm_rev:{rev_entry.id}",
            "template_context": {
                "partner_name": partner_name,
                "entry_reference": rev_ref,
                "original_entry_reference": orig_entry.entry_reference,
                "customer_organization_name": org.name if org else "Customer Organization",
                "reversal_type_label": "Refund Reversal",
                "commission_amount_display": format_minor_currency(-int(reversal_abs), orig_entry.currency),
                "currency": orig_entry.currency.upper(),
                "reason_summary": "A customer subscription refund reduced eligible collected revenue.",
            },
        }
        if partner_email
        else None,
    )


def process_dispute_for_commission(
    sync_db: Session,
    *,
    payment_tx_id: uuid.UUID,
    dispute_id: str,
    dispute_status: Literal["open", "won", "lost"],
    disputed_amount_minor: Optional[int] = None,
    provider_event_id: Optional[str] = None,
) -> CommissionProcessResult:
    """
    Handles payment disputes cleanly:
      - 'open': flags original commission as 'held' with `requires_admin_review=True`; no final reversal yet.
      - 'won': resolves dispute hold without reversing commission.
      - 'lost': creates an immutable negative `chargeback_reversal` ledger entry linked to the original entry.
    """
    clean_disp_id = (dispute_id or "").strip()
    if not clean_disp_id:
        return CommissionProcessResult(created=False, outcome="missing_dispute_id")

    tx = sync_db.execute(
        select(PaymentTransaction).where(PaymentTransaction.id == payment_tx_id).limit(1)
    ).scalar_one_or_none()
    if tx is None:
        return CommissionProcessResult(created=False, outcome="payment_transaction_not_found")

    tx.dispute_id = clean_disp_id
    tx.dispute_status = dispute_status
    if disputed_amount_minor is not None and disputed_amount_minor > 0:
        tx.disputed_amount_minor = int(disputed_amount_minor)

    orig_stmt = select(AgencyPartnerCommissionLedger).where(
        AgencyPartnerCommissionLedger.payment_transaction_id == tx.id,
        AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
    )
    bind = sync_db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        orig_stmt = orig_stmt.with_for_update()

    orig_entry = sync_db.execute(orig_stmt).scalar_one_or_none()
    if orig_entry is None:
        return CommissionProcessResult(created=False, outcome=f"dispute_{dispute_status}_no_commission")

    if dispute_status == "open":
        if orig_entry.status not in ("reversed", "voided", "settled"):
            meta_copy = dict(orig_entry.calculation_metadata) if isinstance(orig_entry.calculation_metadata, dict) else {}
            if orig_entry.status != "held":
                meta_copy["pre_dispute_status"] = orig_entry.status
                orig_entry.calculation_metadata = meta_copy
            orig_entry.status = "held"
        orig_entry.requires_admin_review = True
        record_audit_event_sync(
            db=sync_db,
            action="PARTNER_COMMISSION_DISPUTE_OPENED",
            entity_type="AGENCY_PARTNER_COMMISSION",
            organization_id=tx.organization_id,
            entity_id=str(orig_entry.id),
            metadata={"dispute_id": clean_disp_id, "entry_reference": orig_entry.entry_reference},
        )
        return CommissionProcessResult(created=False, outcome="dispute_open_held", entry=orig_entry)

    if dispute_status == "won":
        if orig_entry.status == "held":
            now_utc = _utc_now()
            hold_until = _ensure_utc(orig_entry.hold_until)
            meta_copy = dict(orig_entry.calculation_metadata) if isinstance(orig_entry.calculation_metadata, dict) else {}
            prior_status = meta_copy.pop("pre_dispute_status", None)
            if meta_copy != orig_entry.calculation_metadata:
                orig_entry.calculation_metadata = meta_copy
            if hold_until and hold_until > now_utc:
                orig_entry.status = "held"
            elif prior_status in ("eligible", "pending", "adjusted"):
                orig_entry.status = prior_status
            else:
                orig_entry.status = "pending"
            orig_entry.requires_admin_review = False
        elif orig_entry.status == "settled":
            orig_entry.requires_admin_review = False
        record_audit_event_sync(
            db=sync_db,
            action="PARTNER_COMMISSION_DISPUTE_WON",
            entity_type="AGENCY_PARTNER_COMMISSION",
            organization_id=tx.organization_id,
            entity_id=str(orig_entry.id),
            metadata={"dispute_id": clean_disp_id, "entry_reference": orig_entry.entry_reference},
        )
        return CommissionProcessResult(created=False, outcome="dispute_won_released", entry=orig_entry)

    # dispute_status == "lost" -> append confirmed chargeback_reversal
    dup_cb = sync_db.execute(
        select(AgencyPartnerCommissionLedger).where(
            AgencyPartnerCommissionLedger.original_ledger_entry_id == orig_entry.id,
            AgencyPartnerCommissionLedger.entry_type == "chargeback_reversal",
            AgencyPartnerCommissionLedger.provider_reversal_reference == clean_disp_id,
        ).limit(1)
    ).scalar_one_or_none()
    if dup_cb is not None:
        return CommissionProcessResult(created=False, outcome="duplicate_chargeback_reversal", entry=dup_cb)

    prior_reversals_sum = sync_db.execute(
        select(func.coalesce(func.sum(AgencyPartnerCommissionLedger.commission_amount_minor), 0)).where(
            AgencyPartnerCommissionLedger.original_ledger_entry_id == orig_entry.id,
            AgencyPartnerCommissionLedger.entry_type.in_(("refund_reversal", "chargeback_reversal")),
        )
    ).scalar_one()
    already_reversed_abs = abs(int(prior_reversals_sum or 0))
    remaining_reversible = max(0, int(orig_entry.commission_amount_minor) - already_reversed_abs)
    if remaining_reversible <= 0:
        return CommissionProcessResult(created=False, outcome="commission_already_fully_reversed")

    orig_gross, _, _, orig_eligible = resolve_tx_financial_breakdown(tx)
    orig_gross = max(orig_gross, 1)
    disp_gross = int(disputed_amount_minor or orig_gross)
    if disp_gross >= orig_gross:
        prop_eligible_disp = orig_eligible
        reversal_abs = remaining_reversible
    else:
        prop_eligible_disp = int(
            ((Decimal(disp_gross) * Decimal(orig_eligible)) / Decimal(orig_gross)).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
        prop_eligible_disp = max(1, min(orig_eligible, prop_eligible_disp))
        reversal_abs = calculate_commission_minor(prop_eligible_disp, orig_entry.commission_rate_bps)
        reversal_abs = max(1, min(remaining_reversible, reversal_abs))

    now_utc = _utc_now()
    cb_ref = _generate_unique_commission_reference(sync_db, now_utc)
    partner = sync_db.execute(
        select(AgencyPartner).where(AgencyPartner.id == orig_entry.partner_id)
    ).scalar_one()

    cb_entry = AgencyPartnerCommissionLedger(
        id=uuid.uuid4(),
        entry_reference=cb_ref,
        partner_id=orig_entry.partner_id,
        attribution_id=orig_entry.attribution_id,
        organization_id=orig_entry.organization_id,
        subscription_id=orig_entry.subscription_id,
        payment_transaction_id=tx.id,
        original_ledger_entry_id=orig_entry.id,
        entry_type="chargeback_reversal",
        status="reversed",
        commission_rate_bps=orig_entry.commission_rate_bps,
        eligible_amount_minor=-int(prop_eligible_disp),
        commission_amount_minor=-int(reversal_abs),
        currency=orig_entry.currency,
        provider=tx.provider,
        provider_payment_reference=tx.provider_payment_id,
        provider_event_reference=provider_event_id,
        provider_reversal_reference=clean_disp_id,
        hold_until=None,
        partner_status_at_creation=partner.status,
        requires_admin_review=False,
        reason=f"Chargeback reversal for lost dispute {clean_disp_id}",
        calculation_metadata={
            "dispute_id": clean_disp_id,
            "disputed_gross_minor": disp_gross,
            "original_gross_minor": orig_gross,
            "original_entry_reference": orig_entry.entry_reference,
        },
    )

    try:
        with sync_db.begin_nested():
            sync_db.add(cb_entry)
            new_total_reversed = already_reversed_abs + reversal_abs
            if orig_entry.status == "settled":
                # Preserve finalized settled commission state; flag both records for post-payout recovery review.
                orig_entry.requires_admin_review = True
                cb_entry.requires_admin_review = True
            else:
                orig_entry.status = "reversed" if new_total_reversed >= int(orig_entry.commission_amount_minor) else "adjusted"
                orig_entry.requires_admin_review = False
            sync_db.flush()
    except IntegrityError:
        raced = sync_db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.original_ledger_entry_id == orig_entry.id,
                AgencyPartnerCommissionLedger.entry_type == "chargeback_reversal",
                AgencyPartnerCommissionLedger.provider_reversal_reference == clean_disp_id,
            ).limit(1)
        ).scalar_one_or_none()
        return CommissionProcessResult(created=False, outcome="duplicate_chargeback_reversal", entry=raced)

    record_audit_event_sync(
        db=sync_db,
        action="PARTNER_COMMISSION_CHARGEBACK_REVERSED",
        entity_type="AGENCY_PARTNER_COMMISSION",
        organization_id=tx.organization_id,
        entity_id=str(cb_entry.id),
        metadata={
            "entry_reference": cb_ref,
            "original_entry_id": str(orig_entry.id),
            "dispute_id": clean_disp_id,
            "reversal_amount_minor": -int(reversal_abs),
            "currency": orig_entry.currency,
        },
    )

    partner_email, partner_name, partner_user_id = _load_partner_notify_info(sync_db, partner)
    org = sync_db.execute(
        select(Organization).where(Organization.id == tx.organization_id)
    ).scalar_one_or_none()
    return CommissionProcessResult(
        created=True,
        outcome="created",
        entry=cb_entry,
        notify_template_id="partner_commission_reversed" if partner_email else None,
        notify_payload={
            "partner_email": partner_email,
            "partner_user_id": partner_user_id,
            "organization_id": None,
            "event_key": f"partner_comm_cb:{cb_entry.id}",
            "template_context": {
                "partner_name": partner_name,
                "entry_reference": cb_ref,
                "original_entry_reference": orig_entry.entry_reference,
                "customer_organization_name": org.name if org else "Customer Organization",
                "reversal_type_label": "Chargeback Reversal",
                "commission_amount_display": format_minor_currency(-int(reversal_abs), orig_entry.currency),
                "currency": orig_entry.currency.upper(),
                "reason_summary": "A payment dispute/chargeback resulted in a commission reversal.",
            },
        }
        if partner_email
        else None,
    )


def create_manual_commission_adjustment(
    sync_db: Session,
    *,
    original_entry_id: uuid.UUID,
    adjustment_amount_minor: int,
    currency: str,
    reason: str,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AgencyPartnerCommissionLedger:
    """
    Appends an immutable manual adjustment row linked to an existing commission entry.
    Never modifies the original commission amount or rate; requires admin authorization & reason.
    """
    clean_reason = (reason or "").replace("\x00", "").strip()
    if len(clean_reason) < 5:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "ADJUSTMENT_REASON_REQUIRED", "message": "A detailed adjustment reason (min 5 chars) is required."}},
        )
    if int(adjustment_amount_minor) == 0:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "NONZERO_ADJUSTMENT_REQUIRED", "message": "Adjustment amount must be non-zero."}},
        )

    orig = sync_db.execute(
        select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id == original_entry_id).limit(1)
    ).scalar_one_or_none()
    if orig is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "COMMISSION_ENTRY_NOT_FOUND", "message": "Original commission ledger entry not found."}},
        )

    curr_norm = (currency or "").strip().lower()
    if curr_norm != orig.currency.lower():
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "CURRENCY_MISMATCH",
                    "message": f"Adjustment currency ({curr_norm}) must match original entry currency ({orig.currency}).",
                }
            },
        )

    partner = sync_db.execute(
        select(AgencyPartner).where(AgencyPartner.id == orig.partner_id)
    ).scalar_one()

    now_utc = _utc_now()
    adj_ref = _generate_unique_commission_reference(sync_db, now_utc)
    adj_entry = AgencyPartnerCommissionLedger(
        id=uuid.uuid4(),
        entry_reference=adj_ref,
        partner_id=orig.partner_id,
        attribution_id=orig.attribution_id,
        organization_id=orig.organization_id,
        subscription_id=orig.subscription_id,
        payment_transaction_id=orig.payment_transaction_id,
        original_ledger_entry_id=orig.id,
        entry_type="adjustment",
        status="adjusted",
        commission_rate_bps=0,
        eligible_amount_minor=0,
        commission_amount_minor=int(adjustment_amount_minor),
        currency=orig.currency,
        provider="manual",
        provider_payment_reference=orig.provider_payment_reference,
        provider_event_reference=None,
        provider_reversal_reference=f"adj_{adj_ref}",
        hold_until=None,
        partner_status_at_creation=partner.status,
        requires_admin_review=False,
        reason=clean_reason[:1000],
        calculation_metadata={
            "original_entry_reference": orig.entry_reference,
            "manual_adjustment": True,
        },
        created_by_user_id=admin_user.id,
    )
    sync_db.add(adj_entry)
    if orig.status == "settled":
        orig.requires_admin_review = True
        adj_entry.requires_admin_review = True
    elif orig.status not in ("reversed", "voided"):
        orig.status = "adjusted"
    sync_db.flush()

    record_audit_event_sync(
        db=sync_db,
        action="PARTNER_COMMISSION_ADJUSTMENT_CREATED",
        entity_type="AGENCY_PARTNER_COMMISSION",
        user_id=admin_user.id,
        organization_id=admin_org_id or orig.organization_id,
        entity_id=str(adj_entry.id),
        metadata={
            "entry_reference": adj_ref,
            "original_entry_id": str(orig.id),
            "original_entry_reference": orig.entry_reference,
            "adjustment_amount_minor": int(adjustment_amount_minor),
            "currency": orig.currency,
            "reason": clean_reason[:300],
        },
    )
    return adj_entry


def build_currency_totals_from_entries(rows: List[AgencyPartnerCommissionLedger]) -> List[Dict[str, Any]]:
    """Aggregates currency-separated commission totals cleanly without cross-currency addition (excludes voided)."""
    now_utc = _utc_now()
    entry_by_id = {row.id: row for row in rows if row.status != "voided"}
    by_curr: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        if row.status == "voided":
            continue
        curr = (row.currency or "usd").lower()
        bucket = by_curr.setdefault(
            curr,
            {
                "currency": curr,
                "total_entries": 0,
                "first_payment_entries": 0,
                "recurring_payment_entries": 0,
                "reversal_entries": 0,
                "adjustment_entries": 0,
                "gross_earned_minor": 0,
                "first_payment_minor": 0,
                "recurring_payment_minor": 0,
                "pending_minor": 0,
                "held_minor": 0,
                "eligible_minor": 0,
                "settled_minor": 0,
                "reversed_minor": 0,
                "adjustment_minor": 0,
                "net_recorded_minor": 0,
            },
        )
        bucket["total_entries"] += 1
        amt = int(row.commission_amount_minor)
        bucket["net_recorded_minor"] += amt
        hold_until = _ensure_utc(row.hold_until)
        hold_elapsed = hold_until is None or hold_until <= now_utc

        if row.entry_type in ("first_payment", "recurring_payment"):
            if row.entry_type == "first_payment":
                bucket["first_payment_entries"] += 1
                bucket["first_payment_minor"] += amt
            else:
                bucket["recurring_payment_entries"] += 1
                bucket["recurring_payment_minor"] += amt
            bucket["gross_earned_minor"] += amt
            if row.status == "pending":
                bucket["pending_minor"] += amt
            elif row.status == "held":
                bucket["held_minor"] += amt
            elif row.status == "eligible":
                bucket["eligible_minor"] += amt
            elif row.status == "settled":
                bucket["settled_minor"] += amt
            elif row.status == "adjusted":
                if not hold_elapsed or row.requires_admin_review:
                    bucket["held_minor"] += amt
                else:
                    bucket["eligible_minor"] += amt
        elif row.entry_type in ("refund_reversal", "chargeback_reversal"):
            bucket["reversal_entries"] += 1
            bucket["reversed_minor"] += abs(amt)
            orig = entry_by_id.get(row.original_ledger_entry_id) if row.original_ledger_entry_id else None
            if orig is not None and orig.status == "adjusted":
                orig_hold = _ensure_utc(orig.hold_until)
                if (orig_hold is not None and orig_hold > now_utc) or orig.requires_admin_review:
                    bucket["held_minor"] += amt
                else:
                    bucket["eligible_minor"] += amt
            elif orig is not None and orig.status == "eligible":
                bucket["eligible_minor"] += amt
            elif orig is not None and orig.status == "settled":
                bucket["settled_minor"] += amt
        elif row.entry_type == "adjustment":
            bucket["adjustment_entries"] += 1
            bucket["adjustment_minor"] += amt
            if row.status == "eligible":
                bucket["eligible_minor"] += amt
            elif row.status == "settled":
                bucket["settled_minor"] += amt
            elif row.status == "held":
                bucket["held_minor"] += amt

    for bucket in by_curr.values():
        bucket["pending_minor"] = max(0, int(bucket["pending_minor"]))
        bucket["held_minor"] = max(0, int(bucket["held_minor"]))
        bucket["eligible_minor"] = max(0, int(bucket["eligible_minor"]))
        bucket["settled_minor"] = max(0, int(bucket["settled_minor"]))

    return [by_curr[k] for k in sorted(by_curr.keys())]


def _decorate_currency_summaries(raw_buckets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    decorated: List[Dict[str, Any]] = []
    for b in raw_buckets:
        curr = b["currency"]
        thresh_minor = settings.get_valid_partner_payout_threshold_minor(curr)
        eligible_minor = int(b.get("eligible_minor", 0))
        remaining_minor = max(0, thresh_minor - eligible_minor) if thresh_minor is not None else None
        decorated.append(
            {
                **b,
                "gross_earned_display": format_minor_currency(b["gross_earned_minor"], curr),
                "first_payment_display": format_minor_currency(b["first_payment_minor"], curr),
                "recurring_payment_display": format_minor_currency(b["recurring_payment_minor"], curr),
                "pending_display": format_minor_currency(b["pending_minor"], curr),
                "held_display": format_minor_currency(b["held_minor"], curr),
                "eligible_display": format_minor_currency(eligible_minor, curr),
                "settled_display": format_minor_currency(int(b.get("settled_minor", 0)), curr),
                "reversed_display": format_minor_currency(b["reversed_minor"], curr),
                "adjustment_display": format_minor_currency(b["adjustment_minor"], curr),
                "net_recorded_display": format_minor_currency(b["net_recorded_minor"], curr),
                "minimum_threshold_minor": thresh_minor,
                "minimum_threshold_display": format_minor_currency(thresh_minor, curr) if thresh_minor is not None else None,
                "meets_minimum_threshold": (eligible_minor >= thresh_minor) if thresh_minor is not None else None,
                "remaining_to_threshold_minor": remaining_minor,
                "remaining_to_threshold_display": (
                    format_minor_currency(remaining_minor, curr) if remaining_minor is not None else None
                ),
            }
        )
    return decorated


def _rate_percentage_label(rate_bps: int) -> str:
    if rate_bps == 0:
        return "0%"
    pct = Decimal(int(rate_bps)) / Decimal(100)
    if pct == pct.to_integral_value():
        return f"{int(pct)}%"
    return f"{pct.normalize()}%"


def _build_calculation_explanation(entry: AgencyPartnerCommissionLedger) -> str:
    rate_label = _rate_percentage_label(int(entry.commission_rate_bps))
    eligible_str = format_minor_currency(abs(int(entry.eligible_amount_minor)), entry.currency)
    comm_str = format_minor_currency(int(entry.commission_amount_minor), entry.currency)
    if entry.entry_type == "first_payment":
        return (
            f"First eligible successful subscription payment of {eligible_str} (excluding applicable statutory tax) "
            f"at the {rate_label} first-payment rate equals {comm_str}."
        )
    if entry.entry_type == "recurring_payment":
        return (
            f"Subsequent eligible recurring subscription payment of {eligible_str} (excluding applicable statutory tax) "
            f"at the {rate_label} recurring rate equals {comm_str}."
        )
    if entry.entry_type == "refund_reversal":
        return (
            f"Proportional or full commission reversal of {comm_str} recorded following a customer refund "
            f"against the original payment commission."
        )
    if entry.entry_type == "chargeback_reversal":
        return (
            f"Chargeback reversal of {comm_str} recorded after a payment dispute was resolved against the merchant."
        )
    return (
        f"Manual ledger adjustment of {comm_str}"
        + (f": {entry.reason}" if entry.reason else ".")
    )


def _sanitize_partner_calculation_breakdown(meta: Optional[Dict[str, Any]], entry: AgencyPartnerCommissionLedger) -> Dict[str, Any]:
    """Exposes safe, explainable calculation figures to partners without leaking internal or customer billing secrets."""
    raw = meta if isinstance(meta, dict) else {}
    out: Dict[str, Any] = {
        "commission_rate_bps": int(entry.commission_rate_bps),
        "rate_percentage": _rate_percentage_label(int(entry.commission_rate_bps)),
        "eligible_amount_minor": int(entry.eligible_amount_minor),
        "eligible_amount_display": format_minor_currency(int(entry.eligible_amount_minor), entry.currency),
        "commission_amount_minor": int(entry.commission_amount_minor),
        "commission_amount_display": format_minor_currency(int(entry.commission_amount_minor), entry.currency),
        "currency": entry.currency.upper(),
    }
    for key in (
        "gross_amount_minor",
        "tax_amount_minor",
        "discount_amount_minor",
        "original_entry_reference",
        "refund_gross_minor",
        "incremental_refund_gross_minor",
        "original_gross_minor",
        "disputed_gross_minor",
    ):
        if key in raw and isinstance(raw[key], int):
            out[key] = raw[key]
            display_key = key.replace("_minor", "_display")
            out[display_key] = format_minor_currency(raw[key], entry.currency)
            if key == "incremental_refund_gross_minor" and "refund_gross_minor" not in out:
                out["refund_gross_minor"] = raw[key]
                out["refund_gross_display"] = format_minor_currency(raw[key], entry.currency)
    plan_val = raw.get("plan") or raw.get("subscription_plan")
    interval_val = raw.get("interval") or raw.get("billing_interval")
    if isinstance(plan_val, str) and plan_val:
        out["plan"] = plan_val
    if isinstance(interval_val, str) and interval_val:
        out["billing_interval"] = interval_val
    return out


async def _load_context_maps_for_entries_async(
    db: AsyncSession,
    entries: List[AgencyPartnerCommissionLedger],
) -> Tuple[
    Dict[uuid.UUID, Organization],
    Dict[uuid.UUID, AgencyPartnerAttribution],
    Dict[uuid.UUID, AgencyPartnerReferral],
    Dict[uuid.UUID, Subscription],
    Dict[uuid.UUID, AgencyPartner],
    Dict[uuid.UUID, AgencyPartnerCommissionLedger],
]:
    if not entries:
        return {}, {}, {}, {}, {}, {}

    org_ids = {e.organization_id for e in entries if e.organization_id}
    attr_ids = {e.attribution_id for e in entries if e.attribution_id}
    sub_ids = {e.subscription_id for e in entries if e.subscription_id}
    partner_ids = {e.partner_id for e in entries if e.partner_id}
    orig_ids = {e.original_ledger_entry_id for e in entries if e.original_ledger_entry_id}

    orgs: Dict[uuid.UUID, Organization] = {}
    if org_ids:
        res = await db.execute(select(Organization).where(Organization.id.in_(list(org_ids))))
        orgs = {o.id: o for o in res.scalars().all()}

    attrs: Dict[uuid.UUID, AgencyPartnerAttribution] = {}
    if attr_ids:
        res = await db.execute(select(AgencyPartnerAttribution).where(AgencyPartnerAttribution.id.in_(list(attr_ids))))
        attrs = {a.id: a for a in res.scalars().all()}

    ref_ids = {a.referral_id for a in attrs.values() if a.referral_id}
    refs: Dict[uuid.UUID, AgencyPartnerReferral] = {}
    if ref_ids:
        res = await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id.in_(list(ref_ids))))
        refs = {r.id: r for r in res.scalars().all()}

    subs: Dict[uuid.UUID, Subscription] = {}
    if sub_ids:
        res = await db.execute(select(Subscription).where(Subscription.id.in_(list(sub_ids))))
        subs = {s.id: s for s in res.scalars().all()}

    partners: Dict[uuid.UUID, AgencyPartner] = {}
    if partner_ids:
        res = await db.execute(select(AgencyPartner).where(AgencyPartner.id.in_(list(partner_ids))))
        partners = {p.id: p for p in res.scalars().all()}

    origs: Dict[uuid.UUID, AgencyPartnerCommissionLedger] = {}
    if orig_ids:
        res = await db.execute(
            select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id.in_(list(orig_ids)))
        )
        origs = {o.id: o for o in res.scalars().all()}

    return orgs, attrs, refs, subs, partners, origs


async def get_partner_commission_summary_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
) -> Dict[str, Any]:
    rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.partner_id == partner.id,
                AgencyPartnerCommissionLedger.status != "voided",
            )
        )
    ).scalars().all()
    attr_count = (
        await db.execute(
            select(func.count(AgencyPartnerAttribution.id)).where(
                AgencyPartnerAttribution.partner_id == partner.id,
                AgencyPartnerAttribution.status == "active",
            )
        )
    ).scalar_one()

    currencies = _decorate_currency_summaries(build_currency_totals_from_entries(list(rows)))
    hold_days = settings.get_valid_partner_commission_hold_days()
    return {
        "currencies": currencies,
        "total_entries": len(rows),
        "first_payment_count": sum(1 for r in rows if r.entry_type == "first_payment"),
        "recurring_payment_count": sum(1 for r in rows if r.entry_type == "recurring_payment"),
        "reversal_count": sum(1 for r in rows if r.entry_type in ("refund_reversal", "chargeback_reversal")),
        "attributed_customers_count": int(attr_count or 0),
        "hold_days_configured": hold_days,
        "commission_rules": {
            "first_eligible_payment_percent": 50,
            "recurring_eligible_payment_percent": 20,
            "duration_note": "Recurring commissions apply for the lifetime of the verified attribution while the customer subscription remains active and eligible.",
            "eligibility_note": (
                f"Calculated on actual collected net subscription revenue excluding statutory taxes, discounts, "
                f"failed/pending charges, refunds, and chargebacks. Approved commissions undergo a {hold_days}-day hold before payout eligibility."
                if hold_days is not None
                else "Calculated on actual collected net subscription revenue excluding statutory taxes, discounts, failed/pending charges, refunds, and chargebacks."
            ),
        },
        "payout_notice": (
            f"Commissions enter a {hold_days}-day hold window per billing currency before becoming eligible. "
            "Monthly payouts are reviewed and manually settled by SiteSecura Finance once minimum thresholds are met."
            if hold_days is not None
            else "Commissions are calculated per billing currency after verified attribution. Monthly payouts are reviewed and manually settled by SiteSecura Finance following verification."
        ),
    }


async def list_partner_commissions_scoped_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    entry_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    currency: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))

    all_partner_rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.partner_id == partner.id
            )
        )
    ).scalars().all()
    currencies = _decorate_currency_summaries(build_currency_totals_from_entries(list(all_partner_rows)))

    conditions = [AgencyPartnerCommissionLedger.partner_id == partner.id]
    if entry_type and entry_type != "all" and entry_type in PARTNER_COMMISSION_ENTRY_TYPES:
        conditions.append(AgencyPartnerCommissionLedger.entry_type == entry_type)
    if status_filter and status_filter != "all" and status_filter in PARTNER_COMMISSION_STATUSES:
        conditions.append(AgencyPartnerCommissionLedger.status == status_filter)
    if currency and currency != "all":
        conditions.append(func.lower(AgencyPartnerCommissionLedger.currency) == currency.strip().lower())
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        matching_org_ids = select(Organization.id).where(func.lower(Organization.name).like(q))
        conditions.append(
            or_(
                func.lower(AgencyPartnerCommissionLedger.entry_reference).like(q),
                AgencyPartnerCommissionLedger.organization_id.in_(matching_org_ids),
            )
        )

    where_clause = and_(*conditions)
    total = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerCommissionLedger.id)).where(where_clause)
            )
        ).scalar_one()
        or 0
    )

    order_expr = desc(AgencyPartnerCommissionLedger.created_at)
    if sort == "oldest":
        order_expr = asc(AgencyPartnerCommissionLedger.created_at)
    elif sort == "highest_amount":
        order_expr = desc(AgencyPartnerCommissionLedger.commission_amount_minor)
    elif sort == "lowest_amount":
        order_expr = asc(AgencyPartnerCommissionLedger.commission_amount_minor)

    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger)
            .where(where_clause)
            .order_by(order_expr, desc(AgencyPartnerCommissionLedger.id))
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    orgs, attrs, refs, subs, _, origs = await _load_context_maps_for_entries_async(db, list(rows))
    items: List[Dict[str, Any]] = []
    for row in rows:
        org = orgs.get(row.organization_id)
        attr = attrs.get(row.attribution_id)
        ref = refs.get(attr.referral_id) if attr else None
        sub = subs.get(row.subscription_id) if row.subscription_id else None
        orig = origs.get(row.original_ledger_entry_id) if row.original_ledger_entry_id else None
        meta = row.calculation_metadata if isinstance(row.calculation_metadata, dict) else {}
        items.append(
            {
                "id": row.id,
                "entry_reference": row.entry_reference,
                "entry_type": row.entry_type,
                "status": row.status,
                "commission_rate_bps": int(row.commission_rate_bps),
                "rate_percentage_label": _rate_percentage_label(int(row.commission_rate_bps)),
                "eligible_amount_minor": int(row.eligible_amount_minor),
                "eligible_amount_display": format_minor_currency(int(row.eligible_amount_minor), row.currency),
                "commission_amount_minor": int(row.commission_amount_minor),
                "commission_amount_display": format_minor_currency(int(row.commission_amount_minor), row.currency),
                "currency": row.currency,
                "customer_organization_name": org.name if org else "Customer Organization",
                "customer_website_domain": ref.normalized_website_domain if ref else None,
                "plan_label": (
                    sub.plan.capitalize()
                    if sub and sub.plan
                    else (
                        str(meta.get("plan") or meta.get("subscription_plan")).capitalize()
                        if (meta.get("plan") or meta.get("subscription_plan"))
                        else None
                    )
                ),
                "billing_interval": (
                    sub.billing_interval if sub else (meta.get("interval") or meta.get("billing_interval"))
                ),
                "original_entry_id": orig.id if orig else row.original_ledger_entry_id,
                "original_entry_reference": orig.entry_reference if orig else meta.get("original_entry_reference"),
                "hold_until": row.hold_until,
                "created_at": row.created_at,
            }
        )

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "currencies": currencies,
    }


async def get_partner_commission_detail_scoped_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    commission_id: uuid.UUID,
) -> Dict[str, Any]:
    entry = (
        await db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.id == commission_id,
                AgencyPartnerCommissionLedger.partner_id == partner.id,
            ).limit(1)
        )
    ).scalar_one_or_none()
    if entry is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "COMMISSION_NOT_FOUND", "message": "Commission record not found."}},
        )

    orgs, attrs, refs, subs, _, origs = await _load_context_maps_for_entries_async(db, [entry])
    org = orgs.get(entry.organization_id)
    attr = attrs.get(entry.attribution_id)
    ref = refs.get(attr.referral_id) if attr else None
    sub = subs.get(entry.subscription_id) if entry.subscription_id else None
    orig = origs.get(entry.original_ledger_entry_id) if entry.original_ledger_entry_id else None

    linked_rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger)
            .where(
                AgencyPartnerCommissionLedger.partner_id == partner.id,
                AgencyPartnerCommissionLedger.original_ledger_entry_id == entry.id,
            )
            .order_by(asc(AgencyPartnerCommissionLedger.created_at))
        )
    ).scalars().all()

    net_after_reversals = int(entry.commission_amount_minor) + sum(int(r.commission_amount_minor) for r in linked_rows)
    meta = entry.calculation_metadata if isinstance(entry.calculation_metadata, dict) else {}

    return {
        "id": entry.id,
        "entry_reference": entry.entry_reference,
        "entry_type": entry.entry_type,
        "status": entry.status,
        "commission_rate_bps": int(entry.commission_rate_bps),
        "rate_percentage_label": _rate_percentage_label(int(entry.commission_rate_bps)),
        "eligible_amount_minor": int(entry.eligible_amount_minor),
        "eligible_amount_display": format_minor_currency(int(entry.eligible_amount_minor), entry.currency),
        "commission_amount_minor": int(entry.commission_amount_minor),
        "commission_amount_display": format_minor_currency(int(entry.commission_amount_minor), entry.currency),
        "net_after_reversals_minor": net_after_reversals,
        "net_after_reversals_display": format_minor_currency(net_after_reversals, entry.currency),
        "currency": entry.currency,
        "customer_organization_name": org.name if org else "Customer Organization",
        "customer_website_domain": ref.normalized_website_domain if ref else None,
        "attribution_id": entry.attribution_id,
        "attributed_at": attr.attributed_at if attr else None,
        "plan_label": (sub.plan.capitalize() if sub and sub.plan else (str(meta.get("plan")).capitalize() if meta.get("plan") else None)),
        "billing_interval": (sub.billing_interval if sub else meta.get("interval")),
        "hold_until": entry.hold_until,
        "reason": entry.reason,
        "calculation_explanation": _build_calculation_explanation(entry),
        "calculation_breakdown": _sanitize_partner_calculation_breakdown(meta, entry),
        "original_entry": (
            {
                "id": orig.id,
                "entry_reference": orig.entry_reference,
                "entry_type": orig.entry_type,
                "status": orig.status,
                "commission_amount_minor": int(orig.commission_amount_minor),
                "commission_amount_display": format_minor_currency(int(orig.commission_amount_minor), orig.currency),
                "currency": orig.currency,
                "reason": orig.reason,
                "created_at": orig.created_at,
            }
            if orig
            else None
        ),
        "linked_entries": [
            {
                "id": r.id,
                "entry_reference": r.entry_reference,
                "entry_type": r.entry_type,
                "status": r.status,
                "commission_amount_minor": int(r.commission_amount_minor),
                "commission_amount_display": format_minor_currency(int(r.commission_amount_minor), r.currency),
                "currency": r.currency,
                "reason": r.reason,
                "created_at": r.created_at,
            }
            for r in linked_rows
        ],
        "created_at": entry.created_at,
    }


async def promote_commission_entries_eligible_admin(
    db: AsyncSession,
    *,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    reason: str,
    entry_ids: Optional[List[uuid.UUID]] = None,
) -> Dict[str, Any]:
    """
    Explicitly promotes non-disputed 'pending', 'adjusted', or hold-expired 'held' commission
    ledger entries to 'eligible'. Strictly skips entries under active future hold_until,
    'held' entries without an elapsed hold_until, entries requiring admin review, or already
    settled/reversed/voided rows.
    """
    now_utc = _utc_now()
    stmt = select(AgencyPartnerCommissionLedger).where(
        AgencyPartnerCommissionLedger.status.in_(("pending", "adjusted", "held")),
    )
    if entry_ids:
        stmt = stmt.where(AgencyPartnerCommissionLedger.id.in_(list(entry_ids)))
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    candidates = (await db.execute(stmt)).scalars().all()
    promoted_ids: List[uuid.UUID] = []
    skipped = 0
    clean_reason = (reason or "").strip()[:500] or "Admin released commission hold / marked eligible for payout"

    for row in candidates:
        if row.requires_admin_review or row.commission_amount_minor <= 0:
            skipped += 1
            continue
        hold_until = row.hold_until
        if hold_until is not None:
            if hold_until.tzinfo is None:
                hold_until = hold_until.replace(tzinfo=timezone.utc)
            if hold_until > now_utc:
                skipped += 1
                continue
        elif row.status == "held":
            # 'held' entries without an explicit elapsed hold_until cannot silently auto-promote
            skipped += 1
            continue
        prev_status = row.status
        row.status = "eligible"
        row.updated_at = now_utc
        promoted_ids.append(row.id)
        await record_audit_event(
            db=db,
            action="PARTNER_COMMISSION_MARKED_ELIGIBLE",
            entity_type="AGENCY_PARTNER_COMMISSION",
            user_id=admin_user.id,
            organization_id=admin_org_id or row.organization_id,
            entity_id=str(row.id),
            metadata={
                "entry_reference": row.entry_reference,
                "previous_status": prev_status,
                "new_status": "eligible",
                "reason": clean_reason,
            },
        )

    await db.commit()
    return {
        "promoted_count": len(promoted_ids),
        "skipped_count": skipped,
        "promoted_entry_ids": promoted_ids,
        "message": f"Promoted {len(promoted_ids)} commission entry(s) to eligible ({skipped} skipped).",
    }


def promote_due_held_commissions_sync(
    sync_db: Session,
    *,
    now_utc: Optional[datetime] = None,
    limit: int = 500,
    commit: bool = True,
) -> Dict[str, Any]:
    """
    Fail-closed idempotent worker helper for scheduled commission hold release.
    When PARTNER_COMMISSION_HOLD_DAYS is unset (None), promotes 0 entries.
    When configured, promotes only non-review 'held' positive entries whose hold_until <= now_utc.
    """
    hold_days = settings.get_valid_partner_commission_hold_days()
    if hold_days is None:
        return {
            "promoted_count": 0,
            "skipped_count": 0,
            "promoted_entry_ids": [],
            "reason": "PARTNER_COMMISSION_HOLD_DAYS is unset or invalid (fail-closed)",
        }

    now_val = _ensure_utc(now_utc) or _utc_now()
    bounded_limit = max(1, min(2000, int(limit)))
    stmt = (
        select(AgencyPartnerCommissionLedger)
        .where(
            AgencyPartnerCommissionLedger.status == "held",
            AgencyPartnerCommissionLedger.requires_admin_review.is_(False),
            AgencyPartnerCommissionLedger.commission_amount_minor > 0,
            AgencyPartnerCommissionLedger.hold_until.is_not(None),
            AgencyPartnerCommissionLedger.hold_until <= now_val,
        )
        .order_by(AgencyPartnerCommissionLedger.hold_until.asc(), AgencyPartnerCommissionLedger.id.asc())
        .limit(bounded_limit)
    )
    bind = sync_db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    rows = sync_db.execute(stmt).scalars().all()
    promoted_ids: List[uuid.UUID] = []
    for row in rows:
        hold_until = _ensure_utc(row.hold_until)
        if hold_until is None or hold_until > now_val or row.requires_admin_review or row.commission_amount_minor <= 0:
            continue
        prev_status = row.status
        row.status = "eligible"
        row.updated_at = now_val
        promoted_ids.append(row.id)
        record_audit_event_sync(
            db=sync_db,
            action="PARTNER_COMMISSION_HOLD_EXPIRED_ELIGIBLE",
            entity_type="AGENCY_PARTNER_COMMISSION",
            user_id=None,
            organization_id=row.organization_id,
            entity_id=str(row.id),
            metadata={
                "entry_reference": row.entry_reference,
                "previous_status": prev_status,
                "new_status": "eligible",
                "hold_until": hold_until.isoformat(),
                "hold_days": int(hold_days),
            },
        )

    if commit and promoted_ids:
        sync_db.commit()
    return {
        "promoted_count": len(promoted_ids),
        "skipped_count": max(0, len(rows) - len(promoted_ids)),
        "promoted_entry_ids": promoted_ids,
        "reason": "completed",
    }


def _build_admin_stats_payload(rows: List[AgencyPartnerCommissionLedger]) -> Dict[str, Any]:
    return {
        "total_entries": len(rows),
        "pending_count": sum(1 for r in rows if r.status == "pending"),
        "eligible_count": sum(1 for r in rows if r.status == "eligible"),
        "held_count": sum(1 for r in rows if r.status == "held"),
        "settled_count": sum(1 for r in rows if r.status == "settled"),
        "reversed_count": sum(1 for r in rows if r.status == "reversed"),
        "adjusted_count": sum(1 for r in rows if r.status == "adjusted"),
        "voided_count": sum(1 for r in rows if r.status == "voided"),
        "requires_admin_review_count": sum(1 for r in rows if r.requires_admin_review),
        "first_payment_count": sum(1 for r in rows if r.entry_type == "first_payment"),
        "recurring_payment_count": sum(1 for r in rows if r.entry_type == "recurring_payment"),
        "reversal_count": sum(1 for r in rows if r.entry_type in ("refund_reversal", "chargeback_reversal")),
        "adjustment_count": sum(1 for r in rows if r.entry_type == "adjustment"),
        "currencies": _decorate_currency_summaries(build_currency_totals_from_entries(rows)),
    }


async def get_admin_partner_commission_stats_async(db: AsyncSession) -> Dict[str, Any]:
    rows = (await db.execute(select(AgencyPartnerCommissionLedger))).scalars().all()
    return _build_admin_stats_payload(list(rows))


async def list_admin_partner_commissions_async(
    db: AsyncSession,
    *,
    entry_type: Optional[str] = None,
    status_filter: Optional[str] = None,
    currency: Optional[str] = None,
    partner_id: Optional[uuid.UUID] = None,
    requires_review: Optional[bool] = None,
    search: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))

    all_rows = (await db.execute(select(AgencyPartnerCommissionLedger))).scalars().all()
    stats = _build_admin_stats_payload(list(all_rows))

    conditions = []
    if entry_type and entry_type != "all" and entry_type in PARTNER_COMMISSION_ENTRY_TYPES:
        conditions.append(AgencyPartnerCommissionLedger.entry_type == entry_type)
    if status_filter and status_filter != "all" and status_filter in PARTNER_COMMISSION_STATUSES:
        conditions.append(AgencyPartnerCommissionLedger.status == status_filter)
    if currency and currency != "all":
        conditions.append(func.lower(AgencyPartnerCommissionLedger.currency) == currency.strip().lower())
    if partner_id is not None:
        conditions.append(AgencyPartnerCommissionLedger.partner_id == partner_id)
    if requires_review is True:
        conditions.append(AgencyPartnerCommissionLedger.requires_admin_review.is_(True))
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        matching_org_ids = select(Organization.id).where(func.lower(Organization.name).like(q))
        matching_partner_ids = select(AgencyPartner.id).join(
            AgencyPartnerApplication, AgencyPartnerApplication.id == AgencyPartner.application_id
        ).where(
            or_(
                func.lower(AgencyPartner.partner_reference).like(q),
                func.lower(AgencyPartnerApplication.business_name).like(q),
            )
        )
        conditions.append(
            or_(
                func.lower(AgencyPartnerCommissionLedger.entry_reference).like(q),
                func.lower(func.coalesce(AgencyPartnerCommissionLedger.provider_payment_reference, "")).like(q),
                AgencyPartnerCommissionLedger.organization_id.in_(matching_org_ids),
                AgencyPartnerCommissionLedger.partner_id.in_(matching_partner_ids),
            )
        )

    where_clause = and_(*conditions) if conditions else True
    total = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerCommissionLedger.id)).where(where_clause)
            )
        ).scalar_one()
        or 0
    )

    order_expr = desc(AgencyPartnerCommissionLedger.created_at)
    if sort == "oldest":
        order_expr = asc(AgencyPartnerCommissionLedger.created_at)
    elif sort == "highest_amount":
        order_expr = desc(AgencyPartnerCommissionLedger.commission_amount_minor)
    elif sort == "lowest_amount":
        order_expr = asc(AgencyPartnerCommissionLedger.commission_amount_minor)

    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger)
            .where(where_clause)
            .order_by(order_expr, desc(AgencyPartnerCommissionLedger.id))
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    orgs, _, _, _, partners, _ = await _load_context_maps_for_entries_async(db, list(rows))
    app_ids = {p.application_id for p in partners.values() if p.application_id}
    apps_by_id: Dict[uuid.UUID, AgencyPartnerApplication] = {}
    if app_ids:
        res = await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id.in_(list(app_ids))))
        apps_by_id = {a.id: a for a in res.scalars().all()}

    items: List[Dict[str, Any]] = []
    for row in rows:
        org = orgs.get(row.organization_id)
        partner = partners.get(row.partner_id)
        app = apps_by_id.get(partner.application_id) if partner else None
        items.append(
            {
                "id": row.id,
                "entry_reference": row.entry_reference,
                "entry_type": row.entry_type,
                "status": row.status,
                "partner_id": row.partner_id,
                "partner_reference": partner.partner_reference if partner else "UNKNOWN",
                "partner_business_name": app.business_name if app else "Partner",
                "partner_status_at_creation": row.partner_status_at_creation,
                "customer_organization_id": row.organization_id,
                "customer_organization_name": org.name if org else "Customer Organization",
                "attribution_id": row.attribution_id,
                "payment_transaction_id": row.payment_transaction_id,
                "provider": row.provider,
                "provider_payment_reference": row.provider_payment_reference,
                "commission_rate_bps": int(row.commission_rate_bps),
                "rate_percentage_label": _rate_percentage_label(int(row.commission_rate_bps)),
                "eligible_amount_minor": int(row.eligible_amount_minor),
                "eligible_amount_display": format_minor_currency(int(row.eligible_amount_minor), row.currency),
                "commission_amount_minor": int(row.commission_amount_minor),
                "commission_amount_display": format_minor_currency(int(row.commission_amount_minor), row.currency),
                "currency": row.currency,
                "requires_admin_review": bool(row.requires_admin_review),
                "hold_until": row.hold_until,
                "created_at": row.created_at,
            }
        )

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "stats": stats,
    }


async def get_admin_partner_commission_detail_async(
    db: AsyncSession,
    *,
    commission_id: uuid.UUID,
) -> Dict[str, Any]:
    entry = (
        await db.execute(
            select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id == commission_id).limit(1)
        )
    ).scalar_one_or_none()
    if entry is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "COMMISSION_NOT_FOUND", "message": "Commission ledger entry not found."}},
        )

    orgs, attrs, refs, subs, partners, origs = await _load_context_maps_for_entries_async(db, [entry])
    org = orgs.get(entry.organization_id)
    attr = attrs.get(entry.attribution_id)
    ref = refs.get(attr.referral_id) if attr else None
    sub = subs.get(entry.subscription_id) if entry.subscription_id else None
    partner = partners.get(entry.partner_id)
    orig = origs.get(entry.original_ledger_entry_id) if entry.original_ledger_entry_id else None

    partner_app: Optional[AgencyPartnerApplication] = None
    if partner and partner.application_id:
        partner_app = (
            await db.execute(
                select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id).limit(1)
            )
        ).scalar_one_or_none()

    linked_rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger)
            .where(AgencyPartnerCommissionLedger.original_ledger_entry_id == entry.id)
            .order_by(asc(AgencyPartnerCommissionLedger.created_at))
        )
    ).scalars().all()
    net_after_reversals = int(entry.commission_amount_minor) + sum(int(r.commission_amount_minor) for r in linked_rows)

    audit_rows = (
        await db.execute(
            select(AuditLog)
            .where(
                AuditLog.entity_type == "AGENCY_PARTNER_COMMISSION",
                AuditLog.entity_id == str(entry.id),
            )
            .order_by(desc(AuditLog.created_at))
            .limit(50)
        )
    ).scalars().all()
    actor_ids = {a.user_id for a in audit_rows if a.user_id}
    actors: Dict[uuid.UUID, User] = {}
    if actor_ids:
        res = await db.execute(select(User).where(User.id.in_(list(actor_ids))))
        actors = {u.id: u for u in res.scalars().all()}

    meta = entry.calculation_metadata if isinstance(entry.calculation_metadata, dict) else {}
    return {
        "id": entry.id,
        "entry_reference": entry.entry_reference,
        "entry_type": entry.entry_type,
        "status": entry.status,
        "commission_rate_bps": int(entry.commission_rate_bps),
        "rate_percentage_label": _rate_percentage_label(int(entry.commission_rate_bps)),
        "eligible_amount_minor": int(entry.eligible_amount_minor),
        "eligible_amount_display": format_minor_currency(int(entry.eligible_amount_minor), entry.currency),
        "commission_amount_minor": int(entry.commission_amount_minor),
        "commission_amount_display": format_minor_currency(int(entry.commission_amount_minor), entry.currency),
        "net_after_reversals_minor": net_after_reversals,
        "net_after_reversals_display": format_minor_currency(net_after_reversals, entry.currency),
        "currency": entry.currency,
        "partner_id": entry.partner_id,
        "partner_reference": partner.partner_reference if partner else "UNKNOWN",
        "partner_business_name": partner_app.business_name if partner_app else "Partner",
        "partner_status": partner.status if partner else entry.partner_status_at_creation,
        "partner_status_at_creation": entry.partner_status_at_creation,
        "attribution_id": entry.attribution_id,
        "attribution_status": attr.status if attr else "unknown",
        "attributed_at": attr.attributed_at if attr else None,
        "customer_organization_id": entry.organization_id,
        "customer_organization_name": org.name if org else "Customer Organization",
        "customer_website_domain": ref.normalized_website_domain if ref else None,
        "subscription_id": entry.subscription_id,
        "payment_transaction_id": entry.payment_transaction_id,
        "provider": entry.provider,
        "provider_payment_reference": entry.provider_payment_reference,
        "provider_event_reference": entry.provider_event_reference,
        "provider_reversal_reference": entry.provider_reversal_reference,
        "plan_label": (sub.plan.capitalize() if sub and sub.plan else (str(meta.get("plan")).capitalize() if meta.get("plan") else None)),
        "billing_interval": (sub.billing_interval if sub else meta.get("interval")),
        "requires_admin_review": bool(entry.requires_admin_review),
        "hold_until": entry.hold_until,
        "reason": entry.reason,
        "calculation_explanation": _build_calculation_explanation(entry),
        "calculation_breakdown": _sanitize_partner_calculation_breakdown(meta, entry),
        "calculation_metadata": meta,
        "original_entry": (
            {
                "id": orig.id,
                "entry_reference": orig.entry_reference,
                "entry_type": orig.entry_type,
                "status": orig.status,
                "commission_amount_minor": int(orig.commission_amount_minor),
                "commission_amount_display": format_minor_currency(int(orig.commission_amount_minor), orig.currency),
                "currency": orig.currency,
                "reason": orig.reason,
                "created_at": orig.created_at,
            }
            if orig
            else None
        ),
        "linked_entries": [
            {
                "id": r.id,
                "entry_reference": r.entry_reference,
                "entry_type": r.entry_type,
                "status": r.status,
                "commission_amount_minor": int(r.commission_amount_minor),
                "commission_amount_display": format_minor_currency(int(r.commission_amount_minor), r.currency),
                "currency": r.currency,
                "reason": r.reason,
                "created_at": r.created_at,
            }
            for r in linked_rows
        ],
        "audit_history": [
            {
                "id": a.id,
                "action": a.action,
                "actor_id": a.user_id,
                "actor_name": actors[a.user_id].name if a.user_id and a.user_id in actors else None,
                "actor_email": actors[a.user_id].email if a.user_id and a.user_id in actors else None,
                "metadata": a.metadata_json or {},
                "created_at": a.created_at,
            }
            for a in audit_rows
        ],
        "created_at": entry.created_at,
    }
