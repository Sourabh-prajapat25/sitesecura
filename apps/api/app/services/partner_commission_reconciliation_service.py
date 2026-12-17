"""
SiteSecura - Agency Partner Commission Reconciliation & Recovery Service (Phase 1F)

Responsibilities:
- Read-only discrepancy audit (`dry_run=True` by default)
- Idempotent admin-triggered repair (`dry_run=False`) for:
  - Missing commissions on eligible paid PaymentTransactions
  - Missing refund reversals on refunded PaymentTransactions
  - Missing chargeback reversals / unresolved dispute holds
  - Currency, sign, or TX status inconsistencies
- Bounded batch queries & full AuditLog traceability
"""
from __future__ import annotations

import logging
import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from sqlalchemy import asc, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.billing import PaymentTransaction
from app.models.partner import (
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
)
from app.models.user import User
from app.services.audit_service import record_audit_event_sync
from app.services.partner_commission_service import (
    CommissionProcessResult,
    _ensure_utc,
    calculate_commission_minor,
    dispatch_commission_notifications_batch,
    process_dispute_for_commission,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
    resolve_tx_financial_breakdown,
)

logger = logging.getLogger(__name__)


def _is_tx_candidate_for_attribution(
    tx: PaymentTransaction,
    attr: AgencyPartnerAttribution,
) -> bool:
    if tx.provider == "stripe" and not getattr(settings, "ENABLE_STRIPE", False):
        return False
    if tx.status not in ("succeeded", "refunded"):
        return False
    tx_ts = _ensure_utc(tx.payment_succeeded_at or tx.created_at)
    attr_ts = _ensure_utc(attr.attributed_at)
    if tx_ts and attr_ts and tx_ts < attr_ts:
        return False
    _, _, _, eligible = resolve_tx_financial_breakdown(tx)
    return eligible > 0 and (tx.plan or "").strip().lower() != "free"


def run_commission_reconciliation_sync(
    sync_db: Session,
    *,
    dry_run: bool = True,
    organization_id: Optional[uuid.UUID] = None,
    partner_id: Optional[uuid.UUID] = None,
    limit: int = 250,
    actor_user: Optional[User] = None,
    actor_org_id: Optional[uuid.UUID] = None,
    commit: bool = True,
    pending_notifications_out: Optional[List[CommissionProcessResult]] = None,
) -> Dict[str, Any]:
    """
    Scans attributed organizations' PaymentTransactions and commission ledger entries in bounded batches.
    In `dry_run=True` mode, makes zero database writes (except returning full findings).
    In `dry_run=False` mode, idempotently repairs missing commissions, refund reversals, and dispute actions,
    records AuditLog entries, commits, and dispatches post-commit notifications.
    """
    bounded_limit = max(1, min(2000, int(limit)))

    attr_stmt = select(AgencyPartnerAttribution).where(AgencyPartnerAttribution.status == "active")
    if organization_id is not None:
        attr_stmt = attr_stmt.where(AgencyPartnerAttribution.organization_id == organization_id)
    if partner_id is not None:
        attr_stmt = attr_stmt.where(AgencyPartnerAttribution.partner_id == partner_id)
    attrs = sync_db.execute(attr_stmt).scalars().all()
    attr_by_org: Dict[uuid.UUID, AgencyPartnerAttribution] = {a.organization_id: a for a in attrs}

    items: List[Dict[str, Any]] = []
    pending_notifications: List[CommissionProcessResult] = []
    missing_commissions_detected = 0
    missing_refund_reversals_detected = 0
    missing_dispute_actions_detected = 0
    inconsistencies_detected = 0
    repairs_applied = 0

    scanned_transactions = 0
    if attr_by_org:
        tx_stmt = (
            select(PaymentTransaction)
            .where(PaymentTransaction.organization_id.in_(list(attr_by_org.keys())))
            .order_by(asc(PaymentTransaction.created_at), asc(PaymentTransaction.id))
            .limit(bounded_limit)
        )
        txs = sync_db.execute(tx_stmt).scalars().all()
        scanned_transactions = len(txs)

        for tx in txs:
            attr = attr_by_org.get(tx.organization_id)
            if not attr:
                continue

            existing_earn = sync_db.execute(
                select(AgencyPartnerCommissionLedger).where(
                    AgencyPartnerCommissionLedger.payment_transaction_id == tx.id,
                    AgencyPartnerCommissionLedger.entry_type.in_(("first_payment", "recurring_payment")),
                ).limit(1)
            ).scalar_one_or_none()

            # 1. Missing commission on eligible payment
            if existing_earn is None and _is_tx_candidate_for_attribution(tx, attr):
                missing_commissions_detected += 1
                repaired = False
                outcome = "dry_run_detected"
                if not dry_run:
                    res = process_payment_transaction_for_commission(
                        sync_db,
                        payment_tx_id=tx.id,
                        provider_event_id=tx.provider_event_id,
                        payment_timestamp=tx.payment_succeeded_at or tx.created_at,
                        actor_user_id=actor_user.id if actor_user else None,
                        allow_refunded_for_reconciliation=True,
                    )
                    outcome = res.outcome
                    if res.created:
                        repaired = True
                        repairs_applied += 1
                        existing_earn = res.entry
                        pending_notifications.append(res)
                items.append(
                    {
                        "discrepancy_type": "missing_commission",
                        "severity": "warning",
                        "payment_transaction_id": tx.id,
                        "commission_entry_id": existing_earn.id if existing_earn else None,
                        "organization_id": tx.organization_id,
                        "partner_id": attr.partner_id,
                        "currency": tx.currency,
                        "summary": f"Eligible paid transaction {tx.provider_payment_id} had no commission ledger entry.",
                        "repaired": repaired,
                        "repair_outcome": outcome,
                    }
                )

            if existing_earn is None:
                continue

            # 2. Refund without matching proportional/full reversal
            total_refund_minor = int(tx.refund_amount or 0)
            if (tx.status == "refunded" or total_refund_minor > 0) and existing_earn.commission_amount_minor > 0:
                if total_refund_minor <= 0:
                    total_refund_minor = int(tx.amount or 0)
                orig_gross, _, _, orig_eligible = resolve_tx_financial_breakdown(tx)
                orig_gross = max(orig_gross, 1)
                if total_refund_minor >= orig_gross:
                    expected_reversal_abs = int(existing_earn.commission_amount_minor)
                else:
                    prop_elig = int(
                        ((Decimal(total_refund_minor) * Decimal(orig_eligible)) / Decimal(orig_gross)).quantize(
                            Decimal("1"), rounding=ROUND_HALF_UP
                        )
                    )
                    expected_reversal_abs = min(
                        int(existing_earn.commission_amount_minor),
                        max(1, calculate_commission_minor(prop_elig, existing_earn.commission_rate_bps)),
                    )

                recorded_rows = sync_db.execute(
                    select(
                        AgencyPartnerCommissionLedger.commission_amount_minor,
                        AgencyPartnerCommissionLedger.calculation_metadata,
                    ).where(
                        AgencyPartnerCommissionLedger.original_ledger_entry_id == existing_earn.id,
                        AgencyPartnerCommissionLedger.entry_type == "refund_reversal",
                    )
                ).all()
                recorded_refund_rev_abs = sum(abs(int(r[0] or 0)) for r in recorded_rows)
                already_refunded_gross = sum(
                    int((r[1] or {}).get("incremental_refund_gross_minor") or 0)
                    for r in recorded_rows
                    if isinstance(r[1], dict)
                )
                remaining_refund_gross = max(1, total_refund_minor - already_refunded_gross) if already_refunded_gross > 0 else total_refund_minor
                if recorded_refund_rev_abs < expected_reversal_abs:
                    missing_refund_reversals_detected += 1
                    repaired = False
                    outcome = "dry_run_detected"
                    if not dry_run:
                        # Recover ONLY remaining unreversed refund gross to prevent double-counting partial refunds
                        refund_ref = tx.refund_id or f"reconcile_refund_{tx.id}"
                        res = process_refund_for_commission(
                            sync_db,
                            payment_tx_id=tx.id,
                            refund_id=refund_ref,
                            incremental_refund_minor=remaining_refund_gross,
                            provider_event_id=tx.provider_event_id,
                            reason="Reconciliation recovery for refunded payment transaction",
                        )
                        outcome = res.outcome
                        if res.created:
                            repaired = True
                            repairs_applied += 1
                            pending_notifications.append(res)
                    items.append(
                        {
                            "discrepancy_type": "missing_refund_reversal",
                            "severity": "error",
                            "payment_transaction_id": tx.id,
                            "commission_entry_id": existing_earn.id,
                            "organization_id": tx.organization_id,
                            "partner_id": existing_earn.partner_id,
                            "currency": existing_earn.currency,
                            "summary": f"Refunded transaction {tx.provider_payment_id} has recorded refund reversal {recorded_refund_rev_abs} < expected {expected_reversal_abs}.",
                            "repaired": repaired,
                            "repair_outcome": outcome,
                        }
                    )

            # 3. Dispute open/lost without corresponding hold/chargeback_reversal
            disp_status = (tx.dispute_status or "").strip().lower()
            if disp_status == "open" and (
                existing_earn.status not in ("held", "reversed", "voided", "settled")
                or not existing_earn.requires_admin_review
            ):
                missing_dispute_actions_detected += 1
                repaired = False
                outcome = "dry_run_detected"
                if not dry_run:
                    disp_ref = tx.dispute_id or f"reconcile_disp_{tx.id}"
                    res = process_dispute_for_commission(
                        sync_db,
                        payment_tx_id=tx.id,
                        dispute_id=disp_ref,
                        dispute_status="open",
                        disputed_amount_minor=tx.disputed_amount_minor,
                        provider_event_id=tx.provider_event_id,
                    )
                    outcome = res.outcome
                    repaired = outcome in ("dispute_open_held", "commission_held_for_dispute", "created")
                    if repaired:
                        repairs_applied += 1
                items.append(
                    {
                        "discrepancy_type": "open_dispute_not_held",
                        "severity": "warning",
                        "payment_transaction_id": tx.id,
                        "commission_entry_id": existing_earn.id,
                        "organization_id": tx.organization_id,
                        "partner_id": existing_earn.partner_id,
                        "currency": existing_earn.currency,
                        "summary": f"Open dispute on {tx.provider_payment_id} is not flagged held on commission {existing_earn.entry_reference}.",
                        "repaired": repaired,
                        "repair_outcome": outcome,
                    }
                )
            elif disp_status == "lost":
                cb_exists = sync_db.execute(
                    select(AgencyPartnerCommissionLedger.id).where(
                        AgencyPartnerCommissionLedger.original_ledger_entry_id == existing_earn.id,
                        AgencyPartnerCommissionLedger.entry_type == "chargeback_reversal",
                    ).limit(1)
                ).scalar_one_or_none()
                if cb_exists is None and existing_earn.status != "reversed":
                    missing_dispute_actions_detected += 1
                    repaired = False
                    outcome = "dry_run_detected"
                    if not dry_run:
                        disp_ref = tx.dispute_id or f"reconcile_cb_{tx.id}"
                        res = process_dispute_for_commission(
                            sync_db,
                            payment_tx_id=tx.id,
                            dispute_id=disp_ref,
                            dispute_status="lost",
                            disputed_amount_minor=tx.disputed_amount_minor,
                            provider_event_id=tx.provider_event_id,
                        )
                        outcome = res.outcome
                        if res.created:
                            repaired = True
                            repairs_applied += 1
                            pending_notifications.append(res)
                    items.append(
                        {
                            "discrepancy_type": "missing_chargeback_reversal",
                            "severity": "error",
                            "payment_transaction_id": tx.id,
                            "commission_entry_id": existing_earn.id,
                            "organization_id": tx.organization_id,
                            "partner_id": existing_earn.partner_id,
                            "currency": existing_earn.currency,
                            "summary": f"Lost dispute on {tx.provider_payment_id} lacks chargeback_reversal for {existing_earn.entry_reference}.",
                            "repaired": repaired,
                            "repair_outcome": outcome,
                        }
                    )

    # 4. Bounded ledger integrity scan (currency alignment & sign checks)
    ledger_stmt = select(AgencyPartnerCommissionLedger)
    if organization_id is not None:
        ledger_stmt = ledger_stmt.where(AgencyPartnerCommissionLedger.organization_id == organization_id)
    if partner_id is not None:
        ledger_stmt = ledger_stmt.where(AgencyPartnerCommissionLedger.partner_id == partner_id)
    ledger_rows = sync_db.execute(
        ledger_stmt.order_by(asc(AgencyPartnerCommissionLedger.created_at), asc(AgencyPartnerCommissionLedger.id)).limit(bounded_limit)
    ).scalars().all()

    for row in ledger_rows:
        if row.entry_type in ("refund_reversal", "chargeback_reversal") and row.commission_amount_minor >= 0:
            inconsistencies_detected += 1
            items.append(
                {
                    "discrepancy_type": "invalid_reversal_sign",
                    "severity": "error",
                    "payment_transaction_id": row.payment_transaction_id,
                    "commission_entry_id": row.id,
                    "organization_id": row.organization_id,
                    "partner_id": row.partner_id,
                    "currency": row.currency,
                    "summary": f"Reversal entry {row.entry_reference} has non-negative amount {row.commission_amount_minor}.",
                    "repaired": False,
                    "repair_outcome": "manual_review_required",
                }
            )
        if row.payment_transaction_id is not None:
            tx = sync_db.execute(
                select(PaymentTransaction).where(PaymentTransaction.id == row.payment_transaction_id).limit(1)
            ).scalar_one_or_none()
            if tx is not None and (tx.currency or "").lower() != (row.currency or "").lower():
                inconsistencies_detected += 1
                items.append(
                    {
                        "discrepancy_type": "currency_mismatch",
                        "severity": "error",
                        "payment_transaction_id": tx.id,
                        "commission_entry_id": row.id,
                        "organization_id": row.organization_id,
                        "partner_id": row.partner_id,
                        "currency": row.currency,
                        "summary": f"Commission {row.entry_reference} currency {row.currency} != TX currency {tx.currency}.",
                        "repaired": False,
                        "repair_outcome": "manual_review_required",
                    }
                )

    if not dry_run:
        record_audit_event_sync(
            db=sync_db,
            action="PARTNER_COMMISSION_RECONCILIATION_RUN",
            entity_type="AGENCY_PARTNER_COMMISSION",
            user_id=actor_user.id if actor_user else None,
            organization_id=actor_org_id or organization_id,
            entity_id="reconcile_batch",
            metadata={
                "dry_run": False,
                "scanned_transactions": scanned_transactions,
                "scanned_ledger_entries": len(ledger_rows),
                "discrepancies_found": len(items),
                "repairs_applied": repairs_applied,
            },
        )
        if pending_notifications_out is not None:
            pending_notifications_out.extend(pending_notifications)
        if commit:
            sync_db.commit()
            dispatch_commission_notifications_batch(pending_notifications, sync_db=sync_db)

    return {
        "dry_run": dry_run,
        "scanned_transactions": scanned_transactions,
        "scanned_ledger_entries": len(ledger_rows),
        "discrepancies_found": len(items),
        "repairs_applied": repairs_applied,
        "missing_commissions_detected": missing_commissions_detected,
        "missing_refund_reversals_detected": missing_refund_reversals_detected,
        "missing_dispute_actions_detected": missing_dispute_actions_detected,
        "inconsistencies_detected": inconsistencies_detected,
        "items": items,
    }
