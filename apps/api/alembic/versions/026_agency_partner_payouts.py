"""Add agency_partner_payouts, batches, items, and encrypted payout profiles (Phase 1G)

Revision ID: 026_agency_partner_payouts
Revises: 025_agency_partner_commission_ledger
Create Date: 2026-12-13
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "026_agency_partner_payouts"
down_revision = "025_agency_partner_commission_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    use_postgres = bind.dialect.name == "postgresql"
    uuid_type = postgresql.UUID(as_uuid=True) if use_postgres else sa.Uuid()
    now_default = sa.func.now()

    # Expand ck_apcl_status cleanly to support 'eligible' & 'settled' ledger states
    if use_postgres:
        op.drop_constraint("ck_apcl_status", "agency_partner_commission_ledger", type_="check")
        op.create_check_constraint(
            "ck_apcl_status",
            "agency_partner_commission_ledger",
            "status IN ('pending', 'eligible', 'held', 'settled', 'reversed', 'adjusted', 'voided')",
        )
    else:
        with op.batch_alter_table("agency_partner_commission_ledger") as batch_op:
            batch_op.drop_constraint("ck_apcl_status", type_="check")
            batch_op.create_check_constraint(
                "ck_apcl_status",
                "status IN ('pending', 'eligible', 'held', 'settled', 'reversed', 'adjusted', 'voided')",
            )

    # 1. Encrypted payout profiles
    op.create_table(
        "agency_partner_payout_profiles",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("profile_reference", sa.String(length=32), nullable=False),
        sa.Column("partner_id", uuid_type, sa.ForeignKey("agency_partners.id", ondelete="CASCADE"), nullable=False),
        sa.Column("payout_method", sa.String(length=32), nullable=False),
        sa.Column("account_holder_name", sa.String(length=150), nullable=False),
        sa.Column("country_code", sa.String(length=4), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("bank_name", sa.String(length=150), nullable=True),
        sa.Column("account_type", sa.String(length=32), nullable=True),
        sa.Column("account_number_encrypted", sa.Text(), nullable=True),
        sa.Column("account_number_last4", sa.String(length=8), nullable=True),
        sa.Column("ifsc_code", sa.String(length=20), nullable=True),
        sa.Column("routing_number_encrypted", sa.Text(), nullable=True),
        sa.Column("routing_last4", sa.String(length=8), nullable=True),
        sa.Column("swift_bic", sa.String(length=16), nullable=True),
        sa.Column("iban_encrypted", sa.Text(), nullable=True),
        sa.Column("iban_last4", sa.String(length=8), nullable=True),
        sa.Column("upi_id_encrypted", sa.Text(), nullable=True),
        sa.Column("upi_id_masked", sa.String(length=120), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="pending_review"),
        sa.Column("verification_method", sa.String(length=64), nullable=True),
        sa.Column("verification_notes", sa.Text(), nullable=True),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.CheckConstraint("payout_method IN ('bank_transfer', 'upi')", name="ck_appf_method"),
        sa.CheckConstraint("currency IN ('inr', 'usd')", name="ck_appf_currency"),
        sa.CheckConstraint(
            "verification_status IN ('pending_review', 'verified', 'rejected', 'needs_update')",
            name="ck_appf_ver_status",
        ),
    )
    op.create_index("ix_appf_ref", "agency_partner_payout_profiles", ["profile_reference"], unique=True)
    op.create_index("ix_appf_partner_id", "agency_partner_payout_profiles", ["partner_id"])
    op.create_index("ix_appf_currency", "agency_partner_payout_profiles", ["currency"])
    op.create_index("ix_appf_ver_status", "agency_partner_payout_profiles", ["verification_status"])
    op.create_index(
        "uq_appf_default_curr",
        "agency_partner_payout_profiles",
        ["partner_id", "currency"],
        unique=True,
        postgresql_where=sa.text("is_default = true AND is_active = true"),
        sqlite_where=sa.text("is_default = 1 AND is_active = 1"),
    )

    # 2. Monthly payout batches
    op.create_table(
        "agency_partner_payout_batches",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("batch_reference", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("settlement_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("settlement_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_partners", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_payout_amount_minor", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.CheckConstraint("currency IN ('inr', 'usd')", name="ck_apb_currency"),
        sa.CheckConstraint("total_partners >= 0", name="ck_apb_partners_nonneg"),
        sa.CheckConstraint("total_payout_amount_minor >= 0", name="ck_apb_amount_nonneg"),
        sa.CheckConstraint("settlement_period_end > settlement_period_start", name="ck_apb_period_order"),
        sa.CheckConstraint(
            "status IN ('draft', 'pending_review', 'approved', 'processing', 'completed', 'partially_completed', 'cancelled')",
            name="ck_apb_status",
        ),
    )
    op.create_index("ix_apb_batch_reference", "agency_partner_payout_batches", ["batch_reference"], unique=True)
    op.create_index("ix_apb_currency", "agency_partner_payout_batches", ["currency"])
    op.create_index("ix_apb_status", "agency_partner_payout_batches", ["status"])
    op.create_index(
        "uq_apb_curr_period_active",
        "agency_partner_payout_batches",
        ["currency", "settlement_period_start", "settlement_period_end"],
        unique=True,
        postgresql_where=sa.text("status != 'cancelled'"),
        sqlite_where=sa.text("status != 'cancelled'"),
    )

    # 3. Partner payouts
    op.create_table(
        "agency_partner_payouts",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("payout_reference", sa.String(length=32), nullable=False),
        sa.Column("batch_id", uuid_type, sa.ForeignKey("agency_partner_payout_batches.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("partner_id", uuid_type, sa.ForeignKey("agency_partners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("payout_profile_id", uuid_type, sa.ForeignKey("agency_partner_payout_profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("payout_method_snapshot", sa.String(length=32), nullable=False),
        sa.Column("masked_destination_snapshot", sa.String(length=180), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("gross_commission_amount_minor", sa.Integer(), nullable=False),
        sa.Column("reversal_amount_minor", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("adjustment_amount_minor", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("net_payout_amount_minor", sa.Integer(), nullable=False),
        sa.Column("entry_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("settlement_period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("settlement_period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("minimum_threshold_minor", sa.Integer(), nullable=True),
        sa.Column("created_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("approved_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("paid_by_user_id", uuid_type, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("external_payment_reference", sa.String(length=150), nullable=True),
        sa.Column("external_payment_method", sa.String(length=64), nullable=True),
        sa.Column("confirmed_paid_amount_minor", sa.Integer(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("failure_reason", sa.Text(), nullable=True),
        sa.Column("hold_reason", sa.Text(), nullable=True),
        sa.Column("previous_status_before_hold", sa.String(length=32), nullable=True),
        sa.Column("admin_notes", sa.Text(), nullable=True),
        sa.Column("post_payout_discrepancy", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.CheckConstraint("currency IN ('inr', 'usd')", name="ck_ap_pay_currency"),
        sa.CheckConstraint("gross_commission_amount_minor >= 0", name="ck_ap_pay_gross_nonneg"),
        sa.CheckConstraint("reversal_amount_minor >= 0", name="ck_ap_pay_rev_nonneg"),
        sa.CheckConstraint("net_payout_amount_minor > 0", name="ck_ap_pay_net_pos"),
        sa.CheckConstraint("entry_count > 0", name="ck_ap_pay_entry_pos"),
        sa.CheckConstraint("settlement_period_end > settlement_period_start", name="ck_ap_pay_period"),
        sa.CheckConstraint(
            "status IN ('draft', 'pending_review', 'approved', 'processing', 'paid', 'rejected', 'failed', 'cancelled', 'on_hold')",
            name="ck_ap_pay_status",
        ),
    )
    op.create_index("ix_ap_pay_ref", "agency_partner_payouts", ["payout_reference"], unique=True)
    op.create_index("ix_ap_pay_batch_id", "agency_partner_payouts", ["batch_id"])
    op.create_index("ix_ap_pay_partner_id", "agency_partner_payouts", ["partner_id"])
    op.create_index("ix_ap_pay_profile_id", "agency_partner_payouts", ["payout_profile_id"])
    op.create_index("ix_ap_pay_status", "agency_partner_payouts", ["status"])
    op.create_index("ix_ap_pay_currency", "agency_partner_payouts", ["currency"])
    op.create_index(
        "uq_ap_pay_partner_period_act",
        "agency_partner_payouts",
        ["partner_id", "currency", "settlement_period_start", "settlement_period_end"],
        unique=True,
        postgresql_where=sa.text("status NOT IN ('rejected', 'cancelled')"),
        sqlite_where=sa.text("status NOT IN ('rejected', 'cancelled')"),
    )

    # 4. Commission ledger -> Payout item mapping
    op.create_table(
        "agency_partner_payout_items",
        sa.Column("id", uuid_type, primary_key=True),
        sa.Column("payout_id", uuid_type, sa.ForeignKey("agency_partner_payouts.id", ondelete="CASCADE"), nullable=False),
        sa.Column(
            "commission_ledger_entry_id",
            uuid_type,
            sa.ForeignKey("agency_partner_commission_ledger.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("entry_type", sa.String(length=32), nullable=False),
        sa.Column("commission_amount_minor", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=10), nullable=False),
        sa.Column("is_released", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now_default),
        sa.CheckConstraint("currency IN ('inr', 'usd')", name="ck_appi_currency"),
    )
    op.create_index("ix_appi_payout_id", "agency_partner_payout_items", ["payout_id"])
    op.create_index("ix_appi_comm_entry_id", "agency_partner_payout_items", ["commission_ledger_entry_id"])
    op.create_index(
        "uq_appi_active_comm_entry",
        "agency_partner_payout_items",
        ["commission_ledger_entry_id"],
        unique=True,
        postgresql_where=sa.text("is_released = false"),
        sqlite_where=sa.text("is_released = 0"),
    )


def downgrade() -> None:
    op.drop_index("uq_appi_active_comm_entry", table_name="agency_partner_payout_items")
    op.drop_index("ix_appi_comm_entry_id", table_name="agency_partner_payout_items")
    op.drop_index("ix_appi_payout_id", table_name="agency_partner_payout_items")
    op.drop_table("agency_partner_payout_items")

    op.drop_index("uq_ap_pay_partner_period_act", table_name="agency_partner_payouts")
    op.drop_index("ix_ap_pay_currency", table_name="agency_partner_payouts")
    op.drop_index("ix_ap_pay_status", table_name="agency_partner_payouts")
    op.drop_index("ix_ap_pay_profile_id", table_name="agency_partner_payouts")
    op.drop_index("ix_ap_pay_partner_id", table_name="agency_partner_payouts")
    op.drop_index("ix_ap_pay_batch_id", table_name="agency_partner_payouts")
    op.drop_index("ix_ap_pay_ref", table_name="agency_partner_payouts")
    op.drop_table("agency_partner_payouts")

    op.drop_index("uq_apb_curr_period_active", table_name="agency_partner_payout_batches")
    op.drop_index("ix_apb_status", table_name="agency_partner_payout_batches")
    op.drop_index("ix_apb_currency", table_name="agency_partner_payout_batches")
    op.drop_index("ix_apb_batch_reference", table_name="agency_partner_payout_batches")
    op.drop_table("agency_partner_payout_batches")

    op.drop_index("uq_appf_default_curr", table_name="agency_partner_payout_profiles")
    op.drop_index("ix_appf_ver_status", table_name="agency_partner_payout_profiles")
    op.drop_index("ix_appf_currency", table_name="agency_partner_payout_profiles")
    op.drop_index("ix_appf_partner_id", table_name="agency_partner_payout_profiles")
    op.drop_index("ix_appf_ref", table_name="agency_partner_payout_profiles")
    op.drop_table("agency_partner_payout_profiles")

    bind = op.get_bind()
    use_postgres = bind.dialect.name == "postgresql"
    if use_postgres:
        op.drop_constraint("ck_apcl_status", "agency_partner_commission_ledger", type_="check")
        op.create_check_constraint(
            "ck_apcl_status",
            "agency_partner_commission_ledger",
            "status IN ('pending', 'held', 'reversed', 'adjusted', 'voided')",
        )
    else:
        with op.batch_alter_table("agency_partner_commission_ledger") as batch_op:
            batch_op.drop_constraint("ck_apcl_status", type_="check")
            batch_op.create_check_constraint(
                "ck_apcl_status",
                "status IN ('pending', 'held', 'reversed', 'adjusted', 'voided')",
            )
