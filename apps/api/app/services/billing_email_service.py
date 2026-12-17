"""
SiteSecura - Transactional Customer Billing Email Orchestration Service (PAY-5)

Connects verified backend billing lifecycle events (subscription activation, payment receipt,
payment failure, upcoming renewal reminder, cancellation, and refund completion) to the
existing EMAIL-2 / EMAIL-3 / EMAIL-12 transactional email ledger, Resend provider, and Celery
`email` queue without altering payment outcomes or inventing unverified billing details.

Architectural invariants:
1. Billing emails are dispatched strictly AFTER the authoritative billing DB transaction commits.
2. Any email validation, broker, or provider failure is isolated and NEVER rolls back a payment.
3. Duplicate prevention uses deterministic DB-backed `EmailDelivery.idempotency_key` keys so
   webhook replays, checkout+webhook races, session reconciliation, and Celery retries emit at
   most one customer email per verified business event.
4. Recipients are resolved solely from authoritative organization membership records in PostgreSQL.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import get_sync_db
from app.models.billing import Subscription
from app.models.user import Organization, OrganizationMember, User
from app.services.email_dispatch_service import EmailDispatchResult, EmailDispatchService
from app.services.email_templates.templates import (
    format_billing_minor_amount,
    format_billing_plan_display,
    format_billing_provider_display,
)

logger = logging.getLogger(__name__)


@dataclass
class BillingNotificationSpec:
    """Deferred transactional billing email payload dispatched strictly post-commit."""

    template_id: str
    organization_id: uuid.UUID
    event_key: str
    subject: str
    text_summary: str
    template_context: Dict[str, Any] = field(default_factory=dict)


def _ensure_utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_utc_date(dt: Optional[datetime]) -> str:
    return _ensure_utc(dt).strftime("%b %d, %Y (%H:%M UTC)")


def _format_utc_day(dt: Optional[datetime]) -> str:
    return _ensure_utc(dt).strftime("%b %d, %Y")


def resolve_billing_recipient(
    sync_db: Session,
    organization_id: uuid.UUID,
) -> Tuple[Optional[User], Optional[str], Optional[str], Optional[str]]:
    """
    Authoritative billing recipient selection policy (PAY-5I):
      1. `Organization.owner_id` if active with a non-empty email.
      2. Earliest active `OrganizationMember` with role `'owner'`.
      3. Earliest active `OrganizationMember` with role `'admin'`.
      4. Earliest active `User` linked via `User.organization_id == organization_id`.

    Never trusts unverified customer emails supplied in external webhook metadata.
    Returns `(user, email, customer_name, organization_name)`.
    """
    org = sync_db.execute(
        select(Organization).where(Organization.id == organization_id).limit(1)
    ).scalar_one_or_none()
    org_name = (org.name if org and org.name else None)

    if org and org.owner_id:
        owner_user = sync_db.execute(
            select(User).where(
                User.id == org.owner_id,
                User.is_active.is_(True),
            ).limit(1)
        ).scalar_one_or_none()
        if owner_user and owner_user.email and owner_user.email.strip():
            return owner_user, owner_user.email.strip().lower(), (owner_user.name or None), org_name

    for role_name in ("owner", "admin"):
        member_user = sync_db.execute(
            select(User)
            .join(OrganizationMember, OrganizationMember.user_id == User.id)
            .where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.role == role_name,
                User.is_active.is_(True),
            )
            .order_by(OrganizationMember.created_at.asc(), User.created_at.asc(), User.id.asc())
            .limit(1)
        ).scalar_one_or_none()
        if member_user and member_user.email and member_user.email.strip():
            return member_user, member_user.email.strip().lower(), (member_user.name or None), org_name

    fallback_user = sync_db.execute(
        select(User)
        .where(
            User.organization_id == organization_id,
            User.is_active.is_(True),
        )
        .order_by(User.created_at.asc(), User.id.asc())
        .limit(1)
    ).scalar_one_or_none()
    if fallback_user and fallback_user.email and fallback_user.email.strip():
        return fallback_user, fallback_user.email.strip().lower(), (fallback_user.name or None), org_name

    return None, None, None, org_name


def _dispatch_billing_spec_non_blocking(
    spec: BillingNotificationSpec,
    *,
    sync_db: Optional[Session] = None,
    session_factory: Optional[Callable[[], Session]] = None,
) -> Optional[EmailDispatchResult]:
    """
    Enqueues a single billing email asynchronously via `EmailDispatchService` with category `'billing'`.
    Never propagates exceptions so an email/broker failure cannot abort or roll back billing state.
    """
    owns_session = sync_db is None
    db_sess = sync_db if sync_db is not None else (session_factory() if session_factory else get_sync_db())
    if not isinstance(db_sess, Session):
        if owns_session and hasattr(db_sess, "close"):
            db_sess.close()
        return None
    try:
        user_obj, recipient_email, customer_name, org_name = resolve_billing_recipient(
            db_sess, spec.organization_id
        )
        if not recipient_email:
            logger.info(
                "billing_email_metric=skipped_no_recipient template=%s org_id=%s",
                spec.template_id,
                spec.organization_id,
            )
            return None

        ctx = dict(spec.template_context or {})
        if customer_name and not ctx.get("customer_name"):
            ctx["customer_name"] = customer_name
        if org_name and not ctx.get("organization_name"):
            ctx["organization_name"] = org_name

        effective_session_factory = session_factory
        if effective_session_factory is None:
            try:
                bound_engine = db_sess.get_bind()
                if bound_engine is not None:
                    effective_session_factory = sessionmaker(
                        autocommit=False, autoflush=False, bind=bound_engine
                    )
            except Exception:
                effective_session_factory = None

        res = EmailDispatchService.dispatch_email(
            db_sess,
            recipient_email=recipient_email,
            subject=spec.subject,
            text_content=spec.text_summary,
            category="billing",
            scope=spec.template_id,
            event_key=spec.event_key,
            template_id=spec.template_id,
            template_context=ctx,
            organization_id=spec.organization_id,
            user_id=user_obj.id if user_obj else None,
            commit=True,
            post_commit_session_factory=effective_session_factory,
        )
        logger.info(
            "billing_email_metric=dispatched template=%s status=%s enqueued=%s reused=%s org_id=%s",
            spec.template_id,
            res.status,
            res.enqueued,
            res.reused_existing,
            spec.organization_id,
        )
        return res
    except Exception as exc:
        try:
            db_sess.rollback()
        except Exception:
            pass
        logger.warning(
            "billing_email_metric=dispatch_failed template=%s org_id=%s error_type=%s",
            spec.template_id,
            spec.organization_id,
            type(exc).__name__,
        )
        return None
    finally:
        if owns_session:
            db_sess.close()


def dispatch_billing_notifications_batch(
    specs: List[BillingNotificationSpec],
    *,
    sync_db: Optional[Session] = None,
    session_factory: Optional[Callable[[], Session]] = None,
) -> List[Optional[EmailDispatchResult]]:
    """Dispatches collected post-commit billing email notifications safely."""
    results: List[Optional[EmailDispatchResult]] = []
    for spec in specs:
        if spec is None:
            continue
        results.append(
            _dispatch_billing_spec_non_blocking(
                spec,
                sync_db=sync_db,
                session_factory=session_factory,
            )
        )
    return results


def build_subscription_activated_spec(
    *,
    organization_id: uuid.UUID,
    provider: str,
    plan: str,
    interval: str,
    currency: str,
    subscription_ref: str,
    activated_at: Optional[datetime] = None,
    current_period_end: Optional[datetime] = None,
) -> Optional[BillingNotificationSpec]:
    clean_plan = (plan or "").strip().lower()
    clean_ref = (subscription_ref or "").strip()
    if clean_plan in ("", "free") or not clean_ref:
        return None
    clean_provider = (provider or "razorpay").strip().lower()
    clean_interval = (interval or "month").strip().lower()
    clean_curr = (currency or ("inr" if clean_provider == "razorpay" else "usd")).strip().lower()
    plan_label = format_billing_plan_display(clean_plan)
    next_renewal = _format_utc_day(current_period_end) if current_period_end else None

    return BillingNotificationSpec(
        template_id="billing_subscription_activated",
        organization_id=organization_id,
        event_key=f"{clean_provider}:{clean_ref}",
        subject=f"Your SiteSecura {plan_label} Subscription Is Active",
        text_summary=f"Your SiteSecura {plan_label} subscription is now active.",
        template_context={
            "plan_name": clean_plan,
            "billing_interval": clean_interval,
            "currency": clean_curr,
            "activation_date": _format_utc_date(activated_at),
            "provider": clean_provider,
            "next_renewal_date": next_renewal,
        },
    )


def build_payment_success_spec(
    *,
    organization_id: uuid.UUID,
    provider: str,
    plan: Optional[str],
    amount_minor: Optional[int],
    currency: Optional[str],
    payment_id: Optional[str],
    paid_at: Optional[datetime] = None,
    billing_interval: Optional[str] = None,
    invoice_url: Optional[str] = None,
) -> Optional[BillingNotificationSpec]:
    clean_pay_id = (payment_id or "").strip()
    if not clean_pay_id or amount_minor is None or isinstance(amount_minor, bool) or int(amount_minor) < 0:
        return None
    clean_provider = (provider or "razorpay").strip().lower()
    clean_plan = (plan or "basic").strip().lower()
    clean_curr = (currency or ("inr" if clean_provider == "razorpay" else "usd")).strip().lower()
    amount_display = format_billing_minor_amount(int(amount_minor), clean_curr) or ""
    plan_label = format_billing_plan_display(clean_plan)

    return BillingNotificationSpec(
        template_id="billing_payment_success",
        organization_id=organization_id,
        event_key=f"{clean_provider}:{clean_pay_id}",
        subject=f"Payment Receipt: {amount_display} for SiteSecura {plan_label}",
        text_summary=f"Payment of {amount_display} confirmed for SiteSecura {plan_label}.",
        template_context={
            "plan_name": clean_plan,
            "amount_minor": int(amount_minor),
            "currency": clean_curr,
            "transaction_date": _format_utc_date(paid_at),
            "provider": clean_provider,
            "billing_interval": billing_interval,
            "payment_reference": clean_pay_id,
            "invoice_url": invoice_url,
        },
    )


def build_payment_failed_spec(
    *,
    organization_id: uuid.UUID,
    provider: str,
    plan: Optional[str],
    failure_ref: str,
    failed_at: Optional[datetime] = None,
    subscription_status: str = "past_due",
    amount_minor: Optional[int] = None,
    currency: Optional[str] = None,
) -> Optional[BillingNotificationSpec]:
    clean_ref = (failure_ref or "").strip()
    if not clean_ref:
        return None
    clean_provider = (provider or "razorpay").strip().lower()
    clean_plan = (plan or "basic").strip().lower()
    clean_curr = (currency or ("inr" if clean_provider == "razorpay" else "usd")).strip().lower()
    plan_label = format_billing_plan_display(clean_plan)
    safe_amount = (
        int(amount_minor)
        if amount_minor is not None and not isinstance(amount_minor, bool) and int(amount_minor) > 0
        else None
    )

    return BillingNotificationSpec(
        template_id="billing_payment_failed",
        organization_id=organization_id,
        event_key=f"{clean_provider}:{clean_ref}",
        subject=f"Action Required: SiteSecura {plan_label} Payment Was Not Completed",
        text_summary=f"A payment attempt for SiteSecura {plan_label} was not completed.",
        template_context={
            "plan_name": clean_plan,
            "failed_date": _format_utc_date(failed_at),
            "provider": clean_provider,
            "subscription_status": (subscription_status or "past_due").strip().lower(),
            "amount_minor": safe_amount,
            "currency": clean_curr,
        },
    )


def build_subscription_canceled_spec(
    *,
    organization_id: uuid.UUID,
    provider: str,
    plan: Optional[str],
    subscription_ref: str,
    cancellation_mode: str,
    confirmation_at: Optional[datetime] = None,
    access_end_at: Optional[datetime] = None,
) -> Optional[BillingNotificationSpec]:
    clean_ref = (subscription_ref or "").strip()
    if not clean_ref:
        return None
    clean_provider = (provider or "razorpay").strip().lower()
    clean_plan = (plan or "basic").strip().lower()
    if clean_plan == "free":
        clean_plan = "paid plan"
    clean_mode = (cancellation_mode or "scheduled_period_end").strip().lower()
    if clean_mode == "scheduled_period_end":
        period_token = _ensure_utc(access_end_at).date().isoformat() if access_end_at else "current"
        evt_key = f"{clean_provider}:{clean_ref}:scheduled:{period_token}"
    elif clean_mode == "expired":
        evt_key = f"{clean_provider}:{clean_ref}:expired"
    elif clean_mode == "requested":
        evt_key = f"{clean_provider}:{clean_ref}:requested"
    else:
        evt_key = f"{clean_provider}:{clean_ref}:canceled"

    plan_label = format_billing_plan_display(clean_plan)
    return BillingNotificationSpec(
        template_id="billing_subscription_canceled",
        organization_id=organization_id,
        event_key=evt_key,
        subject=f"SiteSecura {plan_label} Subscription Update",
        text_summary=f"Your SiteSecura {plan_label} cancellation status has been updated.",
        template_context={
            "plan_name": clean_plan,
            "confirmation_date": _format_utc_date(confirmation_at),
            "cancellation_mode": clean_mode,
            "provider": clean_provider,
            "access_end_date": _format_utc_day(access_end_at) if access_end_at else None,
        },
    )


def build_refund_processed_spec(
    *,
    organization_id: uuid.UUID,
    provider: str,
    refund_amount_minor: Optional[int],
    currency: Optional[str],
    refund_id: Optional[str],
    payment_id: Optional[str] = None,
    is_partial: bool = False,
    refunded_at: Optional[datetime] = None,
) -> Optional[BillingNotificationSpec]:
    clean_refund_id = (refund_id or "").strip()
    if (
        not clean_refund_id
        or refund_amount_minor is None
        or isinstance(refund_amount_minor, bool)
        or int(refund_amount_minor) <= 0
    ):
        return None
    clean_provider = (provider or "razorpay").strip().lower()
    clean_curr = (currency or ("inr" if clean_provider == "razorpay" else "usd")).strip().lower()
    amt_display = format_billing_minor_amount(int(refund_amount_minor), clean_curr) or ""

    return BillingNotificationSpec(
        template_id="billing_refund_processed",
        organization_id=organization_id,
        event_key=f"{clean_provider}:{clean_refund_id}",
        subject=f"Refund Processed: {amt_display} via SiteSecura",
        text_summary=f"Your refund of {amt_display} via {format_billing_provider_display(clean_provider)} has been processed.",
        template_context={
            "refund_amount_minor": int(refund_amount_minor),
            "currency": clean_curr,
            "refund_date": _format_utc_date(refunded_at),
            "provider": clean_provider,
            "original_payment_reference": payment_id,
            "refund_reference": clean_refund_id,
            "is_partial": bool(is_partial),
        },
    )


def dispatch_upcoming_renewal_reminders_sync(
    sync_db: Session,
    *,
    now: Optional[datetime] = None,
    reminder_days: Optional[int] = None,
    session_factory: Optional[Callable[[], Session]] = None,
) -> Dict[str, Any]:
    """
    Identifies eligible active paid subscriptions approaching renewal in UTC and queues
    at most one `billing_renewal_reminder` email per billing period end date.

    Operational policy (PAY-5G):
    - Eligible: status == 'active', plan != 'free', cancel_at_period_end is False,
      provider in ('razorpay', 'dodo', 'stripe'), and `current_period_end` falls in
      `(now_utc, now_utc + timedelta(days=lead_days)]`.
    - Skips subscriptions already renewed/paid within 24h of period_end.
    - Expected renewal amount is included ONLY from verified positive `sub.amount_cents`;
      never fabricates prices or renewal dates.
    """
    now_utc = _ensure_utc(now)
    lead_days = (
        int(reminder_days)
        if reminder_days is not None
        else int(getattr(settings, "BILLING_RENEWAL_REMINDER_DAYS", 3) or 3)
    )
    lead_days = max(1, min(30, lead_days))
    horizon_utc = now_utc + timedelta(days=lead_days)

    subs = list(
        sync_db.execute(
            select(Subscription).where(
                Subscription.status == "active",
                Subscription.plan != "free",
                Subscription.cancel_at_period_end.is_(False),
                Subscription.provider.in_(("razorpay", "dodo", "stripe")),
                Subscription.current_period_end.is_not(None),
            )
        ).scalars().all()
    )

    checked = len(subs)
    eligible = 0
    queued = 0
    reused = 0
    skipped = 0

    for sub in subs:
        period_end = _ensure_utc(sub.current_period_end)
        if period_end <= now_utc or period_end > horizon_utc:
            continue

        # Guard against stale reminders when a renewal payment was already processed close to period_end
        if sub.last_payment_succeeded_at is not None:
            last_paid = _ensure_utc(sub.last_payment_succeeded_at)
            if last_paid >= period_end - timedelta(hours=24):
                skipped += 1
                continue

        eligible += 1
        period_day_iso = period_end.date().isoformat()
        curr = (sub.currency or ("inr" if sub.provider == "razorpay" else "usd")).strip().lower()
        if curr not in ("inr", "usd"):
            curr = "inr" if sub.provider == "razorpay" else "usd"
        expected_amt = (
            int(sub.amount_cents)
            if sub.amount_cents is not None and not isinstance(sub.amount_cents, bool) and int(sub.amount_cents) > 0
            else None
        )
        plan_label = format_billing_plan_display(sub.plan)
        ren_date_display = _format_utc_day(period_end)

        spec = BillingNotificationSpec(
            template_id="billing_renewal_reminder",
            organization_id=sub.organization_id,
            event_key=f"sub:{sub.id}:period_end:{period_day_iso}",
            subject=f"Upcoming Renewal Notice: SiteSecura {plan_label} ({ren_date_display})",
            text_summary=f"Your SiteSecura {plan_label} subscription is scheduled to renew on {ren_date_display}.",
            template_context={
                "plan_name": sub.plan,
                "billing_interval": sub.billing_interval or "month",
                "renewal_date": ren_date_display,
                "currency": curr,
                "provider": sub.provider,
                "expected_amount_minor": expected_amt,
            },
        )
        res = _dispatch_billing_spec_non_blocking(
            spec,
            sync_db=sync_db,
            session_factory=session_factory,
        )
        if res is None:
            skipped += 1
        elif res.reused_existing or str(res.status).startswith("duplicate_"):
            reused += 1
        elif res.enqueued or res.status in ("queued", "pending_broker_recovery"):
            queued += 1
        else:
            skipped += 1

    return {
        "status": "completed",
        "checked": checked,
        "eligible": eligible,
        "queued": queued,
        "reused_duplicate": reused,
        "skipped": skipped,
        "reminder_days": lead_days,
        "as_of_utc": now_utc.isoformat(),
    }
