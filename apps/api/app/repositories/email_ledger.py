"""
SiteSecura - Email Delivery, Suppression & Webhook Event Ledger Repositories (EMAIL-2)

Provides atomic persistence operations, privacy-preserving keyed HMAC email hashing,
strict state-transition guards against out-of-order/stale webhook events, and
tenant-isolated query boundaries without triggering outer transaction commits.

Transaction ownership:
- Repository methods flush changes (and use savepoints via `db.begin_nested()` around
  idempotent inserts) but NEVER call `db.commit()`, leaving transaction boundaries to callers.
"""
import hashlib
import hmac
import json
import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Literal, Optional, Sequence, Tuple

from email_validator import EmailNotValidError, validate_email
from sqlalchemy import and_, desc, asc, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.models.email import (
    EMAIL_DELIVERY_STATUSES,
    EMAIL_SUPPRESSION_TYPES,
    EMAIL_WEBHOOK_PROCESSING_STATUSES,
    MAX_ERROR_CODE_LENGTH,
    MAX_ERROR_MESSAGE_LENGTH,
    MAX_LEDGER_METADATA_BYTES,
    MAX_WEBHOOK_PAYLOAD_BYTES,
    EmailDelivery,
    EmailSuppression,
    EmailWebhookEvent,
    _validate_bounded_json_dict,
)
from app.services.email_providers.base import redact_email_address

logger = logging.getLogger(__name__)

_DEFAULT_DEV_SECRET_KEY = "development-secret-key-scanly-replace-in-production"
_SECRET_PLACEHOLDER_MARKERS: tuple[str, ...] = (
    "placeholder",
    "changeme",
    "your_",
    "your-",
    "never_use",
    "replace",
    "generate_",
    "generate-",
    "unique_random",
    "example",
)
_EMAIL_IN_TEXT_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_TOKEN_IN_TEXT_RE = re.compile(r"\b(?:re|whsec|sk|pk|gsk|rzp|dodo)_[A-Za-z0-9_]{6,}\b")

_ALLOWED_WEBHOOK_KEYS = frozenset(
    {
        "type",
        "created_at",
        "email_id",
        "message_id",
        "broadcast_id",
        "template_id",
        "from",
        "subject",
        "tags",
        "bounce",
        "failed",
        "suppressed",
        "click",
        "reason",
        "reason_code",
        "sub_type",
        "subType",
        "diagnostic_code",
    }
)


class EmailPrivacyConfigError(ValueError):
    """Raised when keyed HMAC secret material is missing or uses unsafe placeholder defaults."""


class EmailLedgerTransitionError(ValueError):
    """Raised on disallowed delivery or webhook event status transitions when strict mode is enabled."""


class EmailTenantAccessError(PermissionError):
    """Raised when an operation attempts cross-tenant access or idempotency collision across tenants."""


ALLOWED_DELIVERY_TRANSITIONS: Dict[str, frozenset[str]] = {
    "pending": frozenset({"processing", "sent", "failed", "cancelled"}),
    "processing": frozenset({"sent", "failed", "pending", "cancelled"}),
    "sent": frozenset({"delivered", "bounced", "complained", "failed"}),
    # Delayed DSN bounce or later spam complaint overrides earlier delivered acceptance
    "delivered": frozenset({"bounced", "complained"}),
    # Spam complaint takes precedence over earlier bounce
    "bounced": frozenset({"complained"}),
    # Highest negative terminal state — later delivered event MUST NOT clear a complaint
    "complained": frozenset(),
    # Failed can re-enter pending/processing ONLY when explicitly retried (`allow_retry=True`)
    "failed": frozenset({"pending", "processing"}),
    "cancelled": frozenset(),
}

DELIVERY_TERMINAL_STATES: frozenset[str] = frozenset({"complained", "cancelled"})


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(raw_email: str) -> str:
    """Normalizes and validates a recipient email address prior to storage or HMAC hashing."""
    clean = (raw_email or "").strip()
    if not clean:
        raise ValueError("Email address cannot be empty.")
    if "\r" in clean or "\n" in clean or "\x00" in clean:
        raise ValueError("Email address contains prohibited control characters.")
    try:
        info = validate_email(clean, check_deliverability=False)
        return info.normalized.lower()
    except EmailNotValidError as exc:
        raise ValueError(f"Invalid email address format: '{redact_email_address(clean)}'") from exc


def _is_usable_secret(candidate: Optional[str], *, min_len: int = 16) -> bool:
    if not candidate or not isinstance(candidate, str):
        return False
    cleaned = candidate.strip()
    if len(cleaned) < min_len or cleaned == _DEFAULT_DEV_SECRET_KEY:
        return False
    lowered = cleaned.lower()
    return not any(m in lowered for m in _SECRET_PLACEHOLDER_MARKERS)


def resolve_email_hash_key(cfg: Optional[Settings] = None) -> bytes:
    """
    Resolves key material for HMAC-SHA256 email hashing without hardcoded secret fallbacks.
    Priority:
      1. Explicit `EMAIL_HASH_SECRET` (if non-placeholder and >= 16 chars)
      2. Domain-separated HMAC derivation from non-default `SECRET_KEY`
    Fails closed with EmailPrivacyConfigError when neither secret is configured.
    """
    active_cfg = cfg or settings
    if _is_usable_secret(active_cfg.EMAIL_HASH_SECRET, min_len=16):
        return active_cfg.EMAIL_HASH_SECRET.strip().encode("utf-8")  # type: ignore[union-attr]

    if _is_usable_secret(active_cfg.SECRET_KEY, min_len=16):
        return hmac.new(
            active_cfg.SECRET_KEY.strip().encode("utf-8"),
            b"sitesecura:email_hmac_key:v1",
            hashlib.sha256,
        ).digest()

    raise EmailPrivacyConfigError(
        "Email hash secret is not configured; set EMAIL_HASH_SECRET or a non-default SECRET_KEY."
    )


def compute_email_hmac_hash(raw_email: str, *, cfg: Optional[Settings] = None) -> str:
    """Computes a stable 64-char hex HMAC-SHA256 digest of a normalized email address."""
    normalized = normalize_email(raw_email)
    key = resolve_email_hash_key(cfg)
    return hmac.new(key, normalized.encode("utf-8"), hashlib.sha256).hexdigest()


def compute_payload_hash(payload: Optional[Dict[str, Any]]) -> str:
    """Computes a deterministic SHA-256 fingerprint for minimized webhook payload integrity."""
    canonical = json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sanitize_error_code(error_code: Optional[str]) -> Optional[str]:
    if error_code is None:
        return None
    clean = re.sub(r"[\r\n\x00\s]+", "_", str(error_code).strip())
    return clean[:MAX_ERROR_CODE_LENGTH] or None


def sanitize_error_message(error_message: Optional[str]) -> Optional[str]:
    """Redacts emails, tokens, and newlines, and truncates error text safely for persistence."""
    if error_message is None:
        return None
    msg = re.sub(r"[\r\n\x00]+", " ", str(error_message)).strip()
    msg = _EMAIL_IN_TEXT_RE.sub("[REDACTED_EMAIL]", msg)
    msg = _TOKEN_IN_TEXT_RE.sub("[REDACTED_TOKEN]", msg)
    return msg[:MAX_ERROR_MESSAGE_LENGTH] or None


def minimize_webhook_payload(raw_payload: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Produces a privacy-minimized, bounded webhook event representation:
    - Strips auth headers, signing secrets, raw HTML/text bodies, and recipient addresses.
    - Retains only fields relevant to auditability (`type`, `email_id`, `bounce` codes, `tags`).
    """
    if raw_payload is None:
        return None
    if not isinstance(raw_payload, dict):
        raise ValueError("Webhook payload must be a dictionary.")

    source_data = raw_payload.get("data") if isinstance(raw_payload.get("data"), dict) else raw_payload
    minimized: Dict[str, Any] = {}

    for top_key in ("type", "created_at"):
        if top_key in raw_payload and raw_payload[top_key] is not None:
            minimized[top_key] = raw_payload[top_key]

    for key in _ALLOWED_WEBHOOK_KEYS:
        if key in source_data and source_data[key] is not None:
            val = source_data[key]
            if isinstance(val, str):
                val = _EMAIL_IN_TEXT_RE.sub("[REDACTED_EMAIL]", val)[:500]
            elif isinstance(val, dict):
                # Strip nested email recipient or secret fields
                val = {
                    str(nk): (
                        _EMAIL_IN_TEXT_RE.sub("[REDACTED_EMAIL]", nv)[:300]
                        if isinstance(nv, str)
                        else nv
                    )
                    for nk, nv in list(val.items())[:20]
                    if str(nk).lower() not in ("to", "email", "html", "text", "secret", "headers", "token")
                }
            minimized[key] = val

    return _validate_bounded_json_dict(
        minimized,
        field_name="EmailWebhookEvent.payload",
        max_bytes=MAX_WEBHOOK_PAYLOAD_BYTES,
        strip_forbidden_keys=True,
    )


def build_email_idempotency_key(
    *,
    scope: str,
    event_key: str,
    user_id: Optional[uuid.UUID] = None,
    recipient_hash: Optional[str] = None,
    organization_id: Optional[uuid.UUID] = None,
) -> str:
    """
    Contract for future EMAIL-3 callers generating logical delivery idempotency keys.
    Never derives a key solely from recipient email — requires both logical `scope`/`event_key`
    and an actor/recipient disambiguator (`user_id` or keyed `recipient_hash`).
    """
    clean_scope = re.sub(r"[^A-Za-z0-9_.-]+", "_", (scope or "").strip()).strip("_")
    clean_event = re.sub(r"[\r\n\x00\s]+", "_", (event_key or "").strip())
    if not clean_scope or not clean_event:
        raise ValueError("Both `scope` and `event_key` are required for email idempotency keys.")
    if user_id is None and not recipient_hash:
        raise ValueError("Either `user_id` or `recipient_hash` must be supplied to avoid recipient collisions.")

    actor_part = f"u:{user_id}" if user_id is not None else f"r:{recipient_hash[:24]}"
    tenant_part = f"org:{organization_id}" if organization_id is not None else "sys"
    candidate = f"{tenant_part}:{clean_scope}:{clean_event}:{actor_part}"
    if len(candidate) <= 256:
        return candidate

    digest = hashlib.sha256(candidate.encode("utf-8")).hexdigest()[:32]
    prefix = f"{tenant_part}:{clean_scope}:"
    avail = max(16, 256 - len(prefix) - len(actor_part) - len(digest) - 2)
    return f"{prefix}{clean_event[:avail]}:{digest}:{actor_part}"[:256]


def evaluate_delivery_transition(
    current_status: str,
    target_status: str,
    *,
    allow_retry: bool = False,
    strict: bool = False,
) -> Literal["apply", "duplicate_noop", "ignored_stale"]:
    """
    Evaluates whether a delivery transition `current_status -> target_status` should
    be applied, treated as an idempotent duplicate, or ignored as stale/out-of-order.
    """
    cur = (current_status or "").strip().lower()
    tgt = (target_status or "").strip().lower()
    if cur not in EMAIL_DELIVERY_STATUSES:
        raise EmailLedgerTransitionError(f"Unknown current status '{current_status}'.")
    if tgt not in EMAIL_DELIVERY_STATUSES:
        raise EmailLedgerTransitionError(f"Unknown target status '{target_status}'.")

    if cur == tgt:
        return "duplicate_noop"

    if cur == "failed" and tgt in ("pending", "processing") and not allow_retry:
        if strict:
            raise EmailLedgerTransitionError(
                f"Cannot transition permanently failed delivery to '{tgt}' without allow_retry=True."
            )
        return "ignored_stale"

    allowed = ALLOWED_DELIVERY_TRANSITIONS.get(cur, frozenset())
    if tgt in allowed:
        return "apply"

    if strict:
        raise EmailLedgerTransitionError(
            f"Invalid email delivery status transition: '{cur}' -> '{tgt}'."
        )
    return "ignored_stale"


def _clamp_pagination(limit: int, offset: int) -> Tuple[int, int]:
    safe_limit = max(1, min(int(limit), 100))
    safe_offset = max(0, int(offset))
    return safe_limit, safe_offset


class EmailDeliveryRepository:
    """Repository managing `email_deliveries` persistence, idempotency, and lifecycle state."""

    @staticmethod
    def create_pending_delivery(
        db: Session,
        *,
        recipient_email: str,
        idempotency_key: str,
        category: str = "transactional",
        template_id: Optional[str] = None,
        provider: str = "resend",
        organization_id: Optional[uuid.UUID] = None,
        user_id: Optional[uuid.UUID] = None,
        scheduled_at: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
        on_duplicate: Literal["return_existing", "raise"] = "return_existing",
        cfg: Optional[Settings] = None,
    ) -> Tuple[EmailDelivery, bool]:
        """
        Atomically inserts a `'pending'` EmailDelivery record keyed by `idempotency_key`.
        Handles concurrent duplicate inserts safely via savepoint (`begin_nested()`).
        Raises `EmailTenantAccessError` if a colliding idempotency_key belongs to another tenant.
        """
        normalized_email = normalize_email(recipient_email)
        recipient_hash = compute_email_hmac_hash(normalized_email, cfg=cfg)
        clean_key = (idempotency_key or "").strip()
        if not clean_key or len(clean_key) > 256 or "\r" in clean_key or "\n" in clean_key:
            raise ValueError("Invalid delivery idempotency_key.")

        safe_meta = _validate_bounded_json_dict(
            metadata,
            field_name="EmailDelivery.metadata",
            max_bytes=MAX_LEDGER_METADATA_BYTES,
            strip_forbidden_keys=False,
        )

        delivery = EmailDelivery(
            organization_id=organization_id,
            user_id=user_id,
            recipient_email=normalized_email,
            recipient_hash=recipient_hash,
            provider=(provider or "resend").strip().lower()[:50],
            idempotency_key=clean_key,
            template_id=template_id.strip()[:64] if template_id else None,
            category=(category or "transactional").strip().lower()[:50],
            status="pending",
            attempt_count=0,
            scheduled_at=scheduled_at,
            metadata_json=safe_meta,
        )

        try:
            with db.begin_nested():
                db.add(delivery)
                db.flush()
            return delivery, True
        except IntegrityError:
            existing = db.execute(
                select(EmailDelivery).where(EmailDelivery.idempotency_key == clean_key)
            ).scalar_one_or_none()
            if existing is None:
                raise
            if existing.organization_id != organization_id:
                raise EmailTenantAccessError(
                    "Idempotency key collision across tenant boundary rejected."
                )
            if on_duplicate == "raise":
                raise ValueError(f"Duplicate delivery idempotency_key '{clean_key}'.")
            return existing, False

    @staticmethod
    def get_by_id(
        db: Session,
        delivery_id: uuid.UUID,
        *,
        organization_id: Optional[uuid.UUID] = None,
        require_tenant_scope: bool = False,
    ) -> Optional[EmailDelivery]:
        stmt = select(EmailDelivery).where(EmailDelivery.id == delivery_id)
        if require_tenant_scope and organization_id is None:
            return None
        if organization_id is not None:
            stmt = stmt.where(EmailDelivery.organization_id == organization_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def get_by_idempotency_key(
        db: Session,
        idempotency_key: str,
        *,
        organization_id: Optional[uuid.UUID] = None,
        require_tenant_scope: bool = False,
    ) -> Optional[EmailDelivery]:
        if require_tenant_scope and organization_id is None:
            return None
        stmt = select(EmailDelivery).where(EmailDelivery.idempotency_key == idempotency_key)
        if organization_id is not None:
            stmt = stmt.where(EmailDelivery.organization_id == organization_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def get_by_provider_message_id(
        db: Session,
        provider: str,
        provider_message_id: Optional[str],
        *,
        organization_id: Optional[uuid.UUID] = None,
    ) -> Optional[EmailDelivery]:
        clean_id = (provider_message_id or "").strip()
        if not clean_id:
            return None
        stmt = select(EmailDelivery).where(
            EmailDelivery.provider == (provider or "resend").strip().lower(),
            EmailDelivery.provider_message_id == clean_id,
        )
        if organization_id is not None:
            stmt = stmt.where(EmailDelivery.organization_id == organization_id)
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def increment_attempt_count(
        db: Session,
        delivery_id: uuid.UUID,
        *,
        organization_id: Optional[uuid.UUID] = None,
    ) -> Optional[int]:
        """Atomically increments `attempt_count` in SQL and returns the updated value."""
        conditions = [EmailDelivery.id == delivery_id]
        if organization_id is not None:
            conditions.append(EmailDelivery.organization_id == organization_id)

        stmt = (
            update(EmailDelivery)
            .where(*conditions)
            .values(
                attempt_count=EmailDelivery.attempt_count + 1,
                updated_at=_utc_now(),
            )
            .returning(EmailDelivery.attempt_count)
        )
        new_count = db.execute(stmt).scalar_one_or_none()
        db.flush()
        return new_count

    @staticmethod
    def update_status(
        db: Session,
        delivery_id: uuid.UUID,
        new_status: str,
        *,
        organization_id: Optional[uuid.UUID] = None,
        event_time: Optional[datetime] = None,
        allow_retry: bool = False,
        strict: bool = False,
        error_code: Optional[str] = None,
        error_message: Optional[str] = None,
        is_retryable_failure: Optional[bool] = None,
        provider_event_id: Optional[str] = None,
    ) -> Tuple[Optional[EmailDelivery], bool]:
        """
        Safely updates delivery lifecycle status enforcing transition guards and preserving
        terminal states (e.g. a delayed `delivered` webhook will not overwrite `complained`).
        Returns `(delivery, was_updated)`.
        """
        delivery = EmailDeliveryRepository.get_by_id(
            db, delivery_id, organization_id=organization_id
        )
        if delivery is None:
            return None, False

        decision = evaluate_delivery_transition(
            delivery.status,
            new_status,
            allow_retry=allow_retry,
            strict=strict,
        )
        ts = event_time or _utc_now()
        clean_target = new_status.strip().lower()

        if decision == "duplicate_noop":
            return delivery, False

        if decision == "ignored_stale":
            # Record bounded diagnostic note without mutating authoritative lifecycle state
            meta = dict(delivery.metadata_json or {})
            ignored = list(meta.get("ignored_events") or [])
            ignored.append(
                {
                    "attempted_status": clean_target,
                    "current_status": delivery.status,
                    "provider_event_id": (provider_event_id or "")[:100] or None,
                    "at": ts.isoformat(),
                }
            )
            meta["ignored_events"] = ignored[-10:]
            delivery.metadata_json = meta
            delivery.updated_at = _utc_now()
            db.flush()
            return delivery, False

        delivery.status = clean_target
        if clean_target == "sent" and delivery.sent_at is None:
            delivery.sent_at = ts
        elif clean_target == "delivered" and delivery.delivered_at is None:
            delivery.delivered_at = ts
        elif clean_target == "bounced" and delivery.bounced_at is None:
            delivery.bounced_at = ts
        elif clean_target == "complained" and delivery.complained_at is None:
            delivery.complained_at = ts
        elif clean_target == "failed":
            delivery.failed_at = ts

        if error_code is not None:
            delivery.last_error_code = sanitize_error_code(error_code)
        if error_message is not None:
            delivery.last_error_message = sanitize_error_message(error_message)
        if is_retryable_failure is not None:
            delivery.is_retryable_failure = bool(is_retryable_failure)
        elif clean_target in ("sent", "delivered"):
            delivery.is_retryable_failure = False

        delivery.updated_at = _utc_now()
        db.flush()
        return delivery, True

    @staticmethod
    def record_provider_acceptance(
        db: Session,
        delivery_id: uuid.UUID,
        provider_message_id: Optional[str],
        *,
        organization_id: Optional[uuid.UUID] = None,
        sent_at: Optional[datetime] = None,
    ) -> Optional[EmailDelivery]:
        """
        Records provider submission acceptance (`status='sent'`, `sent_at`, `provider_message_id`).
        Note: provider acceptance does NOT represent confirmed inbox delivery (`'delivered'`).
        Safely tolerates missing `provider_message_id` and rejects conflicting provider ID reuse.
        """
        delivery = EmailDeliveryRepository.get_by_id(
            db, delivery_id, organization_id=organization_id
        )
        if delivery is None:
            return None

        clean_msg_id = (provider_message_id or "").strip()[:255] or None
        if clean_msg_id:
            conflict = EmailDeliveryRepository.get_by_provider_message_id(
                db, delivery.provider, clean_msg_id
            )
            if conflict is not None and conflict.id != delivery.id:
                raise ValueError(
                    f"Provider message ID '{clean_msg_id}' is already assigned to another delivery."
                )
            delivery.provider_message_id = clean_msg_id

        ts = sent_at or _utc_now()
        decision = evaluate_delivery_transition(delivery.status, "sent", strict=False)
        if decision == "apply":
            delivery.status = "sent"
            if delivery.sent_at is None:
                delivery.sent_at = ts
            delivery.is_retryable_failure = False
        delivery.updated_at = _utc_now()
        db.flush()
        return delivery

    @staticmethod
    def record_failure(
        db: Session,
        delivery_id: uuid.UUID,
        *,
        error_code: str,
        error_message: Optional[str] = None,
        retryable: bool = False,
        mark_failed: bool = False,
        failed_at: Optional[datetime] = None,
        organization_id: Optional[uuid.UUID] = None,
    ) -> Optional[EmailDelivery]:
        """Records sanitized error details; optionally transitions to `'failed'`."""
        delivery = EmailDeliveryRepository.get_by_id(
            db, delivery_id, organization_id=organization_id
        )
        if delivery is None:
            return None

        delivery.last_error_code = sanitize_error_code(error_code)
        delivery.last_error_message = sanitize_error_message(error_message)
        delivery.is_retryable_failure = bool(retryable)

        if mark_failed:
            decision = evaluate_delivery_transition(delivery.status, "failed", strict=False)
            if decision == "apply":
                delivery.status = "failed"
                delivery.failed_at = failed_at or _utc_now()

        delivery.updated_at = _utc_now()
        db.flush()
        return delivery

    @staticmethod
    def list_deliveries(
        db: Session,
        *,
        organization_id: Optional[uuid.UUID] = None,
        status: Optional[str] = None,
        category: Optional[str] = None,
        recipient_email_hash: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[EmailDelivery]:
        """Lists deliveries with strict pagination bounds and deterministic ordering."""
        safe_limit, safe_offset = _clamp_pagination(limit, offset)
        stmt = select(EmailDelivery)

        if organization_id is not None:
            stmt = stmt.where(EmailDelivery.organization_id == organization_id)
        if status is not None:
            clean_status = status.strip().lower()
            if clean_status not in EMAIL_DELIVERY_STATUSES:
                raise ValueError(f"Invalid filter status '{status}'.")
            stmt = stmt.where(EmailDelivery.status == clean_status)
        if category is not None:
            stmt = stmt.where(EmailDelivery.category == category.strip().lower()[:50])
        if recipient_email_hash is not None:
            stmt = stmt.where(EmailDelivery.recipient_hash == recipient_email_hash.strip().lower())

        stmt = (
            stmt.order_by(desc(EmailDelivery.created_at), desc(EmailDelivery.id))
            .limit(safe_limit)
            .offset(safe_offset)
        )
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def claim_delivery_for_processing(
        db: Session,
        delivery_id: uuid.UUID,
        *,
        worker_id: str = "email_worker",
        lease_seconds: int = 300,
        now: Optional[datetime] = None,
        respect_scheduled_at: bool = True,
    ) -> Optional[Tuple[EmailDelivery, str]]:
        """
        Atomically claims an eligible `'pending'` delivery (or expired `'processing'` lease).
        Uses `SELECT ... FOR UPDATE SKIP LOCKED` on PostgreSQL followed by conditional
        status UPDATE, updating `claim_token` and incrementing `attempt_count` atomically.
        Must be committed by the caller BEFORE external provider network I/O.
        """
        check_now = now or _utc_now()
        stale_cutoff = check_now - timedelta(seconds=max(30, int(lease_seconds)))
        pending_filter = (
            and_(
                EmailDelivery.status == "pending",
                or_(EmailDelivery.scheduled_at.is_(None), EmailDelivery.scheduled_at <= check_now),
            )
            if respect_scheduled_at
            else (EmailDelivery.status == "pending")
        )
        eligibility_filter = or_(
            pending_filter,
            and_(
                EmailDelivery.status == "processing",
                EmailDelivery.updated_at <= stale_cutoff,
            ),
        )

        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            locked = db.execute(
                select(EmailDelivery.id)
                .where(EmailDelivery.id == delivery_id, eligibility_filter)
                .with_for_update(skip_locked=True)
            ).scalar_one_or_none()
            if locked is None:
                return None

        res = db.execute(
            update(EmailDelivery)
            .where(EmailDelivery.id == delivery_id, eligibility_filter)
            .values(
                status="processing",
                attempt_count=EmailDelivery.attempt_count + 1,
                updated_at=check_now,
            )
        )
        if res.rowcount != 1:
            return None

        delivery = db.execute(
            select(EmailDelivery).where(EmailDelivery.id == delivery_id)
        ).scalar_one_or_none()
        if delivery is None:
            return None

        claim_token = uuid.uuid4().hex
        lease_expires = check_now + timedelta(seconds=max(30, int(lease_seconds)))
        meta = dict(delivery.metadata_json or {})
        meta["claim_token"] = claim_token
        meta["claim_owner"] = (worker_id or "email_worker")[:64]
        meta["claimed_at"] = check_now.isoformat()
        meta["lease_expires_at"] = lease_expires.isoformat()
        delivery.metadata_json = meta
        delivery.updated_at = check_now
        db.flush()
        return delivery, claim_token

    @staticmethod
    def verify_claim_token(delivery: EmailDelivery, claim_token: str) -> bool:
        """Verifies fencing ownership before mutating a claimed delivery post-send."""
        if not delivery or not claim_token:
            return False
        if delivery.status != "processing":
            return False
        meta = delivery.metadata_json or {}
        return meta.get("claim_token") == claim_token

    @staticmethod
    def find_recoverable_deliveries(
        db: Session,
        *,
        lease_seconds: int = 300,
        pending_grace_seconds: int = 30,
        max_attempts: int = 4,
        limit: int = 50,
        now: Optional[datetime] = None,
    ) -> List[EmailDelivery]:
        """
        Bounded indexed lookup for deliveries stuck in `'pending'` (e.g. broker outage)
        or `'processing'` with expired worker leases (`updated_at <= now - lease_seconds`).
        Excludes records that exhausted `max_attempts` or hold active unexpired leases.
        """
        check_now = now or _utc_now()
        safe_limit, _ = _clamp_pagination(limit, 0)
        pending_cutoff = check_now - timedelta(seconds=max(0, int(pending_grace_seconds)))
        lease_cutoff = check_now - timedelta(seconds=max(30, int(lease_seconds)))

        stmt = (
            select(EmailDelivery)
            .where(
                EmailDelivery.attempt_count < max(1, int(max_attempts)),
                or_(
                    and_(
                        EmailDelivery.status == "pending",
                        EmailDelivery.updated_at <= pending_cutoff,
                        or_(
                            EmailDelivery.scheduled_at.is_(None),
                            EmailDelivery.scheduled_at <= check_now,
                        ),
                    ),
                    and_(
                        EmailDelivery.status == "processing",
                        EmailDelivery.updated_at <= lease_cutoff,
                    ),
                ),
            )
            .order_by(asc(EmailDelivery.updated_at), asc(EmailDelivery.id))
            .limit(safe_limit)
        )
        return list(db.execute(stmt).scalars().all())


class EmailSuppressionRepository:
    """Repository managing `email_suppressions` with keyed HMAC hashing and category separation."""

    @staticmethod
    def add_or_update_suppression(
        db: Session,
        *,
        recipient_email: str,
        suppression_type: str,
        source: str = "resend_webhook",
        provider: str = "resend",
        provider_event_id: Optional[str] = None,
        reason_code: Optional[str] = None,
        expires_at: Optional[datetime] = None,
        metadata: Optional[Dict[str, Any]] = None,
        reactivate: bool = False,
        cfg: Optional[Settings] = None,
    ) -> Tuple[EmailSuppression, bool]:
        """
        Idempotently records or updates a suppression for `(email_hash, suppression_type)`.
        Never silently reactivates a previously deactivated suppression unless `reactivate=True`.
        """
        clean_type = (suppression_type or "").strip().lower()
        if clean_type not in EMAIL_SUPPRESSION_TYPES:
            raise ValueError(f"Invalid suppression_type '{suppression_type}'.")

        normalized_email = normalize_email(recipient_email)
        email_hash = compute_email_hmac_hash(normalized_email, cfg=cfg)
        masked_email = redact_email_address(normalized_email)
        safe_meta = _validate_bounded_json_dict(
            metadata,
            field_name="EmailSuppression.metadata",
            max_bytes=MAX_LEDGER_METADATA_BYTES,
            strip_forbidden_keys=False,
        )

        record = EmailSuppression(
            email_hash=email_hash,
            recipient_email=masked_email,
            suppression_type=clean_type,
            source=(source or "internal_system").strip().lower()[:50],
            provider=(provider or "resend").strip().lower()[:50],
            provider_event_id=(provider_event_id or "").strip()[:255] or None,
            reason_code=sanitize_error_code(reason_code),
            is_active=True,
            expires_at=expires_at,
            metadata_json=safe_meta,
        )

        try:
            with db.begin_nested():
                db.add(record)
                db.flush()
            return record, True
        except IntegrityError:
            existing = db.execute(
                select(EmailSuppression).where(
                    EmailSuppression.email_hash == email_hash,
                    EmailSuppression.suppression_type == clean_type,
                )
            ).scalar_one_or_none()
            if existing is None:
                raise

            existing.source = (source or existing.source).strip().lower()[:50]
            if provider_event_id is not None:
                existing.provider_event_id = provider_event_id.strip()[:255] or existing.provider_event_id
            if reason_code is not None:
                existing.reason_code = sanitize_error_code(reason_code)
            if expires_at is not None:
                existing.expires_at = expires_at
            if safe_meta is not None:
                existing.metadata_json = safe_meta
            # Never silently flip an inactive suppression back to active unless explicitly requested
            if reactivate:
                existing.is_active = True
            existing.updated_at = _utc_now()
            db.flush()
            return existing, False

    @staticmethod
    def get_active_suppressions(
        db: Session,
        recipient_email: str,
        *,
        suppression_types: Optional[Sequence[str]] = None,
        now: Optional[datetime] = None,
        cfg: Optional[Settings] = None,
    ) -> List[EmailSuppression]:
        """Returns active (non-expired) suppressions for the normalized recipient email hash."""
        email_hash = compute_email_hmac_hash(recipient_email, cfg=cfg)
        check_ts = now or _utc_now()
        stmt = select(EmailSuppression).where(
            EmailSuppression.email_hash == email_hash,
            EmailSuppression.is_active.is_(True),
            or_(EmailSuppression.expires_at.is_(None), EmailSuppression.expires_at > check_ts),
        )
        if suppression_types:
            clean_types = [t.strip().lower() for t in suppression_types]
            stmt = stmt.where(EmailSuppression.suppression_type.in_(clean_types))
        stmt = stmt.order_by(asc(EmailSuppression.created_at), asc(EmailSuppression.id))
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def is_suppressed(
        db: Session,
        recipient_email: str,
        *,
        suppression_types: Optional[Sequence[str]] = None,
        now: Optional[datetime] = None,
        cfg: Optional[Settings] = None,
    ) -> bool:
        matches = EmailSuppressionRepository.get_active_suppressions(
            db,
            recipient_email,
            suppression_types=suppression_types,
            now=now,
            cfg=cfg,
        )
        return len(matches) > 0

    @staticmethod
    def deactivate_suppression(
        db: Session,
        *,
        recipient_email: str,
        suppression_type: str,
        reason_code: Optional[str] = "admin_override",
        cfg: Optional[Settings] = None,
    ) -> Optional[EmailSuppression]:
        """
        Explicitly deactivates a suppression record without deleting historical audit trail.
        """
        clean_type = (suppression_type or "").strip().lower()
        if clean_type not in EMAIL_SUPPRESSION_TYPES:
            raise ValueError(f"Invalid suppression_type '{suppression_type}'.")

        email_hash = compute_email_hmac_hash(recipient_email, cfg=cfg)
        record = db.execute(
            select(EmailSuppression).where(
                EmailSuppression.email_hash == email_hash,
                EmailSuppression.suppression_type == clean_type,
            )
        ).scalar_one_or_none()
        if record is None:
            return None

        record.is_active = False
        if reason_code is not None:
            record.reason_code = sanitize_error_code(reason_code)
        record.updated_at = _utc_now()
        db.flush()
        return record

    @staticmethod
    def list_suppressions(
        db: Session,
        *,
        active_only: bool = True,
        suppression_type: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> List[EmailSuppression]:
        safe_limit, safe_offset = _clamp_pagination(limit, offset)
        stmt = select(EmailSuppression)
        if active_only:
            stmt = stmt.where(EmailSuppression.is_active.is_(True))
        if suppression_type is not None:
            clean_type = suppression_type.strip().lower()
            if clean_type not in EMAIL_SUPPRESSION_TYPES:
                raise ValueError(f"Invalid suppression_type '{suppression_type}'.")
            stmt = stmt.where(EmailSuppression.suppression_type == clean_type)
        stmt = (
            stmt.order_by(desc(EmailSuppression.created_at), desc(EmailSuppression.id))
            .limit(safe_limit)
            .offset(safe_offset)
        )
        return list(db.execute(stmt).scalars().all())


class EmailWebhookEventRepository:
    """Repository managing `email_webhook_events` idempotent ingestion and retryable processing state."""

    @staticmethod
    def insert_event_idempotently(
        db: Session,
        *,
        provider: str,
        provider_event_id: str,
        event_type: str,
        provider_message_id: Optional[str] = None,
        delivery_id: Optional[uuid.UUID] = None,
        received_at: Optional[datetime] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> Tuple[EmailWebhookEvent, bool]:
        """
        Idempotently records an inbound provider webhook event keyed on `(provider, provider_event_id)`.
        Minimizes and bounds payload size prior to persistence.
        """
        clean_provider = (provider or "resend").strip().lower()[:50]
        clean_event_id = (provider_event_id or "").strip()[:255]
        clean_event_type = (event_type or "").strip()[:120]
        if not clean_event_id or not clean_event_type:
            raise ValueError("provider_event_id and event_type are required.")

        minimized = minimize_webhook_payload(payload)
        payload_hash = compute_payload_hash(minimized)

        event_row = EmailWebhookEvent(
            provider=clean_provider,
            provider_event_id=clean_event_id,
            event_type=clean_event_type,
            provider_message_id=(provider_message_id or "").strip()[:255] or None,
            delivery_id=delivery_id,
            processing_status="received",
            received_at=received_at or _utc_now(),
            attempt_count=0,
            payload_hash=payload_hash,
            payload=minimized,
        )

        try:
            with db.begin_nested():
                db.add(event_row)
                db.flush()
            return event_row, True
        except IntegrityError:
            existing = db.execute(
                select(EmailWebhookEvent).where(
                    EmailWebhookEvent.provider == clean_provider,
                    EmailWebhookEvent.provider_event_id == clean_event_id,
                )
            ).scalar_one_or_none()
            if existing is None:
                raise
            return existing, False

    @staticmethod
    def find_by_provider_event_id(
        db: Session,
        provider: str,
        provider_event_id: str,
    ) -> Optional[EmailWebhookEvent]:
        return db.execute(
            select(EmailWebhookEvent).where(
                EmailWebhookEvent.provider == (provider or "resend").strip().lower(),
                EmailWebhookEvent.provider_event_id == (provider_event_id or "").strip(),
            )
        ).scalar_one_or_none()

    @staticmethod
    def increment_attempt_count(db: Session, event_id: uuid.UUID) -> Optional[int]:
        """Atomically increments webhook processing `attempt_count` in SQL."""
        stmt = (
            update(EmailWebhookEvent)
            .where(EmailWebhookEvent.id == event_id)
            .values(
                attempt_count=EmailWebhookEvent.attempt_count + 1,
                updated_at=_utc_now(),
            )
            .returning(EmailWebhookEvent.attempt_count)
        )
        new_count = db.execute(stmt).scalar_one_or_none()
        db.flush()
        return new_count

    @staticmethod
    def update_status(
        db: Session,
        event_id: uuid.UUID,
        new_status: str,
        *,
        error_code: Optional[str] = None,
        processed_at: Optional[datetime] = None,
        delivery_id: Optional[uuid.UUID] = None,
    ) -> Optional[EmailWebhookEvent]:
        clean_status = (new_status or "").strip().lower()
        if clean_status not in EMAIL_WEBHOOK_PROCESSING_STATUSES:
            raise ValueError(f"Invalid webhook processing_status '{new_status}'.")

        row = db.execute(
            select(EmailWebhookEvent).where(EmailWebhookEvent.id == event_id)
        ).scalar_one_or_none()
        if row is None:
            return None

        row.processing_status = clean_status
        if delivery_id is not None:
            row.delivery_id = delivery_id
        if error_code is not None:
            row.last_error_code = sanitize_error_code(error_code)
        if clean_status in ("processed", "ignored"):
            row.processed_at = processed_at or _utc_now()
            if clean_status == "processed":
                row.last_error_code = None
        row.updated_at = _utc_now()
        db.flush()
        return row

    @staticmethod
    def mark_processed(
        db: Session,
        event_id: uuid.UUID,
        *,
        delivery_id: Optional[uuid.UUID] = None,
        processed_at: Optional[datetime] = None,
    ) -> Optional[EmailWebhookEvent]:
        return EmailWebhookEventRepository.update_status(
            db,
            event_id,
            "processed",
            processed_at=processed_at,
            delivery_id=delivery_id,
        )

    @staticmethod
    def mark_failed(
        db: Session,
        event_id: uuid.UUID,
        *,
        error_code: str,
    ) -> Optional[EmailWebhookEvent]:
        return EmailWebhookEventRepository.update_status(
            db,
            event_id,
            "failed",
            error_code=error_code,
        )

    @staticmethod
    def find_pending_or_retryable_events(
        db: Session,
        *,
        provider: Optional[str] = None,
        max_attempts: int = 5,
        limit: int = 50,
    ) -> List[EmailWebhookEvent]:
        safe_limit, _ = _clamp_pagination(limit, 0)
        stmt = select(EmailWebhookEvent).where(
            EmailWebhookEvent.processing_status.in_(("received", "failed")),
            EmailWebhookEvent.attempt_count < max(1, int(max_attempts)),
        )
        if provider is not None:
            stmt = stmt.where(EmailWebhookEvent.provider == provider.strip().lower())
        stmt = stmt.order_by(asc(EmailWebhookEvent.received_at), asc(EmailWebhookEvent.id)).limit(safe_limit)
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def claim_event_for_processing(
        db: Session,
        event_id: uuid.UUID,
        *,
        lease_seconds: int = 180,
        max_attempts: int = 5,
        now: Optional[datetime] = None,
    ) -> Optional[Tuple[EmailWebhookEvent, int]]:
        """
        Atomically claims an eligible `'received'`, `'failed'` (under max_attempts), or
        lease-expired `'processing'` EmailWebhookEvent.

        Uses `SELECT ... FOR UPDATE SKIP LOCKED` on PostgreSQL and an atomic SQL conditional
        UPDATE bumping `attempt_count`. Returning `(event_row, claimed_attempt_count)` provides
        a monotonic generation fence without mutating `payload` or its `payload_hash`.
        """
        check_now = now or _utc_now()
        stale_cutoff = check_now - timedelta(seconds=max(30, int(lease_seconds)))
        safe_max = max(1, int(max_attempts))

        eligibility_filter = and_(
            EmailWebhookEvent.attempt_count < safe_max,
            or_(
                EmailWebhookEvent.processing_status.in_(("received", "failed")),
                and_(
                    EmailWebhookEvent.processing_status == "processing",
                    EmailWebhookEvent.updated_at <= stale_cutoff,
                ),
            ),
        )

        bind = db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            locked = db.execute(
                select(EmailWebhookEvent.id)
                .where(EmailWebhookEvent.id == event_id, eligibility_filter)
                .with_for_update(skip_locked=True)
            ).scalar_one_or_none()
            if locked is None:
                return None

        res = db.execute(
            update(EmailWebhookEvent)
            .where(EmailWebhookEvent.id == event_id, eligibility_filter)
            .values(
                processing_status="processing",
                attempt_count=EmailWebhookEvent.attempt_count + 1,
                updated_at=check_now,
            )
        )
        if res.rowcount != 1:
            return None

        row = db.execute(
            select(EmailWebhookEvent).where(EmailWebhookEvent.id == event_id)
        ).scalar_one_or_none()
        if row is None:
            return None
        return row, int(row.attempt_count)

    @staticmethod
    def update_claimed_event_status(
        db: Session,
        event_id: uuid.UUID,
        claimed_attempt_count: int,
        new_status: str,
        *,
        error_code: Optional[str] = None,
        processed_at: Optional[datetime] = None,
        delivery_id: Optional[uuid.UUID] = None,
    ) -> Optional[EmailWebhookEvent]:
        """
        Fenced status update requiring `processing_status == 'processing'` AND
        `attempt_count == claimed_attempt_count`. Prevents stale workers from overwriting
        newer lease holders. Returns None if fence check fails.
        """
        clean_status = (new_status or "").strip().lower()
        if clean_status not in EMAIL_WEBHOOK_PROCESSING_STATUSES:
            raise ValueError(f"Invalid webhook processing_status '{new_status}'.")

        check_now = _utc_now()
        values: Dict[str, Any] = {
            "processing_status": clean_status,
            "updated_at": check_now,
        }
        if delivery_id is not None:
            values["delivery_id"] = delivery_id
        if clean_status in ("processed", "ignored"):
            values["processed_at"] = processed_at or check_now
            values["last_error_code"] = (
                None if clean_status == "processed" else sanitize_error_code(error_code)
            )
        elif error_code is not None:
            values["last_error_code"] = sanitize_error_code(error_code)

        res = db.execute(
            update(EmailWebhookEvent)
            .where(
                EmailWebhookEvent.id == event_id,
                EmailWebhookEvent.processing_status == "processing",
                EmailWebhookEvent.attempt_count == int(claimed_attempt_count),
            )
            .values(**values)
        )
        if res.rowcount != 1:
            return None

        db.flush()
        return db.execute(
            select(EmailWebhookEvent).where(EmailWebhookEvent.id == event_id)
        ).scalar_one_or_none()

    @staticmethod
    def find_recoverable_events(
        db: Session,
        *,
        provider: Optional[str] = "resend",
        lease_seconds: int = 180,
        received_grace_seconds: int = 15,
        max_attempts: int = 5,
        limit: int = 50,
        now: Optional[datetime] = None,
    ) -> List[EmailWebhookEvent]:
        """
        Bounded query selecting stuck `'received'` events (post-broker outage), retryable
        `'failed'` events, and lease-expired `'processing'` webhook events.
        """
        check_now = now or _utc_now()
        safe_limit, _ = _clamp_pagination(limit, 0)
        lease_cutoff = check_now - timedelta(seconds=max(30, int(lease_seconds)))
        received_cutoff = check_now - timedelta(seconds=max(0, int(received_grace_seconds)))

        stmt = select(EmailWebhookEvent).where(
            EmailWebhookEvent.attempt_count < max(1, int(max_attempts)),
            or_(
                and_(
                    EmailWebhookEvent.processing_status == "received",
                    EmailWebhookEvent.updated_at <= received_cutoff,
                ),
                EmailWebhookEvent.processing_status == "failed",
                and_(
                    EmailWebhookEvent.processing_status == "processing",
                    EmailWebhookEvent.updated_at <= lease_cutoff,
                ),
            ),
        )
        if provider is not None:
            stmt = stmt.where(EmailWebhookEvent.provider == provider.strip().lower())
        stmt = stmt.order_by(asc(EmailWebhookEvent.updated_at), asc(EmailWebhookEvent.id)).limit(safe_limit)
        return list(db.execute(stmt).scalars().all())
