"""
Scanly API - Phase 3E Security Reports Management Endpoints
Strictly tenant-scoped report overview, detail inspection, on-demand generation
from completed scans, and PDF verification & downloads.
"""
import math
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.core.permissions import (
    can_use_white_label,
    can_view_full_findings,
    normalize_plan_name,
    require_feature,
)
from app.core.rate_limit import check_rate_limit
from app.db.session import get_db
from app.models.alert import Alert
from app.models.scan import Report, Scan
from app.models.website import Website
from app.schemas.shared import (
    ReportDetailResponse,
    ReportEligibleScanOption,
    ReportFindingItem,
    ReportGenerateRequest,
    ReportPortfolioItem,
    ReportRelatedAlertItem,
    ReportsOverviewResponse,
    ReportsOverviewSummary,
    ReportWebsiteOption,
)
from app.services.audit_service import record_audit_event
from app.services.entitlement_service import (
    filter_findings_for_viewer,
    resolve_pdf_white_label_branding,
)
from app.services.pdf_service import (
    generate_pdf_report,
    is_pdf_artifact_current,
    sanitize_report_filename,
)

router = APIRouter(prefix="/reports", tags=["Reports"])


def _escape_like(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _require_non_viewer(auth: AuthContext, message: str) -> None:
    if (auth.role or "").strip().lower() == "viewer" and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": message}},
        )


def _is_valid_pdf_artifact(pdf_path: Optional[str], storage_dir: str) -> bool:
    if not pdf_path:
        return False
    real_pdf_path = os.path.abspath(pdf_path)
    default_storage = os.path.abspath("storage")
    if not (real_pdf_path.startswith(storage_dir) or real_pdf_path.startswith(default_storage)):
        return False
    if not os.path.exists(real_pdf_path):
        return False
    try:
        if os.path.getsize(real_pdf_path) <= 0:
            return False
        with open(real_pdf_path, "rb") as f:
            return f.read(5) == b"%PDF-"
    except OSError:
        return False


def _format_report_title(domain: Optional[str], scan_type: Optional[str]) -> str:
    mode = "Deep Security Audit" if (scan_type or "").strip().lower() == "deep" else "Security Assessment Report"
    if domain:
        return f"{mode} — {domain}"
    return mode


def _build_portfolio_item(
    rep: Report,
    *,
    website_id: Optional[uuid.UUID],
    website_name: Optional[str],
    website_domain: Optional[str],
    scan: Optional[Scan],
    storage_dir: str,
    active_alert_count: int = 0,
) -> ReportPortfolioItem:
    domain = website_domain or (scan.normalized_domain if scan else None) or (scan.domain if scan else None)
    pdf_ok = _is_valid_pdf_artifact(rep.pdf_path, storage_dir)
    file_size = rep.file_size_bytes
    if pdf_ok and not file_size:
        try:
            file_size = os.path.getsize(os.path.abspath(rep.pdf_path))
        except OSError:
            file_size = rep.file_size_bytes

    return ReportPortfolioItem(
        id=rep.id,
        report_number=rep.report_number,
        title=_format_report_title(domain, scan.scan_type if scan else None),
        organization_id=rep.organization_id,
        website_id=website_id,
        website_name=website_name,
        website_domain=domain,
        scan_id=rep.scan_id,
        scan_type=scan.scan_type if scan else None,
        scan_status=scan.status if scan else None,
        score=scan.score if scan else None,
        risk_level=scan.risk_level if scan else None,
        scan_created_at=scan.created_at if scan else None,
        created_at=rep.created_at,
        updated_at=rep.updated_at,
        file_size_bytes=file_size if pdf_ok else None,
        pdf_available=pdf_ok,
        report_status="available" if pdf_ok else "missing_artifact",
        active_alert_count=active_alert_count,
    )


@router.get("/overview", response_model=ReportsOverviewResponse)
async def get_reports_overview(
    q: Optional[str] = Query(None, max_length=120),
    search: Optional[str] = Query(None, max_length=120),
    status_filter: str = Query("all", alias="status", pattern="^(all|available|missing_artifact)$"),
    date_range: str = Query("all", pattern="^(all|7d|30d|90d)$"),
    website_id: Optional[uuid.UUID] = Query(None),
    sort: str = Query("newest", pattern="^(newest|oldest|website|score_desc|score_asc)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=50),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns strictly tenant-scoped Security Reports summary, filter dropdowns,
    completed scans eligible for compilation, and filtered/paginated reports portfolio.
    """
    org_id = auth.organization.id
    norm_plan = normalize_plan_name(auth.plan)
    storage_dir = os.path.abspath(settings.STORAGE_PATH)

    now_utc = datetime.now(timezone.utc)
    month_start = datetime(now_utc.year, now_utc.month, 1, tzinfo=timezone.utc)

    # 1. Fetch all tenant reports joined to scan & website (summary + reliable artifact checks)
    resolved_site_id = func.coalesce(Report.website_id, Scan.website_id)
    base_stmt = (
        select(
            Report,
            Scan,
            resolved_site_id.label("effective_website_id"),
            Website.name.label("website_name"),
            Website.normalized_domain.label("website_domain"),
        )
        .outerjoin(
            Scan,
            (Report.scan_id == Scan.id) & (Scan.organization_id == org_id),
        )
        .outerjoin(
            Website,
            (resolved_site_id == Website.id) & (Website.organization_id == org_id),
        )
        .where(Report.organization_id == org_id)
    )
    all_rows = (await db.execute(base_stmt)).all()

    total_reports = len(all_rows)
    reports_this_month = 0
    available_downloads = 0
    distinct_site_ids: set[uuid.UUID] = set()
    website_map: Dict[uuid.UUID, ReportWebsiteOption] = {}
    scan_ids: List[uuid.UUID] = []

    for rep, scan_obj, eff_site_id, site_name, site_domain in all_rows:
        scan_ids.append(rep.scan_id)
        created = rep.created_at
        if created:
            created_utc = created if created.tzinfo else created.replace(tzinfo=timezone.utc)
            if created_utc >= month_start:
                reports_this_month += 1
        if _is_valid_pdf_artifact(rep.pdf_path, storage_dir):
            available_downloads += 1
        if eff_site_id:
            distinct_site_ids.add(eff_site_id)
            if eff_site_id not in website_map and site_domain:
                website_map[eff_site_id] = ReportWebsiteOption(
                    id=eff_site_id,
                    name=site_name or site_domain,
                    normalized_domain=site_domain,
                )

    summary = ReportsOverviewSummary(
        total_reports=total_reports,
        reports_this_month=reports_this_month,
        available_downloads=available_downloads,
        websites_with_reports=len(distinct_site_ids),
    )

    # Active alert counts linked to these scans
    alert_counts_by_scan: Dict[uuid.UUID, int] = {}
    if scan_ids:
        alert_stmt = (
            select(Alert.scan_id, func.count(Alert.id))
            .where(
                Alert.organization_id == org_id,
                Alert.scan_id.in_(scan_ids),
                Alert.status.in_(["unread", "read"]),
            )
            .group_by(Alert.scan_id)
        )
        for al_scan_id, cnt in (await db.execute(alert_stmt)).all():
            if al_scan_id:
                alert_counts_by_scan[al_scan_id] = int(cnt or 0)

    # 2. Eligible completed scans for on-demand report generation
    eligible_stmt = (
        select(
            Scan,
            Website.name.label("website_name"),
            Website.normalized_domain.label("website_domain"),
            Report.id.label("report_id"),
            Report.report_number.label("report_number"),
        )
        .outerjoin(
            Website,
            (Scan.website_id == Website.id) & (Website.organization_id == org_id),
        )
        .outerjoin(
            Report,
            (Report.scan_id == Scan.id) & (Report.organization_id == org_id),
        )
        .where(
            Scan.organization_id == org_id,
            Scan.status == "completed",
        )
        .order_by(desc(Scan.created_at))
        .limit(40)
    )
    eligible_scans: List[ReportEligibleScanOption] = []
    for scan_obj, site_name, site_domain, rep_id, rep_num in (await db.execute(eligible_stmt)).all():
        eligible_scans.append(
            ReportEligibleScanOption(
                scan_id=scan_obj.id,
                website_id=scan_obj.website_id,
                website_name=site_name,
                website_domain=site_domain or scan_obj.normalized_domain or scan_obj.domain,
                scan_type=scan_obj.scan_type,
                score=scan_obj.score,
                risk_level=scan_obj.risk_level,
                created_at=scan_obj.created_at,
                has_report=rep_id is not None,
                report_id=rep_id,
                report_number=rep_num,
            )
        )

    # 3. Server-side filtered, sorted, paginated query
    filters = [Report.organization_id == org_id]
    if website_id is not None:
        filters.append(resolved_site_id == website_id)

    if date_range != "all":
        days = 7 if date_range == "7d" else 30 if date_range == "30d" else 90
        filters.append(Report.created_at >= (now_utc - timedelta(days=days)))

    trimmed_q = (q if q is not None else (search or "")).strip()
    if trimmed_q:
        pattern = _escape_like(trimmed_q)
        filters.append(
            or_(
                Report.report_number.ilike(pattern, escape="\\"),
                Website.name.ilike(pattern, escape="\\"),
                Website.normalized_domain.ilike(pattern, escape="\\"),
                Scan.normalized_domain.ilike(pattern, escape="\\"),
                Scan.domain.ilike(pattern, escape="\\"),
            )
        )

    filtered_stmt = (
        select(
            Report,
            Scan,
            resolved_site_id.label("effective_website_id"),
            Website.name.label("website_name"),
            Website.normalized_domain.label("website_domain"),
        )
        .outerjoin(
            Scan,
            (Report.scan_id == Scan.id) & (Scan.organization_id == org_id),
        )
        .outerjoin(
            Website,
            (resolved_site_id == Website.id) & (Website.organization_id == org_id),
        )
        .where(*filters)
    )

    if sort == "oldest":
        filtered_stmt = filtered_stmt.order_by(asc(Report.created_at), asc(Report.id))
    elif sort == "website":
        filtered_stmt = filtered_stmt.order_by(
            asc(func.coalesce(Website.normalized_domain, Scan.normalized_domain, "zzz")),
            desc(Report.created_at),
            asc(Report.id),
        )
    elif sort == "score_desc":
        filtered_stmt = filtered_stmt.order_by(
            desc(func.coalesce(Scan.score, -1)),
            desc(Report.created_at),
            asc(Report.id),
        )
    elif sort == "score_asc":
        filtered_stmt = filtered_stmt.order_by(
            asc(func.coalesce(Scan.score, 999)),
            desc(Report.created_at),
            asc(Report.id),
        )
    else:  # newest
        filtered_stmt = filtered_stmt.order_by(desc(Report.created_at), asc(Report.id))

    filtered_rows = (await db.execute(filtered_stmt)).all()
    mapped_items: List[ReportPortfolioItem] = []
    for rep, scan_obj, eff_site_id, site_name, site_domain in filtered_rows:
        item = _build_portfolio_item(
            rep,
            website_id=eff_site_id,
            website_name=site_name,
            website_domain=site_domain,
            scan=scan_obj,
            storage_dir=storage_dir,
            active_alert_count=alert_counts_by_scan.get(rep.scan_id, 0),
        )
        if status_filter == "available" and not item.pdf_available:
            continue
        if status_filter == "missing_artifact" and item.pdf_available:
            continue
        mapped_items.append(item)

    total_matching = len(mapped_items)
    total_pages = max(1, math.ceil(total_matching / page_size)) if total_matching > 0 else 1
    clamped_page = min(page, total_pages)
    start = (clamped_page - 1) * page_size
    paged_items = mapped_items[start : start + page_size]

    website_options = sorted(website_map.values(), key=lambda w: w.normalized_domain.lower())

    return ReportsOverviewResponse(
        plan=norm_plan,
        can_download_full_pdf=can_view_full_findings(norm_plan),
        white_label_enabled=can_use_white_label(norm_plan),
        summary=summary,
        websites=website_options,
        eligible_scans=eligible_scans,
        total_matching=total_matching,
        page=clamped_page,
        page_size=page_size,
        total_pages=total_pages,
        items=paged_items,
    )


@router.post("/generate", response_model=ReportPortfolioItem)
async def generate_report_from_scan(
    req: ReportGenerateRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Generates or refreshes a formal PDF report record for an existing completed
    tenant scan using the canonical PDF generator and current plan branding.
    """
    _require_non_viewer(auth, "Viewers cannot generate new security reports.")
    require_feature(auth.plan, "pdf_reports")

    org_id = auth.organization.id
    scan_stmt = (
        select(Scan)
        .options(selectinload(Scan.checks))
        .where(
            Scan.id == req.scan_id,
            Scan.organization_id == org_id,
        )
    )
    scan_obj = (await db.execute(scan_stmt)).scalar_one_or_none()
    if not scan_obj:
        await record_audit_event(
            db=db,
            action="PERMISSION_DENIED",
            entity_type="REPORT",
            organization_id=org_id,
            user_id=auth.user.id,
            entity_id=str(req.scan_id),
            metadata={"reason": "Attempted report generation for unknown or cross-tenant scan"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "SCAN_NOT_FOUND", "message": "Scan not found."}},
        )

    if (scan_obj.status or "").lower() != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "SCAN_NOT_COMPLETED",
                    "message": f"Reports can only be generated from completed scans (current status: '{scan_obj.status}').",
                }
            },
        )

    storage_dir = os.path.abspath(settings.STORAGE_PATH)
    os.makedirs(storage_dir, exist_ok=True)

    rep_stmt = select(Report).where(
        Report.scan_id == scan_obj.id,
        Report.organization_id == org_id,
    )
    report = (await db.execute(rep_stmt)).scalar_one_or_none()

    if not report or not is_pdf_artifact_current(report.pdf_path, org=auth.organization, plan=auth.plan):
        new_pdf_path = generate_pdf_report(
            scan=scan_obj,
            checks=scan_obj.checks or [],
            org=auth.organization,
            plan=auth.plan,
            output_directory=storage_dir,
        )
        file_size = os.path.getsize(new_pdf_path) if os.path.exists(new_pdf_path) else None
        if not report:
            report_number = f"RPT-{scan_obj.created_at.strftime('%Y%m%d') if scan_obj.created_at else '00000000'}-{scan_obj.id.hex[:6].upper()}"
            report = Report(
                id=uuid.uuid4(),
                organization_id=org_id,
                scan_id=scan_obj.id,
                website_id=scan_obj.website_id,
                report_number=report_number,
                pdf_path=new_pdf_path,
                file_size_bytes=file_size,
            )
            db.add(report)
        else:
            if not report.website_id and scan_obj.website_id:
                report.website_id = scan_obj.website_id
            report.pdf_path = new_pdf_path
            report.file_size_bytes = file_size
        await db.commit()
        await db.refresh(report)

    await record_audit_event(
        db=db,
        action="REPORT_GENERATED",
        entity_type="REPORT",
        organization_id=org_id,
        user_id=auth.user.id,
        entity_id=str(report.id),
        metadata={"scan_id": str(scan_obj.id), "report_number": report.report_number},
    )

    site_name: Optional[str] = None
    site_domain: Optional[str] = None
    eff_site_id = report.website_id or scan_obj.website_id
    if eff_site_id:
        site_row = (
            await db.execute(
                select(Website.name, Website.normalized_domain).where(
                    Website.id == eff_site_id,
                    Website.organization_id == org_id,
                )
            )
        ).first()
        if site_row:
            site_name = site_row.name
            site_domain = site_row.normalized_domain

    return _build_portfolio_item(
        report,
        website_id=eff_site_id,
        website_name=site_name,
        website_domain=site_domain,
        scan=scan_obj,
        storage_dir=storage_dir,
    )


@router.get("/{report_id}", response_model=ReportDetailResponse)
async def get_report_detail(
    report_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Returns full tenant-scoped report metadata, plan-filtered findings, and linked alerts."""
    org_id = auth.organization.id
    rep = (
        await db.execute(
            select(Report).where(Report.id == report_id, Report.organization_id == org_id)
        )
    ).scalar_one_or_none()

    if not rep:
        await record_audit_event(
            db=db,
            action="PERMISSION_DENIED",
            entity_type="REPORT",
            organization_id=org_id,
            user_id=auth.user.id,
            entity_id=str(report_id),
            metadata={"reason": "Attempted cross-tenant or unknown report detail access"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REPORT_NOT_FOUND", "message": "Report not found."}},
        )

    scan_obj = (
        await db.execute(
            select(Scan)
            .options(selectinload(Scan.checks))
            .where(Scan.id == rep.scan_id, Scan.organization_id == org_id)
        )
    ).scalar_one_or_none()

    eff_site_id = rep.website_id or (scan_obj.website_id if scan_obj else None)
    site_name: Optional[str] = None
    site_domain: Optional[str] = None
    if eff_site_id:
        site_row = (
            await db.execute(
                select(Website.name, Website.normalized_domain).where(
                    Website.id == eff_site_id,
                    Website.organization_id == org_id,
                )
            )
        ).first()
        if site_row:
            site_name = site_row.name
            site_domain = site_row.normalized_domain

    domain = site_domain or (scan_obj.normalized_domain if scan_obj else None) or (scan_obj.domain if scan_obj else None)
    storage_dir = os.path.abspath(settings.STORAGE_PATH)
    pdf_ok = _is_valid_pdf_artifact(rep.pdf_path, storage_dir)

    findings_out: List[ReportFindingItem] = []
    locked_count = 0
    is_redacted = False
    if scan_obj and scan_obj.checks:
        filtered, locked_count, is_redacted = filter_findings_for_viewer(
            list(scan_obj.checks),
            plan=auth.plan,
            is_authenticated=True,
        )
        for item in filtered:
            findings_out.append(
                ReportFindingItem(
                    id=str(item.get("id", "")),
                    check_type=str(item.get("check_type", "")),
                    name=str(item.get("name", "")),
                    title=str(item.get("title", "")),
                    status=str(item.get("status", "")),
                    severity=str(item.get("severity", "")),
                    score_impact=int(item.get("score_impact", 0) or 0),
                    summary=item.get("summary"),
                    why_it_matters=item.get("why_it_matters"),
                    how_to_fix=item.get("how_to_fix"),
                    estimated_fix_minutes=int(item.get("estimated_fix_minutes", 0) or 0),
                    documentation_url=item.get("documentation_url"),
                    evidence=item.get("evidence"),
                    is_locked=bool(item.get("is_locked", False)),
                )
            )

    alerts_stmt = (
        select(Alert)
        .where(
            Alert.organization_id == org_id,
            Alert.scan_id == rep.scan_id,
        )
        .order_by(desc(Alert.created_at))
        .limit(20)
    )
    related_alerts = [
        ReportRelatedAlertItem(
            id=a.id,
            title=a.title,
            severity=a.severity,
            status=a.status,
            type=a.type,
            created_at=a.created_at,
        )
        for a in (await db.execute(alerts_stmt)).scalars().all()
    ]

    return ReportDetailResponse(
        id=rep.id,
        report_number=rep.report_number,
        title=_format_report_title(domain, scan_obj.scan_type if scan_obj else None),
        organization_id=rep.organization_id,
        website_id=eff_site_id,
        website_name=site_name,
        website_domain=domain,
        scan_id=rep.scan_id,
        scan_type=scan_obj.scan_type if scan_obj else None,
        scan_status=scan_obj.status if scan_obj else None,
        score=scan_obj.score if scan_obj else None,
        risk_level=scan_obj.risk_level if scan_obj else None,
        scan_created_at=scan_obj.created_at if scan_obj else None,
        created_at=rep.created_at,
        updated_at=rep.updated_at,
        file_size_bytes=rep.file_size_bytes if pdf_ok else None,
        pdf_available=pdf_ok,
        report_status="available" if pdf_ok else "missing_artifact",
        plan_findings_redacted=is_redacted,
        locked_findings_count=locked_count,
        findings=findings_out,
        related_alerts=related_alerts,
    )


@router.get("/{report_id}/pdf")
async def download_report_pdf_by_id(
    report_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Downloads a valid PDF report by report_id with strict tenant isolation,
    plan-aware PDF compilation, %PDF- validation, and sanitized filename headers.
    """
    await check_rate_limit(f"ratelimit:pdf:{auth.user.id}", max_requests=5, window_seconds=60)
    require_feature(auth.plan, "pdf_reports")

    org_id = auth.organization.id
    rep = (
        await db.execute(
            select(Report).where(Report.id == report_id, Report.organization_id == org_id)
        )
    ).scalar_one_or_none()

    if not rep:
        await record_audit_event(
            db=db,
            action="PDF_DOWNLOAD_REJECTED",
            entity_type="REPORT_PDF",
            organization_id=org_id,
            user_id=auth.user.id,
            entity_id=str(report_id),
            metadata={"reason": "Attempted cross-tenant or unknown report PDF download"},
        )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REPORT_NOT_FOUND", "message": "Report not found."}},
        )

    scan_obj = (
        await db.execute(
            select(Scan)
            .options(selectinload(Scan.checks))
            .where(Scan.id == rep.scan_id, Scan.organization_id == org_id)
        )
    ).scalar_one_or_none()

    if not scan_obj or (scan_obj.status or "").lower() != "completed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "SCAN_NOT_COMPLETED",
                    "message": "PDF report is only available for completed scans.",
                }
            },
        )

    storage_dir = os.path.abspath(settings.STORAGE_PATH)
    os.makedirs(storage_dir, exist_ok=True)

    if not is_pdf_artifact_current(rep.pdf_path, org=auth.organization, plan=auth.plan):
        new_pdf_path = generate_pdf_report(
            scan=scan_obj,
            checks=scan_obj.checks or [],
            org=auth.organization,
            plan=auth.plan,
            output_directory=storage_dir,
        )
        rep.pdf_path = new_pdf_path
        rep.file_size_bytes = os.path.getsize(new_pdf_path) if os.path.exists(new_pdf_path) else None
        if not rep.website_id and scan_obj.website_id:
            rep.website_id = scan_obj.website_id
        await db.commit()

    if not _is_valid_pdf_artifact(rep.pdf_path, storage_dir):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "PDF_ARTIFACT_INVALID", "message": "Generated PDF artifact could not be validated."}},
        )

    await record_audit_event(
        db=db,
        action="REPORT_DOWNLOADED",
        entity_type="REPORT_PDF",
        organization_id=org_id,
        user_id=auth.user.id,
        entity_id=str(rep.id),
        metadata={"scan_id": str(rep.scan_id), "report_number": rep.report_number},
    )

    branding = resolve_pdf_white_label_branding(auth.organization, auth.plan)
    date_str = scan_obj.created_at.strftime("%Y-%m-%d") if scan_obj.created_at else None
    download_filename = sanitize_report_filename(
        domain=scan_obj.normalized_domain or scan_obj.domain,
        date_str=date_str,
        brand=branding["brand_name"],
    )

    return FileResponse(
        rep.pdf_path,
        media_type="application/pdf",
        filename=download_filename,
    )
