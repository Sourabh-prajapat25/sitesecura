"""
SiteSecura - Persistent Email Delivery, Suppression & Webhook Event Ledger Models (EMAIL-2)

Architectural Distinction:
- Delivery status `'sent'` means Resend accepted the submission via HTTP API
  (`provider_message_id` and `sent_at` recorded). It does NOT prove inbox delivery.
- Actual delivery confirmation (`'delivered'`), bounces (`'bounced'`), or complaints
  (`'complained'`) arrive asynchronously via signed provider webhooks into
  `email_webhook_events` (wired in EMAIL-4).
- Historical delivery and suppression records survive user/organization deletion via
  `ON DELETE SET NULL`.
"""
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.base import Base, TimestampMixin

EMAIL_DELIVERY_STATUSES: tuple[str, ...] = (
    "pending",
    "processing",
    "sent",
    "delivered",
    "bounced",
    "complained",
    "failed",
    "cancelled",
)

EMAIL_SUPPRESSION_TYPES: tuple[str, ...] = (
    "hard_bounce",
    "soft_bounce",
    "complaint",
    "manual",
    "invalid_recipient",
    "unsubscribe",
)

EMAIL_WEBHOOK_PROCESSING_STATUSES: tuple[str, ...] = (
    "received",
    "processing",
    "processed",
    "ignored",
    "failed",
)

MAX_LEDGER_METADATA_KEYS = 50
MAX_LEDGER_METADATA_BYTES = 16_384
MAX_WEBHOOK_PAYLOAD_BYTES = 16_384
MAX_ERROR_MESSAGE_LENGTH = 500
MAX_ERROR_CODE_LENGTH = 100

_FORBIDDEN_LEDGER_KEYS = frozenset(
    {
        "html",
        "html_body",
        "body_html",
        "raw_html",
        "text_body",
        "api_key",
        "secret",
        "webhook_secret",
        "signing_secret",
        "authorization",
        "password",
        "token",
        "svix-signature",
        "svix_signature",
        "x-api-key",
        "headers",
        "raw_headers",
    }
)


def _validate_bounded_json_dict(
    value: Optional[Dict[str, Any]],
    *,
    field_name: str,
    max_bytes: int,
    strip_forbidden_keys: bool = False,
) -> Optional[Dict[str, Any]]:
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError(f"{field_name} must be a dictionary.")

    cleaned: Dict[str, Any] = {}
    for k, v in value.items():
        key_str = str(k)
        if key_str.lower() in _FORBIDDEN_LEDGER_KEYS:
            if strip_forbidden_keys:
                continue
            raise ValueError(f"{field_name} cannot contain sensitive or raw body key '{key_str}'.")
        cleaned[key_str] = v

    if len(cleaned) > MAX_LEDGER_METADATA_KEYS:
        raise ValueError(f"{field_name} exceeds maximum of {MAX_LEDGER_METADATA_KEYS} keys.")

    try:
        serialized = json.dumps(cleaned, default=str, sort_keys=True)
    except Exception as exc:
        raise ValueError(f"{field_name} must be JSON-serializable.") from exc

    if len(serialized.encode("utf-8")) > max_bytes:
        raise ValueError(f"{field_name} exceeds maximum serialized size of {max_bytes} bytes.")
    return cleaned


class EmailDelivery(Base, TimestampMixin):
    """
    Persistent logical email delivery record.

    Enforces unique `idempotency_key` at database level and provider-scoped
    uniqueness on `(provider, provider_message_id)` when accepted by a provider.
    Never stores raw HTML bodies or provider secrets.
    """

    __tablename__ = "email_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    recipient_email: Mapped[str] = mapped_column(String(255), nullable=False)
    recipient_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    provider: Mapped[str] = mapped_column(String(50), default="resend", server_default="resend", nullable=False)
    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(256), nullable=False)

    template_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    category: Mapped[str] = mapped_column(String(50), default="transactional", server_default="transactional", nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(30), default="pending", server_default="pending", nullable=False, index=True)

    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    is_retryable_failure: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    last_error_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    last_error_message: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    scheduled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    bounced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    complained_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    failed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column("metadata", JSON, nullable=True)

    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_email_deliveries_idempotency_key"),
        UniqueConstraint("provider", "provider_message_id", name="uq_email_deliveries_provider_message_id"),
        CheckConstraint(
            "status IN ('pending', 'processing', 'sent', 'delivered', 'bounced', 'complained', 'failed', 'cancelled')",
            name="ck_email_deliveries_status",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_email_deliveries_attempt_count_nonneg"),
        Index("ix_email_deliveries_org_created", "organization_id", "created_at"),
        Index("ix_email_deliveries_org_status", "organization_id", "status"),
        Index("ix_email_deliveries_recipient_status", "recipient_hash", "status"),
        Index("ix_email_deliveries_provider_msg", "provider", "provider_message_id"),
    )

    @validates("status")
    def _validate_status(self, key: str, value: str) -> str:
        clean = (value or "").strip().lower()
        if clean not in EMAIL_DELIVERY_STATUSES:
            raise ValueError(f"Invalid delivery status '{value}'. Allowed: {EMAIL_DELIVERY_STATUSES}")
        return clean

    @validates("metadata_json")
    def _validate_metadata(self, key: str, value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return _validate_bounded_json_dict(
            value,
            field_name="EmailDelivery.metadata",
            max_bytes=MAX_LEDGER_METADATA_BYTES,
            strip_forbidden_keys=False,
        )


class EmailSuppression(Base, TimestampMixin):
    """
    Durable recipient suppression registry keyed by HMAC-SHA256 `email_hash`.
    Keeps distinct suppression categories (`hard_bounce`, `complaint`, `unsubscribe`, etc.)
    independent so unsubscribing or later deliveries never erase complaints or bounces.
    """

    __tablename__ = "email_suppressions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    # Protected / masked address representation (e.g. a***@domain.com) for operational triage only
    recipient_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    suppression_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    provider: Mapped[str] = mapped_column(String(50), default="resend", server_default="resend", nullable=False)
    provider_event_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    reason_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False, index=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column("metadata", JSON, nullable=True)

    __table_args__ = (
        UniqueConstraint("email_hash", "suppression_type", name="uq_email_suppressions_email_hash_type"),
        CheckConstraint(
            "suppression_type IN ('hard_bounce', 'soft_bounce', 'complaint', 'manual', 'invalid_recipient', 'unsubscribe')",
            name="ck_email_suppressions_type",
        ),
        Index("ix_email_suppressions_hash_active", "email_hash", "is_active"),
    )

    @validates("suppression_type")
    def _validate_suppression_type(self, key: str, value: str) -> str:
        clean = (value or "").strip().lower()
        if clean not in EMAIL_SUPPRESSION_TYPES:
            raise ValueError(f"Invalid suppression_type '{value}'. Allowed: {EMAIL_SUPPRESSION_TYPES}")
        return clean

    @validates("metadata_json")
    def _validate_metadata(self, key: str, value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return _validate_bounded_json_dict(
            value,
            field_name="EmailSuppression.metadata",
            max_bytes=MAX_LEDGER_METADATA_BYTES,
            strip_forbidden_keys=False,
        )


class EmailWebhookEvent(Base, TimestampMixin):
    """
    Durable provider webhook ingestion and idempotency ledger (for EMAIL-4 Svix webhooks).
    Guarantees unique `(provider, provider_event_id)`, stores only minimized bounded payloads
    (never signing secrets, auth headers, or raw HTML bodies), and supports safe retry.
    """

    __tablename__ = "email_webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(50), default="resend", server_default="resend", nullable=False)
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False, index=True)

    provider_message_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    delivery_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("email_deliveries.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    processing_status: Mapped[str] = mapped_column(
        String(30),
        default="received",
        server_default="received",
        nullable=False,
        index=True,
    )
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    last_error_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_email_webhook_events_provider_event_id"),
        CheckConstraint(
            "processing_status IN ('received', 'processing', 'processed', 'ignored', 'failed')",
            name="ck_email_webhook_events_status",
        ),
        CheckConstraint("attempt_count >= 0", name="ck_email_webhook_events_attempt_count_nonneg"),
        Index("ix_email_webhook_events_status_created", "processing_status", "created_at"),
        Index("ix_email_webhook_events_msg_type", "provider_message_id", "event_type"),
    )

    @validates("processing_status")
    def _validate_processing_status(self, key: str, value: str) -> str:
        clean = (value or "").strip().lower()
        if clean not in EMAIL_WEBHOOK_PROCESSING_STATUSES:
            raise ValueError(
                f"Invalid webhook processing_status '{value}'. Allowed: {EMAIL_WEBHOOK_PROCESSING_STATUSES}"
            )
        return clean

    @validates("payload")
    def _validate_payload(self, key: str, value: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return _validate_bounded_json_dict(
            value,
            field_name="EmailWebhookEvent.payload",
            max_bytes=MAX_WEBHOOK_PAYLOAD_BYTES,
            strip_forbidden_keys=False,
        )
