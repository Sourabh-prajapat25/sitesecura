"""Add agency_partners and agency_partner_invitations tables for Phase 1D Partner Activation

Revision ID: 023_agency_partner_accounts_and_invitations
Revises: 022_agency_partner_applications
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "023_agency_partner_accounts_and_invitations"
down_revision = "022_agency_partner_applications"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    use_postgres = bind.dialect.name == "postgresql"
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres else sa.Uuid()
    now_default = sa.func.now()

    op.create_table(
        "agency_partners",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("partner_reference", sa.String(length=32), nullable=False),
        sa.Column(
            "application_id",
            uuid_type,
            sa.ForeignKey("agency_partner_applications.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), server_default="invited", nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "status IN ('invited', 'active', 'suspended', 'deactivated')",
            name="ck_agency_partner_status",
        ),
    )

    op.create_index("ix_agency_partners_partner_reference", "agency_partners", ["partner_reference"], unique=True)
    op.create_index("ix_agency_partners_application_id", "agency_partners", ["application_id"], unique=True)
    op.create_index("ix_agency_partners_user_id", "agency_partners", ["user_id"], unique=True)
    op.create_index("ix_agency_partners_status", "agency_partners", ["status"])

    op.create_table(
        "agency_partner_invitations",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column(
            "application_id",
            uuid_type,
            sa.ForeignKey("agency_partner_applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "partner_id",
            uuid_type,
            sa.ForeignKey("agency_partners.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("invited_email", sa.String(length=255), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_by_admin_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("resend_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'accepted', 'revoked', 'expired')",
            name="ck_agency_partner_inv_status",
        ),
    )

    op.create_index("ix_agency_partner_invitations_application_id", "agency_partner_invitations", ["application_id"])
    op.create_index("ix_agency_partner_invitations_partner_id", "agency_partner_invitations", ["partner_id"])
    op.create_index("ix_agency_partner_invitations_invited_email", "agency_partner_invitations", ["invited_email"])
    op.create_index(
        "ix_agency_partner_invitations_token_hash",
        "agency_partner_invitations",
        ["token_hash"],
        unique=True,
    )
    op.create_index("ix_agency_partner_invitations_status", "agency_partner_invitations", ["status"])
    op.create_index("ix_agency_partner_invitations_expires_at", "agency_partner_invitations", ["expires_at"])
    op.create_index(
        "ix_agency_partner_inv_app_created",
        "agency_partner_invitations",
        ["application_id", "created_at"],
    )
    op.create_index(
        "uq_agency_partner_invitations_pending_app",
        "agency_partner_invitations",
        ["application_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )


def downgrade() -> None:
    op.drop_index("uq_agency_partner_invitations_pending_app", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_inv_app_created", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_invitations_expires_at", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_invitations_status", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_invitations_token_hash", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_invitations_invited_email", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_invitations_partner_id", table_name="agency_partner_invitations")
    op.drop_index("ix_agency_partner_invitations_application_id", table_name="agency_partner_invitations")
    op.drop_table("agency_partner_invitations")

    op.drop_index("ix_agency_partners_status", table_name="agency_partners")
    op.drop_index("ix_agency_partners_user_id", table_name="agency_partners")
    op.drop_index("ix_agency_partners_application_id", table_name="agency_partners")
    op.drop_index("ix_agency_partners_partner_reference", table_name="agency_partners")
    op.drop_table("agency_partners")
