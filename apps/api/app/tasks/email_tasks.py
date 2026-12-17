"""
SiteSecura - Celery Background Email Delivery, Recovery & Weekly Digest Tasks (EMAIL-3)

Executes asynchronous transactional email delivery via the dedicated `email` queue:
- `process_email_delivery_task`: DB-backed atomic claim & lease, pre-send suppression and
  notification preference re-checks, Resend SDK delivery with stable idempotency keys,
  provider acceptance recorded as `sent` (distinct from `delivered`), bounded retries,
  and stale-claim fencing.
- `recover_pending_email_deliveries_task`: Bounded periodic recovery for pending deliveries
  after broker outages and expired `processing` leases after worker crashes.
- `send_weekly_security_digest_task`: Aggregates stored scan history per organization and
  enqueues digests through centralized `EmailDispatchService`.
- `send_email_task`: Backward-compatible direct task wrapper preserving legacy test contracts.
"""
import json
import logging
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional

import redis
from celery.exceptions import MaxRetriesExceededError, Retry
from sqlalchemy import and_, desc, or_, select, update

from app.core.config import settings
from app.db.session import get_sync_db
from app.models.email import EmailDelivery
from app.models.scan import Scan
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Website
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    EmailSuppressionRepository,
)
from app.services.email_dispatch_service import (
    EmailDispatchService,
    is_notification_enabled_for_user,
    suppression_types_for_category,
)
from app.services.email_providers.base import (
    EmailDeliveryResult,
    EmailMessage,
    redact_email_address,
)
from app.services.email_routing import resolve_sender_identity
from app.services.email_service import default_email_service
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

_sync_redis_client: Optional[redis.Redis] = None
_DEFAULT_LEASE_SECONDS = 300
_NON_RETRYABLE_ERROR_CODES = frozenset(
    {
        "MISSING_CREDENTIALS",
        "AUTHENTICATION_ERROR",
        "VALIDATION_ERROR",
        "TEMPLATE_VALIDATION_ERROR",
        "INVALID_RECIPIENT",
    }
)


class EmailPermanentDeliveryError(RuntimeError):
    """Raised when an email delivery fails permanently or exhausts bounded retry attempts."""


def get_sync_redis() -> Optional[redis.Redis]:
    global _sync_redis_client
    if _sync_redis_client is None and getattr(settings, "REDIS_URL", None):
        try:
            _sync_redis_client = redis.from_url(
                settings.REDIS_URL,
                decode_responses=True,
                socket_connect_timeout=0.5,
                socket_timeout=0.5,
            )
        except Exception as e:
            logger.warning(f"Could not initialize sync redis client: {type(e).__name__}")
            _sync_redis_client = None
    return _sync_redis_client


def _record_email_heartbeat(component: str, payload: Dict[str, Any]) -> None:
    try:
        r = get_sync_redis()
        if r:
            r.set(f"sitesecura:email:{component}_heartbeat", json.dumps(payload), ex=900)
    except Exception:
        pass


_processed_idempotency_keys: set = set()


def clear_idempotency_cache():
    """Testing hook to clear in-memory and redis idempotency cache."""
    global _processed_idempotency_keys
    _processed_idempotency_keys.clear()
    r = get_sync_redis()
    if r:
        try:
            keys = r.keys("email_idem:*")
            if keys:
                r.delete(*keys)
        except Exception:
            pass


def _compute_retry_countdown(retries: int) -> float:
    base = max(0.5, float(settings.EMAIL_RETRY_BACKOFF_SECONDS or 2.0))
    jitter = random.uniform(0.8, 1.2)
    return min(900.0, max(1.0, (base * (2 ** max(0, retries))) * jitter))


def _execute_claimed_delivery(
    *,
    delivery_id: uuid.UUID,
    task_retries: int,
    max_retries: int,
    worker_id: str,
    session_factory: Callable[[], Any],
    lease_seconds: int = _DEFAULT_LEASE_SECONDS,
    retry_fn: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """
    Core worker execution flow separated cleanly for direct concurrency and crash testing:
    1. Claim row atomically in short DB transaction -> commit -> release DB locks.
    2. Re-check suppressions and fresh user preferences before provider HTTP call.
    3. Dispatch via Resend / configured EmailService with stable idempotency_key.
    4. Fence update using `claim_token` in a fresh short DB transaction.
    """
    db = session_factory()
    claim_token: Optional[str] = None
    referral_contact_fallback: Optional[str] = None
    try:
        claimed = EmailDeliveryRepository.claim_delivery_for_processing(
            db,
            delivery_id,
            worker_id=worker_id,
            lease_seconds=lease_seconds,
            respect_scheduled_at=(task_retries == 0),
        )
        if claimed is None:
            existing = EmailDeliveryRepository.get_by_id(db, delivery_id)
            if existing is None:
                return {"status": "not_found", "delivery_id": str(delivery_id)}
            if existing.status == "processing":
                return {
                    "status": "already_claimed",
                    "delivery_id": str(delivery_id),
                    "delivery_status": existing.status,
                }
            if existing.status == "failed":
                return {
                    "status": "already_failed",
                    "delivery_id": str(delivery_id),
                    "delivery_status": existing.status,
                }
            if existing.status == "pending":
                return {
                    "status": "not_eligible",
                    "delivery_id": str(delivery_id),
                    "delivery_status": existing.status,
                }
            return {
                "status": "already_processed",
                "delivery_id": str(delivery_id),
                "delivery_status": existing.status,
            }

        delivery, claim_token = claimed
        recipient_email = delivery.recipient_email
        category = delivery.category
        template_id = delivery.template_id
        idempotency_key = delivery.idempotency_key
        delivery_user_id = delivery.user_id
        attempt_num = delivery.attempt_count
        meta = dict(delivery.metadata_json or {})
        alert_type = meta.get("alert_type")
        dispatch_payload = dict(meta.get("dispatch_payload") or {})

        # Commit short claim transaction BEFORE suppression/provider operations
        db.commit()

        # Re-check active suppressions immediately before provider submission
        active_sups = EmailSuppressionRepository.get_active_suppressions(
            db,
            recipient_email,
            suppression_types=suppression_types_for_category(category),
        )
        if active_sups:
            sup_types = ",".join(sorted({s.suppression_type for s in active_sups}))
            fresh = EmailDeliveryRepository.get_by_id(db, delivery_id)
            if fresh and EmailDeliveryRepository.verify_claim_token(fresh, claim_token):
                EmailDeliveryRepository.update_status(
                    db,
                    delivery_id,
                    "cancelled",
                    error_code="RECIPIENT_SUPPRESSED",
                    error_message=f"Cancelled pre-send by active suppression ({sup_types})",
                )
                db.commit()
            logger.info(
                "email_metric=suppressed_pre_send delivery_id=%s recipient=%s types=%s",
                delivery_id,
                redact_email_address(recipient_email),
                sup_types,
            )
            return {
                "status": "suppressed",
                "delivery_id": str(delivery_id),
                "reason": sup_types,
            }

        # Re-check user notification preferences right before provider call
        if delivery_user_id is not None:
            user_obj = db.execute(select(User).where(User.id == delivery_user_id)).scalar_one_or_none()
            user_prefs = user_obj.notification_preferences if user_obj else None
            if not is_notification_enabled_for_user(
                user_prefs,
                category=category,
                template_id=template_id,
                alert_type=alert_type,
            ):
                fresh = EmailDeliveryRepository.get_by_id(db, delivery_id)
                if fresh and EmailDeliveryRepository.verify_claim_token(fresh, claim_token):
                    EmailDeliveryRepository.update_status(
                        db,
                        delivery_id,
                        "cancelled",
                        error_code="PREFERENCE_DISABLED",
                        error_message="Cancelled pre-send because user disabled notification preference",
                    )
                    db.commit()
                logger.info(
                    "email_metric=skipped_preference_pre_send delivery_id=%s category=%s",
                    delivery_id,
                    category,
                )
                return {
                    "status": "skipped_preference",
                    "delivery_id": str(delivery_id),
                    "reason": "notification_preference_disabled",
                }

        # Pre-send invitation validity guard: never deliver expired or revoked invitations
        if template_id == "team_invitation":
            from app.models.user import OrganizationInvitation
            from app.services.agency_invitation_service import (
                hash_invitation_token,
                unseal_invitation_token,
            )

            tc = dispatch_payload.get("template_context") or {}
            inv_row = None
            raw_inv_id = tc.get("invitation_id")
            if raw_inv_id:
                try:
                    inv_uuid = uuid.UUID(str(raw_inv_id))
                    inv_row = db.execute(
                        select(OrganizationInvitation).where(OrganizationInvitation.id == inv_uuid)
                    ).scalar_one_or_none()
                except (ValueError, TypeError):
                    inv_row = None
            elif tc.get("sealed_invite_token"):
                try:
                    raw_tok = unseal_invitation_token(str(tc["sealed_invite_token"]))
                    tok_hash = hash_invitation_token(raw_tok)
                    inv_row = db.execute(
                        select(OrganizationInvitation).where(OrganizationInvitation.token_hash == tok_hash)
                    ).scalar_one_or_none()
                except Exception:
                    inv_row = None

            inv_inactive = True
            if inv_row is not None and inv_row.status == "pending":
                exp = inv_row.expires_at
                if exp.tzinfo is None:
                    exp = exp.replace(tzinfo=timezone.utc)
                if exp > datetime.now(timezone.utc) and tc.get("sealed_invite_token"):
                    # Verify sealed token hash matches active invitation (stale pre-resend deliveries fail cleanly)
                    try:
                        expected_hash = hash_invitation_token(unseal_invitation_token(str(tc["sealed_invite_token"])))
                        if expected_hash == inv_row.token_hash:
                            inv_inactive = False
                    except Exception:
                        inv_inactive = True
                elif exp > datetime.now(timezone.utc) and tc.get("accept_url"):
                    inv_inactive = False

            if inv_inactive:
                fresh = EmailDeliveryRepository.get_by_id(db, delivery_id)
                if fresh and EmailDeliveryRepository.verify_claim_token(fresh, claim_token):
                    updated_meta = dict(fresh.metadata_json or {})
                    updated_meta.pop("claim_token", None)
                    if isinstance(updated_meta.get("dispatch_payload"), dict):
                        dp = dict(updated_meta["dispatch_payload"])
                        if isinstance(dp.get("template_context"), dict):
                            tcc = dict(dp["template_context"])
                            tcc.pop("sealed_invite_token", None)
                            tcc.pop("sealed_partner_invite_token", None)
                            tcc.pop("accept_url", None)
                            dp["template_context"] = tcc
                        updated_meta["dispatch_payload"] = dp
                    fresh.metadata_json = updated_meta
                    EmailDeliveryRepository.update_status(
                        db,
                        delivery_id,
                        "cancelled",
                        error_code="INVITATION_INACTIVE",
                        error_message="Cancelled pre-send because invitation is revoked, expired, superseded, or missing",
                    )
                    db.commit()
                logger.info(
                    "email_metric=cancelled_inactive_invitation delivery_id=%s",
                    delivery_id,
                )
                return {
                    "status": "cancelled_inactive_invitation",
                    "delivery_id": str(delivery_id),
                    "reason": "invitation_no_longer_pending",
                }

        # Pre-send validity guard for partner_invitation: never deliver expired or revoked partner invitations
        if template_id == "partner_invitation":
            from app.models.partner import AgencyPartnerInvitation
            from app.services.partner_account_service import (
                hash_partner_invitation_token,
                unseal_partner_invitation_token,
            )

            tc = dispatch_payload.get("template_context") or {}
            pinv_row = None
            raw_pinv_id = tc.get("invitation_id")
            if raw_pinv_id:
                try:
                    pinv_uuid = uuid.UUID(str(raw_pinv_id))
                    pinv_row = db.execute(
                        select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.id == pinv_uuid)
                    ).scalar_one_or_none()
                except (ValueError, TypeError):
                    pinv_row = None
            elif tc.get("sealed_partner_invite_token"):
                try:
                    raw_ptok = unseal_partner_invitation_token(str(tc["sealed_partner_invite_token"]))
                    ptok_hash = hash_partner_invitation_token(raw_ptok)
                    pinv_row = db.execute(
                        select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.token_hash == ptok_hash)
                    ).scalar_one_or_none()
                except Exception:
                    pinv_row = None

            pinv_inactive = True
            if pinv_row is not None and pinv_row.status == "pending":
                pexp = pinv_row.expires_at
                if pexp.tzinfo is None:
                    pexp = pexp.replace(tzinfo=timezone.utc)
                if pexp > datetime.now(timezone.utc) and tc.get("sealed_partner_invite_token"):
                    try:
                        expected_hash = hash_partner_invitation_token(
                            unseal_partner_invitation_token(str(tc["sealed_partner_invite_token"]))
                        )
                        if expected_hash == pinv_row.token_hash:
                            pinv_inactive = False
                    except Exception:
                        pinv_inactive = True
                elif pexp > datetime.now(timezone.utc) and tc.get("accept_url"):
                    pinv_inactive = False

            if pinv_inactive:
                fresh = EmailDeliveryRepository.get_by_id(db, delivery_id)
                if fresh and EmailDeliveryRepository.verify_claim_token(fresh, claim_token):
                    updated_meta = dict(fresh.metadata_json or {})
                    updated_meta.pop("claim_token", None)
                    if isinstance(updated_meta.get("dispatch_payload"), dict):
                        dp = dict(updated_meta["dispatch_payload"])
                        if isinstance(dp.get("template_context"), dict):
                            tcc = dict(dp["template_context"])
                            tcc.pop("sealed_invite_token", None)
                            tcc.pop("sealed_partner_invite_token", None)
                            tcc.pop("accept_url", None)
                            dp["template_context"] = tcc
                        updated_meta["dispatch_payload"] = dp
                    fresh.metadata_json = updated_meta
                    EmailDeliveryRepository.update_status(
                        db,
                        delivery_id,
                        "cancelled",
                        error_code="PARTNER_INVITATION_INACTIVE",
                        error_message="Cancelled pre-send because partner invitation is revoked, expired, superseded, or missing",
                    )
                    db.commit()
                logger.info(
                    "email_metric=cancelled_inactive_partner_invitation delivery_id=%s",
                    delivery_id,
                )
                return {
                    "status": "cancelled_inactive_partner_invitation",
                    "delivery_id": str(delivery_id),
                    "reason": "partner_invitation_no_longer_pending",
                }
        elif template_id == "partner_referral_customer_confirmation":
            from app.models.partner import (
                AgencyPartnerReferral,
                AgencyPartnerReferralConfirmation,
            )
            from app.services.partner_referral_service import (
                hash_referral_confirmation_token,
                unseal_referral_confirmation_token,
            )

            tc = dispatch_payload.get("template_context") or {}
            conf_row = None
            raw_conf_id = tc.get("confirmation_id")
            if raw_conf_id:
                try:
                    conf_uuid = uuid.UUID(str(raw_conf_id))
                    conf_row = db.execute(
                        select(AgencyPartnerReferralConfirmation).where(
                            AgencyPartnerReferralConfirmation.id == conf_uuid
                        )
                    ).scalar_one_or_none()
                except (ValueError, TypeError):
                    conf_row = None
            elif tc.get("sealed_referral_token"):
                try:
                    raw_rtok = unseal_referral_confirmation_token(str(tc["sealed_referral_token"]))
                    rtok_hash = hash_referral_confirmation_token(raw_rtok)
                    conf_row = db.execute(
                        select(AgencyPartnerReferralConfirmation).where(
                            AgencyPartnerReferralConfirmation.token_hash == rtok_hash
                        )
                    ).scalar_one_or_none()
                except Exception:
                    conf_row = None

            ref_inactive = True
            if conf_row is not None and conf_row.status == "pending":
                parent_ref = db.execute(
                    select(AgencyPartnerReferral).where(
                        AgencyPartnerReferral.id == conf_row.referral_id
                    )
                ).scalar_one_or_none()
                rexp = conf_row.expires_at
                if rexp.tzinfo is None:
                    rexp = rexp.replace(tzinfo=timezone.utc)
                if (
                    parent_ref is not None
                    and parent_ref.status == "awaiting_customer_confirmation"
                    and rexp > datetime.now(timezone.utc)
                    and tc.get("sealed_referral_token")
                ):
                    try:
                        expected_rhash = hash_referral_confirmation_token(
                            unseal_referral_confirmation_token(str(tc["sealed_referral_token"]))
                        )
                        if expected_rhash == conf_row.token_hash:
                            ref_inactive = False
                            referral_contact_fallback = parent_ref.customer_contact_name
                    except Exception:
                        ref_inactive = True
                elif (
                    parent_ref is not None
                    and parent_ref.status == "awaiting_customer_confirmation"
                    and rexp > datetime.now(timezone.utc)
                    and tc.get("confirm_url")
                ):
                    ref_inactive = False
                    referral_contact_fallback = parent_ref.customer_contact_name

            if ref_inactive:
                fresh = EmailDeliveryRepository.get_by_id(db, delivery_id)
                if fresh and EmailDeliveryRepository.verify_claim_token(fresh, claim_token):
                    updated_meta = dict(fresh.metadata_json or {})
                    updated_meta.pop("claim_token", None)
                    if isinstance(updated_meta.get("dispatch_payload"), dict):
                        dp = dict(updated_meta["dispatch_payload"])
                        if isinstance(dp.get("template_context"), dict):
                            tcc = dict(dp["template_context"])
                            tcc.pop("sealed_referral_token", None)
                            tcc.pop("confirm_url", None)
                            dp["template_context"] = tcc
                        updated_meta["dispatch_payload"] = dp
                    fresh.metadata_json = updated_meta
                    EmailDeliveryRepository.update_status(
                        db,
                        delivery_id,
                        "cancelled",
                        error_code="PARTNER_REFERRAL_CONFIRMATION_INACTIVE",
                        error_message="Cancelled pre-send because referral confirmation is revoked, withdrawn, expired, or no longer pending",
                    )
                    db.commit()
                logger.info(
                    "email_metric=cancelled_inactive_partner_referral delivery_id=%s",
                    delivery_id,
                )
                return {
                    "status": "cancelled_inactive_partner_referral",
                    "delivery_id": str(delivery_id),
                    "reason": "partner_referral_confirmation_no_longer_pending",
                }
    finally:
        db.close()

    # Execute external provider send strictly outside DB transactions/locks
    reply_to = dispatch_payload.get("reply_to")
    custom_headers = dispatch_payload.get("headers")
    if template_id:
        ctx = dict(dispatch_payload.get("template_context") or {})
        if template_id == "team_invitation" and ctx.get("sealed_invite_token") and not ctx.get("accept_url"):
            from app.services.agency_invitation_service import (
                build_accept_invite_url,
                unseal_invitation_token,
            )

            ctx["accept_url"] = build_accept_invite_url(
                unseal_invitation_token(str(ctx["sealed_invite_token"]))
            )
            ctx.pop("sealed_invite_token", None)
        elif (
            template_id == "partner_invitation"
            and ctx.get("sealed_partner_invite_token")
            and not ctx.get("accept_url")
        ):
            from app.services.partner_account_service import (
                build_partner_accept_invitation_url,
                unseal_partner_invitation_token,
            )

            ctx["accept_url"] = build_partner_accept_invitation_url(
                unseal_partner_invitation_token(str(ctx["sealed_partner_invite_token"]))
            )
            ctx.pop("sealed_partner_invite_token", None)
        elif (
            template_id == "partner_referral_customer_confirmation"
            and ctx.get("sealed_referral_token")
            and not ctx.get("confirm_url")
        ):
            from app.services.partner_referral_service import (
                build_customer_confirm_referral_url,
                unseal_referral_confirmation_token,
            )

            ctx["confirm_url"] = build_customer_confirm_referral_url(
                unseal_referral_confirmation_token(str(ctx["sealed_referral_token"]))
            )
            ctx.pop("sealed_referral_token", None)
        if (
            template_id == "partner_referral_customer_confirmation"
            and not ctx.get("customer_contact_name")
            and referral_contact_fallback
        ):
            ctx["customer_contact_name"] = referral_contact_fallback
        try:
            result = default_email_service.send_template_email(
                to_email=recipient_email,
                template_id=template_id,
                template_context=ctx,
                reply_to=reply_to,
                idempotency_key=idempotency_key,
                subject_prefix=dispatch_payload.get("subject_prefix"),
            )
        except (KeyError, TypeError, ValueError) as val_exc:
            result = EmailDeliveryResult(
                success=False,
                provider="template_renderer",
                status="failed",
                error_code="TEMPLATE_VALIDATION_ERROR",
                error_message=str(val_exc)[:200],
                is_transient=False,
                attempts=1,
                idempotency_key=idempotency_key,
            )
    else:
        sender_identity = resolve_sender_identity(
            template_id=None,
            category=category,
            alert_type=alert_type,
        )
        msg = EmailMessage(
            to=recipient_email,
            subject=dispatch_payload.get("subject") or "SiteSecura Notification",
            text_body=dispatch_payload.get("text_body") or "",
            html_body=None,
            from_email=sender_identity.from_email,
            from_name=sender_identity.from_name,
            reply_to=reply_to or sender_identity.reply_to,
            headers=custom_headers,
            idempotency_key=idempotency_key,
            template_id=None,
        )
        result = default_email_service.send_message(msg)

    # Record outcome under strict claim_token fence
    update_db = session_factory()
    try:
        fresh = EmailDeliveryRepository.get_by_id(update_db, delivery_id)
        if fresh is None:
            return {"status": "not_found", "delivery_id": str(delivery_id)}

        if not EmailDeliveryRepository.verify_claim_token(fresh, claim_token):
            logger.warning(
                "email_metric=stale_claim_ignored delivery_id=%s current_status=%s",
                delivery_id,
                fresh.status,
            )
            return {
                "status": "stale_claim_ignored",
                "delivery_id": str(delivery_id),
                "current_status": fresh.status,
            }

        if result.success:
            updated_meta = dict(fresh.metadata_json or {})
            updated_meta.pop("claim_token", None)
            if isinstance(updated_meta.get("dispatch_payload"), dict):
                disp_copy = dict(updated_meta["dispatch_payload"])
                if isinstance(disp_copy.get("template_context"), dict):
                    tc_copy = dict(disp_copy["template_context"])
                    tc_copy.pop("sealed_invite_token", None)
                    tc_copy.pop("sealed_partner_invite_token", None)
                    tc_copy.pop("accept_url", None)
                    tc_copy.pop("sealed_referral_token", None)
                    tc_copy.pop("confirm_url", None)
                    disp_copy["template_context"] = tc_copy
                updated_meta["dispatch_payload"] = disp_copy
            fresh.metadata_json = updated_meta
            EmailDeliveryRepository.record_provider_acceptance(
                update_db,
                fresh.id,
                provider_message_id=result.provider_message_id,
            )
            update_db.commit()
            logger.info(
                "email_metric=provider_accepted delivery_id=%s provider=%s attempts=%s latency_ms=%s",
                delivery_id,
                result.provider,
                attempt_num,
                result.latency_ms,
            )
            return {
                "status": "sent",
                "delivery_id": str(delivery_id),
                "provider": result.provider,
                "message_id": result.provider_message_id,
                "attempts": attempt_num,
            }

        err_code = result.error_code or "DELIVERY_FAILED"
        is_retryable = bool(result.is_transient) and err_code not in _NON_RETRYABLE_ERROR_CODES

        if is_retryable and task_retries < max_retries:
            countdown = _compute_retry_countdown(task_retries)
            next_time = datetime.now(timezone.utc) + timedelta(seconds=countdown)
            updated_meta = dict(fresh.metadata_json or {})
            updated_meta.pop("claim_token", None)
            fresh.metadata_json = updated_meta
            fresh.scheduled_at = next_time
            EmailDeliveryRepository.update_status(
                update_db,
                fresh.id,
                "pending",
                error_code=err_code,
                error_message=result.error_message,
                is_retryable_failure=True,
            )
            update_db.commit()
            logger.warning(
                "email_metric=retry_scheduled delivery_id=%s attempt=%s/%s code=%s countdown=%.1f",
                delivery_id,
                task_retries + 1,
                max_retries + 1,
                err_code,
                countdown,
            )
            if retry_fn is not None:
                raise retry_fn(
                    countdown=countdown,
                    max_retries=max_retries,
                    exc=RuntimeError(f"{err_code}: {result.error_message}"),
                )
            return {
                "status": "retry_scheduled",
                "delivery_id": str(delivery_id),
                "countdown": countdown,
                "error_code": err_code,
            }

        # Permanent error or exhausted retries -> mark failed terminally
        updated_meta = dict(fresh.metadata_json or {})
        updated_meta.pop("claim_token", None)
        fresh.metadata_json = updated_meta
        EmailDeliveryRepository.record_failure(
            update_db,
            fresh.id,
            error_code=err_code,
            error_message=result.error_message,
            retryable=False,
            mark_failed=True,
        )
        update_db.commit()
        logger.error(
            "email_metric=permanent_failure delivery_id=%s code=%s attempts=%s",
            delivery_id,
            err_code,
            attempt_num,
        )
        raise EmailPermanentDeliveryError(
            f"Delivery {delivery_id} failed permanently ({err_code})."
        )
    except Retry:
        raise
    except EmailPermanentDeliveryError:
        raise
    except Exception as exc:
        try:
            update_db.rollback()
        except Exception:
            pass
        raise
    finally:
        update_db.close()


@celery_app.task(
    name="app.tasks.email_tasks.process_email_delivery_task",
    bind=True,
    queue="email",
)
def process_email_delivery_task(self, delivery_id_str: str):
    """
    Ledger-backed asynchronous email delivery task running on the dedicated `email` queue.
    Receives ONLY `delivery_id_str` (no raw bodies or secrets in broker messages).
    """
    delivery_id = uuid.UUID(str(delivery_id_str))
    worker_host = getattr(self.request, "hostname", None) or f"pid_{os.getpid()}"
    task_retries = getattr(self.request, "retries", 0)
    max_retries = max(0, int(settings.EMAIL_MAX_RETRIES or 3))

    return _execute_claimed_delivery(
        delivery_id=delivery_id,
        task_retries=task_retries,
        max_retries=max_retries,
        worker_id=str(worker_host),
        session_factory=get_sync_db,
        lease_seconds=_DEFAULT_LEASE_SECONDS,
        retry_fn=self.retry,
    )


def run_email_recovery_batch(
    db,
    *,
    batch_size: int = 50,
    lease_seconds: int = _DEFAULT_LEASE_SECONDS,
    pending_grace_seconds: int = 30,
    enqueue_fn: Optional[Callable[[str], Any]] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """
    Bounded recovery sweep for stuck pending deliveries (e.g. post-broker-outage)
    and expired `processing` leases (e.g. worker crash mid-send).
    """
    check_now = now or datetime.now(timezone.utc)
    max_attempts = max(1, int(settings.EMAIL_MAX_RETRIES or 3) + 1)

    # First expire any stalled `processing` leases that already hit max_attempts
    lease_cutoff = check_now - timedelta(seconds=max(30, int(lease_seconds)))
    exhausted_rows = list(
        db.execute(
            select(EmailDelivery)
            .where(
                EmailDelivery.status == "processing",
                EmailDelivery.updated_at <= lease_cutoff,
                EmailDelivery.attempt_count >= max_attempts,
            )
            .limit(max(1, min(int(batch_size), 100)))
        ).scalars().all()
    )
    exhausted_count = 0
    for row in exhausted_rows:
        EmailDeliveryRepository.record_failure(
            db,
            row.id,
            error_code="LEASE_RETRY_EXHAUSTED",
            error_message="Worker lease expired after exhausting maximum delivery attempts.",
            retryable=False,
            mark_failed=True,
            failed_at=check_now,
        )
        exhausted_count += 1
    if exhausted_count:
        db.commit()

    candidates = EmailDeliveryRepository.find_recoverable_deliveries(
        db,
        lease_seconds=lease_seconds,
        pending_grace_seconds=pending_grace_seconds,
        max_attempts=max_attempts,
        limit=batch_size,
        now=check_now,
    )

    enqueued_ids: list[str] = []
    errors = 0
    dispatch_cb = enqueue_fn or (
        lambda did: process_email_delivery_task.apply_async(args=[did], queue="email")
    )

    for candidate in candidates:
        # Skip if suppressed right now — cancel safely instead of enqueueing
        active_sups = EmailSuppressionRepository.get_active_suppressions(
            db,
            candidate.recipient_email,
            suppression_types=suppression_types_for_category(candidate.category),
            now=check_now,
        )
        if active_sups:
            sup_types = ",".join(sorted({s.suppression_type for s in active_sups}))
            EmailDeliveryRepository.update_status(
                db,
                candidate.id,
                "cancelled",
                error_code="RECIPIENT_SUPPRESSED",
                error_message=f"Cancelled during recovery due to active suppression ({sup_types})",
            )
            db.commit()
            continue

        try:
            dispatch_cb(str(candidate.id))
            enqueued_ids.append(str(candidate.id))
        except Exception as exc:
            errors += 1
            logger.error(
                "email_metric=recovery_enqueue_failed delivery_id=%s error_type=%s",
                candidate.id,
                type(exc).__name__,
            )

    result = {
        "status": "completed",
        "recovered_enqueued": len(enqueued_ids),
        "exhausted_marked_failed": exhausted_count,
        "enqueue_errors": errors,
        "timestamp": check_now.isoformat(),
    }
    _record_email_heartbeat("recovery", result)
    logger.info(
        "email_metric=recovery_completed enqueued=%s exhausted=%s errors=%s",
        len(enqueued_ids),
        exhausted_count,
        errors,
    )
    return result


@celery_app.task(
    name="app.tasks.email_tasks.recover_pending_email_deliveries_task",
    queue="email",
)
def recover_pending_email_deliveries_task():
    """Periodic Beat recovery task re-enqueueing orphaned pending and lease-expired deliveries."""
    db = get_sync_db()
    try:
        return run_email_recovery_batch(db)
    finally:
        db.close()


@celery_app.task(
    name="app.tasks.email_tasks.process_email_webhook_event_task",
    bind=True,
    queue="email",
)
def process_email_webhook_event_task(self, event_id_str: str):
    """
    Processes a durably persisted Resend webhook event asynchronously on the `email` queue.
    Re-raises `Retry` on transient DB/internal failures with bounded backoff.
    """
    from app.services.email_webhook_service import (
        WebhookTransientProcessingError,
        process_email_webhook_event,
    )

    event_id = uuid.UUID(str(event_id_str))
    task_retries = getattr(self.request, "retries", 0)
    max_retries = max(0, int(getattr(settings, "EMAIL_WEBHOOK_MAX_RETRIES", 4) or 4))

    db = get_sync_db()
    try:
        return process_email_webhook_event(
            db,
            event_id,
            max_attempts=max_retries + 1,
        )
    except WebhookTransientProcessingError as exc:
        if task_retries < max_retries:
            countdown = _compute_retry_countdown(task_retries)
            raise self.retry(
                countdown=countdown,
                max_retries=max_retries,
                exc=exc,
            )
        raise
    finally:
        db.close()


@celery_app.task(
    name="app.tasks.email_tasks.recover_pending_email_webhook_events_task",
    queue="email",
)
def recover_pending_email_webhook_events_task():
    """Periodic Beat recovery task discovering stuck received/failed/expired-lease webhook events."""
    from app.services.email_webhook_service import run_email_webhook_recovery_batch

    max_retries = max(0, int(getattr(settings, "EMAIL_WEBHOOK_MAX_RETRIES", 4) or 4))
    db = get_sync_db()
    try:
        result = run_email_webhook_recovery_batch(
            db,
            max_attempts=max_retries + 1,
        )
        _record_email_heartbeat("webhook_recovery", result)
        return result
    finally:
        db.close()


@celery_app.task(
    name="app.tasks.email_tasks.send_email_task",
    bind=True,
    max_retries=3,
    default_retry_delay=2,
    queue="email",
)
def send_email_task(
    self,
    to_email: str,
    subject: str,
    text_content: str,
    html_content: Optional[str] = None,
    template_id: Optional[str] = None,
    template_context: Optional[Dict[str, Any]] = None,
    idempotency_key: Optional[str] = None,
    reply_to: Optional[str] = None,
):
    """
    Backward-compatible Celery task wrapper preserving legacy callers/test signatures
    while enforcing bounded configurable retries and PII-safe logging.
    """
    masked_to = redact_email_address(to_email)
    try:
        if idempotency_key:
            if idempotency_key in _processed_idempotency_keys:
                logger.info(f"[Email Task Deduplication] Skipping duplicate key '{idempotency_key}' (in-memory)")
                return {
                    "status": "dropped",
                    "reason": "duplicate_idempotency_key",
                    "idempotency_key": idempotency_key,
                }

            r = get_sync_redis()
            if r:
                try:
                    if r.get(f"email_idem:{idempotency_key}"):
                        _processed_idempotency_keys.add(idempotency_key)
                        logger.info(f"[Email Task Deduplication] Skipping duplicate key '{idempotency_key}' (redis)")
                        return {
                            "status": "dropped",
                            "reason": "duplicate_idempotency_key",
                            "idempotency_key": idempotency_key,
                        }
                except Exception as r_err:
                    logger.debug(f"[Email Task] Redis idempotency check error: {type(r_err).__name__}")

        if template_id:
            result = default_email_service.send_template_email(
                to_email=to_email,
                template_id=template_id,
                template_context=template_context or {},
                reply_to=reply_to,
                idempotency_key=idempotency_key,
            )
        else:
            msg = EmailMessage(
                to=to_email,
                subject=subject,
                text_body=text_content,
                html_body=html_content,
                reply_to=reply_to,
                idempotency_key=idempotency_key,
            )
            result = default_email_service.send_message(msg)

        if result.success:
            if idempotency_key:
                r = get_sync_redis()
                if r:
                    try:
                        r.set(f"email_idem:{idempotency_key}", "1", ex=86400)
                    except Exception:
                        pass
                _processed_idempotency_keys.add(idempotency_key)

            return {
                "status": result.status,
                "provider": result.provider,
                "message_id": result.provider_message_id,
                "attempts": self.request.retries + 1,
            }

        if result.is_transient:
            retries = getattr(self.request, "retries", 0)
            max_retries = max(0, int(settings.EMAIL_MAX_RETRIES or 3))
            if retries < max_retries:
                countdown = _compute_retry_countdown(retries)
                logger.warning(
                    f"[Email Task Transient Error] Attempt {retries + 1}/{max_retries + 1} "
                    f"failed for '{masked_to}' ({result.error_code}). Retrying in {countdown:.1f}s..."
                )
                raise self.retry(countdown=countdown, max_retries=max_retries, exc=Exception(result.error_message))

        logger.error(
            f"[Email Task Permanent Error] Failed for '{masked_to}' ({result.error_code}). Not retrying."
        )
        return {
            "status": "failed",
            "provider": result.provider,
            "error_code": result.error_code,
            "error": result.error_message,
            "is_transient": result.is_transient,
            "attempts": self.request.retries + 1,
        }

    except Retry:
        raise
    except MaxRetriesExceededError:
        logger.critical(f"[Email Task Max Retries Exceeded] Permanent failure after max attempts for '{masked_to}'.")
        raise EmailPermanentDeliveryError("MAX_RETRIES_EXCEEDED")


@celery_app.task(
    name="app.tasks.email_tasks.send_weekly_security_digest_task",
    queue="email",
)
def send_weekly_security_digest_task():
    """
    Periodic Celery Beat task (Mondays 08:00 UTC):
    Aggregates stored scan history per active organization and dispatches digests via
    `EmailDispatchService` (ledger-backed, idempotent across restarts, preference & suppression enforced).
    """
    db = get_sync_db()
    try:
        now = datetime.now(timezone.utc)
        period_start = now - timedelta(days=7)
        week_token = now.strftime("%Y_W%W")

        stmt = (
            select(Organization)
            .join(Website, Website.organization_id == Organization.id)
            .distinct()
            .limit(500)
        )
        orgs = db.execute(stmt).scalars().all()

        dispatched_count = 0
        skipped_count = 0
        suppressed_count = 0

        for org in orgs:
            site_stmt = select(Website).where(
                Website.organization_id == org.id,
                Website.status == "active",
            ).limit(100)
            websites = db.execute(site_stmt).scalars().all()
            if not websites:
                continue

            website_summaries = []
            for ws in websites:
                scan_stmt = (
                    select(Scan)
                    .where(Scan.website_id == ws.id, Scan.status == "completed")
                    .order_by(desc(Scan.completed_at))
                    .limit(1)
                )
                latest_scan = db.execute(scan_stmt).scalar_one_or_none()

                ssl_days = None
                if latest_scan and latest_scan.scan_metadata:
                    ssl_info = latest_scan.scan_metadata.get("ssl", {})
                    ssl_days = ssl_info.get("days_remaining")

                website_summaries.append({
                    "domain": ws.domain,
                    "score": latest_scan.score if latest_scan else None,
                    "risk_level": latest_scan.risk_level if latest_scan else "Unscanned",
                    "ssl_days_remaining": ssl_days,
                })

            user_stmt = (
                select(User)
                .join(OrganizationMember, OrganizationMember.user_id == User.id)
                .where(
                    OrganizationMember.organization_id == org.id,
                    OrganizationMember.role.in_(["owner", "admin"]),
                    User.is_active == True,
                )
            )
            recipients = db.execute(user_stmt).scalars().all()

            for u in recipients:
                res = EmailDispatchService.dispatch_email(
                    db,
                    recipient_email=u.email,
                    subject=f"SiteSecura Weekly Security Digest — {org.name}",
                    text_content="Your weekly security digest is ready.",
                    category="digest",
                    scope="weekly_digest",
                    event_key=week_token,
                    template_id="weekly_digest",
                    template_context={
                        "organization_name": org.name,
                        "website_summaries": website_summaries,
                        "period_label": f"{period_start.strftime('%b %d')} - {now.strftime('%b %d, %Y')}",
                    },
                    organization_id=org.id,
                    user_id=u.id,
                    user_preferences=u.notification_preferences,
                    alert_type="weekly_digest",
                    commit=True,
                )
                if res.status == "skipped_preference":
                    skipped_count += 1
                elif res.status == "suppressed":
                    suppressed_count += 1
                elif res.enqueued or res.status == "pending_broker_recovery":
                    dispatched_count += 1

        logger.info(
            "email_metric=weekly_digest_run dispatched=%s skipped=%s suppressed=%s orgs=%s",
            dispatched_count,
            skipped_count,
            suppressed_count,
            len(orgs),
        )
        return {
            "dispatched": dispatched_count,
            "skipped": skipped_count,
            "suppressed": suppressed_count,
        }

    finally:
        db.close()


def has_active_email_worker(timeout: float = 0.75) -> bool:
    """Returns True if at least one active Celery worker is consuming the dedicated `email` queue."""
    if not getattr(settings, "CELERY_BROKER_URL", None):
        return False
    try:
        q_map = celery_app.control.inspect(timeout=timeout).active_queues() or {}
        for _, q_list in q_map.items():
            names = {q.get("name") for q in (q_list or []) if isinstance(q, dict)}
            if "email" in names:
                return True
        return False
    except Exception:
        return False


def execute_email_delivery_now(
    delivery_id: uuid.UUID,
    *,
    session_factory: Optional[Callable[[], Any]] = None,
) -> Dict[str, Any]:
    """
    Synchronously executes a single ledger-backed EmailDelivery using identical claim fencing,
    pre-send guards, Resend SDK delivery, and provider acceptance recording as the Celery worker.
    Used safely in non-production environments without an online email worker or for explicit admin retries.
    """
    factory = session_factory or get_sync_db
    try:
        return _execute_claimed_delivery(
            delivery_id=delivery_id,
            task_retries=0,
            max_retries=max(0, int(settings.EMAIL_MAX_RETRIES or 3)),
            worker_id=f"direct:{os.getpid()}",
            session_factory=factory,
            lease_seconds=_DEFAULT_LEASE_SECONDS,
            retry_fn=None,
        )
    except EmailPermanentDeliveryError as exc:
        return {
            "status": "failed",
            "delivery_id": str(delivery_id),
            "error": str(exc)[:300],
        }


def sync_resend_delivery_status(db, delivery: EmailDelivery) -> Dict[str, Any]:
    """
    Queries Resend's authenticated GET /emails/{id} endpoint read-only and monotonically advances
    the local EmailDelivery row only when Resend reports a terminal delivery/bounce/complaint/failure event.
    """
    if delivery.provider != "resend" or not delivery.provider_message_id:
        raise ValueError("Resend status sync requires provider='resend' and a stored provider_message_id.")

    from app.core.config import is_placeholder_or_invalid_resend_key
    from app.services.email_providers.resend import (
        _RESEND_SDK_LOCK,
        _normalize_resend_api_url,
        _sanitize_error_for_log,
    )
    import resend

    raw_key = (settings.RESEND_API_KEY or "").strip()
    if not raw_key or is_placeholder_or_invalid_resend_key(raw_key):
        raise RuntimeError("RESEND_API_KEY is not validly configured.")

    api_url = _normalize_resend_api_url(settings.RESEND_API_BASE_URL)
    http_client = resend.RequestsClient(timeout=int(max(1, round(float(settings.EMAIL_TIMEOUT_SECONDS or 10.0)))))

    try:
        with _RESEND_SDK_LOCK:
            prev_api_key = resend.api_key
            prev_http_client = resend.default_http_client
            prev_api_url = resend.api_url
            try:
                resend.api_key = raw_key
                resend.default_http_client = http_client
                resend.api_url = api_url
                email_obj = resend.Emails.get(str(delivery.provider_message_id))
            finally:
                resend.api_key = prev_api_key
                resend.default_http_client = prev_http_client
                resend.api_url = prev_api_url
    except Exception as exc:
        safe_msg = _sanitize_error_for_log(exc, raw_key)
        raise RuntimeError(f"Resend status lookup failed: {safe_msg}") from exc

    last_event_raw = (
        email_obj.get("last_event") if isinstance(email_obj, dict) else getattr(email_obj, "last_event", None)
    )
    last_event = str(last_event_raw or "").strip().lower()
    now = datetime.now(timezone.utc)
    was_updated = False

    if last_event == "delivered":
        _, was_updated = EmailDeliveryRepository.update_status(db, delivery.id, "delivered", event_time=now)
    elif last_event == "bounced":
        _, was_updated = EmailDeliveryRepository.update_status(
            db,
            delivery.id,
            "bounced",
            event_time=now,
            error_code="RESEND_BOUNCED",
            error_message="Resend API reported email.bounced during delivery status sync.",
            is_retryable_failure=False,
        )
    elif last_event == "complained":
        _, was_updated = EmailDeliveryRepository.update_status(
            db,
            delivery.id,
            "complained",
            event_time=now,
            error_code="RESEND_COMPLAINED",
            error_message="Resend API reported email.complained during delivery status sync.",
            is_retryable_failure=False,
        )
    elif last_event in ("failed", "canceled", "cancelled"):
        _, was_updated = EmailDeliveryRepository.update_status(
            db,
            delivery.id,
            "failed",
            event_time=now,
            error_code="RESEND_FAILED",
            error_message=f"Resend API reported '{last_event}' during delivery status sync.",
            is_retryable_failure=False,
        )

    if was_updated:
        db.flush()

    return {
        "provider_message_id": str(delivery.provider_message_id),
        "last_event": last_event or "unknown",
        "updated": bool(was_updated),
        "current_status": delivery.status,
    }


def maybe_execute_local_delivery_without_worker(
    sync_db,
    delivery_id: Optional[uuid.UUID],
    *,
    session_factory: Optional[Callable[[], Any]] = None,
) -> bool:
    """
    In local non-prod/non-staging development when Resend is configured and no Celery worker
    is consuming the `email` queue, executes the single new pending delivery immediately
    without draining unrelated queued items from Redis.
    """
    if delivery_id is None:
        return False
    env_name = (settings.ENVIRONMENT or "").strip().lower()
    if env_name in ("production", "prod", "staging"):
        return False
    if (settings.EMAIL_PROVIDER or "").strip().lower() != "resend":
        return False

    from app.core.config import is_placeholder_or_invalid_resend_key

    if is_placeholder_or_invalid_resend_key(settings.RESEND_API_KEY):
        return False

    row = sync_db.execute(
        select(EmailDelivery).where(EmailDelivery.id == delivery_id)
    ).scalar_one_or_none()
    if row is None or row.status != "pending":
        return False

    if has_active_email_worker(timeout=0.75):
        return False

    outcome = execute_email_delivery_now(delivery_id, session_factory=session_factory)
    return str(outcome.get("status") or "") == "sent"


@celery_app.task(
    name="app.tasks.email_tasks.send_billing_renewal_reminders_task",
    queue="email",
)
def send_billing_renewal_reminders_task():
    """
    Periodic Celery Beat task (Daily 04:00 UTC):
    Finds eligible active paid subscriptions approaching renewal in UTC and enqueues
    at most one `billing_renewal_reminder` per billing period end date.
    """
    from app.services.billing_email_service import dispatch_upcoming_renewal_reminders_sync

    db = get_sync_db()
    try:
        res = dispatch_upcoming_renewal_reminders_sync(db)
        _record_email_heartbeat("billing_renewal_reminders", res)
        return res
    finally:
        db.close()
