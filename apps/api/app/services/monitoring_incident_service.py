"""
SiteSecura - Monitoring Availability & Incident Lifecycle Service (EMAIL-6)
Decouples genuine target website downtime/recovery from internal worker/scanner failures
and dispatches deduplicated transactional downtime & recovery notifications via EMAIL-3.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select, desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.scan import Scan
from app.models.website import Website, Monitoring, MonitoringIncident
from app.services.email_dispatch_service import (
    EmailDispatchService,
    resolve_org_alert_recipients,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AvailabilityProbeEvaluation:
    outcome: str  # "up", "down", "inconclusive"
    reason_code: str
    summary: str
    status_code: Optional[int] = None


def _utc_now(simulated_now: Optional[datetime] = None) -> datetime:
    now = simulated_now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        return now.replace(tzinfo=timezone.utc)
    return now


def _format_duration_label(opened_at: Optional[datetime], recovered_at: Optional[datetime]) -> str:
    if not opened_at or not recovered_at:
        return "a brief period"
    o = opened_at if opened_at.tzinfo else opened_at.replace(tzinfo=timezone.utc)
    r = recovered_at if recovered_at.tzinfo else recovered_at.replace(tzinfo=timezone.utc)
    seconds = max(0, int((r - o).total_seconds()))
    if seconds < 60:
        return f"{seconds} seconds"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    hours = minutes // 60
    rem_minutes = minutes % 60
    if rem_minutes:
        return f"{hours}h {rem_minutes}m"
    return f"{hours} hour{'s' if hours != 1 else ''}"


def _derive_reason_code_from_error(raw_err: Optional[str]) -> str:
    lowered = (raw_err or "").lower()
    if "timeout" in lowered or "timed out" in lowered:
        return "connection_timeout"
    if "nxdomain" in lowered or "name or service not known" in lowered or "dns" in lowered:
        return "dns_resolution_failed"
    if "refused" in lowered:
        return "connection_refused"
    if "ssl" in lowered or "tls" in lowered or "certificate" in lowered:
        return "tls_handshake_failed"
    return "target_unreachable"


def evaluate_scan_availability(scan: Optional[Scan]) -> AvailabilityProbeEvaluation:
    """
    Classifies website availability strictly from completed scan target evidence.
    Internal scanner crashes, queued/running/cancelled/failed jobs, and SSRF validation blocks
    ALWAYS return outcome='inconclusive' so they never fabricate customer downtime alerts.
    """
    if not scan:
        return AvailabilityProbeEvaluation(
            outcome="inconclusive",
            reason_code="missing_scan",
            summary="No completed scan record available.",
        )

    status = (scan.status or "").strip().lower()
    if status != "completed":
        return AvailabilityProbeEvaluation(
            outcome="inconclusive",
            reason_code=f"scan_{status or 'unknown'}",
            summary="Internal scan execution did not complete; target availability is inconclusive.",
        )

    meta = scan.scan_metadata if isinstance(scan.scan_metadata, dict) else {}
    probe = meta.get("availability_probe") if isinstance(meta.get("availability_probe"), dict) else None

    if probe is not None:
        if bool(probe.get("ssrf_rejected")):
            return AvailabilityProbeEvaluation(
                outcome="inconclusive",
                reason_code="ssrf_validation_rejected",
                summary="Target rejected by network safety validation policy; no downtime incident recorded.",
            )

        http_avail = bool(probe.get("http_available", False))
        https_avail = bool(probe.get("https_available", False))
        http_status = probe.get("http_status")
        https_status = probe.get("https_status")
        err_code = probe.get("error_code")

        if http_avail or https_avail:
            statuses = [s for s in (https_status, http_status) if isinstance(s, int)]
            healthy_statuses = [s for s in statuses if 100 <= s < 500]
            if healthy_statuses:
                primary_status = https_status if isinstance(https_status, int) and https_status < 500 else healthy_statuses[0]
                return AvailabilityProbeEvaluation(
                    outcome="up",
                    reason_code="probe_ok",
                    summary=f"Target responded with HTTP {primary_status}.",
                    status_code=primary_status,
                )
            if statuses and all(s >= 500 for s in statuses):
                primary_5xx = https_status if isinstance(https_status, int) and https_status >= 500 else statuses[0]
                return AvailabilityProbeEvaluation(
                    outcome="down",
                    reason_code=f"http_{primary_5xx}",
                    summary=f"Target responded with server error HTTP {primary_5xx} across available endpoints.",
                    status_code=primary_5xx,
                )
            return AvailabilityProbeEvaluation(
                outcome="up",
                reason_code="probe_ok",
                summary="Target HTTP/HTTPS endpoint responded.",
                status_code=statuses[0] if statuses else None,
            )

        reason = _derive_reason_code_from_error(err_code)
        return AvailabilityProbeEvaluation(
            outcome="down",
            reason_code=reason,
            summary="Target failed to respond on both HTTP and HTTPS availability probes.",
            status_code=None,
        )

    # Fallback inspection of persisted ScanCheck rows for completed scans without scan_metadata
    checks = list(getattr(scan, "checks", None) or [])
    if not checks:
        return AvailabilityProbeEvaluation(
            outcome="inconclusive",
            reason_code="missing_probe_evidence",
            summary="Completed scan lacks HTTP availability probe telemetry.",
        )

    for chk in checks:
        if getattr(chk, "check_type", None) == "domain_validation":
            return AvailabilityProbeEvaluation(
                outcome="inconclusive",
                reason_code="ssrf_validation_rejected",
                summary="Target rejected by domain validation.",
            )

    avail_checks = [c for c in checks if getattr(c, "check_type", None) in ("https_availability", "http_redirect")]
    for chk in avail_checks:
        if getattr(chk, "check_type", None) == "https_availability" and getattr(chk, "status", None) == "pass":
            return AvailabilityProbeEvaluation(
                outcome="up",
                reason_code="https_available",
                summary="HTTPS endpoint responded cleanly.",
            )

    # Check if checks indicate complete HTTP+HTTPS unreachability
    for chk in avail_checks:
        title_l = (getattr(chk, "title", "") or "").lower()
        summary_l = (getattr(chk, "summary", "") or "").lower()
        sev = (getattr(chk, "severity", "") or "").lower()
        if getattr(chk, "status", None) in ("high", "critical") or sev in ("high", "critical"):
            if any(token in title_l or token in summary_l for token in ("unavailable", "unreachable", "timeout", "timed out", "connection failed", "502", "503", "504")):
                reason = _derive_reason_code_from_error(summary_l)
                return AvailabilityProbeEvaluation(
                    outcome="down",
                    reason_code=reason,
                    summary="HTTPS/HTTP availability checks reported target unavailability.",
                )

    return AvailabilityProbeEvaluation(
        outcome="up",
        reason_code="checks_completed",
        summary="Completed security scan reached target.",
    )


def _dispatch_incident_notifications_sync(
    sync_db: Session,
    *,
    website: Website,
    incident: MonitoringIncident,
    event_kind: str,  # "down" | "recovered"
    status_code: Optional[int] = None,
) -> int:
    """
    Dispatches EMAIL-3 downtime or monitoring_recovery notifications for an incident.
    Uses idempotent per-incident event keys and respects recipient notification preferences.
    MUST be called only after the incident state transition is committed to PostgreSQL/SQLite.
    """
    recipients = resolve_org_alert_recipients(sync_db, website.organization_id)
    sent_count = 0
    for rec in recipients:
        if event_kind == "down":
            event_key = f"website:{website.id}:incident:{incident.id}:down"
            subject = f"[SiteSecura] Website Down: {website.domain}"
            text_body = (
                f"Continuous monitoring detected that {website.domain} is unreachable "
                f"({incident.failure_reason_code}): {incident.failure_summary}"
            )
            template_id = "downtime"
            context: Dict[str, Any] = {
                "domain": website.domain,
                "error_details": incident.failure_summary,
                "status_code": status_code,
            }
            alert_type = "downtime"
        else:
            event_key = f"website:{website.id}:incident:{incident.id}:recovered"
            duration_label = _format_duration_label(incident.opened_at, incident.recovered_at)
            subject = f"[SiteSecura] Service Recovered: {website.domain} is back online"
            text_body = (
                f"Continuous monitoring confirmed {website.domain} recovered after {duration_label}."
            )
            template_id = "monitoring_recovery"
            context = {
                "domain": website.domain,
                "incident_duration_label": duration_label,
                "recovery_summary": "Target HTTP/HTTPS endpoints responded cleanly.",
                "website_id": str(website.id),
            }
            alert_type = "monitoring_recovery"

        try:
            EmailDispatchService.dispatch_email(
                sync_db,
                recipient_email=rec["email"],
                subject=subject,
                text_content=text_body,
                category="monitoring",
                scope="monitoring",
                event_key=event_key,
                template_id=template_id,
                template_context=context,
                organization_id=website.organization_id,
                user_id=rec["user_id"],
                user_preferences=rec["preferences"],
                alert_type=alert_type,
                commit=True,
            )
            sent_count += 1
        except Exception as exc:
            logger.warning(
                "email_metric=incident_%s_dispatch_failed incident_id=%s website_id=%s error_type=%s",
                event_kind,
                incident.id,
                website.id,
                type(exc).__name__,
            )
    return sent_count


def record_availability_probe_result(
    sync_db: Session,
    *,
    website: Website,
    mon: Monitoring,
    scan: Optional[Scan],
    execution_id: Optional[uuid.UUID] = None,
    confirmation_threshold: Optional[int] = None,
    simulated_now: Optional[datetime] = None,
    dispatch_emails: bool = True,
) -> Optional[MonitoringIncident]:
    """
    Applies availability probe state transition on Monitoring & MonitoringIncident with:
    - Fencing validation (`execution_id`)
    - Disabled/paused monitoring guard
    - Consecutive failure confirmation threshold before opening a new incident
    - Atomic single OPEN incident per website invariant
    - Post-commit downtime & recovery notification dispatch via EMAIL-3
    """
    now = _utc_now(simulated_now)

    # Serialize availability state transitions per Monitoring row on PostgreSQL before reading or
    # inserting MonitoringIncident rows to prevent lock-order deadlocks and lost failure increments.
    if (
        getattr(mon, "id", None) is not None
        and sync_db.bind is not None
        and sync_db.bind.dialect.name == "postgresql"
    ):
        locked_mon_id = sync_db.execute(
            select(Monitoring.id).where(Monitoring.id == mon.id).with_for_update()
        ).scalar_one_or_none()
        if locked_mon_id is not None:
            sync_db.refresh(mon)

    # Never mutate incident state for disabled, paused, or inactive websites
    if not mon.enabled or not website.monitoring_enabled or website.status != "active":
        logger.info(
            "INCIDENT_SKIPPED_DISABLED: website_id=%s mon_enabled=%s",
            website.id,
            mon.enabled,
        )
        return None

    # Execution-ID fencing check
    if execution_id and mon.current_execution_id and mon.current_execution_id != execution_id:
        logger.warning(
            "INCIDENT_FENCING_REJECTED: website_id=%s stale_exec=%s current_exec=%s",
            website.id,
            execution_id,
            mon.current_execution_id,
        )
        return None

    eval_res = evaluate_scan_availability(scan)
    if eval_res.outcome == "inconclusive":
        logger.info(
            "INCIDENT_PROBE_INCONCLUSIVE: website_id=%s reason=%s",
            website.id,
            eval_res.reason_code,
        )
        return None

    threshold = max(
        1,
        int(
            confirmation_threshold
            if confirmation_threshold is not None
            else settings.MONITORING_DOWN_CONFIRMATION_THRESHOLD
        ),
    )

    open_stmt = (
        select(MonitoringIncident)
        .where(
            MonitoringIncident.website_id == website.id,
            MonitoringIncident.status == "open",
        )
        .order_by(desc(MonitoringIncident.opened_at))
        .limit(1)
    )
    if sync_db.bind and sync_db.bind.dialect.name == "postgresql":
        open_stmt = open_stmt.with_for_update()

    open_incident = sync_db.execute(open_stmt).scalar_one_or_none()
    pending_notification: Optional[Tuple[MonitoringIncident, str, Optional[int]]] = None

    if eval_res.outcome == "down":
        mon.consecutive_down_count = int(mon.consecutive_down_count or 0) + 1
        if open_incident:
            open_incident.failure_count = int(open_incident.failure_count or 1) + 1
            open_incident.last_checked_at = now
            open_incident.failure_reason_code = eval_res.reason_code
            open_incident.failure_summary = eval_res.summary[:1000]
            mon.availability_status = "down"
            sync_db.commit()
            return open_incident

        if mon.consecutive_down_count < threshold:
            mon.availability_status = "degraded"
            sync_db.commit()
            logger.info(
                "INCIDENT_PENDING_CONFIRMATION: website_id=%s count=%s threshold=%s reason=%s",
                website.id,
                mon.consecutive_down_count,
                threshold,
                eval_res.reason_code,
            )
            return None

        # Threshold reached — open an incident atomically
        new_incident = MonitoringIncident(
            id=uuid.uuid4(),
            website_id=website.id,
            organization_id=website.organization_id,
            status="open",
            opened_at=now,
            last_checked_at=now,
            opening_scan_id=scan.id if scan else None,
            opening_execution_id=execution_id,
            failure_count=mon.consecutive_down_count,
            failure_reason_code=eval_res.reason_code,
            failure_summary=eval_res.summary[:1000],
            down_notification_sent_at=now,
        )
        mon.availability_status = "down"
        try:
            with sync_db.begin_nested():
                sync_db.add(new_incident)
                sync_db.flush()
            sync_db.commit()
            open_incident = new_incident
            pending_notification = (new_incident, "down", eval_res.status_code)
            logger.warning(
                "MONITORING_INCIDENT_OPENED: website_id=%s incident_id=%s reason=%s count=%s",
                website.id,
                new_incident.id,
                eval_res.reason_code,
                new_incident.failure_count,
            )
        except IntegrityError:
            # Another concurrent worker already opened the single OPEN incident for this website
            existing_open = sync_db.execute(open_stmt).scalar_one_or_none()
            if existing_open:
                existing_open.failure_count = int(existing_open.failure_count or 1) + 1
                existing_open.last_checked_at = now
                sync_db.commit()
                return existing_open
            sync_db.commit()
            return None

    elif eval_res.outcome == "up":
        mon.consecutive_down_count = 0
        mon.availability_status = "up"
        if open_incident:
            open_incident.status = "recovered"
            open_incident.recovered_at = now
            open_incident.last_checked_at = now
            open_incident.recovery_scan_id = scan.id if scan else None
            open_incident.recovery_execution_id = execution_id
            open_incident.recovery_notification_sent_at = now
            sync_db.commit()
            pending_notification = (open_incident, "recovered", eval_res.status_code)
            logger.info(
                "MONITORING_INCIDENT_RECOVERED: website_id=%s incident_id=%s",
                website.id,
                open_incident.id,
            )
        else:
            sync_db.commit()

    if dispatch_emails and pending_notification is not None:
        inc_obj, kind, status_code = pending_notification
        _dispatch_incident_notifications_sync(
            sync_db,
            website=website,
            incident=inc_obj,
            event_kind=kind,
            status_code=status_code,
        )

    return open_incident


async def list_website_incidents(
    db: AsyncSession,
    *,
    website_id: uuid.UUID,
    organization_id: uuid.UUID,
    limit: int = 20,
    offset: int = 0,
) -> List[MonitoringIncident]:
    """Lists recent availability incidents strictly scoped to the tenant website."""
    bounded_limit = max(1, min(int(limit), 100))
    bounded_offset = max(0, int(offset))
    stmt = (
        select(MonitoringIncident)
        .where(
            MonitoringIncident.website_id == website_id,
            MonitoringIncident.organization_id == organization_id,
        )
        .order_by(desc(MonitoringIncident.opened_at))
        .offset(bounded_offset)
        .limit(bounded_limit)
    )
    return list((await db.execute(stmt)).scalars().all())


async def get_active_website_incident(
    db: AsyncSession,
    *,
    website_id: uuid.UUID,
    organization_id: uuid.UUID,
) -> Optional[MonitoringIncident]:
    stmt = (
        select(MonitoringIncident)
        .where(
            MonitoringIncident.website_id == website_id,
            MonitoringIncident.organization_id == organization_id,
            MonitoringIncident.status == "open",
        )
        .order_by(desc(MonitoringIncident.opened_at))
        .limit(1)
    )
    return (await db.execute(stmt)).scalar_one_or_none()
