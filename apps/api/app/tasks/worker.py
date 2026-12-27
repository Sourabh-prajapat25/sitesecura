"""
Scanly API - Background Worker Tasks
Executes scans, scheduled monitoring, SSL expiration audits, and alerts.
"""
import os
import sys
import json
import uuid
import logging
from typing import Optional, Any, Dict
from datetime import datetime, timezone, timedelta

# Ensure project root and apps/api directory are on python path
current_dir = os.path.dirname(os.path.abspath(__file__))
api_root = os.path.abspath(os.path.join(current_dir, "..", ".."))
project_root = os.path.abspath(os.path.join(api_root, "..", ".."))
if project_root not in sys.path:
    sys.path.insert(0, project_root)
if api_root not in sys.path:
    sys.path.insert(0, api_root)

from sqlalchemy import select, and_, or_
from celery.exceptions import SoftTimeLimitExceeded, MaxRetriesExceededError, Retry
from app.tasks.celery_app import celery_app
from app.db.session import get_sync_db
from app.services.scan_service import execute_scan_job, execute_deep_scan_job
from app.services.monitoring_service import (
    run_monitored_website_scan,
    record_monitoring_failure_sync,
    handle_monitoring_quota_exhaustion_sync,
    pause_organization_monitoring_for_lapse_sync,
    sanitize_monitoring_error,
)
from app.models.scan import Scan
from app.models.website import Website, Monitoring
from app.models.billing import Subscription, UsageRecord
from app.core.permissions import PLAN_CAPABILITIES, normalize_plan_name
from app.core.config import settings
from app.core.clock import get_current_time
from app.services.entitlement_service import (
    refund_scan_quota_sync,
    get_current_usage_period,
    dispatch_scan_task,
)
from app.services.audit_service import record_audit_event_sync

logger = logging.getLogger(__name__)


def _record_monitoring_heartbeat(component: str, payload: Dict[str, Any]) -> None:
    """Best-effort Redis heartbeat for operator diagnostics without failing task execution."""
    try:
        import redis
        redis_url = settings.REDIS_URL or settings.CELERY_BROKER_URL
        r = redis.Redis.from_url(redis_url, socket_connect_timeout=0.5, socket_timeout=0.5)
        r.set(f"sitesecura:monitoring:{component}_heartbeat", json.dumps(payload), ex=900)
    except Exception:
        pass


def _cleanup_failed_monitoring_execution(
    db,
    website_id: uuid.UUID,
    execution_id: Optional[uuid.UUID],
    error_message: str,
    now: datetime,
    *,
    force_failed_state: bool = False,
    audit_action: str = "MONITORING_SCAN_FAILED",
) -> None:
    """
    Cleans up both Scan and Monitoring records after worker timeout, retry exhaustion,
    or uncaught execution failure, preserving fencing tokens and refunding quota once.
    """
    safe_error = sanitize_monitoring_error(error_message)
    try:
        already_recorded_for_exec = False
        if execution_id is not None:
            existing_scan = db.execute(select(Scan).where(Scan.id == execution_id)).scalar_one_or_none()
            if existing_scan and existing_scan.status == "failed" and existing_scan.completed_at is not None:
                already_recorded_for_exec = True
            _mark_scan_failed_safe(db, execution_id, safe_error)

        mon = db.execute(select(Monitoring).where(Monitoring.website_id == website_id)).scalar_one_or_none()
        website = db.execute(select(Website).where(Website.id == website_id)).scalar_one_or_none()
        if mon and (
            execution_id is None
            or mon.current_execution_id is None
            or mon.current_execution_id == execution_id
        ):
            if (
                already_recorded_for_exec
                and mon.current_execution_id is None
                and mon.execution_state in ("retry_pending", "failed")
                and not force_failed_state
            ):
                db.commit()
                return
            record_monitoring_failure_sync(
                db,
                mon,
                website,
                safe_error,
                now,
                force_failed_state=force_failed_state,
            )
            db.commit()
            if website:
                record_audit_event_sync(
                    db=db,
                    action=audit_action,
                    entity_type="MONITORING",
                    organization_id=website.organization_id,
                    entity_id=str(execution_id or mon.id),
                    metadata={
                        "website_id": str(website_id),
                        "domain": website.domain,
                        "error": safe_error,
                        "retry_count": mon.retry_count,
                    },
                )
    except Exception as cleanup_err:
        logger.error(f"Failed monitoring cleanup for website {website_id}: {sanitize_monitoring_error(str(cleanup_err))}")
        try:
            db.rollback()
        except Exception:
            pass


def _mark_scan_failed_safe(db, scan_id: uuid.UUID, error_message: str):
    """
    Safely marks a scan failed in DB if not already completed, setting completed_at
    and refunding quota if applicable.
    """
    try:
        stmt = select(Scan).where(Scan.id == scan_id)
        scan = db.execute(stmt).scalar_one_or_none()
        if scan and scan.status != "completed":
            scan.status = "failed"
            scan.error_message = error_message
            scan.completed_at = get_current_time()
            if scan.organization_id:
                try:
                    refund_scan_quota_sync(db, scan.organization_id, scan=scan)
                except Exception as q_err:
                    logger.warning(f"Could not refund quota for failed scan {scan_id}: {sanitize_monitoring_error(str(q_err))}")
            db.commit()
    except Exception as db_err:
        logger.error(f"Failed to mark scan {scan_id} failed in DB: {sanitize_monitoring_error(str(db_err))}")
        try:
            db.rollback()
        except Exception:
            pass


@celery_app.task(name="app.tasks.worker.scan_website_task", bind=True, max_retries=2, default_retry_delay=10)
def scan_website_task(self, scan_id_str: str):
    """Celery worker task to execute security scan."""
    scan_id = uuid.UUID(scan_id_str)
    db = get_sync_db()
    try:
        logger.info(f"Starting Celery scan task for scan_id: {scan_id}")
        scan = execute_scan_job(scan_id, db)
        if not scan:
            retries = getattr(self.request, "retries", 0)
            max_retries = getattr(self, "max_retries", 2)
            has_task_id = bool(getattr(self.request, "id", None))
            if retries < max_retries and has_task_id:
                logger.warning(
                    f"Scan {scan_id} not found in database on attempt {retries + 1}/{max_retries + 1}. "
                    "Retrying task after 2s countdown to accommodate database commit / replication lag..."
                )
                raise self.retry(countdown=2, exc=ValueError(f"Scan {scan_id} not yet visible in database"))
            else:
                logger.error(
                    f"Scan {scan_id} not found in database after {retries + 1} attempts. Task marked as failed."
                )
                return {"status": "failed", "scan_id": str(scan_id), "error": "SCAN_NOT_FOUND_IN_DB"}

        if scan.status == "failed":
            logger.error(f"Scan {scan_id} completed in failed state: {scan.error_message}")
            return {"status": "failed", "scan_id": str(scan.id), "error": scan.error_message or "SCAN_FAILED"}

        return {"status": "success", "scan_id": str(scan.id), "score": scan.score}
    except Retry:
        raise
    except SoftTimeLimitExceeded:
        logger.error(f"Task scan_website_task exceeded soft time limit (120s) for {scan_id}")
        _mark_scan_failed_safe(db, scan_id, "Scan timed out (exceeded worker soft time limit).")
        return {"status": "failed", "scan_id": str(scan_id), "error": "SOFT_TIME_LIMIT_EXCEEDED"}
    except MaxRetriesExceededError:
        logger.critical(f"Task scan_website_task max retries exceeded for {scan_id}")
        _mark_scan_failed_safe(db, scan_id, "Scan task failed after maximum retries.")
        raise
    except Exception as exc:
        logger.error(
            f"Task scan_website_task attempt {self.request.retries + 1}/{self.max_retries + 1} "
            f"failed for {scan_id}: {sanitize_monitoring_error(str(exc))}"
        )
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            _mark_scan_failed_safe(db, scan_id, f"Scan task failed after maximum retries: {exc}")
            raise
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.deep_scan_website_task", bind=True, max_retries=2, default_retry_delay=15)
def deep_scan_website_task(self, scan_id_str: str):
    """Celery worker task to execute deep website security scan."""
    scan_id = uuid.UUID(scan_id_str)
    db = get_sync_db()
    try:
        logger.info(f"Starting Celery deep scan task for scan_id: {scan_id}")
        scan = execute_deep_scan_job(scan_id, db)
        if not scan:
            retries = getattr(self.request, "retries", 0)
            max_retries = getattr(self, "max_retries", 2)
            has_task_id = bool(getattr(self.request, "id", None))
            if retries < max_retries and has_task_id:
                logger.warning(
                    f"Deep scan {scan_id} not found in database on attempt {retries + 1}/{max_retries + 1}. "
                    "Retrying task after 2s countdown to accommodate database commit / replication lag..."
                )
                raise self.retry(countdown=2, exc=ValueError(f"Deep scan {scan_id} not yet visible in database"))
            else:
                logger.error(
                    f"Deep scan {scan_id} not found in database after {retries + 1} attempts. Task marked as failed."
                )
                return {"status": "failed", "scan_id": str(scan_id), "error": "SCAN_NOT_FOUND_IN_DB"}

        if scan.status == "failed":
            logger.error(f"Deep scan {scan_id} completed in failed state: {scan.error_message}")
            return {"status": "failed", "scan_id": str(scan.id), "error": scan.error_message or "SCAN_FAILED"}

        return {"status": "success", "scan_id": str(scan.id), "score": scan.score}
    except Retry:
        raise
    except SoftTimeLimitExceeded:
        logger.error(f"Task deep_scan_website_task exceeded soft time limit (120s) for {scan_id}")
        _mark_scan_failed_safe(db, scan_id, "Deep scan timed out (exceeded worker soft time limit).")
        return {"status": "failed", "scan_id": str(scan_id), "error": "SOFT_TIME_LIMIT_EXCEEDED"}
    except MaxRetriesExceededError:
        logger.critical(f"Task deep_scan_website_task max retries exceeded for {scan_id}")
        _mark_scan_failed_safe(db, scan_id, "Deep scan task failed after maximum retries.")
        raise
    except Exception as exc:
        logger.error(
            f"Task deep_scan_website_task attempt {self.request.retries + 1}/{self.max_retries + 1} "
            f"failed for {scan_id}: {sanitize_monitoring_error(str(exc))}"
        )
        try:
            raise self.retry(exc=exc)
        except MaxRetriesExceededError:
            _mark_scan_failed_safe(db, scan_id, f"Deep scan task failed after maximum retries: {exc}")
            raise
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.run_monitoring_scan_task", bind=True, max_retries=2, default_retry_delay=30, ignore_result=True)
def run_monitoring_scan_task(self, website_id_str: str, execution_id_str: str = None, simulated_now_str: Optional[str] = None):
    """Celery worker task to execute scheduled monitoring scan with retry safety and execution tracking."""
    website_id = uuid.UUID(website_id_str)
    simulated_now: Optional[datetime] = None
    execution_id: Optional[uuid.UUID] = None
    db = get_sync_db()
    try:
        execution_id = uuid.UUID(execution_id_str) if execution_id_str else None

        # Production Safety Guard: Reject simulated_now if running in production
        if os.getenv("ENVIRONMENT", "development").lower() == "production":
            simulated_now = None
        else:
            simulated_now = datetime.fromisoformat(simulated_now_str) if simulated_now_str else None
            if simulated_now is None:
                simulated_now = get_current_time()

        # Pre-start Fencing & Idempotency Validation
        if execution_id:
            mon = db.execute(select(Monitoring).where(Monitoring.website_id == website_id)).scalar_one_or_none()
            if not mon:
                logger.warning(f"FENCING_REJECT: Monitoring record not found for website {website_id}.")
                return {"status": "dropped", "reason": "monitoring_record_missing"}

            # Idempotency check: Check if a Scan with this execution_id already finished
            existing_scan = db.execute(select(Scan).where(Scan.id == execution_id)).scalar_one_or_none()
            if existing_scan and existing_scan.status in ("completed", "failed", "canceled", "cancelled"):
                logger.info(f"FENCING_IDEMPOTENT: Execution {execution_id} already finished with status '{existing_scan.status}'.")
                return {"status": "already_completed", "scan_id": str(existing_scan.id)}

            # Fencing check: Does the database current_execution_id still match?
            if mon.current_execution_id and mon.current_execution_id != execution_id:
                logger.warning(
                    f"FENCING_REJECT_PRE_START: Task execution_id {execution_id} for website {website_id} "
                    f"does not match database current_execution_id {mon.current_execution_id}. "
                    f"This task was superseded by a newer execution. Dropping."
                )
                return {"status": "fenced_out", "reason": "superseded_by_newer_execution"}
        else:
            mon_lookup = db.execute(select(Monitoring.current_execution_id).where(Monitoring.website_id == website_id)).scalar_one_or_none()
            execution_id = mon_lookup

        logger.info(f"Executing scheduled monitoring scan for website {website_id} (execution_id: {execution_id})")
        scan = run_monitored_website_scan(website_id, db, execution_id=execution_id, simulated_now=simulated_now)
        if not scan:
            return {"status": "failed", "website_id": str(website_id), "error": "MONITORING_SCAN_EXECUTION_FAILED"}
        if scan.status in ("canceled", "cancelled"):
            return {"status": "cancelled", "website_id": str(website_id), "scan_id": str(scan.id)}
        if scan.status == "failed":
            return {"status": "failed", "website_id": str(website_id), "scan_id": str(scan.id), "error": scan.error_message or "SCAN_FAILED"}
        return {
            "status": "success",
            "website_id": str(website_id),
            "scan_id": str(scan.id),
            "score": scan.score,
        }
    except Retry:
        raise
    except SoftTimeLimitExceeded:
        logger.error(f"Task run_monitoring_scan_task exceeded soft time limit (120s) for website {website_id}")
        try:
            db.rollback()
        except Exception:
            pass
        _cleanup_failed_monitoring_execution(
            db,
            website_id,
            execution_id,
            "Monitoring scan timed out (exceeded worker soft time limit).",
            get_current_time(simulated_now),
            force_failed_state=True,
            audit_action="MONITORING_SCAN_TIMEOUT",
        )
        return {"status": "failed", "website_id": str(website_id), "error": "SOFT_TIME_LIMIT_EXCEEDED"}
    except MaxRetriesExceededError:
        logger.critical(f"Task run_monitoring_scan_task max retries exceeded for website {website_id}")
        try:
            db.rollback()
        except Exception:
            pass
        _cleanup_failed_monitoring_execution(
            db,
            website_id,
            execution_id,
            "Monitoring scan task failed after maximum retries.",
            get_current_time(simulated_now),
            force_failed_state=True,
            audit_action="MONITORING_SCAN_FAILED",
        )
        raise
    except Exception as exc:
        safe_exc = sanitize_monitoring_error(str(exc))
        logger.error(
            f"Task run_monitoring_scan_task attempt {self.request.retries + 1}/{self.max_retries + 1} "
            f"failed for website_id={website_id} execution_id={execution_id}: {safe_exc}"
        )

        # Check if run_monitored_website_scan already cleanly recorded this execution failure,
        # refunded quota, and scheduled bounded retry_pending/failed state so we do not trigger
        # a conflicting Celery self.retry on a Scan already marked terminal 'failed'.
        already_handled = False
        if execution_id is not None:
            try:
                db.rollback()
            except Exception:
                pass
            try:
                handled_scan = db.execute(select(Scan).where(Scan.id == execution_id)).scalar_one_or_none()
                handled_mon = db.execute(select(Monitoring).where(Monitoring.website_id == website_id)).scalar_one_or_none()
                if (
                    handled_scan is not None
                    and handled_scan.status == "failed"
                    and handled_scan.completed_at is not None
                    and handled_mon is not None
                    and handled_mon.current_execution_id is None
                    and handled_mon.execution_state in ("retry_pending", "failed", "idle")
                ):
                    already_handled = True
            except Exception:
                already_handled = False

        if already_handled:
            return {
                "status": "failed",
                "website_id": str(website_id),
                "execution_id": str(execution_id),
                "error": safe_exc,
            }

        has_task_id = bool(getattr(self.request, "id", None))
        if has_task_id:
            try:
                raise self.retry(exc=exc)
            except MaxRetriesExceededError:
                try:
                    db.rollback()
                except Exception:
                    pass
                _cleanup_failed_monitoring_execution(
                    db,
                    website_id,
                    execution_id,
                    f"Monitoring scan task failed after maximum retries: {safe_exc}",
                    get_current_time(simulated_now),
                    force_failed_state=True,
                    audit_action="MONITORING_SCAN_FAILED",
                )
                raise
        else:
            try:
                db.rollback()
            except Exception:
                pass
            _cleanup_failed_monitoring_execution(
                db,
                website_id,
                execution_id,
                f"Monitoring scan task execution failed: {safe_exc}",
                get_current_time(simulated_now),
                force_failed_state=False,
                audit_action="MONITORING_SCAN_FAILED",
            )
            raise
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.schedule_monitored_scans_task")
def schedule_monitored_scans_task(
    batch_size: Optional[int] = None,
    post_claim_hook: Optional[Any] = None,
    simulated_now: Optional[datetime] = None,
):
    """
    Periodic Celery Beat monitoring dispatcher:
    1. Discovers active websites with enabled monitoring due for execution (next_run_at <= now or null).
    2. Uses SELECT ... FOR UPDATE SKIP LOCKED on PostgreSQL to prevent duplicate scheduling across dispatchers.
    3. Separates queued recovery (>5m or missing timestamp) from running recovery (>15m or missing timestamp).
    4. Verifies subscription entitlement, active live scans, and monthly quota without pre-consuming quota.
    5. Atomically claims records by assigning current_execution_id, last_dispatched_at, execution_state='queued'.
    6. Dispatches run_monitoring_scan_task to worker queue with execution_id.
    7. If dispatch fails (e.g. Redis outage), reverts claim cleanly without advancing next_run_at and logs error.
    """
    logger.info("MONITORING_DISPATCHER_STARTED: Querying due monitoring records...")
    db = get_sync_db()
    try:
        now = get_current_time(simulated_now)
        stale_running_cutoff = now - timedelta(minutes=15)
        stale_dispatch_cutoff = now - timedelta(minutes=5)

        supports_skip_locked = (
            db.bind is not None
            and hasattr(db.bind.dialect, "name")
            and db.bind.dialect.name == "postgresql"
        )

        query = (
            select(Monitoring, Website, Subscription)
            .join(Website, Website.id == Monitoring.website_id)
            .outerjoin(Subscription, Subscription.organization_id == Website.organization_id)
            .where(
                Website.status == "active",
                Website.monitoring_enabled == True,
                Monitoring.enabled == True,
                Monitoring.status != "paused",
                or_(
                    and_(
                        or_(Monitoring.next_run_at <= now, Monitoring.next_run_at == None),
                        Monitoring.execution_state.in_(["idle", "completed", "failed", "retry_pending"]),
                    ),
                    # Queued execution stalled / missing dispatch timestamp
                    and_(
                        Monitoring.execution_state == "queued",
                        or_(
                            Monitoring.last_dispatched_at <= stale_dispatch_cutoff,
                            and_(
                                Monitoring.last_dispatched_at == None,
                                or_(
                                    Monitoring.updated_at <= stale_dispatch_cutoff,
                                    Monitoring.updated_at == None,
                                    Monitoring.next_run_at <= now,
                                    Monitoring.next_run_at == None,
                                ),
                            ),
                        ),
                    ),
                    # Running execution stalled (>15m) or orphaned with missing start/dispatch timestamps
                    and_(
                        Monitoring.execution_state == "running",
                        or_(
                            and_(
                                Monitoring.last_scan_started_at != None,
                                Monitoring.last_scan_started_at <= stale_running_cutoff,
                            ),
                            and_(
                                Monitoring.last_scan_started_at == None,
                                or_(
                                    Monitoring.last_dispatched_at <= stale_running_cutoff,
                                    Monitoring.last_dispatched_at == None,
                                ),
                            ),
                        ),
                    ),
                ),
            )
            .order_by(Monitoring.next_run_at.asc().nullsfirst())
        )

        if supports_skip_locked:
            query = query.with_for_update(of=Monitoring, skip_locked=True)

        if batch_size:
            query = query.limit(batch_size)

        results = db.execute(query).all()
        logger.info(f"MONITORING_DUE_WEBSITES_FOUND: count={len(results)}")

        period_month, _, _ = get_current_usage_period()
        org_remaining_quota: Dict[uuid.UUID, int] = {}

        # Phase 1: Atomically claim all eligible records within the SKIP LOCKED transaction
        claimed_items = []
        for mon, website, sub in results:
            try:
                with db.begin_nested():
                    # Self-heal missing or conflicting Monitoring.organization_id from Website
                    if website.organization_id is not None and mon.organization_id != website.organization_id:
                        mon.organization_id = website.organization_id

                    # 1. Validate subscription entitlement
                    plan = normalize_plan_name(sub.plan) if (sub and sub.status in ("active", "trialing")) else "free"
                    cfg = PLAN_CAPABILITIES.get(plan, PLAN_CAPABILITIES["free"])

                    if not cfg.get("monitoring_allowed", False):
                        logger.info(
                            f"Skipping website_id={website.id} (org={website.organization_id}): "
                            f"plan '{plan}' lacks monitoring entitlement."
                        )
                        pause_organization_monitoring_for_lapse_sync(
                            db,
                            website.organization_id,
                            new_plan=plan,
                            now=now,
                            commit=False,
                        )
                        continue

                    # 2. Protect genuinely live running/pending/queued scans from preemption
                    live_scan_stmt = select(Scan).where(
                        Scan.website_id == website.id,
                        Scan.status.in_(["pending", "queued", "running"]),
                    ).limit(1)
                    active_scan = db.execute(live_scan_stmt).scalar_one_or_none()
                    if active_scan:
                        scan_ts = active_scan.started_at or active_scan.created_at
                        if scan_ts is not None and scan_ts.tzinfo is None:
                            scan_ts = scan_ts.replace(tzinfo=timezone.utc)
                        # Only treat as live active scan if still within running stale cutoff
                        if scan_ts is None or scan_ts > stale_running_cutoff:
                            logger.warning(
                                f"Skipping dispatch for website_id={website.id}: Scan {active_scan.id} "
                                f"is active (status={active_scan.status})."
                            )
                            continue

                    # 3. Read-only quota gate to avoid dispatching doomed scans into Celery
                    max_scans = cfg.get("max_scans_per_month", 10)
                    if website.organization_id not in org_remaining_quota:
                        usage = db.execute(
                            select(UsageRecord).where(
                                UsageRecord.organization_id == website.organization_id,
                                UsageRecord.period_month == period_month,
                            )
                        ).scalar_one_or_none()
                        used = usage.scans_count if usage else 0
                        org_remaining_quota[website.organization_id] = max(0, max_scans - used)

                    if org_remaining_quota[website.organization_id] <= 0:
                        logger.info(
                            f"Skipping dispatch for website_id={website.id}: "
                            f"org {website.organization_id} exhausted monthly scan quota."
                        )
                        handle_monitoring_quota_exhaustion_sync(
                            db,
                            mon,
                            website,
                            effective_plan=plan,
                            now=now,
                            max_scans=max_scans,
                            commit=False,
                        )
                        continue

                    # 4. Atomically claim execution record (next_run_at advances only on scan completion)
                    execution_id = uuid.uuid4()
                    mon.current_execution_id = execution_id
                    mon.last_dispatched_at = now
                    mon.execution_state = "queued"
                    org_remaining_quota[website.organization_id] -= 1

                    claimed_items.append({
                        "website_id": website.id,
                        "organization_id": website.organization_id,
                        "website_domain": website.domain,
                        "monitoring_id": mon.id,
                        "execution_id": execution_id,
                        "plan": plan,
                    })

                    logger.info(
                        f"MONITORING_EXECUTION_CLAIMED: website_id={website.id} "
                        f"execution_id={execution_id} monitoring_id={mon.id}"
                    )
            except Exception as item_err:
                logger.error(
                    f"Error claiming monitoring record for website {website.id}: "
                    f"{sanitize_monitoring_error(str(item_err))}"
                )

        if post_claim_hook:
            try:
                post_claim_hook()
            except Exception as hook_err:
                logger.error(f"post_claim_hook raised exception: {hook_err}")
                raise

        # Commit all claims atomically before releasing the SKIP LOCKED row locks
        db.commit()

        # Phase 2: Enqueue Celery tasks for all successfully claimed records
        enqueued_count = 0
        dispatch_errors = 0
        for item in claimed_items:
            website_id = item["website_id"]
            organization_id = item["organization_id"]
            execution_id = item["execution_id"]
            domain = item["website_domain"]
            mon_id = item["monitoring_id"]

            try:
                dispatch_kwargs = (
                    {"simulated_now_str": simulated_now.isoformat()}
                    if simulated_now
                    else {}
                )
                dispatch_scan_task(
                    run_monitoring_scan_task,
                    args=[str(website_id), str(execution_id)],
                    kwargs=dispatch_kwargs,
                    plan=item.get("plan", "free"),
                    force_apply_async=bool(simulated_now),
                )
                enqueued_count += 1
                logger.info(
                    f"MONITORING_TASK_ENQUEUED: website_id={website_id} monitoring_id={mon_id} "
                    f"execution_id={execution_id}"
                )
            except Exception as redis_err:
                dispatch_errors += 1
                safe_err = sanitize_monitoring_error(
                    f"Scheduler broker dispatch failed: {type(redis_err).__name__}"
                )
                logger.error(
                    f"MONITORING_DISPATCH_FAILED: Failed to enqueue website_id={website_id} "
                    f"execution_id={execution_id} to Redis ({type(redis_err).__name__}: "
                    f"{sanitize_monitoring_error(str(redis_err))}). Reverting claim."
                )
                try:
                    revert_stmt = select(Monitoring).where(Monitoring.id == mon_id)
                    mon_rec = db.execute(revert_stmt).scalar_one_or_none()
                    if mon_rec and mon_rec.current_execution_id == execution_id:
                        mon_rec.execution_state = "idle"
                        mon_rec.current_execution_id = None
                        mon_rec.last_dispatched_at = None
                        mon_rec.last_error = safe_err
                        db.commit()
                        record_audit_event_sync(
                            db=db,
                            action="MONITORING_DISPATCH_FAILED",
                            entity_type="MONITORING",
                            organization_id=organization_id,
                            entity_id=str(mon_id),
                            metadata={
                                "website_id": str(website_id),
                                "domain": domain,
                                "error_type": type(redis_err).__name__,
                            },
                        )
                except Exception as rev_err:
                    logger.error(f"Failed to revert claim for website_id={website_id}: {sanitize_monitoring_error(str(rev_err))}")
                    try:
                        db.rollback()
                    except Exception:
                        pass

        _record_monitoring_heartbeat(
            "dispatcher",
            {
                "last_run_at": now.isoformat(),
                "due_found": len(results),
                "claimed_count": len(claimed_items),
                "dispatched_count": enqueued_count,
                "dispatch_errors": dispatch_errors,
                "queue": "celery",
            },
        )
        logger.info(f"MONITORING_DISPATCHER_COMPLETED: Dispatched {enqueued_count} tasks.")
        return {"scheduled_count": enqueued_count, "claimed_items": claimed_items, "dispatch_errors": dispatch_errors}
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.check_ssl_expiries_task")
def check_ssl_expiries_task():
    """Periodic Celery Beat task: checks nearing SSL expirations and dispatches deduplicated async email alerts."""
    db = get_sync_db()
    try:
        from app.services.email_dispatch_service import (
            EmailDispatchService,
            compute_ssl_bucket,
            compute_ssl_expiry_event_key,
        )
        from app.models.user import User, OrganizationMember
        from sqlalchemy import desc

        now = get_current_time()
        sites_stmt = select(Website).where(Website.status == "active").limit(500)
        active_sites = db.execute(sites_stmt).scalars().all()
        alerted_count = 0

        for site in active_sites:
            scan_stmt = (
                select(Scan)
                .where(Scan.website_id == site.id, Scan.status == "completed")
                .order_by(desc(Scan.completed_at))
                .limit(1)
            )
            latest_scan = db.execute(scan_stmt).scalar_one_or_none()
            if not latest_scan or not latest_scan.scan_metadata:
                continue

            ssl_data = latest_scan.scan_metadata.get("ssl", {})
            days_remaining = ssl_data.get("days_remaining")

            if days_remaining is not None and days_remaining <= 14:
                days_clamped = max(0, int(days_remaining))
                bucket = compute_ssl_bucket(days_clamped)
                shared_event_key = compute_ssl_expiry_event_key(
                    website_id=site.id,
                    days_remaining=days_clamped,
                    bucket=bucket,
                    reference_time=now,
                )
                owner_stmt = (
                    select(User.id, User.email, User.is_active, User.notification_preferences)
                    .join(OrganizationMember, OrganizationMember.user_id == User.id)
                    .where(
                        OrganizationMember.organization_id == site.organization_id,
                        OrganizationMember.role.in_(["owner", "admin"]),
                    )
                )
                for row in db.execute(owner_stmt).all():
                    user_id, email, is_active, prefs = row[0], row[1], row[2], row[3] or {}
                    if is_active and email:
                        res = EmailDispatchService.dispatch_email(
                            db,
                            recipient_email=email,
                            subject=f"SSL Certificate Expiry Warning for {site.domain}",
                            text_content=f"SSL certificate for {site.domain} expires in {days_clamped} days.",
                            category="monitoring",
                            scope="monitoring",
                            event_key=shared_event_key,
                            template_id="ssl_expiry",
                            template_context={"domain": site.domain, "days_remaining": days_clamped},
                            organization_id=site.organization_id,
                            user_id=user_id,
                            user_preferences=prefs,
                            alert_type="ssl_expiry",
                            commit=True,
                        )
                        if res.enqueued and not res.reused_existing:
                            alerted_count += 1

        logger.info(
            "email_metric=weekly_ssl_audit websites=%s newly_dispatched=%s",
            len(active_sites),
            alerted_count,
        )
        return {"status": "completed", "websites_audited": len(active_sites), "alerts_dispatched": alerted_count}
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.reconcile_active_subscriptions_task")
def reconcile_active_subscriptions_task():
    """
    Periodic Celery Beat task: Reconciles active subscriptions against Razorpay, Dodo Payments, and Stripe gateways.
    Detects silent cancellations, holds, expirations, or recoveries missed due to network drops.
    Never fabricates payment transactions or exposes gateway credentials.
    """
    db = get_sync_db()
    try:
        stmt = select(Subscription).where(
            Subscription.status.in_(["active", "trialing", "past_due", "on_hold", "paused"]),
            Subscription.plan != "free",
        )
        active_subs = db.execute(stmt).scalars().all()
        reconciled_count = 0
        failed_count = 0

        for sub in active_subs:
            try:
                if sub.provider == "razorpay" and sub.razorpay_subscription_id:
                    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET and not settings.RAZORPAY_KEY_ID.startswith("rzp_test_placeholder"):
                        import razorpay
                        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
                        remote = client.subscription.fetch(sub.razorpay_subscription_id)
                        remote_status = remote.get("status")
                        if remote_status == "halted" and sub.status != "past_due":
                            sub.status = "past_due"
                            pause_organization_monitoring_for_lapse_sync(db, sub.organization_id, new_plan="free")
                            db.commit()
                            reconciled_count += 1
                        elif remote_status in ("cancelled", "completed") and sub.status != "canceled":
                            sub.status = "canceled"
                            sub.plan = "free"
                            pause_organization_monitoring_for_lapse_sync(db, sub.organization_id, new_plan="free")
                            db.commit()
                            reconciled_count += 1

                elif sub.provider == "dodo" and sub.provider_subscription_id:
                    if settings.ENABLE_DODO and settings.DODO_API_KEY:
                        from app.core.pricing import resolve_plan_from_dodo_product_id, resolve_trusted_pricing
                        from app.services.payment_providers import get_dodo_provider
                        from app.services.dodo_webhook_service import _sync_monitoring_restore_if_eligible

                        dodo = get_dodo_provider()
                        remote = dodo.retrieve_subscription(sub.provider_subscription_id)
                        if remote.get("subscription_id") != sub.provider_subscription_id:
                            logger.warning(f"Dodo reconciliation skipped due to subscription ID mismatch for sub {sub.id}.")
                            continue
                        if sub.provider_customer_id and remote.get("customer_id") and remote.get("customer_id") != sub.provider_customer_id:
                            logger.warning(f"Dodo reconciliation skipped due to customer mismatch for sub {sub.id}.")
                            continue

                        remote_status = str(remote.get("status") or "").lower()
                        changed = False
                        cancel_flag = bool(remote.get("cancel_at_next_billing_date", False))
                        if sub.cancel_at_period_end != cancel_flag and remote_status in ("active", "paused", "on_hold", "past_due"):
                            sub.cancel_at_period_end = cancel_flag
                            changed = True
                        if remote.get("previous_billing_date"):
                            sub.current_period_start = remote["previous_billing_date"]
                            changed = True
                        if remote.get("next_billing_date"):
                            sub.current_period_end = remote["next_billing_date"]
                            changed = True

                        remote_product_id = remote.get("product_id")
                        mapped_remote_product = (
                            resolve_plan_from_dodo_product_id(str(remote_product_id))
                            if remote_product_id
                            else None
                        )

                        if remote_status == "paused":
                            if sub.status != "paused":
                                sub.status = "paused"
                                pause_organization_monitoring_for_lapse_sync(db, sub.organization_id, new_plan="free")
                                changed = True
                        elif remote_status in ("on_hold", "past_due"):
                            target_status = "on_hold" if remote_status == "on_hold" else "past_due"
                            if sub.status != target_status:
                                sub.status = target_status
                                pause_organization_monitoring_for_lapse_sync(db, sub.organization_id, new_plan="free")
                                changed = True
                        elif remote_status in ("cancelled", "expired", "failed"):
                            target_status = "expired" if remote_status == "expired" else ("incomplete_expired" if remote_status == "failed" else "canceled")
                            if sub.status != target_status or sub.plan != "free":
                                sub.status = target_status
                                sub.plan = "free"
                                sub.cancel_at_period_end = False
                                pause_organization_monitoring_for_lapse_sync(db, sub.organization_id, new_plan="free")
                                changed = True
                        elif remote_status == "active":
                            if mapped_remote_product:
                                remote_plan, remote_interval = mapped_remote_product
                                if sub.plan != remote_plan or sub.billing_interval != remote_interval:
                                    sub.plan = remote_plan
                                    sub.billing_interval = remote_interval
                                    sub.amount_cents = resolve_trusted_pricing(remote_plan, remote_interval, "usd").amount_subunits
                                    _sync_monitoring_restore_if_eligible(
                                        db,
                                        sub.organization_id,
                                        sub.plan,
                                        datetime.now(timezone.utc),
                                    )
                                    changed = True
                            if sub.status in ("past_due", "on_hold", "paused") and sub.plan != "free":
                                sub.status = "active"
                                _sync_monitoring_restore_if_eligible(
                                    db,
                                    sub.organization_id,
                                    sub.plan,
                                    datetime.now(timezone.utc),
                                )
                                changed = True

                        if changed:
                            db.commit()
                            reconciled_count += 1

                elif sub.provider == "stripe" and sub.stripe_subscription_id:
                    if settings.STRIPE_SECRET_KEY and not settings.STRIPE_SECRET_KEY.startswith("sk_test_placeholder"):
                        import stripe
                        remote = stripe.Subscription.retrieve(sub.stripe_subscription_id)
                        remote_status = remote.get("status")
                        if remote_status in ("canceled", "unpaid") and sub.plan != "free":
                            sub.status = "canceled"
                            sub.plan = "free"
                            pause_organization_monitoring_for_lapse_sync(db, sub.organization_id, new_plan="free")
                            db.commit()
                            reconciled_count += 1
            except Exception as e:
                failed_count += 1
                try:
                    db.rollback()
                except Exception:
                    pass
                logger.warning(f"Subscription reconciliation error for sub {sub.id}: {type(e).__name__}")

        logger.info(
            f"Reconciliation completed across {len(active_subs)} subscriptions ({reconciled_count} updated, {failed_count} failed)."
        )
        return {"total_checked": len(active_subs), "reconciled_count": reconciled_count, "failed_count": failed_count}
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.recover_stale_scans_task")
def recover_stale_scans_task(
    stale_threshold_minutes: int = 15,
    simulated_now: Optional[datetime] = None,
    stale_queued_minutes: Optional[int] = None,
):
    """
    Periodic Celery Beat watchdog task:
    1. Distinguishes queued/pending timeouts from running scan timeouts.
    2. Recovers stuck scans ('pending', 'queued', 'running'), handles missing timestamps, refunds quota once.
    3. Recovers orphaned/broken Monitoring states (missing execution ID, missing timestamps, stale dispatch/run,
       or execution_id pointing to an already-finished/cancelled Scan) without fencing live active scans.
    4. Safe and idempotent on repeated execution.
    """
    db = get_sync_db()
    try:
        now = get_current_time(simulated_now)
        running_cutoff = now - timedelta(minutes=stale_threshold_minutes)
        effective_queued_minutes = (
            stale_queued_minutes
            if stale_queued_minutes is not None
            else (10 if stale_threshold_minutes == 15 else stale_threshold_minutes)
        )
        queued_cutoff = now - timedelta(minutes=effective_queued_minutes)

        stmt = select(Scan).where(
            Scan.status.in_(["pending", "queued", "running"]),
            or_(
                and_(
                    Scan.status == "running",
                    or_(
                        Scan.started_at <= running_cutoff,
                        and_(Scan.started_at == None, Scan.created_at <= running_cutoff),
                        and_(Scan.started_at == None, Scan.created_at == None),
                    ),
                ),
                and_(
                    Scan.status.in_(["pending", "queued"]),
                    or_(
                        Scan.created_at <= queued_cutoff,
                        and_(Scan.created_at == None, or_(Scan.updated_at <= queued_cutoff, Scan.updated_at == None)),
                    ),
                ),
            ),
        )
        stale_scans = db.execute(stmt).scalars().all()
        recovered_count = 0

        for scan in stale_scans:
            try:
                with db.begin_nested():
                    recovery_reason = "stale_running_timeout" if scan.status == "running" else "stale_queued_timeout"
                    threshold_used = stale_threshold_minutes if scan.status == "running" else effective_queued_minutes
                    logger.warning(
                        f"Watchdog recovering stale scan {scan.id} (website_id={scan.website_id}, status={scan.status}, "
                        f"reason={recovery_reason}, created_at={scan.created_at}, started_at={scan.started_at})"
                    )
                    scan.status = "failed"
                    scan.error_message = (
                        f"Scan timed out after {threshold_used} minutes in {recovery_reason} "
                        f"(recovered by watchdog)."
                    )
                    scan.completed_at = now
                    if scan.organization_id:
                        try:
                            refund_scan_quota_sync(db, scan.organization_id, scan=scan)
                        except Exception as q_err:
                            logger.warning(f"Watchdog quota refund error for scan {scan.id}: {q_err}")

                    record_audit_event_sync(
                        db=db,
                        action="SCAN_TIMEOUT_RECOVERED",
                        entity_type="SCAN",
                        organization_id=scan.organization_id,
                        entity_id=str(scan.id),
                        metadata={
                            "domain": scan.domain,
                            "recovered_by": "watchdog",
                            "reason": recovery_reason,
                            "stale_minutes": threshold_used,
                        },
                    )

                    if scan.website_id:
                        mon = db.execute(
                            select(Monitoring).where(Monitoring.website_id == scan.website_id)
                        ).scalar_one_or_none()
                        website = db.execute(
                            select(Website).where(Website.id == scan.website_id)
                        ).scalar_one_or_none()
                        if mon and (
                            mon.current_execution_id == scan.id
                            or (mon.current_execution_id is None and mon.execution_state in ("queued", "running"))
                        ):
                            record_monitoring_failure_sync(
                                db,
                                mon,
                                website,
                                scan.error_message,
                                now,
                                force_failed_state=True,
                            )

                    recovered_count += 1
            except Exception as scan_err:
                logger.error(f"Watchdog failed recovering scan {scan.id}: {sanitize_monitoring_error(str(scan_err))}")

        handled_website_ids = {scan.website_id for scan in stale_scans if scan.website_id}

        # 2. Recover orphaned/broken Monitoring records stuck in 'queued' or 'running'
        candidate_mon_stmt = select(Monitoring).where(
            Monitoring.enabled == True,
            Monitoring.execution_state.in_(["queued", "running"]),
        )
        if handled_website_ids:
            candidate_mon_stmt = candidate_mon_stmt.where(Monitoring.website_id.not_in(handled_website_ids))

        candidate_mons = db.execute(candidate_mon_stmt).scalars().all()
        for mon in candidate_mons:
            try:
                reason: Optional[str] = None
                live_scan = None
                if mon.current_execution_id:
                    linked_scan = db.execute(
                        select(Scan).where(Scan.id == mon.current_execution_id)
                    ).scalar_one_or_none()
                    if linked_scan and linked_scan.status in ("pending", "queued", "running"):
                        live_scan = linked_scan
                    elif linked_scan and linked_scan.status in ("completed", "failed", "canceled", "cancelled"):
                        reason = f"orphan_terminal_scan:{linked_scan.status}"

                if live_scan is not None:
                    # Do NOT recover Monitoring while an active non-stale Scan is still executing
                    continue

                if reason is None:
                    if mon.current_execution_id is None:
                        reason = f"missing_execution_id_in_{mon.execution_state}"
                    elif mon.execution_state == "queued":
                        dispatched_at = mon.last_dispatched_at
                        if dispatched_at is None:
                            reason = "missing_dispatch_timestamp"
                        else:
                            if dispatched_at.tzinfo is None:
                                dispatched_at = dispatched_at.replace(tzinfo=timezone.utc)
                            if dispatched_at <= queued_cutoff:
                                reason = "stale_queued_dispatch"
                    elif mon.execution_state == "running":
                        started_at = mon.last_scan_started_at
                        dispatched_at = mon.last_dispatched_at
                        if started_at is None and dispatched_at is None:
                            reason = "missing_execution_timestamps"
                        else:
                            ref_ts = started_at or dispatched_at
                            if ref_ts.tzinfo is None:
                                ref_ts = ref_ts.replace(tzinfo=timezone.utc)
                            if ref_ts <= running_cutoff:
                                reason = "stale_running_timeout"

                if reason is None:
                    continue

                with db.begin_nested():
                    logger.warning(
                        f"Watchdog recovering orphaned monitoring record {mon.id} for website {mon.website_id} "
                        f"(execution_state: {mon.execution_state}, reason: {reason}, dispatched_at: {mon.last_dispatched_at})."
                    )
                    website = db.execute(
                        select(Website).where(Website.id == mon.website_id)
                    ).scalar_one_or_none()
                    diag_msg = (
                        f"Monitoring execution timed out or orphaned in {mon.execution_state} state "
                        f"(reason={reason}, recovered by watchdog)."
                    )
                    record_monitoring_failure_sync(
                        db,
                        mon,
                        website,
                        diag_msg,
                        now,
                        force_failed_state=True,
                    )
                    if website:
                        record_audit_event_sync(
                            db=db,
                            action="MONITORING_EXECUTION_RECOVERED",
                            entity_type="MONITORING",
                            organization_id=website.organization_id,
                            entity_id=str(mon.id),
                            metadata={
                                "website_id": str(mon.website_id),
                                "domain": website.domain,
                                "reason": reason,
                                "retry_count": mon.retry_count,
                            },
                        )
                    recovered_count += 1
            except Exception as mon_rec_err:
                logger.error(f"Watchdog failed recovering monitoring record {mon.id}: {sanitize_monitoring_error(str(mon_rec_err))}")

        db.commit()
        _record_monitoring_heartbeat(
            "watchdog",
            {
                "last_run_at": now.isoformat(),
                "recovered_count": recovered_count,
            },
        )
        logger.info(f"Stale scan recovery watchdog completed: {recovered_count} total recoveries.")
        return {"recovered_count": recovered_count}
    finally:
        db.close()


@celery_app.task(name="app.tasks.worker.promote_due_held_partner_commissions_task")
def promote_due_held_partner_commissions_task(batch_limit: int = 500, max_batches: int = 20):
    """
    Periodic Celery Beat task: Promotes held Agency Partner commission ledger entries whose
    configured UTC hold window has elapsed (and are not flagged for admin review) to 'eligible'.
    Fails closed when PARTNER_COMMISSION_HOLD_DAYS is unset or invalid.
    """
    from app.services.partner_commission_service import promote_due_held_commissions_sync

    db = get_sync_db()
    total_promoted = 0
    total_skipped = 0
    batches_run = 0
    last_reason = "completed"
    bounded_limit = max(1, min(2000, int(batch_limit)))
    bounded_batches = max(1, min(100, int(max_batches)))
    try:
        for _ in range(bounded_batches):
            batches_run += 1
            res = promote_due_held_commissions_sync(db, limit=bounded_limit, commit=True)
            total_promoted += int(res.get("promoted_count", 0))
            total_skipped += int(res.get("skipped_count", 0))
            last_reason = str(res.get("reason") or "completed")
            if last_reason != "completed" or int(res.get("promoted_count", 0)) < bounded_limit:
                break
        logger.info(
            "Partner commission hold promotion completed: promoted=%d skipped=%d batches=%d reason=%s",
            total_promoted,
            total_skipped,
            batches_run,
            last_reason,
        )
        return {
            "promoted_count": total_promoted,
            "skipped_count": total_skipped,
            "batches": batches_run,
            "reason": last_reason,
        }
    except Exception as exc:
        try:
            db.rollback()
        except Exception:
            pass
        logger.error("Partner commission hold promotion task failed cleanly: %s", sanitize_monitoring_error(str(exc)))
        raise
    finally:
        db.close()


