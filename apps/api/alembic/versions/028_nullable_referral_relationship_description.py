"""Make agency_partner_referrals.relationship_description nullable (Phase 1O)

Revision ID: 028_nullable_referral_relationship_description
Revises: 027_nullable_partner_business_description
Create Date: 2026-12-14
"""
from alembic import op
import sqlalchemy as sa


revision = "028_nullable_referral_relationship_description"
down_revision = "027_nullable_partner_business_description"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("agency_partner_referrals") as batch_op:
        batch_op.alter_column(
            "relationship_description",
            existing_type=sa.Text(),
            nullable=True,
        )


def downgrade() -> None:
    op.execute(
        "UPDATE agency_partner_referrals SET relationship_description = '' "
        "WHERE relationship_description IS NULL"
    )
    with op.batch_alter_table("agency_partner_referrals") as batch_op:
        batch_op.alter_column(
            "relationship_description",
            existing_type=sa.Text(),
            nullable=False,
        )
