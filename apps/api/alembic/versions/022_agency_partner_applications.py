"""Add agency_partner_applications table for Phase 1B Partner Intake

Revision ID: 022_agency_partner_applications
Revises: 021_email6_incidents_invites_support
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "022_agency_partner_applications"
down_revision = "021_email6_incidents_invites_support"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    use_postgres = bind.dialect.name == "postgresql"
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres else sa.Uuid()
    json_type = postgresql.JSONB(astext_type=sa.Text()) if use_postgres else sa.JSON()
    now_default = sa.func.now()

    op.create_table(
        "agency_partner_applications",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("application_reference", sa.String(length=32), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("business_email", sa.String(length=255), nullable=False),
        sa.Column("phone_country_code", sa.String(length=10), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=False),
        sa.Column("country", sa.String(length=100), nullable=False),
        sa.Column("business_name", sa.String(length=200), nullable=False),
        sa.Column("website_url", sa.String(length=500), nullable=True),
        sa.Column("business_type", sa.String(length=80), nullable=False),
        sa.Column("city", sa.String(length=120), nullable=False),
        sa.Column("region", sa.String(length=120), nullable=False),
        sa.Column("social_profile_url", sa.String(length=500), nullable=True),
        sa.Column("client_website_count", sa.String(length=32), nullable=False),
        sa.Column("client_categories", json_type, server_default=sa.text("'[]'") if not use_postgres else sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("current_security_approach", sa.String(length=100), nullable=True),
        sa.Column("partnership_interests", json_type, server_default=sa.text("'[]'") if not use_postgres else sa.text("'[]'::jsonb"), nullable=False),
        sa.Column("business_description", sa.Text(), nullable=False),
        sa.Column("submission_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), server_default="pending", nullable=False),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("reviewed_by", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'under_review', 'approved', 'rejected', 'withdrawn')",
            name="ck_agency_partner_app_status",
        ),
    )

    op.create_index(
        "ix_agency_partner_applications_application_reference",
        "agency_partner_applications",
        ["application_reference"],
        unique=True,
    )
    op.create_index(
        "ix_agency_partner_applications_business_email",
        "agency_partner_applications",
        ["business_email"],
    )
    op.create_index(
        "ix_agency_partner_applications_country",
        "agency_partner_applications",
        ["country"],
    )
    op.create_index(
        "ix_agency_partner_applications_business_type",
        "agency_partner_applications",
        ["business_type"],
    )
    op.create_index(
        "ix_agency_partner_applications_submission_fingerprint",
        "agency_partner_applications",
        ["submission_fingerprint"],
    )
    op.create_index(
        "ix_agency_partner_applications_status",
        "agency_partner_applications",
        ["status"],
    )
    op.create_index(
        "ix_agency_partner_app_email_created",
        "agency_partner_applications",
        ["business_email", "created_at"],
    )
    op.create_index(
        "ix_agency_partner_app_status_created",
        "agency_partner_applications",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_agency_partner_app_status_created", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_app_email_created", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_applications_status", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_applications_submission_fingerprint", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_applications_business_type", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_applications_country", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_applications_business_email", table_name="agency_partner_applications")
    op.drop_index("ix_agency_partner_applications_application_reference", table_name="agency_partner_applications")
    op.drop_table("agency_partner_applications")
