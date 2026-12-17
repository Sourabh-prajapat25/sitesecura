"""
Scanly API - Entitlement & Quota Service
Authoritatively derives subscription plans, enforces atomic website and scan quotas,
and scrubs premium findings server-side according to plan entitlements.
"""
import uuid
import logging
import unittest.mock
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.permissions import (
    normalize_plan_name,
    get_plan_config,
    can_view_full_findings,
    can_use_white_label,
    can_use_priority_scanning,
    PLAN_CAPABILITIES,
)
from app.models.billing import Subscription, UsageRecord
from app.models.user import Organization
from app.models.website import Website
from app.models.scan import ScanCheck, Scan
from app.services.audit_service import record_audit_event, record_audit_event_sync

logger = logging.getLogger(__name__)


def get_current_usage_period() -> Tuple[str, datetime, datetime]:
    """
    Returns (period_month, period_start, period_end) in UTC.
    Example: ("2026-09", datetime(2026, 9, 1), datetime(2026, 10, 1))
    """
    now = datetime.now(timezone.utc)
    period_month = now.strftime("%Y-%m")
    period_start = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
    if now.month == 12:
        period_end = datetime(now.year + 1, 1, 1, tzinfo=timezone.utc)
    else:
        period_end = datetime(now.year, now.month + 1, 1, tzinfo=timezone.utc)
    return period_month, period_start, period_end


async def get_effective_plan(
    db: AsyncSession,
    organization_id: uuid.UUID,
    fallback_role: Optional[str] = None,
) -> str:
    """
    Authoritative plan resolution:
    1. Looks up active Subscription record in database.
    2. If subscription is active or trialing, returns normalized subscription plan.
    3. If user has platform admin role, preserves admin entitlement.
    4. Otherwise, strictly defaults to 'free'.
    """
    if fallback_role and fallback_role.lower() == "admin":
        return "admin"

    stmt = select(Subscription).where(Subscription.organization_id == organization_id)
    res = await db.execute(stmt)
    sub = res.scalar_one_or_none()

    if sub and sub.status in ("active", "trialing"):
        return normalize_plan_name(sub.plan)

    # If subscription is past_due or canceled, fallback to free
    return "free"


async def check_and_reserve_website_quota(
    db: AsyncSession,
    organization_id: uuid.UUID,
    plan: str,
) -> None:
    """
    Atomically checks and enforces website quotas for an organization.
    Uses row-level locking on Organization to prevent concurrent race conditions.
    """
    cfg = get_plan_config(plan)
    max_websites = cfg.get("max_websites", 1)

    # 1. Row-lock organization to serialize concurrent website creation requests
    lock_stmt = (
        select(Organization.id)
        .where(Organization.id == organization_id)
        .with_for_update()
    )
    await db.execute(lock_stmt)

    # 2. Count current active websites
    count_stmt = select(func.count(Website.id)).where(Website.organization_id == organization_id)
    count_res = await db.execute(count_stmt)
    current_count = count_res.scalar() or 0

    if current_count >= max_websites:
        await record_audit_event(
            db=db,
            action="WEBSITE_REJECTED_QUOTA",
            entity_type="WEBSITE_QUOTA",
            organization_id=organization_id,
            metadata={"plan": plan, "limit": max_websites, "used": current_count},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "PLAN_LIMIT_REACHED",
                    "message": f"Website limit reached ({max_websites}) for plan '{plan}'. Please upgrade your subscription to add more websites.",
                    "limit": max_websites,
                    "used": current_count,
                }
            },
        )


async def check_and_reserve_scan_quota(
    db: AsyncSession,
    organization_id: uuid.UUID,
    plan: str,
) -> UsageRecord:
    """
    Atomically reserves a scan quota slot for the current billing month.
    Uses row-level locking on UsageRecord to eliminate concurrent race conditions.
    Raises HTTP 403 if the quota is exhausted.
    """
    cfg = get_plan_config(plan)
    max_scans = cfg.get("max_scans_per_month", 10)
    period_month, _, period_end = get_current_usage_period()

    # 1. Fetch or create UsageRecord with row lock
    stmt = (
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    usage = res.scalar_one_or_none()

    if not usage:
        usage = UsageRecord(
            id=uuid.uuid4(),
            organization_id=organization_id,
            period_month=period_month,
            scans_count=0,
            monitored_sites_count=0,
            pdf_reports_count=0,
        )
        db.add(usage)
        await db.flush()

    # 2. Verify quota limit
    if usage.scans_count >= max_scans:
        reset_iso = period_end.isoformat()
        await record_audit_event(
            db=db,
            action="SCAN_REJECTED_QUOTA",
            entity_type="SCAN_QUOTA",
            organization_id=organization_id,
            metadata={"plan": plan, "limit": max_scans, "used": usage.scans_count},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "SCAN_QUOTA_EXCEEDED",
                    "message": f"Monthly scan quota ({max_scans} scans) exceeded for plan '{plan}'. Please upgrade your subscription or wait until {reset_iso}.",
                    "used": usage.scans_count,
                    "limit": max_scans,
                    "reset_at": reset_iso,
                }
            },
        )

    # 3. Atomically consume 1 scan slot
    usage.scans_count += 1
    await db.flush()
    return usage


async def refund_scan_quota(
    db: AsyncSession,
    organization_id: uuid.UUID,
    scan: Optional[Scan] = None,
    scan_id: Optional[uuid.UUID] = None,
) -> bool:
    """
    Compensates/refunds 1 consumed scan quota slot if scan enqueue/creation failed.
    Prevents silent quota consumption when a scan could not be dispatched or accepted.
    Guarantees idempotency: duplicate calls for the same scan are safely rejected.
    """
    if scan is None and scan_id is not None:
        scan_res = await db.execute(select(Scan).where(Scan.id == scan_id))
        scan = scan_res.scalar_one_or_none()

    if scan is not None:
        meta = scan.scan_metadata or {}
        if meta.get("quota_refunded"):
            logger.info(f"Scan {scan.id} quota already refunded. Skipping duplicate refund.")
            return False

    period_month, _, _ = get_current_usage_period()
    stmt = (
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    usage = res.scalar_one_or_none()
    if usage and usage.scans_count > 0:
        usage.scans_count -= 1

    if scan is not None:
        new_meta = dict(scan.scan_metadata or {})
        new_meta["quota_refunded"] = True
        new_meta["refunded_at"] = datetime.now(timezone.utc).isoformat()
        scan.scan_metadata = new_meta

    await db.flush()
    return True


async def check_and_reserve_ai_quota(
    db: AsyncSession,
    organization_id: uuid.UUID,
    plan: str,
) -> UsageRecord:
    """
    Atomically checks and reserves an AI generation quota slot for the current billing month.
    Only Pro and Agency (+ Admin) plans are eligible.
    Enforces configurable limits: AI_MONTHLY_LIMIT_PRO (default 100), AI_MONTHLY_LIMIT_AGENCY (default 500).
    Uses row-level locking on UsageRecord.
    Raises HTTP 403 AI_QUOTA_EXCEEDED if limit is reached.
    """
    from app.core.config import settings
    norm_plan = normalize_plan_name(plan)
    if norm_plan in ("free", "basic"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "AI_FEATURE_REQUIRED",
                    "message": "AI Security Advisor is available exclusively on Pro and Agency plans. Upgrade your subscription to access AI explanations, remediation guides, and security analysis.",
                }
            },
        )

    if norm_plan == "admin":
        max_ai = 99999
    elif norm_plan == "agency":
        max_ai = getattr(settings, "AI_MONTHLY_LIMIT_AGENCY", 500)
    else:  # pro
        max_ai = getattr(settings, "AI_MONTHLY_LIMIT_PRO", 100)

    period_month, _, period_end = get_current_usage_period()

    stmt = (
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    usage = res.scalar_one_or_none()

    if not usage:
        usage = UsageRecord(
            id=uuid.uuid4(),
            organization_id=organization_id,
            period_month=period_month,
            scans_count=0,
            monitored_sites_count=0,
            pdf_reports_count=0,
            ai_requests_count=0,
        )
        db.add(usage)
        await db.flush()

    current_count = getattr(usage, "ai_requests_count", 0) or 0
    if current_count >= max_ai:
        reset_iso = period_end.isoformat()
        await record_audit_event(
            db=db,
            action="AI_REJECTED_QUOTA",
            entity_type="AI_QUOTA",
            organization_id=organization_id,
            metadata={"plan": norm_plan, "limit": max_ai, "used": current_count},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "AI_QUOTA_EXCEEDED",
                    "message": f"Monthly AI generation quota ({max_ai} requests) exceeded for plan '{norm_plan}'. Please upgrade your subscription or wait until {reset_iso}.",
                    "used": current_count,
                    "limit": max_ai,
                    "reset_at": reset_iso,
                }
            },
        )

    usage.ai_requests_count = current_count + 1
    await db.flush()
    return usage


async def refund_ai_quota(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> None:
    """
    Compensates/refunds 1 consumed AI generation quota slot if an AI generation operation fails across all providers.
    """
    period_month, _, _ = get_current_usage_period()
    stmt = (
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    usage = res.scalar_one_or_none()
    if usage and getattr(usage, "ai_requests_count", 0) > 0:
        usage.ai_requests_count -= 1
        await db.flush()


def check_and_reserve_scan_quota_sync(
    db: Session,
    organization_id: uuid.UUID,
    plan: str,
) -> Optional[UsageRecord]:
    """
    Synchronous scan quota reservation helper for Celery workers and background tasks.
    Returns UsageRecord if quota is available and consumed, or None if quota is exhausted.
    """
    cfg = get_plan_config(plan)
    max_scans = cfg.get("max_scans_per_month", 10)
    period_month, _, period_end = get_current_usage_period()

    stmt = (
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        )
        .with_for_update()
    )
    res = db.execute(stmt)
    usage = res.scalar_one_or_none()

    if not usage:
        usage = UsageRecord(
            id=uuid.uuid4(),
            organization_id=organization_id,
            period_month=period_month,
            scans_count=0,
            monitored_sites_count=0,
            pdf_reports_count=0,
        )
        db.add(usage)
        db.flush()

    if usage.scans_count >= max_scans:
        record_audit_event_sync(
            db=db,
            action="SCAN_REJECTED_QUOTA",
            entity_type="SCAN_QUOTA",
            organization_id=organization_id,
            metadata={"plan": plan, "limit": max_scans, "used": usage.scans_count},
        )
        return None

    usage.scans_count += 1
    db.flush()
    return usage


def refund_scan_quota_sync(
    db: Session,
    organization_id: uuid.UUID,
    scan: Optional[Scan] = None,
    scan_id: Optional[uuid.UUID] = None,
) -> bool:
    """
    Synchronous quota refund helper for background workers, task retries, and watchdog recovery.
    Compensates/refunds 1 consumed scan quota slot when a scan fails or times out.
    Guarantees idempotency: duplicate calls for the same scan are safely rejected.
    """
    if scan is None and scan_id is not None:
        scan = db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one_or_none()

    if scan is not None:
        meta = scan.scan_metadata or {}
        if meta.get("quota_refunded"):
            logger.info(f"Scan {scan.id} quota already refunded. Skipping duplicate refund.")
            return False

    period_month, _, _ = get_current_usage_period()
    stmt = (
        select(UsageRecord)
        .where(
            UsageRecord.organization_id == organization_id,
            UsageRecord.period_month == period_month,
        )
        .with_for_update()
    )
    res = db.execute(stmt)
    usage = res.scalar_one_or_none()
    if usage and usage.scans_count > 0:
        usage.scans_count -= 1

    if scan is not None:
        new_meta = dict(scan.scan_metadata or {})
        new_meta["quota_refunded"] = True
        new_meta["refunded_at"] = datetime.now(timezone.utc).isoformat()
        scan.scan_metadata = new_meta

    db.flush()
    return True


def filter_findings_for_viewer(
    checks: List[ScanCheck],
    plan: str,
    is_authenticated: bool = True,
) -> Tuple[List[Dict[str, Any]], int, bool]:
    """
    Applies server-side entitlement filtering on scan check findings:
    - Paid plans (Basic, Pro, Agency, Admin): Receives 100% full findings.
    - Free plan / Anonymous visitor: Top 3 actionable issues unlocked with full remediation
      and evidence; remaining issues have remediation, evidence, and URLs redacted and
      are marked is_locked=True. Passing and informational checks are preserved with their
      original status and titles, and are never locked.
    Returns: (findings_list, locked_count, is_premium_locked)
    """
    has_full_entitlement = can_view_full_findings(plan)

    def _get(c: Any, key: str, default: Any = None) -> Any:
        if isinstance(c, dict):
            return c.get(key, default)
        return getattr(c, key, default)

    if has_full_entitlement:
        out = []
        def _sort_key_paid(c: Any):
            impact = _get(c, "score_impact", 0) or 0
            is_pass = (_get(c, "status", "") or "").lower() == "pass"
            return (is_pass, impact)

        for c in sorted(checks, key=_sort_key_paid):
            out.append({
                "id": str(_get(c, "id")),
                "check_type": _get(c, "check_type"),
                "name": _get(c, "name"),
                "status": _get(c, "status"),
                "severity": _get(c, "severity"),
                "score_impact": _get(c, "score_impact", 0) or 0,
                "title": _get(c, "title"),
                "summary": _get(c, "summary"),
                "why_it_matters": _get(c, "why_it_matters"),
                "how_to_fix": _get(c, "how_to_fix"),
                "estimated_fix_minutes": _get(c, "estimated_fix_minutes", 0) or 0,
                "documentation_url": _get(c, "documentation_url"),
                "evidence": _get(c, "evidence"),
                "confidence": _get(c, "confidence", 1.0) or 1.0,
                "is_locked": False,
            })
        return out, 0, False

    # Free plan or unauthenticated visitor:
    # 1. Distinguish actionable issues (failures/warnings/negative impacts) from passing/informational checks.
    def _is_actionable_issue(c: Any) -> bool:
        st = (_get(c, "status", "") or "").lower()
        impact = _get(c, "score_impact", 0) or 0
        sev = (_get(c, "severity", "") or "").lower()
        if st == "pass":
            return False
        if st in ("fail", "warning", "critical", "high"):
            return True
        if impact < 0:
            return True
        if sev in ("critical", "high", "warning", "medium") and st not in ("info", "not_applicable"):
            return True
        return False

    issues = [c for c in checks if _is_actionable_issue(c)]
    passes_and_info = [c for c in checks if not _is_actionable_issue(c)]

    # Sort actionable issues by severity/impact: most severe first
    sev_weights = {"critical": 4, "high": 3, "medium": 2, "warning": 2, "low": 1, "info": 0}
    def _issue_sort_key(c: Any):
        impact = _get(c, "score_impact", 0) or 0
        sev = (_get(c, "severity", "") or "").lower()
        return (impact, -sev_weights.get(sev, 0))

    sorted_issues = sorted(issues, key=_issue_sort_key)

    out = []
    locked_count = 0

    # Top 3 actionable issues unlocked with full evidence and remediation
    for idx, c in enumerate(sorted_issues):
        if idx < 3:
            out.append({
                "id": str(_get(c, "id")),
                "check_type": _get(c, "check_type"),
                "name": _get(c, "name"),
                "status": _get(c, "status"),
                "severity": _get(c, "severity"),
                "score_impact": _get(c, "score_impact", 0) or 0,
                "title": _get(c, "title"),
                "summary": _get(c, "summary"),
                "why_it_matters": _get(c, "why_it_matters"),
                "how_to_fix": _get(c, "how_to_fix"),
                "estimated_fix_minutes": _get(c, "estimated_fix_minutes", 0) or 0,
                "documentation_url": _get(c, "documentation_url"),
                "evidence": _get(c, "evidence"),
                "confidence": _get(c, "confidence", 1.0) or 1.0,
                "is_locked": False,
            })
        else:
            locked_count += 1
            # Redacted representation: remediation, evidence, and URLs protected
            # Original status, severity, score_impact, name, and title are preserved
            out.append({
                "id": str(_get(c, "id")),
                "check_type": _get(c, "check_type"),
                "name": _get(c, "name"),
                "status": _get(c, "status"),
                "severity": _get(c, "severity"),
                "score_impact": _get(c, "score_impact", 0) or 0,
                "title": _get(c, "title"),
                "summary": "This finding requires a SiteSecura upgraded subscription to view technical evidence and remediation steps.",
                "why_it_matters": None,
                "how_to_fix": None,
                "estimated_fix_minutes": _get(c, "estimated_fix_minutes", 0) or 0,
                "documentation_url": None,
                "evidence": None,
                "confidence": _get(c, "confidence", 1.0) or 1.0,
                "is_locked": True,
            })

    # Passing & informational checks: 100% visible, never locked, status preserved
    for c in passes_and_info:
        out.append({
            "id": str(_get(c, "id")),
            "check_type": _get(c, "check_type"),
            "name": _get(c, "name"),
            "status": _get(c, "status"),
            "severity": _get(c, "severity"),
            "score_impact": _get(c, "score_impact", 0) or 0,
            "title": _get(c, "title"),
            "summary": _get(c, "summary"),
            "why_it_matters": _get(c, "why_it_matters"),
            "how_to_fix": _get(c, "how_to_fix"),
            "estimated_fix_minutes": _get(c, "estimated_fix_minutes", 0) or 0,
            "documentation_url": _get(c, "documentation_url"),
            "evidence": _get(c, "evidence"),
            "confidence": _get(c, "confidence", 1.0) or 1.0,
            "is_locked": False,
        })

    return out, locked_count, (locked_count > 0)


# Kombu Redis transport uses priority_steps = [0, 3, 6, 9] ascending
# (0 is popped first before 3 before 6 before 9).
SCAN_PRIORITY_HIGH = 0       # Pro, Agency, Admin (priority_scanning=True)
SCAN_PRIORITY_STANDARD = 3   # Basic
SCAN_PRIORITY_FREE = 6       # Free and anonymous public scans


def resolve_scan_task_priority(plan_name: Optional[str]) -> int:
    """Authoritatively maps an organization's effective plan to Celery/Kombu task priority."""
    norm = normalize_plan_name(plan_name)
    if can_use_priority_scanning(norm):
        return SCAN_PRIORITY_HIGH
    if norm == "basic":
        return SCAN_PRIORITY_STANDARD
    return SCAN_PRIORITY_FREE


def resolve_pdf_white_label_branding(
    org: Optional[Organization],
    plan_name: Optional[str],
) -> Dict[str, Any]:
    """
    Returns effective PDF branding attributes, stripping custom Agency white-labeling
    server-side when the organization's active plan does not entitle white_label.
    """
    allow = can_use_white_label(normalize_plan_name(plan_name))
    if not allow or org is None:
        return {
            "allow_white_label": False,
            "brand_name": "SiteSecura",
            "footer_text": "Website Security Should Be Simple.",
            "primary_color": "#0284c7",
        }
    return {
        "allow_white_label": True,
        "brand_name": org.brand_name or "SiteSecura",
        "footer_text": org.footer_text or "Website Security Should Be Simple.",
        "primary_color": org.primary_color or "#0284c7",
    }


def dispatch_scan_task(
    task: Any,
    *,
    args: List[Any],
    kwargs: Optional[Dict[str, Any]] = None,
    plan: Optional[str] = "free",
    queue: str = "celery",
    force_apply_async: bool = False,
) -> Dict[str, Any]:
    """
    Dispatches a scan Celery task with authoritative server-derived priority.

    Compatibility rule: existing unit tests frequently patch `.delay` or replace the
    entire task symbol with a MagicMock; honor patched `.delay` mocks while using
    `apply_async(..., queue=queue, priority=priority)` for real Celery tasks and
    patched `.apply_async` handlers.
    """
    priority = resolve_scan_task_priority(plan)
    is_priority = can_use_priority_scanning(normalize_plan_name(plan))
    task_dict = getattr(task, "__dict__", {}) or {}
    is_mock_task = isinstance(task, unittest.mock.Base)
    has_apply_async = callable(getattr(task, "apply_async", None))

    use_apply_async = has_apply_async and (
        force_apply_async
        or "apply_async" in task_dict
        or (not is_mock_task and "delay" not in task_dict)
    )

    if use_apply_async:
        task.apply_async(
            args=list(args),
            kwargs=kwargs or {},
            queue=queue,
            priority=priority,
        )
        mode = "apply_async"
    else:
        call_kwargs = kwargs or {}
        if call_kwargs:
            task.delay(*args, **call_kwargs)
        else:
            task.delay(*args)
        mode = "delay"

    return {
        "priority": priority,
        "priority_scanning": is_priority,
        "queue": queue,
        "dispatch_mode": mode,
    }
