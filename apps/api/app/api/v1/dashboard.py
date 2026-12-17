"""
Scanly API - Phase 3A Security Overview Dashboard Aggregation Endpoint
Provides real, strictly tenant-scoped KPIs, finding-level security health,
daily security posture trend (bounded by plan retention), website summaries,
and active recent security alerts in a single authenticated request.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set, Tuple
from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import AuthContext, get_current_auth_context
from app.core.permissions import get_plan_config
from app.db.session import get_db
from app.models.alert import Alert
from app.models.scan import Scan
from app.models.website import Website
from app.schemas.shared import (
    DashboardAlertItem,
    DashboardHealthSummary,
    DashboardOverviewKpis,
    DashboardOverviewResponse,
    DashboardTrendPoint,
    DashboardWebsiteSummaryItem,
)
from app.services.website_posture_service import (
    as_utc,
    load_latest_completed_scans,
    load_verified_website_ids,
    summarize_scan_findings_for_plan,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _score_status_label(score: Optional[int]) -> Optional[str]:
    if score is None:
        return None
    if score >= 80:
        return "Good"
    if score >= 60:
        return "Moderate"
    return "At Risk"


@router.get("/overview", response_model=DashboardOverviewResponse)
async def get_dashboard_overview(
    days: int = Query(30, ge=1, le=365),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Aggregates the authenticated organization's security posture overview strictly from
    authoritative database records while enforcing tenant boundaries and plan entitlements.
    """
    org_id = auth.organization.id
    now = datetime.now(timezone.utc)
    plan_cfg = get_plan_config(auth.plan)
    retention_days = int(plan_cfg.get("history_retention_days") or 7)
    effective_days = min(days, retention_days)
    retention_restricted = days > retention_days

    # 1. Registered Websites (tenant-scoped)
    site_stmt = (
        select(Website)
        .options(selectinload(Website.monitoring))
        .where(Website.organization_id == org_id)
        .order_by(desc(Website.created_at))
    )
    websites = (await db.execute(site_stmt)).scalars().all()
    website_ids = [w.id for w in websites]
    website_domain_by_id: Dict[uuid.UUID, str] = {w.id: w.normalized_domain for w in websites}

    # 2. Latest valid completed Scan per Website (shared N+1-free resolver)
    latest_scan_by_website = await load_latest_completed_scans(db, org_id, websites)

    # 3. Verified Websites (active SecurityVerification records in org)
    verified_website_ids = await load_verified_website_ids(db, website_ids, now=now)

    # 4. Evaluate Finding-Level Health, Critical Issues, and SSL Expiry Window
    secure_count = 0
    warning_count = 0
    critical_count = 0
    locked_findings_excluded = 0
    evaluated_websites_count = 0

    site_critical_counts: Dict[uuid.UUID, int] = {}
    site_warning_counts: Dict[uuid.UUID, int] = {}
    nearest_ssl_days: Optional[int] = None

    for w in websites:
        latest_scan = latest_scan_by_website.get(w.id)
        if not latest_scan:
            continue

        if latest_scan.checks:
            evaluated_websites_count += 1

        sec, w_warn, w_crit, locked_cnt, ssl_days = summarize_scan_findings_for_plan(
            latest_scan,
            plan=auth.plan,
        )
        secure_count += sec
        warning_count += w_warn
        critical_count += w_crit
        locked_findings_excluded += locked_cnt
        site_critical_counts[w.id] = w_crit
        site_warning_counts[w.id] = w_warn
        if ssl_days is not None and (nearest_ssl_days is None or ssl_days < nearest_ssl_days):
            nearest_ssl_days = ssl_days

    # Determine primary destination website for Critical Issues (most critical issues)
    critical_destination_website_id: Optional[uuid.UUID] = None
    affected_critical_websites_count = 0
    highest_crit_count = 0
    for w_id, crit_cnt in site_critical_counts.items():
        if crit_cnt > 0:
            affected_critical_websites_count += 1
            if crit_cnt > highest_crit_count:
                highest_crit_count = crit_cnt
                critical_destination_website_id = w_id

    # 5. KPI 1 & KPI 2 Calculations
    scored_values = [
        sc.score
        for sc in latest_scan_by_website.values()
        if sc.score is not None
    ]
    average_score = round(sum(scored_values) / len(scored_values)) if scored_values else None
    monitored_websites_count = sum(
        1
        for w in websites
        if bool(w.monitoring_enabled and (w.monitoring is None or w.monitoring.enabled))
    )

    # 6. Active Alerts & SSL Expiry Deduplication (exclude dismissed alerts)
    unread_priority = case((Alert.status == "unread", 0), else_=1)
    active_alerts_stmt = (
        select(Alert)
        .where(
            Alert.organization_id == org_id,
            Alert.status.in_(["unread", "read"]),
        )
        .order_by(unread_priority, desc(Alert.created_at))
    )
    active_alerts = (await db.execute(active_alerts_stmt)).scalars().all()

    ssl_dedup_keys: Set[str] = set()
    ssl_website_ids: Set[uuid.UUID] = set()
    for al in active_alerts:
        al_type = (al.type or "").strip().lower()
        if al_type in ("ssl_expiring", "ssl_expiry"):
            dedup_key = f"site:{al.website_id}" if al.website_id else f"alert:{al.id}"
            ssl_dedup_keys.add(dedup_key)
            if al.website_id:
                ssl_website_ids.add(al.website_id)

    # 7. Historical Security Posture Trend (daily latest scan per website within retention window)
    cutoff = now - timedelta(days=effective_days)
    trend_stmt = (
        select(Scan.website_id, Scan.normalized_domain, Scan.score, Scan.completed_at, Scan.created_at)
        .where(
            Scan.organization_id == org_id,
            Scan.status == "completed",
            Scan.score.is_not(None),
            Scan.created_at >= cutoff,
        )
        .order_by(Scan.created_at.asc())
    )
    trend_rows = (await db.execute(trend_stmt)).all()

    # Keep the latest completed scan per (UTC date, website_key) so multiple scans in 1 day don't double-count
    daily_website_scores: Dict[str, Dict[str, Tuple[datetime, int, str]]] = {}
    for row in trend_rows:
        ts = as_utc(row.completed_at) or as_utc(row.created_at)
        if ts is None or row.score is None:
            continue
        date_key = ts.strftime("%Y-%m-%d")
        site_key = str(row.website_id) if row.website_id else row.normalized_domain
        bucket = daily_website_scores.setdefault(date_key, {})
        prev = bucket.get(site_key)
        if prev is None or ts >= prev[0]:
            bucket[site_key] = (ts, int(row.score), row.normalized_domain)

    trend_points: List[DashboardTrendPoint] = []
    for date_key in sorted(daily_website_scores.keys()):
        entries = list(daily_website_scores[date_key].values())
        scores = [e[1] for e in entries]
        domains: List[str] = []
        for _, _, dom in entries:
            if dom not in domains:
                domains.append(dom)
        trend_points.append(
            DashboardTrendPoint(
                date=date_key,
                average_score=round(sum(scores) / len(scores)),
                scan_count=len(entries),
                website_count=len(entries),
                min_score=min(scores),
                max_score=max(scores),
                domains=domains[:3],
            )
        )

    # 8. Build Website Summary Items
    website_items: List[DashboardWebsiteSummaryItem] = []
    for w in websites:
        latest_scan = latest_scan_by_website.get(w.id)
        is_monitored = bool(w.monitoring_enabled and (w.monitoring is None or w.monitoring.enabled))
        mon_status = w.monitoring.status if w.monitoring else ("active" if is_monitored else "paused")
        avail_status = w.monitoring.availability_status if w.monitoring else None
        last_scan_at = (
            as_utc(latest_scan.completed_at) or as_utc(latest_scan.created_at)
            if latest_scan
            else None
        )
        website_items.append(
            DashboardWebsiteSummaryItem(
                id=w.id,
                name=w.name,
                domain=w.domain,
                normalized_domain=w.normalized_domain,
                status=w.status,
                monitoring_enabled=is_monitored,
                monitoring_frequency=w.monitoring.frequency if w.monitoring else w.monitoring_frequency,
                monitoring_status=mon_status,
                availability_status=avail_status,
                last_scan_id=latest_scan.id if latest_scan else w.last_scan_id,
                last_scan_score=latest_scan.score if latest_scan else None,
                last_scan_risk=latest_scan.risk_level if latest_scan else None,
                last_scan_at=last_scan_at,
                critical_issues_count=site_critical_counts.get(w.id, 0),
                warning_issues_count=site_warning_counts.get(w.id, 0),
                is_verified=w.id in verified_website_ids,
            )
        )

    # 9. Recent Active Security Alerts (max 5)
    recent_alert_items: List[DashboardAlertItem] = [
        DashboardAlertItem(
            id=al.id,
            organization_id=al.organization_id,
            website_id=al.website_id,
            website_domain=website_domain_by_id.get(al.website_id) if al.website_id else None,
            scan_id=al.scan_id,
            type=al.type,
            severity=al.severity,
            title=al.title,
            message=al.message,
            status=al.status,
            sent_at=al.sent_at,
            created_at=al.created_at,
        )
        for al in active_alerts[:5]
    ]

    return DashboardOverviewResponse(
        plan=auth.plan,
        retention_days=retention_days,
        requested_days=days,
        effective_days=effective_days,
        retention_restricted=retention_restricted,
        kpis=DashboardOverviewKpis(
            average_score=average_score,
            scored_websites_count=len(scored_values),
            score_status_label=_score_status_label(average_score),
            registered_websites_count=len(websites),
            monitored_websites_count=monitored_websites_count,
            verified_websites_count=len(verified_website_ids),
            active_critical_issues_count=critical_count,
            affected_critical_websites_count=affected_critical_websites_count,
            critical_destination_website_id=critical_destination_website_id,
            ssl_expiring_alerts_count=len(ssl_dedup_keys),
            ssl_expiring_websites_count=len(ssl_website_ids),
            nearest_ssl_days_remaining=nearest_ssl_days,
            locked_findings_hidden=locked_findings_excluded > 0,
        ),
        health=DashboardHealthSummary(
            secure=secure_count,
            warnings=warning_count,
            critical=critical_count,
            total_evaluated=secure_count + warning_count + critical_count,
            evaluated_websites_count=evaluated_websites_count,
            locked_findings_excluded=locked_findings_excluded,
        ),
        trend_points=trend_points,
        websites=website_items,
        recent_alerts=recent_alert_items,
    )
