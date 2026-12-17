"""Add agency_partner_referrals, confirmations, and attributions tables (Phase 1E)

Revision ID: 024_agency_partner_referrals_and_attributions
Revises: 023_agency_partner_accounts_and_invitations
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "024_agency_partner_referrals_and_attributions"
down_revision = "023_agency_partner_accounts_and_invitations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    use_postgres = bind.dialect.name == "postgresql"
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres else sa.Uuid()
    now_default = sa.func.now()

    op.create_table(
        "agency_partner_referrals",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("referral_reference", sa.String(length=32), nullable=False),
        sa.Column(
            "partner_id",
            uuid_type,
            sa.ForeignKey("agency_partners.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("customer_business_name", sa.String(length=200), nullable=False),
        sa.Column("customer_contact_name", sa.String(length=150), nullable=False),
        sa.Column("customer_email_normalized", sa.String(length=255), nullable=False),
        sa.Column("submitted_website_url", sa.String(length=500), nullable=False),
        sa.Column("normalized_website_domain", sa.String(length=255), nullable=False),
        sa.Column("business_type", sa.String(length=80), nullable=True),
        sa.Column("estimated_website_count", sa.String(length=32), nullable=True),
        sa.Column("relationship_description", sa.Text(), nullable=False),
        sa.Column("additional_context", sa.Text(), nullable=True),
        sa.Column("partner_consent_confirmed", sa.Boolean(), nullable=False),
        sa.Column(
            "status",
            sa.String(length=40),
            server_default="awaiting_customer_confirmation",
            nullable=False,
        ),
        sa.Column(
            "selected_organization_id",
            uuid_type,
            sa.ForeignKey("organizations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "customer_user_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("customer_confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("customer_declined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("admin_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "reviewed_by_admin_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("customer_visible_rejection_reason", sa.String(length=500), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "status IN ('awaiting_customer_confirmation', 'customer_confirmed', 'under_review', "
            "'approved', 'rejected', 'declined', 'expired', 'withdrawn')",
            name="ck_agency_partner_ref_status",
        ),
    )

    op.create_index("ix_apr_referral_reference", "agency_partner_referrals", ["referral_reference"], unique=True)
    op.create_index("ix_apr_partner_id", "agency_partner_referrals", ["partner_id"])
    op.create_index("ix_apr_customer_email", "agency_partner_referrals", ["customer_email_normalized"])
    op.create_index("ix_apr_website_domain", "agency_partner_referrals", ["normalized_website_domain"])
    op.create_index("ix_apr_status", "agency_partner_referrals", ["status"])
    op.create_index("ix_apr_selected_org_id", "agency_partner_referrals", ["selected_organization_id"])
    op.create_index("ix_apr_customer_user_id", "agency_partner_referrals", ["customer_user_id"])
    op.create_index("ix_apr_expires_at", "agency_partner_referrals", ["expires_at"])
    op.create_index("ix_apr_partner_created", "agency_partner_referrals", ["partner_id", "created_at"])
    op.create_index("ix_apr_status_created", "agency_partner_referrals", ["status", "created_at"])
    op.create_index("ix_apr_partner_domain", "agency_partner_referrals", ["partner_id", "normalized_website_domain"])

    op.create_table(
        "agency_partner_referral_confirmations",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column(
            "referral_id",
            uuid_type,
            sa.ForeignKey("agency_partner_referrals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("invited_email_normalized", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("declined_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resend_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'confirmed', 'declined', 'revoked', 'expired')",
            name="ck_agency_partner_ref_conf_status",
        ),
    )

    op.create_index("ix_aprc_referral_id", "agency_partner_referral_confirmations", ["referral_id"])
    op.create_index("ix_aprc_token_hash", "agency_partner_referral_confirmations", ["token_hash"], unique=True)
    op.create_index("ix_aprc_invited_email", "agency_partner_referral_confirmations", ["invited_email_normalized"])
    op.create_index("ix_aprc_status", "agency_partner_referral_confirmations", ["status"])
    op.create_index("ix_aprc_expires_at", "agency_partner_referral_confirmations", ["expires_at"])
    op.create_index(
        "uq_partner_ref_conf_pending",
        "agency_partner_referral_confirmations",
        ["referral_id"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "agency_partner_attributions",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column(
            "partner_id",
            uuid_type,
            sa.ForeignKey("agency_partners.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            uuid_type,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "referral_id",
            uuid_type,
            sa.ForeignKey("agency_partner_referrals.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "customer_user_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), server_default="active", nullable=False),
        sa.Column("attributed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "status IN ('active', 'revoked')",
            name="ck_agency_partner_attr_status",
        ),
    )

    op.create_index("ix_apa_partner_id", "agency_partner_attributions", ["partner_id"])
    op.create_index("ix_apa_org_id", "agency_partner_attributions", ["organization_id"])
    op.create_index("ix_apa_referral_id", "agency_partner_attributions", ["referral_id"], unique=True)
    op.create_index("ix_apa_customer_user_id", "agency_partner_attributions", ["customer_user_id"])
    op.create_index("ix_apa_status", "agency_partner_attributions", ["status"])
    op.create_index(
        "uq_partner_attr_active_org",
        "agency_partner_attributions",
        ["organization_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
        sqlite_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("uq_partner_attr_active_org", table_name="agency_partner_attributions")
    op.drop_index("ix_apa_status", table_name="agency_partner_attributions")
    op.drop_index("ix_apa_customer_user_id", table_name="agency_partner_attributions")
    op.drop_index("ix_apa_referral_id", table_name="agency_partner_attributions")
    op.drop_index("ix_apa_org_id", table_name="agency_partner_attributions")
    op.drop_index("ix_apa_partner_id", table_name="agency_partner_attributions")
    op.drop_table("agency_partner_attributions")

    op.drop_index("uq_partner_ref_conf_pending", table_name="agency_partner_referral_confirmations")
    op.drop_index("ix_aprc_expires_at", table_name="agency_partner_referral_confirmations")
    op.drop_index("ix_aprc_status", table_name="agency_partner_referral_confirmations")
    op.drop_index("ix_aprc_invited_email", table_name="agency_partner_referral_confirmations")
    op.drop_index("ix_aprc_token_hash", table_name="agency_partner_referral_confirmations")
    op.drop_index("ix_aprc_referral_id", table_name="agency_partner_referral_confirmations")
    op.drop_table("agency_partner_referral_confirmations")

    op.drop_index("ix_apr_partner_domain", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_status_created", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_partner_created", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_expires_at", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_customer_user_id", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_selected_org_id", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_status", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_website_domain", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_customer_email", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_partner_id", table_name="agency_partner_referrals")
    op.drop_index("ix_apr_referral_reference", table_name="agency_partner_referrals")
    op.drop_table("agency_partner_referrals")
