"""
Scanly API - Tenant-Scoped Dashboard Global Search Endpoint
Searches websites, scan reports, and actionable latest-scan findings strictly within
the authenticated organization, enforcing retention windows and plan finding entitlements.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Tuple
from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import AuthContext, get_current_auth_context
from app.core.permissions import get_plan_config
from app.db.session import get_db
from app.models.scan import Report, Scan, ScanCheck
from app.models.website import Website
from app.schemas.shared import (
    GlobalSearchIssueItem,
    GlobalSearchReportItem,
    GlobalSearchResponse,
    GlobalSearchWebsiteItem,
)
from app.services.entitlement_service import filter_findings_for_viewer

router = APIRouter(prefix="/search", tags=["Search"])


def _escape_like_pattern(raw: str) -> str:
    escaped = raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _is_actionable_issue_row(check: ScanCheck) -> bool:
    st = (check.status or "").lower()
    sev = (check.severity or "").lower()
    impact = check.score_impact or 0
    if st == "pass":
        return False
    if st in ("fail", "failed", "warning", "critical", "high"):
        return True
    if impact < 0:
        return True
    if sev in ("critical", "high", "warning", "medium") and st not in ("info", "not_applicable"):
        return True
    return False


@router.get("", response_model=GlobalSearchResponse)
async def search_dashboard(
    q: str = Query(..., min_length=1, max_length=120),
    limit: int = Query(5, ge=1, le=20),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Searches tenant-owned websites, historical scan reports (within plan retention),
    and unlocked actionable findings on active websites' latest scans.
    """
    trimmed = q.strip()
    if not trimmed:
        return GlobalSearchResponse(query="", websites=[], reports=[], issues=[])

    org_id = auth.organization.id
    pattern = _escape_like_pattern(trimmed)
    trimmed_lower = trimmed.lower()

    # 1. Websites (strictly tenant-scoped)
    site_stmt = (
        select(Website)
        .where(
            Website.organization_id == org_id,
            or_(
                Website.name.ilike(pattern, escape="\\"),
                Website.domain.ilike(pattern, escape="\\"),
                Website.normalized_domain.ilike(pattern, escape="\\"),
            ),
        )
        .order_by(desc(Website.updated_at), desc(Website.created_at))
        .limit(limit)
    )
    matched_sites = (await db.execute(site_stmt)).scalars().all()

    last_scan_ids = [s.last_scan_id for s in matched_sites if s.last_scan_id]
    scan_scores: Dict[uuid.UUID, Tuple[int | None, str | None]] = {}
    if last_scan_ids:
        score_stmt = select(Scan.id, Scan.score, Scan.risk_level).where(
            Scan.organization_id == org_id,
            Scan.id.in_(last_scan_ids),
        )
        for row in (await db.execute(score_stmt)).all():
            scan_scores[row.id] = (row.score, row.risk_level)

    website_items: List[GlobalSearchWebsiteItem] = []
    for site in matched_sites:
        score, risk = scan_scores.get(site.last_scan_id, (None, None)) if site.last_scan_id else (None, None)
        website_items.append(
            GlobalSearchWebsiteItem(
                id=site.id,
                name=site.name,
                domain=site.domain,
                normalized_domain=site.normalized_domain,
                status=site.status,
                last_scan_id=site.last_scan_id,
                last_scan_score=score,
                last_scan_risk=risk,
                monitoring_enabled=bool(site.monitoring_enabled),
            )
        )

    # 2. Scan Reports (tenant-scoped + history_retention_days enforced)
    plan_cfg = get_plan_config(auth.plan)
    retention_days = plan_cfg.get("history_retention_days")

    report_stmt = (
        select(Scan, Report.report_number)
        .outerjoin(
            Report,
            (Report.scan_id == Scan.id) & (Report.organization_id == org_id),
        )
        .where(
            Scan.organization_id == org_id,
            Scan.status == "completed",
            or_(
                Scan.domain.ilike(pattern, escape="\\"),
                Scan.normalized_domain.ilike(pattern, escape="\\"),
                Scan.scan_type.ilike(pattern, escape="\\"),
                Scan.risk_level.ilike(pattern, escape="\\"),
                Report.report_number.ilike(pattern, escape="\\"),
            ),
        )
    )
    if retention_days and isinstance(retention_days, int):
        cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
        report_stmt = report_stmt.where(Scan.created_at >= cutoff)

    report_stmt = report_stmt.order_by(desc(Scan.created_at)).limit(limit)
    report_rows = (await db.execute(report_stmt)).all()

    report_items: List[GlobalSearchReportItem] = [
        GlobalSearchReportItem(
            scan_id=scan.id,
            website_id=scan.website_id,
            domain=scan.domain,
            scan_type=scan.scan_type,
            status=scan.status,
            score=scan.score,
            risk_level=scan.risk_level,
            report_number=report_number,
            created_at=scan.created_at,
        )
        for scan, report_number in report_rows
    ]

    # 3. Security Issues / Findings (latest scan per tenant website, plan redaction enforced)
    tenant_sites_stmt = (
        select(Website.id, Website.domain, Website.last_scan_id)
        .where(
            Website.organization_id == org_id,
            Website.last_scan_id.is_not(None),
        )
        .order_by(desc(Website.updated_at))
        .limit(100)
    )
    tenant_sites = (await db.execute(tenant_sites_stmt)).all()
    scan_to_site: Dict[uuid.UUID, Tuple[uuid.UUID, str]] = {
        row.last_scan_id: (row.id, row.domain)
        for row in tenant_sites
        if row.last_scan_id is not None
    }

    issue_items: List[GlobalSearchIssueItem] = []
    if scan_to_site:
        checks_stmt = (
            select(ScanCheck)
            .join(Scan, ScanCheck.scan_id == Scan.id)
            .where(
                Scan.organization_id == org_id,
                Scan.id.in_(list(scan_to_site.keys())),
            )
            .order_by(desc(ScanCheck.created_at))
        )
        all_checks = (await db.execute(checks_stmt)).scalars().all()

        checks_by_scan: Dict[uuid.UUID, List[ScanCheck]] = {}
        for chk in all_checks:
            checks_by_scan.setdefault(chk.scan_id, []).append(chk)

        sev_rank = {"critical": 4, "high": 3, "medium": 2, "warning": 2, "low": 1, "info": 0}
        candidates: List[Tuple[int, float, GlobalSearchIssueItem]] = []

        for scan_id, checks in checks_by_scan.items():
            website_id, site_domain = scan_to_site[scan_id]
            check_by_id = {str(c.id): c for c in checks}
            filtered_findings, _, _ = filter_findings_for_viewer(
                checks,
                plan=auth.plan,
                is_authenticated=True,
            )
            for item in filtered_findings:
                if item.get("is_locked"):
                    continue
                raw_check = check_by_id.get(item.get("id", ""))
                if raw_check is None or not _is_actionable_issue_row(raw_check):
                    continue

                searchable_fields = [
                    item.get("title") or "",
                    item.get("name") or "",
                    item.get("check_type") or "",
                    item.get("severity") or "",
                    item.get("status") or "",
                    item.get("summary") or "",
                    site_domain or "",
                ]
                if not any(trimmed_lower in field.lower() for field in searchable_fields):
                    continue

                sev_str = (item.get("severity") or "info").lower()
                candidates.append(
                    (
                        sev_rank.get(sev_str, 0),
                        raw_check.created_at.timestamp() if raw_check.created_at else 0.0,
                        GlobalSearchIssueItem(
                            check_id=raw_check.id,
                            scan_id=scan_id,
                            website_id=website_id,
                            domain=site_domain,
                            check_type=raw_check.check_type,
                            name=raw_check.name,
                            title=raw_check.title,
                            status=raw_check.status,
                            severity=raw_check.severity,
                            summary=item.get("summary"),
                            created_at=raw_check.created_at,
                        ),
                    )
                )

        candidates.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
        issue_items = [entry[2] for entry in candidates[:limit]]

    return GlobalSearchResponse(
        query=trimmed,
        websites=website_items,
        reports=report_items,
        issues=issue_items,
    )
