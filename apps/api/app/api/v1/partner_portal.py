"""
SiteSecura - Partner Invitations, Dedicated Partner Workspace & Customer Referral Router (Phase 1D + 1E)

Provides:
- Public rate-limited invitation validation (`/partner-invitations/validate`)
- Authenticated, email-verified single-use invitation acceptance (`/partner-invitations/accept`)
- Protected Partner Workspace endpoints (`/partner/me`, `/partner/dashboard`, `/partner/profile`,
  `/partner/referrals/*`) enforcing `require_active_partner` independently of User.role ('agency'/'admin').
- Customer referral confirmation endpoints (`/customer-referrals/*`).
"""
import hashlib
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import PartnerAuthContext, require_active_partner
from app.core.rate_limit import check_rate_limit
from app.core.security import get_current_user_token, get_optional_user_token
from app.db.session import get_db
from app.schemas.partner import (
    CustomerEligibleOrganizationsResponse,
    CustomerReferralConfirmRequest,
    CustomerReferralConfirmResponse,
    CustomerReferralDeclineRequest,
    CustomerReferralDeclineResponse,
    CustomerReferralTokenRequest,
    CustomerReferralValidateResponse,
    PartnerCommissionDetailResponse,
    PartnerCommissionListResponse,
    PartnerCommissionSortMode,
    PartnerCommissionSummaryResponse,
    PartnerDashboardResponse,
    PartnerInvitationAcceptResponse,
    PartnerInvitationTokenRequest,
    PartnerInvitationValidateResponse,
    PartnerMeResponse,
    PartnerProfileResponse,
    PartnerPayoutDetailResponse,
    PartnerPayoutListResponse,
    PartnerPayoutProfileItem,
    PartnerPayoutProfileListResponse,
    PartnerPayoutProfileUpdateRequest,
    PartnerPayoutProfileUpsertRequest,
    PartnerPayoutSortMode,
    PartnerPayoutSummaryResponse,
    PartnerReferralActionResponse,
    PartnerReferralCreateRequest,
    PartnerReferralCreateResponse,
    PartnerReferralDetailResponse,
    PartnerReferralListResponse,
)
from app.services.partner_account_service import (
    accept_partner_invitation,
    build_partner_me_response,
    build_partner_profile_response,
    get_partner_dashboard_data,
    validate_partner_invitation_token,
)
from app.services.partner_commission_service import (
    get_partner_commission_detail_scoped_async,
    get_partner_commission_summary_async,
    list_partner_commissions_scoped_async,
)
from app.services.partner_payout_profile_service import (
    create_partner_payout_profile_async,
    delete_partner_payout_profile_async,
    list_partner_payout_profiles_async,
    update_partner_payout_profile_async,
)
from app.services.partner_payout_service import (
    get_partner_payout_detail_scoped_async,
    get_partner_payout_summary_async,
    list_partner_payouts_scoped_async,
)
from app.services.partner_referral_service import (
    confirm_customer_referral,
    decline_customer_referral,
    get_partner_referral_detail_scoped,
    get_partner_referral_metrics,
    list_customer_eligible_organizations,
    list_partner_referrals_scoped,
    resend_partner_referral_confirmation,
    submit_partner_referral,
    validate_customer_referral_token,
    withdraw_partner_referral,
)

invitations_router = APIRouter(prefix="/partner-invitations", tags=["Partner Invitations"])
partner_router = APIRouter(prefix="/partner", tags=["Partner Workspace"])
customer_referrals_router = APIRouter(prefix="/customer-referrals", tags=["Customer Referrals"])

_VALIDATE_RATE_LIMIT_MAX_REQUESTS = 20
_VALIDATE_RATE_LIMIT_WINDOW_SECONDS = 900  # 15 minutes


def _validate_rate_limit_key(request: Request, prefix: str = "partner_inv_validate") -> str:
    raw_host = request.client.host if request.client and request.client.host else "unknown"
    host_hash = hashlib.sha256(raw_host.encode("utf-8")).hexdigest()[:24]
    return f"ratelimit:{prefix}:{host_hash}"


@invitations_router.post(
    "/validate",
    response_model=PartnerInvitationValidateResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate Partner Invitation Token",
    description="Checks partner invitation token status without revealing arbitrary user or account existence.",
)
async def validate_invitation(
    request: Request,
    payload: PartnerInvitationTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> PartnerInvitationValidateResponse:
    await check_rate_limit(
        key=_validate_rate_limit_key(request, "partner_inv_validate"),
        max_requests=_VALIDATE_RATE_LIMIT_MAX_REQUESTS,
        window_seconds=_VALIDATE_RATE_LIMIT_WINDOW_SECONDS,
    )
    return await validate_partner_invitation_token(db, raw_token=payload.token)


@invitations_router.post(
    "/accept",
    response_model=PartnerInvitationAcceptResponse,
    status_code=status.HTTP_200_OK,
    summary="Accept Partner Invitation",
    description=(
        "Verifies authenticated Firebase identity, email verification, and normalized email match, "
        "claims the single-use invitation, and activates the dedicated AgencyPartner profile."
    ),
)
async def accept_invitation(
    request: Request,
    payload: PartnerInvitationTokenRequest,
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
) -> PartnerInvitationAcceptResponse:
    await check_rate_limit(
        key=_validate_rate_limit_key(request, "partner_inv_accept"),
        max_requests=30,
        window_seconds=900,
    )
    return await accept_partner_invitation(
        db,
        raw_token=payload.token,
        token_data=token_data,
    )


@partner_router.get(
    "/me",
    response_model=PartnerMeResponse,
    summary="Get Active Partner Context",
)
async def get_partner_me(
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
) -> PartnerMeResponse:
    return build_partner_me_response(
        user=partner_ctx.user,
        partner=partner_ctx.partner,
        application=partner_ctx.application,
    )


@partner_router.get(
    "/dashboard",
    response_model=PartnerDashboardResponse,
    summary="Get Partner Workspace Dashboard",
)
async def get_partner_dashboard(
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerDashboardResponse:
    referral_metrics = await get_partner_referral_metrics(db, partner_id=partner_ctx.partner.id)
    return await get_partner_dashboard_data(
        db,
        partner=partner_ctx.partner,
        application=partner_ctx.application,
        referral_metrics=referral_metrics,
    )


@partner_router.get(
    "/profile",
    response_model=PartnerProfileResponse,
    summary="Get Read-Only Partner Profile",
)
async def get_partner_profile(
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
) -> PartnerProfileResponse:
    return build_partner_profile_response(
        partner=partner_ctx.partner,
        application=partner_ctx.application,
    )


@partner_router.post(
    "/referrals",
    response_model=PartnerReferralCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Client Referral",
)
async def create_partner_referral(
    payload: PartnerReferralCreateRequest,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerReferralCreateResponse:
    await check_rate_limit(
        key=f"ratelimit:partner_create_referral:{partner_ctx.partner.id}",
        max_requests=30,
        window_seconds=900,
    )
    return await submit_partner_referral(
        db,
        partner=partner_ctx.partner,
        partner_application=partner_ctx.application,
        actor_user=partner_ctx.user,
        actor_org_id=partner_ctx.organization.id if partner_ctx.organization else None,
        payload=payload,
    )


@partner_router.get(
    "/referrals",
    response_model=PartnerReferralListResponse,
    summary="List Partner Referrals",
)
async def list_partner_referrals(
    search: Optional[str] = Query(None, max_length=120),
    status_filter: Optional[str] = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerReferralListResponse:
    return await list_partner_referrals_scoped(
        db,
        partner_id=partner_ctx.partner.id,
        search=search,
        status_filter=status_filter,
        page=page,
        page_size=page_size,
    )


@partner_router.get(
    "/referrals/{referral_id}",
    response_model=PartnerReferralDetailResponse,
    summary="Get Partner Referral Detail",
)
async def get_partner_referral_detail(
    referral_id: uuid.UUID,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerReferralDetailResponse:
    return await get_partner_referral_detail_scoped(
        db,
        partner_id=partner_ctx.partner.id,
        referral_id=referral_id,
    )


@partner_router.post(
    "/referrals/{referral_id}/resend-confirmation",
    response_model=PartnerReferralActionResponse,
    summary="Resend Customer Referral Confirmation Email",
)
async def resend_referral_confirmation(
    referral_id: uuid.UUID,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerReferralActionResponse:
    return await resend_partner_referral_confirmation(
        db,
        partner=partner_ctx.partner,
        partner_application=partner_ctx.application,
        actor_user=partner_ctx.user,
        actor_org_id=partner_ctx.organization.id if partner_ctx.organization else None,
        referral_id=referral_id,
    )


@partner_router.post(
    "/referrals/{referral_id}/withdraw",
    response_model=PartnerReferralActionResponse,
    summary="Withdraw Pending Partner Referral",
)
async def withdraw_referral(
    referral_id: uuid.UUID,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerReferralActionResponse:
    return await withdraw_partner_referral(
        db,
        partner=partner_ctx.partner,
        actor_user=partner_ctx.user,
        actor_org_id=partner_ctx.organization.id if partner_ctx.organization else None,
        referral_id=referral_id,
    )


@partner_router.get(
    "/commissions/summary",
    response_model=PartnerCommissionSummaryResponse,
    summary="Get Partner Commission Totals & Structure Summary",
)
async def get_partner_commission_summary(
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerCommissionSummaryResponse:
    return await get_partner_commission_summary_async(db, partner=partner_ctx.partner)


@partner_router.get(
    "/commissions",
    response_model=PartnerCommissionListResponse,
    summary="List Partner Commission Ledger Entries",
)
async def list_partner_commissions(
    entry_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    currency: Optional[str] = Query(None, max_length=16),
    search: Optional[str] = Query(None, max_length=120),
    sort: PartnerCommissionSortMode = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerCommissionListResponse:
    return await list_partner_commissions_scoped_async(
        db,
        partner=partner_ctx.partner,
        entry_type=entry_type,
        status_filter=status_filter,
        currency=currency,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@partner_router.get(
    "/commissions/{commission_id}",
    response_model=PartnerCommissionDetailResponse,
    summary="Get Partner Commission Ledger Detail",
)
async def get_partner_commission_detail(
    commission_id: uuid.UUID,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerCommissionDetailResponse:
    return await get_partner_commission_detail_scoped_async(
        db,
        partner=partner_ctx.partner,
        commission_id=commission_id,
    )


@partner_router.get(
    "/payout-profile",
    response_model=PartnerPayoutProfileListResponse,
    summary="List Partner Masked Payout Profiles",
)
async def get_partner_payout_profiles(
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerPayoutProfileListResponse:
    return await list_partner_payout_profiles_async(db, partner=partner_ctx.partner)


@partner_router.post(
    "/payout-profile",
    response_model=PartnerPayoutProfileItem,
    status_code=status.HTTP_201_CREATED,
    summary="Create Encrypted Partner Payout Profile",
)
async def create_partner_payout_profile(
    payload: PartnerPayoutProfileUpsertRequest,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerPayoutProfileItem:
    return await create_partner_payout_profile_async(
        db,
        partner=partner_ctx.partner,
        actor_user=partner_ctx.user,
        actor_org_id=partner_ctx.organization.id if partner_ctx.organization else None,
        payload=payload,
    )


@partner_router.patch(
    "/payout-profile/{profile_id}",
    response_model=PartnerPayoutProfileItem,
    summary="Update Encrypted Partner Payout Profile",
)
async def update_partner_payout_profile(
    profile_id: uuid.UUID,
    payload: PartnerPayoutProfileUpdateRequest,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerPayoutProfileItem:
    return await update_partner_payout_profile_async(
        db,
        partner=partner_ctx.partner,
        actor_user=partner_ctx.user,
        actor_org_id=partner_ctx.organization.id if partner_ctx.organization else None,
        profile_id=profile_id,
        payload=payload,
    )


@partner_router.delete(
    "/payout-profile/{profile_id}",
    status_code=status.HTTP_200_OK,
    summary="Remove Inactive Unused Partner Payout Profile",
)
async def delete_partner_payout_profile(
    profile_id: uuid.UUID,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    return await delete_partner_payout_profile_async(
        db,
        partner=partner_ctx.partner,
        actor_user=partner_ctx.user,
        actor_org_id=partner_ctx.organization.id if partner_ctx.organization else None,
        profile_id=profile_id,
    )


@partner_router.get(
    "/payouts/summary",
    response_model=PartnerPayoutSummaryResponse,
    summary="Get Partner Payout Summary",
)
async def get_partner_payout_summary(
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerPayoutSummaryResponse:
    return await get_partner_payout_summary_async(db, partner=partner_ctx.partner)


@partner_router.get(
    "/payouts",
    response_model=PartnerPayoutListResponse,
    summary="List Partner Payouts",
)
async def list_partner_payouts(
    status_filter: Optional[str] = Query(None, alias="status"),
    currency: Optional[str] = Query(None, max_length=16),
    search: Optional[str] = Query(None, max_length=120),
    sort: PartnerPayoutSortMode = Query("newest"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerPayoutListResponse:
    return await list_partner_payouts_scoped_async(
        db,
        partner=partner_ctx.partner,
        status_filter=status_filter,
        currency=currency,
        search=search,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@partner_router.get(
    "/payouts/{payout_id}",
    response_model=PartnerPayoutDetailResponse,
    summary="Get Partner Payout Detail",
)
async def get_partner_payout_detail(
    payout_id: uuid.UUID,
    partner_ctx: PartnerAuthContext = Depends(require_active_partner),
    db: AsyncSession = Depends(get_db),
) -> PartnerPayoutDetailResponse:
    return await get_partner_payout_detail_scoped_async(
        db,
        partner=partner_ctx.partner,
        payout_id=payout_id,
    )


@customer_referrals_router.post(
    "/validate",
    response_model=CustomerReferralValidateResponse,
    status_code=status.HTTP_200_OK,
    summary="Validate Customer Referral Confirmation Token",
)
async def validate_customer_referral(
    request: Request,
    payload: CustomerReferralTokenRequest,
    db: AsyncSession = Depends(get_db),
) -> CustomerReferralValidateResponse:
    await check_rate_limit(
        key=_validate_rate_limit_key(request, "customer_ref_validate"),
        max_requests=_VALIDATE_RATE_LIMIT_MAX_REQUESTS,
        window_seconds=_VALIDATE_RATE_LIMIT_WINDOW_SECONDS,
    )
    return await validate_customer_referral_token(db, raw_token=payload.token)


@customer_referrals_router.get(
    "/eligible-organizations",
    response_model=CustomerEligibleOrganizationsResponse,
    summary="List Customer Organizations Eligible For Referral Attribution",
)
async def get_customer_eligible_organizations(
    submitted_domain: Optional[str] = Query(None, max_length=255),
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
) -> CustomerEligibleOrganizationsResponse:
    return await list_customer_eligible_organizations(
        db,
        token_data=token_data,
        submitted_website_domain=submitted_domain,
    )


@customer_referrals_router.post(
    "/confirm",
    response_model=CustomerReferralConfirmResponse,
    status_code=status.HTTP_200_OK,
    summary="Confirm Partner Referral & Select Customer Organization",
)
async def confirm_referral_by_customer(
    request: Request,
    payload: CustomerReferralConfirmRequest,
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
) -> CustomerReferralConfirmResponse:
    await check_rate_limit(
        key=_validate_rate_limit_key(request, "customer_ref_confirm"),
        max_requests=30,
        window_seconds=900,
    )
    return await confirm_customer_referral(
        db,
        raw_token=payload.token,
        organization_id=payload.organization_id,
        token_data=token_data,
    )


@customer_referrals_router.post(
    "/decline",
    response_model=CustomerReferralDeclineResponse,
    status_code=status.HTTP_200_OK,
    summary="Decline Partner Referral Introduction",
)
async def decline_referral_by_customer(
    request: Request,
    payload: CustomerReferralDeclineRequest,
    token_data: Optional[Dict[str, Any]] = Depends(get_optional_user_token),
    db: AsyncSession = Depends(get_db),
) -> CustomerReferralDeclineResponse:
    await check_rate_limit(
        key=_validate_rate_limit_key(request, "customer_ref_decline"),
        max_requests=20,
        window_seconds=900,
    )
    return await decline_customer_referral(
        db,
        raw_token=payload.token,
        reason=payload.reason,
        optional_token_data=token_data,
    )
