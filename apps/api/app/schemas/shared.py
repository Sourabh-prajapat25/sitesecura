"""
Scanly API - Report, Alert, Billing, Agency, Admin & Auth Schemas
"""
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, EmailStr, Field, ConfigDict, StrictBool, model_validator


# ==========================================
# Auth & User Schemas
# ==========================================
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    firebase_uid: str
    email: str
    name: Optional[str] = None
    role: str
    membership_role: Optional[str] = None
    organization_id: Optional[uuid.UUID] = None
    avatar_url: Optional[str] = None
    is_active: bool
    notification_preferences: Optional[Dict[str, Any]] = None
    created_at: datetime


class UserProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(None, min_length=1, max_length=120)
    organization_name: Optional[str] = Field(None, min_length=1, max_length=150)


class NotificationPreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email_alerts: Optional[StrictBool] = None
    weekly_digest: Optional[StrictBool] = None
    ssl_expiry: Optional[StrictBool] = None
    score_drop: Optional[StrictBool] = None
    critical_finding: Optional[StrictBool] = None

    @model_validator(mode="after")
    def _reject_explicit_nulls(self) -> "NotificationPreferencesUpdate":
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"Field '{field_name}' must be a boolean, not null")
        return self


class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    type: str
    owner_id: Optional[uuid.UUID] = None
    logo_url: Optional[str] = None
    brand_name: Optional[str] = None
    primary_color: Optional[str] = None
    footer_text: Optional[str] = None
    created_at: datetime


# ==========================================
# Report Schemas
# ==========================================
class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: Optional[uuid.UUID] = None
    scan_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    report_number: str
    pdf_path: str
    file_size_bytes: Optional[int] = None
    created_at: datetime


# ==========================================
# Alert Schemas
# ==========================================
class AlertResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    scan_id: Optional[uuid.UUID] = None
    type: str
    severity: str
    title: str
    message: str
    status: str
    sent_at: Optional[datetime] = None
    created_at: datetime


class AlertUpdateStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(unread|read|dismissed)$")


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: Optional[uuid.UUID] = None
    user_id: Optional[uuid.UUID] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    metadata_json: Optional[Dict[str, Any]] = None
    created_at: datetime


# ==========================================
# Billing & Subscription Schemas
# ==========================================
class CreateCheckoutRequest(BaseModel):
    plan: str = Field(..., pattern="^(basic|pro|agency)$")
    interval: str = Field("month", pattern="^(month|year|monthly|yearly|annual|annually)$")
    currency: str = Field("inr", pattern="^(inr|usd|INR|USD)$")
    provider: Optional[str] = Field(None, pattern="^(razorpay|dodo|stripe)$")
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None

    @model_validator(mode="after")
    def validate_currency_provider_consistency(self) -> "CreateCheckoutRequest":
        self.currency = self.currency.strip().lower()
        if self.provider is not None:
            prov = self.provider.strip().lower()
            expected = "razorpay" if self.currency == "inr" else "dodo"
            if prov == "stripe":
                raise ValueError(f"Legacy provider 'stripe' is disabled for customer checkout; currency '{self.currency}' requires '{expected}'.")
            if prov != expected:
                raise ValueError(f"Currency '{self.currency}' checkouts must use provider '{expected}'.")
            self.provider = prov
        return self


class CheckoutResponse(BaseModel):
    checkout_url: Optional[str] = None
    session_id: Optional[str] = None
    provider: str = "razorpay"
    subscription_id: Optional[str] = None
    key_id: Optional[str] = None
    amount: Optional[int] = None
    currency: Optional[str] = None
    plan: Optional[str] = None
    interval: Optional[str] = None


class VerifyPaymentRequest(BaseModel):
    razorpay_payment_id: str
    razorpay_subscription_id: str
    razorpay_signature: str


class VerifyPaymentResponse(BaseModel):
    status: str
    plan: str
    is_active: bool
    subscription_id: str


class CancelSubscriptionRequest(BaseModel):
    cancel_at_period_end: bool = True


class CancelSubscriptionResponse(BaseModel):
    status: str
    message: str
    cancel_at_period_end: bool


class CustomerPortalResponse(BaseModel):
    portal_url: str


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    plan: str
    status: str
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    cancel_at_period_end: bool = False
    max_websites: int
    max_scans_per_month: int
    used_scans: int = 0
    used_websites: int = 0
    provider: Optional[str] = "none"
    currency: Optional[str] = "inr"
    amount_cents: Optional[int] = None
    billing_interval: Optional[str] = "month"
    provider_subscription_id: Optional[str] = None
    razorpay_subscription_id: Optional[str] = None
    stripe_subscription_id: Optional[str] = None


class PaymentTransactionItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    provider: str
    provider_payment_id: str
    provider_subscription_id: Optional[str] = None
    amount: int
    gross_amount_minor: Optional[int] = None
    tax_amount_minor: Optional[int] = None
    discount_amount_minor: Optional[int] = None
    net_amount_minor: Optional[int] = None
    currency: str
    status: str
    plan: Optional[str] = None
    billing_interval: Optional[str] = None
    payment_method: Optional[str] = None
    invoice_url: Optional[str] = None
    receipt_url: Optional[str] = None


class PaymentHistoryResponse(BaseModel):
    items: List[PaymentTransactionItem]
    total: int


# ==========================================
# Agency & Team Schemas
# ==========================================
class TeamInviteRequest(BaseModel):
    email: EmailStr
    role: str = Field("member", pattern="^(admin|member|viewer)$")


class TeamMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    email: str
    name: Optional[str] = None
    role: str
    created_at: datetime


class TeamInvitationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    organization_id: uuid.UUID
    invited_email: str
    role: str
    status: str
    expires_at: datetime
    accepted_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    resend_count: int = 0
    last_sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class TeamInvitationAcceptRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)


class TeamInvitationAcceptResponse(BaseModel):
    status: str
    organization_id: uuid.UUID
    organization_name: str
    role: str
    member: TeamMemberResponse


class WhiteLabelSettingsUpdate(BaseModel):
    brand_name: Optional[str] = Field(None, max_length=120)
    logo_url: Optional[str] = Field(None, max_length=500)
    primary_color: Optional[str] = Field(None, pattern=r"^#[0-9a-fA-F]{6}$")
    footer_text: Optional[str] = Field(None, max_length=280)


# ==========================================
# CMS, Support & Contact Schemas
# ==========================================
class BlogCategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=255)


class BlogCategoryUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=255)


class BlogCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    post_count: int = 0
    created_at: datetime


# ==========================================
# Blog Author & Tag Schemas (Phase E5)
# ==========================================
class BlogAuthorCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=100)
    bio: Optional[str] = None
    avatar_url: Optional[str] = Field(None, max_length=500)
    user_id: Optional[uuid.UUID] = None


class BlogAuthorUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=100)
    bio: Optional[str] = None
    avatar_url: Optional[str] = Field(None, max_length=500)
    user_id: Optional[uuid.UUID] = None


class BlogAuthorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    bio: Optional[str] = None
    avatar_url: Optional[str] = None
    created_at: Optional[datetime] = None


class BlogTagCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=255)


class BlogTagUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    slug: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = Field(None, max_length=255)


class BlogTagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: Optional[str] = None
    post_count: Optional[int] = None
    created_at: Optional[datetime] = None


# ==========================================
# Media Asset Schemas
# ==========================================
class MediaAssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    original_filename: str
    storage_key: str
    public_url: str
    mime_type: str
    file_size: int
    width: int
    height: int
    alt_text: Optional[str] = None
    caption: Optional[str] = None
    checksum: Optional[str] = None
    checksum_sha256: Optional[str] = None
    optimized_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class MediaAssetUpdateRequest(BaseModel):
    alt_text: Optional[str] = Field(None, max_length=500)
    caption: Optional[str] = None


class MediaAssetListResponse(BaseModel):
    items: List[MediaAssetResponse]
    total: int
    page: int
    page_size: int
    pages: int


class BlogPostFAQCreateRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    answer: str = Field(..., min_length=1)
    display_order: int = 0


class BlogPostFAQResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    blog_post_id: uuid.UUID
    question: str
    answer: str
    display_order: int
    created_at: datetime
    updated_at: Optional[datetime] = None


class BlogRedirectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    blog_post_id: uuid.UUID
    old_slug: str
    target_slug: str
    status_code: int
    created_at: datetime


class BlogPostSitemapItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    published_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    featured_image: Optional[str] = None
    featured_media_url: Optional[str] = None


class BlogPostSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    slug: str
    excerpt: str
    published_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    category: Optional[BlogCategoryResponse] = None
    featured_image: Optional[str] = None
    featured_media: Optional[MediaAssetResponse] = None
    author: Optional[BlogAuthorResponse] = None
    tags: List[BlogTagResponse] = Field(default_factory=list)
    is_featured: bool = False
    reading_time_minutes: int = 1
    seo_title: Optional[str] = None


class BlogPostCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255)
    excerpt: str = Field(..., min_length=1)
    content: str = Field(..., min_length=1)
    category_id: Optional[uuid.UUID] = None
    author_id: Optional[uuid.UUID] = None
    tag_ids: Optional[List[uuid.UUID]] = None
    is_featured: bool = False
    featured_image: Optional[str] = Field(None, max_length=500)
    featured_media_id: Optional[uuid.UUID] = None
    seo_title: Optional[str] = Field(None, max_length=255)
    meta_description: Optional[str] = Field(None, max_length=500)
    canonical_url: Optional[str] = Field(None, max_length=500)
    og_image: Optional[str] = Field(None, max_length=500)
    status: str = Field("draft", pattern=r"^(draft|published|scheduled|archived)$")
    published_at: Optional[datetime] = None
    faqs: Optional[List[BlogPostFAQCreateRequest]] = None


class BlogPostUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, min_length=1, max_length=255)
    excerpt: Optional[str] = None
    content: Optional[str] = None
    category_id: Optional[uuid.UUID] = None
    author_id: Optional[uuid.UUID] = None
    tag_ids: Optional[List[uuid.UUID]] = None
    is_featured: Optional[bool] = None
    featured_image: Optional[str] = Field(None, max_length=500)
    featured_media_id: Optional[uuid.UUID] = None
    seo_title: Optional[str] = Field(None, max_length=255)
    meta_description: Optional[str] = Field(None, max_length=500)
    canonical_url: Optional[str] = Field(None, max_length=500)
    og_image: Optional[str] = Field(None, max_length=500)
    status: Optional[str] = Field(None, pattern=r"^(draft|published|scheduled|archived)$")
    published_at: Optional[datetime] = None
    faqs: Optional[List[BlogPostFAQCreateRequest]] = None


class BlogPostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    slug: str
    excerpt: str
    content: str
    category_id: Optional[uuid.UUID] = None
    category: Optional[BlogCategoryResponse] = None
    author_id: Optional[uuid.UUID] = None
    author: Optional[BlogAuthorResponse] = None
    tags: List[BlogTagResponse] = []
    is_featured: bool = False
    featured_image: Optional[str] = None
    featured_media_id: Optional[uuid.UUID] = None
    featured_media: Optional[MediaAssetResponse] = None
    seo_title: Optional[str] = None
    meta_description: Optional[str] = None
    canonical_url: Optional[str] = None
    og_image: Optional[str] = None
    status: str
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    faqs: Optional[List[BlogPostFAQResponse]] = None
    related_posts: Optional[List[BlogPostSummaryResponse]] = None
    reading_time_minutes: int = 1


class BlogPostListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: List[BlogPostSummaryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_previous: bool


class SupportTicketCreate(BaseModel):
    subject: str = Field(..., min_length=3, max_length=200)
    message: str = Field(..., min_length=5, max_length=5000)
    priority: str = Field("normal", pattern="^(low|normal|high|urgent)$")


class SupportTicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    subject: str
    message: str
    status: str
    priority: str
    created_at: datetime
    updated_at: Optional[datetime] = None


class SupportTicketMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    ticket_id: uuid.UUID
    author_type: str
    author_name: Optional[str] = None
    visibility: str = "public"
    body: str
    created_at: datetime


class SupportTicketDetailResponse(SupportTicketResponse):
    messages: List[SupportTicketMessageResponse] = []


class SupportTicketCustomerReplyCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=5000)


class ContactMessageCreate(BaseModel):
    name: str
    email: EmailStr
    subject: str
    message: str


# ==========================================
# Admin Metrics Schema
# ==========================================
class AdminMetricsResponse(BaseModel):
    total_users: int
    active_users: int
    paid_users: int
    total_websites: int
    total_scans: int
    scan_success_rate: float
    recent_scans_count: int
    unread_tickets_count: int


# ==========================================
# Phase E7: Resources Schemas
# ==========================================
class ResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    slug: str
    description: str
    resource_type: str
    category: Optional[str] = None
    featured_image: Optional[str] = None
    featured_media_id: Optional[uuid.UUID] = None
    featured_media: Optional[MediaAssetResponse] = None
    file_url: Optional[str] = None
    external_url: Optional[str] = None
    content: Optional[str] = None
    status: str
    published_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class ResourceCreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    slug: Optional[str] = Field(None, max_length=255)
    description: str = Field(..., min_length=1)
    resource_type: str = Field(..., max_length=50)  # guide, checklist, template, tool, ebook, pdf
    category: Optional[str] = Field(None, max_length=100)
    featured_image: Optional[str] = Field(None, max_length=500)
    featured_media_id: Optional[uuid.UUID] = None
    file_url: Optional[str] = Field(None, max_length=500)
    external_url: Optional[str] = Field(None, max_length=500)
    content: Optional[str] = None
    status: Optional[str] = Field("draft", max_length=50)


class ResourceUpdateRequest(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=255)
    slug: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    resource_type: Optional[str] = Field(None, max_length=50)
    category: Optional[str] = Field(None, max_length=100)
    featured_image: Optional[str] = Field(None, max_length=500)
    featured_media_id: Optional[uuid.UUID] = None
    file_url: Optional[str] = Field(None, max_length=500)
    external_url: Optional[str] = Field(None, max_length=500)
    content: Optional[str] = None
    status: Optional[str] = Field(None, max_length=50)


class ResourceListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: List[ResourceResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_previous: bool


class ResourceSitemapItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    slug: str
    title: str
    published_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# ==========================================
# Phase E7: Newsletter Schemas
# ==========================================
class NewsletterSubscribeRequest(BaseModel):
    email: EmailStr
    source: Optional[str] = Field("blog", max_length=100)


class NewsletterUnsubscribeRequest(BaseModel):
    email: EmailStr


class NewsletterSubscriberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    status: str
    source: str
    subscribed_at: datetime
    unsubscribed_at: Optional[datetime] = None
    created_at: datetime


class NewsletterSubscriberListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: List[NewsletterSubscriberResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ==========================================
# Phase E7: Content Analytics Schemas
# ==========================================
class ContentAnalyticsEventCreate(BaseModel):
    event_name: str = Field(..., max_length=100)
    content_type: Optional[str] = Field(None, max_length=50)
    content_id: Optional[str] = Field(None, max_length=255)
    path: Optional[str] = Field(None, max_length=500)
    referrer: Optional[str] = Field(None, max_length=500)
    source: Optional[str] = Field(None, max_length=100)
    campaign: Optional[str] = Field(None, max_length=100)


class TopContentMetric(BaseModel):
    content_id: str
    content_type: str
    views: int


class SourceCampaignMetric(BaseModel):
    source: Optional[str] = None
    campaign: Optional[str] = None
    events: int


class ContentAnalyticsSummaryResponse(BaseModel):
    time_window_days: int
    total_article_views: int
    total_resource_views: int
    total_cta_clicks: int
    total_newsletter_signups: int
    top_articles: List[TopContentMetric]
    top_resources: List[TopContentMetric]
    event_counts: Dict[str, int] = Field(default_factory=dict)
    funnel_summary: Dict[str, int] = Field(default_factory=dict)
    top_tools: List[TopContentMetric] = Field(default_factory=list)
    top_sources: List[SourceCampaignMetric] = Field(default_factory=list)


# ==========================================
# Phase D3: Documentation Feedback Schemas
# ==========================================
class DocFeedbackCreateRequest(BaseModel):
    article_slug: str = Field(..., max_length=200)
    category: Optional[str] = Field(None, max_length=100)
    helpful: bool
    reason: Optional[str] = Field(
        None,
        max_length=50,
        pattern=r"^(unclear|missing_example|outdated|instructions_failed|other)$",
    )
    path: Optional[str] = Field(None, max_length=500)


class DocFeedbackResponse(BaseModel):
    status: str
    message: str
    helpful: bool


# ==========================================
# Phase 2C: Notification Center & Global Search Schemas
# ==========================================
class AlertSummaryResponse(BaseModel):
    unread_count: int
    active_count: int
    alerts: List[AlertResponse]


class AlertMarkAllReadResponse(BaseModel):
    status: str
    updated_count: int


class GlobalSearchWebsiteItem(BaseModel):
    id: uuid.UUID
    name: str
    domain: str
    normalized_domain: str
    status: str
    last_scan_id: Optional[uuid.UUID] = None
    last_scan_score: Optional[int] = None
    last_scan_risk: Optional[str] = None
    monitoring_enabled: bool


class GlobalSearchReportItem(BaseModel):
    scan_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    domain: str
    scan_type: str
    status: str
    score: Optional[int] = None
    risk_level: Optional[str] = None
    report_number: Optional[str] = None
    created_at: datetime


class GlobalSearchIssueItem(BaseModel):
    check_id: uuid.UUID
    scan_id: uuid.UUID
    website_id: uuid.UUID
    domain: str
    check_type: str
    name: str
    title: str
    status: str
    severity: str
    summary: Optional[str] = None
    created_at: datetime


class GlobalSearchResponse(BaseModel):
    query: str
    websites: List[GlobalSearchWebsiteItem]
    reports: List[GlobalSearchReportItem]
    issues: List[GlobalSearchIssueItem]


# ==========================================
# Phase 3A: Security Overview Dashboard Schemas
# ==========================================
class DashboardOverviewKpis(BaseModel):
    average_score: Optional[int] = None
    scored_websites_count: int = 0
    score_status_label: Optional[str] = None
    registered_websites_count: int = 0
    monitored_websites_count: int = 0
    verified_websites_count: int = 0
    active_critical_issues_count: int = 0
    affected_critical_websites_count: int = 0
    critical_destination_website_id: Optional[uuid.UUID] = None
    ssl_expiring_alerts_count: int = 0
    ssl_expiring_websites_count: int = 0
    nearest_ssl_days_remaining: Optional[int] = None
    locked_findings_hidden: bool = False


class DashboardHealthSummary(BaseModel):
    secure: int = 0
    warnings: int = 0
    critical: int = 0
    total_evaluated: int = 0
    evaluated_websites_count: int = 0
    locked_findings_excluded: int = 0


class DashboardTrendPoint(BaseModel):
    date: str
    average_score: int
    scan_count: int
    website_count: int
    min_score: int
    max_score: int
    domains: List[str] = Field(default_factory=list)


class DashboardWebsiteSummaryItem(BaseModel):
    id: uuid.UUID
    name: str
    domain: str
    normalized_domain: str
    status: str
    monitoring_enabled: bool
    monitoring_frequency: Optional[str] = None
    monitoring_status: Optional[str] = None
    availability_status: Optional[str] = None
    last_scan_id: Optional[uuid.UUID] = None
    last_scan_score: Optional[int] = None
    last_scan_risk: Optional[str] = None
    last_scan_at: Optional[datetime] = None
    critical_issues_count: int = 0
    warning_issues_count: int = 0
    is_verified: bool = False


class DashboardAlertItem(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    website_domain: Optional[str] = None
    scan_id: Optional[uuid.UUID] = None
    type: str
    severity: str
    title: str
    message: str
    status: str
    sent_at: Optional[datetime] = None
    created_at: datetime


class DashboardOverviewResponse(BaseModel):
    plan: str
    retention_days: int
    requested_days: int
    effective_days: int
    retention_restricted: bool = False
    kpis: DashboardOverviewKpis
    health: DashboardHealthSummary
    trend_points: List[DashboardTrendPoint]
    websites: List[DashboardWebsiteSummaryItem]
    recent_alerts: List[DashboardAlertItem]


# ==========================================
# Phase 3D: Alerts & Notifications Workspace Schemas
# ==========================================
class AlertOverviewSummary(BaseModel):
    total_all: int = 0
    total_active: int = 0
    unread_count: int = 0
    read_count: int = 0
    dismissed_count: int = 0
    critical_active_count: int = 0
    high_active_count: int = 0
    medium_warning_active_count: int = 0
    low_active_count: int = 0
    info_active_count: int = 0


class AlertFilterWebsiteOption(BaseModel):
    id: uuid.UUID
    name: str
    normalized_domain: str


class AlertPortfolioItem(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    website_name: Optional[str] = None
    website_domain: Optional[str] = None
    scan_id: Optional[uuid.UUID] = None
    scan_score: Optional[int] = None
    scan_risk_level: Optional[str] = None
    report_id: Optional[uuid.UUID] = None
    report_number: Optional[str] = None
    has_pdf_artifact: bool = False
    type: str
    severity: str
    title: str
    message: str
    status: str
    sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AlertOverviewResponse(BaseModel):
    summary: AlertOverviewSummary
    websites: List[AlertFilterWebsiteOption]
    total_matching: int
    page: int
    page_size: int
    total_pages: int
    items: List[AlertPortfolioItem]


class AlertRelatedFinding(BaseModel):
    check_id: uuid.UUID
    check_type: str
    title: str
    status: str
    severity: str
    summary: Optional[str] = None
    why_it_matters: Optional[str] = None
    how_to_fix: Optional[str] = None
    documentation_url: Optional[str] = None
    evidence: Optional[str] = None


class AlertDetailResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    website_name: Optional[str] = None
    website_domain: Optional[str] = None
    scan_id: Optional[uuid.UUID] = None
    scan_score: Optional[int] = None
    scan_risk_level: Optional[str] = None
    report_id: Optional[uuid.UUID] = None
    report_number: Optional[str] = None
    has_pdf_artifact: bool = False
    scan_type: Optional[str] = None
    scan_created_at: Optional[datetime] = None
    report_id: Optional[uuid.UUID] = None
    report_number: Optional[str] = None
    has_pdf_artifact: bool = False
    type: str
    severity: str
    title: str
    message: str
    status: str
    sent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    related_findings: List[AlertRelatedFinding] = Field(default_factory=list)
    findings_redacted_by_plan: bool = False


class AlertBulkStatusRequest(BaseModel):
    alert_ids: List[uuid.UUID] = Field(..., min_length=1, max_length=50)
    status: str = Field(..., pattern="^(unread|read|dismissed)$")


class AlertBulkStatusResponse(BaseModel):
    status: str
    updated_count: int


# ==========================================
# Phase 3E: Security Reports Management Schemas
# ==========================================
class ReportsOverviewSummary(BaseModel):
    total_reports: int = 0
    reports_this_month: int = 0
    available_downloads: int = 0
    websites_with_reports: int = 0


class ReportWebsiteOption(BaseModel):
    id: uuid.UUID
    name: str
    normalized_domain: str


class ReportEligibleScanOption(BaseModel):
    scan_id: uuid.UUID
    website_id: Optional[uuid.UUID] = None
    website_name: Optional[str] = None
    website_domain: str
    scan_type: str
    score: Optional[int] = None
    risk_level: Optional[str] = None
    created_at: datetime
    has_report: bool = False
    report_id: Optional[uuid.UUID] = None
    report_number: Optional[str] = None


class ReportPortfolioItem(BaseModel):
    id: uuid.UUID
    report_number: str
    title: str
    organization_id: Optional[uuid.UUID] = None
    website_id: Optional[uuid.UUID] = None
    website_name: Optional[str] = None
    website_domain: Optional[str] = None
    scan_id: uuid.UUID
    scan_type: Optional[str] = None
    scan_status: Optional[str] = None
    score: Optional[int] = None
    risk_level: Optional[str] = None
    scan_created_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    file_size_bytes: Optional[int] = None
    pdf_available: bool = False
    report_status: str = "missing_artifact"  # "available" | "missing_artifact"
    active_alert_count: int = 0


class ReportsOverviewResponse(BaseModel):
    plan: str
    can_download_full_pdf: bool = False
    white_label_enabled: bool = False
    summary: ReportsOverviewSummary
    websites: List[ReportWebsiteOption]
    eligible_scans: List[ReportEligibleScanOption]
    total_matching: int
    page: int
    page_size: int
    total_pages: int
    items: List[ReportPortfolioItem]


class ReportRelatedAlertItem(BaseModel):
    id: uuid.UUID
    title: str
    severity: str
    status: str
    type: str
    created_at: datetime


class ReportFindingItem(BaseModel):
    id: str
    check_type: str
    name: str
    title: str
    status: str
    severity: str
    score_impact: int = 0
    summary: Optional[str] = None
    why_it_matters: Optional[str] = None
    how_to_fix: Optional[str] = None
    estimated_fix_minutes: int = 0
    documentation_url: Optional[str] = None
    evidence: Optional[str] = None
    is_locked: bool = False


class ReportDetailResponse(BaseModel):
    id: uuid.UUID
    report_number: str
    title: str
    organization_id: Optional[uuid.UUID] = None
    website_id: Optional[uuid.UUID] = None
    website_name: Optional[str] = None
    website_domain: Optional[str] = None
    scan_id: uuid.UUID
    scan_type: Optional[str] = None
    scan_status: Optional[str] = None
    score: Optional[int] = None
    risk_level: Optional[str] = None
    scan_created_at: Optional[datetime] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    file_size_bytes: Optional[int] = None
    pdf_available: bool = False
    report_status: str = "missing_artifact"
    plan_findings_redacted: bool = False
    locked_findings_count: int = 0
    findings: List[ReportFindingItem] = Field(default_factory=list)
    related_alerts: List[ReportRelatedAlertItem] = Field(default_factory=list)


class ReportGenerateRequest(BaseModel):
    scan_id: uuid.UUID




