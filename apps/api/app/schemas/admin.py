"""
Scanly API - Admin Schemas
Pydantic schemas for platform administrative management endpoints.
"""
import re
import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List, Literal
from pydantic import BaseModel, Field, field_validator, ConfigDict


class AdminDashboardStats(BaseModel):
    total_users: int
    active_users: int
    new_users_30d: int
    users_by_plan: Dict[str, int]
    total_organizations: int
    total_websites: int
    monitored_websites: int
    total_scans: int
    scans_today: int
    scans_this_month: int
    scan_success_rate: float
    scans_by_status: Dict[str, int]
    active_subscriptions: int
    total_ai_generations: int
    open_support_tickets: int
    new_contact_messages: int


class AdminUserItem(BaseModel):
    id: uuid.UUID
    email: str
    name: Optional[str] = None
    role: str
    is_active: bool
    organization_id: Optional[uuid.UUID] = None
    organization_name: Optional[str] = None
    plan: str
    websites_count: int
    scans_count: int
    created_at: datetime


class AdminUserDetail(BaseModel):
    id: uuid.UUID
    email: str
    name: Optional[str] = None
    role: str
    is_active: bool
    organization_id: Optional[uuid.UUID] = None
    organization: Optional[Dict[str, Any]] = None
    subscription: Optional[Dict[str, Any]] = None
    usage: Optional[Dict[str, Any]] = None
    websites: List[Dict[str, Any]] = Field(default_factory=list)
    recent_scans: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AdminUserStatusUpdate(BaseModel):
    is_active: bool
    reason: Optional[str] = None


class AdminOrgItem(BaseModel):
    id: uuid.UUID
    name: str
    type: str
    owner_id: Optional[uuid.UUID] = None
    owner_email: Optional[str] = None
    plan: str
    members_count: int
    websites_count: int
    scans_count: int
    ai_requests_count: int
    created_at: datetime


class AdminWebsiteItem(BaseModel):
    id: uuid.UUID
    domain: str
    normalized_domain: str
    organization_id: uuid.UUID
    organization_name: Optional[str] = None
    plan: str
    status: str
    last_scan_score: Optional[int] = None
    last_scan_at: Optional[datetime] = None
    monitoring_enabled: bool = False
    monitoring_frequency: Optional[str] = None
    scans_count: int = 0
    created_at: datetime


class AdminScanItem(BaseModel):
    id: uuid.UUID
    domain: str
    organization_id: uuid.UUID
    organization_name: Optional[str] = None
    status: str
    score: Optional[int] = None
    risk_level: Optional[str] = None
    scan_duration_ms: Optional[int] = None
    error_message: Optional[str] = None
    safe_error_code: Optional[str] = None
    findings_count: int = 0
    critical_count: int = 0
    high_count: int = 0
    created_at: datetime


class AdminSubscriptionItem(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    organization_name: str
    plan: str
    status: str
    stripe_customer_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False
    scans_used: int = 0
    scans_limit: int = 10
    created_at: datetime
    # PAY-6 enriched provider & operational metadata (optional for backward compatibility)
    owner_email: Optional[str] = None
    provider: str = "none"
    currency: str = "inr"
    billing_interval: str = "month"
    amount_cents: Optional[int] = None
    provider_customer_id_masked: Optional[str] = None
    provider_subscription_id_masked: Optional[str] = None
    razorpay_subscription_id_masked: Optional[str] = None
    last_webhook_event_at: Optional[datetime] = None
    last_payment_succeeded_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    failed_webhook_count: int = 0


class AdminSubscriptionCurrencyVolume(BaseModel):
    currency: str
    active_paid_count: int = 0
    succeeded_volume_30d_minor: int = 0
    refunded_volume_30d_minor: int = 0


class AdminSubscriptionOverviewResponse(BaseModel):
    total_subscriptions: int = 0
    active_paid_subscriptions: int = 0
    cancel_at_period_end_count: int = 0
    past_due_or_on_hold_count: int = 0
    failed_webhooks_count: int = 0
    failed_payments_30d_count: int = 0
    disputed_open_count: int = 0
    by_plan: Dict[str, int] = Field(default_factory=dict)
    by_status: Dict[str, int] = Field(default_factory=dict)
    by_provider: Dict[str, int] = Field(default_factory=dict)
    currency_breakdown: List[AdminSubscriptionCurrencyVolume] = Field(default_factory=list)


class AdminSubscriptionDirectoryResponse(BaseModel):
    items: List[AdminSubscriptionItem]
    total: int
    limit: int
    offset: int


class AdminSubscriptionCapabilities(BaseModel):
    can_override_plan: bool = True
    can_reconcile: bool = False
    reconcile_reason: Optional[str] = None
    can_cancel_period_end: bool = False
    can_cancel_immediate: bool = False
    cancel_reason: Optional[str] = None
    can_refund: bool = False
    refund_reason: str = (
        "Automated gateway refunds are deferred in this release; "
        "issue refunds directly in the payment provider dashboard."
    )


class AdminPaymentTransactionSummary(BaseModel):
    id: uuid.UUID
    provider: str
    provider_payment_id_masked: str
    provider_subscription_id_masked: Optional[str] = None
    amount: int
    currency: str
    status: str
    plan: Optional[str] = None
    billing_interval: Optional[str] = None
    payment_method: Optional[str] = None
    error_code: Optional[str] = None
    error_description: Optional[str] = None
    refund_id_masked: Optional[str] = None
    refund_amount: Optional[int] = None
    gross_amount_minor: Optional[int] = None
    tax_amount_minor: Optional[int] = None
    discount_amount_minor: Optional[int] = None
    net_amount_minor: Optional[int] = None
    dispute_status: Optional[str] = None
    disputed_amount_minor: Optional[int] = None
    payment_succeeded_at: Optional[datetime] = None
    created_at: datetime


class AdminWebhookEventSummary(BaseModel):
    id: uuid.UUID
    provider: str
    provider_event_id_masked: str
    event_type: str
    processing_status: str
    attempt_count: int = 1
    last_error_code: Optional[str] = None
    received_at: datetime
    processed_at: Optional[datetime] = None
    safe_metadata: Dict[str, Any] = Field(default_factory=dict)
    can_retry_resync: bool = False
    retry_disabled_reason: Optional[str] = None


class AdminBillingEmailDeliverySummary(BaseModel):
    id: uuid.UUID
    recipient_email_masked: str
    template_id: Optional[str] = None
    category: str
    status: str
    attempt_count: int = 0
    is_retryable_failure: bool = False
    last_error_code: Optional[str] = None
    sent_at: Optional[datetime] = None
    delivered_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    created_at: datetime


class AdminSubscriptionDetailResponse(BaseModel):
    subscription: AdminSubscriptionItem
    organization_type: str
    onboarding_status: str
    owner_id: Optional[uuid.UUID] = None
    owner_email: Optional[str] = None
    websites_count: int = 0
    entitlements: Dict[str, Any] = Field(default_factory=dict)
    capabilities: AdminSubscriptionCapabilities
    transactions: List[AdminPaymentTransactionSummary] = Field(default_factory=list)
    webhook_events: List[AdminWebhookEventSummary] = Field(default_factory=list)
    email_deliveries: List[AdminBillingEmailDeliverySummary] = Field(default_factory=list)
    audit_logs: List["AdminAuditLogItem"] = Field(default_factory=list)


class AdminPlanOverrideRequest(BaseModel):
    organization_id: uuid.UUID
    new_plan: str  # free, basic, pro, agency
    reason: str  # Mandatory audit justification


class AdminSubscriptionActionRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=500)

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        clean = (value or "").strip()
        if len(clean) < 5:
            raise ValueError("Reason must be at least 5 non-whitespace characters.")
        return clean


class AdminSubscriptionCancelRequest(AdminSubscriptionActionRequest):
    cancel_at_period_end: bool = True


class AdminSubscriptionActionResponse(BaseModel):
    status: str
    message: str
    subscription_id: uuid.UUID
    organization_id: uuid.UUID
    provider: str
    plan: str
    subscription_status: str
    cancel_at_period_end: bool = False
    changes: Dict[str, Any] = Field(default_factory=dict)


class AdminSupportTicketItem(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    user_email: Optional[str] = None
    organization_id: Optional[uuid.UUID] = None
    subject: str
    message: str
    status: str  # open, pending, closed
    priority: str  # low, normal, high, urgent
    created_at: datetime
    updated_at: datetime


class AdminSupportTicketUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None


class AdminSupportTicketMessageItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    author_user_id: Optional[uuid.UUID] = None
    author_email: Optional[str] = None
    author_name: Optional[str] = None
    author_type: str
    visibility: str  # public, internal
    body: str
    created_at: datetime


class AdminSupportTicketMessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: str = Field(..., min_length=1, max_length=5000)
    visibility: Literal["public", "internal"] = "public"


class AdminSupportTicketDetailResponse(AdminSupportTicketItem):
    messages: List[AdminSupportTicketMessageItem] = []


class AdminContactItem(BaseModel):
    id: uuid.UUID
    name: str
    email: str
    subject: str
    message: str
    status: str  # new, reviewed, resolved
    created_at: datetime


class AdminContactUpdate(BaseModel):
    status: Optional[str] = None


class AdminAuditLogItem(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID] = None
    user_email: Optional[str] = None
    organization_id: Optional[uuid.UUID] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime


class AdminSystemHealth(BaseModel):
    database: Dict[str, Any]
    redis: Dict[str, Any]
    celery: Dict[str, Any]
    ai_providers: Dict[str, Any]
    api: Dict[str, Any]


class AdminAnalyticsResponse(BaseModel):
    users_growth: List[Dict[str, Any]]
    scans_timeline: List[Dict[str, Any]]
    plan_distribution: Dict[str, int]
    ai_metrics: Dict[str, Any]


class AdminEmailTestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    recipient_email: str
    template_id: Optional[str] = "welcome"
    custom_subject: Optional[str] = None
    custom_body: Optional[str] = None

    @field_validator("recipient_email")
    @classmethod
    def validate_recipient_email(cls, v: str) -> str:
        clean = (v or "").strip().lower()
        if not clean:
            raise ValueError("Recipient email address cannot be empty.")
        if "\r" in clean or "\n" in clean:
            raise ValueError("Recipient address contains prohibited newline or carriage return characters.")
        email_regex = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
        if not email_regex.match(clean) or len(clean) > 254:
            raise ValueError(f"Invalid recipient email format: '{clean}'")
        return clean

    @field_validator("custom_subject")
    @classmethod
    def validate_custom_subject(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if "\r" in v or "\n" in v:
                raise ValueError("Subject contains prohibited newline or carriage return characters.")
        return v


class AdminEmailTestResponse(BaseModel):
    success: bool
    status: str
    provider: str
    provider_message_id: Optional[str] = None
    recipient: str
    error: Optional[str] = None
    correlation_id: str


AdminSubscriptionDetailResponse.model_rebuild()
