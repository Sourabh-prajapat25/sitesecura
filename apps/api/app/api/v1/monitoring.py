"""
Scanly API - Phase 3C Monitoring Overview Endpoint
Aggregates tenant-scoped monitoring configurations, coverage metrics, upcoming scheduled runs,
genuine monitoring activity (scheduled monitoring scans & audit log changes), and active alerts.
Does not modify Celery Beat or monitoring scheduler behavior.
"""
import uuid
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple
from fastapi import APIRouter, Depends
from sqlalchemy import case, desc, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.authorization import AuthContext, get_current_auth_context
from app.core.permissions import get_plan_config
from app.db.session import get_db
from app.models.alert import Alert, AuditLog
from app.models.scan import Scan
from app.models.website import MonitoringIncident, Website
from app.schemas.shared import DashboardAlertItem
from app.schemas.website import (
    MonitoringActivityItem,
    MonitoringIncidentResponse,
    MonitoringOverviewResponse,
    MonitoringOverviewSummary,
    MonitoringResponse,
    WebsiteResponse,
)
from app.services.website_posture_service import (
    as_utc,
    load_latest_completed_scans,
    load_verified_website_ids,
    summarize_scan_findings_for_plan,
)

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])

MONITORING_AUDIT_ACTIONS = (
    "MONITORING_ENABLED",
    "MONITORING_UPDATED",
    "MONITORING_DISABLED",
)


@router.get("/overview", response_model=MonitoringOverviewResponse)
async def get_monitoring_overview(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns real tenant-scoped monitoring coverage, per-website monitoring configs,
    genuine scheduled monitoring scan history/audit events, and active alerts.
    """
    org_id = auth.organization.id
    now = datetime.now(timezone.utc)
    plan_cfg = get_plan_config(auth.plan)
    monitoring_allowed = bool(plan_cfg.get("monitoring_allowed", False))
    max_frequency = plan_cfg.get("monitoring_frequency")
    max_websites = int(plan_cfg.get("max_websites", 1))

    # 1. Load websites + Monitoring relation strictly for org_id
    site_stmt = (
        select(Website)
        .options(selectinload(Website.monitoring))
        .where(Website.organization_id == org_id)
        .order_by(desc(Website.created_at))
    )
    websites = (await db.execute(site_stmt)).scalars().all()
    website_ids = [w.id for w in websites]
    domain_by_site_id: Dict[uuid.UUID, str] = {w.id: w.normalized_domain for w in websites}

    # 2. Batch open incidents, latest completed scans, verified status (zero N+1)
    open_incidents_by_site: Dict[uuid.UUID, MonitoringIncident] = {}
    if website_ids:
        inc_stmt = select(MonitoringIncident).where(
            MonitoringIncident.organization_id == org_id,
            MonitoringIncident.website_id.in_(website_ids),
            MonitoringIncident.status == "open",
        )
        for inc in (await db.execute(inc_stmt)).scalars().all():
            open_incidents_by_site[inc.website_id] = inc

    latest_scans = await load_latest_completed_scans(db, org_id, websites)
    verified_site_ids = await load_verified_website_ids(db, website_ids, now=now)

    website_responses: List[WebsiteResponse] = []
    total_monitored_configured = 0
    monitoring_active = 0
    monitoring_paused = 0
    monitoring_failing = 0
    monitoring_running = 0
    monitoring_overdue = 0
    not_enrolled = 0
    upcoming_scheduled_scans = 0

    for w in websites:
        item = WebsiteResponse.model_validate(w)
        mon = w.monitoring
        if mon:
            item.monitoring = MonitoringResponse.model_validate(mon)
        if w.id in open_incidents_by_site:
            item.active_incident = MonitoringIncidentResponse.model_validate(open_incidents_by_site[w.id])

        item.is_verified = w.id in verified_site_ids
        latest_scan = latest_scans.get(w.id)
        if latest_scan:
            item.last_scan_id = latest_scan.id
            item.last_scan_score = latest_scan.score
            item.last_scan_risk = latest_scan.risk_level
            item.last_scan_at = as_utc(latest_scan.completed_at) or as_utc(latest_scan.created_at)
            _, warn_cnt, crit_cnt, _, _ = summarize_scan_findings_for_plan(latest_scan, auth.plan)
            item.critical_issues_count = crit_cnt
            item.warning_issues_count = warn_cnt

        website_responses.append(item)

        if mon is None:
            not_enrolled += 1
        else:
            total_monitored_configured += 1
            is_enabled = bool(mon.enabled and w.monitoring_enabled and mon.status != "paused")
            if is_enabled:
                monitoring_active += 1
                if mon.status in ("failing", "error") or mon.execution_state in ("failed", "retry_pending"):
                    monitoring_failing += 1
                if mon.execution_state in ("queued", "running"):
                    monitoring_running += 1
                if item.monitoring and item.monitoring.is_overdue:
                    monitoring_overdue += 1
                next_run = as_utc(mon.next_run_at)
                if next_run is not None and next_run > now:
                    upcoming_scheduled_scans += 1
            else:
                monitoring_paused += 1

    coverage_percent = (
        round((monitoring_active / len(websites)) * 100)
        if (monitoring_allowed and len(websites) > 0)
        else 0
    )

    # 3. Genuine Monitoring Activity (scheduled monitoring scans + monitoring audit events ONLY)
    activity_candidates: List[Tuple[float, MonitoringActivityItem]] = []

    mon_scans_stmt = (
        select(Scan)
        .where(
            Scan.organization_id == org_id,
            Scan.scan_type == "monitoring",
            Scan.status.in_(["completed", "failed"]),
        )
        .order_by(desc(Scan.created_at))
        .limit(15)
    )
    for sc in (await db.execute(mon_scans_stmt)).scalars().all():
        ts = as_utc(sc.completed_at) or as_utc(sc.created_at) or now
        is_failed = sc.status == "failed"
        detail = sc.error_message if is_failed and sc.error_message else (
            f"Score {sc.score}/100 ({sc.risk_level or 'assessed'})" if sc.score is not None else "Scan completed"
        )
        activity_candidates.append(
            (
                ts.timestamp(),
                MonitoringActivityItem(
                    id=f"scan:{sc.id}",
                    event_type="scheduled_scan_failed" if is_failed else "scheduled_scan_completed",
                    title="Scheduled scan failed" if is_failed else "Scheduled scan completed",
                    status=sc.status,
                    website_id=sc.website_id,
                    website_domain=sc.normalized_domain,
                    scan_id=sc.id,
                    detail=detail,
                    timestamp=ts,
                ),
            )
        )

    audit_stmt = (
        select(AuditLog)
        .where(
            AuditLog.organization_id == org_id,
            AuditLog.action.in_(MONITORING_AUDIT_ACTIONS),
        )
        .order_by(desc(AuditLog.created_at))
        .limit(15)
    )
    for log in (await db.execute(audit_stmt)).scalars().all():
        ts = as_utc(log.created_at) or now
        meta = log.metadata_json if isinstance(log.metadata_json, dict) else {}
        raw_site_id = meta.get("website_id")
        parsed_site_id: Optional[uuid.UUID] = None
        if raw_site_id:
            try:
                parsed_site_id = uuid.UUID(str(raw_site_id))
            except ValueError:
                parsed_site_id = None
        domain_label = (
            domain_by_site_id.get(parsed_site_id)
            if parsed_site_id
            else None
        ) or meta.get("domain")
        freq_val = meta.get("frequency")
        enabled_val = meta.get("enabled")

        if log.action == "MONITORING_ENABLED":
            ev_type = "monitoring_enabled"
            title = "Monitoring enabled"
            status_str = "active"
            detail = f"Cadence set to {freq_val}" if freq_val else None
        elif log.action == "MONITORING_DISABLED":
            ev_type = "monitoring_paused"
            title = "Monitoring paused"
            status_str = "paused"
            detail = "Automated schedule paused"
        else:
            if enabled_val is False:
                ev_type = "monitoring_paused"
                title = "Monitoring paused"
                status_str = "paused"
                detail = "Automated schedule paused"
            elif enabled_val is True:
                ev_type = "monitoring_updated"
                title = "Monitoring configuration updated"
                status_str = "active"
                detail = f"Frequency: {freq_val}" if freq_val else "Schedule active"
            else:
                ev_type = "monitoring_updated"
                title = "Monitoring configuration updated"
                status_str = "updated"
                detail = f"Frequency: {freq_val}" if freq_val else None

        activity_candidates.append(
            (
                ts.timestamp(),
                MonitoringActivityItem(
                    id=f"audit:{log.id}",
                    event_type=ev_type,
                    title=title,
                    status=status_str,
                    website_id=parsed_site_id,
                    website_domain=str(domain_label) if domain_label else None,
                    frequency=str(freq_val) if freq_val else None,
                    detail=detail,
                    timestamp=ts,
                ),
            )
        )

    activity_candidates.sort(key=lambda pair: pair[0], reverse=True)
    recent_activity = [entry[1] for entry in activity_candidates[:20]]

    # 4. Active Monitoring-Related Alerts (unread/read only, exclude dismissed)
    unread_priority = case((Alert.status == "unread", 0), else_=1)
    alerts_stmt = (
        select(Alert)
        .where(
            Alert.organization_id == org_id,
            Alert.status.in_(["unread", "read"]),
        )
        .order_by(unread_priority, desc(Alert.created_at))
        .limit(10)
    )
    active_alerts = (await db.execute(alerts_stmt)).scalars().all()
    monitoring_alerts: List[DashboardAlertItem] = [
        DashboardAlertItem(
            id=al.id,
            organization_id=al.organization_id,
            website_id=al.website_id,
            website_domain=domain_by_site_id.get(al.website_id) if al.website_id else None,
            scan_id=al.scan_id,
            type=al.type,
            severity=al.severity,
            title=al.title,
            message=al.message,
            status=al.status,
            sent_at=al.sent_at,
            created_at=al.created_at,
        )
        for al in active_alerts
    ]

    return MonitoringOverviewResponse(
        plan=auth.plan,
        monitoring_allowed=monitoring_allowed,
        max_frequency=max_frequency,
        max_websites=max_websites,
        used_websites=len(websites),
        summary=MonitoringOverviewSummary(
            total_registered_websites=len(websites),
            total_monitored_configured=total_monitored_configured,
            monitoring_active=monitoring_active,
            monitoring_paused=monitoring_paused,
            monitoring_failing=monitoring_failing,
            monitoring_running=monitoring_running,
            monitoring_overdue=monitoring_overdue,
            not_enrolled=not_enrolled,
            upcoming_scheduled_scans=upcoming_scheduled_scans,
            coverage_percent=coverage_percent,
        ),
        websites=website_responses,
        recent_activity=recent_activity,
        monitoring_alerts=monitoring_alerts,
    )
