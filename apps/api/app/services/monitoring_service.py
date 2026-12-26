"""
SiteSecura API - Monitoring Orchestration & Change Detection Service
Manages recurring scheduled website scans, integrates the existing secure scanner pipeline,
compares results with previous completed scans, deduplicates alerts by fingerprint,
and dispatches email notifications.
"""
import os
import re
import uuid
import logging
import hashlib
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy import select, desc
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.clock import get_current_time
from app.models.website import Website, Monitoring
from app.models.scan import Scan, ScanCheck
from app.models.alert import Alert
from app.models.user import Organization, User, OrganizationMember
from app.models.billing import Subscription
from app.core.permissions import get_plan_config, normalize_plan_name
from app.core.sanitization import sanitize_monitoring_error
from app.services.scan_service import execute_scan_job
from app.services.comparison_service import compare_scans
from app.services.email_service import (
    send_email,
    send_ssl_expiry_alert,
    send_score_drop_alert,
    send_critical_finding_alert,
)
from app.services.audit_service import record_audit_event_sync
from app.services.entitlement_service import check_and_reserve_scan_quota_sync

logger = logging.getLogger(__name__)

MONITORING_SUBSCRIPTION_PAUSED_REASON = "Monitoring paused: active paid subscription required."
MONITORING_QUOTA_EXHAUSTED_PREFIX = "Monthly scan quota exceeded"


def generate_alert_fingerprint(alert_type: str, website_id: uuid.UUID, change_token: str) -> str:
    """Generates a stable, deterministic SHA256 hex string for an alert condition."""
    raw = f"{alert_type}:{str(website_id)}:{change_token}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def create_alert_if_not_duplicate(
    db: Session,
    organization_id: uuid.UUID,
    website_id: uuid.UUID,
    alert_type: str,
    change_token: str,
    severity: str,
    title: str,
    message: str,
    scan_id: Optional[uuid.UUID] = None,
    fingerprint: Optional[str] = None,
) -> Tuple[Optional[Alert], bool]:
    """
    Atomically checks for an existing unread alert with matching fingerprint in this organization.
    If none exists, creates the alert, writes an audit record, and returns (Alert, True).
    If an unread duplicate exists, returns (None, False).
    """
    if not fingerprint:
        fingerprint = generate_alert_fingerprint(alert_type, website_id, change_token)

    dup_stmt = select(Alert).where(
        Alert.organization_id == organization_id,
        Alert.website_id == website_id,
        Alert.fingerprint == fingerprint,
        Alert.status == "unread",
    )
    existing = db.execute(dup_stmt).scalar_one_or_none()
    if existing:
        logger.info(f"Deduplicated alert '{fingerprint}' for website {website_id}; existing unread alert present.")
        return None, False

    alert = Alert(
        id=uuid.uuid4(),
        organization_id=organization_id,
        website_id=website_id,
        scan_id=scan_id,
        type=alert_type,
        severity=severity,
        title=title,
        message=message,
        status="unread",
        fingerprint=fingerprint,
        sent_at=get_current_time(),
    )
    db.add(alert)
    db.commit()

    record_audit_event_sync(
        db=db,
        action="MONITORING_ALERT_CREATED",
        entity_type="ALERT",
        organization_id=organization_id,
        entity_id=str(alert.id),
        metadata={"type": alert_type, "severity": severity, "fingerprint": fingerprint},
    )
    return alert, True


def calculate_next_scheduled_run(
    current_scheduled: Optional[datetime],
    frequency: str,
    reference_time: Optional[datetime] = None,
) -> datetime:
    """
    Calculates the next scheduled run timestamp:
    - If frequency is 'daily', interval is 1 day.
    - If frequency is 'weekly', interval is 7 days.
    - Preserves schedule alignment relative to current_scheduled without drift.
    - If current_scheduled is None or severely in the past, advances cleanly to upcoming cycle.
    - Supports MONITORING_TEST_INTERVAL_SECONDS for local end-to-end testing simulation.
    """
    if reference_time is None:
        reference_time = get_current_time()
    elif reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=timezone.utc)

    # Support testing interval override via env var (e.g. 60 seconds)
    test_interval_sec = os.getenv("MONITORING_TEST_INTERVAL_SECONDS")
    if test_interval_sec:
        try:
            delta = timedelta(seconds=float(test_interval_sec))
            return reference_time + delta
        except (ValueError, TypeError):
            pass

    interval_days = 1 if frequency == "daily" else 7
    delta = timedelta(days=interval_days)

    if not current_scheduled:
        return reference_time + delta

    base = current_scheduled if current_scheduled.tzinfo is not None else current_scheduled.replace(tzinfo=timezone.utc)
    next_time = base + delta

    # If next_time is still in the past, advance in O(1) steps until future relative to reference_time
    if next_time <= reference_time:
        overdue_sec = (reference_time - base).total_seconds()
        delta_sec = delta.total_seconds()
        steps = int(overdue_sec // delta_sec) + 1
        next_time = base + timedelta(seconds=steps * delta_sec)

    return next_time


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """Ensures a datetime instance is timezone-aware in UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def resolve_monitoring_frequency(
    plan: Optional[str],
    requested_frequency: Optional[str],
    fallback: Optional[str] = "weekly",
) -> str:
    """Validates and enforces subscription plan caps on monitoring frequency."""
    raw = requested_frequency or fallback or "weekly"
    if raw not in ("weekly", "daily"):
        raise ValueError(f"Invalid monitoring frequency: {raw}")

    plan_cfg = get_plan_config(normalize_plan_name(plan))
    if not plan_cfg.get("monitoring_allowed", False) or plan_cfg.get("monitoring_frequency") == "weekly":
        if raw == "daily":
            return "weekly"
    return raw


async def _has_active_monitoring_execution(
    db: AsyncSession,
    site_id: uuid.UUID,
    mon: Monitoring,
    current_time: datetime,
) -> bool:
    """
    Returns True when Monitoring currently tracks a live, non-stale scan execution.
    Prevents API updates or re-enables from unnecessarily fencing in-flight scans.
    """
    if mon.current_execution_id is None:
        return False

    stale_cutoff = current_time - timedelta(minutes=15)

    if mon.execution_state == "running":
        scan = (
            await db.execute(
                select(Scan).where(
                    Scan.id == mon.current_execution_id,
                    Scan.website_id == site_id,
                )
            )
        ).scalar_one_or_none()
        if scan is not None:
            return scan.status in ("pending", "running")
        started_at = _ensure_utc(mon.last_scan_started_at)
        return started_at is not None and started_at > stale_cutoff

    if mon.execution_state == "queued":
        dispatched_at = _ensure_utc(mon.last_dispatched_at)
        return dispatched_at is not None and dispatched_at > stale_cutoff

    return False


async def sync_website_monitoring_state(
    db: AsyncSession,
    site: Website,
    organization_id: uuid.UUID,
    plan: Optional[str],
    *,
    enabled: Optional[bool] = None,
    frequency: Optional[str] = None,
    create_if_missing: bool = True,
    is_new_site: bool = False,
    now: Optional[datetime] = None,
) -> Optional[Monitoring]:
    """
    Authoritative state synchronization helper for Website and Monitoring records.

    Keeps Website.monitoring_enabled / Website.monitoring_frequency and Monitoring
    synchronized across website create/update and monitoring enable/patch/disable endpoints.
    Ensures newly enrolled or un-baselined monitoring records are eligible for prompt initial
    execution while preserving duplicate guards and recurring cycle alignment.
    """
    current_time = _ensure_utc(now) or get_current_time()

    mon: Optional[Monitoring] = None
    if not is_new_site:
        stmt = select(Monitoring).where(Monitoring.website_id == site.id)
        mon = (await db.execute(stmt)).scalar_one_or_none()

    plan_cfg = get_plan_config(normalize_plan_name(plan))
    monitoring_allowed = bool(plan_cfg.get("monitoring_allowed", False))
    raw_target_enabled = enabled if enabled is not None else bool(site.monitoring_enabled)
    target_enabled = bool(raw_target_enabled and monitoring_allowed)
    fallback_freq = mon.frequency if mon else (site.monitoring_frequency or "weekly")
    effective_freq = resolve_monitoring_frequency(plan, frequency, fallback=fallback_freq)

    if mon is None:
        if enabled is not None or not monitoring_allowed:
            site.monitoring_enabled = target_enabled
        if frequency is not None or enabled is True or site.monitoring_enabled:
            site.monitoring_frequency = effective_freq

        if not target_enabled or not create_if_missing:
            return None

        # Duplicate baseline guard: if a completed monitoring scan already ran very recently
        # for this website (e.g. re-enabling after deleting Monitoring row), align cleanly from it.
        recent_mon_scan = None
        if not is_new_site:
            recent_scan_stmt = (
                select(Scan)
                .where(
                    Scan.website_id == site.id,
                    Scan.scan_type == "monitoring",
                    Scan.status == "completed",
                )
                .order_by(desc(Scan.completed_at), desc(Scan.created_at))
                .limit(1)
            )
            recent_mon_scan = (await db.execute(recent_scan_stmt)).scalar_one_or_none()

        recent_completed_at = (
            _ensure_utc(recent_mon_scan.completed_at or recent_mon_scan.created_at)
            if recent_mon_scan is not None
            else None
        )
        dup_guard_window = timedelta(hours=12 if effective_freq == "daily" else 24)
        if recent_completed_at is not None and recent_completed_at >= current_time - dup_guard_window:
            initial_last_run = recent_completed_at
            initial_last_success = recent_completed_at
            initial_last_scan_id = recent_mon_scan.id
            initial_next_run = calculate_next_scheduled_run(
                recent_completed_at,
                effective_freq,
                reference_time=current_time,
            )
        else:
            initial_last_run = None
            initial_last_success = None
            initial_last_scan_id = None
            initial_next_run = current_time

        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site.id,
            organization_id=organization_id,
            enabled=True,
            frequency=effective_freq,
            status="active",
            execution_state="idle",
            current_execution_id=None,
            retry_count=0,
            last_error=None,
            last_run_at=initial_last_run,
            last_success_at=initial_last_success,
            last_scan_id=initial_last_scan_id,
            next_run_at=initial_next_run,
        )
        db.add(mon)
        site.monitoring_enabled = True
        site.monitoring_frequency = effective_freq
        return mon

    if mon.organization_id != organization_id:
        mon.organization_id = organization_id

    was_enabled = bool(mon.enabled)
    was_failing = mon.status in ("failing", "error") or mon.execution_state in ("failed", "retry_pending")
    prev_frequency = mon.frequency
    frequency_changed = frequency is not None and effective_freq != prev_frequency
    explicit_enable = target_enabled and (enabled is True or not was_enabled)
    has_active_exec = await _has_active_monitoring_execution(db, site.id, mon, current_time)

    mon.frequency = effective_freq
    site.monitoring_frequency = effective_freq

    if target_enabled:
        mon.enabled = True
        site.monitoring_enabled = True

        if explicit_enable:
            mon.status = "active"
            mon.retry_count = 0
            mon.last_error = None
            if not has_active_exec:
                mon.execution_state = "idle"
                mon.current_execution_id = None
        elif mon.status == "error":
            mon.status = "failing"

        current_next_run = _ensure_utc(mon.next_run_at)
        baseline_anchor = _ensure_utc(mon.last_run_at) or _ensure_utc(mon.last_success_at)
        recent_success_at = _ensure_utc(mon.last_success_at)
        has_very_recent_success = (
            recent_success_at is not None
            and recent_success_at >= current_time - timedelta(minutes=15)
            and not was_failing
        )

        if has_active_exec:
            if frequency_changed:
                mon.next_run_at = calculate_next_scheduled_run(
                    baseline_anchor,
                    effective_freq,
                    reference_time=current_time,
                )
            elif current_next_run is None:
                mon.next_run_at = calculate_next_scheduled_run(
                    baseline_anchor,
                    effective_freq,
                    reference_time=current_time,
                )
        elif explicit_enable and (
            baseline_anchor is None
            or current_next_run is None
            or current_next_run <= current_time
            or was_failing
        ):
            if has_very_recent_success:
                mon.next_run_at = calculate_next_scheduled_run(
                    recent_success_at,
                    effective_freq,
                    reference_time=current_time,
                )
            else:
                mon.next_run_at = current_time
        elif frequency_changed:
            if baseline_anchor is None:
                mon.next_run_at = current_time
            else:
                mon.next_run_at = calculate_next_scheduled_run(
                    baseline_anchor,
                    effective_freq,
                    reference_time=current_time,
                )
        elif current_next_run is None:
            if baseline_anchor is None:
                mon.next_run_at = current_time
            else:
                mon.next_run_at = calculate_next_scheduled_run(
                    baseline_anchor,
                    effective_freq,
                    reference_time=current_time,
                )
    else:
        mon.enabled = False
        site.monitoring_enabled = False
        mon.status = "paused"
        if mon.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON:
            mon.last_error = None
        if not has_active_exec:
            mon.execution_state = "idle"
            mon.current_execution_id = None
        if frequency_changed and mon.last_run_at is not None:
            mon.next_run_at = calculate_next_scheduled_run(
                _ensure_utc(mon.last_run_at),
                effective_freq,
                reference_time=current_time,
            )

    return mon


def record_monitoring_failure_sync(
    sync_db: Session,
    mon: Monitoring,
    website: Optional[Website],
    error_message: Optional[str],
    now: datetime,
    *,
    force_failed_state: bool = False,
    clear_execution_id: bool = True,
) -> None:
    """
    Updates Monitoring failure metadata and bounded exponential retry backoff:
    1st failure -> 15m ('retry_pending'), 2nd -> 30m ('retry_pending'), 3rd+ -> 6h ('failed').
    """
    safe_error = sanitize_monitoring_error(error_message)
    if (
        not mon.enabled
        or mon.status == "paused"
        or (website is not None and (not website.monitoring_enabled or website.status != "active"))
    ):
        mon.last_run_at = now
        mon.last_failure_at = now
        mon.last_error = safe_error
        mon.execution_state = "idle"
        mon.enabled = False
        mon.status = "paused"
        if clear_execution_id:
            mon.current_execution_id = None
        return

    mon.last_run_at = now
    mon.last_failure_at = now
    mon.last_error = safe_error
    mon.status = "failing"
    mon.retry_count = (mon.retry_count or 0) + 1
    if clear_execution_id:
        mon.current_execution_id = None

    if not force_failed_state and mon.retry_count <= 2:
        retry_delay = timedelta(minutes=15 * (2 ** (mon.retry_count - 1)))
        test_sec = os.getenv("MONITORING_TEST_INTERVAL_SECONDS")
        if test_sec:
            try:
                retry_delay = timedelta(seconds=float(test_sec))
            except (ValueError, TypeError):
                pass
        mon.execution_state = "retry_pending"
        mon.next_run_at = now + retry_delay
        logger.warning(
            f"MONITORING_RETRY_SCHEDULED: monitoring_id={mon.id} website_id={mon.website_id} "
            f"attempt={mon.retry_count}/3 "
            f"retry_at={mon.next_run_at.isoformat()} error={safe_error}"
        )
    else:
        mon.execution_state = "failed"
        mon.next_run_at = now + timedelta(hours=6)
        logger.error(
            f"MONITORING_SCAN_FAILED: monitoring_id={mon.id} website_id={mon.website_id} "
            f"retries exhausted or hard failure. "
            f"next_recovery={mon.next_run_at.isoformat()} error={safe_error}"
        )


def handle_monitoring_quota_exhaustion_sync(
    sync_db: Session,
    mon: Monitoring,
    website: Website,
    effective_plan: str,
    now: Optional[datetime] = None,
    *,
    max_scans: Optional[int] = None,
    commit: bool = True,
) -> datetime:
    """
    Records explicit quota exhaustion state on Monitoring without silently reporting active/ok
    and postpones next_run_at cleanly without consuming quota.
    """
    current_time = _ensure_utc(now) or get_current_time()
    postponed_until = current_time + timedelta(days=1)

    limit_note = f" ({max_scans} scans/month)" if max_scans is not None else ""
    mon.status = "failing"
    mon.execution_state = "idle"
    mon.current_execution_id = None
    mon.last_failure_at = current_time
    mon.last_error = (
        f"{MONITORING_QUOTA_EXHAUSTED_PREFIX}{limit_note} for '{effective_plan}' plan. "
        f"Next scheduled attempt postponed until {postponed_until.strftime('%Y-%m-%d %H:%M UTC')}."
    )
    mon.next_run_at = postponed_until

    record_audit_event_sync(
        db=sync_db,
        action="MONITORING_SKIPPED_QUOTA",
        entity_type="MONITORING",
        organization_id=website.organization_id,
        entity_id=str(mon.id),
        metadata={
            "website_id": str(website.id),
            "plan": effective_plan,
            "reason": "Monthly scan quota exceeded",
            "postponed_until": postponed_until.isoformat(),
        },
    )
    if commit:
        sync_db.commit()
    return postponed_until


def pause_organization_monitoring_for_lapse_sync(
    sync_db: Session,
    organization_id: uuid.UUID,
    new_plan: Optional[str] = "free",
    now: Optional[datetime] = None,
    *,
    commit: bool = False,
) -> int:
    """
    Consistent monitoring downgrade/lapse handler:
    - If new_plan disallows monitoring, pauses both Website and Monitoring consistently while
      preserving history and recording MONITORING_SUBSCRIPTION_PAUSED_REASON for safe renewal restore.
    - If new_plan allows weekly-only monitoring, clamps 'daily' configurations to 'weekly'.
    """
    current_time = _ensure_utc(now) or get_current_time()
    norm_plan = normalize_plan_name(new_plan)
    plan_cfg = get_plan_config(norm_plan)

    rows = sync_db.execute(
        select(Monitoring, Website)
        .join(Website, Website.id == Monitoring.website_id)
        .where(Website.organization_id == organization_id)
    ).all()

    changed = 0
    if not plan_cfg.get("monitoring_allowed", False):
        # Also pause orphaned websites where Monitoring row may be missing
        orphan_sites = sync_db.execute(
            select(Website).where(
                Website.organization_id == organization_id,
                Website.monitoring_enabled == True,
            )
        ).scalars().all()

        mon_site_ids = set()
        for mon, site in rows:
            mon_site_ids.add(site.id)
            if mon.enabled or site.monitoring_enabled or mon.status != "paused":
                mon.enabled = False
                mon.status = "paused"
                mon.execution_state = "idle"
                mon.current_execution_id = None
                mon.last_error = MONITORING_SUBSCRIPTION_PAUSED_REASON
                site.monitoring_enabled = False
                record_audit_event_sync(
                    db=sync_db,
                    action="MONITORING_PAUSED_UNENTITLED",
                    entity_type="MONITORING",
                    organization_id=organization_id,
                    entity_id=str(mon.id),
                    metadata={
                        "website_id": str(site.id),
                        "plan": norm_plan,
                        "reason": "Subscription inactive or downgraded below monitoring entitlement",
                    },
                )
                changed += 1

        for site in orphan_sites:
            if site.id not in mon_site_ids and site.monitoring_enabled:
                site.monitoring_enabled = False
                changed += 1
    else:
        for mon, site in rows:
            if plan_cfg.get("monitoring_frequency") == "weekly" and mon.frequency == "daily":
                mon.frequency = "weekly"
                site.monitoring_frequency = "weekly"
                if mon.enabled:
                    mon.next_run_at = calculate_next_scheduled_run(
                        _ensure_utc(mon.last_run_at),
                        "weekly",
                        reference_time=current_time,
                    )
                changed += 1

    if commit and changed > 0:
        sync_db.commit()
    return changed


async def pause_organization_monitoring_for_lapse(
    db: AsyncSession,
    organization_id: uuid.UUID,
    new_plan: Optional[str] = "free",
    now: Optional[datetime] = None,
) -> int:
    """Async counterpart to pause_organization_monitoring_for_lapse_sync for FastAPI endpoints."""
    from app.services.audit_service import record_audit_event

    current_time = _ensure_utc(now) or get_current_time()
    norm_plan = normalize_plan_name(new_plan)
    plan_cfg = get_plan_config(norm_plan)

    rows = (
        await db.execute(
            select(Monitoring, Website)
            .join(Website, Website.id == Monitoring.website_id)
            .where(Website.organization_id == organization_id)
        )
    ).all()

    changed = 0
    if not plan_cfg.get("monitoring_allowed", False):
        mon_site_ids = set()
        for mon, site in rows:
            mon_site_ids.add(site.id)
            if mon.enabled or site.monitoring_enabled or mon.status != "paused":
                mon.enabled = False
                mon.status = "paused"
                mon.execution_state = "idle"
                mon.current_execution_id = None
                mon.last_error = MONITORING_SUBSCRIPTION_PAUSED_REASON
                site.monitoring_enabled = False
                await record_audit_event(
                    db=db,
                    action="MONITORING_PAUSED_UNENTITLED",
                    entity_type="MONITORING",
                    organization_id=organization_id,
                    entity_id=str(mon.id),
                    metadata={
                        "website_id": str(site.id),
                        "plan": norm_plan,
                        "reason": "Subscription inactive or downgraded below monitoring entitlement",
                    },
                )
                changed += 1

        orphan_sites = (
            await db.execute(
                select(Website).where(
                    Website.organization_id == organization_id,
                    Website.monitoring_enabled == True,
                )
            )
        ).scalars().all()
        for site in orphan_sites:
            if site.id not in mon_site_ids:
                site.monitoring_enabled = False
                changed += 1
    else:
        for mon, site in rows:
            if plan_cfg.get("monitoring_frequency") == "weekly" and mon.frequency == "daily":
                mon.frequency = "weekly"
                site.monitoring_frequency = "weekly"
                if mon.enabled:
                    mon.next_run_at = calculate_next_scheduled_run(
                        _ensure_utc(mon.last_run_at),
                        "weekly",
                        reference_time=current_time,
                    )
                changed += 1
    return changed


def restore_subscription_monitoring_sync(
    sync_db: Session,
    organization_id: uuid.UUID,
    new_plan: Optional[str],
    now: Optional[datetime] = None,
    *,
    commit: bool = False,
) -> int:
    """
    Restores monitoring automatically upon subscription activation or renewal ONLY for
    records paused due to subscription lapse/downgrade (preserving user-disabled websites).
    """
    current_time = _ensure_utc(now) or get_current_time()
    norm_plan = normalize_plan_name(new_plan)
    plan_cfg = get_plan_config(norm_plan)

    if not plan_cfg.get("monitoring_allowed", False):
        pause_organization_monitoring_for_lapse_sync(
            sync_db, organization_id, new_plan=norm_plan, now=current_time, commit=commit
        )
        return 0

    rows = sync_db.execute(
        select(Monitoring, Website)
        .join(Website, Website.id == Monitoring.website_id)
        .where(
            Website.organization_id == organization_id,
            Website.status == "active",
        )
    ).all()

    restored = 0
    for mon, site in rows:
        effective_freq = resolve_monitoring_frequency(norm_plan, mon.frequency)

        # Case 1: Paused specifically because subscription had lapsed
        if not mon.enabled and mon.status == "paused" and mon.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON:
            mon.enabled = True
            mon.status = "active"
            mon.frequency = effective_freq
            mon.execution_state = "idle"
            mon.current_execution_id = None
            mon.retry_count = 0
            mon.last_error = None
            site.monitoring_enabled = True
            site.monitoring_frequency = effective_freq

            existing_next = _ensure_utc(mon.next_run_at)
            if existing_next is None or existing_next <= current_time:
                mon.next_run_at = calculate_next_scheduled_run(
                    _ensure_utc(mon.last_run_at),
                    effective_freq,
                    reference_time=current_time,
                )

            record_audit_event_sync(
                db=sync_db,
                action="MONITORING_RESTORED_ON_RENEWAL",
                entity_type="MONITORING",
                organization_id=organization_id,
                entity_id=str(mon.id),
                metadata={
                    "website_id": str(site.id),
                    "plan": norm_plan,
                    "frequency": effective_freq,
                },
            )
            restored += 1
        elif mon.enabled:
            # Clamp frequency on downgrade (e.g., Pro -> Basic) or clear stale quota error on plan upgrade
            if mon.frequency != effective_freq:
                mon.frequency = effective_freq
                site.monitoring_frequency = effective_freq
                mon.next_run_at = calculate_next_scheduled_run(
                    _ensure_utc(mon.last_run_at),
                    effective_freq,
                    reference_time=current_time,
                )
            if mon.last_error and mon.last_error.startswith(MONITORING_QUOTA_EXHAUSTED_PREFIX):
                mon.status = "active"
                mon.last_error = None
                mon.next_run_at = calculate_next_scheduled_run(
                    _ensure_utc(mon.last_run_at),
                    effective_freq,
                    reference_time=current_time,
                )

    if commit and restored > 0:
        sync_db.commit()
    return restored


async def restore_subscription_monitoring(
    db: AsyncSession,
    organization_id: uuid.UUID,
    new_plan: Optional[str],
    now: Optional[datetime] = None,
) -> int:
    """Async counterpart to restore_subscription_monitoring_sync for FastAPI endpoints."""
    from app.services.audit_service import record_audit_event

    current_time = _ensure_utc(now) or get_current_time()
    norm_plan = normalize_plan_name(new_plan)
    plan_cfg = get_plan_config(norm_plan)

    if not plan_cfg.get("monitoring_allowed", False):
        await pause_organization_monitoring_for_lapse(db, organization_id, new_plan=norm_plan, now=current_time)
        return 0

    rows = (
        await db.execute(
            select(Monitoring, Website)
            .join(Website, Website.id == Monitoring.website_id)
            .where(
                Website.organization_id == organization_id,
                Website.status == "active",
            )
        )
    ).all()

    restored = 0
    for mon, site in rows:
        effective_freq = resolve_monitoring_frequency(norm_plan, mon.frequency)
        if not mon.enabled and mon.status == "paused" and mon.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON:
            mon.enabled = True
            mon.status = "active"
            mon.frequency = effective_freq
            mon.execution_state = "idle"
            mon.current_execution_id = None
            mon.retry_count = 0
            mon.last_error = None
            site.monitoring_enabled = True
            site.monitoring_frequency = effective_freq

            existing_next = _ensure_utc(mon.next_run_at)
            if existing_next is None or existing_next <= current_time:
                mon.next_run_at = calculate_next_scheduled_run(
                    _ensure_utc(mon.last_run_at),
                    effective_freq,
                    reference_time=current_time,
                )
            await record_audit_event(
                db=db,
                action="MONITORING_RESTORED_ON_RENEWAL",
                entity_type="MONITORING",
                organization_id=organization_id,
                entity_id=str(mon.id),
                metadata={"website_id": str(site.id), "plan": norm_plan, "frequency": effective_freq},
            )
            restored += 1
        elif mon.enabled:
            if mon.frequency != effective_freq:
                mon.frequency = effective_freq
                site.monitoring_frequency = effective_freq
                mon.next_run_at = calculate_next_scheduled_run(
                    _ensure_utc(mon.last_run_at),
                    effective_freq,
                    reference_time=current_time,
                )
            if mon.last_error and mon.last_error.startswith(MONITORING_QUOTA_EXHAUSTED_PREFIX):
                mon.status = "active"
                mon.last_error = None
                mon.next_run_at = calculate_next_scheduled_run(
                    _ensure_utc(mon.last_run_at),
                    effective_freq,
                    reference_time=current_time,
                )
    return restored


def repair_orphaned_monitoring_records_sync(
    sync_db: Session,
    now: Optional[datetime] = None,
    stagger_step_seconds: int = 300,
    *,
    commit: bool = True,
) -> Dict[str, int]:
    """
    Idempotent repair utility & migration backfill for legacy monitoring inconsistencies:
    1. Backfills NULL Monitoring.organization_id strictly from Website.organization_id.
    2. Creates missing Monitoring records for Website.monitoring_enabled=True rows when active & entitled,
       with staggered future next_run_at values to avoid a thundering herd on deployment.
    3. Disables/pauses unentitled or inactive websites instead of enabling invalid monitoring.
    4. Normalizes invalid frequencies, legacy status='error' -> 'failing', and NULL next_run_at.
    """
    current_time = _ensure_utc(now) or get_current_time()
    stats = {
        "org_id_backfilled": 0,
        "created_missing": 0,
        "unentitled_disabled": 0,
        "normalized_rows": 0,
    }

    # Build organization -> active plan lookup (respecting active subscriptions and admin-owned orgs)
    subs = sync_db.execute(select(Subscription)).scalars().all()
    org_plan_map: Dict[uuid.UUID, str] = {}
    for sub in subs:
        if sub.status in ("active", "trialing"):
            org_plan_map[sub.organization_id] = normalize_plan_name(sub.plan)
        else:
            org_plan_map[sub.organization_id] = "free"

    try:
        admin_org_rows = sync_db.execute(
            select(OrganizationMember.organization_id)
            .join(User, User.id == OrganizationMember.user_id)
            .where(User.role == "admin")
        ).scalars().all()
        for admin_org_id in admin_org_rows:
            if admin_org_id is not None:
                org_plan_map[admin_org_id] = "admin"
    except Exception:
        pass

    # 1. Inspect existing Monitoring records joined to Website
    existing_rows = sync_db.execute(
        select(Monitoring, Website).join(Website, Website.id == Monitoring.website_id)
    ).all()

    seen_website_ids = set()
    stagger_idx = 0

    for mon, site in existing_rows:
        seen_website_ids.add(site.id)
        row_changed = False

        if site.organization_id is not None and mon.organization_id != site.organization_id:
            mon.organization_id = site.organization_id
            stats["org_id_backfilled"] += 1
            row_changed = True

        plan = org_plan_map.get(site.organization_id, "free")
        plan_cfg = get_plan_config(plan)
        entitled = bool(plan_cfg.get("monitoring_allowed", False)) and site.status == "active"

        # Normalize invalid / plan-disallowed frequencies
        raw_freq = mon.frequency if mon.frequency in ("weekly", "daily") else "weekly"
        effective_freq = resolve_monitoring_frequency(plan, raw_freq)
        if mon.frequency != effective_freq or site.monitoring_frequency != effective_freq:
            mon.frequency = effective_freq
            site.monitoring_frequency = effective_freq
            row_changed = True

        if mon.status == "error":
            mon.status = "failing"
            row_changed = True

        if not mon.enabled:
            # Never auto-enable user-disabled or paused monitoring records
            if site.monitoring_enabled or mon.status != "paused":
                site.monitoring_enabled = False
                mon.status = "paused"
                row_changed = True
        elif not entitled:
            mon.enabled = False
            mon.status = "paused"
            mon.execution_state = "idle"
            mon.current_execution_id = None
            if site.status == "active":
                mon.last_error = MONITORING_SUBSCRIPTION_PAUSED_REASON
            site.monitoring_enabled = False
            stats["unentitled_disabled"] += 1
            row_changed = True
        elif not site.monitoring_enabled or mon.status == "paused":
            # Respect legacy Website.monitoring_enabled=False or Monitoring.status='paused' without re-enabling
            mon.enabled = False
            mon.status = "paused"
            mon.execution_state = "idle"
            mon.current_execution_id = None
            site.monitoring_enabled = False
            row_changed = True
        else:
            if mon.next_run_at is None:
                delay_sec = 300 + (stagger_idx % 48) * stagger_step_seconds
                mon.next_run_at = current_time + timedelta(seconds=delay_sec)
                stagger_idx += 1
                row_changed = True

        if row_changed:
            stats["normalized_rows"] += 1

    # 2. Repair Websites marked monitoring_enabled=True with no Monitoring record
    candidate_sites = sync_db.execute(
        select(Website).where(Website.monitoring_enabled == True)
    ).scalars().all()

    for site in candidate_sites:
        if site.id in seen_website_ids:
            continue

        plan = org_plan_map.get(site.organization_id, "free")
        plan_cfg = get_plan_config(plan)
        entitled = bool(plan_cfg.get("monitoring_allowed", False)) and site.status == "active"

        if not entitled:
            site.monitoring_enabled = False
            stats["unentitled_disabled"] += 1
            continue

        raw_freq = site.monitoring_frequency if site.monitoring_frequency in ("weekly", "daily") else "weekly"
        effective_freq = resolve_monitoring_frequency(plan, raw_freq)
        delay_sec = 300 + (stagger_idx % 48) * stagger_step_seconds
        stagger_idx += 1

        site.monitoring_frequency = effective_freq
        mon = Monitoring(
            id=uuid.uuid4(),
            website_id=site.id,
            organization_id=site.organization_id,
            enabled=True,
            frequency=effective_freq,
            status="active",
            execution_state="idle",
            current_execution_id=None,
            retry_count=0,
            last_error=None,
            next_run_at=current_time + timedelta(seconds=delay_sec),
        )
        sync_db.add(mon)
        stats["created_missing"] += 1

    if commit:
        sync_db.commit()
    return stats


def run_monitored_website_scan(
    website_id: uuid.UUID,
    sync_db: Optional[Session] = None,
    execution_id: Optional[uuid.UUID] = None,
    simulated_now: Optional[datetime] = None,
) -> Optional[Scan]:
    """
    Executes a scheduled monitoring scan for a website with idempotent tracking:
    1. Validates website and active monitoring configuration.
    2. Re-verifies organization subscription entitlement (Pro/Agency/Basic).
    3. Atomically checks and consumes monthly scan quota.
    4. Guards against concurrent duplicate executions.
    5. Sets execution_state='running', tracks start timestamp.
    6. Finds previous completed scan for baseline/diff comparison.
    7. Runs real scanner engine via execute_scan_job.
    8. On success: sets execution_state='completed', status='active', advances next_run_at authoritatively.
    9. On failure: sets execution_state='retry_pending' or 'failed', status='failing', logs error, schedules retry.
    10. Dispatches deduplicated change alerts & notifications without breaking scan persistence.
    """
    now = get_current_time(simulated_now)
    stmt = select(Website).where(Website.id == website_id)
    website = sync_db.execute(stmt).scalar_one_or_none()

    if not website or not website.monitoring_enabled:
        logger.info(f"MONITORING_DISABLED: Skipping scan for {website_id}: website not found or monitoring disabled.")
        return None

    # Load Monitoring record
    mon_stmt = select(Monitoring).where(Monitoring.website_id == website.id)
    mon = sync_db.execute(mon_stmt).scalar_one_or_none()
    if not mon or not mon.enabled:
        logger.info(f"MONITORING_DISABLED: Skipping scan for {website_id}: monitoring configuration inactive.")
        return None

    # Re-verify organization subscription plan entitlement
    sub_stmt = select(Subscription).where(Subscription.organization_id == website.organization_id)
    sub = sync_db.execute(sub_stmt).scalar_one_or_none()
    effective_plan = normalize_plan_name(sub.plan) if (sub and sub.status in ("active", "trialing")) else "free"
    plan_cfg = get_plan_config(effective_plan)

    if not plan_cfg.get("monitoring_allowed", False):
        logger.warning(
            f"Organization {website.organization_id} has plan '{effective_plan}' which is not entitled to monitoring. "
            f"Pausing scheduled execution."
        )
        pause_organization_monitoring_for_lapse_sync(
            sync_db,
            website.organization_id,
            new_plan=effective_plan,
            now=now,
            commit=True,
        )
        return None

    # Idempotency / fencing / cancellation check BEFORE reserving quota so redeliveries
    # or superseded executions never double-charge quota or clobber a newer execution
    if execution_id and mon.current_execution_id and mon.current_execution_id != execution_id:
        logger.warning(
            f"FENCING_REJECT_PRE_SCAN: Execution {execution_id} for website_id={website.id} "
            f"(monitoring_id={mon.id}) superseded by active current_execution_id={mon.current_execution_id}. "
            f"Aborting before execution."
        )
        return None

    target_scan_id = execution_id or uuid.uuid4()
    existing_scan_stmt = select(Scan).where(Scan.id == target_scan_id)
    existing_scan = sync_db.execute(existing_scan_stmt).scalar_one_or_none()
    if existing_scan and existing_scan.status == "completed":
        logger.info(
            f"MONITORING_ALREADY_COMPLETED: Execution {target_scan_id} already completed "
            f"for website_id={website.id}."
        )
        return existing_scan
    if existing_scan and existing_scan.status in ("canceled", "cancelled"):
        logger.info(
            f"MONITORING_SCAN_CANCELLED: Execution {target_scan_id} for website_id={website.id} "
            f"was cancelled; cleaning up monitoring state."
        )
        mon.execution_state = "idle"
        mon.current_execution_id = None
        mon.last_run_at = now
        mon.last_error = "Scan was cancelled before completion."
        mon.next_run_at = calculate_next_scheduled_run(mon.next_run_at, mon.frequency, now)
        sync_db.commit()
        return existing_scan

    # Check and reserve scan quota slot
    usage = check_and_reserve_scan_quota_sync(sync_db, website.organization_id, effective_plan)
    if not usage:
        logger.warning(
            f"Organization {website.organization_id} exceeded monthly scan quota. "
            f"Postponing monitoring scan for website_id={website.id}."
        )
        handle_monitoring_quota_exhaustion_sync(
            sync_db,
            mon,
            website,
            effective_plan=effective_plan,
            now=now,
            max_scans=plan_cfg.get("max_scans_per_month"),
            commit=True,
        )
        return None

    # Update Monitoring record to RUNNING state
    mon.execution_state = "running"
    mon.last_scan_started_at = now
    mon.current_execution_id = target_scan_id
    sync_db.commit()

    logger.info(
        f"MONITORING_TASK_STARTED: monitoring_id={mon.id} website_id={website.id} "
        f"scan_id={target_scan_id} execution_id={target_scan_id} "
        f"timestamp={now.isoformat()}"
    )

    # Find previous completed scan for comparison
    prev_stmt = (
        select(Scan)
        .where(
            Scan.website_id == website.id,
            Scan.status == "completed",
            Scan.organization_id == website.organization_id,
            Scan.id != target_scan_id,
        )
        .order_by(desc(Scan.completed_at))
        .limit(1)
    )
    prev_scan = sync_db.execute(prev_stmt).scalar_one_or_none()

    # Create new monitoring scan record if not already created
    if not existing_scan:
        new_scan = Scan(
            id=target_scan_id,
            organization_id=website.organization_id,
            website_id=website.id,
            domain=website.domain,
            normalized_domain=website.normalized_domain,
            status="queued",
            scan_type="monitoring",
        )
        sync_db.add(new_scan)
        sync_db.commit()
    else:
        new_scan = existing_scan

    record_audit_event_sync(
        db=sync_db,
        action="MONITORING_SCAN_STARTED",
        entity_type="SCAN",
        organization_id=website.organization_id,
        entity_id=str(new_scan.id),
        metadata={"domain": website.domain, "website_id": str(website.id)},
    )

    # Execute scan using existing real scanner engine
    try:
        completed_scan = execute_scan_job(new_scan.id, sync_db)
    except Exception as exec_exc:
        # Preserve exception propagation for Celery retry/handling, while ensuring DB is never poisoned
        try:
            sync_db.rollback()
        except Exception:
            pass
        logger.error(
            f"Unhandled exception inside monitoring scan execution for website_id={website.id} "
            f"(scan_id={new_scan.id}, execution_id={target_scan_id}): "
            f"{sanitize_monitoring_error(str(exec_exc))}"
        )
        try:
            fail_now = get_current_time(simulated_now)
            scan_row = sync_db.execute(select(Scan).where(Scan.id == new_scan.id)).scalar_one_or_none()
            if scan_row and scan_row.status not in ("completed", "canceled", "cancelled"):
                scan_row.status = "failed"
                scan_row.error_message = sanitize_monitoring_error(str(exec_exc))
                scan_row.completed_at = fail_now
                if scan_row.organization_id:
                    from app.services.entitlement_service import refund_scan_quota_sync
                    refund_scan_quota_sync(sync_db, scan_row.organization_id, scan=scan_row)
            mon_row = sync_db.execute(select(Monitoring).where(Monitoring.id == mon.id)).scalar_one_or_none()
            site_row = sync_db.execute(select(Website).where(Website.id == website.id)).scalar_one_or_none()
            if mon_row and (not execution_id or not mon_row.current_execution_id or mon_row.current_execution_id == execution_id):
                if (
                    not mon_row.enabled
                    or mon_row.status == "paused"
                    or not site_row
                    or not site_row.monitoring_enabled
                    or site_row.status != "active"
                ):
                    mon_row.current_execution_id = None
                    mon_row.execution_state = "idle"
                    mon_row.enabled = False
                    mon_row.status = "paused"
                else:
                    record_monitoring_failure_sync(sync_db, mon_row, site_row, str(exec_exc), fail_now)
            sync_db.commit()
        except Exception as cleanup_err:
            logger.error(
                f"Failed post-exception cleanup for website_id={website.id}: "
                f"{sanitize_monitoring_error(str(cleanup_err))}"
            )
            try:
                sync_db.rollback()
            except Exception:
                pass
        raise

    now_completed = get_current_time(simulated_now)

    # Post-scan Fencing Token & Disabled-State Validation:
    # Verify that while the scanner was running, no newer execution superseded this one
    # and monitoring was not disabled/deleted while scan was in flight.
    sync_db.refresh(mon)
    sync_db.refresh(website)
    if execution_id and mon.current_execution_id and mon.current_execution_id != execution_id:
        logger.warning(
            f"FENCING_REJECT_POST_SCAN: Scan {completed_scan.id if completed_scan else target_scan_id} "
            f"finished for website_id={website.id}, "
            f"but database current_execution_id changed to {mon.current_execution_id}. "
            f"Suppressing monitoring state and schedule updates to protect newer execution."
        )
        return completed_scan

    if not mon.enabled or not website.monitoring_enabled or website.status != "active":
        logger.info(
            f"MONITORING_DISABLED_POST_SCAN: Monitoring disabled/paused for website_id={website.id} while scan "
            f"{completed_scan.id if completed_scan else target_scan_id} was in flight. Preserving paused state."
        )
        mon.current_execution_id = None
        mon.execution_state = "idle"
        mon.enabled = False
        mon.status = "paused"
        website.monitoring_enabled = False
        mon.last_run_at = now_completed
        if completed_scan and completed_scan.status == "completed":
            mon.last_success_at = now_completed
            mon.last_scan_id = completed_scan.id
        sync_db.commit()
        return completed_scan

    if completed_scan and completed_scan.status == "completed":
        mon.last_run_at = now_completed
        mon.last_success_at = now_completed
        mon.last_scan_id = completed_scan.id
        mon.execution_state = "completed"
        mon.status = "active"
        mon.last_error = None
        mon.retry_count = 0
        mon.current_execution_id = None

        # Authoritatively advance next_run_at ONLY upon successful completion
        mon.next_run_at = calculate_next_scheduled_run(mon.next_run_at, mon.frequency, now_completed)
        sync_db.commit()

        logger.info(
            f"MONITORING_SCAN_COMPLETED: monitoring_id={mon.id} website_id={website.id} "
            f"scan_id={completed_scan.id} execution_id={target_scan_id} "
            f"score={completed_scan.score} next_run_at={mon.next_run_at.isoformat()} timestamp={now_completed.isoformat()}"
        )
        logger.info(
            f"MONITORING_NEXT_RUN_UPDATED: monitoring_id={mon.id} website_id={website.id} "
            f"next_run_at={mon.next_run_at.isoformat()} frequency={mon.frequency}"
        )

        record_audit_event_sync(
            db=sync_db,
            action="MONITORING_SCAN_COMPLETED",
            entity_type="SCAN",
            organization_id=website.organization_id,
            entity_id=str(completed_scan.id),
            metadata={"score": completed_scan.score, "domain": website.domain},
        )

        # Evaluate availability probe & transition monitoring incident lifecycle (isolated from scan persistence)
        try:
            from app.services.monitoring_incident_service import record_availability_probe_result
            sync_db.refresh(mon)
            record_availability_probe_result(
                sync_db,
                website=website,
                mon=mon,
                scan=completed_scan,
                execution_id=execution_id,
                simulated_now=simulated_now,
                dispatch_emails=True,
            )
        except Exception as inc_err:
            logger.error(
                f"Error evaluating availability incident for website_id={website.id} "
                f"(scan_id={completed_scan.id}): {sanitize_monitoring_error(str(inc_err))}"
            )

        # Run comparison and dispatch alerts (isolated from scan persistence)
        try:
            check_and_dispatch_alerts(website, prev_scan, completed_scan, sync_db)
        except Exception as alert_err:
            logger.error(
                f"Error dispatching monitoring alerts for website_id={website.id} "
                f"(scan_id={completed_scan.id}): {sanitize_monitoring_error(str(alert_err))}"
            )
    elif completed_scan and completed_scan.status in ("canceled", "cancelled"):
        mon.last_run_at = now_completed
        mon.last_error = "Scan execution cancelled before completion."
        mon.execution_state = "idle"
        mon.current_execution_id = None
        mon.status = "active" if mon.enabled else "paused"
        mon.next_run_at = calculate_next_scheduled_run(mon.next_run_at, mon.frequency, now_completed)
        if completed_scan.organization_id:
            try:
                from app.services.entitlement_service import refund_scan_quota_sync
                refund_scan_quota_sync(sync_db, completed_scan.organization_id, scan=completed_scan)
            except Exception as q_err:
                logger.warning(f"Could not refund quota for cancelled scan {completed_scan.id}: {sanitize_monitoring_error(str(q_err))}")
        sync_db.commit()
    else:
        raw_err = completed_scan.error_message if (completed_scan and completed_scan.error_message) else "Scan execution failed"
        record_monitoring_failure_sync(sync_db, mon, website, raw_err, now_completed)
        sync_db.commit()

        record_audit_event_sync(
            db=sync_db,
            action="MONITORING_SCAN_FAILED",
            entity_type="SCAN",
            organization_id=website.organization_id,
            entity_id=str(new_scan.id),
            metadata={"error": mon.last_error, "domain": website.domain, "retry_count": mon.retry_count},
        )

    return completed_scan


def check_and_dispatch_alerts(
    website: Website,
    prev_scan: Optional[Scan],
    current_scan: Scan,
    sync_db: Session,
):
    """
    Compares previous scan and current scan using comparison_service:
    - Score drop >= 5 points
    - New high/critical findings
    - DNS record changes (A, MX, SPF, DMARC, DNSSEC)
    - Security header removals (HSTS, CSP, etc.)
    - SSL certificate expiration (< 30d, < 14d, < 7d, expired)
    Applies atomic fingerprint deduplication before creating alerts and sending email notifications.
    """
    comparison = compare_scans(prev_scan, current_scan)

    if comparison["is_baseline"]:
        logger.info(f"Baseline scan established for website_id={website.id} (scan_id={current_scan.id}). No change alerts generated.")
        return

    from app.services.email_dispatch_service import (
        EmailDispatchService,
        compute_ssl_expiry_event_key,
        resolve_org_alert_recipients,
    )

    # Fetch notification recipient candidates (active owners & admins; EmailDispatchService enforces
    # per-alert-type preferences and active suppression checks consistently)
    recipient_rows = resolve_org_alert_recipients(sync_db, website.organization_id)

    # 1. Score Drop Alert
    if comparison["score"]["is_drop"]:
        delta = comparison["score"]["delta"]
        prev_s = comparison["score"]["previous"]
        curr_s = comparison["score"]["current"]
        title = f"Security Score Dropped by {abs(delta)} Points ({prev_s} → {curr_s})"
        msg = f"Security score for {website.domain} dropped from {prev_s}/100 to {curr_s}/100."
        sev = "critical" if delta <= -15 else "high" if delta <= -10 else "warning"

        alert, created = create_alert_if_not_duplicate(
            db=sync_db,
            organization_id=website.organization_id,
            website_id=website.id,
            alert_type="score_drop",
            change_token=f"drop_{curr_s}",
            severity=sev,
            title=title,
            message=msg,
            scan_id=current_scan.id,
        )
        if created and alert:
            for rec in recipient_rows:
                EmailDispatchService.dispatch_email(
                    sync_db,
                    recipient_email=rec["email"],
                    subject=f"Alert: Security score dropped for {website.domain}",
                    text_content=msg,
                    category="monitoring",
                    scope="monitoring",
                    event_key=f"score_drop:{alert.id}",
                    template_id="score_drop",
                    template_context={
                        "domain": website.domain,
                        "previous_score": prev_s,
                        "current_score": curr_s,
                        "website_id": str(website.id),
                    },
                    organization_id=website.organization_id,
                    user_id=rec["user_id"],
                    user_preferences=rec["preferences"],
                    alert_type="score_drop",
                    commit=True,
                )

    # 2. New Findings Alerts
    for finding in comparison["new_findings"]:
        sev = (finding.get("severity") or "warning").lower()
        if sev in ("critical", "high", "medium"):
            ctype = finding["check_type"]
            title = f"New Security Issue: {finding['title']}"
            msg = f"New {sev.upper()} severity issue identified on {website.domain}: {finding['summary']}"
            alert, created = create_alert_if_not_duplicate(
                db=sync_db,
                organization_id=website.organization_id,
                website_id=website.id,
                alert_type="new_finding",
                change_token=ctype,
                severity=sev,
                title=title,
                message=msg,
                scan_id=current_scan.id,
            )
            if created and alert and sev in ("critical", "high"):
                for rec in recipient_rows:
                    EmailDispatchService.dispatch_email(
                        sync_db,
                        recipient_email=rec["email"],
                        subject=f"{sev.upper()} Security Issue Found on {website.domain}",
                        text_content=finding["summary"] or msg,
                        category="monitoring",
                        scope="monitoring",
                        event_key=f"critical_finding:{alert.id}",
                        template_id="critical_finding",
                        template_context={
                            "domain": website.domain,
                            "finding_title": finding["title"],
                            "severity": sev,
                            "summary": finding["summary"],
                            "scan_id": str(current_scan.id),
                        },
                        organization_id=website.organization_id,
                        user_id=rec["user_id"],
                        user_preferences=rec["preferences"],
                        alert_type="critical_finding",
                        commit=True,
                    )

    # 3. DNS Changes Alerts
    for dns_change in comparison["dns_changes"]:
        rtype = dns_change["record_type"]
        title = f"DNS Configuration Changed: {rtype} Record"
        msg = dns_change["description"]
        alert, created = create_alert_if_not_duplicate(
            db=sync_db,
            organization_id=website.organization_id,
            website_id=website.id,
            alert_type="dns_change",
            change_token=f"{rtype}:{dns_change.get('current')}",
            severity="warning",
            title=title,
            message=msg,
            scan_id=current_scan.id,
        )
        if created and alert:
            from urllib.parse import quote as url_quote
            from app.core.config import get_email_app_base_url

            email_base = get_email_app_base_url()
            subject = f"SiteSecura Alert: DNS {rtype} records changed for {website.domain}"
            body = (
                f"Hello,\n\n"
                f"SiteSecura automated monitoring detected a DNS record modification for {website.domain}.\n\n"
                f"{msg}\n\n"
                f"View details: {email_base}/dashboard/websites/{url_quote(str(website.id), safe='')}\n\n"
                f"— The SiteSecura Security Team"
            )
            for rec in recipient_rows:
                EmailDispatchService.dispatch_email(
                    sync_db,
                    recipient_email=rec["email"],
                    subject=subject,
                    text_content=body,
                    category="monitoring",
                    scope="monitoring",
                    event_key=f"dns_change:{alert.id}",
                    organization_id=website.organization_id,
                    user_id=rec["user_id"],
                    user_preferences=rec["preferences"],
                    alert_type="dns_change",
                    commit=True,
                )

    # 4. Security Header Removals Alerts
    for h_change in comparison["header_changes"]:
        if h_change["change"] == "removed":
            htype = h_change["header_type"]
            title = f"Security Header Removed: {h_change['name']}"
            msg = h_change["description"]
            alert, created = create_alert_if_not_duplicate(
                db=sync_db,
                organization_id=website.organization_id,
                website_id=website.id,
                alert_type="header_removed",
                change_token=f"removed_{htype}",
                severity=h_change["severity"],
                title=title,
                message=msg,
                scan_id=current_scan.id,
            )
            if created and alert:
                from urllib.parse import quote as url_quote
                from app.core.config import get_email_app_base_url

                email_base = get_email_app_base_url()
                subject = f"SiteSecura Alert: Security header removed on {website.domain}"
                body = (
                    f"Hello,\n\n"
                    f"SiteSecura monitoring detected that the security header '{h_change['name']}' was removed or disabled on {website.domain}.\n\n"
                    f"Removing security headers exposes your application to clickjacking, protocol downgrade, or content injection attacks.\n\n"
                    f"View fix guide: {email_base}/dashboard/websites/{url_quote(str(website.id), safe='')}\n\n"
                    f"— The SiteSecura Security Team"
                )
                for rec in recipient_rows:
                    EmailDispatchService.dispatch_email(
                        sync_db,
                        recipient_email=rec["email"],
                        subject=subject,
                        text_content=body,
                        category="monitoring",
                        scope="monitoring",
                        event_key=f"header_removed:{alert.id}",
                        organization_id=website.organization_id,
                        user_id=rec["user_id"],
                        user_preferences=rec["preferences"],
                        alert_type="header_removed",
                        commit=True,
                    )

    # 5. SSL Expiry Alerts (shared bucket event key prevents duplicates with weekly SSL Beat task)
    for ssl_change in comparison["ssl_changes"]:
        bucket = ssl_change.get("bucket")
        if bucket in ("30_days", "14_days", "7_days", "expired"):
            title = "SSL Certificate Expiry Warning" if bucket != "expired" else "SSL Certificate Expired"
            msg = ssl_change["description"]
            alert, created = create_alert_if_not_duplicate(
                db=sync_db,
                organization_id=website.organization_id,
                website_id=website.id,
                alert_type="ssl_expiring",
                change_token=f"ssl_{bucket}",
                severity=ssl_change["severity"],
                title=title,
                message=msg,
                scan_id=current_scan.id,
            )
            if created and alert:
                days = max(0, ssl_change["days_remaining"])
                shared_ssl_event_key = compute_ssl_expiry_event_key(
                    website_id=website.id,
                    days_remaining=days,
                    bucket=bucket,
                    reference_time=get_current_time(),
                )
                for rec in recipient_rows:
                    EmailDispatchService.dispatch_email(
                        sync_db,
                        recipient_email=rec["email"],
                        subject=f"SSL Certificate Expiry Warning for {website.domain}",
                        text_content=msg,
                        category="monitoring",
                        scope="monitoring",
                        event_key=shared_ssl_event_key,
                        template_id="ssl_expiry",
                        template_context={"domain": website.domain, "days_remaining": days},
                        organization_id=website.organization_id,
                        user_id=rec["user_id"],
                        user_preferences=rec["preferences"],
                        alert_type="ssl_expiry",
                        commit=True,
                    )


# Alias for backward compatibility / tests
run_monitored_scan_for_website = run_monitored_website_scan
