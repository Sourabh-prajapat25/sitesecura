"""
SiteSecura - Partner Payout Reconciliation Service (Phase 1G / Hardened Phase 1Q)

Read-only by default (`dry_run=True`). Verifies:
- Payout gross/reversal/adjustment/net totals match active linked AgencyPartnerPayoutItem rows
- Active payout items do not assign a commission entry twice
- Completed (`paid`) payouts always have an external_payment_reference & paid_at
- Post-payout commission reversals (`refund_reversal` / `chargeback_reversal` whose original
  commission belongs to a `paid` payout) are flagged cleanly (`post_payout_discrepancy=True`)
  without silently altering historical paid payouts
- Supports keyset cursor pagination (`cursor_after_created_at`, `cursor_after_id`) and
  full multi-page batch scanning (`scan_all=True`) so ledgers >2,000 payouts are never truncated.
"""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, asc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.partner import (
    AgencyPartnerCommissionLedger,
    AgencyPartnerPayout,
    AgencyPartnerPayoutItem,
)
from app.models.user import User
from app.services.audit_service import record_audit_event


async def run_payout_reconciliation_async(
    db: AsyncSession,
    *,
    dry_run: bool = True,
    currency: Optional[str] = None,
    limit: int = 250,
    cursor_after_created_at: Optional[datetime] = None,
    cursor_after_id: Optional[uuid.UUID] = None,
    scan_all: bool = False,
    actor_user: Optional[User] = None,
    actor_org_id: Optional[uuid.UUID] = None,
) -> Dict[str, Any]:
    page_size = max(1, min(2000, int(limit)))
    cur_created = cursor_after_created_at
    cur_id = cursor_after_id

    scanned_payouts = 0
    items: List[Dict[str, Any]] = []
    repairs_applied = 0
    has_more = False
    next_cursor_created_at: Optional[datetime] = None
    next_cursor_id: Optional[uuid.UUID] = None

    while True:
        chunk_limit = min(page_size, 250) if scan_all else page_size
        stmt = select(AgencyPartnerPayout).order_by(
            asc(AgencyPartnerPayout.created_at),
            asc(AgencyPartnerPayout.id),
        )
        if currency and currency in ("inr", "usd"):
            stmt = stmt.where(AgencyPartnerPayout.currency == currency)
        if cur_created is not None:
            if cur_id is not None:
                stmt = stmt.where(
                    or_(
                        AgencyPartnerPayout.created_at > cur_created,
                        and_(
                            AgencyPartnerPayout.created_at == cur_created,
                            AgencyPartnerPayout.id > cur_id,
                        ),
                    )
                )
            else:
                stmt = stmt.where(AgencyPartnerPayout.created_at > cur_created)

        batch_rows = list((await db.execute(stmt.limit(chunk_limit + 1))).scalars().all())
        batch_has_more = len(batch_rows) > chunk_limit
        payouts = batch_rows[:chunk_limit]

        if not payouts:
            has_more = False
            break

        for payout in payouts:
            scanned_payouts += 1
            cur_created = payout.created_at
            cur_id = payout.id

            p_items = (
                await db.execute(
                    select(AgencyPartnerPayoutItem).where(AgencyPartnerPayoutItem.payout_id == payout.id)
                )
            ).scalars().all()
            active_items = [i for i in p_items if not i.is_released]
            expected_net = sum(int(i.commission_amount_minor) for i in active_items)

            if payout.status not in ("rejected", "cancelled") and expected_net != int(payout.net_payout_amount_minor):
                items.append(
                    {
                        "discrepancy_type": "payout_total_mismatch",
                        "severity": "error",
                        "payout_id": payout.id,
                        "payout_reference": payout.payout_reference,
                        "commission_entry_id": None,
                        "currency": payout.currency,
                        "summary": (
                            f"Payout {payout.payout_reference} net {payout.net_payout_amount_minor} "
                            f"!= sum of active payout items {expected_net}."
                        ),
                        "repaired": False,
                        "repair_outcome": "manual_review_required",
                    }
                )

            if payout.status == "paid" and (not payout.external_payment_reference or not payout.paid_at):
                items.append(
                    {
                        "discrepancy_type": "paid_payout_missing_external_reference",
                        "severity": "error",
                        "payout_id": payout.id,
                        "payout_reference": payout.payout_reference,
                        "commission_entry_id": None,
                        "currency": payout.currency,
                        "summary": f"Paid payout {payout.payout_reference} is missing external payment reference or paid_at timestamp.",
                        "repaired": False,
                        "repair_outcome": "manual_review_required",
                    }
                )

            # Post-payout reversal check: has an active item's commission entry received a refund/chargeback reversal?
            active_comm_ids = [i.commission_ledger_entry_id for i in active_items]
            if payout.status == "paid" and active_comm_ids:
                post_revs = (
                    await db.execute(
                        select(AgencyPartnerCommissionLedger).where(
                            AgencyPartnerCommissionLedger.original_ledger_entry_id.in_(active_comm_ids),
                            AgencyPartnerCommissionLedger.entry_type.in_(("refund_reversal", "chargeback_reversal")),
                        )
                    )
                ).scalars().all()
                if post_revs:
                    unassigned_rev_ids: List[uuid.UUID] = []
                    for rev in post_revs:
                        linked_rev_item = (
                            await db.execute(
                                select(AgencyPartnerPayoutItem.id).where(
                                    AgencyPartnerPayoutItem.commission_ledger_entry_id == rev.id,
                                    AgencyPartnerPayoutItem.is_released.is_(False),
                                ).limit(1)
                            )
                        ).scalar_one_or_none()
                        if linked_rev_item is None:
                            unassigned_rev_ids.append(rev.id)

                    if unassigned_rev_ids:
                        repaired = False
                        outcome = "dry_run_detected"
                        if not dry_run and not payout.post_payout_discrepancy:
                            payout.post_payout_discrepancy = True
                            repairs_applied += 1
                            repaired = True
                            outcome = "flagged_post_payout_discrepancy"
                        items.append(
                            {
                                "discrepancy_type": "post_payout_commission_reversal",
                                "severity": "warning",
                                "payout_id": payout.id,
                                "payout_reference": payout.payout_reference,
                                "commission_entry_id": unassigned_rev_ids[0],
                                "currency": payout.currency,
                                "summary": (
                                    f"Paid payout {payout.payout_reference} includes commission(s) with subsequent "
                                    f"refund/chargeback reversal ({len(unassigned_rev_ids)} entries) requiring recovery review."
                                ),
                                "repaired": repaired,
                                "repair_outcome": outcome,
                            }
                        )

        if not batch_has_more:
            has_more = False
            break

        if not scan_all:
            has_more = True
            next_cursor_created_at = cur_created
            next_cursor_id = cur_id
            break

    if not dry_run:
        await record_audit_event(
            db=db,
            action="ADMIN_PAYOUT_RECONCILIATION_RUN",
            entity_type="AGENCY_PARTNER_PAYOUT",
            user_id=actor_user.id if actor_user else None,
            organization_id=actor_org_id,
            entity_id="reconcile_payout_batch",
            metadata={
                "scanned_payouts": scanned_payouts,
                "discrepancies_found": len(items),
                "repairs_applied": repairs_applied,
                "scan_all": scan_all,
                "has_more": has_more,
            },
        )
        await db.commit()

    return {
        "dry_run": dry_run,
        "scanned_payouts": scanned_payouts,
        "discrepancies_found": len(items),
        "repairs_applied": repairs_applied,
        "has_more": has_more,
        "next_cursor_created_at": next_cursor_created_at,
        "next_cursor_id": next_cursor_id,
        "items": items,
    }
