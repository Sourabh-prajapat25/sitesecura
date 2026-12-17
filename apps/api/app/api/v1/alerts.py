"""
Scanly API - Alerts & Notifications Workspace Endpoints
Strictly tenant-scoped alert summary, filtered/paginated overview, investigation detail,
lifecycle updates (read / unread / dismissed), bulk status, mark-all-read, and audit logs.
"""
import math
import os
import uuid
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import asc, case, desc, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import AuthContext, get_current_auth_context
from app.db.session import get_db
from app.models.alert import Alert, AuditLog
from app.models.scan import Report, Scan
from app.models.website import Website
from app.schemas.shared import (
    AlertBulkStatusRequest,
    AlertBulkStatusResponse,
    AlertDetailResponse,
    AlertFilterWebsiteOption,
    AlertMarkAllReadResponse,
    AlertOverviewResponse,
    AlertOverviewSummary,
    AlertPortfolioItem,
    AlertRelatedFinding,
    AlertResponse,
    AlertSummaryResponse,
    AlertUpdateStatusRequest,
    AuditLogResponse,
)
from app.services.audit_service import record_audit_event
from app.services.entitlement_service import filter_findings_for_viewer

router = APIRouter(prefix="/alerts", tags=["Alerts"])

SEVERITY_RANK_SQL = case(
    (func.lower(Alert.severity) == "critical", 5),
    (func.lower(Alert.severity) == "high", 4),
    (func.lower(Alert.severity).in_(["medium", "warning"]), 3),
    (func.lower(Alert.severity) == "low", 2),
    (func.lower(Alert.severity) == "info", 1),
    else_=0,
)


def _escape_like(raw: str) -> str:
    escaped = raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _require_non_viewer(auth: AuthContext, message: str) -> None:
    if auth.role == "viewer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": message}},
        )


def _select_related_findings_for_alert(
    alert: Alert,
    filtered_findings: List[Dict],
) -> tuple[List[AlertRelatedFinding], bool]:
    """Selects genuine unlocked findings relevant to an alert from its linked scan."""
    al_type = (alert.type or "").lower()
    redacted_any = any(bool(item.get("is_locked")) for item in filtered_findings)

    def _is_actionable(item: Dict) -> bool:
        st = (item.get("status") or "").lower()
        impact = int(item.get("score_impact") or 0)
        sev = (item.get("severity") or "").lower()
        if st == "pass":
            return False
        if st in ("fail", "failed", "warning", "critical", "high") or impact < 0:
            return True
        return sev in ("critical", "high", "medium", "warning") and st not in ("info", "not_applicable")

    unlocked_actionable = [
        item for item in filtered_findings if not item.get("is_locked") and _is_actionable(item)
    ]

    if al_type in ("ssl_expiring", "ssl_expiry"):
        preferred = [
            item
            for item in unlocked_actionable
            if (item.get("check_type") or "").lower() in ("ssl_expiration", "ssl_validity", "ssl")
        ]
    elif al_type == "critical_finding":
        preferred = [
            item
            for item in unlocked_actionable
            if (item.get("severity") or "").lower() == "critical"
            or (item.get("status") or "").lower() == "critical"
        ]
    elif al_type == "dns_change":
        preferred = [
            item
            for item in unlocked_actionable
            if "dns" in (item.get("check_type") or "").lower()
        ]
    elif al_type in ("header_removed", "header_change"):
        preferred = [
            item
            for item in unlocked_actionable
            if "header" in (item.get("check_type") or "").lower()
        ]
    else:
        preferred = unlocked_actionable

    chosen = (preferred or unlocked_actionable)[:3]
    out = [
        AlertRelatedFinding(
            check_id=uuid.UUID(str(item["id"])),
            check_type=str(item.get("check_type") or ""),
            title=str(item.get("title") or item.get("name") or "Security Finding"),
            status=str(item.get("status") or ""),
            severity=str(item.get("severity") or "info"),
            summary=item.get("summary"),
            why_it_matters=item.get("why_it_matters"),
            how_to_fix=item.get("how_to_fix"),
            documentation_url=item.get("documentation_url"),
            evidence=item.get("evidence"),
        )
        for item in chosen
    ]
    return out, redacted_any


@router.get("/summary", response_model=AlertSummaryResponse)
async def get_alerts_summary(
    limit: int = Query(15, ge=1, le=50),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Returns real tenant-scoped unread count and recent active (unread/read) alerts."""
    org_id = auth.organization.id

    unread_stmt = select(func.count(Alert.id)).where(
        Alert.organization_id == org_id,
        Alert.status == "unread",
    )
    unread_count = int((await db.execute(unread_stmt)).scalar() or 0)

    active_stmt = select(func.count(Alert.id)).where(
        Alert.organization_id == org_id,
        Alert.status.in_(["unread", "read"]),
    )
    active_count = int((await db.execute(active_stmt)).scalar() or 0)

    unread_priority = case((Alert.status == "unread", 0), else_=1)
    list_stmt = (
        select(Alert)
        .where(
            Alert.organization_id == org_id,
            Alert.status.in_(["unread", "read"]),
        )
        .order_by(unread_priority, desc(Alert.created_at))
        .limit(limit)
    )
    alerts = (await db.execute(list_stmt)).scalars().all()

    return AlertSummaryResponse(
        unread_count=unread_count,
        active_count=active_count,
        alerts=[AlertResponse.model_validate(a) for a in alerts],
    )


@router.get("/overview", response_model=AlertOverviewResponse)
async def get_alerts_overview(
    q: Optional[str] = Query(None, max_length=120),
    search: Optional[str] = Query(None, max_length=120),
    status_filter: str = Query("active", alias="status", pattern="^(active|all|unread|read|dismissed)$"),
    severity: str = Query("all", pattern="^(all|critical|high|medium|warning|medium_warning|low|info)$"),
    sort: str = Query("newest", pattern="^(newest|oldest|severity_desc|severity_asc|website)$"),
    website_id: Optional[uuid.UUID] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=50),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns tenant-scoped alert lifecycle/severity summary counts, affected website filter options,
    and server-side filtered, sorted, paginated alerts without N+1 queries.
    """
    org_id = auth.organization.id

    # 1. Authoritative tenant summary counts (never conflate read/dismissed with resolved)
    summary_stmt = select(Alert.status, Alert.severity, func.count(Alert.id)).where(
        Alert.organization_id == org_id
    ).group_by(Alert.status, Alert.severity)
    summary_rows = (await db.execute(summary_stmt)).all()

    summary = AlertOverviewSummary()
    for al_status, al_severity, cnt_raw in summary_rows:
        cnt = int(cnt_raw or 0)
        st = (al_status or "").lower()
        sev = (al_severity or "").lower()
        summary.total_all += cnt
        if st in ("unread", "read"):
            summary.total_active += cnt
            if st == "unread":
                summary.unread_count += cnt
            else:
                summary.read_count += cnt

            if sev == "critical":
                summary.critical_active_count += cnt
            elif sev == "high":
                summary.high_active_count += cnt
            elif sev in ("medium", "warning"):
                summary.medium_warning_active_count += cnt
            elif sev == "low":
                summary.low_active_count += cnt
            elif sev == "info":
                summary.info_active_count += cnt
        elif st == "dismissed":
            summary.dismissed_count += cnt

    # 2. Tenant websites referenced by alerts (for website filter dropdown)
    site_opts_stmt = (
        select(Website.id, Website.name, Website.normalized_domain)
        .where(
            Website.organization_id == org_id,
            Website.id.in_(
                select(Alert.website_id).where(
                    Alert.organization_id == org_id,
                    Alert.website_id.is_not(None),
                )
            ),
        )
        .order_by(asc(Website.normalized_domain))
    )
    website_options = [
        AlertFilterWebsiteOption(id=row.id, name=row.name, normalized_domain=row.normalized_domain)
        for row in (await db.execute(site_opts_stmt)).all()
    ]

    # 3. Filtered query conditions
    filters = [Alert.organization_id == org_id]
    if status_filter == "active":
        filters.append(Alert.status.in_(["unread", "read"]))
    elif status_filter != "all":
        filters.append(Alert.status == status_filter)

    if severity != "all":
        if severity in ("medium", "warning", "medium_warning"):
            filters.append(func.lower(Alert.severity).in_(["medium", "warning"]))
        else:
            filters.append(func.lower(Alert.severity) == severity)

    if website_id is not None:
        filters.append(Alert.website_id == website_id)

    trimmed_q = (q if q is not None else (search or "")).strip()
    if trimmed_q:
        pattern = _escape_like(trimmed_q)
        filters.append(
            or_(
                Alert.title.ilike(pattern, escape="\\"),
                Alert.message.ilike(pattern, escape="\\"),
                Alert.type.ilike(pattern, escape="\\"),
                Website.name.ilike(pattern, escape="\\"),
                Website.normalized_domain.ilike(pattern, escape="\\"),
            )
        )

    count_stmt = (
        select(func.count(Alert.id))
        .select_from(Alert)
        .outerjoin(
            Website,
            (Alert.website_id == Website.id) & (Website.organization_id == org_id),
        )
        .where(*filters)
    )
    total_matching = int((await db.execute(count_stmt)).scalar() or 0)
    total_pages = max(1, math.ceil(total_matching / page_size)) if total_matching > 0 else 1
    clamped_page = min(page, total_pages)
    offset = (clamped_page - 1) * page_size

    if sort == "oldest":
        order_clauses = [asc(Alert.created_at), asc(Alert.id)]
    elif sort == "severity_desc":
        order_clauses = [desc(SEVERITY_RANK_SQL), desc(Alert.created_at), asc(Alert.id)]
    elif sort == "severity_asc":
        order_clauses = [asc(SEVERITY_RANK_SQL), desc(Alert.created_at), asc(Alert.id)]
    elif sort == "website":
        order_clauses = [asc(func.coalesce(Website.normalized_domain, "zzz")), desc(Alert.created_at), asc(Alert.id)]
    else:  # newest
        order_clauses = [desc(Alert.created_at), asc(Alert.id)]

    data_stmt = (
        select(
            Alert,
            Website.name.label("website_name"),
            Website.normalized_domain.label("website_domain"),
            Scan.score.label("scan_score"),
            Scan.risk_level.label("scan_risk_level"),
            Report.id.label("report_id"),
            Report.report_number.label("report_number"),
            Report.pdf_path.label("report_pdf_path"),
        )
        .outerjoin(
            Website,
            (Alert.website_id == Website.id) & (Website.organization_id == org_id),
        )
        .outerjoin(
            Scan,
            (Alert.scan_id == Scan.id) & (Scan.organization_id == org_id),
        )
        .outerjoin(
            Report,
            (Alert.scan_id == Report.scan_id) & (Report.organization_id == org_id),
        )
        .where(*filters)
        .order_by(*order_clauses)
        .offset(offset)
        .limit(page_size)
    )
    rows = (await db.execute(data_stmt)).all()

    items: List[AlertPortfolioItem] = []
    for row in rows:
        al: Alert = row[0]
        rep_pdf_path = row.report_pdf_path
        items.append(
            AlertPortfolioItem(
                id=al.id,
                organization_id=al.organization_id,
                website_id=al.website_id,
                website_name=row.website_name,
                website_domain=row.website_domain,
                scan_id=al.scan_id,
                scan_score=row.scan_score,
                scan_risk_level=row.scan_risk_level,
                report_id=row.report_id,
                report_number=row.report_number,
                has_pdf_artifact=bool(rep_pdf_path and os.path.exists(rep_pdf_path)),
                type=al.type,
                severity=al.severity,
                title=al.title,
                message=al.message,
                status=al.status,
                sent_at=al.sent_at,
                created_at=al.created_at,
                updated_at=al.updated_at,
            )
        )

    return AlertOverviewResponse(
        summary=summary,
        websites=website_options,
        total_matching=total_matching,
        page=clamped_page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )


@router.post("/mark-all-read", response_model=AlertMarkAllReadResponse)
async def mark_all_alerts_read(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Marks all unread alerts in the authenticated organization as read (non-viewers)."""
    _require_non_viewer(auth, "Viewers cannot mark alerts as read.")

    org_id = auth.organization.id
    stmt = (
        update(Alert)
        .where(
            Alert.organization_id == org_id,
            Alert.status == "unread",
        )
        .values(status="read")
    )
    res = await db.execute(stmt)
    updated_count = int(res.rowcount or 0)
    await db.commit()

    if updated_count > 0:
        await record_audit_event(
            db=db,
            action="ALERTS_MARKED_ALL_READ",
            entity_type="ALERT",
            organization_id=org_id,
            user_id=auth.user.id,
            metadata={"updated_count": updated_count},
        )

    return AlertMarkAllReadResponse(status="ok", updated_count=updated_count)


@router.post("/bulk-status", response_model=AlertBulkStatusResponse)
async def bulk_update_alert_status(
    req: AlertBulkStatusRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Updates status (unread/read/dismissed) for selected alerts strictly scoped to active organization."""
    _require_non_viewer(auth, "Viewers cannot modify alert statuses.")

    org_id = auth.organization.id
    stmt = (
        update(Alert)
        .where(
            Alert.organization_id == org_id,
            Alert.id.in_(req.alert_ids),
        )
        .values(status=req.status)
    )
    res = await db.execute(stmt)
    updated_count = int(res.rowcount or 0)
    await db.commit()

    if updated_count > 0:
        await record_audit_event(
            db=db,
            action="ALERTS_BULK_UPDATED",
            entity_type="ALERT",
            organization_id=org_id,
            user_id=auth.user.id,
            metadata={"status": req.status, "updated_count": updated_count},
        )

    return AlertBulkStatusResponse(status="ok", updated_count=updated_count)


@router.get("/audit-logs", response_model=List[AuditLogResponse])
async def list_audit_logs(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves immutable security audit trail strictly scoped to active organization."""
    stmt = (
        select(AuditLog)
        .where(AuditLog.organization_id == auth.organization.id)
        .order_by(desc(AuditLog.created_at))
        .limit(100)
    )
    result = await db.execute(stmt)
    logs = result.scalars().all()
    return [AuditLogResponse.model_validate(l) for l in logs]


@router.get("", response_model=List[AlertResponse])
async def list_alerts(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves recent in-app security alerts for the user's organization."""
    stmt = (
        select(Alert)
        .where(Alert.organization_id == auth.organization.id)
        .order_by(desc(Alert.created_at))
        .limit(50)
    )
    result = await db.execute(stmt)
    alerts = result.scalars().all()
    return [AlertResponse.model_validate(a) for a in alerts]


@router.get("/{alert_id}", response_model=AlertDetailResponse)
async def get_alert_detail(
    alert_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves detailed tenant-scoped alert investigation context & plan-gated findings."""
    org_id = auth.organization.id
    stmt = select(Alert).where(Alert.id == alert_id, Alert.organization_id == org_id)
    alert = (await db.execute(stmt)).scalar_one_or_none()
    if not alert:
        await record_audit_event(
            db=db,
            action="PERMISSION_DENIED",
            entity_type="ALERT",
            organization_id=org_id,
            user_id=auth.user.id,
            entity_id=str(alert_id),
            metadata={"reason": "Attempted cross-tenant or unknown alert detail access"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "ALERT_NOT_FOUND", "message": "Alert not found."}},
        )

    website_name: Optional[str] = None
    website_domain: Optional[str] = None
    if alert.website_id:
        site = (
            await db.execute(
                select(Website.name, Website.normalized_domain).where(
                    Website.id == alert.website_id,
                    Website.organization_id == org_id,
                )
            )
        ).first()
        if site:
            website_name = site.name
            website_domain = site.normalized_domain

    scan_score: Optional[int] = None
    scan_risk_level: Optional[str] = None
    scan_type: Optional[str] = None
    scan_created_at = None
    report_id: Optional[uuid.UUID] = None
    report_number: Optional[str] = None
    has_pdf_artifact: bool = False
    related_findings: List[AlertRelatedFinding] = []
    redacted_by_plan = False

    if alert.scan_id:
        scan = (
            await db.execute(
                select(Scan)
                .options(selectinload(Scan.checks))
                .where(
                    Scan.id == alert.scan_id,
                    Scan.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if scan:
            scan_score = scan.score
            scan_risk_level = scan.risk_level
            scan_type = scan.scan_type
            scan_created_at = scan.created_at
            filtered_findings, _, _ = filter_findings_for_viewer(
                list(scan.checks or []),
                plan=auth.plan,
                is_authenticated=True,
            )
            related_findings, redacted_by_plan = _select_related_findings_for_alert(
                alert, filtered_findings
            )

        linked_report = (
            await db.execute(
                select(Report).where(
                    Report.scan_id == alert.scan_id,
                    Report.organization_id == org_id,
                )
            )
        ).scalar_one_or_none()
        if linked_report:
            report_id = linked_report.id
            report_number = linked_report.report_number
            has_pdf_artifact = bool(linked_report.pdf_path and os.path.exists(linked_report.pdf_path))

    return AlertDetailResponse(
        id=alert.id,
        organization_id=alert.organization_id,
        website_id=alert.website_id,
        website_name=website_name,
        website_domain=website_domain,
        scan_id=alert.scan_id,
        scan_score=scan_score,
        scan_risk_level=scan_risk_level,
        scan_type=scan_type,
        scan_created_at=scan_created_at,
        report_id=report_id,
        report_number=report_number,
        has_pdf_artifact=has_pdf_artifact,
        type=alert.type,
        severity=alert.severity,
        title=alert.title,
        message=alert.message,
        status=alert.status,
        sent_at=alert.sent_at,
        created_at=alert.created_at,
        updated_at=alert.updated_at,
        related_findings=related_findings,
        findings_redacted_by_plan=redacted_by_plan,
    )


@router.patch("/{alert_id}", response_model=AlertResponse)
async def update_alert_status(
    alert_id: uuid.UUID,
    update_in: AlertUpdateStatusRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Updates alert status (unread / read / dismissed) with strict tenant isolation and RBAC."""
    _require_non_viewer(auth, "Viewers cannot update alert statuses.")

    stmt = select(Alert).where(Alert.id == alert_id, Alert.organization_id == auth.organization.id)
    result = await db.execute(stmt)
    alert = result.scalar_one_or_none()

    if not alert:
        await record_audit_event(
            db=db,
            action="PERMISSION_DENIED",
            entity_type="ALERT",
            organization_id=auth.organization.id,
            user_id=auth.user.id,
            entity_id=str(alert_id),
            metadata={"reason": "Attempted cross-tenant alert modification"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "ALERT_NOT_FOUND", "message": "Alert not found."}},
        )

    alert.status = update_in.status
    await db.commit()
    await db.refresh(alert)
    return AlertResponse.model_validate(alert)
