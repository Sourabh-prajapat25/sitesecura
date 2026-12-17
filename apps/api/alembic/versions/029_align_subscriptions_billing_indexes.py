"""Align subscriptions provider/razorpay lookup indexes with SQLAlchemy ORM metadata (PAY-6)

Revision ID: 029_align_subscriptions_billing_indexes
Revises: 028_nullable_referral_relationship_description
Create Date: 2026-12-15
"""
from alembic import op
import sqlalchemy as sa


revision = "029_align_subscriptions_billing_indexes"
down_revision = "028_nullable_referral_relationship_description"
branch_labels = None
depends_on = None

_INDEXES = (
    ("ix_subscriptions_provider_customer_id", ["provider_customer_id"]),
    ("ix_subscriptions_provider_subscription_id", ["provider_subscription_id"]),
    ("ix_subscriptions_razorpay_customer_id", ["razorpay_customer_id"]),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "subscriptions" not in inspector.get_table_names():
        return

    existing_indexes = {idx["name"] for idx in inspector.get_indexes("subscriptions")}
    for index_name, columns in _INDEXES:
        if index_name not in existing_indexes:
            op.create_index(index_name, "subscriptions", columns, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "subscriptions" not in inspector.get_table_names():
        return

    existing_indexes = {idx["name"] for idx in inspector.get_indexes("subscriptions")}
    for index_name, _ in reversed(_INDEXES):
        if index_name in existing_indexes:
            op.drop_index(index_name, table_name="subscriptions")
