"""
SiteSecura - Partner Monthly Payout Settlement & Lifecycle Service (Phase 1G)

Manages:
- Authoritative commission ledger eligibility evaluation & safe hold policy enforcement
- Strict INR vs USD currency isolation & optional threshold evaluation
- Read-only settlement preview with explicit exclusion reasons
- Concurrency-safe batch creation (`AgencyPartnerPayoutBatch`, `AgencyPartnerPayout`, `AgencyPartnerPayoutItem`)
- Explicit state machine (`draft -> pending_review -> approved -> processing -> paid` + `rejected`, `failed`, `cancelled`, `on_hold`)
- Partner scoped summary, history, detail & clear financial status explanations
- Post-commit idempotent payout email notifications
"""
from __future__ import annotations

import logging
import math
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, asc, desc, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.alert import AuditLog
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerCommissionLedger,
    AgencyPartnerPayout,
    AgencyPartnerPayoutBatch,
    AgencyPartnerPayoutItem,
    AgencyPartnerPayoutProfile,
    PARTNER_PAYOUT_STATUSES,
)
from app.models.user import User
from app.services.audit_service import record_audit_event
from app.services.email_dispatch_service import EmailDispatchService
from app.services.partner_commission_service import format_minor_currency
from app.services.partner_payout_profile_service import format_masked_destination_from_profile

logger = logging.getLogger(__name__)

PAYOUT_STATUS_EXPLANATIONS: Dict[str, str] = {
    "draft": "Included in a settlement draft not yet submitted for administrative review.",
    "pending_review": "Included in a payout batch awaiting administrative review and approval.",
    "approved": "Approved for external settlement; approval does not mean transfer has completed.",
    "processing": "External bank/UPI transfer is being handled manually.",
    "paid": "SiteSecura has recorded a completed external transfer with payment reference.",
    "rejected": "Rejected during review; included commission entries were released.",
    "failed": "External transfer failed or returned; held pending administrator review.",
    "cancelled": "Settlement was cancelled prior to transfer; included commission entries were released.",
    "on_hold": "Temporarily placed on hold pending administrative review.",
}


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _configured_threshold_minor(currency: str) -> Optional[int]:
    return settings.get_valid_partner_payout_threshold_minor(currency)


def _assert_payout_policy_configured(currency: str) -> Tuple[int, int]:
    """
    Fail-closed guard requiring valid PARTNER_COMMISSION_HOLD_DAYS and a valid currency
    minimum payout threshold before creating a settlement batch.
    """
    curr_norm = (currency or "").strip().lower()
    errors, _ = settings.validate_partner_payout_policy_configuration(currency=curr_norm, strict=False)
    hold_days = settings.get_valid_partner_commission_hold_days()
    thresh_minor = _configured_threshold_minor(curr_norm)
    if errors or hold_days is None or thresh_minor is None:
        msg = "; ".join(errors) if errors else f"Partner payout policy is not configured for {curr_norm.upper()}."
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "PAYOUT_POLICY_NOT_CONFIGURED",
                    "message": msg,
                }
            },
        )
    return hold_days, thresh_minor


async def _generate_unique_batch_ref(db: AsyncSession, now: datetime) -> str:
    year = now.strftime("%Y")
    for _ in range(10):
        cand = f"PBAT-{year}-{secrets.token_hex(4).upper()}"
        exists = (
            await db.execute(
                select(AgencyPartnerPayoutBatch.id).where(AgencyPartnerPayoutBatch.batch_reference == cand)
            )
        ).scalar_one_or_none()
        if exists is None:
            return cand
    return f"PBAT-{year}-{uuid.uuid4().hex[:8].upper()}"


async def _generate_unique_payout_ref(db: AsyncSession, now: datetime) -> str:
    year = now.strftime("%Y")
    for _ in range(10):
        cand = f"PAYOUT-{year}-{secrets.token_hex(4).upper()}"
        exists = (
            await db.execute(
                select(AgencyPartnerPayout.id).where(AgencyPartnerPayout.payout_reference == cand)
            )
        ).scalar_one_or_none()
        if exists is None:
            return cand
    return f"PAYOUT-{year}-{uuid.uuid4().hex[:8].upper()}"


def _evaluate_entry_eligibility(
    entry: AgencyPartnerCommissionLedger,
    *,
    active_claimed_entry_ids: set[uuid.UUID],
    now_utc: datetime,
    include_pending_if_no_hold_policy: bool = False,
    original_entry: Optional[AgencyPartnerCommissionLedger] = None,
) -> Tuple[bool, str, str]:
    """
    Determines whether a commission ledger entry is strictly eligible for settlement.
    Missing hold policy (`PARTNER_COMMISSION_HOLD_DAYS is None` + `status == 'pending'`)
    never silently makes commissions payable.
    Negative reversal/adjustment rows net strictly against unsettled, non-reversed original entries.
    """
    if entry.id in active_claimed_entry_ids:
        return False, "already_assigned_to_payout", "Entry is already assigned to another active or settled payout."
    if entry.status in ("voided", "settled"):
        return False, f"status_{entry.status}", f"Commission entry status '{entry.status}' cannot be settled."
    if entry.requires_admin_review:
        return False, "held_or_review_required", "Commission entry is currently on hold or flagged for admin review."

    # Negative adjustments/reversals against currently unpaid entries inside the period can net
    # against partial-refunded/adjusted earnings once their parent entry is itself eligible.
    is_netting_reversal = entry.entry_type in ("refund_reversal", "chargeback_reversal") or (
        entry.entry_type == "adjustment" and int(entry.commission_amount_minor) < 0
    )
    if is_netting_reversal:
        if original_entry is not None:
            if original_entry.status == "settled":
                return (
                    False,
                    "post_payout_reversal_requires_review",
                    "Reversal applies to a commission already settled in an earlier payout; requires separate admin recovery review.",
                )
            if original_entry.status in ("reversed", "voided"):
                return (
                    False,
                    f"reversal_of_already_{original_entry.status}_entry",
                    f"Original commission entry is already '{original_entry.status}' and excluded from settlement.",
                )
            orig_ok, _, _ = _evaluate_entry_eligibility(
                original_entry,
                active_claimed_entry_ids=active_claimed_entry_ids,
                now_utc=now_utc,
                include_pending_if_no_hold_policy=include_pending_if_no_hold_policy,
            )
            if not orig_ok:
                return (
                    False,
                    "reversal_parent_not_yet_eligible",
                    "Reversal waits until its original commission entry becomes eligible for settlement.",
                )
        return True, "netting_reversal_or_adjustment", "Eligible netting reversal/adjustment for unsettled period."

    if entry.status == "reversed":
        return False, "status_reversed", "Commission entry status 'reversed' cannot be settled."
    if entry.status == "held":
        return False, "held_or_review_required", "Commission entry is currently on hold or flagged for admin review."

    hold_until = _ensure_utc(entry.hold_until)
    if hold_until is not None and hold_until > now_utc:
        return False, "future_hold_until", f"Commission hold period has not elapsed until {hold_until.isoformat()}."

    if entry.status == "eligible":
        return True, "eligible", "Explicitly marked eligible."

    if entry.status == "pending":
        if hold_until is not None and hold_until <= now_utc:
            return True, "hold_window_elapsed", "Configured hold_until timestamp has passed."
        hold_days = settings.get_valid_partner_commission_hold_days()
        if hold_days is not None:
            created_utc = _ensure_utc(entry.created_at) or now_utc
            if now_utc >= created_utc + timedelta(days=int(hold_days)):
                return True, "hold_policy_satisfied", f"Hold period of {hold_days} days has elapsed."
            return False, "hold_period_not_elapsed", f"Hold period of {hold_days} days has not yet elapsed."
        return (
            False,
            "hold_policy_unresolved_or_pending",
            "Pending entry cannot be settled while PARTNER_COMMISSION_HOLD_DAYS is unconfigured or invalid.",
        )

    if entry.status == "adjusted":
        hold_days = settings.get_valid_partner_commission_hold_days()
        if hold_until is not None and hold_until <= now_utc:
            return True, "adjusted_hold_elapsed", "Adjusted entry hold window elapsed."
        if hold_days is not None:
            created_utc = _ensure_utc(entry.created_at) or now_utc
            if now_utc >= created_utc + timedelta(days=int(hold_days)):
                return True, "adjusted_hold_satisfied", "Adjusted entry satisfied hold period."
        return (
            False,
            "adjusted_requires_eligibility",
            "Partially adjusted entry must satisfy hold policy or be marked eligible before payout.",
        )

    return False, "ineligible_status", f"Status '{entry.status}' is not eligible for payout."


async def _collect_settlement_plan_async(
    db: AsyncSession,
    *,
    currency: str,
    period_start: datetime,
    period_end: datetime,
    partner_id: Optional[uuid.UUID] = None,
    lock_entries: bool = False,
    include_pending_if_no_hold_policy: bool = False,
) -> Dict[str, Any]:
    curr = (currency or "").strip().lower()
    p_start = _ensure_utc(period_start)
    p_end = _ensure_utc(period_end)
    if p_start is None or p_end is None or p_end <= p_start:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_SETTLEMENT_PERIOD",
                    "message": "settlement_period_end must be strictly after settlement_period_start.",
                }
            },
        )

    now_utc = _utc_now()
    entry_stmt = (
        select(AgencyPartnerCommissionLedger)
        .where(
            func.lower(AgencyPartnerCommissionLedger.currency) == curr,
            AgencyPartnerCommissionLedger.created_at >= p_start,
            AgencyPartnerCommissionLedger.created_at <= p_end,
        )
        .order_by(asc(AgencyPartnerCommissionLedger.created_at), asc(AgencyPartnerCommissionLedger.id))
    )
    if partner_id is not None:
        entry_stmt = entry_stmt.where(AgencyPartnerCommissionLedger.partner_id == partner_id)

    bind = db.get_bind()
    if lock_entries and bind is not None and bind.dialect.name == "postgresql":
        entry_stmt = entry_stmt.with_for_update()

    entries = (await db.execute(entry_stmt)).scalars().all()

    entry_ids = [e.id for e in entries]
    active_claimed_ids: set[uuid.UUID] = set()
    if entry_ids:
        claimed_rows = (
            await db.execute(
                select(AgencyPartnerPayoutItem.commission_ledger_entry_id).where(
                    AgencyPartnerPayoutItem.commission_ledger_entry_id.in_(entry_ids),
                    AgencyPartnerPayoutItem.is_released.is_(False),
                )
            )
        ).scalars().all()
        active_claimed_ids = set(claimed_rows)

    # Load parent entries for any reversal/adjustment rows so netting handles settled/reversed/held parents accurately
    orig_ids = list({e.original_ledger_entry_id for e in entries if e.original_ledger_entry_id})
    orig_by_id: Dict[uuid.UUID, AgencyPartnerCommissionLedger] = {}
    settled_orig_ids: set[uuid.UUID] = set()
    if orig_ids:
        orig_rows = (
            await db.execute(
                select(AgencyPartnerCommissionLedger).where(
                    AgencyPartnerCommissionLedger.id.in_(orig_ids),
                )
            )
        ).scalars().all()
        for orow in orig_rows:
            orig_by_id[orow.id] = orow
            if orow.status == "settled":
                settled_orig_ids.add(orow.id)

    all_partner_ids = list({e.partner_id for e in entries})
    partners: Dict[uuid.UUID, AgencyPartner] = {}
    apps: Dict[uuid.UUID, AgencyPartnerApplication] = {}
    profiles_by_partner: Dict[uuid.UUID, List[AgencyPartnerPayoutProfile]] = {}

    if all_partner_ids:
        p_rows = (await db.execute(select(AgencyPartner).where(AgencyPartner.id.in_(all_partner_ids)))).scalars().all()
        partners = {p.id: p for p in p_rows}
        app_ids = [p.application_id for p in p_rows if p.application_id]
        if app_ids:
            a_rows = (
                await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id.in_(app_ids)))
            ).scalars().all()
            apps = {a.id: a for a in a_rows}
        prof_rows = (
            await db.execute(
                select(AgencyPartnerPayoutProfile)
                .where(
                    AgencyPartnerPayoutProfile.partner_id.in_(all_partner_ids),
                    AgencyPartnerPayoutProfile.currency == curr,
                    AgencyPartnerPayoutProfile.is_active.is_(True),
                )
                .order_by(desc(AgencyPartnerPayoutProfile.is_default), desc(AgencyPartnerPayoutProfile.created_at))
            )
        ).scalars().all()
        for prof in prof_rows:
            profiles_by_partner.setdefault(prof.partner_id, []).append(prof)

    grouped_entries: Dict[uuid.UUID, List[AgencyPartnerCommissionLedger]] = {}
    excluded_items: List[Dict[str, Any]] = []

    for entry in entries:
        p = partners.get(entry.partner_id)
        app_row = apps.get(p.application_id) if p else None
        p_ref = p.partner_reference if p else "UNKNOWN"
        p_name = app_row.business_name if app_row else "Partner"

        if entry.original_ledger_entry_id and entry.original_ledger_entry_id in settled_orig_ids and entry.commission_amount_minor < 0:
            excluded_items.append(
                {
                    "partner_id": entry.partner_id,
                    "partner_reference": p_ref,
                    "partner_business_name": p_name,
                    "commission_entry_id": entry.id,
                    "commission_reference": entry.entry_reference,
                    "amount_minor": int(entry.commission_amount_minor),
                    "amount_display": format_minor_currency(int(entry.commission_amount_minor), curr),
                    "currency": curr,
                    "reason_code": "post_payout_reversal_requires_review",
                    "reason_detail": "Reversal applies to a commission already settled in an earlier payout; requires separate admin recovery review.",
                }
            )
            continue

        ok, code, detail = _evaluate_entry_eligibility(
            entry,
            active_claimed_entry_ids=active_claimed_ids,
            now_utc=now_utc,
            include_pending_if_no_hold_policy=include_pending_if_no_hold_policy,
            original_entry=orig_by_id.get(entry.original_ledger_entry_id) if entry.original_ledger_entry_id else None,
        )
        if not ok:
            excluded_items.append(
                {
                    "partner_id": entry.partner_id,
                    "partner_reference": p_ref,
                    "partner_business_name": p_name,
                    "commission_entry_id": entry.id,
                    "commission_reference": entry.entry_reference,
                    "amount_minor": int(entry.commission_amount_minor),
                    "amount_display": format_minor_currency(int(entry.commission_amount_minor), curr),
                    "currency": curr,
                    "reason_code": code,
                    "reason_detail": detail,
                }
            )
            continue

        grouped_entries.setdefault(entry.partner_id, []).append(entry)

    threshold_minor = _configured_threshold_minor(curr)
    require_verified = bool(settings.PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE)
    included_groups: List[Dict[str, Any]] = []

    for pid, p_entries in grouped_entries.items():
        p = partners.get(pid)
        app_row = apps.get(p.application_id) if p else None
        p_ref = p.partner_reference if p else "UNKNOWN"
        p_name = app_row.business_name if app_row else "Partner"

        if not p or p.status != "active":
            for e in p_entries:
                excluded_items.append(
                    {
                        "partner_id": pid,
                        "partner_reference": p_ref,
                        "partner_business_name": p_name,
                        "commission_entry_id": e.id,
                        "commission_reference": e.entry_reference,
                        "amount_minor": int(e.commission_amount_minor),
                        "amount_display": format_minor_currency(int(e.commission_amount_minor), curr),
                        "currency": curr,
                        "reason_code": "partner_not_active",
                        "reason_detail": f"Partner status is '{p.status if p else 'missing'}'; active status is required for settlement.",
                    }
                )
            continue

        # Must also have no active non-rejected/non-cancelled payout already in the exact same period & currency
        existing_period_payout = (
            await db.execute(
                select(AgencyPartnerPayout.id).where(
                    AgencyPartnerPayout.partner_id == pid,
                    AgencyPartnerPayout.currency == curr,
                    AgencyPartnerPayout.settlement_period_start == p_start,
                    AgencyPartnerPayout.settlement_period_end == p_end,
                    AgencyPartnerPayout.status.notin_(("rejected", "cancelled")),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if existing_period_payout is not None:
            for e in p_entries:
                excluded_items.append(
                    {
                        "partner_id": pid,
                        "partner_reference": p_ref,
                        "partner_business_name": p_name,
                        "commission_entry_id": e.id,
                        "commission_reference": e.entry_reference,
                        "amount_minor": int(e.commission_amount_minor),
                        "amount_display": format_minor_currency(int(e.commission_amount_minor), curr),
                        "currency": curr,
                        "reason_code": "duplicate_period_payout",
                        "reason_detail": "Partner already has an active payout for this currency and settlement period.",
                    }
                )
            continue

        cands = profiles_by_partner.get(pid, [])
        selected_profile: Optional[AgencyPartnerPayoutProfile] = None
        if require_verified:
            verified_cands = [prof for prof in cands if prof.verification_status == "verified"]
            selected_profile = verified_cands[0] if verified_cands else None
        else:
            selected_profile = cands[0] if cands else None

        if selected_profile is None:
            if not cands:
                reason_code = "missing_payout_profile"
                reason_detail = f"Partner has no active {curr.upper()} payout profile submitted."
            else:
                reason_code = "unverified_payout_profile"
                reason_detail = f"Partner's {curr.upper()} payout profile is currently '{cands[0].verification_status}' and requires verification."
            for e in p_entries:
                excluded_items.append(
                    {
                        "partner_id": pid,
                        "partner_reference": p_ref,
                        "partner_business_name": p_name,
                        "commission_entry_id": e.id,
                        "commission_reference": e.entry_reference,
                        "amount_minor": int(e.commission_amount_minor),
                        "amount_display": format_minor_currency(int(e.commission_amount_minor), curr),
                        "currency": curr,
                        "reason_code": reason_code,
                        "reason_detail": reason_detail,
                    }
                )
            continue

        gross_minor = sum(int(e.commission_amount_minor) for e in p_entries if e.entry_type in ("first_payment", "recurring_payment"))
        reversal_minor = sum(
            abs(int(e.commission_amount_minor))
            for e in p_entries
            if e.entry_type in ("refund_reversal", "chargeback_reversal")
        )
        adjustment_minor = sum(int(e.commission_amount_minor) for e in p_entries if e.entry_type == "adjustment")
        net_minor = gross_minor - reversal_minor + adjustment_minor

        if net_minor <= 0:
            for e in p_entries:
                excluded_items.append(
                    {
                        "partner_id": pid,
                        "partner_reference": p_ref,
                        "partner_business_name": p_name,
                        "commission_entry_id": e.id,
                        "commission_reference": e.entry_reference,
                        "amount_minor": int(e.commission_amount_minor),
                        "amount_display": format_minor_currency(int(e.commission_amount_minor), curr),
                        "currency": curr,
                        "reason_code": "net_amount_not_positive",
                        "reason_detail": f"Net settlement total ({format_minor_currency(net_minor, curr)}) is zero or negative after reversals.",
                    }
                )
            continue

        if threshold_minor is not None and net_minor < threshold_minor:
            for e in p_entries:
                excluded_items.append(
                    {
                        "partner_id": pid,
                        "partner_reference": p_ref,
                        "partner_business_name": p_name,
                        "commission_entry_id": e.id,
                        "commission_reference": e.entry_reference,
                        "amount_minor": int(e.commission_amount_minor),
                        "amount_display": format_minor_currency(int(e.commission_amount_minor), curr),
                        "currency": curr,
                        "reason_code": "below_minimum_threshold",
                        "reason_detail": (
                            f"Net total {format_minor_currency(net_minor, curr)} is below configured threshold "
                            f"{format_minor_currency(threshold_minor, curr)}."
                        ),
                    }
                )
            continue

        included_groups.append(
            {
                "partner": p,
                "partner_reference": p_ref,
                "partner_business_name": p_name,
                "profile": selected_profile,
                "entries": p_entries,
                "gross_commission_amount_minor": gross_minor,
                "reversal_amount_minor": reversal_minor,
                "adjustment_amount_minor": adjustment_minor,
                "net_payout_amount_minor": net_minor,
            }
        )

    return {
        "currency": curr,
        "period_start": p_start,
        "period_end": p_end,
        "threshold_minor": threshold_minor,
        "require_verified_profile": require_verified,
        "included_groups": included_groups,
        "excluded_items": excluded_items,
    }


async def preview_payout_batch_async(
    db: AsyncSession,
    *,
    payload: Any,
) -> Dict[str, Any]:
    plan = await _collect_settlement_plan_async(
        db,
        currency=payload.currency,
        period_start=payload.settlement_period_start,
        period_end=payload.settlement_period_end,
        partner_id=payload.partner_id,
        lock_entries=False,
        include_pending_if_no_hold_policy=bool(getattr(payload, "include_pending_if_no_hold_policy", False)),
    )
    curr = plan["currency"]
    included_partners: List[Dict[str, Any]] = []
    total_entries = 0
    total_minor = 0

    for grp in plan["included_groups"]:
        prof: AgencyPartnerPayoutProfile = grp["profile"]
        entries: List[AgencyPartnerCommissionLedger] = grp["entries"]
        net = grp["net_payout_amount_minor"]
        total_entries += len(entries)
        total_minor += net
        included_partners.append(
            {
                "partner_id": grp["partner"].id,
                "partner_reference": grp["partner_reference"],
                "partner_business_name": grp["partner_business_name"],
                "payout_profile_id": prof.id,
                "payout_profile_reference": prof.profile_reference,
                "masked_destination": format_masked_destination_from_profile(prof),
                "verification_status": prof.verification_status,
                "entry_count": len(entries),
                "gross_commission_amount_minor": grp["gross_commission_amount_minor"],
                "reversal_amount_minor": grp["reversal_amount_minor"],
                "adjustment_amount_minor": grp["adjustment_amount_minor"],
                "net_payout_amount_minor": net,
                "net_payout_display": format_minor_currency(net, curr),
                "commission_references": [e.entry_reference for e in entries],
            }
        )

    thresh = plan["threshold_minor"]
    policy_errors, _ = settings.validate_partner_payout_policy_configuration(currency=curr, strict=False)
    return {
        "currency": curr,
        "settlement_period_start": plan["period_start"],
        "settlement_period_end": plan["period_end"],
        "eligible_partner_count": len(included_partners),
        "eligible_entry_count": total_entries,
        "total_payout_amount_minor": total_minor,
        "total_payout_display": format_minor_currency(total_minor, curr),
        "minimum_threshold_minor": thresh,
        "minimum_threshold_display": format_minor_currency(thresh, curr) if thresh is not None else None,
        "hold_days_configured": settings.get_valid_partner_commission_hold_days(),
        "policy_ready": len(policy_errors) == 0,
        "policy_warnings": policy_errors,
        "require_verified_profile": plan["require_verified_profile"],
        "included_partners": included_partners,
        "excluded_items": plan["excluded_items"],
    }


def _dispatch_payout_email_sync(
    sync_db,
    *,
    template_id: str,
    partner_email: str,
    partner_name: str,
    partner_user_id: Optional[uuid.UUID],
    event_key: str,
    template_context: Dict[str, Any],
) -> str:
    if not partner_email:
        return "skipped"
    try:
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=partner_email.strip().lower(),
            subject="SiteSecura Partner Payout Update",
            text_content=f"Partner payout update ({template_context.get('payout_reference', '')}).",
            category="support",
            scope=template_id,
            event_key=event_key,
            template_id=template_id,
            template_context={**template_context, "partner_name": partner_name},
            user_id=partner_user_id,
            organization_id=None,
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
        return "queued" if enqueued else "deferred"
    except Exception as exc:
        logger.warning("payout_email_failed template=%s error=%s", template_id, type(exc).__name__)
        return "deferred"


def _serialize_payout_item_summary(
    payout: AgencyPartnerPayout,
    *,
    batch_ref: Optional[str] = None,
) -> Dict[str, Any]:
    curr = payout.currency
    return {
        "id": payout.id,
        "payout_reference": payout.payout_reference,
        "batch_id": payout.batch_id,
        "batch_reference": batch_ref,
        "currency": curr,
        "status": payout.status,
        "status_explanation": PAYOUT_STATUS_EXPLANATIONS.get(payout.status, payout.status),
        "payout_method_snapshot": payout.payout_method_snapshot,
        "masked_destination_snapshot": payout.masked_destination_snapshot,
        "gross_commission_amount_minor": int(payout.gross_commission_amount_minor),
        "gross_commission_display": format_minor_currency(int(payout.gross_commission_amount_minor), curr),
        "reversal_amount_minor": int(payout.reversal_amount_minor),
        "reversal_display": format_minor_currency(int(payout.reversal_amount_minor), curr),
        "adjustment_amount_minor": int(payout.adjustment_amount_minor),
        "adjustment_display": format_minor_currency(int(payout.adjustment_amount_minor), curr),
        "net_payout_amount_minor": int(payout.net_payout_amount_minor),
        "net_payout_display": format_minor_currency(int(payout.net_payout_amount_minor), curr),
        "entry_count": int(payout.entry_count),
        "settlement_period_start": payout.settlement_period_start,
        "settlement_period_end": payout.settlement_period_end,
        "paid_at": payout.paid_at,
        "external_payment_reference": payout.external_payment_reference,
        "created_at": payout.created_at,
    }


def _build_payout_timeline(payout: AgencyPartnerPayout) -> List[Dict[str, Any]]:
    timeline: List[Dict[str, Any]] = [
        {
            "event_key": "created",
            "label": "Payout Draft Generated",
            "timestamp": payout.created_at,
            "detail": f"Created for {payout.entry_count} commission entries.",
        }
    ]
    if payout.submitted_at:
        timeline.append(
            {
                "event_key": "submitted",
                "label": "Submitted For Review",
                "timestamp": payout.submitted_at,
                "detail": "Commission entries reserved pending admin review.",
            }
        )
    if payout.approved_at:
        timeline.append(
            {
                "event_key": "approved",
                "label": "Approved By Admin",
                "timestamp": payout.approved_at,
                "detail": "Approved for external settlement (transfer not yet executed).",
            }
        )
    if payout.processing_started_at:
        timeline.append(
            {
                "event_key": "processing",
                "label": "External Transfer Initiated",
                "timestamp": payout.processing_started_at,
                "detail": "Administrator started manual external payout processing.",
            }
        )
    if payout.paid_at:
        timeline.append(
            {
                "event_key": "paid",
                "label": "External Transfer Recorded As Paid",
                "timestamp": payout.paid_at,
                "detail": f"Reference: {payout.external_payment_reference or 'Recorded'}",
            }
        )
    if payout.status == "rejected":
        timeline.append(
            {
                "event_key": "rejected",
                "label": "Payout Rejected",
                "timestamp": payout.updated_at,
                "detail": payout.rejection_reason,
            }
        )
    if payout.status == "failed":
        timeline.append(
            {
                "event_key": "failed",
                "label": "External Transfer Failed",
                "timestamp": payout.updated_at,
                "detail": payout.failure_reason,
            }
        )
    if payout.status == "on_hold":
        timeline.append(
            {
                "event_key": "on_hold",
                "label": "Placed On Hold",
                "timestamp": payout.updated_at,
                "detail": payout.hold_reason,
            }
        )
    if payout.status == "cancelled":
        timeline.append(
            {
                "event_key": "cancelled",
                "label": "Payout Cancelled",
                "timestamp": payout.updated_at,
                "detail": "Cancelled before transfer; entries released.",
            }
        )
    return timeline


def _aggregate_currency_payout_summaries(rows: List[AgencyPartnerPayout]) -> List[Dict[str, Any]]:
    by_curr: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        c = (r.currency or "usd").lower()
        b = by_curr.setdefault(
            c,
            {
                "currency": c,
                "total_payouts": 0,
                "paid_count": 0,
                "pending_review_count": 0,
                "approved_count": 0,
                "processing_count": 0,
                "on_hold_count": 0,
                "failed_count": 0,
                "paid_total_minor": 0,
                "pending_review_minor": 0,
                "approved_minor": 0,
                "processing_minor": 0,
                "last_paid_at": None,
            },
        )
        b["total_payouts"] += 1
        amt = int(r.net_payout_amount_minor)
        if r.status == "paid":
            b["paid_count"] += 1
            b["paid_total_minor"] += amt
            if r.paid_at and (b["last_paid_at"] is None or r.paid_at > b["last_paid_at"]):
                b["last_paid_at"] = r.paid_at
        elif r.status == "pending_review":
            b["pending_review_count"] += 1
            b["pending_review_minor"] += amt
        elif r.status == "approved":
            b["approved_count"] += 1
            b["approved_minor"] += amt
        elif r.status == "processing":
            b["processing_count"] += 1
            b["processing_minor"] += amt
        elif r.status == "on_hold":
            b["on_hold_count"] += 1
        elif r.status == "failed":
            b["failed_count"] += 1

    out: List[Dict[str, Any]] = []
    for c in sorted(by_curr.keys()):
        b = by_curr[c]
        out.append(
            {
                **b,
                "paid_total_display": format_minor_currency(b["paid_total_minor"], c),
                "pending_review_display": format_minor_currency(b["pending_review_minor"], c),
                "approved_display": format_minor_currency(b["approved_minor"], c),
                "processing_display": format_minor_currency(b["processing_minor"], c),
            }
        )
    return out


async def create_payout_batch_async(
    db: AsyncSession,
    *,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    payload: Any,
) -> Dict[str, Any]:
    curr_req = (payload.currency or "").strip().lower()
    _assert_payout_policy_configured(curr_req)
    p_start_req = _ensure_utc(payload.settlement_period_start)
    p_end_req = _ensure_utc(payload.settlement_period_end)
    if p_start_req is not None and p_end_req is not None and p_end_req > p_start_req:
        overlap = (
            await db.execute(
                select(AgencyPartnerPayoutBatch).where(
                    AgencyPartnerPayoutBatch.currency == curr_req,
                    AgencyPartnerPayoutBatch.status != "cancelled",
                    AgencyPartnerPayoutBatch.settlement_period_start < p_end_req,
                    AgencyPartnerPayoutBatch.settlement_period_end > p_start_req,
                ).limit(1)
            )
        ).scalar_one_or_none()
        if overlap is not None:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "OVERLAPPING_PAYOUT_BATCH",
                        "message": f"An active {curr_req.upper()} payout batch ({overlap.batch_reference}) already covers this settlement window.",
                    }
                },
            )

    plan = await _collect_settlement_plan_async(
        db,
        currency=payload.currency,
        period_start=payload.settlement_period_start,
        period_end=payload.settlement_period_end,
        partner_id=payload.partner_id,
        lock_entries=True,
        include_pending_if_no_hold_policy=bool(getattr(payload, "include_pending_if_no_hold_policy", False)),
    )
    curr = plan["currency"]
    p_start = plan["period_start"]
    p_end = plan["period_end"]
    included_groups = plan["included_groups"]

    if not included_groups:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "NO_ELIGIBLE_COMMISSIONS_FOR_SETTLEMENT",
                    "message": "No eligible commissions matched the settlement period, currency, hold policy, and payout-profile requirements.",
                }
            },
        )

    now_utc = _utc_now()
    batch_ref = await _generate_unique_batch_ref(db, now_utc)
    batch_status = "pending_review" if payload.submit_for_review else "draft"
    total_minor = sum(g["net_payout_amount_minor"] for g in included_groups)

    batch = AgencyPartnerPayoutBatch(
        id=uuid.uuid4(),
        batch_reference=batch_ref,
        currency=curr,
        settlement_period_start=p_start,
        settlement_period_end=p_end,
        total_partners=len(included_groups),
        total_payout_amount_minor=total_minor,
        status=batch_status,
        notes=payload.notes,
        created_by_user_id=admin_user.id,
    )
    db.add(batch)

    created_payouts: List[AgencyPartnerPayout] = []
    notify_queue: List[Dict[str, Any]] = []

    try:
        await db.flush()
        for grp in included_groups:
            partner: AgencyPartner = grp["partner"]
            prof: AgencyPartnerPayoutProfile = grp["profile"]
            entries: List[AgencyPartnerCommissionLedger] = grp["entries"]
            payout_ref = await _generate_unique_payout_ref(db, now_utc)
            masked_dest = format_masked_destination_from_profile(prof)

            payout = AgencyPartnerPayout(
                id=uuid.uuid4(),
                payout_reference=payout_ref,
                batch_id=batch.id,
                partner_id=partner.id,
                payout_profile_id=prof.id,
                payout_method_snapshot=prof.payout_method,
                masked_destination_snapshot=masked_dest,
                currency=curr,
                gross_commission_amount_minor=grp["gross_commission_amount_minor"],
                reversal_amount_minor=grp["reversal_amount_minor"],
                adjustment_amount_minor=grp["adjustment_amount_minor"],
                net_payout_amount_minor=grp["net_payout_amount_minor"],
                entry_count=len(entries),
                status=batch_status,
                settlement_period_start=p_start,
                settlement_period_end=p_end,
                minimum_threshold_minor=plan["threshold_minor"],
                created_by_user_id=admin_user.id,
                submitted_at=now_utc if payload.submit_for_review else None,
            )
            db.add(payout)
            await db.flush()

            for e in entries:
                db.add(
                    AgencyPartnerPayoutItem(
                        id=uuid.uuid4(),
                        payout_id=payout.id,
                        commission_ledger_entry_id=e.id,
                        entry_type=e.entry_type,
                        commission_amount_minor=int(e.commission_amount_minor),
                        currency=curr,
                        is_released=False,
                    )
                )

            await record_audit_event(
                db=db,
                action="ADMIN_PAYOUT_CREATED",
                entity_type="AGENCY_PARTNER_PAYOUT",
                user_id=admin_user.id,
                organization_id=admin_org_id,
                entity_id=str(payout.id),
                metadata={
                    "payout_reference": payout_ref,
                    "batch_reference": batch_ref,
                    "partner_id": str(partner.id),
                    "currency": curr,
                    "net_payout_amount_minor": payout.net_payout_amount_minor,
                    "entry_count": payout.entry_count,
                    "status": payout.status,
                },
            )
            created_payouts.append(payout)

            if payload.submit_for_review:
                app_row = (
                    await db.execute(
                        select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
                    )
                ).scalar_one_or_none()
                user_row = (
                    await db.execute(select(User).where(User.id == partner.user_id))
                ).scalar_one_or_none() if partner.user_id else None
                email = (user_row.email if user_row else (app_row.business_email if app_row else "")) or ""
                name = (app_row.full_name if app_row else (user_row.name if user_row else "Partner")) or "Partner"
                if email:
                    notify_queue.append(
                        {
                            "template_id": "partner_payout_under_review",
                            "partner_email": email,
                            "partner_name": name,
                            "partner_user_id": partner.user_id,
                            "event_key": f"partner_payout_review:{payout.id}",
                            "template_context": {
                                "payout_reference": payout_ref,
                                "payout_amount_display": format_minor_currency(payout.net_payout_amount_minor, curr),
                                "currency": curr.upper(),
                                "masked_destination": masked_dest,
                                "period_label": f"{p_start.strftime('%Y-%m-%d')} to {p_end.strftime('%Y-%m-%d')}",
                            },
                        }
                    )

        await record_audit_event(
            db=db,
            action="ADMIN_PAYOUT_BATCH_CREATED",
            entity_type="AGENCY_PARTNER_PAYOUT_BATCH",
            user_id=admin_user.id,
            organization_id=admin_org_id,
            entity_id=str(batch.id),
            metadata={
                "batch_reference": batch_ref,
                "currency": curr,
                "total_partners": batch.total_partners,
                "total_payout_amount_minor": batch.total_payout_amount_minor,
                "status": batch.status,
            },
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "CONCURRENT_PAYOUT_CONFLICT",
                    "message": "Concurrent settlement creation or duplicate commission assignment was blocked safely.",
                }
            },
        ) from exc

    if notify_queue:
        await db.run_sync(
            lambda sync_db: [
                _dispatch_payout_email_sync(sync_db, **item) for item in notify_queue
            ]
        )
        await db.commit()

    batch_out = {
        "id": batch.id,
        "batch_reference": batch.batch_reference,
        "currency": batch.currency,
        "settlement_period_start": batch.settlement_period_start,
        "settlement_period_end": batch.settlement_period_end,
        "total_partners": batch.total_partners,
        "total_payout_amount_minor": batch.total_payout_amount_minor,
        "total_payout_display": format_minor_currency(batch.total_payout_amount_minor, curr),
        "status": batch.status,
        "notes": batch.notes,
        "created_at": batch.created_at,
        "approved_at": batch.approved_at,
        "completed_at": batch.completed_at,
    }

    payout_items = await _hydrate_admin_payout_list_items(db, created_payouts, batch_ref_map={batch.id: batch.batch_reference})
    return {
        "batch": batch_out,
        "payouts": payout_items,
        "excluded_items": plan["excluded_items"],
    }


async def _hydrate_admin_payout_list_items(
    db: AsyncSession,
    rows: List[AgencyPartnerPayout],
    *,
    batch_ref_map: Optional[Dict[uuid.UUID, str]] = None,
) -> List[Dict[str, Any]]:
    if not rows:
        return []
    partner_ids = list({r.partner_id for r in rows})
    profile_ids = list({r.payout_profile_id for r in rows})
    batch_ids = [r.batch_id for r in rows if r.batch_id and (not batch_ref_map or r.batch_id not in batch_ref_map)]

    partners: Dict[uuid.UUID, AgencyPartner] = {}
    apps: Dict[uuid.UUID, AgencyPartnerApplication] = {}
    if partner_ids:
        p_rows = (await db.execute(select(AgencyPartner).where(AgencyPartner.id.in_(partner_ids)))).scalars().all()
        partners = {p.id: p for p in p_rows}
        app_ids = [p.application_id for p in p_rows if p.application_id]
        if app_ids:
            a_rows = (
                await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id.in_(app_ids)))
            ).scalars().all()
            apps = {a.id: a for a in a_rows}

    profiles: Dict[uuid.UUID, AgencyPartnerPayoutProfile] = {}
    if profile_ids:
        pr_rows = (
            await db.execute(select(AgencyPartnerPayoutProfile).where(AgencyPartnerPayoutProfile.id.in_(profile_ids)))
        ).scalars().all()
        profiles = {pr.id: pr for pr in pr_rows}

    brefs = dict(batch_ref_map or {})
    if batch_ids:
        b_rows = (
            await db.execute(select(AgencyPartnerPayoutBatch).where(AgencyPartnerPayoutBatch.id.in_(list(set(batch_ids)))))
        ).scalars().all()
        for b in b_rows:
            brefs[b.id] = b.batch_reference

    out: List[Dict[str, Any]] = []
    for r in rows:
        p = partners.get(r.partner_id)
        app_row = apps.get(p.application_id) if p else None
        prof = profiles.get(r.payout_profile_id)
        base = _serialize_payout_item_summary(r, batch_ref=brefs.get(r.batch_id) if r.batch_id else None)
        out.append(
            {
                **base,
                "partner_id": r.partner_id,
                "partner_reference": p.partner_reference if p else "UNKNOWN",
                "partner_business_name": app_row.business_name if app_row else "Partner",
                "partner_status": p.status if p else "unknown",
                "payout_profile_id": r.payout_profile_id,
                "payout_profile_verification_status": prof.verification_status if prof else "pending_review",
                "post_payout_discrepancy": bool(r.post_payout_discrepancy),
            }
        )
    return out


async def get_admin_payout_stats_async(db: AsyncSession) -> Dict[str, Any]:
    rows = (await db.execute(select(AgencyPartnerPayout))).scalars().all()
    return {
        "total_payouts": len(rows),
        "draft_count": sum(1 for r in rows if r.status == "draft"),
        "pending_review_count": sum(1 for r in rows if r.status == "pending_review"),
        "approved_count": sum(1 for r in rows if r.status == "approved"),
        "processing_count": sum(1 for r in rows if r.status == "processing"),
        "paid_count": sum(1 for r in rows if r.status == "paid"),
        "rejected_count": sum(1 for r in rows if r.status == "rejected"),
        "failed_count": sum(1 for r in rows if r.status == "failed"),
        "cancelled_count": sum(1 for r in rows if r.status == "cancelled"),
        "on_hold_count": sum(1 for r in rows if r.status == "on_hold"),
        "post_payout_discrepancy_count": sum(1 for r in rows if r.post_payout_discrepancy),
        "currencies": _aggregate_currency_payout_summaries(list(rows)),
    }


async def list_admin_payouts_async(
    db: AsyncSession,
    *,
    status_filter: Optional[str] = None,
    currency: Optional[str] = None,
    partner_id: Optional[uuid.UUID] = None,
    batch_id: Optional[uuid.UUID] = None,
    search: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))

    stats = await get_admin_payout_stats_async(db)

    conditions = []
    if status_filter and status_filter != "all" and status_filter in PARTNER_PAYOUT_STATUSES:
        conditions.append(AgencyPartnerPayout.status == status_filter)
    if currency and currency in ("inr", "usd"):
        conditions.append(AgencyPartnerPayout.currency == currency)
    if partner_id is not None:
        conditions.append(AgencyPartnerPayout.partner_id == partner_id)
    if batch_id is not None:
        conditions.append(AgencyPartnerPayout.batch_id == batch_id)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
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
                func.lower(AgencyPartnerPayout.payout_reference).like(q),
                func.lower(func.coalesce(AgencyPartnerPayout.external_payment_reference, "")).like(q),
                AgencyPartnerPayout.partner_id.in_(matching_partner_ids),
            )
        )

    where_clause = and_(*conditions) if conditions else True
    total = int(
        (await db.execute(select(func.count(AgencyPartnerPayout.id)).where(where_clause))).scalar_one() or 0
    )

    order_expr = desc(AgencyPartnerPayout.created_at)
    if sort == "oldest":
        order_expr = asc(AgencyPartnerPayout.created_at)
    elif sort == "highest_amount":
        order_expr = desc(AgencyPartnerPayout.net_payout_amount_minor)
    elif sort == "lowest_amount":
        order_expr = asc(AgencyPartnerPayout.net_payout_amount_minor)

    offset = (page - 1) * page_size
    rows = (
        await db.execute(
            select(AgencyPartnerPayout)
            .where(where_clause)
            .order_by(order_expr, desc(AgencyPartnerPayout.id))
            .offset(offset)
            .limit(page_size)
        )
    ).scalars().all()

    items = await _hydrate_admin_payout_list_items(db, list(rows))
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total > 0 else 1,
        "stats": stats,
    }


async def list_admin_payout_batches_async(
    db: AsyncSession,
    *,
    currency: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))
    conditions = []
    if currency and currency in ("inr", "usd"):
        conditions.append(AgencyPartnerPayoutBatch.currency == currency)
    if status_filter and status_filter != "all":
        conditions.append(AgencyPartnerPayoutBatch.status == status_filter)
    where_clause = and_(*conditions) if conditions else True

    total = int(
        (await db.execute(select(func.count(AgencyPartnerPayoutBatch.id)).where(where_clause))).scalar_one() or 0
    )
    rows = (
        await db.execute(
            select(AgencyPartnerPayoutBatch)
            .where(where_clause)
            .order_by(desc(AgencyPartnerPayoutBatch.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items = [
        {
            "id": b.id,
            "batch_reference": b.batch_reference,
            "currency": b.currency,
            "settlement_period_start": b.settlement_period_start,
            "settlement_period_end": b.settlement_period_end,
            "total_partners": b.total_partners,
            "total_payout_amount_minor": b.total_payout_amount_minor,
            "total_payout_display": format_minor_currency(b.total_payout_amount_minor, b.currency),
            "status": b.status,
            "notes": b.notes,
            "created_at": b.created_at,
            "approved_at": b.approved_at,
            "completed_at": b.completed_at,
        }
        for b in rows
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total > 0 else 1,
    }


async def get_admin_payout_batch_detail_async(
    db: AsyncSession,
    *,
    batch_id: uuid.UUID,
) -> Dict[str, Any]:
    batch = (
        await db.execute(select(AgencyPartnerPayoutBatch).where(AgencyPartnerPayoutBatch.id == batch_id).limit(1))
    ).scalar_one_or_none()
    if batch is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_BATCH_NOT_FOUND", "message": "Payout batch not found."}},
        )
    rows = (
        await db.execute(
            select(AgencyPartnerPayout)
            .where(AgencyPartnerPayout.batch_id == batch.id)
            .order_by(desc(AgencyPartnerPayout.net_payout_amount_minor))
        )
    ).scalars().all()
    payouts = await _hydrate_admin_payout_list_items(db, list(rows), batch_ref_map={batch.id: batch.batch_reference})
    return {
        "batch": {
            "id": batch.id,
            "batch_reference": batch.batch_reference,
            "currency": batch.currency,
            "settlement_period_start": batch.settlement_period_start,
            "settlement_period_end": batch.settlement_period_end,
            "total_partners": batch.total_partners,
            "total_payout_amount_minor": batch.total_payout_amount_minor,
            "total_payout_display": format_minor_currency(batch.total_payout_amount_minor, batch.currency),
            "status": batch.status,
            "notes": batch.notes,
            "created_at": batch.created_at,
            "approved_at": batch.approved_at,
            "completed_at": batch.completed_at,
        },
        "payouts": payouts,
    }


async def _load_payout_commission_items_async(
    db: AsyncSession,
    payout_id: uuid.UUID,
) -> List[Dict[str, Any]]:
    item_rows = (
        await db.execute(
            select(AgencyPartnerPayoutItem)
            .where(AgencyPartnerPayoutItem.payout_id == payout_id)
            .order_by(asc(AgencyPartnerPayoutItem.created_at))
        )
    ).scalars().all()
    entry_ids = [i.commission_ledger_entry_id for i in item_rows]
    entries: Dict[uuid.UUID, AgencyPartnerCommissionLedger] = {}
    if entry_ids:
        e_rows = (
            await db.execute(select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id.in_(entry_ids)))
        ).scalars().all()
        entries = {e.id: e for e in e_rows}
    return [
        {
            "id": item.id,
            "commission_ledger_entry_id": item.commission_ledger_entry_id,
            "entry_reference": entries[item.commission_ledger_entry_id].entry_reference
            if item.commission_ledger_entry_id in entries
            else "UNKNOWN",
            "entry_type": item.entry_type,
            "commission_amount_minor": int(item.commission_amount_minor),
            "commission_amount_display": format_minor_currency(int(item.commission_amount_minor), item.currency),
            "currency": item.currency,
            "is_released": bool(item.is_released),
            "created_at": item.created_at,
        }
        for item in item_rows
    ]


async def get_admin_payout_detail_async(
    db: AsyncSession,
    *,
    payout_id: uuid.UUID,
) -> Dict[str, Any]:
    payout = (
        await db.execute(select(AgencyPartnerPayout).where(AgencyPartnerPayout.id == payout_id).limit(1))
    ).scalar_one_or_none()
    if payout is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_NOT_FOUND", "message": "Partner payout not found."}},
        )

    hydrated = (await _hydrate_admin_payout_list_items(db, [payout]))[0]
    items = await _load_payout_commission_items_async(db, payout.id)

    user_ids = [u for u in (payout.approved_by_user_id, payout.paid_by_user_id) if u]
    users_by_id: Dict[uuid.UUID, User] = {}
    if user_ids:
        u_rows = (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all()
        users_by_id = {u.id: u for u in u_rows}

    audit_rows = (
        await db.execute(
            select(AuditLog)
            .where(
                AuditLog.entity_type == "AGENCY_PARTNER_PAYOUT",
                AuditLog.entity_id == str(payout.id),
            )
            .order_by(desc(AuditLog.created_at))
            .limit(50)
        )
    ).scalars().all()
    actor_ids = list({a.user_id for a in audit_rows if a.user_id})
    actors: Dict[uuid.UUID, User] = {}
    if actor_ids:
        a_rows = (await db.execute(select(User).where(User.id.in_(actor_ids)))).scalars().all()
        actors = {u.id: u for u in a_rows}

    def _rev_summary(uid: Optional[uuid.UUID]) -> Optional[Dict[str, Any]]:
        if not uid or uid not in users_by_id:
            return None
        u = users_by_id[uid]
        return {"id": u.id, "name": u.name, "email": u.email}

    curr = payout.currency
    return {
        **hydrated,
        "minimum_threshold_minor": payout.minimum_threshold_minor,
        "minimum_threshold_display": (
            format_minor_currency(payout.minimum_threshold_minor, curr)
            if payout.minimum_threshold_minor is not None
            else None
        ),
        "submitted_at": payout.submitted_at,
        "approved_at": payout.approved_at,
        "approved_by": _rev_summary(payout.approved_by_user_id),
        "processing_started_at": payout.processing_started_at,
        "paid_by": _rev_summary(payout.paid_by_user_id),
        "external_payment_method": payout.external_payment_method,
        "confirmed_paid_amount_minor": payout.confirmed_paid_amount_minor,
        "confirmed_paid_amount_display": (
            format_minor_currency(payout.confirmed_paid_amount_minor, curr)
            if payout.confirmed_paid_amount_minor is not None
            else None
        ),
        "rejection_reason": payout.rejection_reason,
        "failure_reason": payout.failure_reason,
        "hold_reason": payout.hold_reason,
        "admin_notes": payout.admin_notes,
        "items": items,
        "timeline": _build_payout_timeline(payout),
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
    }


async def _assert_payout_items_clean_for_settlement(db: AsyncSession, payout_id: uuid.UUID) -> None:
    """Blocks payout approval or completion if any reserved earning item is now held, reversed, voided, or disputed."""
    rows = (
        await db.execute(
            select(AgencyPartnerCommissionLedger)
            .join(
                AgencyPartnerPayoutItem,
                AgencyPartnerPayoutItem.commission_ledger_entry_id == AgencyPartnerCommissionLedger.id,
            )
            .where(
                AgencyPartnerPayoutItem.payout_id == payout_id,
                AgencyPartnerPayoutItem.is_released.is_(False),
            )
        )
    ).scalars().all()
    for entry in rows:
        if entry.commission_amount_minor > 0 and (
            entry.status in ("held", "reversed", "voided", "adjusted") or bool(entry.requires_admin_review)
        ):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "PAYOUT_COMMISSION_STATE_CHANGED",
                        "message": (
                            f"Commission entry {entry.entry_reference} changed state ('{entry.status}', "
                            f"review={bool(entry.requires_admin_review)}) after batch creation; reject or hold this payout instead."
                        ),
                    }
                },
            )


async def _sync_batch_rollup_status(db: AsyncSession, batch_id: Optional[uuid.UUID], now_utc: datetime) -> None:
    if batch_id is None:
        return
    await db.flush()
    batch = (
        await db.execute(select(AgencyPartnerPayoutBatch).where(AgencyPartnerPayoutBatch.id == batch_id).limit(1))
    ).scalar_one_or_none()
    if batch is None:
        return
    sibling_statuses = (
        await db.execute(
            select(AgencyPartnerPayout.status).where(AgencyPartnerPayout.batch_id == batch_id)
        )
    ).scalars().all()
    if not sibling_statuses:
        return
    if all(s == "paid" for s in sibling_statuses):
        batch.status = "completed"
        batch.completed_at = batch.completed_at or now_utc
    elif any(s == "paid" for s in sibling_statuses) and all(
        s in ("paid", "rejected", "failed", "cancelled") for s in sibling_statuses
    ):
        batch.status = "partially_completed"
        batch.completed_at = batch.completed_at or now_utc
    elif all(s in ("rejected", "cancelled") for s in sibling_statuses):
        batch.status = "cancelled"
    elif any(s in ("processing", "failed") for s in sibling_statuses):
        batch.status = "processing"
    elif any(s == "approved" for s in sibling_statuses):
        batch.status = "approved"
        batch.approved_at = batch.approved_at or now_utc


async def transition_payout_status_async(
    db: AsyncSession,
    *,
    payout_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    action: str,
    confirm_approval: bool = False,
    reason: Optional[str] = None,
    admin_notes: Optional[str] = None,
    external_payment_reference: Optional[str] = None,
    paid_at: Optional[datetime] = None,
    external_payment_method: Optional[str] = None,
    confirmed_paid_amount_minor: Optional[int] = None,
    currency: Optional[str] = None,
) -> Dict[str, Any]:
    stmt = select(AgencyPartnerPayout).where(AgencyPartnerPayout.id == payout_id).limit(1)
    bind = db.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()
    payout = (await db.execute(stmt)).scalar_one_or_none()
    if payout is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_NOT_FOUND", "message": "Partner payout not found."}},
        )

    prev_status = payout.status
    now_utc = _utc_now()
    email_template: Optional[str] = None
    email_ctx: Dict[str, Any] = {}
    idempotent_noop = False

    if action == "approve":
        if not confirm_approval:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "APPROVAL_CONFIRMATION_REQUIRED",
                        "message": "Explicit admin confirmation (`confirm_approval=true`) is required to approve a payout.",
                    }
                },
            )
        if prev_status == "approved":
            idempotent_noop = True
        elif prev_status not in ("draft", "pending_review"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVALID_PAYOUT_TRANSITION",
                        "message": f"Cannot approve a payout in status '{prev_status}'.",
                    }
                },
            )
        else:
            # Verify payout profile still exists & is verified if required
            prof = (
                await db.execute(
                    select(AgencyPartnerPayoutProfile).where(AgencyPartnerPayoutProfile.id == payout.payout_profile_id)
                )
            ).scalar_one_or_none()
            if settings.PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE and (
                not prof or prof.verification_status != "verified"
            ):
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail={
                        "error": {
                            "code": "PAYOUT_PROFILE_NOT_VERIFIED",
                            "message": "Payout profile must be verified before approving settlement.",
                        }
                    },
                )
            await _assert_payout_items_clean_for_settlement(db, payout.id)
            payout.status = "approved"
            payout.submitted_at = payout.submitted_at or now_utc
            payout.approved_at = now_utc
            payout.approved_by_user_id = admin_user.id
            if admin_notes is not None:
                payout.admin_notes = admin_notes
            email_template = "partner_payout_approved"
            email_ctx = {
                "payout_reference": payout.payout_reference,
                "payout_amount_display": format_minor_currency(payout.net_payout_amount_minor, payout.currency),
                "currency": payout.currency.upper(),
                "masked_destination": payout.masked_destination_snapshot,
            }

    elif action == "reject":
        if prev_status == "rejected":
            idempotent_noop = True
        elif prev_status not in ("draft", "pending_review", "approved", "on_hold", "failed"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVALID_PAYOUT_TRANSITION",
                        "message": f"Cannot reject payout in status '{prev_status}'.",
                    }
                },
            )
        else:
            payout.status = "rejected"
            payout.rejection_reason = reason
            if admin_notes is not None:
                payout.admin_notes = admin_notes
            # Safely release reserved payout items
            items = (
                await db.execute(
                    select(AgencyPartnerPayoutItem).where(
                        AgencyPartnerPayoutItem.payout_id == payout.id,
                        AgencyPartnerPayoutItem.is_released.is_(False),
                    )
                )
            ).scalars().all()
            for item in items:
                item.is_released = True
                item.released_at = now_utc
            email_template = "partner_payout_rejected"
            email_ctx = {
                "payout_reference": payout.payout_reference,
                "payout_amount_display": format_minor_currency(payout.net_payout_amount_minor, payout.currency),
                "currency": payout.currency.upper(),
                "reason_summary": reason or "Rejected during review.",
            }

    elif action == "processing":
        if prev_status == "processing":
            idempotent_noop = True
        elif prev_status not in ("approved", "failed"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVALID_PAYOUT_TRANSITION",
                        "message": f"Only approved or failed payouts can enter processing (current: '{prev_status}').",
                    }
                },
            )
        else:
            prof = (
                await db.execute(
                    select(AgencyPartnerPayoutProfile).where(AgencyPartnerPayoutProfile.id == payout.payout_profile_id)
                )
            ).scalar_one_or_none()
            if settings.PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE and (
                not prof or prof.verification_status != "verified"
            ):
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail={
                        "error": {
                            "code": "PAYOUT_PROFILE_NOT_VERIFIED",
                            "message": "Payout profile must be verified before processing settlement.",
                        }
                    },
                )
            await _assert_payout_items_clean_for_settlement(db, payout.id)
            payout.status = "processing"
            payout.failure_reason = None
            payout.processing_started_at = now_utc
            if admin_notes is not None:
                payout.admin_notes = admin_notes
            email_template = "partner_payout_processing"
            email_ctx = {
                "payout_reference": payout.payout_reference,
                "payout_amount_display": format_minor_currency(payout.net_payout_amount_minor, payout.currency),
                "currency": payout.currency.upper(),
                "masked_destination": payout.masked_destination_snapshot,
            }

    elif action == "mark_paid":
        clean_ref = (external_payment_reference or "").strip()
        if len(clean_ref) < 4:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "EXTERNAL_PAYMENT_REF_REQUIRED",
                        "message": "A valid external bank/UPI payment reference is required before marking a payout paid.",
                    }
                },
            )
        if prev_status == "paid":
            if (
                payout.external_payment_reference == clean_ref
                and payout.confirmed_paid_amount_minor == confirmed_paid_amount_minor
                and (currency or "").strip().lower() == payout.currency.lower()
            ):
                idempotent_noop = True
            else:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail={
                        "error": {
                            "code": "PAYOUT_ALREADY_PAID",
                            "message": "Payout has already been recorded as paid with a different confirmation reference, currency, or amount.",
                        }
                    },
                )
        elif prev_status not in ("approved", "processing"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVALID_PAYOUT_TRANSITION",
                        "message": f"Payout must be approved or processing before recording external payment (current: '{prev_status}').",
                    }
                },
            )
        else:
            if (currency or "").strip().lower() != payout.currency.lower():
                raise HTTPException(
                    status_code=http_status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": {
                            "code": "CURRENCY_MISMATCH",
                            "message": f"Confirmed payment currency must match payout currency ({payout.currency.upper()}).",
                        }
                    },
                )
            if int(confirmed_paid_amount_minor or 0) != int(payout.net_payout_amount_minor):
                raise HTTPException(
                    status_code=http_status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": {
                            "code": "AMOUNT_MISMATCH",
                            "message": f"Confirmed paid amount must equal payout net total ({payout.net_payout_amount_minor}).",
                        }
                    },
                )
            await _assert_payout_items_clean_for_settlement(db, payout.id)
            payout.status = "paid"
            payout.paid_at = _ensure_utc(paid_at) or now_utc
            payout.paid_by_user_id = admin_user.id
            payout.external_payment_reference = clean_ref
            payout.external_payment_method = (external_payment_method or payout.payout_method_snapshot).strip()
            payout.confirmed_paid_amount_minor = int(confirmed_paid_amount_minor)
            if admin_notes is not None:
                payout.admin_notes = admin_notes

            # Mark linked commission ledger entries as 'settled'
            active_items = (
                await db.execute(
                    select(AgencyPartnerPayoutItem).where(
                        AgencyPartnerPayoutItem.payout_id == payout.id,
                        AgencyPartnerPayoutItem.is_released.is_(False),
                    )
                )
            ).scalars().all()
            comm_ids = [i.commission_ledger_entry_id for i in active_items]
            if comm_ids:
                comm_rows = (
                    await db.execute(
                        select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id.in_(comm_ids))
                    )
                ).scalars().all()
                for c_row in comm_rows:
                    if c_row.status not in ("reversed", "voided"):
                        c_row.status = "settled"

            email_template = "partner_payout_paid"
            email_ctx = {
                "payout_reference": payout.payout_reference,
                "payout_amount_display": format_minor_currency(payout.net_payout_amount_minor, payout.currency),
                "currency": payout.currency.upper(),
                "masked_destination": payout.masked_destination_snapshot,
                "external_payment_reference": clean_ref,
                "paid_date_label": payout.paid_at.strftime("%Y-%m-%d"),
            }

    elif action == "mark_failed":
        if prev_status == "failed":
            idempotent_noop = True
        elif prev_status not in ("approved", "processing"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVALID_PAYOUT_TRANSITION",
                        "message": f"Cannot mark payout failed from status '{prev_status}'.",
                    }
                },
            )
        else:
            # Does NOT auto-release entries until admin resolves/cancels/rejects
            payout.status = "failed"
            payout.failure_reason = reason
            if admin_notes is not None:
                payout.admin_notes = admin_notes
            email_template = "partner_payout_failed"
            email_ctx = {
                "payout_reference": payout.payout_reference,
                "payout_amount_display": format_minor_currency(payout.net_payout_amount_minor, payout.currency),
                "currency": payout.currency.upper(),
                "reason_summary": reason or "External transfer returned or failed.",
            }

    elif action == "hold":
        if prev_status == "on_hold":
            idempotent_noop = True
        elif prev_status in ("paid", "rejected", "cancelled"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVALID_PAYOUT_TRANSITION",
                        "message": f"Cannot place payout in terminal status '{prev_status}' on hold.",
                    }
                },
            )
        else:
            payout.previous_status_before_hold = prev_status
            payout.status = "on_hold"
            payout.hold_reason = reason
            if admin_notes is not None:
                payout.admin_notes = admin_notes

    elif action == "release_hold":
        if prev_status != "on_hold":
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "PAYOUT_NOT_ON_HOLD",
                        "message": f"Payout is not on hold (current: '{prev_status}').",
                    }
                },
            )
        restored = payout.previous_status_before_hold or "pending_review"
        payout.status = restored
        payout.hold_reason = None
        payout.previous_status_before_hold = None
        if admin_notes is not None:
            payout.admin_notes = admin_notes

    else:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "UNKNOWN_PAYOUT_ACTION", "message": f"Unsupported action '{action}'."}},
        )

    email_status: Optional[str] = "skipped"
    if not idempotent_noop:
        await _sync_batch_rollup_status(db, payout.batch_id, now_utc)
        await record_audit_event(
            db=db,
            action=f"ADMIN_PAYOUT_{action.upper()}",
            entity_type="AGENCY_PARTNER_PAYOUT",
            user_id=admin_user.id,
            organization_id=admin_org_id,
            entity_id=str(payout.id),
            metadata={
                "payout_reference": payout.payout_reference,
                "previous_status": prev_status,
                "new_status": payout.status,
                "reason": reason,
                "external_payment_reference": payout.external_payment_reference,
            },
        )
        partner = (await db.execute(select(AgencyPartner).where(AgencyPartner.id == payout.partner_id))).scalar_one()
        app_row = (
            await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id))
        ).scalar_one_or_none()
        user_row = (
            await db.execute(select(User).where(User.id == partner.user_id))
        ).scalar_one_or_none() if partner.user_id else None
        await db.commit()
        await db.refresh(payout)

        if email_template:
            p_email = (user_row.email if user_row else (app_row.business_email if app_row else "")) or ""
            p_name = (app_row.full_name if app_row else (user_row.name if user_row else "Partner")) or "Partner"
            if p_email:
                email_status = await db.run_sync(
                    lambda sync_db: _dispatch_payout_email_sync(
                        sync_db,
                        template_id=email_template,
                        partner_email=p_email,
                        partner_name=p_name,
                        partner_user_id=partner.user_id,
                        event_key=f"partner_payout_{action}:{payout.id}:{payout.status}"
                        + (":retry" if (action == "processing" and prev_status == "failed") else ""),
                        template_context=email_ctx,
                    )
                )
                await db.commit()
    else:
        await db.commit()

    detail = await get_admin_payout_detail_async(db, payout_id=payout.id)
    return {
        "payout": detail,
        "previous_status": prev_status,
        "new_status": payout.status,
        "notification_email_status": email_status,
    }


async def get_partner_payout_summary_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
) -> Dict[str, Any]:
    rows = (
        await db.execute(
            select(AgencyPartnerPayout).where(AgencyPartnerPayout.partner_id == partner.id)
        )
    ).scalars().all()
    profiles = (
        await db.execute(
            select(AgencyPartnerPayoutProfile)
            .where(
                AgencyPartnerPayoutProfile.partner_id == partner.id,
                AgencyPartnerPayoutProfile.is_active.is_(True),
            )
            .order_by(desc(AgencyPartnerPayoutProfile.is_default), desc(AgencyPartnerPayoutProfile.created_at))
        )
    ).scalars().all()

    primary_prof = profiles[0] if profiles else None
    has_verified = any(p.verification_status == "verified" for p in profiles)

    hold_days = settings.get_valid_partner_commission_hold_days()
    hold_notice = (
        f"Commissions enter a {hold_days}-day holding period after payment and become eligible once the hold expires unless disputed or under review."
        if hold_days is not None
        else "Commission hold policy must be configured by SiteSecura operations prior to settlement batches."
    )
    t_inr = settings.get_valid_partner_payout_threshold_minor("inr")
    t_usd = settings.get_valid_partner_payout_threshold_minor("usd")
    thresh_parts = []
    if t_inr is not None:
        thresh_parts.append(
            f"Your eligible INR balance must reach {format_minor_currency(t_inr, 'inr')} before an INR payout can be requested or batched."
        )
    if t_usd is not None:
        thresh_parts.append(
            f"Your eligible USD balance must reach {format_minor_currency(t_usd, 'usd')} before a USD payout can be requested or batched."
        )
    threshold_notice = (
        " ".join(thresh_parts)
        if thresh_parts
        else "Minimum payout thresholds must be configured per currency before payouts can be created."
    )

    return {
        "currencies": _aggregate_currency_payout_summaries(list(rows)),
        "payout_profile_status": primary_prof.verification_status if primary_prof else "not_submitted",
        "payout_profile_reference": primary_prof.profile_reference if primary_prof else None,
        "has_verified_profile": has_verified,
        "commission_hold_days": hold_days,
        "minimum_threshold_inr_paise": t_inr,
        "minimum_threshold_usd_cents": t_usd,
        "minimum_threshold_inr_display": format_minor_currency(t_inr, "inr") if t_inr is not None else None,
        "minimum_threshold_usd_display": format_minor_currency(t_usd, "usd") if t_usd is not None else None,
        "policy_configured": hold_days is not None and t_inr is not None and t_usd is not None,
        "hold_policy_notice": hold_notice,
        "threshold_notice": threshold_notice,
        "status_explanations": PAYOUT_STATUS_EXPLANATIONS,
    }


async def list_partner_payouts_scoped_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    status_filter: Optional[str] = None,
    currency: Optional[str] = None,
    search: Optional[str] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> Dict[str, Any]:
    page = max(1, page)
    page_size = max(1, min(100, page_size))

    all_rows = (
        await db.execute(select(AgencyPartnerPayout).where(AgencyPartnerPayout.partner_id == partner.id))
    ).scalars().all()
    currencies = _aggregate_currency_payout_summaries(list(all_rows))

    conditions = [AgencyPartnerPayout.partner_id == partner.id]
    if status_filter and status_filter != "all" and status_filter in PARTNER_PAYOUT_STATUSES:
        conditions.append(AgencyPartnerPayout.status == status_filter)
    if currency and currency in ("inr", "usd"):
        conditions.append(AgencyPartnerPayout.currency == currency)
    if search and search.strip():
        q = f"%{search.strip().lower()}%"
        conditions.append(
            or_(
                func.lower(AgencyPartnerPayout.payout_reference).like(q),
                func.lower(func.coalesce(AgencyPartnerPayout.external_payment_reference, "")).like(q),
            )
        )

    where_clause = and_(*conditions)
    total = int(
        (await db.execute(select(func.count(AgencyPartnerPayout.id)).where(where_clause))).scalar_one() or 0
    )

    order_expr = desc(AgencyPartnerPayout.created_at)
    if sort == "oldest":
        order_expr = asc(AgencyPartnerPayout.created_at)
    elif sort == "highest_amount":
        order_expr = desc(AgencyPartnerPayout.net_payout_amount_minor)
    elif sort == "lowest_amount":
        order_expr = asc(AgencyPartnerPayout.net_payout_amount_minor)

    rows = (
        await db.execute(
            select(AgencyPartnerPayout)
            .where(where_clause)
            .order_by(order_expr, desc(AgencyPartnerPayout.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    batch_ids = [r.batch_id for r in rows if r.batch_id]
    brefs: Dict[uuid.UUID, str] = {}
    if batch_ids:
        b_rows = (
            await db.execute(select(AgencyPartnerPayoutBatch).where(AgencyPartnerPayoutBatch.id.in_(list(set(batch_ids)))))
        ).scalars().all()
        brefs = {b.id: b.batch_reference for b in b_rows}

    return {
        "items": [_serialize_payout_item_summary(r, batch_ref=brefs.get(r.batch_id) if r.batch_id else None) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, math.ceil(total / page_size)) if total > 0 else 1,
        "currencies": currencies,
    }


async def get_partner_payout_detail_scoped_async(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    payout_id: uuid.UUID,
) -> Dict[str, Any]:
    payout = (
        await db.execute(
            select(AgencyPartnerPayout).where(
                AgencyPartnerPayout.id == payout_id,
                AgencyPartnerPayout.partner_id == partner.id,
            ).limit(1)
        )
    ).scalar_one_or_none()
    if payout is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PAYOUT_NOT_FOUND", "message": "Payout record not found."}},
        )

    batch_ref: Optional[str] = None
    if payout.batch_id:
        batch_ref = (
            await db.execute(
                select(AgencyPartnerPayoutBatch.batch_reference).where(AgencyPartnerPayoutBatch.id == payout.batch_id)
            )
        ).scalar_one_or_none()

    base = _serialize_payout_item_summary(payout, batch_ref=batch_ref)
    items = await _load_payout_commission_items_async(db, payout.id)
    curr = payout.currency

    # Note: strictly excludes private `admin_notes`
    return {
        **base,
        "minimum_threshold_minor": payout.minimum_threshold_minor,
        "minimum_threshold_display": (
            format_minor_currency(payout.minimum_threshold_minor, curr)
            if payout.minimum_threshold_minor is not None
            else None
        ),
        "submitted_at": payout.submitted_at,
        "approved_at": payout.approved_at,
        "processing_started_at": payout.processing_started_at,
        "external_payment_method": payout.external_payment_method,
        "confirmed_paid_amount_minor": payout.confirmed_paid_amount_minor,
        "confirmed_paid_amount_display": (
            format_minor_currency(payout.confirmed_paid_amount_minor, curr)
            if payout.confirmed_paid_amount_minor is not None
            else None
        ),
        "rejection_reason": payout.rejection_reason,
        "failure_reason": payout.failure_reason,
        "hold_reason": payout.hold_reason,
        "items": items,
        "timeline": _build_payout_timeline(payout),
    }
