"""
Scanly API - Subscription & Usage Database Models
"""
import uuid
from typing import Optional
from datetime import datetime
from sqlalchemy import String, Integer, Boolean, ForeignKey, DateTime, Index, JSON, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, TimestampMixin


class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    
    # Provider-independent core fields
    provider: Mapped[str] = mapped_column(String(50), default="none", nullable=False)  # "none" (free), "razorpay", "dodo", or legacy "stripe"
    provider_customer_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    provider_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), default="inr", nullable=False)  # "inr" or "usd"
    billing_interval: Mapped[str] = mapped_column(String(20), default="month", nullable=False)  # "month" or "year"
    amount_cents: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # in smallest unit (cents/paise)

    # Stripe-specific identifiers (backward-compatible)
    stripe_customer_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, index=True, nullable=True)
    stripe_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, index=True, nullable=True)

    # Razorpay-specific identifiers
    razorpay_customer_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    razorpay_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    razorpay_plan_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    plan: Mapped[str] = mapped_column(String(50), default="free", nullable=False)  # free, basic, pro, agency
    status: Mapped[str] = mapped_column(String(50), default="active", nullable=False)  # active, trialing, past_due, canceled, unpaid, pending
    current_period_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_webhook_event_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_payment_succeeded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_subscriptions_provider_sub_id", "provider", "provider_subscription_id"),
        Index("ix_subscriptions_razorpay_sub_id", "razorpay_subscription_id"),
    )

    # Relationships
    organization: Mapped["Organization"] = relationship("Organization", back_populates="subscription")


class UsageRecord(Base, TimestampMixin):
    __tablename__ = "usage_records"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    period_month: Mapped[str] = mapped_column(String(7), nullable=False)  # Format: "2026-08"
    scans_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    monitored_sites_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    pdf_reports_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_requests_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    __table_args__ = (
        Index("ix_usage_org_period", "organization_id", "period_month", unique=True),
    )


class PaymentTransaction(Base, TimestampMixin):
    """
    Immutable payment and transaction audit ledger.
    Tracks charges, renewals, refunds, and failures independently of gateway dashboards.
    """
    __tablename__ = "payment_transactions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    organization_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # "stripe" or "razorpay"
    provider_payment_id: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    provider_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    provider_event_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # in smallest unit (paise/cents)
    currency: Mapped[str] = mapped_column(String(10), default="inr", nullable=False)  # "inr" or "usd"
    status: Mapped[str] = mapped_column(String(50), default="succeeded", nullable=False)  # "succeeded", "failed", "refunded"
    plan: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    billing_interval: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    payment_method: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    error_description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    refund_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    refund_amount: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gross_amount_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    tax_amount_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    discount_amount_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    net_amount_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    dispute_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    dispute_id: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    disputed_amount_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    payment_succeeded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)


class PaymentWebhookEvent(Base, TimestampMixin):
    """
    Persistent payment webhook ingestion and idempotency ledger.
    Guarantees unique (provider, provider_event_id) tracking, retry safety,
    out-of-order protection, and zero storage of raw card/secret payloads.
    """
    __tablename__ = "payment_webhook_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)  # "dodo", "razorpay", "stripe"
    provider_event_id: Mapped[str] = mapped_column(String(255), nullable=False)
    event_type: Mapped[str] = mapped_column(String(120), nullable=False)
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    provider_customer_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    provider_subscription_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    provider_payment_id: Mapped[Optional[str]] = mapped_column(String(100), index=True, nullable=True)
    processing_status: Mapped[str] = mapped_column(
        String(30),
        default="received",
        nullable=False,
        index=True,
    )  # "received", "processing", "processed", "ignored", "failed"
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    provider_event_created_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    processed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    last_error_code: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    safe_metadata: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    __table_args__ = (
        UniqueConstraint("provider", "provider_event_id", name="uq_payment_webhook_events_provider_event_id"),
    )

