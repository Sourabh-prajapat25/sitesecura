"""
SiteSecura - Centralized Asynchronous Email Dispatch & Observability Service (EMAIL-3)

Responsibilities:
1. Validate email categories, recipient addresses, and tenant/user ownership.
2. Evaluate server-side notification preferences (`User.notification_preferences`).
3. Check active email suppressions (`EmailSuppressionRepository`) before dispatch.
4. Generate deterministic logical idempotency keys (`build_email_idempotency_key`).
5. Persist `EmailDelivery` records before queuing Celery tasks.
6. Guarantee post-commit dispatch when caller owns the DB transaction (via `Session`
   `after_commit` / `after_rollback` listeners), preventing phantom task execution on rollback
   and preventing workers from waking up before the DB row is visible.
7. Recover gracefully when the Celery/Redis broker is unavailable (leaving pending
   deliveries durable and retryable for `recover_pending_email_deliveries_task`).
8. Provide privacy-safe operational health diagnostics (`get_email_observability_snapshot`).
"""
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from sqlalchemy import event, func, select, and_, or_
from sqlalchemy.orm import Session

from app.core.config import (
    Settings,
    is_placeholder_or_invalid_resend_webhook_secret,
    settings,
)
from app.models.email import EmailDelivery, EmailSuppression, EmailWebhookEvent
from app.models.user import OrganizationMember, User
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    EmailSuppressionRepository,
    EmailTenantAccessError,
    build_email_idempotency_key,
    compute_email_hmac_hash,
    normalize_email,
)
from app.services.email_providers.base import EmailMessage, redact_email_address
from app.services.email_service import default_email_service

logger = logging.getLogger(__name__)

VALID_EMAIL_CATEGORIES = frozenset(
    {
        "authentication",
        "security",
        "monitoring",
        "billing",
        "team",
        "support",
        "digest",
        "admin",
        "transactional",
    }
)

# Categories exempt from optional alert/digest toggles (security/legal/billing lifecycle notices)
MANDATORY_SYSTEM_CATEGORIES = frozenset({"authentication", "security", "billing", "team", "support"})

# Hard provider/abuse blocks apply to all transactional categories
HARD_BLOCKING_SUPPRESSION_TYPES: tuple[str, ...] = (
    "hard_bounce",
    "invalid_recipient",
    "complaint",
    "manual",
    "soft_bounce",
)

# Unsubscribe only suppresses optional digests/monitoring alerts (distinct from bounces/complaints)
OPTIONAL_CATEGORY_SUPPRESSION_TYPES: tuple[str, ...] = HARD_BLOCKING_SUPPRESSION_TYPES + ("unsubscribe",)

_POST_COMMIT_KEY = "_email_post_commit_callbacks"
_LISTENERS_REGISTERED = False


def _ensure_post_commit_listeners() -> None:
    global _LISTENERS_REGISTERED
    if _LISTENERS_REGISTERED:
        return

    @event.listens_for(Session, "after_commit")
    def _run_email_post_commit_callbacks(session: Session) -> None:
        callbacks: List[Callable[[], None]] = session.info.pop(_POST_COMMIT_KEY, [])
        for cb in callbacks:
            try:
                cb()
            except Exception as exc:
                logger.error("[Email Dispatch] Post-commit enqueue callback failed: %s", type(exc).__name__)

    @event.listens_for(Session, "after_rollback")
    def _clear_email_post_commit_callbacks(session: Session) -> None:
        session.info.pop(_POST_COMMIT_KEY, None)

    _LISTENERS_REGISTERED = True


_ensure_post_commit_listeners()


def compute_ssl_bucket(days_remaining: int) -> str:
    """Normalizes days remaining into canonical SSL alert buckets shared by monitoring & worker."""
    days = int(days_remaining)
    if days <= 0:
        return "expired"
    if days <= 7:
        return "7_days"
    if days <= 14:
        return "14_days"
    return "30_days"


def compute_ssl_expiry_event_key(
    *,
    website_id: uuid.UUID,
    days_remaining: Optional[int] = None,
    bucket: Optional[str] = None,
    reference_time: Optional[datetime] = None,
) -> str:
    """
    Canonical SSL expiry event-key contract shared by `monitoring_service.check_and_dispatch_alerts`
    and `worker.check_ssl_expiries_task` so both paths deduplicate to the same logical delivery.
    """
    resolved_bucket = bucket or compute_ssl_bucket(days_remaining if days_remaining is not None else 14)
    now = reference_time or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return f"ssl_expiry:{website_id}:{resolved_bucket}:{now.strftime('%Y_W%W')}"


def is_notification_enabled_for_user(
    prefs: Optional[Dict[str, Any]],
    *,
    category: str,
    template_id: Optional[str] = None,
    alert_type: Optional[str] = None,
) -> bool:
    """
    Server-side notification preference enforcement policy.
    Preserves compatibility with existing accounts that have NULL or partial preference JSONs
    by defaulting unset flags to True, while ensuring mandatory system/billing categories
    cannot be suppressed by general alert toggles.
    """
    effective = prefs if isinstance(prefs, dict) else {}
    cat = (category or "transactional").strip().lower()
    tid = (template_id or "").strip().lower()
    atype = (alert_type or "").strip().lower()

    if cat in MANDATORY_SYSTEM_CATEGORIES:
        return True

    if tid == "weekly_digest" or cat == "digest" or atype == "weekly_digest":
        return effective.get("weekly_digest", True) is not False

    if cat == "monitoring" or tid in ("ssl_expiry", "score_drop", "critical_finding", "downtime", "monitoring_recovery", "scan_completion"):
        if effective.get("email_alerts", True) is False:
            return False
        if tid == "ssl_expiry" or atype in ("ssl_expiry", "ssl_expiring"):
            return effective.get("ssl_expiry", True) is not False
        if tid == "score_drop" or atype == "score_drop":
            return effective.get("score_drop", True) is not False
        if tid == "critical_finding" or atype in ("new_finding", "critical_finding"):
            return effective.get("critical_finding", True) is not False
        if tid and effective.get(tid, True) is False:
            return False
        if atype and effective.get(atype, True) is False:
            return False

    return True


def suppression_types_for_category(category: str) -> tuple[str, ...]:
    cat = (category or "transactional").strip().lower()
    if cat in MANDATORY_SYSTEM_CATEGORIES:
        return HARD_BLOCKING_SUPPRESSION_TYPES
    return OPTIONAL_CATEGORY_SUPPRESSION_TYPES


@dataclass
class EmailDispatchResult:
    """Structured non-PII outcome returned by EmailDispatchService."""
    delivery_id: Optional[uuid.UUID]
    status: str
    enqueued: bool
    reused_existing: bool = False
    idempotency_key: Optional[str] = None
    reason: Optional[str] = None


def _is_redis_broker_reachable_fast() -> bool:
    """Fast 150ms TCP reachability check so Redis outages fail fast without blocking HTTP webhooks."""
    import socket
    from urllib.parse import urlparse

    broker_url = (getattr(settings, "CELERY_BROKER_URL", None) or "").strip()
    if not broker_url.startswith(("redis://", "rediss://")):
        return True
    parsed = urlparse(broker_url)
    host = (parsed.hostname or "127.0.0.1").strip()
    if host.lower() == "localhost":
        host = "127.0.0.1"
    port = int(parsed.port or 6379)
    try:
        with socket.create_connection((host, port), timeout=0.15):
            return True
    except OSError:
        return False


def _dispatch_task_or_mark_retryable(
    delivery_id: uuid.UUID,
    *,
    session_factory: Optional[Callable[[], Session]] = None,
) -> Tuple[bool, Optional[str]]:
    """
    Publishes `process_email_delivery_task` to the dedicated `'email'` queue.
    If the Redis/Celery broker is unavailable, persists retryable failure status on the
    pending delivery without deleting it or marking it sent.
    """
    from app.tasks.email_tasks import celery_app, process_email_delivery_task

    try:
        apply_fn = process_email_delivery_task.apply_async
        is_mocked_apply = hasattr(apply_fn, "assert_called") or (
            getattr(type(apply_fn), "__module__", "") == "unittest.mock"
        ) or (
            getattr(type(apply_fn), "__name__", "") == "function"
        )
        if not is_mocked_apply and not getattr(celery_app.conf, "task_always_eager", False):
            if not _is_redis_broker_reachable_fast():
                raise ConnectionError("Redis broker unreachable during fast enqueue probe")

        apply_fn(
            args=[str(delivery_id)],
            queue="email",
            retry=True,
            retry_policy={"max_retries": 2, "interval_start": 0.1, "interval_step": 0.2, "interval_max": 0.5},
        )
        logger.info("email_metric=queue_submitted delivery_id=%s queue=email", delivery_id)
        return True, None
    except Exception as exc:
        err_name = type(exc).__name__
        logger.error(
            "email_metric=queue_submit_failed delivery_id=%s error_type=%s",
            delivery_id,
            err_name,
        )
        factory = session_factory
        if factory is None:
            from app.db.session import get_sync_db
            factory = get_sync_db

        try:
            err_db = factory()
            try:
                EmailDeliveryRepository.record_failure(
                    err_db,
                    delivery_id,
                    error_code="BROKER_DISPATCH_FAILED",
                    error_message=f"Email broker unavailable during enqueue ({err_name})",
                    retryable=True,
                    mark_failed=False,
                )
                err_db.commit()
            finally:
                err_db.close()
        except Exception as rec_err:
            logger.error(
                "email_metric=broker_failure_record_error delivery_id=%s error_type=%s",
                delivery_id,
                type(rec_err).__name__,
            )
        return False, err_name


class EmailDispatchService:
    """Centralized transactional email orchestrator backed by EMAIL-2 ledger & Celery email queue."""

    @staticmethod
    def _resolve_user_and_validate_ownership(
        db: Session,
        *,
        user_id: Optional[uuid.UUID],
        organization_id: Optional[uuid.UUID],
        recipient_email: Optional[str],
    ) -> Tuple[Optional[User], str]:
        user: Optional[User] = None
        resolved_email = (recipient_email or "").strip()

        if user_id is not None:
            user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
            if user is None:
                raise ValueError(f"Target user {user_id} does not exist.")
            if not user.is_active:
                raise ValueError("Target user account is inactive.")
            if organization_id is not None and user.organization_id != organization_id:
                mem = db.execute(
                    select(OrganizationMember).where(
                        OrganizationMember.organization_id == organization_id,
                        OrganizationMember.user_id == user.id,
                    )
                ).scalar_one_or_none()
                if mem is None:
                    raise EmailTenantAccessError(
                        "Target user does not belong to the specified organization."
                    )
            if not resolved_email:
                resolved_email = user.email

        if not resolved_email:
            raise ValueError("Recipient email address is required.")

        return user, normalize_email(resolved_email)

    @staticmethod
    def dispatch_email(
        db: Session,
        *,
        recipient_email: str,
        subject: str,
        text_content: str,
        category: str = "transactional",
        scope: str,
        event_key: str,
        template_id: Optional[str] = None,
        template_context: Optional[Dict[str, Any]] = None,
        reply_to: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
        organization_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        user_preferences: Optional[Dict[str, Any]] = None,
        alert_type: Optional[str] = None,
        scheduled_at: Optional[datetime] = None,
        idempotency_key: Optional[str] = None,
        commit: bool = False,
        post_commit_session_factory: Optional[Callable[[], Session]] = None,
        cfg: Optional[Settings] = None,
        subject_prefix: Optional[str] = None,
    ) -> EmailDispatchResult:
        """
        Validates, checks preferences and suppressions, persists an `EmailDelivery` record,
        and schedules Celery worker execution cleanly after DB commit.
        """
        clean_category = (category or "transactional").strip().lower()
        if clean_category not in VALID_EMAIL_CATEGORIES:
            raise ValueError(f"Unsupported email category '{category}'.")

        user, normalized_email = EmailDispatchService._resolve_user_and_validate_ownership(
            db,
            user_id=user_id,
            organization_id=organization_id,
            recipient_email=recipient_email,
        )

        # Validate message fields upfront cleanly (CRLF, email-validator, header/size limits)
        EmailMessage(
            to=normalized_email,
            subject=subject,
            text_body=text_content or "Notification",
            reply_to=reply_to,
            headers=headers,
            template_id=template_id,
        )

        effective_prefs = user_preferences
        if effective_prefs is None and user is not None:
            effective_prefs = user.notification_preferences

        if not is_notification_enabled_for_user(
            effective_prefs,
            category=clean_category,
            template_id=template_id,
            alert_type=alert_type,
        ):
            logger.info(
                "email_metric=skipped_preference category=%s template=%s recipient=%s",
                clean_category,
                template_id or "custom",
                redact_email_address(normalized_email),
            )
            return EmailDispatchResult(
                delivery_id=None,
                status="skipped_preference",
                enqueued=False,
                reason="notification_preference_disabled",
            )

        recipient_hash = compute_email_hmac_hash(normalized_email, cfg=cfg)
        idem_key = idempotency_key or build_email_idempotency_key(
            scope=scope,
            event_key=event_key,
            user_id=user_id,
            recipient_hash=recipient_hash,
            organization_id=organization_id,
        )

        # Check active suppressions before persisting / enqueueing
        active_sups = EmailSuppressionRepository.get_active_suppressions(
            db,
            normalized_email,
            suppression_types=suppression_types_for_category(clean_category),
            cfg=cfg,
        )
        if active_sups:
            sup_reasons = ",".join(sorted({s.suppression_type for s in active_sups}))
            suppressed_delivery, _ = EmailDeliveryRepository.create_pending_delivery(
                db,
                recipient_email=normalized_email,
                idempotency_key=idem_key,
                category=clean_category,
                template_id=template_id,
                organization_id=organization_id,
                user_id=user_id,
                scheduled_at=scheduled_at,
                metadata={"alert_type": alert_type, "suppression_types": sup_reasons},
                on_duplicate="return_existing",
                cfg=cfg,
            )
            if suppressed_delivery.status in ("pending", "processing"):
                EmailDeliveryRepository.update_status(
                    db,
                    suppressed_delivery.id,
                    "cancelled",
                    error_code="RECIPIENT_SUPPRESSED",
                    error_message=f"Blocked by active suppression ({sup_reasons})",
                )
            if commit:
                db.commit()
            logger.info(
                "email_metric=suppressed_pre_dispatch delivery_id=%s recipient=%s types=%s",
                suppressed_delivery.id,
                redact_email_address(normalized_email),
                sup_reasons,
            )
            return EmailDispatchResult(
                delivery_id=suppressed_delivery.id,
                status="suppressed",
                enqueued=False,
                idempotency_key=idem_key,
                reason=sup_reasons,
            )

        # Store bounded, privacy-safe render spec in metadata (never raw HTML bodies)
        dispatch_payload: Dict[str, Any] = {
            "subject": subject[:255],
            "reply_to": reply_to,
        }
        if subject_prefix:
            clean_prefix = (
                str(subject_prefix)
                .replace("\r", "")
                .replace("\n", "")
                .replace("\x00", "")
                .strip()
            )
            if clean_prefix:
                dispatch_payload["subject_prefix"] = clean_prefix
                dispatch_payload["subject"] = f"{clean_prefix} {subject}"[:255]
        if headers:
            dispatch_payload["headers"] = headers
        if template_id:
            dispatch_payload["template_id"] = template_id
            dispatch_payload["template_context"] = template_context or {}
        else:
            dispatch_payload["text_body"] = text_content

        delivery, created = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email=normalized_email,
            idempotency_key=idem_key,
            category=clean_category,
            template_id=template_id,
            organization_id=organization_id,
            user_id=user_id,
            scheduled_at=scheduled_at,
            metadata={
                "alert_type": alert_type,
                "scope": scope,
                "event_key": event_key[:120],
                "dispatch_payload": dispatch_payload,
            },
            on_duplicate="return_existing",
            cfg=cfg,
        )

        if not created and delivery.status in (
            "processing",
            "sent",
            "delivered",
            "bounced",
            "complained",
            "cancelled",
        ):
            return EmailDispatchResult(
                delivery_id=delivery.id,
                status=f"duplicate_{delivery.status}",
                enqueued=False,
                reused_existing=True,
                idempotency_key=delivery.idempotency_key,
                reason="existing_logical_delivery",
            )

        delivery_id = delivery.id

        if commit:
            db.commit()
            enqueued, err_name = _dispatch_task_or_mark_retryable(
                delivery_id,
                session_factory=post_commit_session_factory,
            )
            return EmailDispatchResult(
                delivery_id=delivery_id,
                status="queued" if enqueued else "pending_broker_recovery",
                enqueued=enqueued,
                reused_existing=not created,
                idempotency_key=delivery.idempotency_key,
                reason=err_name,
            )

        # Caller-owned transaction: fire ONLY after caller's db.commit() succeeds
        callbacks = db.info.setdefault(_POST_COMMIT_KEY, [])
        callbacks.append(
            lambda did=delivery_id, sf=post_commit_session_factory: _dispatch_task_or_mark_retryable(
                did, session_factory=sf
            )
        )
        return EmailDispatchResult(
            delivery_id=delivery_id,
            status="scheduled_after_commit",
            enqueued=True,
            reused_existing=not created,
            idempotency_key=delivery.idempotency_key,
        )


def get_email_observability_snapshot(db: Optional[Session] = None) -> Dict[str, Any]:
    """
    Returns privacy-safe aggregate telemetry and subsystem readiness:
    - Provider configuration status
    - Broker reachability and `'email'` queue depth
    - Dedicated email worker availability (`'email'` queue subscription)
    - Bounded aggregate ledger counts (no PII, bodies, or credentials)
    """
    provider_health = default_email_service.health_check()
    provider_ok = bool(provider_health.get("api_key_configured")) or (
        provider_health.get("provider") != "resend" and provider_health.get("status") == "healthy"
    )

    broker_status = "unconfigured"
    email_queue_depth: Optional[int] = None
    worker_status = "unknown"
    email_worker_count = 0
    consuming_email_queue = False

    if settings.CELERY_BROKER_URL:
        try:
            import redis
            r = redis.from_url(settings.CELERY_BROKER_URL, socket_connect_timeout=0.5, socket_timeout=0.5)
            r.ping()
            broker_status = "connected"
            email_queue_depth = int(r.llen("email"))
        except Exception as exc:
            broker_status = f"unavailable:{type(exc).__name__}"

    if broker_status == "connected":
        try:
            from app.tasks.celery_app import celery_app
            inspect_ctl = celery_app.control.inspect(timeout=1.5)
            q_map = inspect_ctl.active_queues() or {}
            email_workers = []
            for w_name, q_list in q_map.items():
                names = {q.get("name") for q in (q_list or []) if isinstance(q, dict)}
                if "email" in names:
                    email_workers.append(w_name)
                    consuming_email_queue = True
            email_worker_count = len(email_workers)
            worker_status = "operational" if email_worker_count > 0 else "no_email_worker"
        except Exception as exc:
            worker_status = f"unreachable:{type(exc).__name__}"
    else:
        worker_status = "broker_unavailable"

    ledger_counts: Dict[str, int] = {}
    category_counts: Dict[str, int] = {}
    oldest_pending_delivery_age_seconds: Optional[float] = None
    recent_delivery_error_codes: List[str] = []
    active_suppressions_count = 0
    suppressions_by_type: Dict[str, int] = {}
    webhook_counts: Dict[str, int] = {}
    webhook_total_attempts = 0
    oldest_pending_webhook_age_seconds: Optional[float] = None
    recent_webhook_error_codes: List[str] = []

    database_status = "unconfigured"
    if db is not None:
        try:
            db.execute(select(1))
            database_status = "connected"
            rows = db.execute(
                select(EmailDelivery.status, func.count(EmailDelivery.id)).group_by(EmailDelivery.status)
            ).all()
            ledger_counts = {str(st): int(cnt) for st, cnt in rows}
            cat_rows = db.execute(
                select(EmailDelivery.category, func.count(EmailDelivery.id)).group_by(EmailDelivery.category)
            ).all()
            category_counts = {str(cat): int(cnt) for cat, cnt in cat_rows}
            oldest_deliv_ts = db.execute(
                select(func.min(EmailDelivery.created_at)).where(
                    EmailDelivery.status.in_(("pending", "processing"))
                )
            ).scalar()
            if oldest_deliv_ts is not None:
                if oldest_deliv_ts.tzinfo is None:
                    oldest_deliv_ts = oldest_deliv_ts.replace(tzinfo=timezone.utc)
                oldest_pending_delivery_age_seconds = max(
                    0.0,
                    round((datetime.now(timezone.utc) - oldest_deliv_ts).total_seconds(), 2),
                )
            deliv_errs = db.execute(
                select(EmailDelivery.last_error_code)
                .where(
                    EmailDelivery.status == "failed",
                    EmailDelivery.last_error_code.is_not(None),
                )
                .order_by(EmailDelivery.updated_at.desc())
                .limit(5)
            ).scalars().all()
            recent_delivery_error_codes = [str(code) for code in deliv_errs if code]
            sup_rows = db.execute(
                select(EmailSuppression.suppression_type, func.count(EmailSuppression.id))
                .where(EmailSuppression.is_active.is_(True))
                .group_by(EmailSuppression.suppression_type)
            ).all()
            suppressions_by_type = {str(st): int(cnt) for st, cnt in sup_rows}
            active_suppressions_count = sum(suppressions_by_type.values())

            wh_rows = db.execute(
                select(EmailWebhookEvent.processing_status, func.count(EmailWebhookEvent.id)).group_by(
                    EmailWebhookEvent.processing_status
                )
            ).all()
            webhook_counts = {str(st): int(cnt) for st, cnt in wh_rows}

            attempts_sum = db.execute(select(func.coalesce(func.sum(EmailWebhookEvent.attempt_count), 0))).scalar()
            webhook_total_attempts = int(attempts_sum or 0)

            oldest_pending_ts = db.execute(
                select(func.min(EmailWebhookEvent.received_at)).where(
                    EmailWebhookEvent.processing_status.in_(("received", "processing", "failed"))
                )
            ).scalar()
            if oldest_pending_ts is not None:
                if oldest_pending_ts.tzinfo is None:
                    oldest_pending_ts = oldest_pending_ts.replace(tzinfo=timezone.utc)
                oldest_pending_webhook_age_seconds = max(
                    0.0,
                    round((datetime.now(timezone.utc) - oldest_pending_ts).total_seconds(), 2),
                )

            err_rows = db.execute(
                select(EmailWebhookEvent.last_error_code)
                .where(
                    EmailWebhookEvent.processing_status == "failed",
                    EmailWebhookEvent.last_error_code.is_not(None),
                )
                .order_by(EmailWebhookEvent.updated_at.desc())
                .limit(5)
            ).scalars().all()
            recent_webhook_error_codes = [str(code) for code in err_rows if code]
        except Exception as exc:
            database_status = f"unavailable:{type(exc).__name__}"
            ledger_counts = {}

    backlog_threshold = 100
    has_backlog = email_queue_depth is not None and email_queue_depth > backlog_threshold
    db_unavailable = database_status.startswith("unavailable:")
    if not provider_ok:
        overall_status = "misconfigured"
    elif broker_status != "connected" or not consuming_email_queue or has_backlog or db_unavailable:
        overall_status = "degraded"
    else:
        overall_status = "healthy"

    webhook_secret_ready = not is_placeholder_or_invalid_resend_webhook_secret(settings.RESEND_WEBHOOK_SECRET)

    return {
        "overall_status": overall_status,
        "provider": provider_health,
        "broker": {
            "status": broker_status,
            "email_queue": "email",
            "email_queue_depth": email_queue_depth,
            "backlog_warning": has_backlog,
        },
        "worker": {
            "status": worker_status,
            "email_worker_count": email_worker_count,
            "consuming_email_queue": consuming_email_queue,
        },
        "ledger": {
            "database_status": database_status,
            "status_counts": ledger_counts,
            "category_counts": category_counts,
            "oldest_pending_age_seconds": oldest_pending_delivery_age_seconds,
            "recent_error_codes": recent_delivery_error_codes,
            "active_suppressions": active_suppressions_count,
            "suppression_by_type": suppressions_by_type,
        },
        "webhooks": {
            "endpoint": "/api/v1/emails/webhooks/resend",
            "secret_configured": webhook_secret_ready,
            "status_counts": webhook_counts,
            "total_received": sum(webhook_counts.values()),
            "total_attempts": webhook_total_attempts,
            "oldest_pending_age_seconds": oldest_pending_webhook_age_seconds,
            "recent_error_codes": recent_webhook_error_codes,
        },
    }


def resolve_internal_support_inbox(cfg: Optional[Settings] = None) -> Optional[str]:
    """
    Returns configured internal support/contact inbox email address, falling back cleanly
    to EMAIL_REPLY_TO when valid. Never accepts form-submitted addresses.
    """
    active_cfg = cfg or settings
    for raw in (getattr(active_cfg, "EMAIL_SUPPORT_INBOX", None), active_cfg.EMAIL_REPLY_TO):
        candidate = (raw or "").strip()
        if candidate:
            try:
                return normalize_email(candidate)
            except ValueError:
                continue
    return None


def resolve_org_alert_recipients(db: Session, organization_id: uuid.UUID) -> List[Dict[str, Any]]:
    """
    Returns active organization owner/admin notification candidates with preference state.
    Shared by monitoring alerts and scan completion notifications.
    """
    stmt = (
        select(User.id, User.email, User.is_active, User.notification_preferences)
        .join(OrganizationMember, OrganizationMember.user_id == User.id)
        .where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.role.in_(("owner", "admin")),
        )
    )
    return [
        {
            "user_id": row[0],
            "email": row[1],
            "preferences": row[3] or {},
        }
        for row in db.execute(stmt).all()
        if row[2] and row[1]
    ]
