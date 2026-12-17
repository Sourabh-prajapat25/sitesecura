"""
SiteSecura - Agency Partner Program Intake Schemas (Phase 1B)

Strict Pydantic validation and allowlists for public Agency Partner applications.
"""
import ipaddress
import re
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import uuid
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

PARTNER_BUSINESS_TYPES: tuple[str, ...] = (
    "Web Development Agency",
    "Freelance Developer",
    "WordPress Agency",
    "Website Maintenance Company",
    "Digital Marketing Agency",
    "SEO Agency",
    "Hosting Provider",
    "IT / Cybersecurity Consultant",
    "Other",
)

PARTNER_CLIENT_WEBSITE_COUNTS: tuple[str, ...] = (
    "1–5",
    "6–20",
    "21–50",
    "51–100",
    "100+",
)

# Normalize ASCII hyphen alternatives sent by tests/clients into canonical en-dash options
_COUNT_ALIASES = {
    "1-5": "1–5",
    "6-20": "6–20",
    "21-50": "21–50",
    "51-100": "51–100",
}

PARTNER_CLIENT_CATEGORIES: tuple[str, ...] = (
    "Small Businesses",
    "E-commerce",
    "SaaS / Technology",
    "Agencies",
    "Professional Services",
    "Bloggers / Publishers",
    "Other",
)

PARTNER_SECURITY_APPROACHES: tuple[str, ...] = (
    "Manual checks",
    "Third-party security tools",
    "Hosting-provider tools",
    "In-house security team",
    "Not currently offering security services",
    "Other",
)

PARTNER_INTEREST_OPTIONS: tuple[str, ...] = (
    "Refer clients and earn commission.",
    "Offer website security monitoring as an agency service.",
    "Include SiteSecura in website maintenance packages.",
    "Use SiteSecura for client security reviews and reporting.",
)

_PHONE_CODE_RE = re.compile(r"^\+\d{1,4}$")
_NON_DIGIT_RE = re.compile(r"\D+")


def _strip_clean(value: Optional[str]) -> str:
    if value is None:
        return ""
    return " ".join(value.replace("\x00", "").split()).strip()


def _validate_optional_http_url(raw: Optional[str], field_label: str) -> Optional[str]:
    cleaned = (raw or "").replace("\x00", "").strip()
    if not cleaned:
        return None
    if len(cleaned) > 500:
        raise ValueError(f"{field_label} must not exceed 500 characters.")
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ValueError(f"{field_label} must be a valid URL without spaces or control characters.")
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https"):
        raise ValueError(f"{field_label} must begin with http:// or https://.")
    if parsed.username or parsed.password:
        raise ValueError(f"{field_label} must not contain embedded credentials.")
    hostname = (parsed.hostname or "").strip().strip("[]")
    if not hostname or "." not in hostname or hostname.startswith(".") or hostname.endswith("."):
        raise ValueError(f"{field_label} must contain a valid domain name.")
    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        raise ValueError(f"{field_label} must use a domain name rather than an IP address.")
    return cleaned


class PartnerApplicationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Section A — Applicant Details
    full_name: str = Field(..., min_length=2, max_length=150)
    business_email: EmailStr
    phone_country_code: str = Field(..., min_length=2, max_length=10)
    phone_number: str = Field(..., min_length=5, max_length=32)
    country: str = Field(..., min_length=2, max_length=100)

    # Section B — Business Information
    business_name: str = Field(..., min_length=2, max_length=200)
    website_url: Optional[str] = Field(default=None, max_length=500)
    business_type: str = Field(..., min_length=2, max_length=80)
    city: str = Field(..., min_length=1, max_length=120)
    region: str = Field(..., min_length=1, max_length=120)
    social_profile_url: Optional[str] = Field(default=None, max_length=500)

    # Section C — Client Base
    client_website_count: str = Field(..., min_length=2, max_length=32)
    client_categories: List[str] = Field(default_factory=list, max_length=25)
    current_security_approach: Optional[str] = Field(default=None, max_length=100)

    # Section D — Partnership Interest
    partnership_interests: List[str] = Field(..., min_length=1, max_length=25)
    business_description: Optional[str] = Field(default=None, max_length=1500)

    # Section E — Agreements & Anti-Bot Honeypot
    accuracy_confirmed: bool
    privacy_acknowledged: bool
    company_fax_trap: Optional[str] = Field(default=None, max_length=120)

    @field_validator("full_name", "country", "business_name", "city", "region")
    @classmethod
    def _validate_non_empty_text(cls, v: str, info: Any) -> str:
        cleaned = _strip_clean(v)
        min_req = 1 if info.field_name in ("city", "region") else 2
        if not cleaned:
            raise ValueError("This field cannot be empty.")
        if len(cleaned) < min_req:
            raise ValueError(f"This field must contain at least {min_req} characters.")
        return cleaned

    @field_validator("business_email")
    @classmethod
    def _normalize_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("phone_country_code")
    @classmethod
    def _validate_country_code(cls, v: str) -> str:
        cleaned = (v or "").strip()
        if cleaned and not cleaned.startswith("+") and cleaned.isdigit():
            cleaned = f"+{cleaned}"
        if not _PHONE_CODE_RE.match(cleaned):
            raise ValueError("Select a valid international phone country code (e.g. +1, +44, +91).")
        return cleaned

    @field_validator("phone_number")
    @classmethod
    def _normalize_phone_number(cls, v: str) -> str:
        digits = _NON_DIGIT_RE.sub("", (v or "").strip())
        if len(digits) < 6 or len(digits) > 15:
            raise ValueError("Enter a valid phone number containing between 6 and 15 digits.")
        return digits

    @field_validator("website_url")
    @classmethod
    def _validate_website_url(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_http_url(v, "Website URL")

    @field_validator("social_profile_url")
    @classmethod
    def _validate_social_url(cls, v: Optional[str]) -> Optional[str]:
        return _validate_optional_http_url(v, "Business social profile URL")

    @field_validator("business_type")
    @classmethod
    def _validate_business_type(cls, v: str) -> str:
        cleaned = _strip_clean(v)
        if cleaned not in PARTNER_BUSINESS_TYPES:
            raise ValueError("Select a valid business type option.")
        return cleaned

    @field_validator("client_website_count")
    @classmethod
    def _validate_client_count(cls, v: str) -> str:
        cleaned = _strip_clean(v)
        cleaned = _COUNT_ALIASES.get(cleaned, cleaned)
        if cleaned not in PARTNER_CLIENT_WEBSITE_COUNTS:
            raise ValueError("Select a valid client website count range.")
        return cleaned

    @field_validator("client_categories")
    @classmethod
    def _validate_client_categories(cls, values: Optional[List[str]]) -> List[str]:
        if not values:
            return []
        deduped: List[str] = []
        for item in values:
            cleaned = _strip_clean(item)
            if cleaned not in PARTNER_CLIENT_CATEGORIES:
                raise ValueError(f"Unsupported client category: '{item}'.")
            if cleaned not in deduped:
                deduped.append(cleaned)
        return deduped

    @field_validator("current_security_approach")
    @classmethod
    def _validate_security_approach(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _strip_clean(v)
        if not cleaned:
            return None
        if cleaned not in PARTNER_SECURITY_APPROACHES:
            raise ValueError("Select a valid security management approach.")
        return cleaned

    @field_validator("partnership_interests")
    @classmethod
    def _validate_partnership_interests(cls, values: List[str]) -> List[str]:
        if not values:
            raise ValueError("Select at least one way your agency wants to work with SiteSecura.")
        deduped: List[str] = []
        for item in values:
            cleaned = _strip_clean(item)
            if cleaned not in PARTNER_INTEREST_OPTIONS:
                raise ValueError(f"Unsupported partnership interest option: '{item}'.")
            if cleaned not in deduped:
                deduped.append(cleaned)
        return deduped

    @field_validator("business_description")
    @classmethod
    def _validate_description(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = str(v).replace("\x00", "").strip()
        if not cleaned:
            return None
        if len(cleaned) > 1500:
            raise ValueError("Business description must be 1,500 characters or fewer.")
        return cleaned

    @field_validator("accuracy_confirmed")
    @classmethod
    def _require_accuracy_confirmation(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("You must confirm accuracy and that submission does not grant automatic approval.")
        return True

    @field_validator("privacy_acknowledged")
    @classmethod
    def _require_privacy_acknowledgement(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("You must agree to be contacted and acknowledge the Privacy Policy.")
        return True


class PartnerApplicationResponse(BaseModel):
    application_reference: str
    status: Literal["pending"] = "pending"
    submitted_at: datetime
    acknowledgement_email_status: Literal["queued", "deferred"]
    message: str


# =========================================================================
# Phase 1C: Admin Partner Application Management Schemas
# =========================================================================

PartnerApplicationStatus = Literal["pending", "under_review", "approved", "rejected", "withdrawn"]
PartnerAdminTransitionTarget = Literal["under_review", "approved", "rejected"]
PartnerAdminSortMode = Literal["newest", "oldest", "recently_updated"]
PartnerStatus = Literal["invited", "active", "suspended", "deactivated"]
PartnerInvitationStatus = Literal["pending", "accepted", "revoked", "expired"]


class AdminPartnerAccountSummary(BaseModel):
    id: uuid.UUID
    partner_reference: str
    status: PartnerStatus
    activated_at: Optional[datetime] = None
    created_at: datetime


class AdminPartnerInvitationSummary(BaseModel):
    id: uuid.UUID
    status: PartnerInvitationStatus
    invited_email: str
    expires_at: datetime
    accepted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    resend_count: int
    last_sent_at: Optional[datetime] = None
    created_at: datetime
    is_expired: bool = False


class AdminPartnerApplicationStatsResponse(BaseModel):
    total: int
    pending: int
    under_review: int
    approved: int
    rejected: int
    withdrawn: int


class AdminPartnerApplicationListItem(BaseModel):
    id: uuid.UUID
    application_reference: str
    business_name: str
    full_name: str
    business_type: str
    country: str
    client_website_count: str
    status: PartnerApplicationStatus
    created_at: datetime
    updated_at: datetime
    reviewed_at: Optional[datetime] = None


class AdminPartnerApplicationListResponse(BaseModel):
    items: List[AdminPartnerApplicationListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    stats: AdminPartnerApplicationStatsResponse


class AdminPartnerReviewerSummary(BaseModel):
    id: uuid.UUID
    name: Optional[str] = None
    email: str


class AdminPartnerAuditEventItem(BaseModel):
    id: uuid.UUID
    action: str
    actor_id: Optional[uuid.UUID] = None
    actor_name: Optional[str] = None
    actor_email: Optional[str] = None
    metadata: Dict[str, Any]
    created_at: datetime


class AdminPartnerEmailDeliverySummary(BaseModel):
    id: Optional[uuid.UUID] = None
    recipient_email: Optional[str] = None
    template_id: Optional[str] = None
    status: str
    provider: Optional[str] = None
    provider_message_id: Optional[str] = None
    attempt_count: int = 0
    is_retryable_failure: bool = False
    can_retry: bool = False
    last_error_code: Optional[str] = None
    last_error_message: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    bounced_at: Optional[datetime] = None
    complained_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None


class AdminPartnerApplicationDetailResponse(BaseModel):
    id: uuid.UUID
    application_reference: str
    status: PartnerApplicationStatus
    created_at: datetime
    updated_at: datetime
    reviewed_at: Optional[datetime] = None
    reviewer: Optional[AdminPartnerReviewerSummary] = None

    # Applicant Info
    full_name: str
    business_email: str
    phone_country_code: str
    phone_number: str
    country: str

    # Business Info
    business_name: str
    website_url: Optional[str] = None
    business_type: str
    city: str
    region: str
    social_profile_url: Optional[str] = None

    # Client Base & Intent
    client_website_count: str
    client_categories: List[str]
    current_security_approach: Optional[str] = None
    partnership_interests: List[str]
    business_description: Optional[str] = None

    # Private Admin Fields
    admin_notes: Optional[str] = None
    notes_updated_at: Optional[datetime] = None
    notes_updated_by: Optional[AdminPartnerReviewerSummary] = None
    audit_history: List[AdminPartnerAuditEventItem]
    email_deliveries: List[AdminPartnerEmailDeliverySummary]
    partner: Optional[AdminPartnerAccountSummary] = None
    latest_invitation: Optional[AdminPartnerInvitationSummary] = None
    invitations: List[AdminPartnerInvitationSummary] = Field(default_factory=list)


class AdminPartnerStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: PartnerAdminTransitionTarget
    expected_current_status: Optional[PartnerApplicationStatus] = None
    rejection_reason: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("rejection_reason")
    @classmethod
    def _clean_rejection_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerStatusUpdateResponse(BaseModel):
    application: AdminPartnerApplicationDetailResponse
    previous_status: PartnerApplicationStatus
    new_status: PartnerApplicationStatus
    notification_email_status: Optional[Literal["queued", "deferred", "skipped"]] = None


class AdminPartnerNotesUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_notes: str = Field(..., max_length=4000)

    @field_validator("admin_notes")
    @classmethod
    def _clean_admin_notes(cls, v: str) -> str:
        return (v or "").replace("\x00", "").strip()


# =========================================================================
# Phase 1D: Partner Account Activation, Invitations & Dashboard Schemas
# =========================================================================

class AdminPartnerInviteActionResponse(BaseModel):
    application: AdminPartnerApplicationDetailResponse
    invitation: AdminPartnerInvitationSummary
    partner: Optional[AdminPartnerAccountSummary] = None
    email_status: Optional[Literal["queued", "deferred", "skipped"]] = None
    message: str


class PartnerInvitationTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)

    @field_validator("token")
    @classmethod
    def _clean_token(cls, v: str) -> str:
        cleaned = (v or "").replace("\x00", "").strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("Invalid invitation token format.")
        return cleaned


class PartnerInvitationValidateResponse(BaseModel):
    valid: bool
    status: Literal["pending", "expired", "revoked", "accepted", "invalid", "unavailable"]
    message: str
    business_name: Optional[str] = None
    application_reference: Optional[str] = None
    invited_email: Optional[str] = None
    expires_at: Optional[datetime] = None


class PartnerInvitationAcceptResponse(BaseModel):
    partner_reference: str
    status: Literal["active"]
    business_name: str
    application_reference: str
    activated_at: datetime
    activation_email_status: Literal["queued", "deferred"]
    message: str


class PartnerMeResponse(BaseModel):
    partner_reference: str
    status: PartnerStatus
    activated_at: datetime
    business_name: str
    application_reference: str
    user_email: str
    user_name: Optional[str] = None


class PartnerCommissionStructure(BaseModel):
    first_eligible_payment_percent: int = 50
    recurring_eligible_payment_percent: int = 20
    duration_note: str
    eligibility_note: str


class PartnerChecklistItem(BaseModel):
    key: str
    label: str
    completed: bool
    detail: str


class PartnerUpcomingCapability(BaseModel):
    key: str
    title: str
    description: str
    badge: Literal["Coming soon"] = "Coming soon"


class PartnerDashboardResponse(BaseModel):
    partner_reference: str
    status: Literal["active"]
    activated_at: datetime
    application_reference: str
    business_name: str
    full_name: Optional[str] = None
    referral_metrics: "PartnerReferralMetrics"
    commission_structure: PartnerCommissionStructure
    onboarding_checklist: List[PartnerChecklistItem]
    upcoming_capabilities: List[PartnerUpcomingCapability]


class PartnerProfileResponse(BaseModel):
    partner_reference: str
    status: PartnerStatus
    activated_at: datetime
    application_reference: str
    business_name: str
    full_name: str
    business_email: str
    phone_country_code: str
    phone_number: str
    country: str
    website_url: Optional[str] = None
    business_type: str
    city: str
    region: str


# =========================================================================
# Phase 1E: Partner Referrals, Customer Confirmation & Attribution Schemas
# =========================================================================

PartnerReferralStatus = Literal[
    "awaiting_customer_confirmation",
    "customer_confirmed",
    "under_review",
    "approved",
    "rejected",
    "declined",
    "expired",
    "withdrawn",
]
PartnerReferralAdminTransitionTarget = Literal["under_review", "approved", "rejected"]
PartnerReferralConfirmationStatus = Literal["pending", "confirmed", "declined", "revoked", "expired"]
PartnerAttributionStatus = Literal["active", "revoked"]


class PartnerReferralMetrics(BaseModel):
    total: int = 0
    awaiting_customer_confirmation: int = 0
    customer_confirmed: int = 0
    under_review: int = 0
    approved: int = 0
    rejected: int = 0
    declined: int = 0
    expired: int = 0
    withdrawn: int = 0
    rejected_or_declined: int = 0


def validate_and_normalize_referral_website(raw_url: str) -> tuple[str, str]:
    """
    Strictly validates an HTTP(S) website URL without making any DNS/network calls,
    prevents SSRF targets (private/loopback/local/IP literals/embedded credentials),
    and returns `(normalized_url, normalized_domain)`.
    """
    import ipaddress
    from scanner.domain import normalize_domain, SSRFValidationError

    cleaned = (raw_url or "").replace("\x00", "").strip()
    if not cleaned:
        raise ValueError("Customer website URL is required.")
    if len(cleaned) > 500:
        raise ValueError("Customer website URL must not exceed 500 characters.")
    if any(ch.isspace() or ord(ch) < 32 for ch in cleaned) or "\\" in cleaned:
        raise ValueError("Customer website URL contains invalid whitespace or control characters.")

    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise ValueError("Website URL must start with http:// or https://.")
    if parsed.username or parsed.password:
        raise ValueError("Website URL must not contain embedded credentials.")
    if not parsed.netloc:
        raise ValueError("Website URL must include a valid domain name.")

    host_only = (parsed.hostname or "").strip().lower()
    try:
        ipaddress.ip_address(host_only)
        raise ValueError("Website URL must use a domain name rather than a raw IP address.")
    except ValueError as ip_exc:
        if "must use a domain name" in str(ip_exc):
            raise

    try:
        normalized_domain = normalize_domain(cleaned)
    except SSRFValidationError as s_err:
        raise ValueError(str(s_err)) from s_err

    try:
        ipaddress.ip_address(normalized_domain)
        raise ValueError("Website URL must use a domain name rather than a raw IP address.")
    except ValueError as ip_exc:
        if "must use a domain name" in str(ip_exc):
            raise

    normalized_url = f"{scheme}://{normalized_domain}"
    if parsed.port and not (
        (scheme == "http" and parsed.port == 80) or (scheme == "https" and parsed.port == 443)
    ):
        normalized_url = f"{normalized_url}:{parsed.port}"
    if parsed.path and parsed.path != "/":
        normalized_url = f"{normalized_url}{parsed.path}"

    return normalized_url[:500], normalized_domain


class PartnerReferralCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_business_name: str = Field(..., min_length=2, max_length=200)
    customer_contact_name: str = Field(..., min_length=2, max_length=150)
    customer_email: EmailStr
    website_url: str = Field(..., min_length=4, max_length=500)
    relationship_description: Optional[str] = Field(default=None, max_length=1500)
    business_type: Optional[str] = Field(default=None, max_length=80)
    estimated_website_count: Optional[str] = Field(default=None, max_length=32)
    additional_context: Optional[str] = Field(default=None, max_length=1500)
    partner_consent_confirmed: bool

    @field_validator("customer_business_name", "customer_contact_name")
    @classmethod
    def _validate_required_names(cls, v: str) -> str:
        cleaned = _strip_clean(v)
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("customer_email")
    @classmethod
    def _normalize_customer_email(cls, v: EmailStr) -> str:
        return str(v).strip().lower()

    @field_validator("website_url")
    @classmethod
    def _validate_website(cls, v: str) -> str:
        normalized_url, _ = validate_and_normalize_referral_website(v)
        return normalized_url

    @field_validator("relationship_description")
    @classmethod
    def _validate_rel_desc(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = str(v).replace("\x00", "").strip()
        if len(cleaned) > 1500:
            raise ValueError("Relationship context must be 1,500 characters or fewer.")
        return cleaned or None

    @field_validator("business_type")
    @classmethod
    def _clean_business_type(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _strip_clean(v)
        return cleaned or None

    @field_validator("estimated_website_count")
    @classmethod
    def _clean_est_count(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _strip_clean(v)
        if not cleaned:
            return None
        cleaned = _COUNT_ALIASES.get(cleaned, cleaned)
        if cleaned not in PARTNER_CLIENT_WEBSITE_COUNTS:
            raise ValueError("Select a valid estimated website count range.")
        return cleaned

    @field_validator("additional_context")
    @classmethod
    def _clean_additional(cls, v: Optional[str]) -> Optional[str]:
        cleaned = (v or "").replace("\x00", "").strip()
        return cleaned or None

    @field_validator("partner_consent_confirmed")
    @classmethod
    def _require_consent(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("You must confirm permission to share the customer's business contact details.")
        return True


class PartnerReferralCreateResponse(BaseModel):
    id: uuid.UUID
    referral_reference: str
    status: PartnerReferralStatus
    normalized_website_domain: str
    expires_at: datetime
    confirmation_email_status: Literal["queued", "deferred"]
    message: str


class PartnerReferralListItem(BaseModel):
    id: uuid.UUID
    referral_reference: str
    customer_business_name: str
    customer_contact_name: str
    normalized_website_domain: str
    status: PartnerReferralStatus
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
    customer_confirmed_at: Optional[datetime] = None


class PartnerReferralListResponse(BaseModel):
    items: List[PartnerReferralListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    metrics: PartnerReferralMetrics


class PartnerReferralDetailResponse(BaseModel):
    id: uuid.UUID
    referral_reference: str
    customer_business_name: str
    customer_contact_name: str
    customer_email_masked: str
    submitted_website_url: str
    normalized_website_domain: str
    business_type: Optional[str] = None
    estimated_website_count: Optional[str] = None
    relationship_description: Optional[str] = None
    status: PartnerReferralStatus
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
    customer_confirmed_at: Optional[datetime] = None
    customer_declined_at: Optional[datetime] = None
    admin_reviewed_at: Optional[datetime] = None
    customer_visible_rejection_reason: Optional[str] = None
    attribution_status: Optional[PartnerAttributionStatus] = None
    attributed_at: Optional[datetime] = None
    can_resend_confirmation: bool = False
    can_withdraw: bool = False
    confirmation_last_sent_at: Optional[datetime] = None
    confirmation_resend_count: int = 0


class PartnerReferralActionResponse(BaseModel):
    referral: PartnerReferralDetailResponse
    email_status: Optional[Literal["queued", "deferred", "skipped"]] = None
    message: str


class CustomerReferralTokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)

    @field_validator("token")
    @classmethod
    def _clean_ref_token(cls, v: str) -> str:
        cleaned = (v or "").replace("\x00", "").strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("Invalid referral confirmation token format.")
        return cleaned


class CustomerReferralValidateResponse(BaseModel):
    valid: bool
    status: Literal["pending", "confirmed", "declined", "revoked", "expired", "invalid", "unavailable"]
    message: str
    referral_reference: Optional[str] = None
    partner_business_name: Optional[str] = None
    customer_business_name: Optional[str] = None
    submitted_website_domain: Optional[str] = None
    invited_email: Optional[str] = None
    expires_at: Optional[datetime] = None


DomainConsistencyStatus = Literal[
    "matched_website_in_org",
    "no_websites_in_org_admin_review_required",
    "different_domain_in_org_admin_review_required",
    "no_organization_selected",
]


class CustomerEligibleOrganizationItem(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    organization_type: str
    member_role: str
    current_plan: str
    eligible: bool
    ineligible_reason: Optional[str] = None
    website_domains: List[str] = Field(default_factory=list)
    domain_match_status: DomainConsistencyStatus


class CustomerEligibleOrganizationsResponse(BaseModel):
    organizations: List[CustomerEligibleOrganizationItem]


class CustomerReferralConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)
    organization_id: uuid.UUID

    @field_validator("token")
    @classmethod
    def _clean_confirm_token(cls, v: str) -> str:
        cleaned = (v or "").replace("\x00", "").strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("Invalid confirmation token format.")
        return cleaned


class CustomerReferralConfirmResponse(BaseModel):
    referral_reference: str
    status: Literal["customer_confirmed"]
    organization_name: str
    confirmed_at: datetime
    confirmation_email_status: Literal["queued", "deferred"]
    message: str


class CustomerReferralDeclineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)
    reason: Optional[str] = Field(default=None, max_length=300)

    @field_validator("token")
    @classmethod
    def _clean_decline_token(cls, v: str) -> str:
        cleaned = (v or "").replace("\x00", "").strip()
        if not cleaned or any(ch.isspace() for ch in cleaned):
            raise ValueError("Invalid confirmation token format.")
        return cleaned

    @field_validator("reason")
    @classmethod
    def _clean_decline_reason(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class CustomerReferralDeclineResponse(BaseModel):
    referral_reference: str
    status: Literal["declined"]
    declined_at: datetime
    message: str


class AdminPartnerReferralStatsResponse(BaseModel):
    total: int
    awaiting_customer_confirmation: int
    customer_confirmed: int
    under_review: int
    approved: int
    rejected: int
    declined: int
    expired: int
    withdrawn: int


class AdminPartnerReferralListItem(BaseModel):
    id: uuid.UUID
    referral_reference: str
    partner_id: uuid.UUID
    partner_reference: str
    partner_business_name: str
    customer_business_name: str
    customer_contact_name: str
    customer_email_normalized: str
    normalized_website_domain: str
    status: PartnerReferralStatus
    created_at: datetime
    updated_at: datetime
    customer_confirmed_at: Optional[datetime] = None


class AdminPartnerReferralListResponse(BaseModel):
    items: List[AdminPartnerReferralListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    stats: AdminPartnerReferralStatsResponse


class AdminReferralEligibilityChecks(BaseModel):
    partner_active: bool
    customer_confirmation_completed: bool
    customer_email_verified: bool
    organization_ownership_verified: bool
    organization_not_attributed: bool
    no_prior_paid_subscription: bool
    no_conflicting_referral: bool
    not_expired_or_withdrawn: bool
    domain_consistency_status: DomainConsistencyStatus
    all_hard_checks_passed: bool
    blocking_reasons: List[str] = Field(default_factory=list)


class AdminReferralPartnerSummary(BaseModel):
    partner_id: uuid.UUID
    partner_reference: str
    partner_status: PartnerStatus
    application_reference: str
    business_name: str
    business_email: str


class AdminReferralOrganizationSummary(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    organization_type: str
    current_plan: str
    owner_verified: bool
    member_role: Optional[str] = None
    website_domains: List[str] = Field(default_factory=list)


class AdminReferralCustomerUserSummary(BaseModel):
    user_id: uuid.UUID
    email: str
    name: Optional[str] = None
    is_active: bool


class AdminReferralAttributionSummary(BaseModel):
    id: uuid.UUID
    partner_id: uuid.UUID
    organization_id: uuid.UUID
    status: PartnerAttributionStatus
    attributed_at: datetime


class AdminPartnerReferralDetailResponse(BaseModel):
    id: uuid.UUID
    referral_reference: str
    status: PartnerReferralStatus
    created_at: datetime
    updated_at: datetime
    expires_at: datetime
    customer_confirmed_at: Optional[datetime] = None
    customer_declined_at: Optional[datetime] = None
    admin_reviewed_at: Optional[datetime] = None
    reviewer: Optional[AdminPartnerReviewerSummary] = None

    # Submitted Customer Info
    customer_business_name: str
    customer_contact_name: str
    customer_email_normalized: str
    submitted_website_url: str
    normalized_website_domain: str
    business_type: Optional[str] = None
    estimated_website_count: Optional[str] = None
    relationship_description: Optional[str] = None
    additional_context: Optional[str] = None
    partner_consent_confirmed: bool

    # Related Verified Context
    partner: AdminReferralPartnerSummary
    customer_user: Optional[AdminReferralCustomerUserSummary] = None
    selected_organization: Optional[AdminReferralOrganizationSummary] = None
    eligibility_checks: AdminReferralEligibilityChecks
    attribution: Optional[AdminReferralAttributionSummary] = None

    # Private & External Decisions
    customer_visible_rejection_reason: Optional[str] = None
    rejection_reason: Optional[str] = None
    admin_notes: Optional[str] = None
    confirmation_status: Optional[PartnerReferralConfirmationStatus] = None
    confirmation_expires_at: Optional[datetime] = None
    confirmation_last_sent_at: Optional[datetime] = None
    confirmation_resend_count: int = 0
    audit_history: List[AdminPartnerAuditEventItem] = Field(default_factory=list)
    email_deliveries: List[AdminPartnerEmailDeliverySummary] = Field(default_factory=list)


class AdminPartnerReferralStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: PartnerReferralAdminTransitionTarget
    expected_current_status: Optional[PartnerReferralStatus] = None
    rejection_reason: Optional[str] = Field(default=None, max_length=1000)
    customer_visible_rejection_reason: Optional[str] = Field(default=None, max_length=500)

    @field_validator("rejection_reason", "customer_visible_rejection_reason")
    @classmethod
    def _clean_reason_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerReferralStatusUpdateResponse(BaseModel):
    referral: AdminPartnerReferralDetailResponse
    previous_status: PartnerReferralStatus
    new_status: PartnerReferralStatus
    notification_email_status: Optional[Literal["queued", "deferred", "skipped"]] = None


class AdminPartnerReferralNotesUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_notes: str = Field(..., max_length=4000)

    @field_validator("admin_notes")
    @classmethod
    def _clean_admin_ref_notes(cls, v: str) -> str:
        return (v or "").replace("\x00", "").strip()


# =========================================================================
# Phase 1F: Commission Engine, Payment Attribution & Ledger Schemas
# =========================================================================

PartnerCommissionEntryType = Literal[
    "first_payment",
    "recurring_payment",
    "refund_reversal",
    "chargeback_reversal",
    "adjustment",
]

PartnerCommissionStatus = Literal[
    "pending",
    "eligible",
    "held",
    "settled",
    "reversed",
    "adjusted",
    "voided",
]

PartnerCommissionSortMode = Literal["newest", "oldest", "highest_amount", "lowest_amount"]


class PartnerCommissionCurrencySummary(BaseModel):
    currency: str
    total_entries: int = 0
    first_payment_entries: int = 0
    recurring_payment_entries: int = 0
    reversal_entries: int = 0
    adjustment_entries: int = 0
    gross_earned_minor: int = 0
    first_payment_minor: int = 0
    recurring_payment_minor: int = 0
    pending_minor: int = 0
    held_minor: int = 0
    eligible_minor: int = 0
    settled_minor: int = 0
    reversed_minor: int = 0
    adjustment_minor: int = 0
    net_recorded_minor: int = 0
    gross_earned_display: str
    first_payment_display: str
    recurring_payment_display: str
    pending_display: str
    held_display: str
    eligible_display: str = "0"
    settled_display: str = "0"
    reversed_display: str
    adjustment_display: str
    net_recorded_display: str
    minimum_threshold_minor: Optional[int] = None
    minimum_threshold_display: Optional[str] = None
    meets_minimum_threshold: Optional[bool] = None
    remaining_to_threshold_minor: Optional[int] = None
    remaining_to_threshold_display: Optional[str] = None


class PartnerCommissionSummaryResponse(BaseModel):
    currencies: List[PartnerCommissionCurrencySummary] = Field(default_factory=list)
    total_entries: int = 0
    first_payment_count: int = 0
    recurring_payment_count: int = 0
    reversal_count: int = 0
    attributed_customers_count: int = 0
    hold_days_configured: Optional[int] = None
    commission_rules: PartnerCommissionStructure
    payout_notice: str = (
        "Commissions are calculated on tax-excluded collected revenue in the customer's billing currency "
        "after verified customer attribution and eligible payment checks."
    )


class PartnerCommissionListItem(BaseModel):
    id: uuid.UUID
    entry_reference: str
    entry_type: PartnerCommissionEntryType
    status: PartnerCommissionStatus
    commission_rate_bps: int
    rate_percentage_label: str
    eligible_amount_minor: int
    eligible_amount_display: str
    commission_amount_minor: int
    commission_amount_display: str
    currency: str
    customer_organization_name: str
    customer_website_domain: Optional[str] = None
    plan_label: Optional[str] = None
    billing_interval: Optional[str] = None
    original_entry_id: Optional[uuid.UUID] = None
    original_entry_reference: Optional[str] = None
    hold_until: Optional[datetime] = None
    created_at: datetime


class PartnerCommissionListResponse(BaseModel):
    items: List[PartnerCommissionListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    currencies: List[PartnerCommissionCurrencySummary] = Field(default_factory=list)


class PartnerCommissionLinkedEntryItem(BaseModel):
    id: uuid.UUID
    entry_reference: str
    entry_type: PartnerCommissionEntryType
    status: PartnerCommissionStatus
    commission_amount_minor: int
    commission_amount_display: str
    currency: str
    reason: Optional[str] = None
    created_at: datetime


class PartnerCommissionDetailResponse(BaseModel):
    id: uuid.UUID
    entry_reference: str
    entry_type: PartnerCommissionEntryType
    status: PartnerCommissionStatus
    commission_rate_bps: int
    rate_percentage_label: str
    eligible_amount_minor: int
    eligible_amount_display: str
    commission_amount_minor: int
    commission_amount_display: str
    net_after_reversals_minor: int
    net_after_reversals_display: str
    currency: str
    customer_organization_name: str
    customer_website_domain: Optional[str] = None
    attribution_id: uuid.UUID
    attributed_at: Optional[datetime] = None
    plan_label: Optional[str] = None
    billing_interval: Optional[str] = None
    hold_until: Optional[datetime] = None
    reason: Optional[str] = None
    calculation_explanation: str
    calculation_breakdown: Dict[str, Any] = Field(default_factory=dict)
    original_entry: Optional[PartnerCommissionLinkedEntryItem] = None
    linked_entries: List[PartnerCommissionLinkedEntryItem] = Field(default_factory=list)
    created_at: datetime


class AdminPartnerCommissionStatsResponse(BaseModel):
    total_entries: int = 0
    pending_count: int = 0
    eligible_count: int = 0
    held_count: int = 0
    settled_count: int = 0
    reversed_count: int = 0
    adjusted_count: int = 0
    voided_count: int = 0
    requires_admin_review_count: int = 0
    first_payment_count: int = 0
    recurring_payment_count: int = 0
    reversal_count: int = 0
    adjustment_count: int = 0
    currencies: List[PartnerCommissionCurrencySummary] = Field(default_factory=list)


class AdminPartnerCommissionListItem(BaseModel):
    id: uuid.UUID
    entry_reference: str
    entry_type: PartnerCommissionEntryType
    status: PartnerCommissionStatus
    partner_id: uuid.UUID
    partner_reference: str
    partner_business_name: str
    partner_status_at_creation: str
    customer_organization_id: uuid.UUID
    customer_organization_name: str
    attribution_id: uuid.UUID
    payment_transaction_id: Optional[uuid.UUID] = None
    provider: str
    provider_payment_reference: Optional[str] = None
    commission_rate_bps: int
    rate_percentage_label: str
    eligible_amount_minor: int
    eligible_amount_display: str
    commission_amount_minor: int
    commission_amount_display: str
    currency: str
    requires_admin_review: bool = False
    hold_until: Optional[datetime] = None
    created_at: datetime


class AdminPartnerCommissionListResponse(BaseModel):
    items: List[AdminPartnerCommissionListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    stats: AdminPartnerCommissionStatsResponse


class AdminPartnerCommissionDetailResponse(BaseModel):
    id: uuid.UUID
    entry_reference: str
    entry_type: PartnerCommissionEntryType
    status: PartnerCommissionStatus
    commission_rate_bps: int
    rate_percentage_label: str
    eligible_amount_minor: int
    eligible_amount_display: str
    commission_amount_minor: int
    commission_amount_display: str
    net_after_reversals_minor: int
    net_after_reversals_display: str
    currency: str

    # Partner & Attribution Context
    partner_id: uuid.UUID
    partner_reference: str
    partner_business_name: str
    partner_status: str
    partner_status_at_creation: str
    attribution_id: uuid.UUID
    attribution_status: str
    attributed_at: Optional[datetime] = None
    customer_organization_id: uuid.UUID
    customer_organization_name: str
    customer_website_domain: Optional[str] = None

    # Payment & Provider Traceability
    subscription_id: Optional[uuid.UUID] = None
    payment_transaction_id: Optional[uuid.UUID] = None
    provider: str
    provider_payment_reference: Optional[str] = None
    provider_event_reference: Optional[str] = None
    provider_reversal_reference: Optional[str] = None
    plan_label: Optional[str] = None
    billing_interval: Optional[str] = None
    requires_admin_review: bool = False
    hold_until: Optional[datetime] = None
    reason: Optional[str] = None
    calculation_explanation: str
    calculation_metadata: Dict[str, Any] = Field(default_factory=dict)

    # Linked & Audit History
    original_entry: Optional[PartnerCommissionLinkedEntryItem] = None
    linked_entries: List[PartnerCommissionLinkedEntryItem] = Field(default_factory=list)
    audit_history: List[AdminPartnerAuditEventItem] = Field(default_factory=list)
    created_at: datetime


class AdminPartnerCommissionAdjustmentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    adjustment_amount_minor: int = Field(..., ge=-100_000_000, le=100_000_000)
    currency: str = Field(..., min_length=3, max_length=10)
    reason: str = Field(..., min_length=5, max_length=1000)

    @field_validator("currency")
    @classmethod
    def _clean_adj_currency(cls, v: str) -> str:
        return (v or "").strip().lower()

    @field_validator("reason")
    @classmethod
    def _clean_adj_reason(cls, v: str) -> str:
        cleaned = (v or "").replace("\x00", "").strip()
        if len(cleaned) < 5:
            raise ValueError("Adjustment reason must be at least 5 characters.")
        return cleaned


class AdminPartnerCommissionAdjustmentResponse(BaseModel):
    adjustment: AdminPartnerCommissionListItem
    original_entry_id: uuid.UUID
    original_entry_status: PartnerCommissionStatus


class AdminPartnerCommissionReconcileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dry_run: bool = True
    organization_id: Optional[uuid.UUID] = None
    partner_id: Optional[uuid.UUID] = None
    limit: int = Field(default=250, ge=1, le=2000)


class AdminPartnerCommissionDiscrepancyItem(BaseModel):
    discrepancy_type: str
    severity: Literal["info", "warning", "error"]
    payment_transaction_id: Optional[uuid.UUID] = None
    commission_entry_id: Optional[uuid.UUID] = None
    organization_id: Optional[uuid.UUID] = None
    partner_id: Optional[uuid.UUID] = None
    currency: Optional[str] = None
    summary: str
    repaired: bool = False
    repair_outcome: Optional[str] = None


class AdminPartnerCommissionReconcileResponse(BaseModel):
    dry_run: bool
    scanned_transactions: int = 0
    scanned_ledger_entries: int = 0
    discrepancies_found: int = 0
    repairs_applied: int = 0
    missing_commissions_detected: int = 0
    missing_refund_reversals_detected: int = 0
    missing_dispute_actions_detected: int = 0
    inconsistencies_detected: int = 0
    items: List[AdminPartnerCommissionDiscrepancyItem] = Field(default_factory=list)


# =========================================================================
# Phase 1G: Partner Payout Profiles, Batches & Settlement Schemas
# =========================================================================

PartnerPayoutMethod = Literal["bank_transfer", "upi"]
PartnerPayoutProfileStatus = Literal["not_submitted", "pending_review", "verified", "rejected", "needs_update"]
PartnerPayoutProfileTransitionTarget = Literal["verified", "rejected", "needs_update"]
PartnerPayoutBatchStatus = Literal[
    "draft",
    "pending_review",
    "approved",
    "processing",
    "completed",
    "partially_completed",
    "cancelled",
]
PartnerPayoutStatus = Literal[
    "draft",
    "pending_review",
    "approved",
    "processing",
    "paid",
    "rejected",
    "failed",
    "cancelled",
    "on_hold",
]
PartnerPayoutSortMode = Literal["newest", "oldest", "highest_amount", "lowest_amount"]

SUPPORTED_PAYOUT_COUNTRIES: tuple[str, ...] = (
    "IN",
    "US",
    "GB",
    "CA",
    "AU",
    "DE",
    "FR",
    "NL",
    "IE",
    "SG",
    "AE",
)


class PartnerPayoutProfileUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payout_method: PartnerPayoutMethod
    account_holder_name: str = Field(..., min_length=2, max_length=150)
    country_code: str = Field(..., min_length=2, max_length=2)
    currency: Literal["inr", "usd"]

    # Bank Transfer fields (nullable for UPI)
    bank_name: Optional[str] = Field(default=None, max_length=150)
    account_type: Optional[Literal["checking", "savings", "business"]] = None
    account_number: Optional[str] = Field(default=None, max_length=34)
    confirm_account_number: Optional[str] = Field(default=None, max_length=34)
    ifsc_code: Optional[str] = Field(default=None, max_length=16)
    routing_number: Optional[str] = Field(default=None, max_length=16)
    swift_bic: Optional[str] = Field(default=None, max_length=11)
    iban: Optional[str] = Field(default=None, max_length=34)

    # UPI field
    upi_id: Optional[str] = Field(default=None, max_length=120)

    is_default: bool = True

    @field_validator("account_holder_name", "bank_name", mode="before")
    @classmethod
    def _clean_text_field(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = " ".join(str(v).replace("\x00", "").split()).strip()
        return cleaned or None

    @field_validator("country_code", mode="before")
    @classmethod
    def _clean_country(cls, v: str) -> str:
        code = str(v or "").strip().upper()
        if code not in SUPPORTED_PAYOUT_COUNTRIES:
            raise ValueError(
                f"Country '{code}' is not in the currently supported payout country list ({', '.join(SUPPORTED_PAYOUT_COUNTRIES)})."
            )
        return code

    @field_validator("currency", mode="before")
    @classmethod
    def _clean_currency(cls, v: str) -> str:
        return str(v or "").strip().lower()


class PartnerPayoutProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payout_method: Optional[PartnerPayoutMethod] = None
    account_holder_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    country_code: Optional[str] = Field(default=None, min_length=2, max_length=2)
    currency: Optional[Literal["inr", "usd"]] = None
    bank_name: Optional[str] = Field(default=None, max_length=150)
    account_type: Optional[Literal["checking", "savings", "business"]] = None
    account_number: Optional[str] = Field(default=None, max_length=34)
    confirm_account_number: Optional[str] = Field(default=None, max_length=34)
    ifsc_code: Optional[str] = Field(default=None, max_length=16)
    routing_number: Optional[str] = Field(default=None, max_length=16)
    swift_bic: Optional[str] = Field(default=None, max_length=11)
    iban: Optional[str] = Field(default=None, max_length=34)
    upi_id: Optional[str] = Field(default=None, max_length=120)
    is_default: Optional[bool] = None

    @field_validator("account_holder_name", "bank_name", mode="before")
    @classmethod
    def _clean_upd_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = " ".join(str(v).replace("\x00", "").split()).strip()
        return cleaned or None

    @field_validator("country_code", mode="before")
    @classmethod
    def _clean_upd_country(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        code = str(v).strip().upper()
        if code not in SUPPORTED_PAYOUT_COUNTRIES:
            raise ValueError(f"Unsupported payout country code '{code}'.")
        return code

    @field_validator("currency", mode="before")
    @classmethod
    def _clean_upd_curr(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return str(v).strip().lower()


class PartnerPayoutProfileItem(BaseModel):
    id: uuid.UUID
    profile_reference: str
    payout_method: PartnerPayoutMethod
    account_holder_name: str
    country_code: str
    currency: str
    bank_name: Optional[str] = None
    account_type: Optional[str] = None
    masked_account_number: Optional[str] = None
    masked_routing_number: Optional[str] = None
    ifsc_code: Optional[str] = None
    swift_bic: Optional[str] = None
    masked_iban: Optional[str] = None
    masked_upi_id: Optional[str] = None
    masked_destination: str
    verification_status: PartnerPayoutProfileStatus
    verification_method: Optional[str] = None
    verification_notes: Optional[str] = None
    verified_at: Optional[datetime] = None
    is_default: bool
    is_active: bool
    is_locked_by_payout: bool = False
    created_at: datetime
    updated_at: datetime


class PartnerPayoutProfileListResponse(BaseModel):
    items: List[PartnerPayoutProfileItem]
    encryption_configured: bool
    supported_countries: List[str]
    supported_currencies: List[str]


class AdminPartnerPayoutProfileItem(PartnerPayoutProfileItem):
    partner_id: uuid.UUID
    partner_reference: str
    partner_business_name: str
    partner_status: str
    admin_notes: Optional[str] = None


class AdminPartnerPayoutProfileListResponse(BaseModel):
    items: List[AdminPartnerPayoutProfileItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminPartnerPayoutProfileVerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: PartnerPayoutProfileTransitionTarget
    verification_notes: Optional[str] = Field(default=None, max_length=1000)
    admin_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("verification_notes", "admin_notes")
    @classmethod
    def _clean_verify_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerPayoutProfileVerifyResponse(BaseModel):
    profile: AdminPartnerPayoutProfileItem
    previous_status: PartnerPayoutProfileStatus
    new_status: PartnerPayoutProfileStatus
    notification_email_status: Optional[Literal["queued", "deferred", "skipped"]] = None


class PartnerPayoutCurrencySummary(BaseModel):
    currency: str
    total_payouts: int = 0
    paid_count: int = 0
    pending_review_count: int = 0
    approved_count: int = 0
    processing_count: int = 0
    on_hold_count: int = 0
    failed_count: int = 0
    paid_total_minor: int = 0
    paid_total_display: str
    pending_review_minor: int = 0
    pending_review_display: str
    approved_minor: int = 0
    approved_display: str
    processing_minor: int = 0
    processing_display: str
    last_paid_at: Optional[datetime] = None


class PartnerPayoutSummaryResponse(BaseModel):
    currencies: List[PartnerPayoutCurrencySummary] = Field(default_factory=list)
    payout_profile_status: PartnerPayoutProfileStatus = "not_submitted"
    payout_profile_reference: Optional[str] = None
    has_verified_profile: bool = False
    commission_hold_days: Optional[int] = None
    minimum_threshold_inr_paise: Optional[int] = None
    minimum_threshold_usd_cents: Optional[int] = None
    minimum_threshold_inr_display: Optional[str] = None
    minimum_threshold_usd_display: Optional[str] = None
    policy_configured: bool = False
    hold_policy_notice: str
    threshold_notice: str
    status_explanations: Dict[str, str]


class PartnerPayoutListItem(BaseModel):
    id: uuid.UUID
    payout_reference: str
    batch_id: Optional[uuid.UUID] = None
    batch_reference: Optional[str] = None
    currency: str
    status: PartnerPayoutStatus
    status_explanation: str
    payout_method_snapshot: str
    masked_destination_snapshot: str
    gross_commission_amount_minor: int
    gross_commission_display: str
    reversal_amount_minor: int
    reversal_display: str
    adjustment_amount_minor: int
    adjustment_display: str
    net_payout_amount_minor: int
    net_payout_display: str
    entry_count: int
    settlement_period_start: datetime
    settlement_period_end: datetime
    paid_at: Optional[datetime] = None
    external_payment_reference: Optional[str] = None
    created_at: datetime


class PartnerPayoutListResponse(BaseModel):
    items: List[PartnerPayoutListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    currencies: List[PartnerPayoutCurrencySummary] = Field(default_factory=list)


class PartnerPayoutCommissionItem(BaseModel):
    id: uuid.UUID
    commission_ledger_entry_id: uuid.UUID
    entry_reference: str
    entry_type: PartnerCommissionEntryType
    commission_amount_minor: int
    commission_amount_display: str
    currency: str
    is_released: bool = False
    created_at: datetime


class PartnerPayoutTimelineEvent(BaseModel):
    event_key: str
    label: str
    timestamp: Optional[datetime] = None
    detail: Optional[str] = None


class PartnerPayoutDetailResponse(PartnerPayoutListItem):
    minimum_threshold_minor: Optional[int] = None
    minimum_threshold_display: Optional[str] = None
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    processing_started_at: Optional[datetime] = None
    external_payment_method: Optional[str] = None
    confirmed_paid_amount_minor: Optional[int] = None
    confirmed_paid_amount_display: Optional[str] = None
    rejection_reason: Optional[str] = None
    failure_reason: Optional[str] = None
    hold_reason: Optional[str] = None
    items: List[PartnerPayoutCommissionItem] = Field(default_factory=list)
    timeline: List[PartnerPayoutTimelineEvent] = Field(default_factory=list)


class AdminPartnerPayoutPreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: Literal["inr", "usd"]
    settlement_period_start: datetime
    settlement_period_end: datetime
    partner_id: Optional[uuid.UUID] = None
    include_pending_if_no_hold_policy: bool = False


class AdminPartnerPayoutPreviewIncludedPartner(BaseModel):
    partner_id: uuid.UUID
    partner_reference: str
    partner_business_name: str
    payout_profile_id: uuid.UUID
    payout_profile_reference: str
    masked_destination: str
    verification_status: PartnerPayoutProfileStatus
    entry_count: int
    gross_commission_amount_minor: int
    reversal_amount_minor: int
    adjustment_amount_minor: int
    net_payout_amount_minor: int
    net_payout_display: str
    commission_references: List[str] = Field(default_factory=list)


class AdminPartnerPayoutPreviewExcludedItem(BaseModel):
    partner_id: Optional[uuid.UUID] = None
    partner_reference: Optional[str] = None
    partner_business_name: Optional[str] = None
    commission_entry_id: Optional[uuid.UUID] = None
    commission_reference: Optional[str] = None
    amount_minor: int = 0
    amount_display: str = ""
    currency: str
    reason_code: str
    reason_detail: str


class AdminPartnerPayoutPreviewResponse(BaseModel):
    currency: str
    settlement_period_start: datetime
    settlement_period_end: datetime
    eligible_partner_count: int
    eligible_entry_count: int
    total_payout_amount_minor: int
    total_payout_display: str
    minimum_threshold_minor: Optional[int] = None
    minimum_threshold_display: Optional[str] = None
    hold_days_configured: Optional[int] = None
    policy_ready: bool = True
    policy_warnings: List[str] = Field(default_factory=list)
    require_verified_profile: bool = True
    included_partners: List[AdminPartnerPayoutPreviewIncludedPartner] = Field(default_factory=list)
    excluded_items: List[AdminPartnerPayoutPreviewExcludedItem] = Field(default_factory=list)


class AdminPartnerPayoutBatchCreateRequest(AdminPartnerPayoutPreviewRequest):
    submit_for_review: bool = True
    notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("notes")
    @classmethod
    def _clean_batch_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerPayoutBatchItem(BaseModel):
    id: uuid.UUID
    batch_reference: str
    currency: str
    settlement_period_start: datetime
    settlement_period_end: datetime
    total_partners: int
    total_payout_amount_minor: int
    total_payout_display: str
    status: PartnerPayoutBatchStatus
    notes: Optional[str] = None
    created_at: datetime
    approved_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class AdminPartnerPayoutBatchListResponse(BaseModel):
    items: List[AdminPartnerPayoutBatchItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminPartnerPayoutStatsResponse(BaseModel):
    total_payouts: int = 0
    draft_count: int = 0
    pending_review_count: int = 0
    approved_count: int = 0
    processing_count: int = 0
    paid_count: int = 0
    rejected_count: int = 0
    failed_count: int = 0
    cancelled_count: int = 0
    on_hold_count: int = 0
    post_payout_discrepancy_count: int = 0
    currencies: List[PartnerPayoutCurrencySummary] = Field(default_factory=list)


class AdminPartnerPayoutListItem(PartnerPayoutListItem):
    partner_id: uuid.UUID
    partner_reference: str
    partner_business_name: str
    partner_status: str
    payout_profile_id: uuid.UUID
    payout_profile_verification_status: PartnerPayoutProfileStatus
    post_payout_discrepancy: bool = False


class AdminPartnerPayoutListResponse(BaseModel):
    items: List[AdminPartnerPayoutListItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    stats: AdminPartnerPayoutStatsResponse


class AdminPartnerPayoutDetailResponse(AdminPartnerPayoutListItem):
    minimum_threshold_minor: Optional[int] = None
    minimum_threshold_display: Optional[str] = None
    submitted_at: Optional[datetime] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[AdminPartnerReviewerSummary] = None
    processing_started_at: Optional[datetime] = None
    paid_by: Optional[AdminPartnerReviewerSummary] = None
    external_payment_method: Optional[str] = None
    confirmed_paid_amount_minor: Optional[int] = None
    confirmed_paid_amount_display: Optional[str] = None
    rejection_reason: Optional[str] = None
    failure_reason: Optional[str] = None
    hold_reason: Optional[str] = None
    admin_notes: Optional[str] = None
    items: List[PartnerPayoutCommissionItem] = Field(default_factory=list)
    timeline: List[PartnerPayoutTimelineEvent] = Field(default_factory=list)
    audit_history: List[AdminPartnerAuditEventItem] = Field(default_factory=list)


class AdminPartnerPayoutBatchDetailResponse(BaseModel):
    batch: AdminPartnerPayoutBatchItem
    payouts: List[AdminPartnerPayoutListItem] = Field(default_factory=list)


class AdminPartnerPayoutBatchCreateResponse(BaseModel):
    batch: AdminPartnerPayoutBatchItem
    payouts: List[AdminPartnerPayoutListItem] = Field(default_factory=list)
    excluded_items: List[AdminPartnerPayoutPreviewExcludedItem] = Field(default_factory=list)


class AdminPartnerPayoutApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm_approval: bool = Field(default=False)
    admin_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("admin_notes")
    @classmethod
    def _clean_approve_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerPayoutReasonRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=5, max_length=1000)
    admin_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("reason", "admin_notes")
    @classmethod
    def _clean_reason_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerPayoutProcessingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    admin_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("admin_notes")
    @classmethod
    def _clean_proc_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerPayoutMarkPaidRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    external_payment_reference: str = Field(..., min_length=4, max_length=150)
    paid_at: datetime
    external_payment_method: str = Field(..., min_length=2, max_length=64)
    confirmed_paid_amount_minor: int = Field(..., gt=0)
    currency: Literal["inr", "usd"]
    admin_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("external_payment_reference", "external_payment_method", "admin_notes")
    @classmethod
    def _clean_paid_str(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.replace("\x00", "").strip()
        return cleaned or None


class AdminPartnerPayoutTransitionResponse(BaseModel):
    payout: AdminPartnerPayoutDetailResponse
    previous_status: PartnerPayoutStatus
    new_status: PartnerPayoutStatus
    notification_email_status: Optional[Literal["queued", "deferred", "skipped"]] = None


class AdminPartnerPayoutReconcileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dry_run: bool = True
    currency: Optional[Literal["inr", "usd"]] = None
    limit: int = Field(default=250, ge=1, le=2000)
    cursor_after_created_at: Optional[datetime] = None
    cursor_after_id: Optional[uuid.UUID] = None
    scan_all: bool = False


class AdminPartnerPayoutDiscrepancyItem(BaseModel):
    discrepancy_type: str
    severity: Literal["info", "warning", "error"]
    payout_id: Optional[uuid.UUID] = None
    payout_reference: Optional[str] = None
    commission_entry_id: Optional[uuid.UUID] = None
    currency: Optional[str] = None
    summary: str
    repaired: bool = False
    repair_outcome: Optional[str] = None


class AdminPartnerPayoutReconcileResponse(BaseModel):
    dry_run: bool
    scanned_payouts: int = 0
    discrepancies_found: int = 0
    repairs_applied: int = 0
    has_more: bool = False
    next_cursor_created_at: Optional[datetime] = None
    next_cursor_id: Optional[uuid.UUID] = None
    items: List[AdminPartnerPayoutDiscrepancyItem] = Field(default_factory=list)


# =========================================================================
# Phase 1M: Agency Partner Admin Center, Overview, Directory & Preview
# =========================================================================

class AdminAgencyPartnerEmailCounts(BaseModel):
    total: int = 0
    queued_or_pending: int = 0
    sent_or_delivered: int = 0
    failed_or_bounced: int = 0


class AdminAgencyPartnerPendingActions(BaseModel):
    pending_applications: int = 0
    under_review_applications: int = 0
    approved_awaiting_invitation: int = 0
    pending_invitations: int = 0
    expired_or_revoked_invitations: int = 0
    referrals_awaiting_admin_review: int = 0
    pending_payout_profiles: int = 0
    pending_payouts: int = 0
    draft_or_pending_batches: int = 0


class AdminAgencyPartnerOverviewResponse(BaseModel):
    applications_total: int = 0
    applications_by_status: Dict[str, int] = Field(default_factory=dict)
    partners_total: int = 0
    partners_by_status: Dict[str, int] = Field(default_factory=dict)
    invitations_by_status: Dict[str, int] = Field(default_factory=dict)
    referrals_total: int = 0
    referrals_by_status: Dict[str, int] = Field(default_factory=dict)
    active_attributions: int = 0
    payout_profiles_by_status: Dict[str, int] = Field(default_factory=dict)
    commission_totals_by_currency: Dict[str, int] = Field(default_factory=dict)
    eligible_unsettled_by_currency: Dict[str, int] = Field(default_factory=dict)
    payout_paid_by_currency: Dict[str, int] = Field(default_factory=dict)
    payouts_by_status: Dict[str, int] = Field(default_factory=dict)
    payout_batches_by_status: Dict[str, int] = Field(default_factory=dict)
    email_deliveries: AdminAgencyPartnerEmailCounts = Field(default_factory=AdminAgencyPartnerEmailCounts)
    pending_actions: AdminAgencyPartnerPendingActions = Field(default_factory=AdminAgencyPartnerPendingActions)
    recent_activity: List[AdminPartnerAuditEventItem] = Field(default_factory=list)


class AdminPartnerDirectoryItem(BaseModel):
    id: uuid.UUID
    partner_reference: str
    status: PartnerStatus
    activated_at: Optional[datetime] = None
    created_at: datetime
    application_id: uuid.UUID
    application_reference: str
    business_name: str
    full_name: str
    business_email: str
    country: str
    linked_user_id: Optional[uuid.UUID] = None
    linked_user_email: Optional[str] = None
    referral_count: int = 0
    active_attribution_count: int = 0
    payout_profile_status: Optional[str] = None
    commission_earned_minor_by_currency: Dict[str, int] = Field(default_factory=dict)


class AdminPartnerDirectoryListResponse(BaseModel):
    items: List[AdminPartnerDirectoryItem]
    total: int
    page: int
    page_size: int
    total_pages: int
    status_counts: Dict[str, int] = Field(default_factory=dict)


class AdminPartnerProgramSettingsResponse(BaseModel):
    first_payment_commission_percent: int = 50
    recurring_payment_commission_percent: int = 20
    commission_eligibility_note: str
    invitation_expiry_hours: int
    invitation_resend_cooldown_seconds: int
    referral_expiry_hours: int
    referral_resend_cooldown_seconds: int
    payout_require_verified_profile: bool
    payout_encryption_configured: bool
    commission_hold_days: Optional[int] = None
    payout_min_threshold_inr_paise: Optional[int] = None
    payout_min_threshold_usd_cents: Optional[int] = None
    email_provider: str
    email_from: str
    email_reply_to: Optional[str] = None
    email_app_url: str
    email_hash_secret_configured: bool = False
    policy_notes: List[str] = Field(default_factory=list)


class AdminPartnerInvitationPreviewResponse(BaseModel):
    application_id: uuid.UUID
    application_reference: str
    applicant_name: str
    applicant_email: str
    business_name: str
    application_status: PartnerApplicationStatus
    sender_from: str
    reply_to: Optional[str] = None
    email_provider: str
    subject: str
    html_body: str
    text_body: str
    preview_cta_url: str
    expires_at_preview: str
    warning_banner: str


class AdminPartnerInvitationTestSendRequest(BaseModel):
    recipient_email: Optional[str] = Field(default=None, max_length=255)


class AdminPartnerInvitationTestSendResponse(BaseModel):
    success: bool
    delivery_id: Optional[uuid.UUID] = None
    status: str
    provider: Optional[str] = None
    provider_message_id: Optional[str] = None
    recipient_email: str
    subject: str
    message: str
    is_test_preview: Literal[True] = True


class AdminPartnerAccountStatusUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    target_status: Literal["active", "suspended", "deactivated"]
    reason: str = Field(..., min_length=3, max_length=1000)
    admin_notes: Optional[str] = Field(default=None, max_length=2000)

    @field_validator("reason")
    @classmethod
    def _clean_status_reason(cls, v: str) -> str:
        cleaned = _strip_clean(v)
        if len(cleaned) < 3:
            raise ValueError("Provide a reason of at least 3 characters.")
        return cleaned


class AdminPartnerAccountStatusUpdateResponse(BaseModel):
    partner_id: uuid.UUID
    partner_reference: str
    previous_status: PartnerStatus
    new_status: PartnerStatus
    message: str


class AdminPartnerCommissionPromoteEligibleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(..., min_length=3, max_length=1000)
    entry_ids: Optional[List[uuid.UUID]] = Field(default=None, max_length=500)


class AdminPartnerCommissionPromoteEligibleResponse(BaseModel):
    promoted_count: int
    skipped_count: int
    promoted_entry_ids: List[uuid.UUID] = Field(default_factory=list)
    message: str


PartnerDashboardResponse.model_rebuild()

