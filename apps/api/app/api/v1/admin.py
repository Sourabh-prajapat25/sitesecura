"""
Scanly API - Admin Endpoints
Protected operations for platform administrators.
Every endpoint strictly enforces the require_admin dependency.
"""
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, get_sync_db
from app.core.authorization import AuthContext, require_admin
from app.schemas.admin import (
    AdminDashboardStats,
    AdminUserItem,
    AdminUserDetail,
    AdminUserStatusUpdate,
    AdminOrgItem,
    AdminWebsiteItem,
    AdminScanItem,
    AdminSubscriptionItem,
    AdminSubscriptionOverviewResponse,
    AdminSubscriptionDirectoryResponse,
    AdminSubscriptionDetailResponse,
    AdminSubscriptionActionRequest,
    AdminSubscriptionCancelRequest,
    AdminSubscriptionActionResponse,
    AdminPlanOverrideRequest,
    AdminSupportTicketItem,
    AdminSupportTicketUpdate,
    AdminSupportTicketMessageItem,
    AdminSupportTicketMessageCreate,
    AdminSupportTicketDetailResponse,
    AdminContactItem,
    AdminContactUpdate,
    AdminAuditLogItem,
    AdminSystemHealth,
    AdminAnalyticsResponse,
    AdminEmailTestRequest,
    AdminEmailTestResponse,
)
from app.schemas.shared import AdminMetricsResponse
from app.schemas.partner import (
    AdminAgencyPartnerOverviewResponse,
    AdminPartnerApplicationDetailResponse,
    AdminPartnerApplicationListResponse,
    AdminPartnerApplicationStatsResponse,
    AdminPartnerAccountStatusUpdateRequest,
    AdminPartnerAccountStatusUpdateResponse,
    AdminPartnerCommissionAdjustmentRequest,
    AdminPartnerCommissionAdjustmentResponse,
    AdminPartnerCommissionDetailResponse,
    AdminPartnerCommissionListResponse,
    AdminPartnerCommissionPromoteEligibleRequest,
    AdminPartnerCommissionPromoteEligibleResponse,
    AdminPartnerCommissionReconcileRequest,
    AdminPartnerCommissionReconcileResponse,
    AdminPartnerCommissionStatsResponse,
    AdminPartnerDirectoryListResponse,
    AdminPartnerInvitationPreviewResponse,
    AdminPartnerInvitationTestSendRequest,
    AdminPartnerInvitationTestSendResponse,
    AdminPartnerInviteActionResponse,
    AdminPartnerNotesUpdateRequest,
    AdminPartnerPayoutApproveRequest,
    AdminPartnerPayoutBatchCreateRequest,
    AdminPartnerPayoutBatchCreateResponse,
    AdminPartnerPayoutBatchDetailResponse,
    AdminPartnerPayoutBatchListResponse,
    AdminPartnerPayoutDetailResponse,
    AdminPartnerPayoutListResponse,
    AdminPartnerPayoutMarkPaidRequest,
    AdminPartnerPayoutPreviewRequest,
    AdminPartnerPayoutPreviewResponse,
    AdminPartnerPayoutProcessingRequest,
    AdminPartnerPayoutProfileListResponse,
    AdminPartnerPayoutProfileVerifyRequest,
    AdminPartnerPayoutProfileVerifyResponse,
    AdminPartnerPayoutReasonRequest,
    AdminPartnerPayoutReconcileRequest,
    AdminPartnerPayoutReconcileResponse,
    AdminPartnerPayoutStatsResponse,
    AdminPartnerPayoutTransitionResponse,
    AdminPartnerProgramSettingsResponse,
    AdminPartnerReferralDetailResponse,
    AdminPartnerReferralListResponse,
    AdminPartnerReferralNotesUpdateRequest,
    AdminPartnerReferralStatsResponse,
    AdminPartnerReferralStatusUpdateRequest,
    AdminPartnerReferralStatusUpdateResponse,
    AdminPartnerStatusUpdateRequest,
    AdminPartnerStatusUpdateResponse,
    PartnerCommissionSortMode,
    PartnerPayoutSortMode,
)
from app.schemas.scan import ScanResponse
from app.services import admin_service
from app.services.partner_application_service import (
    get_partner_application_detail_admin,
    get_partner_application_stats,
    list_partner_applications_admin,
    update_partner_application_notes_admin,
    update_partner_application_status_admin,
)
from app.services.partner_account_service import (
    get_admin_agency_partner_overview,
    get_admin_partner_program_settings,
    invite_approved_partner_application,
    list_admin_partners_directory,
    preview_partner_invitation_email_admin,
    resend_partner_invitation,
    retry_partner_email_delivery_admin,
    revoke_partner_invitation,
    send_partner_invitation_test_email_admin,
    sync_partner_email_delivery_status_admin,
    update_partner_status_admin,
)
from app.services.partner_commission_service import (
    CommissionProcessResult,
    create_manual_commission_adjustment,
    dispatch_commission_notifications_batch,
    get_admin_partner_commission_detail_async,
    get_admin_partner_commission_stats_async,
    list_admin_partner_commissions_async,
    promote_commission_entries_eligible_admin,
)
from app.services.partner_commission_reconciliation_service import (
    run_commission_reconciliation_sync,
)
from app.services.partner_payout_profile_service import (
    admin_verify_payout_profile_async,
    list_admin_payout_profiles_async,
)
from app.services.partner_payout_service import (
    create_payout_batch_async,
    get_admin_payout_batch_detail_async,
    get_admin_payout_detail_async,
    get_admin_payout_stats_async,
    list_admin_payout_batches_async,
    list_admin_payouts_async,
    preview_payout_batch_async,
    transition_payout_status_async,
)
from app.services.partner_payout_reconciliation_service import (
    run_payout_reconciliation_async,
)
from app.services.partner_referral_service import (
    get_admin_partner_referral_stats,
    get_partner_referral_detail_admin,
    list_partner_referrals_admin,
    retry_partner_referral_email_delivery_admin,
    sync_partner_referral_email_delivery_status_admin,
    update_partner_referral_notes_admin,
    update_partner_referral_status_admin,
)
from app.services.support_conversation_service import (
    list_admin_ticket_messages,
    create_admin_ticket_message,
    dispatch_staff_public_reply_email_after_commit,
)
from app.services.email_service import default_email_service
from app.services.scan_service import execute_scan_job
from app.tasks.worker import scan_website_task
from app.models.scan import Scan
from app.services.audit_service import record_audit_event
from app.schemas.verification import BadgePolicyResponse, BadgePolicyUpdate
from app.services.badge_policy_service import BadgePolicyService
from app.core.rate_limit import check_rate_limit
from app.core.config import get_email_app_base_url, settings
from app.services.email_providers.base import EmailMessage
from sqlalchemy import select
from sqlalchemy.orm import selectinload

router = APIRouter(prefix="/admin", tags=["Admin"])


# =========================================================================
# 1. Overview & Metrics
# =========================================================================

@router.get("/metrics", response_model=AdminMetricsResponse)
async def get_admin_metrics(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Backward-compatible aggregate operational metrics."""
    stats = await admin_service.get_admin_dashboard_stats(db)
    return AdminMetricsResponse(
        total_users=stats.total_users,
        active_users=stats.active_users,
        paid_users=sum(v for k, v in stats.users_by_plan.items() if k in ("basic", "pro", "agency")),
        total_websites=stats.total_websites,
        total_scans=stats.total_scans,
        scan_success_rate=stats.scan_success_rate,
        recent_scans_count=min(stats.total_scans, 50),
        unread_tickets_count=stats.open_support_tickets,
    )


@router.get("/dashboard", response_model=AdminDashboardStats)
async def get_admin_dashboard(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Full operational dashboard metrics."""
    return await admin_service.get_admin_dashboard_stats(db)


# =========================================================================
# 2. User Management
# =========================================================================

@router.get("/users")
async def list_admin_users(
    search: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    is_active: Optional[bool] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists registered users with search, filtering, and resource counts."""
    items, total = await admin_service.list_admin_users(
        db, search=search, role=role, is_active=is_active, limit=limit, offset=offset
    )
    return {"items": [item.model_dump() for item in items], "total": total}


@router.get("/users/{user_id}", response_model=AdminUserDetail)
async def get_admin_user_detail(
    user_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves full profile details for a specific user."""
    detail = await admin_service.get_admin_user_detail(db, user_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return detail


@router.patch("/users/{user_id}/status", response_model=AdminUserItem)
async def update_admin_user_status(
    user_id: uuid.UUID,
    status_in: AdminUserStatusUpdate,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Suspends or unsuspends a user account."""
    user = await admin_service.update_user_status(
        db, admin_user=auth.user, user_id=user_id, is_active=status_in.is_active, reason=status_in.reason
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    items, _ = await admin_service.list_admin_users(db, search=user.email, limit=1)
    if not items:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return items[0]


@router.delete("/users/{user_id}")
async def delete_admin_user(
    user_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Permanently removes a user account with audit trail."""
    if user_id == auth.user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot delete your own administrative account.")
    deleted = await admin_service.delete_user(db, admin_user=auth.user, user_id=user_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return {"status": "deleted", "user_id": str(user_id)}


# =========================================================================
# 3. Organization Management
# =========================================================================

@router.get("/organizations")
async def list_admin_organizations(
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists organizations across all tenants."""
    items, total = await admin_service.list_admin_organizations(
        db, search=search, limit=limit, offset=offset
    )
    return {"items": [item.model_dump() for item in items], "total": total}


# =========================================================================
# 4. Website Management
# =========================================================================

@router.get("/websites")
async def list_admin_websites(
    search: Optional[str] = Query(None),
    org_id: Optional[uuid.UUID] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists registered websites across tenants."""
    items, total = await admin_service.list_admin_websites(
        db, search=search, org_id=org_id, limit=limit, offset=offset
    )
    return {"items": [item.model_dump() for item in items], "total": total}


@router.post("/websites/{website_id}/force-scan")
async def force_scan_website(
    website_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Forces an immediate security assessment via the scanner pipeline."""
    scan = await admin_service.force_scan_website(db, admin_user=auth.user, website_id=website_id)
    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Website not found.")
    return {"status": "queued", "scan_id": str(scan.id), "domain": scan.domain}


@router.delete("/websites/{website_id}")
async def delete_admin_website(
    website_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Deletes a website and records an audit log entry."""
    deleted = await admin_service.delete_admin_website(db, admin_user=auth.user, website_id=website_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Website not found.")
    return {"status": "deleted", "website_id": str(website_id)}


# =========================================================================
# 5. Scan & Queue Management
# =========================================================================

@router.get("/scans")
async def list_admin_scans(
    status_filter: Optional[str] = Query(None, alias="status"),
    org_id: Optional[uuid.UUID] = Query(None),
    search: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists scans across all tenants."""
    items, total = await admin_service.list_admin_scans(
        db, status=status_filter, org_id=org_id, search=search, limit=limit, offset=offset
    )
    return {"items": [item.model_dump() for item in items], "total": total}


@router.post("/scans/{scan_id}/retry", response_model=ScanResponse)
async def retry_failed_scan(
    scan_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Forces retry of a queued or failed scan."""
    stmt = select(Scan).where(Scan.id == scan_id)
    result = await db.execute(stmt)
    scan = result.scalar_one_or_none()

    if not scan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan not found.")

    scan.status = "queued"
    scan.error_message = None
    await db.commit()

    try:
        scan_website_task.delay(str(scan_id))
    except Exception:
        sync_db = get_sync_db()
        try:
            execute_scan_job(scan_id, sync_db)
        finally:
            sync_db.close()

    await record_audit_event(
        db=db,
        action="ADMIN_RETRY_SCAN",
        entity_type="SCAN",
        organization_id=scan.organization_id,
        user_id=auth.user.id,
        entity_id=str(scan_id),
        metadata={"domain": scan.domain, "status": "queued"},
    )

    res = await db.execute(select(Scan).options(selectinload(Scan.checks)).where(Scan.id == scan_id))
    return res.scalar_one()


@router.delete("/scans/{scan_id}")
async def delete_admin_scan(
    scan_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Deletes a scan record safely."""
    deleted = await admin_service.delete_admin_scan(db, admin_user=auth.user, scan_id=scan_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scan not found.")
    return {"status": "deleted", "scan_id": str(scan_id)}


# =========================================================================
# 6. Subscription, Billing Operations & Manual Plan Overrides
# =========================================================================

@router.get("/subscriptions", response_model=List[AdminSubscriptionItem])
async def list_admin_subscriptions(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    search: Optional[str] = Query(None, max_length=120),
    plan: Optional[str] = Query(None, pattern="^(all|free|basic|pro|agency)$"),
    status_filter: Optional[str] = Query(None, alias="status", max_length=40),
    provider: Optional[str] = Query(None, pattern="^(all|none|razorpay|dodo|stripe)$"),
    currency: Optional[str] = Query(None, pattern="^(all|inr|usd)$"),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists subscription tiers, statuses, provider metadata, and usage counts."""
    return await admin_service.list_admin_subscriptions(
        db,
        limit=limit,
        offset=offset,
        search=search,
        plan=plan,
        status=status_filter,
        provider=provider,
        currency=currency,
    )


@router.get(
    "/subscriptions/overview",
    response_model=AdminSubscriptionOverviewResponse,
    summary="Admin Subscription & Billing Operational Overview",
)
async def get_admin_subscription_overview(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns operational billing metrics with INR and USD totals strictly separated."""
    return await admin_service.get_admin_subscription_overview(db)


@router.get(
    "/subscriptions/directory",
    response_model=AdminSubscriptionDirectoryResponse,
    summary="Paginated Admin Subscriptions Directory",
)
async def list_admin_subscriptions_directory(
    search: Optional[str] = Query(None, max_length=120),
    plan: Optional[str] = Query(None, pattern="^(all|free|basic|pro|agency)$"),
    status_filter: Optional[str] = Query(None, alias="status", max_length=40),
    provider: Optional[str] = Query(None, pattern="^(all|none|razorpay|dodo|stripe)$"),
    currency: Optional[str] = Query(None, pattern="^(all|inr|usd)$"),
    billing_interval: Optional[str] = Query(None, pattern="^(all|month|year)$"),
    cancel_at_period_end: Optional[bool] = Query(None),
    has_failed_webhook: Optional[bool] = Query(None),
    sort_by: str = Query("created_at", pattern="^(created_at|updated_at|current_period_end|amount_cents|plan|status)$"),
    sort_dir: str = Query("desc", pattern="^(asc|desc)$"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Searches, filters, sorts, and paginates subscriptions across tenants."""
    return await admin_service.list_admin_subscriptions_directory(
        db,
        search=search,
        plan=plan,
        status_filter=status_filter,
        provider=provider,
        currency=currency,
        billing_interval=billing_interval,
        cancel_at_period_end=cancel_at_period_end,
        has_failed_webhook=has_failed_webhook,
        sort_by=sort_by,
        sort_dir=sort_dir,
        limit=limit,
        offset=offset,
    )


@router.post("/subscriptions/override-plan")
async def override_organization_plan(
    body: AdminPlanOverrideRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Manually overrides an organization's subscription tier.
    Requires an explicit justification reason which is immutably recorded in audit logs.
    """
    if not body.reason.strip():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="An explicit justification reason is required.")

    sub = await admin_service.override_organization_plan(
        db, admin_user=auth.user, organization_id=body.organization_id, new_plan=body.new_plan, reason=body.reason
    )
    return {
        "status": "success",
        "organization_id": str(body.organization_id),
        "plan": sub.plan,
        "reason": body.reason,
    }


@router.post(
    "/subscriptions/webhooks/{webhook_event_id}/retry",
    response_model=AdminSubscriptionActionResponse,
    summary="Retry / Resync Failed Payment Webhook",
)
async def retry_admin_subscription_webhook(
    webhook_event_id: uuid.UUID,
    body: AdminSubscriptionActionRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Safely resynchronizes a failed webhook event against authoritative provider APIs when supported."""
    await check_rate_limit(
        key=f"ratelimit:admin_sub_webhook_retry:{auth.user.id}",
        max_requests=20,
        window_seconds=300,
    )
    return await admin_service.retry_admin_failed_webhook(
        db,
        admin_user=auth.user,
        webhook_event_id=webhook_event_id,
        reason=body.reason,
    )


@router.get(
    "/subscriptions/{subscription_id}",
    response_model=AdminSubscriptionDetailResponse,
    summary="Inspect Customer Subscription & Billing Ledger",
)
async def get_admin_subscription_detail(
    subscription_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Loads full masked inspection details, transactions, webhook events, billing emails, and audit history."""
    detail = await admin_service.get_admin_subscription_detail(db, subscription_id=subscription_id)
    if not detail:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found.")
    return detail


@router.post(
    "/subscriptions/{subscription_id}/reconcile",
    response_model=AdminSubscriptionActionResponse,
    summary="Reconcile Subscription State From Payment Provider",
)
async def reconcile_admin_subscription(
    subscription_id: uuid.UUID,
    body: AdminSubscriptionActionRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Verifies and synchronizes subscription state from authoritative payment provider APIs."""
    await check_rate_limit(
        key=f"ratelimit:admin_sub_reconcile:{auth.user.id}",
        max_requests=20,
        window_seconds=300,
    )
    return await admin_service.reconcile_admin_subscription(
        db,
        admin_user=auth.user,
        subscription_id=subscription_id,
        reason=body.reason,
    )


@router.post(
    "/subscriptions/{subscription_id}/cancel",
    response_model=AdminSubscriptionActionResponse,
    summary="Cancel Customer Subscription (Period End or Immediate)",
)
async def cancel_admin_subscription(
    subscription_id: uuid.UUID,
    body: AdminSubscriptionCancelRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Cancels an active paid subscription with explicit admin audit reason."""
    await check_rate_limit(
        key=f"ratelimit:admin_sub_cancel:{auth.user.id}",
        max_requests=15,
        window_seconds=300,
    )
    return await admin_service.cancel_admin_subscription(
        db,
        admin_user=auth.user,
        subscription_id=subscription_id,
        cancel_at_period_end=body.cancel_at_period_end,
        reason=body.reason,
    )


@router.get("/coupons")
async def get_admin_coupons(
    auth: AuthContext = Depends(require_admin),
):
    """Returns promotional/coupon system status aligned with active payment providers."""
    from app.core.config import settings

    active_providers: List[str] = []
    if getattr(settings, "ENABLE_RAZORPAY", False):
        active_providers.append("razorpay")
    if getattr(settings, "ENABLE_DODO", False):
        active_providers.append("dodo")

    return {
        "provider": getattr(settings, "DEFAULT_PAYMENT_PROVIDER", "razorpay"),
        "active_providers": active_providers,
        "configured": False,
        "message": (
            "Promotional discounts and coupons are managed directly through "
            "Razorpay (INR) and Dodo Payments (USD). Legacy Stripe checkout is disabled."
        ),
        "coupons": [],
    }


# =========================================================================
# 7. Support & Contact Management
# =========================================================================

@router.get("/support/tickets", response_model=List[AdminSupportTicketItem])
async def list_admin_support_tickets(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists customer support tickets."""
    return await admin_service.list_admin_support_tickets(
        db, status=status_filter, limit=limit, offset=offset
    )


@router.patch("/support/tickets/{ticket_id}", response_model=AdminSupportTicketItem)
async def update_admin_support_ticket(
    ticket_id: uuid.UUID,
    body: AdminSupportTicketUpdate,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Updates status or priority of a support ticket."""
    ticket = await admin_service.update_support_ticket(
        db, admin_user=auth.user, ticket_id=ticket_id, status=body.status, priority=body.priority
    )
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Support ticket not found.")
    tickets = await admin_service.list_admin_support_tickets(db, limit=1)
    # Return formatted item
    return AdminSupportTicketItem(
        id=ticket.id,
        user_id=ticket.user_id,
        organization_id=ticket.organization_id,
        subject=ticket.subject,
        message=ticket.message,
        status=ticket.status,
        priority=ticket.priority,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )


@router.get("/support/tickets/{ticket_id}/messages", response_model=List[AdminSupportTicketMessageItem])
async def get_admin_support_ticket_messages(
    ticket_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists both public replies and internal staff notes for a support ticket."""
    _ticket, messages = await list_admin_ticket_messages(db, ticket_id=ticket_id)
    return messages


@router.post(
    "/support/tickets/{ticket_id}/messages",
    response_model=AdminSupportTicketMessageItem,
    status_code=status.HTTP_201_CREATED,
)
async def create_admin_support_ticket_message(
    ticket_id: uuid.UUID,
    body: AdminSupportTicketMessageCreate,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Posts either a public staff reply OR an internal staff note on a support ticket.
    Customer email notifications are dispatched ONLY when visibility == 'public'.
    """
    ticket, msg, customer_user = await create_admin_ticket_message(
        db,
        admin_user=auth.user,
        ticket_id=ticket_id,
        body_text=body.body,
        visibility=body.visibility,
    )
    await db.commit()
    await db.refresh(msg)

    if msg.visibility == "public":
        dispatch_staff_public_reply_email_after_commit(
            ticket=ticket,
            message=msg,
            customer_user=customer_user,
            responder_name=auth.user.name or auth.user.email,
        )

    return AdminSupportTicketMessageItem(
        id=msg.id,
        ticket_id=msg.ticket_id,
        author_user_id=msg.author_user_id,
        author_email=auth.user.email,
        author_name=auth.user.name or auth.user.email,
        author_type=msg.author_type,
        visibility=msg.visibility,
        body=msg.body,
        created_at=msg.created_at,
    )


@router.get("/support/contacts", response_model=List[AdminContactItem])
async def list_admin_contacts(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists contact inquiries."""
    return await admin_service.list_admin_contact_messages(
        db, status=status_filter, limit=limit, offset=offset
    )


@router.patch("/support/contacts/{contact_id}", response_model=AdminContactItem)
async def update_admin_contact(
    contact_id: uuid.UUID,
    body: AdminContactUpdate,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Updates review status of a contact message."""
    if not body.status:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Status is required.")
    msg = await admin_service.update_contact_message(
        db, admin_user=auth.user, contact_id=contact_id, status=body.status
    )
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contact message not found.")
    return AdminContactItem(
        id=msg.id,
        name=msg.name,
        email=msg.email,
        subject=msg.subject,
        message=msg.message,
        status=msg.status,
        created_at=msg.created_at,
    )


# =========================================================================
# 8. Audit Logs
# =========================================================================

@router.get("/audit-logs")
async def list_admin_audit_logs(
    action: Optional[str] = Query(None),
    entity_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves immutable security audit logs."""
    items, total = await admin_service.list_admin_audit_logs(
        db, action=action, entity_type=entity_type, limit=limit, offset=offset
    )
    return {"items": [item.model_dump() for item in items], "total": total}


# =========================================================================
# 9. System Health & Platform Analytics
# =========================================================================

@router.get("/system/health", response_model=AdminSystemHealth)
async def get_admin_system_health(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Probes status of database, Redis, Celery, API, and AI providers without leaking secrets."""
    return await admin_service.get_admin_system_health(db)


@router.get("/analytics", response_model=AdminAnalyticsResponse)
async def get_admin_analytics(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Calculates operational and AI generation analytics from real database data."""
    return await admin_service.get_admin_analytics(db)


@router.get("/email-templates")
async def list_email_templates(
    auth: AuthContext = Depends(require_admin),
):
    """Lists built-in email notification templates."""
    return {
        "templates": [
            {"id": "welcome_email", "name": "Welcome & Account Activation", "category": "Auth", "type": "html"},
            {"id": "scan_completed", "name": "Security Scan Completed", "category": "Scanner", "type": "html"},
            {"id": "monitoring_alert", "name": "Security Drift & Monitoring Alert", "category": "Monitoring", "type": "html"},
            {"id": "subscription_upgrade", "name": "Subscription Plan Upgrade Confirmation", "category": "Billing", "type": "html"},
            {"id": "support_response", "name": "Customer Support Ticket Response", "category": "Support", "type": "html"},
        ]
    }


# =========================================================================
# 10. Security Badge Policy Governance (VB-7)
# =========================================================================

@router.get(
    "/badges/policy",
    response_model=BadgePolicyResponse,
    summary="Get Active Security Badge Policy",
)
async def get_active_badge_policy(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves the active Verified Badge policy for the platform."""
    return await BadgePolicyService.get_active_policy(db)


@router.patch(
    "/badges/policy",
    response_model=BadgePolicyResponse,
    summary="Update Active Security Badge Policy",
)
async def update_active_badge_policy(
    updates: BadgePolicyUpdate,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Updates the active Verified Badge policy with strict bounds validation and audit logging.
    Historical verifications are preserved unchanged as point-in-time snapshots.
    """
    policy = await BadgePolicyService.get_active_policy(db)
    updated = await BadgePolicyService.update_policy(
        db=db,
        policy_id=policy.id,
        updates=updates,
        admin_user_id=auth.user.id,
        admin_org_id=auth.organization.id,
    )
    await db.commit()
    return updated


@router.get(
    "/badges/policies",
    response_model=List[BadgePolicyResponse],
    summary="List All Security Badge Policies",
)
async def list_badge_policies(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists all configured badge policies."""
    return await BadgePolicyService.list_policies(db)


@router.patch(
    "/badges/policies/{policy_id}",
    response_model=BadgePolicyResponse,
    summary="Update Specific Security Badge Policy",
)
async def update_specific_badge_policy(
    policy_id: uuid.UUID,
    updates: BadgePolicyUpdate,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Updates a specific badge policy by ID."""
    updated = await BadgePolicyService.update_policy(
        db=db,
        policy_id=policy_id,
        updates=updates,
        admin_user_id=auth.user.id,
        admin_org_id=auth.organization.id,
    )
    await db.commit()
    return updated


# =========================================================================
# 11. Email Service Diagnostics & Smoke Testing
# =========================================================================

@router.get(
    "/email/health",
    summary="Email Provider, Queue & Ledger Health Diagnostics",
)
async def get_email_provider_health(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns active email provider, queue backlog, dedicated email worker, and ledger diagnostics.
    Strictly sanitizes credentials, secrets, PII, and auth tokens.
    """
    from app.services.email_dispatch_service import get_email_observability_snapshot
    from app.db.session import get_sync_db

    sync_db = get_sync_db()
    try:
        return get_email_observability_snapshot(sync_db)
    finally:
        sync_db.close()


@router.post(
    "/email/test",
    response_model=AdminEmailTestResponse,
    summary="Send Controlled Transactional Test Email",
)
async def send_admin_test_email(
    payload: AdminEmailTestRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Dispatches a single, protected test email to verify transactional delivery.
    Enforces administrator authorization, rate-limiting, recipient allowlist, and audit logging.
    """
    # 1. Rate-limit test email sends (5 requests per 60 seconds per admin)
    await check_rate_limit(
        key=f"admin_email_test:{auth.user.id}",
        max_requests=5,
        window_seconds=60,
    )

    correlation_id = f"test_{uuid.uuid4().hex[:12]}"
    tid = (payload.template_id or "welcome").lower().strip()
    recipient = payload.recipient_email.strip().lower()

    from app.services.email_templates import REGISTERED_EMAIL_TEMPLATES

    # 2. Strict template allowlisting from single authoritative registry
    ALLOWED_TEST_TEMPLATES = set(REGISTERED_EMAIL_TEMPLATES) | {"custom"}
    if tid not in ALLOWED_TEST_TEMPLATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid template_id '{tid}'. Allowed templates: {sorted(list(ALLOWED_TEST_TEMPLATES))}",
        )

    # 3. Recipient validation and header injection defense
    if "\r" in recipient or "\n" in recipient:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Header injection characters detected in recipient address.",
        )

    if tid == "custom":
        subject = (payload.custom_subject or "SiteSecura Admin Test Message").strip()
        body = (payload.custom_body or "This is a controlled transactional email test message from SiteSecura.").strip()
        msg = EmailMessage(
            to=recipient,
            subject=subject,
            text_body=body,
            html_body=None,  # Prohibit arbitrary raw HTML submission via admin endpoint
            idempotency_key=correlation_id,
            template_id="custom",
        )
        deliv_res = default_email_service.send_message(msg)
    else:
        sample_context = {
            "user_name": auth.user.name or "Administrator",
            "domain": "test.sitesecura.com",
            "days_remaining": 7,
            "previous_score": 90,
            "current_score": 75,
            "finding_title": "Missing Content-Security-Policy Header",
            "severity": "high",
            "summary": "The HTTP Content-Security-Policy response header is not configured on the origin server.",
            "error_details": "Simulated origin connection timeout (504 Gateway Timeout)",
            "status_code": 504,
            "score": 85,
            "risk_level": "Good",
            "scan_id": str(uuid.uuid4()),
            "organization_name": auth.organization.name or "SiteSecura Admin",
            "website_summaries": [
                {"domain": "test.sitesecura.com", "score": 85, "ssl_days_remaining": 28}
            ],
            "sender_name": auth.user.name or "Test Sender",
            "sender_email": recipient,
            "inquiry_subject": "Admin Email Template Test",
            "message_text": "Controlled diagnostic payload from /admin/email/test.",
            "contact_id": correlation_id,
            "ticket_ref": correlation_id,
            "ticket_subject": "Support Template Diagnostic",
            "priority": "normal",
            "incident_duration_label": "4 minutes",
            "recovery_summary": "HTTP/HTTPS probes returned 200 OK.",
            "inviter_name": auth.user.name or "Administrator",
            "role": "member",
            "accept_url": f"{get_email_app_base_url()}/accept-invite",
            "expires_hours": settings.TEAM_INVITATION_EXPIRY_HOURS,
            "reply_body": "Sample public support update from /admin/email/test.",
            "responder_name": auth.user.name or "SiteSecura Support",
            "customer_name": auth.user.name or "Customer",
        }
        deliv_res = default_email_service.send_template_email(
            to_email=recipient,
            template_id=tid,
            template_context=sample_context,
            idempotency_key=correlation_id,
        )

    # 4. Record sanitized security audit log (never persist plaintext recipient PII in AuditLog)
    from app.repositories.email_ledger import compute_email_hmac_hash
    from app.services.email_providers.base import redact_email_address

    await record_audit_event(
        db=db,
        action="ADMIN_EMAIL_TEST",
        entity_type="EMAIL",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=correlation_id,
        metadata={
            "recipient_redacted": redact_email_address(recipient),
            "recipient_hash": compute_email_hmac_hash(recipient),
            "template_id": tid,
            "success": deliv_res.success,
            "status": deliv_res.status,
            "provider": deliv_res.provider,
            "provider_message_id": deliv_res.provider_message_id,
            "error": deliv_res.error_message,
        },
    )

    return AdminEmailTestResponse(
        success=deliv_res.success,
        status=deliv_res.status,
        provider=deliv_res.provider,
        provider_message_id=deliv_res.provider_message_id,
        recipient=recipient,
        error=deliv_res.error_message,
        correlation_id=correlation_id,
    )


# =========================================================================
# 11. Agency Partner Program Application Management (Phase 1C)
# =========================================================================

@router.get(
    "/partner-applications/stats",
    response_model=AdminPartnerApplicationStatsResponse,
    summary="Get Agency Partner Application Statistics",
)
async def get_admin_partner_application_stats(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns database-backed partner application counts across statuses."""
    return await get_partner_application_stats(db)


@router.get(
    "/partner-applications",
    response_model=AdminPartnerApplicationListResponse,
    summary="List Agency Partner Applications",
)
async def list_admin_partner_applications(
    search: Optional[str] = Query(None, max_length=120),
    status_filter: Optional[str] = Query(None, alias="status"),
    business_type: Optional[str] = Query(None, max_length=80),
    country: Optional[str] = Query(None, max_length=100),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort: str = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists, filters, sorts, and paginates partner applications for administrator review."""
    return await list_partner_applications_admin(
        db,
        search=search,
        status_filter=status_filter,
        business_type=business_type,
        country=country,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/partner-applications/{application_id}",
    response_model=AdminPartnerApplicationDetailResponse,
    summary="Get Agency Partner Application Detail",
)
async def get_admin_partner_application_detail(
    application_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns full partner application details, internal admin notes, email delivery state, and audit history."""
    return await get_partner_application_detail_admin(db, application_id=application_id)


@router.patch(
    "/partner-applications/{application_id}/status",
    response_model=AdminPartnerStatusUpdateResponse,
    summary="Update Agency Partner Application Status",
)
async def update_admin_partner_application_status(
    application_id: uuid.UUID,
    body: AdminPartnerStatusUpdateRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Transitions a partner application through allowed review states with concurrency checks,
    audit trail recording, and post-commit applicant notification dispatch for decisions.
    """
    return await update_partner_application_status_admin(
        db,
        application_id=application_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        target_status=body.target_status,
        expected_current_status=body.expected_current_status,
        rejection_reason=body.rejection_reason,
    )


@router.patch(
    "/partner-applications/{application_id}/notes",
    response_model=AdminPartnerApplicationDetailResponse,
    summary="Update Private Admin Review Notes",
)
async def update_admin_partner_application_notes(
    application_id: uuid.UUID,
    body: AdminPartnerNotesUpdateRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Saves private internal review notes on a partner application with audit logging."""
    return await update_partner_application_notes_admin(
        db,
        application_id=application_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-applications/{application_id}/invite",
    response_model=AdminPartnerInviteActionResponse,
    summary="Activate Approved Partner Application & Send Invitation",
)
async def create_admin_partner_invitation(
    application_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Creates an invited AgencyPartner record (if absent) and single-use invitation for an approved
    application, then dispatches the invitation email strictly after database commit.
    """
    return await invite_approved_partner_application(
        db,
        application_id=application_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.post(
    "/partner-invitations/{invitation_id}/resend",
    response_model=AdminPartnerInviteActionResponse,
    summary="Rotate & Resend Partner Invitation",
)
async def resend_admin_partner_invitation(
    invitation_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Rotates the invitation token, extends expiry, and resends the partner invitation email."""
    return await resend_partner_invitation(
        db,
        invitation_id=invitation_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.post(
    "/partner-invitations/{invitation_id}/revoke",
    response_model=AdminPartnerInviteActionResponse,
    summary="Revoke Pending Partner Invitation",
)
async def revoke_admin_partner_invitation(
    invitation_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Revokes a pending partner invitation so its token can no longer be accepted."""
    return await revoke_partner_invitation(
        db,
        invitation_id=invitation_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.get(
    "/agency-partners/overview",
    response_model=AdminAgencyPartnerOverviewResponse,
    summary="Get Agency Partner Admin Center Overview & Analytics",
)
async def get_agency_partner_overview(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns real PostgreSQL aggregations across all Agency Partner workflows and recent audit activity."""
    return await get_admin_agency_partner_overview(db)


@router.get(
    "/partners",
    response_model=AdminPartnerDirectoryListResponse,
    summary="List Agency Partner Accounts Directory",
)
async def list_agency_partners_directory(
    search: Optional[str] = Query(None, max_length=120),
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists Agency Partner accounts isolated from SiteSecura's paid Agency SaaS tier."""
    return await list_admin_partners_directory(
        db,
        search=search,
        status=status_filter,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/partners/{partner_id}/status",
    response_model=AdminPartnerAccountStatusUpdateResponse,
    summary="Update Agency Partner Account Status (Suspend / Deactivate / Reactivate)",
)
async def update_agency_partner_account_status(
    partner_id: uuid.UUID,
    body: AdminPartnerAccountStatusUpdateRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await check_rate_limit(
        key=f"ratelimit:admin_partner_status:{auth.user.id}",
        max_requests=30,
        window_seconds=300,
    )
    return await update_partner_status_admin(
        db,
        partner_id=partner_id,
        target_status=body.target_status,
        reason=body.reason,
        admin_notes=body.admin_notes,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.get(
    "/agency-partners/settings",
    response_model=AdminPartnerProgramSettingsResponse,
    summary="Get Read-Only Agency Partner Program Policy & Email Configuration",
)
async def get_agency_partner_program_settings(
    auth: AuthContext = Depends(require_admin),
):
    """Returns read-only server configuration for commissions, expiry rules, payout thresholds, and email transport."""
    return get_admin_partner_program_settings()


@router.get(
    "/partner-applications/{application_id}/invitation-preview",
    response_model=AdminPartnerInvitationPreviewResponse,
    summary="Render Non-Activating Preview of Partner Invitation Email",
)
async def get_partner_invitation_preview(
    application_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Renders the server-authoritative HTML and plain-text partner invitation email preview
    using a non-activating placeholder URL. Never creates or exposes live invitation tokens.
    """
    return await preview_partner_invitation_email_admin(db, application_id=application_id)


@router.post(
    "/partner-applications/{application_id}/invitation-test-send",
    response_model=AdminPartnerInvitationTestSendResponse,
    summary="Send Controlled Non-Activating Test Preview of Partner Invitation Email",
)
async def post_partner_invitation_test_send(
    application_id: uuid.UUID,
    payload: Optional[AdminPartnerInvitationTestSendRequest] = None,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Queues a rate-limited, clearly marked [TEST PREVIEW] email using non-activating preview links.
    Never alters application status or creates partner/invitation activation records.
    """
    await check_rate_limit(
        key=f"admin_partner_invite_test:{auth.user.id}",
        max_requests=5,
        window_seconds=60,
    )
    return await send_partner_invitation_test_email_admin(
        db,
        application_id=application_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        recipient_email=payload.recipient_email if payload else None,
    )


@router.post(
    "/partner-applications/{application_id}/email-deliveries/{delivery_id}/retry",
    response_model=AdminPartnerApplicationDetailResponse,
    summary="Safely Retry a Pending or Failed Partner Email Delivery",
)
async def post_partner_application_email_retry(
    application_id: uuid.UUID,
    delivery_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Retries a single stuck (`pending`) or failed (`failed`) EmailDelivery linked to a partner
    application without creating duplicate invitations or sending duplicates for accepted mail.
    """
    await check_rate_limit(
        key=f"admin_partner_email_retry:{auth.user.id}",
        max_requests=5,
        window_seconds=60,
    )
    return await retry_partner_email_delivery_admin(
        db,
        application_id=application_id,
        delivery_id=delivery_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.post(
    "/partner-applications/{application_id}/email-deliveries/{delivery_id}/sync-status",
    response_model=AdminPartnerApplicationDetailResponse,
    summary="Sync Partner Email Delivery Status from Resend API",
)
async def post_partner_application_email_sync_status(
    application_id: uuid.UUID,
    delivery_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Queries Resend read-only for authoritative delivery/bounce/complaint status on a provider message ID."""
    await check_rate_limit(
        key=f"admin_partner_email_sync:{auth.user.id}",
        max_requests=10,
        window_seconds=60,
    )
    return await sync_partner_email_delivery_status_admin(
        db,
        application_id=application_id,
        delivery_id=delivery_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.get(
    "/partner-referrals/stats",
    response_model=AdminPartnerReferralStatsResponse,
    summary="Get Agency Partner Referral Statistics",
)
async def get_admin_partner_referrals_stats(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns database-backed partner referral counts across review and attribution statuses."""
    return await get_admin_partner_referral_stats(db)


@router.get(
    "/partner-referrals",
    response_model=AdminPartnerReferralListResponse,
    summary="List Agency Partner Referrals",
)
async def list_admin_partner_referrals(
    search: Optional[str] = Query(None, max_length=120),
    status_filter: Optional[str] = Query(None, alias="status"),
    partner_id: Optional[uuid.UUID] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    sort: str = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists, filters, sorts, and paginates partner referrals for administrator attribution review."""
    return await list_partner_referrals_admin(
        db,
        search=search,
        status_filter=status_filter,
        partner_id=partner_id,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/partner-referrals/{referral_id}",
    response_model=AdminPartnerReferralDetailResponse,
    summary="Get Agency Partner Referral Detail",
)
async def get_admin_partner_referral_detail(
    referral_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns full partner referral details, eligibility checks, attribution state, email status, and audit history."""
    return await get_partner_referral_detail_admin(db, referral_id=referral_id)


@router.patch(
    "/partner-referrals/{referral_id}/status",
    response_model=AdminPartnerReferralStatusUpdateResponse,
    summary="Update Agency Partner Referral Attribution Status",
)
async def update_admin_partner_referral_status(
    referral_id: uuid.UUID,
    body: AdminPartnerReferralStatusUpdateRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Transitions a customer-confirmed referral through review and either establishes an active
    AgencyPartnerAttribution record or rejects with a required internal reason.
    """
    return await update_partner_referral_status_admin(
        db,
        referral_id=referral_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        target_status=body.target_status,
        expected_current_status=body.expected_current_status,
        rejection_reason=body.rejection_reason,
        customer_visible_rejection_reason=body.customer_visible_rejection_reason,
    )


@router.patch(
    "/partner-referrals/{referral_id}/notes",
    response_model=AdminPartnerReferralDetailResponse,
    summary="Update Private Admin Referral Notes",
)
async def update_admin_partner_referral_notes(
    referral_id: uuid.UUID,
    body: AdminPartnerReferralNotesUpdateRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Saves private internal review notes on a partner referral with audit logging."""
    return await update_partner_referral_notes_admin(
        db,
        referral_id=referral_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-referrals/{referral_id}/email-deliveries/{delivery_id}/retry",
    response_model=AdminPartnerReferralDetailResponse,
    summary="Safely Retry a Pending or Failed Referral Email Delivery",
)
async def post_partner_referral_email_retry(
    referral_id: uuid.UUID,
    delivery_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Retries a single stuck (`pending`) or failed (`failed`) EmailDelivery linked to a partner
    referral without creating duplicate referrals, attributions, or duplicate sends for accepted mail.
    """
    await check_rate_limit(
        key=f"admin_partner_ref_email_retry:{auth.user.id}",
        max_requests=5,
        window_seconds=60,
    )
    return await retry_partner_referral_email_delivery_admin(
        db,
        referral_id=referral_id,
        delivery_id=delivery_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


@router.post(
    "/partner-referrals/{referral_id}/email-deliveries/{delivery_id}/sync-status",
    response_model=AdminPartnerReferralDetailResponse,
    summary="Sync Partner Referral Email Delivery Status from Resend API",
)
async def post_partner_referral_email_sync_status(
    referral_id: uuid.UUID,
    delivery_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Queries Resend read-only for authoritative delivery/bounce/complaint status on a referral email."""
    await check_rate_limit(
        key=f"admin_partner_ref_email_sync:{auth.user.id}",
        max_requests=10,
        window_seconds=60,
    )
    return await sync_partner_referral_email_delivery_status_admin(
        db,
        referral_id=referral_id,
        delivery_id=delivery_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
    )


# =========================================================================
# 9. Agency Partner Program — Commission Ledger & Reconciliation
# =========================================================================


@router.get(
    "/partner-commissions/stats",
    response_model=AdminPartnerCommissionStatsResponse,
    summary="Get Agency Partner Commission Statistics",
)
async def get_admin_partner_commission_stats(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns global currency-separated commission statistics and counts across all partners."""
    return await get_admin_partner_commission_stats_async(db)


@router.get(
    "/partner-commissions",
    response_model=AdminPartnerCommissionListResponse,
    summary="List Agency Partner Commission Ledger Entries",
)
async def list_admin_partner_commissions(
    entry_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    currency: Optional[str] = Query(None, max_length=16),
    partner_id: Optional[uuid.UUID] = Query(None),
    requires_review: Optional[bool] = Query(None),
    search: Optional[str] = Query(None, max_length=120),
    sort: PartnerCommissionSortMode = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lists partner commission ledger entries with currency-separated aggregates and audit context."""
    return await list_admin_partner_commissions_async(
        db,
        entry_type=entry_type,
        status_filter=status_filter,
        currency=currency,
        partner_id=partner_id,
        requires_review=requires_review,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/partner-commissions/reconcile",
    response_model=AdminPartnerCommissionReconcileResponse,
    summary="Run Agency Partner Commission Reconciliation",
)
async def reconcile_admin_partner_commissions(
    body: AdminPartnerCommissionReconcileRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Audits paid/refunded/disputed transactions against the commission ledger and optionally repairs discrepancies."""
    await check_rate_limit(
        key=f"ratelimit:admin_comm_reconcile:{auth.user.id}",
        max_requests=20,
        window_seconds=300,
    )
    pending_notifications: List[CommissionProcessResult] = []
    result = await db.run_sync(
        lambda sync_db: run_commission_reconciliation_sync(
            sync_db,
            dry_run=body.dry_run,
            organization_id=body.organization_id,
            partner_id=body.partner_id,
            limit=body.limit,
            actor_user=auth.user,
            actor_org_id=auth.organization.id,
            commit=False,
            pending_notifications_out=pending_notifications,
        )
    )
    if not body.dry_run:
        await db.commit()
        if pending_notifications:
            await db.run_sync(lambda sync_db: dispatch_commission_notifications_batch(pending_notifications, sync_db=sync_db))
            await db.commit()
    return result


@router.get(
    "/partner-commissions/{commission_id}",
    response_model=AdminPartnerCommissionDetailResponse,
    summary="Get Agency Partner Commission Entry Detail",
)
async def get_admin_partner_commission_detail(
    commission_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Returns full calculation breakdown, provider event traceability, linked reversals, and audit history."""
    return await get_admin_partner_commission_detail_async(db, commission_id=commission_id)


@router.post(
    "/partner-commissions/{commission_id}/adjustments",
    response_model=AdminPartnerCommissionAdjustmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Append-Only Manual Commission Adjustment",
)
async def create_admin_partner_commission_adjustment(
    commission_id: uuid.UUID,
    body: AdminPartnerCommissionAdjustmentRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Appends an immutable positive or negative manual adjustment linked to an existing ledger entry."""
    def _do_adjust(sync_db):
        adj = create_manual_commission_adjustment(
            sync_db,
            original_entry_id=commission_id,
            adjustment_amount_minor=body.adjustment_amount_minor,
            currency=body.currency,
            reason=body.reason,
            admin_user=auth.user,
            admin_org_id=auth.organization.id,
        )
        return adj.id

    adj_id = await db.run_sync(_do_adjust)
    await db.commit()

    # Load the created adjustment item and updated original status cleanly
    adj_detail = await get_admin_partner_commission_detail_async(db, commission_id=adj_id)
    orig_detail = await get_admin_partner_commission_detail_async(db, commission_id=commission_id)
    return {
        "adjustment": {
            "id": adj_detail["id"],
            "entry_reference": adj_detail["entry_reference"],
            "entry_type": adj_detail["entry_type"],
            "status": adj_detail["status"],
            "partner_id": adj_detail["partner_id"],
            "partner_reference": adj_detail["partner_reference"],
            "partner_business_name": adj_detail["partner_business_name"],
            "partner_status_at_creation": adj_detail["partner_status_at_creation"],
            "customer_organization_id": adj_detail["customer_organization_id"],
            "customer_organization_name": adj_detail["customer_organization_name"],
            "attribution_id": adj_detail["attribution_id"],
            "payment_transaction_id": adj_detail["payment_transaction_id"],
            "provider": adj_detail["provider"],
            "provider_payment_reference": adj_detail["provider_payment_reference"],
            "commission_rate_bps": adj_detail["commission_rate_bps"],
            "rate_percentage_label": adj_detail["rate_percentage_label"],
            "eligible_amount_minor": adj_detail["eligible_amount_minor"],
            "eligible_amount_display": adj_detail["eligible_amount_display"],
            "commission_amount_minor": adj_detail["commission_amount_minor"],
            "commission_amount_display": adj_detail["commission_amount_display"],
            "currency": adj_detail["currency"],
            "requires_admin_review": adj_detail["requires_admin_review"],
            "hold_until": adj_detail["hold_until"],
            "created_at": adj_detail["created_at"],
        },
        "original_entry_id": commission_id,
        "original_entry_status": orig_detail["status"],
    }


@router.post(
    "/partner-commissions/promote-eligible",
    response_model=AdminPartnerCommissionPromoteEligibleResponse,
    summary="Promote Pending or Adjusted Commissions to Eligible Status",
)
async def promote_admin_partner_commissions_eligible(
    body: AdminPartnerCommissionPromoteEligibleRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """
    Explicitly marks non-disputed pending/adjusted commission entries as 'eligible'
    so settlement batches can include them when PARTNER_COMMISSION_HOLD_DAYS is unset.
    """
    await check_rate_limit(
        key=f"ratelimit:admin_comm_promote:{auth.user.id}",
        max_requests=30,
        window_seconds=300,
    )
    return await promote_commission_entries_eligible_admin(
        db,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        reason=body.reason,
        entry_ids=body.entry_ids,
    )


# =========================================================================
# 10. Agency Partner Program — Payout Profiles, Settlement Batches & Payouts
# =========================================================================


@router.get(
    "/partner-payout-profiles",
    response_model=AdminPartnerPayoutProfileListResponse,
    summary="List Partner Payout Profiles (Masked)",
)
async def list_admin_partner_payout_profiles(
    verification_status: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    search: Optional[str] = Query(None, max_length=120),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await list_admin_payout_profiles_async(
        db,
        verification_status=verification_status,
        currency=currency,
        search=search,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/partner-payout-profiles/{profile_id}/verify",
    response_model=AdminPartnerPayoutProfileVerifyResponse,
    summary="Verify, Reject, or Request Update on Partner Payout Profile",
)
async def verify_admin_partner_payout_profile(
    profile_id: uuid.UUID,
    body: AdminPartnerPayoutProfileVerifyRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await admin_verify_payout_profile_async(
        db,
        profile_id=profile_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        target_status=body.target_status,
        verification_notes=body.verification_notes,
        admin_notes=body.admin_notes,
    )


@router.get(
    "/partner-payouts/stats",
    response_model=AdminPartnerPayoutStatsResponse,
    summary="Get Admin Partner Payout Statistics",
)
async def get_admin_partner_payout_stats(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await get_admin_payout_stats_async(db)


@router.post(
    "/partner-payouts/preview",
    response_model=AdminPartnerPayoutPreviewResponse,
    summary="Preview Eligible Commissions for Settlement Batch (Read-Only)",
)
async def preview_admin_partner_payout_batch(
    body: AdminPartnerPayoutPreviewRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await preview_payout_batch_async(db, payload=body)


@router.post(
    "/partner-payouts/batches",
    response_model=AdminPartnerPayoutBatchCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Monthly Partner Payout Batch",
)
async def create_admin_partner_payout_batch(
    body: AdminPartnerPayoutBatchCreateRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await create_payout_batch_async(
        db,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        payload=body,
    )


@router.get(
    "/partner-payouts/batches",
    response_model=AdminPartnerPayoutBatchListResponse,
    summary="List Partner Payout Batches",
)
async def list_admin_partner_payout_batches(
    currency: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await list_admin_payout_batches_async(
        db,
        currency=currency,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/partner-payouts/batches/{batch_id}",
    response_model=AdminPartnerPayoutBatchDetailResponse,
    summary="Get Partner Payout Batch Detail",
)
async def get_admin_partner_payout_batch_detail(
    batch_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await get_admin_payout_batch_detail_async(db, batch_id=batch_id)


@router.post(
    "/partner-payouts/reconcile",
    response_model=AdminPartnerPayoutReconcileResponse,
    summary="Reconcile Partner Payouts and Post-Payout Reversals",
)
async def reconcile_admin_partner_payouts(
    body: AdminPartnerPayoutReconcileRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await check_rate_limit(
        key=f"ratelimit:admin_payout_reconcile:{auth.user.id}",
        max_requests=20,
        window_seconds=300,
    )
    return await run_payout_reconciliation_async(
        db,
        dry_run=body.dry_run,
        currency=body.currency,
        limit=body.limit,
        cursor_after_created_at=body.cursor_after_created_at,
        cursor_after_id=body.cursor_after_id,
        scan_all=body.scan_all,
        actor_user=auth.user,
        actor_org_id=auth.organization.id,
    )


@router.get(
    "/partner-payouts",
    response_model=AdminPartnerPayoutListResponse,
    summary="List Partner Payouts",
)
async def list_admin_partner_payouts(
    status_filter: Optional[str] = Query(None, alias="status"),
    currency: Optional[str] = Query(None, max_length=16),
    partner_id: Optional[uuid.UUID] = Query(None),
    batch_id: Optional[uuid.UUID] = Query(None),
    search: Optional[str] = Query(None, max_length=120),
    sort: PartnerPayoutSortMode = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await list_admin_payouts_async(
        db,
        status_filter=status_filter,
        currency=currency,
        partner_id=partner_id,
        batch_id=batch_id,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/partner-payouts/{payout_id}",
    response_model=AdminPartnerPayoutDetailResponse,
    summary="Get Partner Payout Detail",
)
async def get_admin_partner_payout_detail(
    payout_id: uuid.UUID,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await get_admin_payout_detail_async(db, payout_id=payout_id)


@router.post(
    "/partner-payouts/{payout_id}/approve",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Approve Pending Partner Payout",
)
async def approve_admin_partner_payout(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutApproveRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="approve",
        confirm_approval=body.confirm_approval,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-payouts/{payout_id}/reject",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Reject Partner Payout and Release Commissions",
)
async def reject_admin_partner_payout(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutReasonRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="reject",
        reason=body.reason,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-payouts/{payout_id}/processing",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Mark Approved Partner Payout as Processing",
)
async def mark_admin_partner_payout_processing(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutProcessingRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="processing",
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-payouts/{payout_id}/mark-paid",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Record External Settlement Payment Reference and Mark Payout Paid",
)
async def mark_admin_partner_payout_paid(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutMarkPaidRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="mark_paid",
        external_payment_reference=body.external_payment_reference,
        paid_at=body.paid_at,
        external_payment_method=body.external_payment_method,
        confirmed_paid_amount_minor=body.confirmed_paid_amount_minor,
        currency=body.currency,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-payouts/{payout_id}/mark-failed",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Record External Transfer Failure",
)
async def mark_admin_partner_payout_failed(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutReasonRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="mark_failed",
        reason=body.reason,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-payouts/{payout_id}/hold",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Place Partner Payout On Hold",
)
async def hold_admin_partner_payout(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutReasonRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="hold",
        reason=body.reason,
        admin_notes=body.admin_notes,
    )


@router.post(
    "/partner-payouts/{payout_id}/release-hold",
    response_model=AdminPartnerPayoutTransitionResponse,
    summary="Release Partner Payout Hold",
)
async def release_admin_partner_payout_hold(
    payout_id: uuid.UUID,
    body: AdminPartnerPayoutReasonRequest,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    return await transition_payout_status_async(
        db,
        payout_id=payout_id,
        admin_user=auth.user,
        admin_org_id=auth.organization.id,
        action="release_hold",
        reason=body.reason,
        admin_notes=body.admin_notes,
    )
