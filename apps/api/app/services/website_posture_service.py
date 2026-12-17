"""
Shared website posture resolution service used across Overview (/dashboard/overview)
and Portfolio (/websites) endpoints to guarantee identical calculation rules,
batched N+1-free SQL lookups, and strict plan-entitled finding visibility.
"""
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.scan import Scan
from app.models.verification import SecurityVerification, VerificationStatus
from app.models.website import Website
from app.services.entitlement_service import filter_findings_for_viewer


def as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


async def load_latest_completed_scans(
    db: AsyncSession,
    organization_id: uuid.UUID,
    websites: List[Website],
) -> Dict[uuid.UUID, Scan]:
    """
    Batch-loads the latest valid completed scan (with checks) per website without N+1 queries.
    Prefers Website.last_scan_id when completed+scored, otherwise falls back to newest completed scan.
    """
    if not websites:
        return {}

    latest_by_site: Dict[uuid.UUID, Scan] = {}
    explicit_scan_ids = [w.last_scan_id for w in websites if w.last_scan_id is not None]
    scans_by_id: Dict[uuid.UUID, Scan] = {}

    if explicit_scan_ids:
        explicit_stmt = (
            select(Scan)
            .options(selectinload(Scan.checks))
            .where(
                Scan.organization_id == organization_id,
                Scan.id.in_(explicit_scan_ids),
                Scan.status == "completed",
                Scan.score.is_not(None),
            )
        )
        for sc in (await db.execute(explicit_stmt)).scalars().all():
            scans_by_id[sc.id] = sc

    websites_needing_fallback: List[uuid.UUID] = []
    for w in websites:
        if w.last_scan_id and w.last_scan_id in scans_by_id:
            latest_by_site[w.id] = scans_by_id[w.last_scan_id]
        else:
            websites_needing_fallback.append(w.id)

    if websites_needing_fallback:
        fallback_stmt = (
            select(Scan)
            .options(selectinload(Scan.checks))
            .where(
                Scan.organization_id == organization_id,
                Scan.website_id.in_(websites_needing_fallback),
                Scan.status == "completed",
                Scan.score.is_not(None),
            )
            .order_by(desc(Scan.completed_at), desc(Scan.created_at))
        )
        for sc in (await db.execute(fallback_stmt)).scalars().all():
            if sc.website_id and sc.website_id not in latest_by_site:
                latest_by_site[sc.website_id] = sc

    return latest_by_site


async def load_verified_website_ids(
    db: AsyncSession,
    website_ids: List[uuid.UUID],
    now: Optional[datetime] = None,
) -> Set[uuid.UUID]:
    if not website_ids:
        return set()
    ref_now = now or datetime.now(timezone.utc)
    stmt = select(SecurityVerification.website_id, SecurityVerification.expires_at).where(
        SecurityVerification.website_id.in_(website_ids),
        SecurityVerification.status == VerificationStatus.VERIFIED.value,
    )
    verified: Set[uuid.UUID] = set()
    for row in (await db.execute(stmt)).all():
        exp = as_utc(row.expires_at)
        if exp is None or exp > ref_now:
            verified.add(row.website_id)
    return verified


def summarize_scan_findings_for_plan(
    scan: Scan,
    plan: str,
) -> Tuple[int, int, int, int, Optional[int]]:
    """
    Classifies unlocked scan findings under the caller's plan entitlement into:
    (secure_count, warning_count, critical_count, locked_excluded, nearest_ssl_days_remaining).
    """
    checks = list(scan.checks or [])
    nearest_ssl_days: Optional[int] = None
    for chk in checks:
        if chk.check_type in ("ssl_expiration", "ssl_validity") and isinstance(chk.technical_details, dict):
            raw_days = chk.technical_details.get("days_remaining")
            if isinstance(raw_days, (int, float)):
                days_int = int(raw_days)
                if nearest_ssl_days is None or days_int < nearest_ssl_days:
                    nearest_ssl_days = days_int

    filtered_findings, locked_cnt, _ = filter_findings_for_viewer(
        checks,
        plan=plan,
        is_authenticated=True,
    )

    secure = 0
    warnings = 0
    critical = 0
    for item in filtered_findings:
        if item.get("is_locked"):
            continue
        st = (item.get("status") or "").lower()
        sev = (item.get("severity") or "").lower()
        impact = int(item.get("score_impact") or 0)

        if st == "pass":
            secure += 1
        elif st == "critical" or sev == "critical":
            critical += 1
        elif (
            st in ("warning", "fail", "failed", "high")
            or impact < 0
            or (sev in ("high", "medium", "warning", "low") and st not in ("info", "not_applicable", "unknown"))
        ):
            warnings += 1

    return secure, warnings, critical, locked_cnt, nearest_ssl_days
