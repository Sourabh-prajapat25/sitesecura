"""Add monitoring_incidents, organization_invitations, and support_ticket_messages

Revision ID: 021_email6_incidents_invites_support
Revises: 020_email_delivery_ledger
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "021_email6_incidents_invites_support"
down_revision = "020_email_delivery_ledger"
branch_labels = None
depends_on = None


def _create_email6_schema(use_postgres_dialects: bool) -> None:
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres_dialects else sa.Uuid()
    now_default = sa.func.now()

    op.add_column(
        "monitoring",
        sa.Column("availability_status", sa.String(length=32), server_default="unknown", nullable=False),
    )
    op.add_column(
        "monitoring",
        sa.Column("consecutive_down_count", sa.Integer(), server_default="0", nullable=False),
    )

    op.create_table(
        "monitoring_incidents",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("website_id", uuid_type, sa.ForeignKey("websites.id", ondelete="CASCADE"), nullable=False),
        sa.Column("organization_id", uuid_type, sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="open", nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recovered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("opening_scan_id", uuid_type, sa.ForeignKey("scans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recovery_scan_id", uuid_type, sa.ForeignKey("scans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("opening_execution_id", uuid_type, nullable=True),
        sa.Column("recovery_execution_id", uuid_type, nullable=True),
        sa.Column("failure_count", sa.Integer(), server_default="1", nullable=False),
        sa.Column("failure_reason_code", sa.String(length=100), nullable=False),
        sa.Column("failure_summary", sa.Text(), nullable=False),
        sa.Column("down_notification_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recovery_notification_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint("status IN ('open', 'recovered')", name="ck_monitoring_incidents_status"),
        sa.CheckConstraint("failure_count >= 1", name="ck_monitoring_incidents_failure_count"),
    )
    op.create_index("ix_monitoring_incidents_website_id", "monitoring_incidents", ["website_id"])
    op.create_index("ix_monitoring_incidents_organization_id", "monitoring_incidents", ["organization_id"])
    op.create_index("ix_monitoring_incidents_website_status", "monitoring_incidents", ["website_id", "status"])
    op.create_index("ix_monitoring_incidents_org_opened", "monitoring_incidents", ["organization_id", "opened_at"])
    op.create_index(
        "uq_monitoring_incidents_one_open_per_website",
        "monitoring_incidents",
        ["website_id"],
        unique=True,
        postgresql_where=sa.text("status = 'open'"),
        sqlite_where=sa.text("status = 'open'"),
    )

    op.create_table(
        "organization_invitations",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("organization_id", uuid_type, sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("invited_email", sa.String(length=255), nullable=False),
        sa.Column("role", sa.String(length=50), server_default="member", nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("invited_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("accepted_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resend_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_organization_invitations_token_hash"),
        sa.CheckConstraint("role IN ('admin', 'member', 'viewer')", name="ck_org_invitations_role"),
        sa.CheckConstraint("status IN ('pending', 'accepted', 'revoked', 'expired')", name="ck_org_invitations_status"),
    )
    op.create_index("ix_organization_invitations_organization_id", "organization_invitations", ["organization_id"])
    op.create_index("ix_org_invitations_org_status", "organization_invitations", ["organization_id", "status"])
    op.create_index("ix_org_invitations_email_status", "organization_invitations", ["invited_email", "status"])
    op.create_index(
        "uq_org_invitations_pending_org_email",
        "organization_invitations",
        ["organization_id", "invited_email"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "support_ticket_messages",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("ticket_id", uuid_type, sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("author_type", sa.String(length=32), server_default="customer", nullable=False),
        sa.Column("visibility", sa.String(length=32), server_default="public", nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint("author_type IN ('customer', 'staff', 'system')", name="ck_support_ticket_messages_author_type"),
        sa.CheckConstraint("visibility IN ('public', 'internal')", name="ck_support_ticket_messages_visibility"),
    )
    op.create_index("ix_support_ticket_messages_ticket_id", "support_ticket_messages", ["ticket_id"])
    op.create_index("ix_support_ticket_messages_ticket_created", "support_ticket_messages", ["ticket_id", "created_at"])
    op.create_index(
        "ix_support_ticket_messages_ticket_vis_created",
        "support_ticket_messages",
        ["ticket_id", "visibility", "created_at"],
    )


def upgrade() -> None:
    context = op.get_context()
    if getattr(context, "as_sql", False):
        _create_email6_schema(use_postgres_dialects=True)
        return

    bind = op.get_bind()
    insp = sa.inspect(bind)
    tables = set(insp.get_table_names())
    is_pg = bind.dialect.name == "postgresql"
    uuid_type = postgresql.UUID(as_uuid=True) if is_pg else sa.Uuid()
    now_default = sa.func.now()

    if "monitoring" in tables:
        mon_cols = {c["name"] for c in insp.get_columns("monitoring")}
        if "availability_status" not in mon_cols:
            op.add_column(
                "monitoring",
                sa.Column("availability_status", sa.String(length=32), server_default="unknown", nullable=False),
            )
        if "consecutive_down_count" not in mon_cols:
            op.add_column(
                "monitoring",
                sa.Column("consecutive_down_count", sa.Integer(), server_default="0", nullable=False),
            )

    if "monitoring_incidents" not in tables:
        op.create_table(
            "monitoring_incidents",
            sa.Column("id", uuid_type, primary_key=True),
            sa.Column("website_id", uuid_type, sa.ForeignKey("websites.id", ondelete="CASCADE"), nullable=False),
            sa.Column("organization_id", uuid_type, sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("status", sa.String(length=32), server_default="open", nullable=False),
            sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("recovered_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("opening_scan_id", uuid_type, sa.ForeignKey("scans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("recovery_scan_id", uuid_type, sa.ForeignKey("scans.id", ondelete="SET NULL"), nullable=True),
            sa.Column("opening_execution_id", uuid_type, nullable=True),
            sa.Column("recovery_execution_id", uuid_type, nullable=True),
            sa.Column("failure_count", sa.Integer(), server_default="1", nullable=False),
            sa.Column("failure_reason_code", sa.String(length=100), nullable=False),
            sa.Column("failure_summary", sa.Text(), nullable=False),
            sa.Column("down_notification_sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("recovery_notification_sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.CheckConstraint("status IN ('open', 'recovered')", name="ck_monitoring_incidents_status"),
            sa.CheckConstraint("failure_count >= 1", name="ck_monitoring_incidents_failure_count"),
        )
        op.create_index("ix_monitoring_incidents_website_id", "monitoring_incidents", ["website_id"])
        op.create_index("ix_monitoring_incidents_organization_id", "monitoring_incidents", ["organization_id"])
        op.create_index("ix_monitoring_incidents_website_status", "monitoring_incidents", ["website_id", "status"])
        op.create_index("ix_monitoring_incidents_org_opened", "monitoring_incidents", ["organization_id", "opened_at"])
        op.create_index(
            "uq_monitoring_incidents_one_open_per_website",
            "monitoring_incidents",
            ["website_id"],
            unique=True,
            postgresql_where=sa.text("status = 'open'"),
            sqlite_where=sa.text("status = 'open'"),
        )

    if "organization_invitations" not in tables:
        op.create_table(
            "organization_invitations",
            sa.Column("id", uuid_type, primary_key=True),
            sa.Column("organization_id", uuid_type, sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
            sa.Column("invited_email", sa.String(length=255), nullable=False),
            sa.Column("role", sa.String(length=50), server_default="member", nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
            sa.Column("invited_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("accepted_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("resend_count", sa.Integer(), server_default="0", nullable=False),
            sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.UniqueConstraint("token_hash", name="uq_organization_invitations_token_hash"),
            sa.CheckConstraint("role IN ('admin', 'member', 'viewer')", name="ck_org_invitations_role"),
            sa.CheckConstraint("status IN ('pending', 'accepted', 'revoked', 'expired')", name="ck_org_invitations_status"),
        )
        op.create_index("ix_organization_invitations_organization_id", "organization_invitations", ["organization_id"])
        op.create_index("ix_org_invitations_org_status", "organization_invitations", ["organization_id", "status"])
        op.create_index("ix_org_invitations_email_status", "organization_invitations", ["invited_email", "status"])
        op.create_index(
            "uq_org_invitations_pending_org_email",
            "organization_invitations",
            ["organization_id", "invited_email"],
            unique=True,
            postgresql_where=sa.text("status = 'pending'"),
            sqlite_where=sa.text("status = 'pending'"),
        )

    if "support_ticket_messages" not in tables:
        op.create_table(
            "support_ticket_messages",
            sa.Column("id", uuid_type, primary_key=True),
            sa.Column("ticket_id", uuid_type, sa.ForeignKey("support_tickets.id", ondelete="CASCADE"), nullable=False),
            sa.Column("author_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
            sa.Column("author_type", sa.String(length=32), server_default="customer", nullable=False),
            sa.Column("visibility", sa.String(length=32), server_default="public", nullable=False),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
            sa.CheckConstraint("author_type IN ('customer', 'staff', 'system')", name="ck_support_ticket_messages_author_type"),
            sa.CheckConstraint("visibility IN ('public', 'internal')", name="ck_support_ticket_messages_visibility"),
        )
        op.create_index("ix_support_ticket_messages_ticket_id", "support_ticket_messages", ["ticket_id"])
        op.create_index("ix_support_ticket_messages_ticket_created", "support_ticket_messages", ["ticket_id", "created_at"])
        op.create_index(
            "ix_support_ticket_messages_ticket_vis_created",
            "support_ticket_messages",
            ["ticket_id", "visibility", "created_at"],
        )


def downgrade() -> None:
    context = op.get_context()
    as_sql = bool(getattr(context, "as_sql", False))
    tables = set()
    mon_cols = set()
    if not as_sql:
        bind = op.get_bind()
        insp = sa.inspect(bind)
        tables = set(insp.get_table_names())
        if "monitoring" in tables:
            mon_cols = {c["name"] for c in insp.get_columns("monitoring")}

    if as_sql or "support_ticket_messages" in tables:
        op.drop_index("ix_support_ticket_messages_ticket_vis_created", table_name="support_ticket_messages")
        op.drop_index("ix_support_ticket_messages_ticket_created", table_name="support_ticket_messages")
        op.drop_index("ix_support_ticket_messages_ticket_id", table_name="support_ticket_messages")
        op.drop_table("support_ticket_messages")

    if as_sql or "organization_invitations" in tables:
        op.drop_index("uq_org_invitations_pending_org_email", table_name="organization_invitations")
        op.drop_index("ix_org_invitations_email_status", table_name="organization_invitations")
        op.drop_index("ix_org_invitations_org_status", table_name="organization_invitations")
        op.drop_index("ix_organization_invitations_organization_id", table_name="organization_invitations")
        op.drop_table("organization_invitations")

    if as_sql or "monitoring_incidents" in tables:
        op.drop_index("uq_monitoring_incidents_one_open_per_website", table_name="monitoring_incidents")
        op.drop_index("ix_monitoring_incidents_org_opened", table_name="monitoring_incidents")
        op.drop_index("ix_monitoring_incidents_website_status", table_name="monitoring_incidents")
        op.drop_index("ix_monitoring_incidents_organization_id", table_name="monitoring_incidents")
        op.drop_index("ix_monitoring_incidents_website_id", table_name="monitoring_incidents")
        op.drop_table("monitoring_incidents")

    if as_sql or "consecutive_down_count" in mon_cols:
        op.drop_column("monitoring", "consecutive_down_count")
    if as_sql or "availability_status" in mon_cols:
        op.drop_column("monitoring", "availability_status")
