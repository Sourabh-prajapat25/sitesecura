"""Add email_deliveries, email_suppressions, and email_webhook_events ledger tables

Revision ID: 020_email_delivery_ledger
Revises: 019_dodo_webhook_ledger
Create Date: 2026-12-09 00:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "020_email_delivery_ledger"
down_revision: Union[str, None] = "019_dodo_webhook_ledger"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _create_email_ledger_tables(use_postgres_dialects: bool) -> None:
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres_dialects else sa.Uuid()
    json_type = postgresql.JSON(astext_type=sa.Text()) if use_postgres_dialects else sa.JSON()
    now_default = sa.text("now()") if use_postgres_dialects else sa.func.now()

    op.create_table(
        "email_deliveries",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column(
            "organization_id",
            uuid_type,
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("recipient_email", sa.String(length=255), nullable=False),
        sa.Column("recipient_hash", sa.String(length=64), nullable=False),
        sa.Column("provider", sa.String(length=50), server_default="resend", nullable=False),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("idempotency_key", sa.String(length=256), nullable=False),
        sa.Column("template_id", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=50), server_default="transactional", nullable=False),
        sa.Column("status", sa.String(length=30), server_default="pending", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("is_retryable_failure", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
        sa.Column("last_error_message", sa.String(length=500), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bounced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("complained_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.UniqueConstraint("idempotency_key", name="uq_email_deliveries_idempotency_key"),
        sa.UniqueConstraint("provider", "provider_message_id", name="uq_email_deliveries_provider_message_id"),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'sent', 'delivered', 'bounced', 'complained', 'failed', 'cancelled')",
            name="ck_email_deliveries_status",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_email_deliveries_attempt_count_nonneg"),
    )
    op.create_index("ix_email_deliveries_organization_id", "email_deliveries", ["organization_id"])
    op.create_index("ix_email_deliveries_user_id", "email_deliveries", ["user_id"])
    op.create_index("ix_email_deliveries_recipient_hash", "email_deliveries", ["recipient_hash"])
    op.create_index("ix_email_deliveries_template_id", "email_deliveries", ["template_id"])
    op.create_index("ix_email_deliveries_category", "email_deliveries", ["category"])
    op.create_index("ix_email_deliveries_status", "email_deliveries", ["status"])
    op.create_index("ix_email_deliveries_org_created", "email_deliveries", ["organization_id", "created_at"])
    op.create_index("ix_email_deliveries_org_status", "email_deliveries", ["organization_id", "status"])
    op.create_index("ix_email_deliveries_recipient_status", "email_deliveries", ["recipient_hash", "status"])
    op.create_index("ix_email_deliveries_provider_msg", "email_deliveries", ["provider", "provider_message_id"])

    op.create_table(
        "email_suppressions",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("email_hash", sa.String(length=64), nullable=False),
        sa.Column("recipient_email", sa.String(length=255), nullable=True),
        sa.Column("suppression_type", sa.String(length=50), nullable=False),
        sa.Column("source", sa.String(length=50), nullable=False),
        sa.Column("provider", sa.String(length=50), server_default="resend", nullable=False),
        sa.Column("provider_event_id", sa.String(length=255), nullable=True),
        sa.Column("reason_code", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.UniqueConstraint("email_hash", "suppression_type", name="uq_email_suppressions_email_hash_type"),
        sa.CheckConstraint(
            "suppression_type IN ('hard_bounce', 'soft_bounce', 'complaint', 'manual', 'invalid_recipient', 'unsubscribe')",
            name="ck_email_suppressions_type",
        ),
    )
    op.create_index("ix_email_suppressions_email_hash", "email_suppressions", ["email_hash"])
    op.create_index("ix_email_suppressions_suppression_type", "email_suppressions", ["suppression_type"])
    op.create_index("ix_email_suppressions_is_active", "email_suppressions", ["is_active"])
    op.create_index("ix_email_suppressions_hash_active", "email_suppressions", ["email_hash", "is_active"])

    op.create_table(
        "email_webhook_events",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("provider", sa.String(length=50), server_default="resend", nullable=False),
        sa.Column("provider_event_id", sa.String(length=255), nullable=False),
        sa.Column("event_type", sa.String(length=120), nullable=False),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column(
            "delivery_id",
            uuid_type,
            sa.ForeignKey("email_deliveries.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("processing_status", sa.String(length=30), server_default="received", nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_error_code", sa.String(length=100), nullable=True),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("payload", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.UniqueConstraint("provider", "provider_event_id", name="uq_email_webhook_events_provider_event_id"),
        sa.CheckConstraint(
            "processing_status IN ('received', 'processing', 'processed', 'ignored', 'failed')",
            name="ck_email_webhook_events_status",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_email_webhook_events_attempt_count_nonneg"),
    )
    op.create_index("ix_email_webhook_events_event_type", "email_webhook_events", ["event_type"])
    op.create_index("ix_email_webhook_events_provider_message_id", "email_webhook_events", ["provider_message_id"])
    op.create_index("ix_email_webhook_events_delivery_id", "email_webhook_events", ["delivery_id"])
    op.create_index("ix_email_webhook_events_processing_status", "email_webhook_events", ["processing_status"])
    op.create_index("ix_email_webhook_events_status_created", "email_webhook_events", ["processing_status", "created_at"])
    op.create_index("ix_email_webhook_events_msg_type", "email_webhook_events", ["provider_message_id", "event_type"])


def upgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        _create_email_ledger_tables(use_postgres_dialects=True)
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())
    is_pg = bind.dialect.name == "postgresql"

    if "email_deliveries" not in tables:
        uuid_type = postgresql.UUID(as_uuid=True) if is_pg else sa.Uuid()
        json_type = postgresql.JSON(astext_type=sa.Text()) if is_pg else sa.JSON()
        now_default = sa.func.now()

        op.create_table(
            "email_deliveries",
            sa.Column("id", uuid_type, primary_key=True),
            sa.Column("organization_id", uuid_type, sa.ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True),
            sa.Column("user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("recipient_email", sa.String(length=255), nullable=False),
            sa.Column("recipient_hash", sa.String(length=64), nullable=False),
            sa.Column("provider", sa.String(length=50), server_default="resend", nullable=False),
            sa.Column("provider_message_id", sa.String(length=255), nullable=True),
            sa.Column("idempotency_key", sa.String(length=256), nullable=False),
            sa.Column("template_id", sa.String(length=64), nullable=True),
            sa.Column("category", sa.String(length=50), server_default="transactional", nullable=False),
            sa.Column("status", sa.String(length=30), server_default="pending", nullable=False),
            sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("is_retryable_failure", sa.Boolean(), server_default=sa.text("false"), nullable=False),
            sa.Column("last_error_code", sa.String(length=100), nullable=True),
            sa.Column("last_error_message", sa.String(length=500), nullable=True),
            sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("bounced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("complained_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("failed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("metadata", json_type, nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.UniqueConstraint("idempotency_key", name="uq_email_deliveries_idempotency_key"),
            sa.UniqueConstraint("provider", "provider_message_id", name="uq_email_deliveries_provider_message_id"),
            sa.CheckConstraint(
                "status IN ('pending', 'processing', 'sent', 'delivered', 'bounced', 'complained', 'failed', 'cancelled')",
                name="ck_email_deliveries_status",
            ),
            sa.CheckConstraint("attempt_count >= 0", name="ck_email_deliveries_attempt_count_nonneg"),
        )
        op.create_index("ix_email_deliveries_organization_id", "email_deliveries", ["organization_id"])
        op.create_index("ix_email_deliveries_user_id", "email_deliveries", ["user_id"])
        op.create_index("ix_email_deliveries_recipient_hash", "email_deliveries", ["recipient_hash"])
        op.create_index("ix_email_deliveries_template_id", "email_deliveries", ["template_id"])
        op.create_index("ix_email_deliveries_category", "email_deliveries", ["category"])
        op.create_index("ix_email_deliveries_status", "email_deliveries", ["status"])
        op.create_index("ix_email_deliveries_org_created", "email_deliveries", ["organization_id", "created_at"])
        op.create_index("ix_email_deliveries_org_status", "email_deliveries", ["organization_id", "status"])
        op.create_index("ix_email_deliveries_recipient_status", "email_deliveries", ["recipient_hash", "status"])
        op.create_index("ix_email_deliveries_provider_msg", "email_deliveries", ["provider", "provider_message_id"])

    if "email_suppressions" not in tables:
        uuid_type = postgresql.UUID(as_uuid=True) if is_pg else sa.Uuid()
        json_type = postgresql.JSON(astext_type=sa.Text()) if is_pg else sa.JSON()
        now_default = sa.func.now()

        op.create_table(
            "email_suppressions",
            sa.Column("id", uuid_type, primary_key=True),
            sa.Column("email_hash", sa.String(length=64), nullable=False),
            sa.Column("recipient_email", sa.String(length=255), nullable=True),
            sa.Column("suppression_type", sa.String(length=50), nullable=False),
            sa.Column("source", sa.String(length=50), nullable=False),
            sa.Column("provider", sa.String(length=50), server_default="resend", nullable=False),
            sa.Column("provider_event_id", sa.String(length=255), nullable=True),
            sa.Column("reason_code", sa.String(length=100), nullable=True),
            sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("metadata", json_type, nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.UniqueConstraint("email_hash", "suppression_type", name="uq_email_suppressions_email_hash_type"),
            sa.CheckConstraint(
                "suppression_type IN ('hard_bounce', 'soft_bounce', 'complaint', 'manual', 'invalid_recipient', 'unsubscribe')",
                name="ck_email_suppressions_type",
            ),
        )
        op.create_index("ix_email_suppressions_email_hash", "email_suppressions", ["email_hash"])
        op.create_index("ix_email_suppressions_suppression_type", "email_suppressions", ["suppression_type"])
        op.create_index("ix_email_suppressions_is_active", "email_suppressions", ["is_active"])
        op.create_index("ix_email_suppressions_hash_active", "email_suppressions", ["email_hash", "is_active"])

    if "email_webhook_events" not in tables:
        uuid_type = postgresql.UUID(as_uuid=True) if is_pg else sa.Uuid()
        json_type = postgresql.JSON(astext_type=sa.Text()) if is_pg else sa.JSON()
        now_default = sa.func.now()

        op.create_table(
            "email_webhook_events",
            sa.Column("id", uuid_type, primary_key=True),
            sa.Column("provider", sa.String(length=50), server_default="resend", nullable=False),
            sa.Column("provider_event_id", sa.String(length=255), nullable=False),
            sa.Column("event_type", sa.String(length=120), nullable=False),
            sa.Column("provider_message_id", sa.String(length=255), nullable=True),
            sa.Column("delivery_id", uuid_type, sa.ForeignKey("email_deliveries.id", ondelete="SET NULL"), nullable=True),
            sa.Column("processing_status", sa.String(length=30), server_default="received", nullable=False),
            sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("last_error_code", sa.String(length=100), nullable=True),
            sa.Column("payload_hash", sa.String(length=64), nullable=False),
            sa.Column("payload", json_type, nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.UniqueConstraint("provider", "provider_event_id", name="uq_email_webhook_events_provider_event_id"),
            sa.CheckConstraint(
                "processing_status IN ('received', 'processing', 'processed', 'ignored', 'failed')",
                name="ck_email_webhook_events_status",
            ),
            sa.CheckConstraint("attempt_count >= 0", name="ck_email_webhook_events_attempt_count_nonneg"),
        )
        op.create_index("ix_email_webhook_events_event_type", "email_webhook_events", ["event_type"])
        op.create_index("ix_email_webhook_events_provider_message_id", "email_webhook_events", ["provider_message_id"])
        op.create_index("ix_email_webhook_events_delivery_id", "email_webhook_events", ["delivery_id"])
        op.create_index("ix_email_webhook_events_processing_status", "email_webhook_events", ["processing_status"])
        op.create_index("ix_email_webhook_events_status_created", "email_webhook_events", ["processing_status", "created_at"])
        op.create_index("ix_email_webhook_events_msg_type", "email_webhook_events", ["provider_message_id", "event_type"])


def downgrade() -> None:
    """Drops email_webhook_events, email_suppressions, and email_deliveries (removes historical audit records)."""
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.drop_table("email_webhook_events")
        op.drop_table("email_suppressions")
        op.drop_table("email_deliveries")
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())

    if "email_webhook_events" in tables:
        existing = {i["name"] for i in insp.get_indexes("email_webhook_events")}
        for idx_name in (
            "ix_email_webhook_events_msg_type",
            "ix_email_webhook_events_status_created",
            "ix_email_webhook_events_processing_status",
            "ix_email_webhook_events_delivery_id",
            "ix_email_webhook_events_provider_message_id",
            "ix_email_webhook_events_event_type",
        ):
            if idx_name in existing:
                op.drop_index(idx_name, table_name="email_webhook_events")
        op.drop_table("email_webhook_events")

    if "email_suppressions" in tables:
        existing = {i["name"] for i in insp.get_indexes("email_suppressions")}
        for idx_name in (
            "ix_email_suppressions_hash_active",
            "ix_email_suppressions_is_active",
            "ix_email_suppressions_suppression_type",
            "ix_email_suppressions_email_hash",
        ):
            if idx_name in existing:
                op.drop_index(idx_name, table_name="email_suppressions")
        op.drop_table("email_suppressions")

    if "email_deliveries" in tables:
        existing = {i["name"] for i in insp.get_indexes("email_deliveries")}
        for idx_name in (
            "ix_email_deliveries_provider_msg",
            "ix_email_deliveries_recipient_status",
            "ix_email_deliveries_org_status",
            "ix_email_deliveries_org_created",
            "ix_email_deliveries_status",
            "ix_email_deliveries_category",
            "ix_email_deliveries_template_id",
            "ix_email_deliveries_recipient_hash",
            "ix_email_deliveries_user_id",
            "ix_email_deliveries_organization_id",
        ):
            if idx_name in existing:
                op.drop_index(idx_name, table_name="email_deliveries")
        op.drop_table("email_deliveries")
