"""Add agency_partner_commission_ledger table and PaymentTransaction breakdown/dispute columns (Phase 1F)

Revision ID: 025_agency_partner_commission_ledger
Revises: 024_agency_partner_referrals_and_attributions
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "025_agency_partner_commission_ledger"
down_revision = "024_agency_partner_referrals_and_attributions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    use_postgres = bind.dialect.name == "postgresql"
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres else sa.Uuid()
    now_default = sa.func.now()

    # Non-breaking additive financial breakdown & dispute fields on payment_transactions
    op.add_column("payment_transactions", sa.Column("gross_amount_minor", sa.Integer(), nullable=True))
    op.add_column("payment_transactions", sa.Column("tax_amount_minor", sa.Integer(), nullable=True))
    op.add_column("payment_transactions", sa.Column("discount_amount_minor", sa.Integer(), nullable=True))
    op.add_column("payment_transactions", sa.Column("net_amount_minor", sa.Integer(), nullable=True))
    op.add_column("payment_transactions", sa.Column("dispute_status", sa.String(length=32), nullable=True))
    op.add_column("payment_transactions", sa.Column("dispute_id", sa.String(length=120), nullable=True))
    op.add_column("payment_transactions", sa.Column("disputed_amount_minor", sa.Integer(), nullable=True))
    op.add_column("payment_transactions", sa.Column("payment_succeeded_at", sa.DateTime(timezone=True), nullable=True))

    op.create_table(
        "agency_partner_commission_ledger",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("entry_reference", sa.String(length=32), nullable=False),
        sa.Column(
            "partner_id",
            uuid_type,
            sa.ForeignKey("agency_partners.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "attribution_id",
            uuid_type,
            sa.ForeignKey("agency_partner_attributions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "organization_id",
            uuid_type,
            sa.ForeignKey("organizations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "subscription_id",
            uuid_type,
            sa.ForeignKey("subscriptions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "payment_transaction_id",
            uuid_type,
            sa.ForeignKey("payment_transactions.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "original_ledger_entry_id",
            uuid_type,
            sa.ForeignKey("agency_partner_commission_ledger.id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column("entry_type", sa.String(length=32), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("commission_rate_bps", sa.Integer(), nullable=False),
        sa.Column("eligible_amount_minor", sa.Integer(), nullable=False),
        sa.Column("commission_amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=True),
        sa.Column("provider_payment_reference", sa.String(length=120), nullable=True),
        sa.Column("provider_event_reference", sa.String(length=255), nullable=True),
        sa.Column("provider_reversal_reference", sa.String(length=120), nullable=True),
        sa.Column("hold_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "partner_status_at_creation",
            sa.String(length=32),
            nullable=False,
            server_default="active",
        ),
        sa.Column(
            "requires_admin_review",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("calculation_metadata", sa.JSON(), nullable=True),
        sa.Column(
            "created_by_user_id",
            uuid_type,
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=now_default, nullable=False),
        sa.CheckConstraint(
            "entry_type IN ('first_payment', 'recurring_payment', 'refund_reversal', 'chargeback_reversal', 'adjustment')",
            name="ck_apcl_entry_type",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'held', 'reversed', 'adjusted', 'voided')",
            name="ck_apcl_status",
        ),
        sa.CheckConstraint(
            "commission_rate_bps >= 0 AND commission_rate_bps <= 10000",
            name="ck_apcl_rate_bps",
        ),
        sa.CheckConstraint(
            "commission_amount_minor != 0",
            name="ck_apcl_nonzero_commission",
        ),
    )

    op.create_index("ix_apcl_entry_reference", "agency_partner_commission_ledger", ["entry_reference"], unique=True)
    op.create_index("ix_apcl_partner_id", "agency_partner_commission_ledger", ["partner_id"])
    op.create_index("ix_apcl_attribution_id", "agency_partner_commission_ledger", ["attribution_id"])
    op.create_index("ix_apcl_org_id", "agency_partner_commission_ledger", ["organization_id"])
    op.create_index("ix_apcl_sub_id", "agency_partner_commission_ledger", ["subscription_id"])
    op.create_index("ix_apcl_payment_tx_id", "agency_partner_commission_ledger", ["payment_transaction_id"])
    op.create_index("ix_apcl_orig_entry_id", "agency_partner_commission_ledger", ["original_ledger_entry_id"])
    op.create_index("ix_apcl_entry_type", "agency_partner_commission_ledger", ["entry_type"])
    op.create_index("ix_apcl_status", "agency_partner_commission_ledger", ["status"])
    op.create_index("ix_apcl_currency", "agency_partner_commission_ledger", ["currency"])
    op.create_index("ix_apcl_prov_pay_ref", "agency_partner_commission_ledger", ["provider_payment_reference"])
    op.create_index("ix_apcl_partner_curr", "agency_partner_commission_ledger", ["partner_id", "currency", "created_at"])
    op.create_index("ix_apcl_partner_status", "agency_partner_commission_ledger", ["partner_id", "status", "created_at"])
    op.create_index("ix_apcl_attr_created", "agency_partner_commission_ledger", ["attribution_id", "created_at"])

    op.create_index(
        "uq_apcl_first_payment_attr",
        "agency_partner_commission_ledger",
        ["attribution_id"],
        unique=True,
        postgresql_where=sa.text("entry_type = 'first_payment'"),
        sqlite_where=sa.text("entry_type = 'first_payment'"),
    )
    op.create_index(
        "uq_apcl_payment_tx_earn",
        "agency_partner_commission_ledger",
        ["payment_transaction_id"],
        unique=True,
        postgresql_where=sa.text(
            "entry_type IN ('first_payment', 'recurring_payment') AND payment_transaction_id IS NOT NULL"
        ),
        sqlite_where=sa.text(
            "entry_type IN ('first_payment', 'recurring_payment') AND payment_transaction_id IS NOT NULL"
        ),
    )
    op.create_index(
        "uq_apcl_reversal_ref",
        "agency_partner_commission_ledger",
        ["original_ledger_entry_id", "entry_type", "provider_reversal_reference"],
        unique=True,
        postgresql_where=sa.text(
            "original_ledger_entry_id IS NOT NULL AND provider_reversal_reference IS NOT NULL"
        ),
        sqlite_where=sa.text(
            "original_ledger_entry_id IS NOT NULL AND provider_reversal_reference IS NOT NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_apcl_reversal_ref", table_name="agency_partner_commission_ledger")
    op.drop_index("uq_apcl_payment_tx_earn", table_name="agency_partner_commission_ledger")
    op.drop_index("uq_apcl_first_payment_attr", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_attr_created", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_partner_status", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_partner_curr", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_prov_pay_ref", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_currency", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_status", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_entry_type", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_orig_entry_id", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_payment_tx_id", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_sub_id", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_org_id", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_attribution_id", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_partner_id", table_name="agency_partner_commission_ledger")
    op.drop_index("ix_apcl_entry_reference", table_name="agency_partner_commission_ledger")
    op.drop_table("agency_partner_commission_ledger")

    with op.batch_alter_table("payment_transactions") as batch_op:
        batch_op.drop_column("payment_succeeded_at")
        batch_op.drop_column("disputed_amount_minor")
        batch_op.drop_column("dispute_id")
        batch_op.drop_column("dispute_status")
        batch_op.drop_column("net_amount_minor")
        batch_op.drop_column("discount_amount_minor")
        batch_op.drop_column("tax_amount_minor")
        batch_op.drop_column("gross_amount_minor")
