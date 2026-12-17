"""Make agency_partner_applications.business_description nullable (Phase 1K)

Revision ID: 027_nullable_partner_business_description
Revises: 026_agency_partner_payouts
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa


revision = "027_nullable_partner_business_description"
down_revision = "026_agency_partner_payouts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("agency_partner_applications") as batch_op:
        batch_op.alter_column(
            "business_description",
            existing_type=sa.Text(),
            nullable=True,
        )


def downgrade() -> None:
    op.execute(
        "UPDATE agency_partner_applications SET business_description = '' "
        "WHERE business_description IS NULL"
    )
    with op.batch_alter_table("agency_partner_applications") as batch_op:
        batch_op.alter_column(
            "business_description",
            existing_type=sa.Text(),
            nullable=False,
        )
