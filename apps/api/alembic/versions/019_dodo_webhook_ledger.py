"""Add payment_webhook_events ledger and subscription event precedence fields

Revision ID: 019_dodo_webhook_ledger
Revises: 018_nullable_ai_gen_website
Create Date: 2026-12-07 15:05:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "019_dodo_webhook_ledger"
down_revision: Union[str, None] = "018_nullable_ai_gen_website"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.add_column("subscriptions", sa.Column("last_webhook_event_at", sa.DateTime(timezone=True), nullable=True))
        op.add_column("subscriptions", sa.Column("last_payment_succeeded_at", sa.DateTime(timezone=True), nullable=True))
        op.create_table(
            "payment_webhook_events",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("provider", sa.String(length=50), nullable=False),
            sa.Column("provider_event_id", sa.String(length=255), nullable=False),
            sa.Column("event_type", sa.String(length=120), nullable=False),
            sa.Column(
                "organization_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("organizations.id", ondelete="SET NULL"),
                nullable=True,
                index=True,
            ),
            sa.Column("provider_customer_id", sa.String(length=100), nullable=True, index=True),
            sa.Column("provider_subscription_id", sa.String(length=100), nullable=True, index=True),
            sa.Column("provider_payment_id", sa.String(length=100), nullable=True, index=True),
            sa.Column("processing_status", sa.String(length=30), server_default="received", nullable=False, index=True),
            sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("provider_event_created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("attempt_count", sa.Integer(), server_default="1", nullable=False),
            sa.Column("last_error_code", sa.String(length=100), nullable=True),
            sa.Column("safe_metadata", postgresql.JSON(astext_type=sa.Text()), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.UniqueConstraint("provider", "provider_event_id", name="uq_payment_webhook_events_provider_event_id"),
        )
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()

    if "subscriptions" in tables:
        sub_cols = {c["name"] for c in insp.get_columns("subscriptions")}
        if "last_webhook_event_at" not in sub_cols:
            op.add_column("subscriptions", sa.Column("last_webhook_event_at", sa.DateTime(timezone=True), nullable=True))
        if "last_payment_succeeded_at" not in sub_cols:
            op.add_column("subscriptions", sa.Column("last_payment_succeeded_at", sa.DateTime(timezone=True), nullable=True))

    if "payment_webhook_events" not in tables:
        op.create_table(
            "payment_webhook_events",
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("provider", sa.String(length=50), nullable=False),
            sa.Column("provider_event_id", sa.String(length=255), nullable=False),
            sa.Column("event_type", sa.String(length=120), nullable=False),
            sa.Column(
                "organization_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("organizations.id", ondelete="SET NULL"),
                nullable=True,
            ),
            sa.Column("provider_customer_id", sa.String(length=100), nullable=True),
            sa.Column("provider_subscription_id", sa.String(length=100), nullable=True),
            sa.Column("provider_payment_id", sa.String(length=100), nullable=True),
            sa.Column("processing_status", sa.String(length=30), server_default="received", nullable=False),
            sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("provider_event_created_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("attempt_count", sa.Integer(), server_default="1", nullable=False),
            sa.Column("last_error_code", sa.String(length=100), nullable=True),
            sa.Column("safe_metadata", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("provider", "provider_event_id", name="uq_payment_webhook_events_provider_event_id"),
        )
        op.create_index("ix_payment_webhook_events_organization_id", "payment_webhook_events", ["organization_id"])
        op.create_index("ix_payment_webhook_events_provider_customer_id", "payment_webhook_events", ["provider_customer_id"])
        op.create_index("ix_payment_webhook_events_provider_subscription_id", "payment_webhook_events", ["provider_subscription_id"])
        op.create_index("ix_payment_webhook_events_provider_payment_id", "payment_webhook_events", ["provider_payment_id"])
        op.create_index("ix_payment_webhook_events_processing_status", "payment_webhook_events", ["processing_status"])


def downgrade() -> None:
    """Drops webhook ledger and subscription timestamp precedence columns (drops historical webhook audit rows)."""
    context = op.get_context()
    if getattr(context, "as_sql", False):
        op.drop_table("payment_webhook_events")
        op.drop_column("subscriptions", "last_payment_succeeded_at")
        op.drop_column("subscriptions", "last_webhook_event_at")
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = insp.get_table_names()

    if "payment_webhook_events" in tables:
        for idx_name in (
            "ix_payment_webhook_events_processing_status",
            "ix_payment_webhook_events_provider_payment_id",
            "ix_payment_webhook_events_provider_subscription_id",
            "ix_payment_webhook_events_provider_customer_id",
            "ix_payment_webhook_events_organization_id",
        ):
            existing_idxs = {i["name"] for i in insp.get_indexes("payment_webhook_events")}
            if idx_name in existing_idxs:
                op.drop_index(idx_name, table_name="payment_webhook_events")
        op.drop_table("payment_webhook_events")

    if "subscriptions" in tables:
        sub_cols = {c["name"] for c in insp.get_columns("subscriptions")}
        if bind.dialect.name == "sqlite":
            with op.batch_alter_table("subscriptions") as batch_op:
                if "last_payment_succeeded_at" in sub_cols:
                    batch_op.drop_column("last_payment_succeeded_at")
                if "last_webhook_event_at" in sub_cols:
                    batch_op.drop_column("last_webhook_event_at")
        else:
            if "last_payment_succeeded_at" in sub_cols:
                op.drop_column("subscriptions", "last_payment_succeeded_at")
            if "last_webhook_event_at" in sub_cols:
                op.drop_column("subscriptions", "last_webhook_event_at")
