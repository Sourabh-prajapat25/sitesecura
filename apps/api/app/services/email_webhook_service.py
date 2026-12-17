"""
SiteSecura - Resend Webhook Verification, Ingestion, Status Mapping & Suppression Service (EMAIL-4)

Architectural Guarantees:
- Verifies Svix HMAC-SHA256 signatures against EXACT raw HTTP request bytes via `resend.Webhooks.verify`
  before any JSON parsing or database insertion.
- Never stores webhook secrets, Svix signature headers, authorization headers, or raw recipient lists.
- Persists `EmailWebhookEvent` durably (`db.commit()`) before queuing asynchronous processing on `email` queue.
- Processes events atomically under `(event_id, attempt_count)` lease fencing + SQLAlchemy transaction
  combining `EmailDelivery`, `EmailSuppression`, and `EmailWebhookEvent` updates cleanly.
- Enforces monotonic delivery transitions and conservative hard/soft/unclassified bounce suppression rules.
"""
import json
import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Mapping, Optional, Tuple

import resend
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.core.config import (
    Settings,
    is_placeholder_or_invalid_resend_webhook_secret,
    settings,
)
from app.models.email import EmailDelivery, EmailWebhookEvent
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    EmailSuppressionRepository,
    EmailWebhookEventRepository,
    sanitize_error_code,
    sanitize_error_message,
)
from app.schemas.email_webhook import (
    WebhookPayloadValidationError,
    classify_resend_bounce,
    parse_and_validate_resend_event,
    parse_resend_timestamp,
    redact_recipients_in_error,
)

logger = logging.getLogger(__name__)

_DEFAULT_WEBHOOK_LEASE_SECONDS = 180
_SOFT_BOUNCE_COOLDOWN_HOURS = 24
_MAX_DELAY_AUDIT_ENTRIES = 5


class WebhookConfigurationError(RuntimeError):
    """Raised when `RESEND_WEBHOOK_SECRET` is missing, placeholder, or invalid."""


class WebhookSignatureError(PermissionError):
    """Raised when Svix headers, raw UTF-8 payload, timestamp, or HMAC signature fail verification."""


class WebhookTransientProcessingError(RuntimeError):
    """Raised on retryable internal/database failures during asynchronous webhook processing."""


def _lookup_header_case_insensitive(headers: Mapping[str, str], target: str) -> str:
    lowered_target = target.lower()
    for k, v in headers.items():
        if str(k).lower() == lowered_target and v is not None:
            return str(v).strip()
    return ""


def verify_resend_webhook_signature(
    *,
    raw_body: bytes,
    headers: Mapping[str, str],
    cfg: Optional[Settings] = None,
) -> Tuple[str, Dict[str, Any]]:
    """
    Authenticates an inbound Resend Svix webhook request strictly against `raw_body` bytes.
    Returns `(svix_id, parsed_payload_dict)` on success.
    Never logs signing secrets or raw request payloads.
    """
    active_cfg = cfg or settings
    secret = active_cfg.RESEND_WEBHOOK_SECRET
    if is_placeholder_or_invalid_resend_webhook_secret(secret):
        logger.error("email_metric=webhook_secret_unconfigured_or_invalid")
        raise WebhookConfigurationError("Webhook verification secret is not validly configured.")

    if not raw_body:
        raise WebhookSignatureError("Webhook request body cannot be empty.")

    svix_id = _lookup_header_case_insensitive(headers, "svix-id")
    svix_timestamp = _lookup_header_case_insensitive(headers, "svix-timestamp")
    svix_signature = _lookup_header_case_insensitive(headers, "svix-signature")

    if not svix_id or not svix_timestamp or not svix_signature:
        raise WebhookSignatureError("Missing required Svix signature headers.")

    try:
        raw_body_str = raw_body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise WebhookSignatureError("Webhook body must be valid UTF-8.") from exc

    try:
        verified_payload = resend.Webhooks.verify(
            {
                "payload": raw_body_str,
                "headers": {
                    "id": svix_id,
                    "timestamp": svix_timestamp,
                    "signature": svix_signature,
                },
                "webhook_secret": str(secret).strip(),
            }
        )
    except json.JSONDecodeError as exc:
        raise WebhookPayloadValidationError("Verified webhook payload is not valid JSON.") from exc
    except ValueError as exc:
        # `resend.Webhooks.verify` raises ValueError on bad JSON after HMAC pass or bad sig/timestamp.
        msg = str(exc).lower()
        if "parse webhook payload" in msg:
            raise WebhookPayloadValidationError("Verified webhook payload is not valid JSON.") from exc
        raise WebhookSignatureError("Webhook signature verification failed.") from exc

    if not isinstance(verified_payload, dict):
        raise WebhookPayloadValidationError("Verified webhook payload must decode to a JSON object.")

    return svix_id, dict(verified_payload)


def _enqueue_webhook_processing(event_id: uuid.UUID) -> bool:
    from app.tasks.email_tasks import process_email_webhook_event_task

    try:
        process_email_webhook_event_task.apply_async(args=[str(event_id)], queue="email")
        logger.info("email_metric=webhook_queue_submitted event_id=%s queue=email", event_id)
        return True
    except Exception as exc:
        logger.error(
            "email_metric=webhook_queue_submit_failed event_id=%s error_type=%s",
            event_id,
            type(exc).__name__,
        )
        return False


def ingest_resend_webhook_event(
    db: Session,
    *,
    raw_body: bytes,
    headers: Mapping[str, str],
    enqueue_fn: Optional[Callable[[str], Any]] = None,
    cfg: Optional[Settings] = None,
) -> Dict[str, Any]:
    """
    End-to-end synchronous ingestion path called by `POST /api/v1/emails/webhooks/resend`:
    1. Verify Svix signature against exact raw bytes.
    2. Validate Resend payload schema.
    3. Persist minimized `EmailWebhookEvent` idempotently keyed on `(provider, provider_event_id)`.
    4. Durably commit BEFORE enqueueing Celery processing on the dedicated `email` queue.
    """
    svix_id, verified_payload = verify_resend_webhook_signature(
        raw_body=raw_body,
        headers=headers,
        cfg=cfg,
    )
    validated = parse_and_validate_resend_event(
        svix_id=svix_id,
        raw_payload=verified_payload,
    )

    event_row, created = EmailWebhookEventRepository.insert_event_idempotently(
        db,
        provider="resend",
        provider_event_id=validated.provider_event_id,
        event_type=validated.event_type,
        provider_message_id=validated.email_id,
        received_at=datetime.now(timezone.utc),
        payload=verified_payload,
    )
    db.commit()

    if not created:
        logger.info(
            "email_metric=webhook_duplicate event_id=%s type=%s status=%s",
            event_row.id,
            event_row.event_type,
            event_row.processing_status,
        )
        return {
            "status": "duplicate",
            "accepted": True,
            "duplicate": True,
            "event_id": str(event_row.id),
            "processing_status": event_row.processing_status,
        }

    if enqueue_fn is not None:
        try:
            enqueue_fn(str(event_row.id))
            enqueued = True
        except Exception as exc:
            logger.error(
                "email_metric=webhook_queue_submit_failed event_id=%s error_type=%s",
                event_row.id,
                type(exc).__name__,
            )
            enqueued = False
    else:
        enqueued = _enqueue_webhook_processing(event_row.id)

    return {
        "status": "accepted" if enqueued else "accepted_pending_recovery",
        "accepted": True,
        "duplicate": False,
        "event_id": str(event_row.id),
        "processing_status": event_row.processing_status,
        "enqueued": enqueued,
    }


def _record_delivery_delay_metadata(
    delivery: EmailDelivery,
    *,
    provider_event_id: str,
    event_time: datetime,
) -> None:
    meta = dict(delivery.metadata_json or {})
    delays = list(meta.get("delivery_delays") or [])
    delays.append(
        {
            "provider_event_id": provider_event_id[:100],
            "at": event_time.isoformat(),
        }
    )
    meta["delivery_delays"] = delays[-_MAX_DELAY_AUDIT_ENTRIES:]
    delivery.metadata_json = meta


def _apply_bounced_event(
    db: Session,
    *,
    delivery: EmailDelivery,
    event_row: EmailWebhookEvent,
    payload: Dict[str, Any],
    event_time: datetime,
    now: datetime,
    cfg: Optional[Settings] = None,
) -> Tuple[str, Optional[str]]:
    bounce_obj = payload.get("bounce") if isinstance(payload.get("bounce"), dict) else {}
    bounce_class, bounce_code = classify_resend_bounce(bounce_obj)

    raw_msg = (
        bounce_obj.get("message")
        or bounce_obj.get("diagnosticCode")
        or bounce_obj.get("subType")
        or payload.get("reason")
        or f"Provider bounce ({bounce_code})"
    )
    safe_msg = sanitize_error_message(redact_recipients_in_error(str(raw_msg)))
    err_code = sanitize_error_code(f"BOUNCE_{bounce_class.upper()}_{bounce_code}")

    EmailDeliveryRepository.update_status(
        db,
        delivery.id,
        "bounced",
        event_time=event_time,
        error_code=err_code,
        error_message=safe_msg,
        is_retryable_failure=False,
        provider_event_id=event_row.provider_event_id,
    )

    suppression_applied: Optional[str] = None
    if bounce_class == "hard":
        EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email=delivery.recipient_email,
            suppression_type="hard_bounce",
            source="resend_webhook",
            provider="resend",
            provider_event_id=event_row.provider_event_id,
            reason_code=bounce_code,
            expires_at=None,
            metadata={"delivery_id": str(delivery.id), "classification": "hard"},
            reactivate=True,
            cfg=cfg,
        )
        suppression_applied = "hard_bounce"
    elif bounce_class == "soft":
        EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email=delivery.recipient_email,
            suppression_type="soft_bounce",
            source="resend_webhook",
            provider="resend",
            provider_event_id=event_row.provider_event_id,
            reason_code=bounce_code,
            expires_at=now + timedelta(hours=_SOFT_BOUNCE_COOLDOWN_HOURS),
            metadata={
                "delivery_id": str(delivery.id),
                "classification": "soft",
                "cooldown_hours": _SOFT_BOUNCE_COOLDOWN_HOURS,
            },
            reactivate=True,
            cfg=cfg,
        )
        suppression_applied = "soft_bounce"
    # Note: bounce_class == "unknown" intentionally records delivery bounce without permanent hard suppression.

    return bounce_class, suppression_applied


def process_email_webhook_event(
    db: Session,
    event_id: uuid.UUID,
    *,
    lease_seconds: int = _DEFAULT_WEBHOOK_LEASE_SECONDS,
    max_attempts: int = 5,
    now: Optional[datetime] = None,
    cfg: Optional[Settings] = None,
) -> Dict[str, Any]:
    """
    Atomically claims and processes a persisted `EmailWebhookEvent`.
    Executes zero external network requests. All delivery, suppression, and event status
    mutations commit together in one fenced transaction.
    """
    check_now = now or datetime.now(timezone.utc)
    claimed = EmailWebhookEventRepository.claim_event_for_processing(
        db,
        event_id,
        lease_seconds=lease_seconds,
        max_attempts=max_attempts,
        now=check_now,
    )
    if claimed is None:
        existing = db.get(EmailWebhookEvent, event_id)
        if existing is None:
            return {"status": "not_found", "event_id": str(event_id)}
        if existing.processing_status in ("processed", "ignored"):
            return {
                "status": "already_completed",
                "event_id": str(event_id),
                "processing_status": existing.processing_status,
            }
        if existing.attempt_count >= max_attempts:
            return {
                "status": "max_attempts_exceeded",
                "event_id": str(event_id),
                "processing_status": existing.processing_status,
            }
        return {
            "status": "already_claimed",
            "event_id": str(event_id),
            "processing_status": existing.processing_status,
        }

    event_row, claimed_attempt = claimed
    # Commit short claim transaction so concurrent workers observe processing lease immediately
    db.commit()

    try:
        fresh_event = db.get(EmailWebhookEvent, event_id)
        if fresh_event is None:
            return {"status": "not_found", "event_id": str(event_id)}

        evt_type = (fresh_event.event_type or "").strip().lower()
        payload = dict(fresh_event.payload or {})

        # Parse validated event timestamp if present in minimized payload
        evt_ts = check_now
        if payload.get("created_at"):
            try:
                parsed_ts = parse_resend_timestamp(str(payload["created_at"]))
                if parsed_ts is not None:
                    evt_ts = parsed_ts
            except WebhookPayloadValidationError:
                evt_ts = fresh_event.received_at or check_now

        # 1. Known engagement/auxiliary or unknown signed events -> record cleanly as `ignored`
        lifecycle_events = {
            "email.sent",
            "email.delivered",
            "email.delivery_delayed",
            "email.bounced",
            "email.complained",
            "email.failed",
            "email.suppressed",
        }
        if evt_type not in lifecycle_events:
            updated = EmailWebhookEventRepository.update_claimed_event_status(
                db,
                fresh_event.id,
                claimed_attempt,
                "ignored",
                error_code="IGNORED_EVENT_TYPE",
                processed_at=check_now,
            )
            if updated is None:
                db.rollback()
                return {"status": "stale_claim_ignored", "event_id": str(event_id)}
            db.commit()
            return {
                "status": "ignored",
                "reason": "non_lifecycle_event",
                "event_id": str(event_id),
                "event_type": evt_type,
            }

        # 2. Resolve authoritative EmailDelivery by `(provider, provider_message_id)`
        delivery: Optional[EmailDelivery] = None
        if fresh_event.provider_message_id:
            delivery = EmailDeliveryRepository.get_by_provider_message_id(
                db,
                fresh_event.provider,
                fresh_event.provider_message_id,
            )

        if delivery is None:
            updated = EmailWebhookEventRepository.update_claimed_event_status(
                db,
                fresh_event.id,
                claimed_attempt,
                "ignored",
                error_code="UNMATCHED_DELIVERY",
                processed_at=check_now,
            )
            if updated is None:
                db.rollback()
                return {"status": "stale_claim_ignored", "event_id": str(event_id)}
            db.commit()
            logger.info(
                "email_metric=webhook_unmatched_delivery event_id=%s type=%s",
                fresh_event.id,
                evt_type,
            )
            return {
                "status": "unmatched",
                "processing_status": "ignored",
                "event_id": str(event_id),
                "event_type": evt_type,
            }

        # Verify fence before mutating delivery/suppression state
        current_fence = db.execute(
            select(EmailWebhookEvent.id).where(
                EmailWebhookEvent.id == fresh_event.id,
                EmailWebhookEvent.processing_status == "processing",
                EmailWebhookEvent.attempt_count == claimed_attempt,
            )
        ).scalar_one_or_none()
        if current_fence is None:
            db.rollback()
            return {"status": "stale_claim_ignored", "event_id": str(event_id)}

        # 3. Apply delivery status transition and suppression policy inside ONE atomic transaction
        suppression_applied: Optional[str] = None
        transition_applied = False

        if evt_type == "email.sent":
            _, transition_applied = EmailDeliveryRepository.update_status(
                db,
                delivery.id,
                "sent",
                event_time=evt_ts,
                provider_event_id=fresh_event.provider_event_id,
            )
        elif evt_type == "email.delivered":
            _, transition_applied = EmailDeliveryRepository.update_status(
                db,
                delivery.id,
                "delivered",
                event_time=evt_ts,
                provider_event_id=fresh_event.provider_event_id,
            )
        elif evt_type == "email.delivery_delayed":
            if delivery.status in ("pending", "processing", "sent"):
                _record_delivery_delay_metadata(
                    delivery,
                    provider_event_id=fresh_event.provider_event_id,
                    event_time=evt_ts,
                )
                db.flush()
                transition_applied = True
        elif evt_type == "email.failed":
            failed_obj = payload.get("failed") if isinstance(payload.get("failed"), dict) else {}
            reason = failed_obj.get("reason") or payload.get("reason") or "Provider reported delivery failure"
            _, transition_applied = EmailDeliveryRepository.update_status(
                db,
                delivery.id,
                "failed",
                event_time=evt_ts,
                error_code="PROVIDER_EMAIL_FAILED",
                error_message=sanitize_error_message(redact_recipients_in_error(str(reason))),
                is_retryable_failure=False,
                provider_event_id=fresh_event.provider_event_id,
            )
        elif evt_type == "email.suppressed":
            supp_obj = payload.get("suppressed") if isinstance(payload.get("suppressed"), dict) else {}
            msg = supp_obj.get("message") or supp_obj.get("type") or "Blocked by provider suppression list"
            _, transition_applied = EmailDeliveryRepository.update_status(
                db,
                delivery.id,
                "failed",
                event_time=evt_ts,
                error_code="PROVIDER_SUPPRESSED",
                error_message=sanitize_error_message(redact_recipients_in_error(str(msg))),
                is_retryable_failure=False,
                provider_event_id=fresh_event.provider_event_id,
            )
        elif evt_type == "email.bounced":
            _, suppression_applied = _apply_bounced_event(
                db,
                delivery=delivery,
                event_row=fresh_event,
                payload=payload,
                event_time=evt_ts,
                now=check_now,
                cfg=cfg,
            )
            transition_applied = True
        elif evt_type == "email.complained":
            _, transition_applied = EmailDeliveryRepository.update_status(
                db,
                delivery.id,
                "complained",
                event_time=evt_ts,
                error_code="SPAM_COMPLAINT",
                error_message="Recipient marked message as spam.",
                is_retryable_failure=False,
                provider_event_id=fresh_event.provider_event_id,
            )
            EmailSuppressionRepository.add_or_update_suppression(
                db,
                recipient_email=delivery.recipient_email,
                suppression_type="complaint",
                source="resend_webhook",
                provider="resend",
                provider_event_id=fresh_event.provider_event_id,
                reason_code="SPAM_COMPLAINT",
                expires_at=None,
                metadata={"delivery_id": str(delivery.id)},
                reactivate=True,
                cfg=cfg,
            )
            suppression_applied = "complaint"

        final_event = EmailWebhookEventRepository.update_claimed_event_status(
            db,
            fresh_event.id,
            claimed_attempt,
            "processed",
            delivery_id=delivery.id,
            processed_at=check_now,
        )
        if final_event is None:
            db.rollback()
            return {"status": "stale_claim_ignored", "event_id": str(event_id)}

        db.commit()
        logger.info(
            "email_metric=webhook_processed event_id=%s type=%s delivery_id=%s transition=%s suppression=%s",
            fresh_event.id,
            evt_type,
            delivery.id,
            transition_applied,
            suppression_applied or "none",
        )
        return {
            "status": "processed",
            "event_id": str(fresh_event.id),
            "event_type": evt_type,
            "delivery_id": str(delivery.id),
            "delivery_status": delivery.status,
            "transition_applied": transition_applied,
            "suppression_applied": suppression_applied,
        }
    except Exception as exc:
        db.rollback()
        err_code = sanitize_error_code(type(exc).__name__) or "WEBHOOK_PROCESSING_ERROR"
        try:
            EmailWebhookEventRepository.update_claimed_event_status(
                db,
                event_id,
                claimed_attempt,
                "failed",
                error_code=err_code,
            )
            db.commit()
        except Exception:
            db.rollback()
        logger.error(
            "email_metric=webhook_processing_error event_id=%s error_type=%s",
            event_id,
            type(exc).__name__,
        )
        raise WebhookTransientProcessingError(f"Webhook event {event_id} processing failed ({err_code}).") from exc


def run_email_webhook_recovery_batch(
    db: Session,
    *,
    batch_size: int = 50,
    lease_seconds: int = _DEFAULT_WEBHOOK_LEASE_SECONDS,
    received_grace_seconds: int = 15,
    max_attempts: int = 5,
    enqueue_fn: Optional[Callable[[str], Any]] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Bounded periodic recovery sweep for durable webhook events stuck in `'received'`
    after broker outages, retryable `'failed'` events, or crashed `'processing'` leases.
    """
    check_now = now or datetime.now(timezone.utc)
    lease_cutoff = check_now - timedelta(seconds=max(30, int(lease_seconds)))

    # Mark lease-expired events that exhausted attempts terminally failed without touching payload
    exhausted_rows = list(
        db.execute(
            select(EmailWebhookEvent)
            .where(
                EmailWebhookEvent.processing_status == "processing",
                EmailWebhookEvent.updated_at <= lease_cutoff,
                EmailWebhookEvent.attempt_count >= max(1, int(max_attempts)),
            )
            .limit(max(1, min(int(batch_size), 100)))
        ).scalars().all()
    )
    exhausted_count = 0
    for row in exhausted_rows:
        EmailWebhookEventRepository.mark_failed(
            db,
            row.id,
            error_code="LEASE_RETRY_EXHAUSTED",
        )
        exhausted_count += 1
    if exhausted_count:
        db.commit()

    candidates = EmailWebhookEventRepository.find_recoverable_events(
        db,
        provider="resend",
        lease_seconds=lease_seconds,
        received_grace_seconds=received_grace_seconds,
        max_attempts=max_attempts,
        limit=batch_size,
        now=check_now,
    )

    requeued = 0
    errors = 0
    for candidate in candidates:
        if enqueue_fn is not None:
            try:
                enqueue_fn(str(candidate.id))
                requeued += 1
            except Exception:
                errors += 1
        else:
            if _enqueue_webhook_processing(candidate.id):
                requeued += 1
            else:
                errors += 1

    return {
        "status": "completed",
        "recovered_enqueued": requeued,
        "exhausted_marked_failed": exhausted_count,
        "enqueue_errors": errors,
        "timestamp": check_now.isoformat(),
    }
