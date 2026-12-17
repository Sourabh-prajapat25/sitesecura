"""
SiteSecura - Partner Referrals, Customer Confirmation & Verified Attribution Service (Phase 1E)

Responsibilities:
- Partner referral submission (`require_active_partner` enforced by caller)
- Strict URL/domain normalization & SSRF safety without outbound network calls
- Duplicate referral protection & non-enumerating customer confirmation token lifecycle
- Verified customer confirmation (`get_current_user_token` + email verification + org ownership)
- Prior-payment & prior-attribution eligibility evaluation across PaymentTransaction & Subscription
- Transactional admin review & approval creating a unique `AgencyPartnerAttribution`
- Privacy-safe separation: private admin notes and internal rejection reasons never leak
- Post-commit EmailDispatchService notifications for customer & partner updates
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import math
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple
from urllib.parse import quote

from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, asc, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_email_app_base_url, settings
from app.db.session import get_sync_db
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, Subscription
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerReferral,
    AgencyPartnerReferralConfirmation,
    PARTNER_REFERRAL_STATUSES,
)
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Website
from app.repositories.email_ledger import (
    build_email_idempotency_key,
    compute_email_hmac_hash,
    normalize_email,
)
from app.schemas.partner import (
    AdminPartnerAuditEventItem,
    AdminPartnerEmailDeliverySummary,
    AdminPartnerReferralDetailResponse,
    AdminPartnerReferralListItem,
    AdminPartnerReferralListResponse,
    AdminPartnerReferralStatsResponse,
    AdminPartnerReferralStatusUpdateResponse,
    AdminPartnerReviewerSummary,
    AdminReferralAttributionSummary,
    AdminReferralCustomerUserSummary,
    AdminReferralEligibilityChecks,
    AdminReferralOrganizationSummary,
    AdminReferralPartnerSummary,
    CustomerEligibleOrganizationItem,
    CustomerEligibleOrganizationsResponse,
    CustomerReferralConfirmResponse,
    CustomerReferralDeclineResponse,
    CustomerReferralValidateResponse,
    DomainConsistencyStatus,
    PartnerReferralActionResponse,
    PartnerReferralCreateRequest,
    PartnerReferralCreateResponse,
    PartnerReferralDetailResponse,
    PartnerReferralListItem,
    PartnerReferralListResponse,
    PartnerReferralMetrics,
    validate_and_normalize_referral_website,
)
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_or_create_user
from app.services.email_dispatch_service import EmailDispatchService
from app.services.email_providers.base import redact_email_address
from app.services.entitlement_service import get_effective_plan

logger = logging.getLogger(__name__)

ALLOWED_REFERRAL_ADMIN_TRANSITIONS: Dict[str, frozenset[str]] = {
    "customer_confirmed": frozenset({"under_review", "approved", "rejected"}),
    "under_review": frozenset({"approved", "rejected"}),
}
ALLOWED_REFERRAL_SORT_MODES = frozenset({"newest", "oldest", "recently_updated"})
_ACTIVE_DUPLICATE_STATUSES = (
    "awaiting_customer_confirmation",
    "customer_confirmed",
    "under_review",
    "approved",
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def normalize_referral_email(email: str) -> str:
    return (email or "").strip().lower()


def _domain_comparison_variants(domain: str) -> List[str]:
    clean = (domain or "").strip().lower().rstrip(".")
    if not clean:
        return []
    bare = clean[4:] if clean.startswith("www.") and len(clean) > 4 else clean
    return list(dict.fromkeys([clean, bare, f"www.{bare}"]))


def _escape_like_pattern(raw: str) -> str:
    return raw.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


# ---------------------------------------------------------------------------
# Cryptographic Referral Confirmation Tokens (HMAC-SHA256 + Sealed Queue)
# ---------------------------------------------------------------------------

def _referral_token_hmac_key() -> bytes:
    return hashlib.sha256(
        b"sitesecura-partner-referral-v1:" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def hash_referral_confirmation_token(raw_token: str) -> str:
    clean = (raw_token or "").strip()
    return hmac.new(_referral_token_hmac_key(), clean.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_referral_token_pair() -> Tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_referral_confirmation_token(raw_token)


def _referral_seal_key() -> bytes:
    return hashlib.sha256(
        b"sitesecura-partner-referral-seal-v1:" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def seal_referral_confirmation_token(raw_token: str) -> str:
    key = _referral_seal_key()
    nonce = secrets.token_bytes(16)
    plaintext = raw_token.encode("utf-8")
    pad = hashlib.sha256(key + nonce + b":enc").digest()
    while len(pad) < len(plaintext):
        pad += hashlib.sha256(key + nonce + pad[-16:]).digest()
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, pad[: len(plaintext)]))
    tag = hmac.new(key, b"ref-seal-v1:" + nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def unseal_referral_confirmation_token(sealed: str) -> str:
    key = _referral_seal_key()
    raw = base64.urlsafe_b64decode(sealed.encode("ascii"))
    if len(raw) < 49:
        raise ValueError("Malformed sealed referral confirmation token.")
    nonce, tag, ciphertext = raw[:16], raw[16:48], raw[48:]
    expected_tag = hmac.new(key, b"ref-seal-v1:" + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid sealed referral confirmation token signature.")
    pad = hashlib.sha256(key + nonce + b":enc").digest()
    while len(pad) < len(ciphertext):
        pad += hashlib.sha256(key + nonce + pad[-16:]).digest()
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, pad[: len(ciphertext)]))
    return plaintext.decode("utf-8")


def build_customer_confirm_referral_url(raw_token: str) -> str:
    base = get_email_app_base_url()
    return f"{base}/partner/confirm-referral#token={quote(raw_token, safe='')}"


async def _generate_unique_referral_reference(db: AsyncSession, now: datetime) -> str:
    year = now.year
    for _ in range(6):
        candidate = f"REF-{year}-{secrets.token_hex(4).upper()}"
        existing = (
            await db.execute(
                select(AgencyPartnerReferral.id).where(
                    AgencyPartnerReferral.referral_reference == candidate
                )
            )
        ).scalar_one_or_none()
        if existing is None:
            return candidate
    raise HTTPException(
        status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={"error": {"code": "REFERRAL_REFERENCE_FAILED", "message": "Unable to assign referral reference."}},
    )


# ---------------------------------------------------------------------------
# Eligibility & Organization Verification Helpers
# ---------------------------------------------------------------------------

async def _org_has_prior_paid_subscription(db: AsyncSession, organization_id: uuid.UUID) -> bool:
    """
    Returns True if an organization has ANY historical successful paid payment record
    or active/historical paid subscription record, blocking retroactive post-payment attribution.
    """
    paid_tx = (
        await db.execute(
            select(PaymentTransaction.id).where(
                PaymentTransaction.organization_id == organization_id,
                PaymentTransaction.status.in_(("succeeded", "refunded")),
                PaymentTransaction.amount > 0,
            ).limit(1)
        )
    ).scalar_one_or_none()
    if paid_tx is not None:
        return True

    paid_sub = (
        await db.execute(
            select(Subscription.id).where(
                Subscription.organization_id == organization_id,
                or_(
                    Subscription.last_payment_succeeded_at.is_not(None),
                    and_(
                        Subscription.plan.in_(("basic", "pro", "agency")),
                        or_(
                            Subscription.provider_subscription_id.is_not(None),
                            Subscription.stripe_subscription_id.is_not(None),
                            Subscription.razorpay_subscription_id.is_not(None),
                            and_(Subscription.amount_cents.is_not(None), Subscription.amount_cents > 0),
                        ),
                    ),
                ),
            ).limit(1)
        )
    ).scalar_one_or_none()
    return paid_sub is not None


async def _org_has_active_attribution(
    db: AsyncSession,
    organization_id: uuid.UUID,
) -> Optional[AgencyPartnerAttribution]:
    return (
        await db.execute(
            select(AgencyPartnerAttribution).where(
                AgencyPartnerAttribution.organization_id == organization_id,
                AgencyPartnerAttribution.status == "active",
            )
        )
    ).scalar_one_or_none()


async def _evaluate_org_domain_consistency(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    submitted_domain: str,
) -> Tuple[DomainConsistencyStatus, List[str]]:
    websites = (
        await db.execute(
            select(Website.normalized_domain).where(Website.organization_id == organization_id)
        )
    ).scalars().all()
    clean_domains = sorted({(d or "").strip().lower() for d in websites if d and d.strip()})
    if not clean_domains:
        return "no_websites_in_org_admin_review_required", []

    variants = set(_domain_comparison_variants(submitted_domain))
    bare_target = (submitted_domain or "").strip().lower()
    if bare_target.startswith("www.") and len(bare_target) > 4:
        bare_target = bare_target[4:]

    for org_dom in clean_domains:
        org_variants = set(_domain_comparison_variants(org_dom))
        if variants & org_variants:
            return "matched_website_in_org", clean_domains
        org_bare = org_dom[4:] if org_dom.startswith("www.") and len(org_dom) > 4 else org_dom
        if bare_target.endswith(f".{org_bare}") or org_bare.endswith(f".{bare_target}"):
            return "matched_website_in_org", clean_domains

    return "different_domain_in_org_admin_review_required", clean_domains


async def _verify_user_manages_org(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
) -> Tuple[bool, Optional[Organization], Optional[str]]:
    org = (
        await db.execute(select(Organization).where(Organization.id == organization_id))
    ).scalar_one_or_none()
    if org is None:
        return False, None, None

    member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == organization_id,
                OrganizationMember.user_id == user_id,
            )
        )
    ).scalar_one_or_none()

    if org.owner_id == user_id:
        return True, org, (member.role if member else "owner")

    if member is not None and (member.role or "").lower() in ("owner", "admin"):
        return True, org, member.role.lower()

    return False, org, (member.role.lower() if member and member.role else None)


async def evaluate_referral_eligibility_checks(
    db: AsyncSession,
    *,
    referral: AgencyPartnerReferral,
    partner: AgencyPartner,
) -> Tuple[AdminReferralEligibilityChecks, Optional[User], Optional[Organization], Optional[str], List[str], Optional[str]]:
    """
    Authoritatively re-computes all backend eligibility checks for an Admin referral review/approval.
    """
    blocking: List[str] = []
    now = _utc_now()

    partner_active = partner.status == "active"
    if not partner_active:
        blocking.append(f"Partner account is not active (current status: {partner.status}).")

    not_expired_or_withdrawn = referral.status not in ("expired", "withdrawn", "declined", "rejected")
    if referral.status == "awaiting_customer_confirmation" and _ensure_utc(referral.expires_at) <= now:
        not_expired_or_withdrawn = False
    if not not_expired_or_withdrawn:
        blocking.append(f"Referral is in '{referral.status}' state and cannot be approved.")

    customer_confirmation_completed = (
        referral.status in ("customer_confirmed", "under_review", "approved")
        and referral.customer_confirmed_at is not None
        and referral.selected_organization_id is not None
        and referral.customer_user_id is not None
    )
    if not customer_confirmation_completed:
        blocking.append("Customer has not completed confirmation and organization selection.")

    customer_user: Optional[User] = None
    customer_email_verified = False
    if referral.customer_user_id is not None:
        customer_user = (
            await db.execute(select(User).where(User.id == referral.customer_user_id))
        ).scalar_one_or_none()
        if (
            customer_user is not None
            and customer_user.is_active
            and normalize_referral_email(customer_user.email) == normalize_referral_email(referral.customer_email_normalized)
        ):
            # Customer confirmation endpoint cryptographically required Firebase `email_verified=True`
            customer_email_verified = referral.customer_confirmed_at is not None

    if not customer_email_verified:
        blocking.append("Verified customer identity matching the referral email is required.")

    selected_org: Optional[Organization] = None
    member_role: Optional[str] = None
    org_ownership_verified = False
    organization_not_attributed = False
    no_prior_paid_subscription = False
    no_conflicting_referral = True
    domain_consistency: DomainConsistencyStatus = "no_organization_selected"
    website_domains: List[str] = []
    current_plan = "free"

    if referral.selected_organization_id is not None and customer_user is not None:
        org_ownership_verified, selected_org, member_role = await _verify_user_manages_org(
            db,
            user_id=customer_user.id,
            organization_id=referral.selected_organization_id,
        )
        if not org_ownership_verified:
            blocking.append("Customer no longer owns or administers the selected organization.")

        if selected_org is not None:
            current_plan = await get_effective_plan(db, selected_org.id, fallback_role="free")
            existing_attr = await _org_has_active_attribution(db, selected_org.id)
            if existing_attr is None:
                organization_not_attributed = True
            elif existing_attr.referral_id == referral.id and referral.status == "approved":
                organization_not_attributed = True
            else:
                organization_not_attributed = False
                blocking.append("Selected organization is already attributed to a SiteSecura partner.")

            has_paid = await _org_has_prior_paid_subscription(db, selected_org.id)
            no_prior_paid_subscription = not has_paid
            if not no_prior_paid_subscription:
                blocking.append("Selected organization has an existing or prior paid subscription payment.")

            competing_ref = (
                await db.execute(
                    select(AgencyPartnerReferral.id).where(
                        AgencyPartnerReferral.selected_organization_id == selected_org.id,
                        AgencyPartnerReferral.id != referral.id,
                        AgencyPartnerReferral.status == "approved",
                    ).limit(1)
                )
            ).scalar_one_or_none()
            if competing_ref is not None:
                no_conflicting_referral = False
                blocking.append("Another approved referral already exists for this organization.")

            domain_consistency, website_domains = await _evaluate_org_domain_consistency(
                db,
                organization_id=selected_org.id,
                submitted_domain=referral.normalized_website_domain,
            )
    else:
        blocking.append("No eligible customer organization has been verified.")

    all_hard_passed = bool(
        partner_active
        and customer_confirmation_completed
        and customer_email_verified
        and org_ownership_verified
        and organization_not_attributed
        and no_prior_paid_subscription
        and no_conflicting_referral
        and not_expired_or_withdrawn
    )

    checks = AdminReferralEligibilityChecks(
        partner_active=partner_active,
        customer_confirmation_completed=customer_confirmation_completed,
        customer_email_verified=customer_email_verified,
        organization_ownership_verified=org_ownership_verified,
        organization_not_attributed=organization_not_attributed,
        no_prior_paid_subscription=no_prior_paid_subscription,
        no_conflicting_referral=no_conflicting_referral,
        not_expired_or_withdrawn=not_expired_or_withdrawn,
        domain_consistency_status=domain_consistency,
        all_hard_checks_passed=all_hard_passed,
        blocking_reasons=blocking,
    )
    return checks, customer_user, selected_org, member_role, website_domains, current_plan


# ---------------------------------------------------------------------------
# Post-Commit Email Dispatch Helpers (Non-Blocking)
# ---------------------------------------------------------------------------

def _dispatch_customer_confirmation_email_safe(
    *,
    confirmation: AgencyPartnerReferralConfirmation,
    referral_reference: str,
    partner_business_name: str,
    customer_business_name: str,
    customer_contact_name: Optional[str] = None,
    submitted_website_domain: str,
    raw_token: str,
) -> Literal["queued", "deferred"]:
    sync_db = None
    enqueued = False
    expires_label = _ensure_utc(confirmation.expires_at).strftime("%Y-%m-%d %H:%M UTC")
    clean_contact = (customer_contact_name or "").replace("\r", " ").replace("\n", " ").strip()
    greeting = f"Hello {clean_contact}," if clean_contact else "Hello,"
    try:
        sync_db = get_sync_db()
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=confirmation.invited_email_normalized,
            subject=f"Confirm Your SiteSecura Introduction from {partner_business_name}",
            text_content=(
                f"{greeting}\n\n"
                f"{partner_business_name} has introduced {customer_business_name} ({submitted_website_domain}) "
                f"to SiteSecura under our Agency Partner Program (Reference: {referral_reference}).\n\n"
                f"Confirmation link valid until {expires_label}."
            ),
            category="support",
            scope="partner_referral_customer_confirmation",
            event_key=f"partner_ref_conf:{confirmation.id}:v{int(confirmation.resend_count or 0)}",
            template_id="partner_referral_customer_confirmation",
            template_context={
                "partner_business_name": partner_business_name,
                "customer_business_name": customer_business_name,
                "customer_contact_name": clean_contact,
                "submitted_website_domain": submitted_website_domain,
                "referral_reference": referral_reference,
                "expires_at": expires_label,
                "confirmation_id": str(confirmation.id),
                "sealed_referral_token": seal_referral_confirmation_token(raw_token),
            },
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
    except Exception as exc:
        logger.warning(
            "email_metric=referral_customer_confirm_dispatch_failed referral_ref=%s recipient=%s error_type=%s",
            referral_reference,
            redact_email_address(confirmation.invited_email_normalized),
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()

    return "queued" if enqueued else "deferred"


def _dispatch_customer_confirmed_ack_safe(
    *,
    referral_reference: str,
    customer_email: str,
    customer_business_name: str,
    partner_business_name: str,
    user_id: uuid.UUID,
    organization_id: uuid.UUID,
) -> Literal["queued", "deferred"]:
    sync_db = None
    enqueued = False
    try:
        sync_db = get_sync_db()
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=customer_email,
            subject="Your SiteSecura Referral Has Been Confirmed",
            text_content=(
                f"Thank you for confirming your introduction from {partner_business_name} "
                f"for {customer_business_name} (Reference: {referral_reference}).\n\n"
                "Our team will review this referral before any partner attribution is finalized."
            ),
            category="support",
            scope="partner_referral_customer_confirmed",
            event_key=f"partner_ref:{referral_reference}:customer_confirmed",
            template_id="partner_referral_customer_confirmed",
            template_context={
                "referral_reference": referral_reference,
                "customer_business_name": customer_business_name,
                "partner_business_name": partner_business_name,
            },
            user_id=user_id,
            organization_id=organization_id,
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
    except Exception as exc:
        logger.warning(
            "email_metric=referral_customer_confirmed_ack_failed ref=%s error_type=%s",
            referral_reference,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()
    return "queued" if enqueued else "deferred"


def _dispatch_attribution_approved_customer_email_safe(
    *,
    referral_reference: str,
    customer_email: str,
    customer_business_name: str,
    partner_business_name: str,
    organization_name: str,
) -> Literal["queued", "deferred"]:
    sync_db = None
    enqueued = False
    try:
        sync_db = get_sync_db()
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=customer_email,
            subject="Your SiteSecura Partner Introduction Is Confirmed",
            text_content=(
                f"Your organization ({organization_name}) is now associated with "
                f"{partner_business_name} under SiteSecura referral {referral_reference}."
            ),
            category="support",
            scope="partner_referral_attribution_approved",
            event_key=f"partner_ref:{referral_reference}:attribution_approved",
            template_id="partner_referral_attribution_approved",
            template_context={
                "referral_reference": referral_reference,
                "customer_business_name": customer_business_name,
                "partner_business_name": partner_business_name,
                "organization_name": organization_name,
            },
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
    except Exception as exc:
        logger.warning(
            "email_metric=referral_attribution_approved_dispatch_failed ref=%s error_type=%s",
            referral_reference,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()
    return "queued" if enqueued else "deferred"


def _dispatch_customer_outcome_email_safe(
    *,
    referral_reference: str,
    customer_email: str,
    customer_business_name: str,
    outcome: Literal["declined", "rejected"],
) -> Literal["queued", "deferred"]:
    sync_db = None
    enqueued = False
    try:
        sync_db = get_sync_db()
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=customer_email,
            subject="Update on Your SiteSecura Partner Referral",
            text_content=(
                f"This confirms your SiteSecura referral ({referral_reference}) for "
                f"{customer_business_name} is marked as {outcome}."
            ),
            category="support",
            scope="partner_referral_outcome_update",
            event_key=f"partner_ref:{referral_reference}:customer_{outcome}",
            template_id="partner_referral_outcome_update",
            template_context={
                "referral_reference": referral_reference,
                "customer_business_name": customer_business_name,
                "outcome": outcome,
            },
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
    except Exception as exc:
        logger.warning(
            "email_metric=referral_customer_outcome_failed ref=%s error_type=%s",
            referral_reference,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()
    return "queued" if enqueued else "deferred"


def _dispatch_partner_referral_status_email_safe(
    *,
    referral_reference: str,
    partner_email: str,
    partner_name: str,
    customer_business_name: str,
    new_status: Literal["customer_confirmed", "approved", "rejected", "declined"],
    safe_reason: Optional[str] = None,
) -> Literal["queued", "deferred"]:
    """Notifies partner of referral lifecycle changes without exposing private admin notes or internal customer data."""
    sync_db = None
    enqueued = False
    try:
        sync_db = get_sync_db()
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=partner_email,
            subject=f"SiteSecura Referral Status Update — {referral_reference}",
            text_content=(
                f"Hello {partner_name},\n\n"
                f"Your SiteSecura referral ({referral_reference}) for {customer_business_name} "
                f"is now '{new_status.replace('_', ' ')}'."
            ),
            category="support",
            scope="partner_referral_partner_status",
            event_key=f"partner_ref:{referral_reference}:partner_{new_status}",
            template_id="partner_referral_partner_status",
            template_context={
                "partner_name": partner_name,
                "referral_reference": referral_reference,
                "customer_business_name": customer_business_name,
                "new_status": new_status,
                "safe_reason": safe_reason or "",
            },
            commit=True,
        )
        enqueued = bool(res and res.enqueued)
        if res and res.delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            if maybe_execute_local_delivery_without_worker(sync_db, res.delivery_id):
                enqueued = True
    except Exception as exc:
        logger.warning(
            "email_metric=referral_partner_status_failed ref=%s error_type=%s",
            referral_reference,
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()
    return "queued" if enqueued else "deferred"


# ---------------------------------------------------------------------------
# Partner-Scoped Referral Operations (`require_active_partner` enforced)
# ---------------------------------------------------------------------------

async def get_partner_referral_metrics(
    db: AsyncSession,
    *,
    partner_id: uuid.UUID,
) -> PartnerReferralMetrics:
    rows = (
        await db.execute(
            select(AgencyPartnerReferral.status, func.count(AgencyPartnerReferral.id))
            .where(AgencyPartnerReferral.partner_id == partner_id)
            .group_by(AgencyPartnerReferral.status)
        )
    ).all()
    counts: Dict[str, int] = {st: 0 for st in PARTNER_REFERRAL_STATUSES}
    for st_val, cnt in rows:
        if st_val in counts:
            counts[st_val] = int(cnt or 0)

    total = sum(counts.values())
    return PartnerReferralMetrics(
        total=total,
        awaiting_customer_confirmation=counts["awaiting_customer_confirmation"],
        customer_confirmed=counts["customer_confirmed"],
        under_review=counts["under_review"],
        approved=counts["approved"],
        rejected=counts["rejected"],
        declined=counts["declined"],
        expired=counts["expired"],
        withdrawn=counts["withdrawn"],
        rejected_or_declined=counts["rejected"] + counts["declined"],
    )


def _to_partner_detail_response(
    referral: AgencyPartnerReferral,
    *,
    latest_conf: Optional[AgencyPartnerReferralConfirmation],
    attribution: Optional[AgencyPartnerAttribution],
) -> PartnerReferralDetailResponse:
    now = _utc_now()
    not_expired = _ensure_utc(referral.expires_at) > now
    return PartnerReferralDetailResponse(
        id=referral.id,
        referral_reference=referral.referral_reference,
        customer_business_name=referral.customer_business_name,
        customer_contact_name=referral.customer_contact_name,
        customer_email_masked=redact_email_address(referral.customer_email_normalized),
        submitted_website_url=referral.submitted_website_url,
        normalized_website_domain=referral.normalized_website_domain,
        business_type=referral.business_type,
        estimated_website_count=referral.estimated_website_count,
        relationship_description=referral.relationship_description,
        status=referral.status,  # type: ignore[arg-type]
        created_at=referral.created_at,
        updated_at=referral.updated_at,
        expires_at=referral.expires_at,
        customer_confirmed_at=referral.customer_confirmed_at,
        customer_declined_at=referral.customer_declined_at,
        admin_reviewed_at=referral.admin_reviewed_at,
        customer_visible_rejection_reason=referral.customer_visible_rejection_reason,
        attribution_status=attribution.status if attribution else None,  # type: ignore[arg-type]
        attributed_at=attribution.attributed_at if attribution else None,
        can_resend_confirmation=bool(
            referral.status == "awaiting_customer_confirmation" and not_expired
        ),
        can_withdraw=referral.status in ("awaiting_customer_confirmation", "customer_confirmed", "under_review"),
        confirmation_last_sent_at=latest_conf.last_sent_at if latest_conf else None,
        confirmation_resend_count=int(latest_conf.resend_count or 0) if latest_conf else 0,
    )


async def submit_partner_referral(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    partner_application: AgencyPartnerApplication,
    actor_user: User,
    actor_org_id: Optional[uuid.UUID],
    payload: PartnerReferralCreateRequest,
) -> PartnerReferralCreateResponse:
    if partner.status != "active":
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "PARTNER_NOT_ACTIVE", "message": "Active partner status is required."}},
        )

    normalized_url, normalized_domain = validate_and_normalize_referral_website(payload.website_url)
    norm_email = normalize_referral_email(payload.customer_email)
    domain_variants = _domain_comparison_variants(normalized_domain)
    now = _utc_now()

    # Check if customer email belongs to a pre-existing user whose personal/owned paid orgs are already ineligible
    existing_user = (
        await db.execute(select(User).where(func.lower(User.email) == norm_email))
    ).scalar_one_or_none()
    if existing_user is not None:
        owned_org_ids = (
            await db.execute(
                select(Organization.id)
                .outerjoin(OrganizationMember, OrganizationMember.organization_id == Organization.id)
                .where(
                    or_(
                        Organization.owner_id == existing_user.id,
                        and_(
                            OrganizationMember.user_id == existing_user.id,
                            OrganizationMember.role.in_(("owner", "admin")),
                        ),
                    )
                )
            )
        ).scalars().all()
        unique_org_ids = list({oid for oid in owned_org_ids})
        if unique_org_ids:
            all_ineligible_reason: Optional[str] = None
            has_any_eligible_org = False
            for oid in unique_org_ids:
                if await _org_has_active_attribution(db, oid) is not None:
                    all_ineligible_reason = "This customer's organization is already attributed to a partner."
                    continue
                if await _org_has_prior_paid_subscription(db, oid):
                    all_ineligible_reason = (
                        all_ineligible_reason
                        or "This customer already has an existing or prior paid SiteSecura subscription."
                    )
                    continue
                has_any_eligible_org = True
                break
            if not has_any_eligible_org and all_ineligible_reason:
                raise HTTPException(
                    status_code=http_status.HTTP_409_CONFLICT,
                    detail={"error": {"code": "CUSTOMER_NOT_ELIGIBLE", "message": all_ineligible_reason}},
                )

    # Duplicate checks:
    # 1. Any partner has an approved attribution or confirmed/under-review claim for this domain or email
    global_conflict = (
        await db.execute(
            select(AgencyPartnerReferral.id).where(
                AgencyPartnerReferral.status.in_(("customer_confirmed", "under_review", "approved")),
                or_(
                    AgencyPartnerReferral.normalized_website_domain.in_(domain_variants),
                    AgencyPartnerReferral.customer_email_normalized == norm_email,
                ),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if global_conflict is not None:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "DUPLICATE_REFERRAL",
                    "message": "An active or approved referral already exists for this customer or domain.",
                }
            },
        )

    # 2. Same partner already has an awaiting referral for same domain or email
    partner_dup = (
        await db.execute(
            select(AgencyPartnerReferral).where(
                AgencyPartnerReferral.partner_id == partner.id,
                AgencyPartnerReferral.status.in_(_ACTIVE_DUPLICATE_STATUSES),
                or_(
                    AgencyPartnerReferral.normalized_website_domain.in_(domain_variants),
                    AgencyPartnerReferral.customer_email_normalized == norm_email,
                ),
            )
        )
    ).scalars().all()
    for dup_row in partner_dup:
        if dup_row.status == "awaiting_customer_confirmation" and _ensure_utc(dup_row.expires_at) <= now:
            dup_row.status = "expired"
            dup_row.updated_at = now
            await db.execute(
                update(AgencyPartnerReferralConfirmation)
                .where(
                    AgencyPartnerReferralConfirmation.referral_id == dup_row.id,
                    AgencyPartnerReferralConfirmation.status == "pending",
                )
                .values(status="expired", updated_at=now)
            )
        else:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "DUPLICATE_REFERRAL",
                        "message": "You have already submitted an active referral for this customer email or website domain.",
                    }
                },
            )

    # Prevent same partner self-referring their own business email
    if norm_email == normalize_referral_email(actor_user.email):
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "SELF_REFERRAL_NOT_ALLOWED",
                    "message": "You cannot submit your own partner account email as a client referral.",
                }
            },
        )

    referral_ref = await _generate_unique_referral_reference(db, now)
    expires_at = now + timedelta(hours=int(settings.PARTNER_REFERRAL_EXPIRY_HOURS))

    referral = AgencyPartnerReferral(
        referral_reference=referral_ref,
        partner_id=partner.id,
        customer_business_name=payload.customer_business_name,
        customer_contact_name=payload.customer_contact_name,
        customer_email_normalized=norm_email,
        submitted_website_url=normalized_url,
        normalized_website_domain=normalized_domain,
        business_type=payload.business_type,
        estimated_website_count=payload.estimated_website_count,
        relationship_description=payload.relationship_description,
        additional_context=payload.additional_context,
        partner_consent_confirmed=True,
        status="awaiting_customer_confirmation",
        expires_at=expires_at,
    )
    db.add(referral)
    await db.flush()

    raw_token, token_hash = generate_referral_token_pair()
    confirmation = AgencyPartnerReferralConfirmation(
        referral_id=referral.id,
        token_hash=token_hash,
        invited_email_normalized=norm_email,
        status="pending",
        expires_at=expires_at,
        resend_count=0,
        last_sent_at=now,
    )
    db.add(confirmation)
    await db.flush()

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_SUBMITTED",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=actor_org_id,
        user_id=actor_user.id,
        entity_id=referral_ref,
        metadata={
            "referral_reference": referral_ref,
            "partner_id": str(partner.id),
            "partner_reference": partner.partner_reference,
            "normalized_website_domain": normalized_domain,
            "previous_status": None,
            "new_status": "awaiting_customer_confirmation",
        },
    )

    partner_biz_name = partner_application.business_name
    referral_id_val = referral.id
    await db.commit()
    await db.refresh(confirmation)

    email_status = _dispatch_customer_confirmation_email_safe(
        confirmation=confirmation,
        referral_reference=referral_ref,
        partner_business_name=partner_biz_name,
        customer_business_name=payload.customer_business_name,
        customer_contact_name=payload.customer_contact_name,
        submitted_website_domain=normalized_domain,
        raw_token=raw_token,
    )

    return PartnerReferralCreateResponse(
        id=referral_id_val,
        referral_reference=referral_ref,
        status="awaiting_customer_confirmation",
        normalized_website_domain=normalized_domain,
        expires_at=expires_at,
        confirmation_email_status=email_status,
        message="Referral submitted. Your customer will receive an email to confirm this introduction.",
    )


async def list_partner_referrals_scoped(
    db: AsyncSession,
    *,
    partner_id: uuid.UUID,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> PartnerReferralListResponse:
    filters = [AgencyPartnerReferral.partner_id == partner_id]

    if status_filter and status_filter.strip() and status_filter.strip().lower() != "all":
        clean_st = status_filter.strip().lower()
        if clean_st not in PARTNER_REFERRAL_STATUSES:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_STATUS_FILTER", "message": "Invalid referral status filter."}},
            )
        filters.append(AgencyPartnerReferral.status == clean_st)

    if search and search.strip():
        q = f"%{_escape_like_pattern(search.strip())}%"
        filters.append(
            or_(
                AgencyPartnerReferral.referral_reference.ilike(q, escape="\\"),
                AgencyPartnerReferral.customer_business_name.ilike(q, escape="\\"),
                AgencyPartnerReferral.normalized_website_domain.ilike(q, escape="\\"),
                AgencyPartnerReferral.customer_contact_name.ilike(q, escape="\\"),
            )
        )

    total = int(
        (await db.execute(select(func.count(AgencyPartnerReferral.id)).where(and_(*filters)))).scalar() or 0
    )
    rows = (
        await db.execute(
            select(AgencyPartnerReferral)
            .where(and_(*filters))
            .order_by(desc(AgencyPartnerReferral.created_at), desc(AgencyPartnerReferral.id))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()

    items = [
        PartnerReferralListItem(
            id=r.id,
            referral_reference=r.referral_reference,
            customer_business_name=r.customer_business_name,
            customer_contact_name=r.customer_contact_name,
            normalized_website_domain=r.normalized_website_domain,
            status=r.status,  # type: ignore[arg-type]
            created_at=r.created_at,
            updated_at=r.updated_at,
            expires_at=r.expires_at,
            customer_confirmed_at=r.customer_confirmed_at,
        )
        for r in rows
    ]
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    metrics = await get_partner_referral_metrics(db, partner_id=partner_id)
    return PartnerReferralListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        metrics=metrics,
    )


async def get_partner_referral_detail_scoped(
    db: AsyncSession,
    *,
    partner_id: uuid.UUID,
    referral_id: uuid.UUID,
) -> PartnerReferralDetailResponse:
    referral = (
        await db.execute(
            select(AgencyPartnerReferral).where(
                AgencyPartnerReferral.id == referral_id,
                AgencyPartnerReferral.partner_id == partner_id,
            )
        )
    ).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Referral not found."}},
        )

    latest_conf = (
        await db.execute(
            select(AgencyPartnerReferralConfirmation)
            .where(AgencyPartnerReferralConfirmation.referral_id == referral.id)
            .order_by(desc(AgencyPartnerReferralConfirmation.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    attr = (
        await db.execute(
            select(AgencyPartnerAttribution).where(AgencyPartnerAttribution.referral_id == referral.id)
        )
    ).scalar_one_or_none()

    return _to_partner_detail_response(referral, latest_conf=latest_conf, attribution=attr)


async def resend_partner_referral_confirmation(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    partner_application: AgencyPartnerApplication,
    actor_user: User,
    actor_org_id: Optional[uuid.UUID],
    referral_id: uuid.UUID,
) -> PartnerReferralActionResponse:
    stmt = select(AgencyPartnerReferral).where(
        AgencyPartnerReferral.id == referral_id,
        AgencyPartnerReferral.partner_id == partner.id,
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    referral = (await db.execute(stmt)).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Referral not found."}},
        )

    if referral.status != "awaiting_customer_confirmation":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "REFERRAL_NOT_AWAITING_CONFIRMATION",
                    "message": f"Confirmation cannot be resent while referral status is '{referral.status}'.",
                }
            },
        )

    now = _utc_now()
    if _ensure_utc(referral.expires_at) <= now:
        referral.status = "expired"
        referral.updated_at = now
        await db.execute(
            update(AgencyPartnerReferralConfirmation)
            .where(
                AgencyPartnerReferralConfirmation.referral_id == referral.id,
                AgencyPartnerReferralConfirmation.status == "pending",
            )
            .values(status="expired", updated_at=now)
        )
        await db.commit()
        raise HTTPException(
            status_code=http_status.HTTP_410_GONE,
            detail={"error": {"code": "REFERRAL_EXPIRED", "message": "This referral has expired."}},
        )

    existing_confs = (
        await db.execute(
            select(AgencyPartnerReferralConfirmation)
            .where(
                AgencyPartnerReferralConfirmation.referral_id == referral.id,
                AgencyPartnerReferralConfirmation.status == "pending",
            )
            .order_by(desc(AgencyPartnerReferralConfirmation.created_at))
        )
    ).scalars().all()

    prev_resend_count = 0
    cooldown = int(settings.PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS)
    for conf in existing_confs:
        prev_resend_count = max(prev_resend_count, int(conf.resend_count or 0))
        if conf.last_sent_at is not None:
            elapsed = (now - _ensure_utc(conf.last_sent_at)).total_seconds()
            if elapsed < cooldown:
                retry_after = max(1, int(cooldown - elapsed))
                raise HTTPException(
                    status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
                    detail={
                        "error": {
                            "code": "RESEND_COOLDOWN_ACTIVE",
                            "message": f"Confirmation email was recently sent. Wait {retry_after} seconds before resending.",
                        }
                    },
                )

    # Invalidate every prior pending confirmation before creating a new valid token
    await db.execute(
        update(AgencyPartnerReferralConfirmation)
        .where(
            AgencyPartnerReferralConfirmation.referral_id == referral.id,
            AgencyPartnerReferralConfirmation.status == "pending",
        )
        .values(status="revoked", revoked_at=now, updated_at=now)
    )

    raw_token, new_hash = generate_referral_token_pair()
    new_expires = now + timedelta(hours=int(settings.PARTNER_REFERRAL_EXPIRY_HOURS))
    referral.expires_at = new_expires
    referral.updated_at = now

    new_conf = AgencyPartnerReferralConfirmation(
        referral_id=referral.id,
        token_hash=new_hash,
        invited_email_normalized=referral.customer_email_normalized,
        status="pending",
        expires_at=new_expires,
        resend_count=prev_resend_count + 1,
        last_sent_at=now,
    )
    db.add(new_conf)
    await db.flush()

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_CONFIRMATION_RESENT",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=actor_org_id,
        user_id=actor_user.id,
        entity_id=referral.referral_reference,
        metadata={
            "referral_reference": referral.referral_reference,
            "partner_id": str(partner.id),
            "resend_count": new_conf.resend_count,
            "expires_at": new_expires.isoformat(),
        },
    )

    ref_ref = referral.referral_reference
    cust_biz = referral.customer_business_name
    cust_contact = referral.customer_contact_name
    domain = referral.normalized_website_domain
    partner_biz = partner_application.business_name
    ref_id_val = referral.id

    await db.commit()
    await db.refresh(new_conf)

    email_status = _dispatch_customer_confirmation_email_safe(
        confirmation=new_conf,
        referral_reference=ref_ref,
        partner_business_name=partner_biz,
        customer_business_name=cust_biz,
        customer_contact_name=cust_contact,
        submitted_website_domain=domain,
        raw_token=raw_token,
    )
    detail = await get_partner_referral_detail_scoped(db, partner_id=partner.id, referral_id=ref_id_val)
    return PartnerReferralActionResponse(
        referral=detail,
        email_status=email_status,
        message="A fresh customer confirmation email has been queued and the previous link invalidated.",
    )


async def withdraw_partner_referral(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    actor_user: User,
    actor_org_id: Optional[uuid.UUID],
    referral_id: uuid.UUID,
) -> PartnerReferralActionResponse:
    stmt = select(AgencyPartnerReferral).where(
        AgencyPartnerReferral.id == referral_id,
        AgencyPartnerReferral.partner_id == partner.id,
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    referral = (await db.execute(stmt)).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Referral not found."}},
        )

    if referral.status not in ("awaiting_customer_confirmation", "customer_confirmed", "under_review"):
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "REFERRAL_CANNOT_WITHDRAW",
                    "message": f"Referrals in '{referral.status}' status cannot be withdrawn.",
                }
            },
        )

    now = _utc_now()
    prev_status = referral.status
    referral.status = "withdrawn"
    referral.updated_at = now

    await db.execute(
        update(AgencyPartnerReferralConfirmation)
        .where(
            AgencyPartnerReferralConfirmation.referral_id == referral.id,
            AgencyPartnerReferralConfirmation.status == "pending",
        )
        .values(status="revoked", revoked_at=now, updated_at=now)
    )

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_WITHDRAWN",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=actor_org_id,
        user_id=actor_user.id,
        entity_id=referral.referral_reference,
        metadata={
            "referral_reference": referral.referral_reference,
            "partner_id": str(partner.id),
            "previous_status": prev_status,
            "new_status": "withdrawn",
        },
    )

    ref_id_val = referral.id
    await db.commit()

    detail = await get_partner_referral_detail_scoped(db, partner_id=partner.id, referral_id=ref_id_val)
    return PartnerReferralActionResponse(
        referral=detail,
        email_status="skipped",
        message="Referral has been withdrawn.",
    )


# ---------------------------------------------------------------------------
# Customer Confirmation & Organization Eligibility Flow
# ---------------------------------------------------------------------------

async def validate_customer_referral_token(
    db: AsyncSession,
    *,
    raw_token: str,
) -> CustomerReferralValidateResponse:
    computed_hash = hash_referral_confirmation_token(raw_token)
    conf = (
        await db.execute(
            select(AgencyPartnerReferralConfirmation).where(
                AgencyPartnerReferralConfirmation.token_hash == computed_hash
            )
        )
    ).scalar_one_or_none()

    if not conf or not hmac.compare_digest(conf.token_hash, computed_hash):
        return CustomerReferralValidateResponse(
            valid=False,
            status="invalid",
            message="This referral confirmation link is invalid or unrecognized.",
        )

    referral = (
        await db.execute(
            select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == conf.referral_id)
        )
    ).scalar_one_or_none()
    if referral is None:
        return CustomerReferralValidateResponse(
            valid=False,
            status="unavailable",
            message="This referral is no longer available.",
        )

    if conf.status == "revoked" or referral.status == "withdrawn":
        return CustomerReferralValidateResponse(
            valid=False,
            status="revoked",
            message="This referral link is no longer active.",
        )
    if conf.status == "confirmed" or referral.status in ("customer_confirmed", "under_review", "approved"):
        return CustomerReferralValidateResponse(
            valid=False,
            status="confirmed",
            message="This referral introduction has already been confirmed.",
        )
    if conf.status == "declined" or referral.status == "declined":
        return CustomerReferralValidateResponse(
            valid=False,
            status="declined",
            message="This referral introduction was declined.",
        )

    now = _utc_now()
    if (
        conf.status == "expired"
        or referral.status == "expired"
        or _ensure_utc(conf.expires_at) <= now
        or _ensure_utc(referral.expires_at) <= now
    ):
        if conf.status == "pending":
            conf.status = "expired"
            conf.updated_at = now
        if referral.status == "awaiting_customer_confirmation":
            referral.status = "expired"
            referral.updated_at = now
        await db.commit()
        return CustomerReferralValidateResponse(
            valid=False,
            status="expired",
            message="This referral confirmation link has expired.",
        )

    if referral.status != "awaiting_customer_confirmation":
        return CustomerReferralValidateResponse(
            valid=False,
            status="unavailable",
            message="This referral is no longer open for confirmation.",
        )

    partner = (
        await db.execute(select(AgencyPartner).where(AgencyPartner.id == referral.partner_id))
    ).scalar_one_or_none()
    if partner is None or partner.status != "active":
        return CustomerReferralValidateResponse(
            valid=False,
            status="unavailable",
            message="This partner referral is currently unavailable.",
        )
    partner_app = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
        )
    ).scalar_one_or_none()

    return CustomerReferralValidateResponse(
        valid=True,
        status="pending",
        message="Referral introduction verified and ready for customer confirmation.",
        referral_reference=referral.referral_reference,
        partner_business_name=partner_app.business_name if partner_app else "SiteSecura Partner",
        customer_business_name=referral.customer_business_name,
        submitted_website_domain=referral.normalized_website_domain,
        invited_email=conf.invited_email_normalized,
        expires_at=_ensure_utc(conf.expires_at),
    )


async def list_customer_eligible_organizations(
    db: AsyncSession,
    *,
    token_data: Dict[str, Any],
    submitted_website_domain: Optional[str] = None,
) -> CustomerEligibleOrganizationsResponse:
    if not token_data or not token_data.get("uid"):
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "AUTHENTICATION_REQUIRED", "message": "Authentication is required."}},
        )
    if not token_data.get("email_verified", False):
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "EMAIL_VERIFICATION_REQUIRED", "message": "Verified email is required."}},
        )

    user, default_org = await get_or_create_user(db, token_data)
    orgs_rows = (
        await db.execute(
            select(Organization, OrganizationMember.role)
            .outerjoin(
                OrganizationMember,
                and_(
                    OrganizationMember.organization_id == Organization.id,
                    OrganizationMember.user_id == user.id,
                ),
            )
            .where(
                or_(
                    Organization.owner_id == user.id,
                    and_(
                        OrganizationMember.user_id == user.id,
                        OrganizationMember.role.in_(("owner", "admin")),
                    ),
                )
            )
            .order_by(Organization.created_at.asc())
        )
    ).all()

    seen_ids = set()
    items: List[CustomerEligibleOrganizationItem] = []
    for org, m_role in orgs_rows:
        if org.id in seen_ids:
            continue
        seen_ids.add(org.id)
        role_label = "owner" if org.owner_id == user.id else (m_role or "admin")
        plan = await get_effective_plan(db, org.id, fallback_role="free")
        existing_attr = await _org_has_active_attribution(db, org.id)
        has_paid = await _org_has_prior_paid_subscription(db, org.id)

        eligible = True
        reason: Optional[str] = None
        if existing_attr is not None:
            eligible = False
            reason = "Already attributed to a SiteSecura partner."
        elif has_paid:
            eligible = False
            reason = "Existing or prior paid subscription payment detected."

        if submitted_website_domain:
            dom_status, web_domains = await _evaluate_org_domain_consistency(
                db,
                organization_id=org.id,
                submitted_domain=submitted_website_domain,
            )
        else:
            web_domains = sorted(
                {
                    (d or "").strip().lower()
                    for d in (
                        await db.execute(
                            select(Website.normalized_domain).where(Website.organization_id == org.id)
                        )
                    ).scalars().all()
                    if d
                }
            )
            dom_status = "no_websites_in_org_admin_review_required" if not web_domains else "matched_website_in_org"

        items.append(
            CustomerEligibleOrganizationItem(
                organization_id=org.id,
                organization_name=org.name,
                organization_type=org.type,
                member_role=role_label,
                current_plan=plan,
                eligible=eligible,
                ineligible_reason=reason,
                website_domains=web_domains,
                domain_match_status=dom_status,
            )
        )

    return CustomerEligibleOrganizationsResponse(organizations=items)


async def confirm_customer_referral(
    db: AsyncSession,
    *,
    raw_token: str,
    organization_id: uuid.UUID,
    token_data: Dict[str, Any],
) -> CustomerReferralConfirmResponse:
    if not token_data or not token_data.get("uid"):
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "AUTHENTICATION_REQUIRED", "message": "Authentication is required to confirm a referral."}},
        )
    if not token_data.get("email_verified", False):
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "EMAIL_VERIFICATION_REQUIRED",
                    "message": "Please verify your email address before confirming this referral.",
                }
            },
        )

    computed_hash = hash_referral_confirmation_token(raw_token)
    conf_lookup = (
        await db.execute(
            select(
                AgencyPartnerReferralConfirmation.id,
                AgencyPartnerReferralConfirmation.referral_id,
            ).where(AgencyPartnerReferralConfirmation.token_hash == computed_hash)
        )
    ).first()
    if conf_lookup is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INVALID_REFERRAL_TOKEN", "message": "Referral confirmation token is invalid or unrecognized."}},
        )

    # Acquire lock on Referral BEFORE Confirmation (consistent order with resend/withdraw to avoid deadlocks)
    ref_stmt = select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == conf_lookup.referral_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        ref_stmt = ref_stmt.with_for_update()
    referral = (await db.execute(ref_stmt)).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Referral not found."}},
        )

    conf_stmt = select(AgencyPartnerReferralConfirmation).where(
        AgencyPartnerReferralConfirmation.id == conf_lookup.id
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        conf_stmt = conf_stmt.with_for_update()

    conf = (await db.execute(conf_stmt)).scalar_one_or_none()
    if not conf or not hmac.compare_digest(conf.token_hash, computed_hash):
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INVALID_REFERRAL_TOKEN", "message": "Referral confirmation token is invalid or unrecognized."}},
        )

    if conf.status == "revoked":
        raise HTTPException(
            status_code=http_status.HTTP_410_GONE,
            detail={"error": {"code": "REFERRAL_TOKEN_REVOKED", "message": "This referral link has been revoked."}},
        )
    if conf.status == "confirmed":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_ALREADY_CONFIRMED", "message": "This referral has already been confirmed."}},
        )
    if conf.status == "declined":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_ALREADY_DECLINED", "message": "This referral was already declined."}},
        )

    now = _utc_now()
    if (
        conf.status == "expired"
        or referral.status == "expired"
        or _ensure_utc(conf.expires_at) <= now
        or _ensure_utc(referral.expires_at) <= now
    ):
        conf.status = "expired"
        conf.updated_at = now
        if referral.status == "awaiting_customer_confirmation":
            referral.status = "expired"
            referral.updated_at = now
        await db.commit()
        raise HTTPException(
            status_code=http_status.HTTP_410_GONE,
            detail={"error": {"code": "REFERRAL_EXPIRED", "message": "This referral confirmation link has expired."}},
        )

    if referral.status != "awaiting_customer_confirmation":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_NOT_CONFIRMABLE", "message": f"Referral cannot be confirmed in '{referral.status}' status."}},
        )

    token_email_norm = normalize_referral_email(token_data.get("email") or "")
    invited_email = normalize_referral_email(conf.invited_email_normalized)
    if not token_email_norm or token_email_norm != invited_email:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "REFERRAL_EMAIL_MISMATCH",
                    "message": "This referral was sent to a different business email address. Please sign in using the email address that received the invitation.",
                }
            },
        )

    user, _default_org = await get_or_create_user(db, token_data)
    if not user.is_active:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "ACCOUNT_DISABLED", "message": "This user account has been disabled."}},
        )
    if normalize_referral_email(user.email) != token_email_norm:
        user.email = token_email_norm
        user.updated_at = now
        await db.flush()

    auth_email = normalize_referral_email(user.email)
    if auth_email != invited_email:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "REFERRAL_EMAIL_MISMATCH",
                    "message": "This referral was sent to a different business email address. Please sign in using the email address that received the invitation.",
                }
            },
        )

    partner = (
        await db.execute(select(AgencyPartner).where(AgencyPartner.id == referral.partner_id))
    ).scalar_one_or_none()
    if partner is None or partner.status != "active":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "PARTNER_NOT_ACTIVE", "message": "The referring partner account is no longer active."}},
        )
    partner_app = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
        )
    ).scalar_one_or_none()
    partner_user = (
        await db.execute(select(User).where(User.id == partner.user_id))
        if partner.user_id
        else None
    )
    partner_email = (
        partner_user.scalar_one_or_none().email if partner_user is not None else None
    ) or (partner_app.business_email if partner_app else None)

    manages_org, org, _role = await _verify_user_manages_org(
        db,
        user_id=user.id,
        organization_id=organization_id,
    )
    if not manages_org or org is None:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "ORGANIZATION_ACCESS_DENIED",
                    "message": "You can only confirm a referral for an organization that you own or administer.",
                }
            },
        )

    if await _org_has_active_attribution(db, org.id) is not None:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "ORGANIZATION_ALREADY_ATTRIBUTED",
                    "message": "This organization is already attributed to a SiteSecura partner.",
                }
            },
        )

    if await _org_has_prior_paid_subscription(db, org.id):
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "ORGANIZATION_HAS_PRIOR_PAYMENT",
                    "message": "Organizations with an existing or previous paid subscription payment are not eligible for manual referral attribution.",
                }
            },
        )

    competing_ref = (
        await db.execute(
            select(AgencyPartnerReferral.id).where(
                AgencyPartnerReferral.selected_organization_id == org.id,
                AgencyPartnerReferral.id != referral.id,
                AgencyPartnerReferral.status.in_(("customer_confirmed", "under_review", "approved")),
            ).limit(1)
        )
    ).scalar_one_or_none()
    if competing_ref is not None:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "CONFLICTING_REFERRAL_EXISTS",
                    "message": "Another confirmed or approved referral already exists for this organization.",
                }
            },
        )

    # Atomic single-use token claim + referral transition
    claim_conf = await db.execute(
        update(AgencyPartnerReferralConfirmation)
        .where(
            and_(
                AgencyPartnerReferralConfirmation.id == conf.id,
                AgencyPartnerReferralConfirmation.status == "pending",
            )
        )
        .values(status="confirmed", confirmed_at=now, updated_at=now)
    )
    if (claim_conf.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_ALREADY_CONFIRMED", "message": "This referral confirmation has already been processed."}},
        )

    claim_ref = await db.execute(
        update(AgencyPartnerReferral)
        .where(
            and_(
                AgencyPartnerReferral.id == referral.id,
                AgencyPartnerReferral.status == "awaiting_customer_confirmation",
            )
        )
        .values(
            status="customer_confirmed",
            selected_organization_id=org.id,
            customer_user_id=user.id,
            customer_confirmed_at=now,
            updated_at=now,
        )
    )
    if (claim_ref.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_CONFLICT", "message": "Referral status changed concurrently."}},
        )

    ref_ref = referral.referral_reference
    cust_biz = referral.customer_business_name
    user_id_val = user.id
    user_email_val = user.email
    org_id_val = org.id
    org_name_val = org.name
    partner_id_val = partner.id
    partner_biz_name = partner_app.business_name if partner_app else "SiteSecura Partner"
    partner_name = partner_app.full_name if partner_app else "Partner"

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_CUSTOMER_CONFIRMED",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=org_id_val,
        user_id=user_id_val,
        entity_id=ref_ref,
        metadata={
            "referral_reference": ref_ref,
            "partner_id": str(partner_id_val),
            "selected_organization_id": str(org_id_val),
            "previous_status": "awaiting_customer_confirmation",
            "new_status": "customer_confirmed",
        },
    )

    await db.commit()

    email_status = _dispatch_customer_confirmed_ack_safe(
        referral_reference=ref_ref,
        customer_email=user_email_val,
        customer_business_name=cust_biz,
        partner_business_name=partner_biz_name,
        user_id=user_id_val,
        organization_id=org_id_val,
    )
    if partner_email:
        _dispatch_partner_referral_status_email_safe(
            referral_reference=ref_ref,
            partner_email=partner_email,
            partner_name=partner_name,
            customer_business_name=cust_biz,
            new_status="customer_confirmed",
        )

    return CustomerReferralConfirmResponse(
        referral_reference=ref_ref,
        status="customer_confirmed",
        organization_name=org_name_val,
        confirmed_at=now,
        confirmation_email_status=email_status,
        message="Thank you. Your referral confirmation has been submitted for SiteSecura review.",
    )


async def decline_customer_referral(
    db: AsyncSession,
    *,
    raw_token: str,
    reason: Optional[str] = None,
    optional_token_data: Optional[Dict[str, Any]] = None,
) -> CustomerReferralDeclineResponse:
    computed_hash = hash_referral_confirmation_token(raw_token)
    conf_lookup = (
        await db.execute(
            select(
                AgencyPartnerReferralConfirmation.id,
                AgencyPartnerReferralConfirmation.referral_id,
            ).where(AgencyPartnerReferralConfirmation.token_hash == computed_hash)
        )
    ).first()
    if conf_lookup is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INVALID_REFERRAL_TOKEN", "message": "Referral confirmation token is invalid or unrecognized."}},
        )

    # Lock Referral BEFORE Confirmation to prevent deadlocks against resend/withdraw
    ref_stmt = select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == conf_lookup.referral_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        ref_stmt = ref_stmt.with_for_update()
    referral = (await db.execute(ref_stmt)).scalar_one_or_none()
    if referral is None or referral.status != "awaiting_customer_confirmation":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_NOT_DECLINABLE", "message": "Referral is no longer awaiting customer confirmation."}},
        )

    conf_stmt = select(AgencyPartnerReferralConfirmation).where(
        AgencyPartnerReferralConfirmation.id == conf_lookup.id
    )
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        conf_stmt = conf_stmt.with_for_update()

    conf = (await db.execute(conf_stmt)).scalar_one_or_none()
    if not conf or not hmac.compare_digest(conf.token_hash, computed_hash):
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INVALID_REFERRAL_TOKEN", "message": "Referral confirmation token is invalid or unrecognized."}},
        )

    if conf.status != "pending":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_ALREADY_PROCESSED", "message": f"This referral is already '{conf.status}'."}},
        )

    # If a user IS signed in, prevent accidental decline using a mismatched account session
    if optional_token_data and optional_token_data.get("email"):
        signed_email = normalize_referral_email(str(optional_token_data["email"]))
        if signed_email != normalize_referral_email(conf.invited_email_normalized):
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail={
                    "error": {
                        "code": "REFERRAL_EMAIL_MISMATCH",
                        "message": "This referral was sent to a different business email address. Sign out or use the invited email address.",
                    }
                },
            )

    now = _utc_now()
    if _ensure_utc(conf.expires_at) <= now or _ensure_utc(referral.expires_at) <= now:
        conf.status = "expired"
        referral.status = "expired"
        await db.commit()
        raise HTTPException(
            status_code=http_status.HTTP_410_GONE,
            detail={"error": {"code": "REFERRAL_EXPIRED", "message": "This referral confirmation link has expired."}},
        )

    claim_conf = await db.execute(
        update(AgencyPartnerReferralConfirmation)
        .where(
            and_(
                AgencyPartnerReferralConfirmation.id == conf.id,
                AgencyPartnerReferralConfirmation.status == "pending",
            )
        )
        .values(status="declined", declined_at=now, updated_at=now)
    )
    if (claim_conf.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "REFERRAL_CONFLICT", "message": "Referral confirmation already processed."}},
        )

    referral.status = "declined"
    referral.customer_declined_at = now
    referral.customer_visible_rejection_reason = "Declined by customer contact."
    if reason and reason.strip():
        note_prefix = f"[Customer Decline Note] {reason.strip()[:800]}"
        referral.admin_notes = f"{referral.admin_notes}\n{note_prefix}".strip() if referral.admin_notes else note_prefix
    referral.updated_at = now

    partner = (
        await db.execute(select(AgencyPartner).where(AgencyPartner.id == referral.partner_id))
    ).scalar_one_or_none()
    partner_app = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
        )
        if partner
        else None
    )
    p_app = partner_app.scalar_one_or_none() if partner_app is not None else None
    partner_user = (
        await db.execute(select(User).where(User.id == partner.user_id))
        if partner and partner.user_id
        else None
    )
    p_user = partner_user.scalar_one_or_none() if partner_user is not None else None

    ref_ref = referral.referral_reference
    cust_email = referral.customer_email_normalized
    cust_biz = referral.customer_business_name
    partner_id_val = referral.partner_id
    partner_email = (p_user.email if p_user else None) or (p_app.business_email if p_app else None)
    partner_name = p_app.full_name if p_app else "Partner"

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_CUSTOMER_DECLINED",
        entity_type="AGENCY_PARTNER_REFERRAL",
        entity_id=ref_ref,
        metadata={
            "referral_reference": ref_ref,
            "partner_id": str(partner_id_val),
            "previous_status": "awaiting_customer_confirmation",
            "new_status": "declined",
        },
    )

    await db.commit()

    _dispatch_customer_outcome_email_safe(
        referral_reference=ref_ref,
        customer_email=cust_email,
        customer_business_name=cust_biz,
        outcome="declined",
    )
    if partner_email:
        _dispatch_partner_referral_status_email_safe(
            referral_reference=ref_ref,
            partner_email=partner_email,
            partner_name=partner_name,
            customer_business_name=cust_biz,
            new_status="declined",
        )

    return CustomerReferralDeclineResponse(
        referral_reference=ref_ref,
        status="declined",
        declined_at=now,
        message="You have declined this referral introduction. No partner attribution will be created.",
    )


# ---------------------------------------------------------------------------
# Admin Referral Management & Attribution Approval (`require_admin`)
# ---------------------------------------------------------------------------

async def get_admin_partner_referral_stats(
    db: AsyncSession,
) -> AdminPartnerReferralStatsResponse:
    rows = (
        await db.execute(
            select(AgencyPartnerReferral.status, func.count(AgencyPartnerReferral.id)).group_by(
                AgencyPartnerReferral.status
            )
        )
    ).all()
    counts: Dict[str, int] = {st: 0 for st in PARTNER_REFERRAL_STATUSES}
    for st_val, cnt in rows:
        if st_val in counts:
            counts[st_val] = int(cnt or 0)
    return AdminPartnerReferralStatsResponse(
        total=sum(counts.values()),
        awaiting_customer_confirmation=counts["awaiting_customer_confirmation"],
        customer_confirmed=counts["customer_confirmed"],
        under_review=counts["under_review"],
        approved=counts["approved"],
        rejected=counts["rejected"],
        declined=counts["declined"],
        expired=counts["expired"],
        withdrawn=counts["withdrawn"],
    )


async def list_partner_referrals_admin(
    db: AsyncSession,
    *,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    partner_id: Optional[uuid.UUID] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    sort: str = "newest",
    page: int = 1,
    page_size: int = 20,
) -> AdminPartnerReferralListResponse:
    if sort not in ALLOWED_REFERRAL_SORT_MODES:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_SORT", "message": "Sort must be newest, oldest, or recently_updated."}},
        )

    filters = []
    if status_filter and status_filter.strip() and status_filter.strip().lower() != "all":
        clean_st = status_filter.strip().lower()
        if clean_st not in PARTNER_REFERRAL_STATUSES:
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_STATUS_FILTER", "message": "Invalid referral status filter."}},
            )
        filters.append(AgencyPartnerReferral.status == clean_st)

    if partner_id is not None:
        filters.append(AgencyPartnerReferral.partner_id == partner_id)
    if date_from is not None:
        filters.append(AgencyPartnerReferral.created_at >= date_from)
    if date_to is not None:
        filters.append(AgencyPartnerReferral.created_at <= date_to)
    if search and search.strip():
        q = f"%{_escape_like_pattern(search.strip())}%"
        filters.append(
            or_(
                AgencyPartnerReferral.referral_reference.ilike(q, escape="\\"),
                AgencyPartnerReferral.customer_business_name.ilike(q, escape="\\"),
                AgencyPartnerReferral.normalized_website_domain.ilike(q, escape="\\"),
                AgencyPartnerReferral.customer_email_normalized.ilike(q, escape="\\"),
                AgencyPartnerReferral.customer_contact_name.ilike(q, escape="\\"),
            )
        )

    count_stmt = select(func.count(AgencyPartnerReferral.id))
    if filters:
        count_stmt = count_stmt.where(and_(*filters))
    total = int((await db.execute(count_stmt)).scalar() or 0)

    stmt = (
        select(
            AgencyPartnerReferral,
            AgencyPartner.partner_reference,
            AgencyPartnerApplication.business_name,
        )
        .join(AgencyPartner, AgencyPartner.id == AgencyPartnerReferral.partner_id)
        .join(AgencyPartnerApplication, AgencyPartnerApplication.id == AgencyPartner.application_id)
    )
    if filters:
        stmt = stmt.where(and_(*filters))

    if sort == "oldest":
        stmt = stmt.order_by(asc(AgencyPartnerReferral.created_at), asc(AgencyPartnerReferral.id))
    elif sort == "recently_updated":
        stmt = stmt.order_by(desc(AgencyPartnerReferral.updated_at), desc(AgencyPartnerReferral.created_at))
    else:
        stmt = stmt.order_by(desc(AgencyPartnerReferral.created_at), desc(AgencyPartnerReferral.id))

    rows = (await db.execute(stmt.offset((page - 1) * page_size).limit(page_size))).all()
    items = [
        AdminPartnerReferralListItem(
            id=ref_row.id,
            referral_reference=ref_row.referral_reference,
            partner_id=ref_row.partner_id,
            partner_reference=p_ref,
            partner_business_name=p_biz,
            customer_business_name=ref_row.customer_business_name,
            customer_contact_name=ref_row.customer_contact_name,
            customer_email_normalized=ref_row.customer_email_normalized,
            normalized_website_domain=ref_row.normalized_website_domain,
            status=ref_row.status,  # type: ignore[arg-type]
            created_at=ref_row.created_at,
            updated_at=ref_row.updated_at,
            customer_confirmed_at=ref_row.customer_confirmed_at,
        )
        for ref_row, p_ref, p_biz in rows
    ]

    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    stats = await get_admin_partner_referral_stats(db)
    return AdminPartnerReferralListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        stats=stats,
    )


async def _build_admin_referral_detail(
    db: AsyncSession,
    referral: AgencyPartnerReferral,
) -> AdminPartnerReferralDetailResponse:
    partner = (
        await db.execute(select(AgencyPartner).where(AgencyPartner.id == referral.partner_id))
    ).scalar_one()
    partner_app = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
        )
    ).scalar_one()

    reviewer_summary: Optional[AdminPartnerReviewerSummary] = None
    if referral.reviewed_by_admin_id:
        rev_u = (
            await db.execute(select(User).where(User.id == referral.reviewed_by_admin_id))
        ).scalar_one_or_none()
        if rev_u:
            reviewer_summary = AdminPartnerReviewerSummary(
                id=rev_u.id, name=rev_u.name, email=rev_u.email
            )

    checks, cust_user, sel_org, member_role, website_domains, current_plan = (
        await evaluate_referral_eligibility_checks(db, referral=referral, partner=partner)
    )

    attr_row = (
        await db.execute(
            select(AgencyPartnerAttribution).where(AgencyPartnerAttribution.referral_id == referral.id)
        )
    ).scalar_one_or_none()

    latest_conf = (
        await db.execute(
            select(AgencyPartnerReferralConfirmation)
            .where(AgencyPartnerReferralConfirmation.referral_id == referral.id)
            .order_by(desc(AgencyPartnerReferralConfirmation.created_at))
            .limit(1)
        )
    ).scalar_one_or_none()

    audit_rows = (
        await db.execute(
            select(AuditLog, User.name, User.email)
            .outerjoin(User, User.id == AuditLog.user_id)
            .where(
                AuditLog.entity_type == "AGENCY_PARTNER_REFERRAL",
                AuditLog.entity_id == referral.referral_reference,
            )
            .order_by(desc(AuditLog.created_at))
        )
    ).all()
    audit_history = [
        AdminPartnerAuditEventItem(
            id=a_row.id,
            action=a_row.action,
            actor_id=a_row.user_id,
            actor_name=u_name,
            actor_email=u_email,
            metadata=dict(a_row.metadata_json or {}),
            created_at=a_row.created_at,
        )
        for a_row, u_name, u_email in audit_rows
    ]

    email_summaries: List[AdminPartnerEmailDeliverySummary] = []
    try:
        cust_hash = compute_email_hmac_hash(normalize_email(referral.customer_email_normalized))
        partner_user = (
            (await db.execute(select(User).where(User.id == partner.user_id))).scalar_one_or_none()
            if partner.user_id
            else None
        )
        p_email = (partner_user.email if partner_user else partner_app.business_email)
        p_hash = compute_email_hmac_hash(normalize_email(p_email))
        ref = referral.referral_reference

        confs = (
            await db.execute(
                select(AgencyPartnerReferralConfirmation).where(
                    AgencyPartnerReferralConfirmation.referral_id == referral.id
                )
            )
        ).scalars().all()
        expected_keys = [
            build_email_idempotency_key(
                scope="partner_referral_attribution_approved",
                event_key=f"partner_ref:{ref}:attribution_approved",
                recipient_hash=cust_hash,
            ),
            build_email_idempotency_key(
                scope="partner_referral_outcome_update",
                event_key=f"partner_ref:{ref}:customer_declined",
                recipient_hash=cust_hash,
            ),
            build_email_idempotency_key(
                scope="partner_referral_outcome_update",
                event_key=f"partner_ref:{ref}:customer_rejected",
                recipient_hash=cust_hash,
            ),
        ]
        for st_val in ("customer_confirmed", "approved", "rejected", "declined"):
            expected_keys.append(
                build_email_idempotency_key(
                    scope="partner_referral_partner_status",
                    event_key=f"partner_ref:{ref}:partner_{st_val}",
                    recipient_hash=p_hash,
                )
            )
        if referral.customer_user_id and referral.selected_organization_id:
            expected_keys.append(
                build_email_idempotency_key(
                    scope="partner_referral_customer_confirmed",
                    event_key=f"partner_ref:{ref}:customer_confirmed",
                    recipient_hash=cust_hash,
                    user_id=referral.customer_user_id,
                    organization_id=referral.selected_organization_id,
                )
            )
        for c in confs:
            max_ver = max(int(c.resend_count or 0), 0)
            for ver in range(max_ver + 1):
                expected_keys.append(
                    build_email_idempotency_key(
                        scope="partner_referral_customer_confirmation",
                        event_key=f"partner_ref_conf:{c.id}:v{ver}",
                        recipient_hash=cust_hash,
                    )
                )

        deliveries = (
            await db.execute(
                select(EmailDelivery)
                .where(EmailDelivery.idempotency_key.in_(expected_keys))
                .order_by(desc(EmailDelivery.created_at))
            )
        ).scalars().all()
        email_summaries = [
            AdminPartnerEmailDeliverySummary(
                id=d.id,
                template_id=d.template_id,
                status=d.status,
                provider=d.provider,
                provider_message_id=d.provider_message_id,
                attempt_count=d.attempt_count,
                recipient_email=d.recipient_email,
                last_error_code=d.last_error_code,
                last_error_message=d.last_error_message,
                created_at=d.created_at,
                updated_at=d.updated_at,
                sent_at=d.sent_at,
                delivered_at=d.delivered_at,
                bounced_at=d.bounced_at,
                complained_at=d.complained_at,
                failed_at=d.failed_at,
                is_retryable_failure=d.is_retryable_failure,
                can_retry=d.status in ("pending", "failed"),
            )
            for d in deliveries
        ]
    except Exception as exc:
        logger.debug("Could not inspect referral email deliveries: %s", type(exc).__name__)

    return AdminPartnerReferralDetailResponse(
        id=referral.id,
        referral_reference=referral.referral_reference,
        status=referral.status,  # type: ignore[arg-type]
        created_at=referral.created_at,
        updated_at=referral.updated_at,
        expires_at=referral.expires_at,
        customer_confirmed_at=referral.customer_confirmed_at,
        customer_declined_at=referral.customer_declined_at,
        admin_reviewed_at=referral.admin_reviewed_at,
        reviewer=reviewer_summary,
        customer_business_name=referral.customer_business_name,
        customer_contact_name=referral.customer_contact_name,
        customer_email_normalized=referral.customer_email_normalized,
        submitted_website_url=referral.submitted_website_url,
        normalized_website_domain=referral.normalized_website_domain,
        business_type=referral.business_type,
        estimated_website_count=referral.estimated_website_count,
        relationship_description=referral.relationship_description,
        additional_context=referral.additional_context,
        partner_consent_confirmed=referral.partner_consent_confirmed,
        partner=AdminReferralPartnerSummary(
            partner_id=partner.id,
            partner_reference=partner.partner_reference,
            partner_status=partner.status,  # type: ignore[arg-type]
            application_reference=partner_app.application_reference,
            business_name=partner_app.business_name,
            business_email=partner_app.business_email,
        ),
        customer_user=(
            AdminReferralCustomerUserSummary(
                user_id=cust_user.id,
                email=cust_user.email,
                name=cust_user.name,
                is_active=cust_user.is_active,
            )
            if cust_user is not None
            else None
        ),
        selected_organization=(
            AdminReferralOrganizationSummary(
                organization_id=sel_org.id,
                organization_name=sel_org.name,
                organization_type=sel_org.type,
                current_plan=current_plan,
                owner_verified=checks.organization_ownership_verified,
                member_role=member_role,
                website_domains=website_domains,
            )
            if sel_org is not None
            else None
        ),
        eligibility_checks=checks,
        attribution=(
            AdminReferralAttributionSummary(
                id=attr_row.id,
                partner_id=attr_row.partner_id,
                organization_id=attr_row.organization_id,
                status=attr_row.status,  # type: ignore[arg-type]
                attributed_at=attr_row.attributed_at,
            )
            if attr_row is not None
            else None
        ),
        customer_visible_rejection_reason=referral.customer_visible_rejection_reason,
        rejection_reason=referral.rejection_reason,
        admin_notes=referral.admin_notes,
        confirmation_status=latest_conf.status if latest_conf else None,  # type: ignore[arg-type]
        confirmation_expires_at=_ensure_utc(latest_conf.expires_at) if latest_conf else None,
        confirmation_last_sent_at=latest_conf.last_sent_at if latest_conf else None,
        confirmation_resend_count=int(latest_conf.resend_count or 0) if latest_conf else 0,
        audit_history=audit_history,
        email_deliveries=email_summaries,
    )


async def get_partner_referral_detail_admin(
    db: AsyncSession,
    *,
    referral_id: uuid.UUID,
) -> AdminPartnerReferralDetailResponse:
    referral = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == referral_id))
    ).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Partner referral not found."}},
        )
    return await _build_admin_referral_detail(db, referral)


async def update_partner_referral_status_admin(
    db: AsyncSession,
    *,
    referral_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    target_status: Literal["under_review", "approved", "rejected"],
    expected_current_status: Optional[str] = None,
    rejection_reason: Optional[str] = None,
    customer_visible_rejection_reason: Optional[str] = None,
) -> AdminPartnerReferralStatusUpdateResponse:
    stmt = select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == referral_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    referral = (await db.execute(stmt)).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Partner referral not found."}},
        )

    prev_status = referral.status
    if expected_current_status is not None and prev_status != expected_current_status:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "STATUS_CONFLICT",
                    "message": f"Referral status already changed to '{prev_status}'. Refresh before taking action.",
                    "current_status": prev_status,
                }
            },
        )

    allowed_targets = ALLOWED_REFERRAL_ADMIN_TRANSITIONS.get(prev_status, frozenset())
    if target_status not in allowed_targets:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT
            if prev_status in ("approved", "rejected", "declined", "expired", "withdrawn")
            else http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "INVALID_STATUS_TRANSITION",
                    "message": f"Cannot transition referral from '{prev_status}' to '{target_status}'.",
                    "current_status": prev_status,
                }
            },
        )

    partner_stmt = select(AgencyPartner).where(AgencyPartner.id == referral.partner_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        partner_stmt = partner_stmt.with_for_update()
    partner = (await db.execute(partner_stmt)).scalar_one()
    partner_app = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id)
        )
    ).scalar_one()
    partner_user = (
        (await db.execute(select(User).where(User.id == partner.user_id))).scalar_one_or_none()
        if partner.user_id
        else None
    )
    partner_email = (partner_user.email if partner_user else partner_app.business_email)
    partner_name = partner_app.full_name
    partner_biz = partner_app.business_name

    now = _utc_now()
    safe_ext_reason = customer_visible_rejection_reason

    if target_status == "rejected":
        if not rejection_reason or not rejection_reason.strip():
            raise HTTPException(
                status_code=http_status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "REJECTION_REASON_REQUIRED",
                        "message": "An internal rejection reason is required when rejecting a referral.",
                    }
                },
            )

    if target_status == "approved":
        checks, _cu, sel_org, _role, _wdom, _plan = await evaluate_referral_eligibility_checks(
            db, referral=referral, partner=partner
        )
        if not checks.all_hard_checks_passed or sel_org is None:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "ATTRIBUTION_ELIGIBILITY_FAILED",
                        "message": "; ".join(checks.blocking_reasons)
                        or "Referral failed mandatory attribution eligibility checks.",
                    }
                },
            )

        attribution = AgencyPartnerAttribution(
            partner_id=partner.id,
            organization_id=sel_org.id,
            referral_id=referral.id,
            customer_user_id=referral.customer_user_id,
            status="active",
            attributed_at=now,
        )
        db.add(attribution)
        try:
            await db.flush()
        except IntegrityError as exc:
            await db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "ATTRIBUTION_CONFLICT",
                        "message": "Organization already has an active attribution or concurrent approval occurred.",
                    }
                },
            ) from exc

    cond_res = await db.execute(
        update(AgencyPartnerReferral)
        .where(
            and_(
                AgencyPartnerReferral.id == referral.id,
                AgencyPartnerReferral.status == prev_status,
            )
        )
        .values(
            status=target_status,
            reviewed_by_admin_id=admin_user.id,
            admin_reviewed_at=now,
            updated_at=now,
            rejection_reason=rejection_reason if target_status == "rejected" else referral.rejection_reason,
            customer_visible_rejection_reason=(
                safe_ext_reason if target_status == "rejected" else referral.customer_visible_rejection_reason
            ),
        )
    )
    if (cond_res.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "STATUS_CONFLICT", "message": "Referral was updated concurrently. Please refresh."}},
        )

    if target_status == "approved":
        audit_action = "PARTNER_ATTRIBUTION_APPROVED"
    elif target_status == "rejected":
        audit_action = "PARTNER_REFERRAL_REJECTED"
    else:
        audit_action = "PARTNER_REFERRAL_UNDER_REVIEW"

    ref_ref = referral.referral_reference
    cust_email = referral.customer_email_normalized
    cust_biz = referral.customer_business_name
    sel_org_id = referral.selected_organization_id
    sel_org_name = (
        (await db.execute(select(Organization.name).where(Organization.id == sel_org_id))).scalar_one_or_none()
        if sel_org_id
        else cust_biz
    ) or cust_biz

    await record_audit_event(
        db=db,
        action=audit_action,
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=ref_ref,
        metadata={
            "referral_reference": ref_ref,
            "partner_id": str(partner.id),
            "selected_organization_id": str(sel_org_id) if sel_org_id else None,
            "previous_status": prev_status,
            "new_status": target_status,
        },
    )

    ref_id_val = referral.id
    await db.commit()
    db.expire(referral)
    refreshed = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == ref_id_val))
    ).scalar_one()

    notif_status: Literal["queued", "deferred", "skipped"] = "skipped"
    if target_status == "approved":
        cust_notif = _dispatch_attribution_approved_customer_email_safe(
            referral_reference=ref_ref,
            customer_email=cust_email,
            customer_business_name=cust_biz,
            partner_business_name=partner_biz,
            organization_name=sel_org_name,
        )
        part_notif = _dispatch_partner_referral_status_email_safe(
            referral_reference=ref_ref,
            partner_email=partner_email,
            partner_name=partner_name,
            customer_business_name=cust_biz,
            new_status="approved",
        )
        notif_status = "queued" if (cust_notif == "queued" and part_notif == "queued") else "deferred"
    elif target_status == "rejected":
        cust_notif = _dispatch_customer_outcome_email_safe(
            referral_reference=ref_ref,
            customer_email=cust_email,
            customer_business_name=cust_biz,
            outcome="rejected",
        )
        part_notif = _dispatch_partner_referral_status_email_safe(
            referral_reference=ref_ref,
            partner_email=partner_email,
            partner_name=partner_name,
            customer_business_name=cust_biz,
            new_status="rejected",
            safe_reason=safe_ext_reason,
        )
        notif_status = "queued" if (cust_notif == "queued" and part_notif == "queued") else "deferred"

    detail = await _build_admin_referral_detail(db, refreshed)
    return AdminPartnerReferralStatusUpdateResponse(
        referral=detail,
        previous_status=prev_status,  # type: ignore[arg-type]
        new_status=refreshed.status,  # type: ignore[arg-type]
        notification_email_status=notif_status,
    )


async def update_partner_referral_notes_admin(
    db: AsyncSession,
    *,
    referral_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    admin_notes: str,
) -> AdminPartnerReferralDetailResponse:
    referral = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == referral_id))
    ).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Partner referral not found."}},
        )

    cleaned_notes = admin_notes.strip()
    now = _utc_now()
    referral.admin_notes = cleaned_notes or None
    referral.updated_at = now

    ref_ref = referral.referral_reference
    ref_id_val = referral.id

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_NOTES_UPDATED",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=ref_ref,
        metadata={
            "referral_reference": ref_ref,
            "note_length": len(cleaned_notes),
            "cleared": len(cleaned_notes) == 0,
        },
    )

    await db.commit()
    refreshed = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == ref_id_val))
    ).scalar_one()
    return await _build_admin_referral_detail(db, refreshed)


async def _resolve_referral_email_delivery(
    db: AsyncSession,
    *,
    referral_id: uuid.UUID,
    delivery_id: uuid.UUID,
) -> Tuple[AgencyPartnerReferral, EmailDelivery]:
    referral = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == referral_id))
    ).scalar_one_or_none()
    if referral is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "REFERRAL_NOT_FOUND", "message": "Partner referral not found."}},
        )

    delivery = (
        await db.execute(select(EmailDelivery).where(EmailDelivery.id == delivery_id))
    ).scalar_one_or_none()
    if delivery is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "EMAIL_DELIVERY_NOT_FOUND", "message": "Email delivery record not found."}},
        )

    partner = (
        await db.execute(select(AgencyPartner).where(AgencyPartner.id == referral.partner_id))
    ).scalar_one()
    partner_app = (
        await db.execute(select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == partner.application_id))
    ).scalar_one()
    partner_user = (
        (await db.execute(select(User).where(User.id == partner.user_id))).scalar_one_or_none()
        if partner.user_id
        else None
    )
    cust_hash = compute_email_hmac_hash(normalize_email(referral.customer_email_normalized))
    p_email = partner_user.email if partner_user else partner_app.business_email
    p_hash = compute_email_hmac_hash(normalize_email(p_email))
    ref = referral.referral_reference

    confs = (
        await db.execute(
            select(AgencyPartnerReferralConfirmation).where(
                AgencyPartnerReferralConfirmation.referral_id == referral.id
            )
        )
    ).scalars().all()
    expected_keys = {
        build_email_idempotency_key(
            scope="partner_referral_attribution_approved",
            event_key=f"partner_ref:{ref}:attribution_approved",
            recipient_hash=cust_hash,
        ),
        build_email_idempotency_key(
            scope="partner_referral_outcome_update",
            event_key=f"partner_ref:{ref}:customer_declined",
            recipient_hash=cust_hash,
        ),
        build_email_idempotency_key(
            scope="partner_referral_outcome_update",
            event_key=f"partner_ref:{ref}:customer_rejected",
            recipient_hash=cust_hash,
        ),
    }
    for st_val in ("customer_confirmed", "approved", "rejected", "declined"):
        expected_keys.add(
            build_email_idempotency_key(
                scope="partner_referral_partner_status",
                event_key=f"partner_ref:{ref}:partner_{st_val}",
                recipient_hash=p_hash,
            )
        )
    if referral.customer_user_id and referral.selected_organization_id:
        expected_keys.add(
            build_email_idempotency_key(
                scope="partner_referral_customer_confirmed",
                event_key=f"partner_ref:{ref}:customer_confirmed",
                recipient_hash=cust_hash,
                user_id=referral.customer_user_id,
                organization_id=referral.selected_organization_id,
            )
        )
    for c in confs:
        max_ver = max(int(c.resend_count or 0), 0)
        for ver in range(max_ver + 1):
            expected_keys.add(
                build_email_idempotency_key(
                    scope="partner_referral_customer_confirmation",
                    event_key=f"partner_ref_conf:{c.id}:v{ver}",
                    recipient_hash=cust_hash,
                )
            )

    belongs = delivery.idempotency_key in expected_keys
    if not belongs:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "EMAIL_DELIVERY_NOT_FOUND",
                    "message": "Email delivery record does not belong to this referral.",
                }
            },
        )
    return referral, delivery


async def retry_partner_referral_email_delivery_admin(
    db: AsyncSession,
    *,
    referral_id: uuid.UUID,
    delivery_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerReferralDetailResponse:
    """
    Safely retries a stuck (`pending`) or failed (`failed`) EmailDelivery linked to a partner
    referral without creating duplicate referrals, attributions, or active confirmation tokens.
    """
    referral, delivery = await _resolve_referral_email_delivery(
        db, referral_id=referral_id, delivery_id=delivery_id
    )

    if delivery.status in ("sent", "delivered", "bounced", "complained", "cancelled"):
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "DELIVERY_NOT_RETRYABLE",
                    "message": f"Email delivery in status '{delivery.status}' cannot be retried.",
                }
            },
        )
    if delivery.status == "processing":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "DELIVERY_IN_PROGRESS",
                    "message": "Email delivery is currently being processed.",
                }
            },
        )

    now_utc = _utc_now()
    if delivery.template_id == "partner_referral_customer_confirmation":
        dp = (delivery.metadata_json or {}).get("dispatch_payload") or {}
        tc = dp.get("template_context") or {}
        conf_id_raw = tc.get("confirmation_id")
        conf_row = None
        if conf_id_raw:
            try:
                conf_row = (
                    await db.execute(
                        select(AgencyPartnerReferralConfirmation).where(
                            AgencyPartnerReferralConfirmation.id == uuid.UUID(str(conf_id_raw))
                        )
                    )
                ).scalar_one_or_none()
            except (ValueError, TypeError):
                conf_row = None
        if (
            conf_row is None
            or conf_row.status != "pending"
            or _ensure_utc(conf_row.expires_at) <= now_utc
            or referral.status != "awaiting_customer_confirmation"
        ):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "CONFIRMATION_NOT_ACTIVE",
                        "message": "The associated customer confirmation link is no longer pending or active.",
                    }
                },
            )

    prev_status = delivery.status
    if prev_status == "failed":
        delivery.status = "pending"
        delivery.scheduled_at = None
        delivery.updated_at = now_utc

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_EMAIL_RETRIED",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=referral.referral_reference,
        metadata={
            "referral_reference": referral.referral_reference,
            "delivery_id": str(delivery.id),
            "template_id": delivery.template_id,
            "previous_status": prev_status,
        },
    )
    await db.commit()

    from app.tasks.email_tasks import (
        execute_email_delivery_now,
        has_active_email_worker,
    )
    from app.services.email_dispatch_service import _dispatch_task_or_mark_retryable

    if settings.ENVIRONMENT.strip().lower() not in ("production", "prod", "staging") and not has_active_email_worker(timeout=0.75):
        execute_email_delivery_now(delivery.id)
    else:
        _dispatch_task_or_mark_retryable(delivery.id)

    db.expire_all()
    refreshed = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == referral_id))
    ).scalar_one()
    return await _build_admin_referral_detail(db, refreshed)


async def sync_partner_referral_email_delivery_status_admin(
    db: AsyncSession,
    *,
    referral_id: uuid.UUID,
    delivery_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerReferralDetailResponse:
    """
    Queries Resend read-only for the authoritative event state (`sent`, `delivered`, `bounced`,
    `complained`, `failed`) of an existing provider_message_id linked to a partner referral.
    """
    referral, delivery = await _resolve_referral_email_delivery(
        db, referral_id=referral_id, delivery_id=delivery_id
    )

    if delivery.provider != "resend" or not delivery.provider_message_id:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "SYNC_UNAVAILABLE",
                    "message": "Status sync requires provider='resend' with a stored provider_message_id.",
                }
            },
        )

    from app.tasks.email_tasks import sync_resend_delivery_status

    sync_db = get_sync_db()
    try:
        sync_row = sync_db.execute(
            select(EmailDelivery).where(EmailDelivery.id == delivery.id)
        ).scalar_one_or_none()
        if sync_row is None:
            raise HTTPException(
                status_code=http_status.HTTP_404_NOT_FOUND,
                detail={"error": {"code": "EMAIL_DELIVERY_NOT_FOUND", "message": "Delivery not found."}},
            )
        outcome = sync_resend_delivery_status(sync_db, sync_row)
        sync_db.commit()
    except HTTPException:
        raise
    except Exception as exc:
        sync_db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_502_BAD_GATEWAY,
            detail={
                "error": {
                    "code": "PROVIDER_SYNC_ERROR",
                    "message": str(exc)[:240],
                }
            },
        ) from exc
    finally:
        sync_db.close()

    await record_audit_event(
        db=db,
        action="PARTNER_REFERRAL_EMAIL_SYNCED",
        entity_type="AGENCY_PARTNER_REFERRAL",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=referral.referral_reference,
        metadata={
            "referral_reference": referral.referral_reference,
            "delivery_id": str(delivery.id),
            "provider_message_id": outcome.get("provider_message_id"),
            "last_event": outcome.get("last_event"),
            "updated": outcome.get("updated"),
        },
    )
    await db.commit()
    db.expire_all()
    refreshed = (
        await db.execute(select(AgencyPartnerReferral).where(AgencyPartnerReferral.id == referral_id))
    ).scalar_one()
    return await _build_admin_referral_detail(db, refreshed)
