"""
SiteSecura - Agency Partner Program Application Models (Phase 1B)

Completely isolated from SiteSecura's existing Agency SaaS tier (`User.role == "agency"`
and `/api/v1/agency`). Stores incoming public agency partner applications for manual admin review.
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    event,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

PARTNER_APPLICATION_STATUSES: tuple[str, ...] = (
    "pending",
    "under_review",
    "approved",
    "rejected",
    "withdrawn",
)

PARTNER_STATUSES: tuple[str, ...] = (
    "invited",
    "active",
    "suspended",
    "deactivated",
)

PARTNER_INVITATION_STATUSES: tuple[str, ...] = (
    "pending",
    "accepted",
    "revoked",
    "expired",
)

PARTNER_REFERRAL_STATUSES: tuple[str, ...] = (
    "awaiting_customer_confirmation",
    "customer_confirmed",
    "under_review",
    "approved",
    "rejected",
    "declined",
    "expired",
    "withdrawn",
)

PARTNER_REFERRAL_CONFIRMATION_STATUSES: tuple[str, ...] = (
    "pending",
    "confirmed",
    "declined",
    "revoked",
    "expired",
)

PARTNER_ATTRIBUTION_STATUSES: tuple[str, ...] = (
    "active",
    "revoked",
)

PARTNER_COMMISSION_ENTRY_TYPES: tuple[str, ...] = (
    "first_payment",
    "recurring_payment",
    "refund_reversal",
    "chargeback_reversal",
    "adjustment",
)

PARTNER_COMMISSION_STATUSES: tuple[str, ...] = (
    "pending",
    "eligible",
    "held",
    "settled",
    "reversed",
    "adjusted",
    "voided",
)

PARTNER_PAYOUT_METHODS: tuple[str, ...] = (
    "bank_transfer",
    "upi",
)

PARTNER_PAYOUT_PROFILE_STATUSES: tuple[str, ...] = (
    "pending_review",
    "verified",
    "rejected",
    "needs_update",
)

PARTNER_PAYOUT_BATCH_STATUSES: tuple[str, ...] = (
    "draft",
    "pending_review",
    "approved",
    "processing",
    "completed",
    "partially_completed",
    "cancelled",
)

PARTNER_PAYOUT_STATUSES: tuple[str, ...] = (
    "draft",
    "pending_review",
    "approved",
    "processing",
    "paid",
    "rejected",
    "failed",
    "cancelled",
    "on_hold",
)


class AgencyPartnerApplication(Base, TimestampMixin):
    __tablename__ = "agency_partner_applications"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_reference: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)

    # Applicant contact details
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    business_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    phone_country_code: Mapped[str] = mapped_column(String(10), nullable=False)
    phone_number: Mapped[str] = mapped_column(String(32), nullable=False)
    country: Mapped[str] = mapped_column(String(100), index=True, nullable=False)

    # Business details
    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    website_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    business_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    city: Mapped[str] = mapped_column(String(120), nullable=False)
    region: Mapped[str] = mapped_column(String(120), nullable=False)
    social_profile_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Client portfolio & security context
    client_website_count: Mapped[str] = mapped_column(String(32), nullable=False)
    client_categories: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    current_security_approach: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    # Partnership intent
    partnership_interests: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    business_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Privacy-preserving fingerprint for duplicate-submission protection
    submission_fingerprint: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    # Review lifecycle (for manual admin review in subsequent phase)
    status: Mapped[str] = mapped_column(
        String(32),
        default="pending",
        server_default="pending",
        index=True,
        nullable=False,
    )
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reviewed_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'under_review', 'approved', 'rejected', 'withdrawn')",
            name="ck_agency_partner_app_status",
        ),
        Index("ix_agency_partner_app_email_created", "business_email", "created_at"),
        Index("ix_agency_partner_app_status_created", "status", "created_at"),
    )


class AgencyPartner(Base, TimestampMixin):
    """
    Active/invited Agency Partner account linked 1-to-1 to an approved AgencyPartnerApplication
    and, upon invitation acceptance, 1-to-1 to a verified SiteSecura User account.
    Isolated from User.role == 'agency' (paid Agency SaaS tier).
    """
    __tablename__ = "agency_partners"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    partner_reference: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_applications.id", ondelete="RESTRICT"),
        unique=True,
        index=True,
        nullable=False,
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        unique=True,
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="invited",
        server_default="invited",
        index=True,
        nullable=False,
    )
    activated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    application: Mapped["AgencyPartnerApplication"] = relationship("AgencyPartnerApplication")

    __table_args__ = (
        CheckConstraint(
            "status IN ('invited', 'active', 'suspended', 'deactivated')",
            name="ck_agency_partner_status",
        ),
    )


class AgencyPartnerInvitation(Base, TimestampMixin):
    """
    Time-limited, single-use, hashed-token invitation for activating an approved partner application.
    Plaintext invitation tokens are never persisted in the database.
    """
    __tablename__ = "agency_partner_invitations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_applications.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    partner_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partners.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    invited_email: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default="pending",
        server_default="pending",
        index=True,
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by_admin_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resend_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    last_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    application: Mapped["AgencyPartnerApplication"] = relationship("AgencyPartnerApplication")
    partner: Mapped[Optional["AgencyPartner"]] = relationship("AgencyPartner")

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'revoked', 'expired')",
            name="ck_agency_partner_inv_status",
        ),
        Index("ix_agency_partner_inv_app_created", "application_id", "created_at"),
        Index(
            "uq_agency_partner_invitations_pending_app",
            "application_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )


class AgencyPartnerReferral(Base, TimestampMixin):
    """
    Manual customer referral submitted by an active AgencyPartner (Phase 1E).
    Requires verified customer confirmation and admin eligibility review before attribution.
    """
    __tablename__ = "agency_partner_referrals"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    referral_reference: Mapped[str] = mapped_column(String(32), nullable=False)
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partners.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Submitted customer details
    customer_business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    customer_contact_name: Mapped[str] = mapped_column(String(150), nullable=False)
    customer_email_normalized: Mapped[str] = mapped_column(String(255), nullable=False)
    submitted_website_url: Mapped[str] = mapped_column(String(500), nullable=False)
    normalized_website_domain: Mapped[str] = mapped_column(String(255), nullable=False)
    business_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    estimated_website_count: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    relationship_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    additional_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    partner_consent_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False)

    status: Mapped[str] = mapped_column(
        String(40),
        default="awaiting_customer_confirmation",
        server_default="awaiting_customer_confirmation",
        nullable=False,
    )

    # Populated strictly after verified customer confirmation (never partner-controlled)
    selected_organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="SET NULL"),
        nullable=True,
    )
    customer_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    customer_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    customer_declined_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Admin review fields
    admin_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reviewed_by_admin_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    customer_visible_rejection_reason: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    partner: Mapped["AgencyPartner"] = relationship("AgencyPartner")

    __table_args__ = (
        CheckConstraint(
            "status IN ('awaiting_customer_confirmation', 'customer_confirmed', 'under_review', "
            "'approved', 'rejected', 'declined', 'expired', 'withdrawn')",
            name="ck_agency_partner_ref_status",
        ),
        Index("ix_apr_referral_reference", "referral_reference", unique=True),
        Index("ix_apr_partner_id", "partner_id"),
        Index("ix_apr_customer_email", "customer_email_normalized"),
        Index("ix_apr_website_domain", "normalized_website_domain"),
        Index("ix_apr_status", "status"),
        Index("ix_apr_selected_org_id", "selected_organization_id"),
        Index("ix_apr_customer_user_id", "customer_user_id"),
        Index("ix_apr_expires_at", "expires_at"),
        Index("ix_apr_partner_created", "partner_id", "created_at"),
        Index("ix_apr_status_created", "status", "created_at"),
        Index("ix_apr_partner_domain", "partner_id", "normalized_website_domain"),
    )


class AgencyPartnerReferralConfirmation(Base, TimestampMixin):
    """
    Single-use, time-limited, HMAC-SHA256 hashed customer referral confirmation token.
    Raw tokens are never stored in the database.
    """
    __tablename__ = "agency_partner_referral_confirmations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    referral_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_referrals.id", ondelete="CASCADE"),
        nullable=False,
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    invited_email_normalized: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default="pending",
        server_default="pending",
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    declined_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resend_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    last_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    referral: Mapped["AgencyPartnerReferral"] = relationship("AgencyPartnerReferral")

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'confirmed', 'declined', 'revoked', 'expired')",
            name="ck_agency_partner_ref_conf_status",
        ),
        Index("ix_aprc_referral_id", "referral_id"),
        Index("ix_aprc_token_hash", "token_hash", unique=True),
        Index("ix_aprc_invited_email", "invited_email_normalized"),
        Index("ix_aprc_status", "status"),
        Index("ix_aprc_expires_at", "expires_at"),
        Index(
            "uq_partner_ref_conf_pending",
            "referral_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
            sqlite_where=text("status = 'pending'"),
        ),
    )


class AgencyPartnerAttribution(Base, TimestampMixin):
    """
    Verified, admin-approved 1-to-1 attribution linking a customer Organization to an AgencyPartner.
    Source of truth for future Phase 1F commission eligibility checks.
    """
    __tablename__ = "agency_partner_attributions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partners.id", ondelete="RESTRICT"),
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    referral_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_referrals.id", ondelete="RESTRICT"),
        nullable=False,
    )
    customer_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32),
        default="active",
        server_default="active",
        nullable=False,
    )
    attributed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    partner: Mapped["AgencyPartner"] = relationship("AgencyPartner")
    referral: Mapped["AgencyPartnerReferral"] = relationship("AgencyPartnerReferral")

    __table_args__ = (
        CheckConstraint(
            "status IN ('active', 'revoked')",
            name="ck_agency_partner_attr_status",
        ),
        Index("ix_apa_partner_id", "partner_id"),
        Index("ix_apa_org_id", "organization_id"),
        Index("ix_apa_referral_id", "referral_id", unique=True),
        Index("ix_apa_customer_user_id", "customer_user_id"),
        Index("ix_apa_status", "status"),
        Index(
            "uq_partner_attr_active_org",
            "organization_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )


class AgencyPartnerCommissionLedger(Base, TimestampMixin):
    """
    Append-only, currency-isolated commission ledger for Agency Partner attributions.
    Every financial entry is immutable at core monetary/key columns; corrections
    and refunds append linked negative reversal or adjustment rows.
    """
    __tablename__ = "agency_partner_commission_ledger"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entry_reference: Mapped[str] = mapped_column(String(32), nullable=False)
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partners.id", ondelete="RESTRICT"),
        nullable=False,
    )
    attribution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_attributions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    subscription_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("subscriptions.id", ondelete="SET NULL"),
        nullable=True,
    )
    payment_transaction_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("payment_transactions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    original_ledger_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_commission_ledger.id", ondelete="RESTRICT"),
        nullable=True,
    )
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default="pending",
        server_default="pending",
        nullable=False,
    )
    commission_rate_bps: Mapped[int] = mapped_column(Integer, nullable=False)
    eligible_amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    commission_amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    provider: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    provider_payment_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    provider_event_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    provider_reversal_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    hold_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    partner_status_at_creation: Mapped[str] = mapped_column(
        String(32),
        default="active",
        server_default="active",
        nullable=False,
    )
    requires_admin_review: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    calculation_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    partner: Mapped["AgencyPartner"] = relationship("AgencyPartner")
    attribution: Mapped["AgencyPartnerAttribution"] = relationship("AgencyPartnerAttribution")

    __table_args__ = (
        CheckConstraint(
            "entry_type IN ('first_payment', 'recurring_payment', 'refund_reversal', 'chargeback_reversal', 'adjustment')",
            name="ck_apcl_entry_type",
        ),
        CheckConstraint(
            "status IN ('pending', 'eligible', 'held', 'settled', 'reversed', 'adjusted', 'voided')",
            name="ck_apcl_status",
        ),
        CheckConstraint(
            "commission_rate_bps >= 0 AND commission_rate_bps <= 10000",
            name="ck_apcl_rate_bps",
        ),
        CheckConstraint(
            "commission_amount_minor != 0",
            name="ck_apcl_nonzero_commission",
        ),
        Index("ix_apcl_entry_reference", "entry_reference", unique=True),
        Index("ix_apcl_partner_id", "partner_id"),
        Index("ix_apcl_attribution_id", "attribution_id"),
        Index("ix_apcl_org_id", "organization_id"),
        Index("ix_apcl_sub_id", "subscription_id"),
        Index("ix_apcl_payment_tx_id", "payment_transaction_id"),
        Index("ix_apcl_orig_entry_id", "original_ledger_entry_id"),
        Index("ix_apcl_entry_type", "entry_type"),
        Index("ix_apcl_status", "status"),
        Index("ix_apcl_currency", "currency"),
        Index("ix_apcl_prov_pay_ref", "provider_payment_reference"),
        Index("ix_apcl_partner_curr", "partner_id", "currency", "created_at"),
        Index("ix_apcl_partner_status", "partner_id", "status", "created_at"),
        Index("ix_apcl_attr_created", "attribution_id", "created_at"),
        Index(
            "uq_apcl_first_payment_attr",
            "attribution_id",
            unique=True,
            postgresql_where=text("entry_type = 'first_payment'"),
            sqlite_where=text("entry_type = 'first_payment'"),
        ),
        Index(
            "uq_apcl_payment_tx_earn",
            "payment_transaction_id",
            unique=True,
            postgresql_where=text(
                "entry_type IN ('first_payment', 'recurring_payment') AND payment_transaction_id IS NOT NULL"
            ),
            sqlite_where=text(
                "entry_type IN ('first_payment', 'recurring_payment') AND payment_transaction_id IS NOT NULL"
            ),
        ),
        Index(
            "uq_apcl_reversal_ref",
            "original_ledger_entry_id",
            "entry_type",
            "provider_reversal_reference",
            unique=True,
            postgresql_where=text(
                "original_ledger_entry_id IS NOT NULL AND provider_reversal_reference IS NOT NULL"
            ),
            sqlite_where=text(
                "original_ledger_entry_id IS NOT NULL AND provider_reversal_reference IS NOT NULL"
            ),
        ),
    )


_IMMUTABLE_LEDGER_COLS = (
    "id",
    "entry_reference",
    "partner_id",
    "attribution_id",
    "organization_id",
    "subscription_id",
    "payment_transaction_id",
    "original_ledger_entry_id",
    "entry_type",
    "commission_rate_bps",
    "eligible_amount_minor",
    "commission_amount_minor",
    "currency",
    "provider",
    "provider_payment_reference",
    "provider_event_reference",
    "provider_reversal_reference",
)


@event.listens_for(AgencyPartnerCommissionLedger, "before_delete")
def _forbid_commission_ledger_delete(mapper, connection, target) -> None:
    raise ValueError("AgencyPartnerCommissionLedger entries are append-only and cannot be deleted.")


@event.listens_for(AgencyPartnerCommissionLedger, "before_update")
def _forbid_commission_ledger_financial_mutation(mapper, connection, target) -> None:
    from sqlalchemy import inspect as sa_inspect

    state = sa_inspect(target)
    for col_name in _IMMUTABLE_LEDGER_COLS:
        attr_state = state.attrs[col_name]
        if attr_state.history.has_changes():
            raise ValueError(
                f"Commission ledger column '{col_name}' is immutable after creation; append a reversal or adjustment instead."
            )


class AgencyPartnerPayoutProfile(Base, TimestampMixin):
    """
    Encrypted, partner-scoped payout destination details (Phase 1G).
    Never returns plaintext secrets after persistence; sensitive identifiers use
    Fernet authenticated encryption at rest.
    """
    __tablename__ = "agency_partner_payout_profiles"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_reference: Mapped[str] = mapped_column(String(32), nullable=False)
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partners.id", ondelete="CASCADE"),
        nullable=False,
    )
    payout_method: Mapped[str] = mapped_column(String(32), nullable=False)
    account_holder_name: Mapped[str] = mapped_column(String(150), nullable=False)
    country_code: Mapped[str] = mapped_column(String(4), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)

    bank_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    account_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    account_number_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    account_number_last4: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    ifsc_code: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    routing_number_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    routing_last4: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    swift_bic: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    iban_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    iban_last4: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    upi_id_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    upi_id_masked: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)

    verification_status: Mapped[str] = mapped_column(
        String(32),
        default="pending_review",
        server_default="pending_review",
        nullable=False,
    )
    verification_method: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    verified_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)

    partner: Mapped["AgencyPartner"] = relationship("AgencyPartner")

    __table_args__ = (
        CheckConstraint("payout_method IN ('bank_transfer', 'upi')", name="ck_appf_method"),
        CheckConstraint("currency IN ('inr', 'usd')", name="ck_appf_currency"),
        CheckConstraint(
            "verification_status IN ('pending_review', 'verified', 'rejected', 'needs_update')",
            name="ck_appf_ver_status",
        ),
        Index("ix_appf_ref", "profile_reference", unique=True),
        Index("ix_appf_partner_id", "partner_id"),
        Index("ix_appf_currency", "currency"),
        Index("ix_appf_ver_status", "verification_status"),
        Index(
            "uq_appf_default_curr",
            "partner_id",
            "currency",
            unique=True,
            postgresql_where=text("is_default = true AND is_active = true"),
            sqlite_where=text("is_default = 1 AND is_active = 1"),
        ),
    )


class AgencyPartnerPayoutBatch(Base, TimestampMixin):
    """
    Monthly settlement batch container scoped strictly to a single currency and period (Phase 1G).
    """
    __tablename__ = "agency_partner_payout_batches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    batch_reference: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    settlement_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    settlement_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    total_partners: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    total_payout_amount_minor: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default="draft",
        server_default="draft",
        nullable=False,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        CheckConstraint("currency IN ('inr', 'usd')", name="ck_apb_currency"),
        CheckConstraint("total_partners >= 0", name="ck_apb_partners_nonneg"),
        CheckConstraint("total_payout_amount_minor >= 0", name="ck_apb_amount_nonneg"),
        CheckConstraint("settlement_period_end > settlement_period_start", name="ck_apb_period_order"),
        CheckConstraint(
            "status IN ('draft', 'pending_review', 'approved', 'processing', 'completed', 'partially_completed', 'cancelled')",
            name="ck_apb_status",
        ),
        Index("ix_apb_batch_reference", "batch_reference", unique=True),
        Index("ix_apb_currency", "currency"),
        Index("ix_apb_status", "status"),
        Index(
            "uq_apb_curr_period_active",
            "currency",
            "settlement_period_start",
            "settlement_period_end",
            unique=True,
            postgresql_where=text("status != 'cancelled'"),
            sqlite_where=text("status != 'cancelled'"),
        ),
    )


class AgencyPartnerPayout(Base, TimestampMixin):
    """
    Individual partner currency-isolated manual payout record within a settlement period (Phase 1G).
    Approval never implies transfer; external payment reference + timestamp are required for `paid`.
    Financial & identity fields become immutable once approved/processing/paid.
    """
    __tablename__ = "agency_partner_payouts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payout_reference: Mapped[str] = mapped_column(String(32), nullable=False)
    batch_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_payout_batches.id", ondelete="RESTRICT"),
        nullable=True,
    )
    partner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partners.id", ondelete="RESTRICT"),
        nullable=False,
    )
    payout_profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_payout_profiles.id", ondelete="RESTRICT"),
        nullable=False,
    )
    payout_method_snapshot: Mapped[str] = mapped_column(String(32), nullable=False)
    masked_destination_snapshot: Mapped[str] = mapped_column(String(180), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    gross_commission_amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    reversal_amount_minor: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    adjustment_amount_minor: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    net_payout_amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    entry_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        default="draft",
        server_default="draft",
        nullable=False,
    )
    settlement_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    settlement_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    minimum_threshold_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    processing_started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    external_payment_reference: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    external_payment_method: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    confirmed_paid_amount_minor: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    hold_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    previous_status_before_hold: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    post_payout_discrepancy: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
        nullable=False,
    )

    partner: Mapped["AgencyPartner"] = relationship("AgencyPartner")
    batch: Mapped[Optional["AgencyPartnerPayoutBatch"]] = relationship("AgencyPartnerPayoutBatch")
    payout_profile: Mapped["AgencyPartnerPayoutProfile"] = relationship("AgencyPartnerPayoutProfile")

    __table_args__ = (
        CheckConstraint("currency IN ('inr', 'usd')", name="ck_ap_pay_currency"),
        CheckConstraint("gross_commission_amount_minor >= 0", name="ck_ap_pay_gross_nonneg"),
        CheckConstraint("reversal_amount_minor >= 0", name="ck_ap_pay_rev_nonneg"),
        CheckConstraint("net_payout_amount_minor > 0", name="ck_ap_pay_net_pos"),
        CheckConstraint("entry_count > 0", name="ck_ap_pay_entry_pos"),
        CheckConstraint("settlement_period_end > settlement_period_start", name="ck_ap_pay_period"),
        CheckConstraint(
            "status IN ('draft', 'pending_review', 'approved', 'processing', 'paid', 'rejected', 'failed', 'cancelled', 'on_hold')",
            name="ck_ap_pay_status",
        ),
        Index("ix_ap_pay_ref", "payout_reference", unique=True),
        Index("ix_ap_pay_batch_id", "batch_id"),
        Index("ix_ap_pay_partner_id", "partner_id"),
        Index("ix_ap_pay_profile_id", "payout_profile_id"),
        Index("ix_ap_pay_status", "status"),
        Index("ix_ap_pay_currency", "currency"),
        Index(
            "uq_ap_pay_partner_period_act",
            "partner_id",
            "currency",
            "settlement_period_start",
            "settlement_period_end",
            unique=True,
            postgresql_where=text("status NOT IN ('rejected', 'cancelled')"),
            sqlite_where=text("status NOT IN ('rejected', 'cancelled')"),
        ),
    )


class AgencyPartnerPayoutItem(Base, TimestampMixin):
    """
    Join row binding each Commission Ledger Entry to at most one non-released Payout.
    """
    __tablename__ = "agency_partner_payout_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    payout_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_payouts.id", ondelete="CASCADE"),
        nullable=False,
    )
    commission_ledger_entry_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("agency_partner_commission_ledger.id", ondelete="RESTRICT"),
        nullable=False,
    )
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    commission_amount_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    is_released: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    payout: Mapped["AgencyPartnerPayout"] = relationship("AgencyPartnerPayout")
    commission_entry: Mapped["AgencyPartnerCommissionLedger"] = relationship("AgencyPartnerCommissionLedger")

    __table_args__ = (
        CheckConstraint("currency IN ('inr', 'usd')", name="ck_appi_currency"),
        Index("ix_appi_payout_id", "payout_id"),
        Index("ix_appi_comm_entry_id", "commission_ledger_entry_id"),
        Index(
            "uq_appi_active_comm_entry",
            "commission_ledger_entry_id",
            unique=True,
            postgresql_where=text("is_released = false"),
            sqlite_where=text("is_released = 0"),
        ),
    )


_IMMUTABLE_PAYOUT_CORE_COLS = (
    "id",
    "payout_reference",
    "batch_id",
    "partner_id",
    "payout_profile_id",
    "payout_method_snapshot",
    "masked_destination_snapshot",
    "currency",
    "gross_commission_amount_minor",
    "reversal_amount_minor",
    "adjustment_amount_minor",
    "net_payout_amount_minor",
    "entry_count",
    "settlement_period_start",
    "settlement_period_end",
)


@event.listens_for(AgencyPartnerPayout, "before_delete")
def _forbid_payout_delete(mapper, connection, target) -> None:
    if target.status in ("approved", "processing", "paid"):
        raise ValueError(f"Approved, processing, or paid payout records cannot be deleted (status={target.status}).")


@event.listens_for(AgencyPartnerPayout, "before_update")
def _forbid_committed_payout_mutation(mapper, connection, target) -> None:
    from sqlalchemy import inspect as sa_inspect

    state = sa_inspect(target)
    status_hist = state.attrs["status"].history
    prev_status = status_hist.deleted[0] if status_hist.deleted else target.status
    if prev_status in ("approved", "processing", "paid"):
        for col_name in _IMMUTABLE_PAYOUT_CORE_COLS:
            if state.attrs[col_name].history.has_changes():
                raise ValueError(
                    f"Payout column '{col_name}' is immutable after payout status reaches '{prev_status}'."
                )
