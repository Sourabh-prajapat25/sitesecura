"""
SiteSecura - Agency Partner Account & Invitation Service (Phase 1D)

Manages:
- Cryptographically secure partner invitation tokens (HMAC-SHA256 hashed at rest, sealed for queue handoff)
- Admin invitation creation, resend (with token rotation + cooldown), and revocation
- Public rate-limited token validation without user/account enumeration
- Authenticated, email-verified, transactional single-use invitation acceptance and AgencyPartner provisioning
- Active partner dashboard & profile reads strictly scoped to verified partner identity
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Tuple
from urllib.parse import quote

from email_validator import EmailNotValidError, validate_email as _validate_email_addr
from fastapi import HTTPException, status as http_status
from sqlalchemy import and_, desc, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_email_app_base_url, settings
from app.db.session import get_sync_db
from app.models.alert import AuditLog
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerInvitation,
    AgencyPartnerPayout,
    AgencyPartnerPayoutBatch,
    AgencyPartnerPayoutProfile,
    AgencyPartnerReferral,
)
from app.models.user import Organization, User
from app.repositories.email_ledger import normalize_email
from app.schemas.partner import (
    AdminAgencyPartnerEmailCounts,
    AdminAgencyPartnerOverviewResponse,
    AdminAgencyPartnerPendingActions,
    AdminPartnerAccountSummary,
    AdminPartnerApplicationDetailResponse,
    AdminPartnerAuditEventItem,
    AdminPartnerDirectoryItem,
    AdminPartnerDirectoryListResponse,
    AdminPartnerInvitationPreviewResponse,
    AdminPartnerInvitationSummary,
    AdminPartnerInvitationTestSendResponse,
    AdminPartnerInviteActionResponse,
    AdminPartnerProgramSettingsResponse,
    AdminPartnerAccountStatusUpdateResponse,
    PartnerChecklistItem,
    PartnerCommissionStructure,
    PartnerDashboardResponse,
    PartnerInvitationAcceptResponse,
    PartnerInvitationValidateResponse,
    PartnerMeResponse,
    PartnerProfileResponse,
    PartnerReferralMetrics,
    PartnerUpcomingCapability,
)
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_or_create_user
from app.services.email_dispatch_service import EmailDispatchService
from app.services.email_providers.base import redact_email_address
from app.services.email_routing import resolve_sender_identity
from app.services.email_templates import render_partner_invitation_email
from app.services.partner_application_service import _build_admin_application_detail

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def normalize_partner_email(email: str) -> str:
    return (email or "").strip().lower()


def _partner_invitation_hmac_key() -> bytes:
    return hashlib.sha256(
        b"sitesecura-partner-invitation-v1:" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def hash_partner_invitation_token(raw_token: str) -> str:
    """Computes a domain-separated HMAC-SHA256 digest of a raw partner invitation token."""
    clean = (raw_token or "").strip()
    return hmac.new(_partner_invitation_hmac_key(), clean.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_partner_invitation_token_pair() -> Tuple[str, str]:
    """Generates (raw_token, token_hash); raw_token is never stored in DB or returned in API JSON."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_partner_invitation_token(raw_token)


def _partner_invitation_seal_key() -> bytes:
    return hashlib.sha256(
        b"sitesecura-partner-invitation-seal-v1:" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def seal_partner_invitation_token(raw_token: str) -> str:
    """
    Encrypts + authenticates a transient partner invitation token for queue handoff so
    plaintext tokens are never written inside email_deliveries metadata.
    """
    key = _partner_invitation_seal_key()
    nonce = secrets.token_bytes(16)
    plaintext = raw_token.encode("utf-8")
    pad = hashlib.sha256(key + nonce + b":enc").digest()
    while len(pad) < len(plaintext):
        pad += hashlib.sha256(key + nonce + pad[-16:]).digest()
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, pad[: len(plaintext)]))
    tag = hmac.new(key, b"partner-seal-v1:" + nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def unseal_partner_invitation_token(sealed: str) -> str:
    """Decrypts and authenticates a transient sealed partner invitation token in memory."""
    key = _partner_invitation_seal_key()
    raw = base64.urlsafe_b64decode(sealed.encode("ascii"))
    if len(raw) < 49:
        raise ValueError("Malformed sealed partner invitation token.")
    nonce, tag, ciphertext = raw[:16], raw[16:48], raw[48:]
    expected_tag = hmac.new(key, b"partner-seal-v1:" + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid sealed partner invitation token signature.")
    pad = hashlib.sha256(key + nonce + b":enc").digest()
    while len(pad) < len(ciphertext):
        pad += hashlib.sha256(key + nonce + pad[-16:]).digest()
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, pad[: len(ciphertext)]))
    return plaintext.decode("utf-8")


def build_partner_accept_invitation_url(raw_token: str) -> str:
    """Builds the canonical partner invitation acceptance URL keeping the token in the URL fragment."""
    base = get_email_app_base_url()
    return f"{base}/partner/accept-invitation#token={quote(raw_token, safe='')}"


async def _generate_unique_partner_reference(db: AsyncSession, now: datetime) -> str:
    year = now.year
    for _ in range(5):
        candidate = f"PART-{year}-{secrets.token_hex(4).upper()}"
        exists = (
            await db.execute(
                select(AgencyPartner.id).where(AgencyPartner.partner_reference == candidate)
            )
        ).scalar_one_or_none()
        if exists is None:
            return candidate
    raise HTTPException(
        status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail={"error": {"code": "PARTNER_REFERENCE_GENERATION_FAILED", "message": "Unable to assign partner reference."}},
    )


def _to_partner_summary(partner: Optional[AgencyPartner]) -> Optional[AdminPartnerAccountSummary]:
    if partner is None:
        return None
    return AdminPartnerAccountSummary(
        id=partner.id,
        partner_reference=partner.partner_reference,
        status=partner.status,  # type: ignore[arg-type]
        activated_at=partner.activated_at,
        created_at=partner.created_at,
    )


def _to_invitation_summary(inv: AgencyPartnerInvitation, now: datetime) -> AdminPartnerInvitationSummary:
    is_expired = inv.status == "expired" or (
        inv.status == "pending" and _ensure_utc(inv.expires_at) <= now
    )
    return AdminPartnerInvitationSummary(
        id=inv.id,
        status=inv.status,  # type: ignore[arg-type]
        invited_email=inv.invited_email,
        expires_at=inv.expires_at,
        accepted_at=inv.accepted_at,
        revoked_at=inv.revoked_at,
        resend_count=int(inv.resend_count or 0),
        last_sent_at=inv.last_sent_at,
        created_at=inv.created_at,
        is_expired=is_expired,
    )


def _dispatch_partner_invitation_email_safe(
    *,
    invitation: AgencyPartnerInvitation,
    full_name: str,
    application_reference: str,
    raw_token: str,
    business_name: Optional[str] = None,
    applicant_email: Optional[str] = None,
) -> Literal["queued", "deferred"]:
    """
    Dispatches the secure partner invitation email strictly AFTER transaction commit.
    Seals raw_token at rest inside queue metadata so plaintext tokens never touch email_deliveries.
    """
    sync_db = None
    enqueued = False
    expires_label = _ensure_utc(invitation.expires_at).strftime("%Y-%m-%d %H:%M UTC")
    try:
        sync_db = get_sync_db()
        event_key = f"partner_inv:{invitation.id}:v{int(invitation.resend_count or 0)}"
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=invitation.invited_email,
            subject="You're Invited to Join the SiteSecura Agency Partner Program",
            text_content=(
                f"Hello {full_name},\n\n"
                "Your application to the SiteSecura Agency Partner Program has been approved.\n\n"
                f"Application Reference: {application_reference}\n"
                f"Invitation Valid Until: {expires_label}\n\n"
                "Use the secure invitation link in this email to connect your verified SiteSecura "
                "account and activate your partner workspace."
            ),
            category="support",
            scope="partner_invitation",
            event_key=event_key,
            template_id="partner_invitation",
            template_context={
                "full_name": full_name,
                "business_name": business_name or "",
                "applicant_email": applicant_email or invitation.invited_email,
                "support_email": settings.EMAIL_REPLY_TO or "support@sitesecura.com",
                "application_reference": application_reference,
                "expires_at": expires_label,
                "invitation_id": str(invitation.id),
                "sealed_partner_invite_token": seal_partner_invitation_token(raw_token),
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
            "email_metric=partner_invitation_dispatch_failed invitation_id=%s recipient=%s error_type=%s",
            invitation.id,
            redact_email_address(invitation.invited_email),
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()

    return "queued" if enqueued else "deferred"


def _dispatch_partner_activation_email_safe(
    *,
    partner_reference: str,
    business_name: str,
    full_name: str,
    recipient_email: str,
    user_id: uuid.UUID,
    organization_id: Optional[uuid.UUID],
) -> Literal["queued", "deferred"]:
    """Dispatches partner activation confirmation email strictly AFTER activation transaction commits."""
    sync_db = None
    enqueued = False
    try:
        sync_db = get_sync_db()
        res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=recipient_email,
            subject="Your SiteSecura Partner Account Is Active",
            text_content=(
                f"Hello {full_name},\n\n"
                f"Your SiteSecura Agency Partner account ({partner_reference}) for {business_name} is now active.\n\n"
                "You can now access your dedicated SiteSecura Partner Dashboard."
            ),
            category="support",
            scope="partner_activation_confirmation",
            event_key=f"partner_active:{partner_reference}",
            template_id="partner_activation_confirmation",
            template_context={
                "full_name": full_name,
                "business_name": business_name,
                "partner_reference": partner_reference,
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
            "email_metric=partner_activation_dispatch_failed partner_reference=%s recipient=%s error_type=%s",
            partner_reference,
            redact_email_address(recipient_email),
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()

    return "queued" if enqueued else "deferred"


async def invite_approved_partner_application(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerInviteActionResponse:
    """
    Creates an invited partner profile (if absent) and a single-use cryptographic invitation
    for an approved AgencyPartnerApplication, then dispatches the invitation email post-commit.
    Does NOT activate the partner profile.
    """
    app_stmt = select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        app_stmt = app_stmt.with_for_update()

    application = (await db.execute(app_stmt)).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PARTNER_APPLICATION_NOT_FOUND", "message": "Partner application not found."}},
        )

    if application.status != "approved":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "APPLICATION_NOT_APPROVED",
                    "message": "Only approved partner applications can be invited to activate a partner account.",
                }
            },
        )

    partner_stmt = select(AgencyPartner).where(AgencyPartner.application_id == application.id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        partner_stmt = partner_stmt.with_for_update()
    partner = (await db.execute(partner_stmt)).scalar_one_or_none()

    if partner is not None:
        if partner.status == "active":
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "PARTNER_ALREADY_ACTIVE",
                        "message": "This partner application already has an active partner profile.",
                    }
                },
            )
        if partner.status in ("suspended", "deactivated"):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "PARTNER_NOT_ELIGIBLE",
                        "message": f"Partner profile cannot be invited while status is '{partner.status}'.",
                    }
                },
            )

    now = _utc_now()

    # Mark any previously pending expired invitations as expired before creating a new one
    pending_list = (
        await db.execute(
            select(AgencyPartnerInvitation).where(
                AgencyPartnerInvitation.application_id == application.id,
                AgencyPartnerInvitation.status == "pending",
            )
        )
    ).scalars().all()

    for existing_inv in pending_list:
        if _ensure_utc(existing_inv.expires_at) <= now:
            existing_inv.status = "expired"
            existing_inv.updated_at = now
        else:
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVITATION_ALREADY_PENDING",
                        "message": "A valid partner invitation is already pending. Use Resend Invitation to rotate and resend it.",
                    }
                },
            )

    if partner is None:
        partner_ref = await _generate_unique_partner_reference(db, now)
        partner = AgencyPartner(
            partner_reference=partner_ref,
            application_id=application.id,
            user_id=None,
            status="invited",
            activated_at=None,
        )
        db.add(partner)
        await db.flush()

    raw_token, token_hash = generate_partner_invitation_token_pair()
    expires_at = now + timedelta(hours=int(settings.PARTNER_INVITATION_EXPIRY_HOURS))
    invited_email = normalize_partner_email(application.business_email)

    invitation = AgencyPartnerInvitation(
        application_id=application.id,
        partner_id=partner.id,
        invited_email=invited_email,
        token_hash=token_hash,
        status="pending",
        expires_at=expires_at,
        created_by_admin_id=admin_user.id,
        resend_count=0,
        last_sent_at=now,
    )
    db.add(invitation)
    await db.flush()

    await record_audit_event(
        db=db,
        action="PARTNER_INVITATION_CREATED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "partner_reference": partner.partner_reference,
            "invitation_id": str(invitation.id),
            "invited_email_domain": invited_email.split("@", 1)[1] if "@" in invited_email else "",
            "expires_at": expires_at.isoformat(),
        },
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "INVITATION_CONFLICT",
                    "message": "A concurrent partner invitation already exists for this application.",
                }
            },
        ) from exc

    await db.refresh(invitation)
    await db.refresh(partner)

    email_status = _dispatch_partner_invitation_email_safe(
        invitation=invitation,
        full_name=application.full_name,
        application_reference=application.application_reference,
        raw_token=raw_token,
        business_name=application.business_name,
        applicant_email=application.business_email,
    )

    detail = await _build_admin_application_detail(db, application)
    return AdminPartnerInviteActionResponse(
        application=detail,
        invitation=_to_invitation_summary(invitation, _utc_now()),
        partner=_to_partner_summary(partner),
        email_status=email_status,
        message="Partner invitation created and queued for delivery.",
    )


async def resend_partner_invitation(
    db: AsyncSession,
    *,
    invitation_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerInviteActionResponse:
    """
    Rotates the invitation token, extends expiry, enforces resend cooldown for active invitations,
    prevents multiple valid tokens from existing simultaneously, and dispatches a fresh email post-commit.
    """
    inv_stmt = select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.id == invitation_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        inv_stmt = inv_stmt.with_for_update()

    invitation = (await db.execute(inv_stmt)).scalar_one_or_none()
    if invitation is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PARTNER_INVITATION_NOT_FOUND", "message": "Partner invitation not found."}},
        )

    if invitation.status == "accepted":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "This invitation has already been accepted."}},
        )
    if invitation.status == "revoked":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_REVOKED", "message": "Revoked invitations cannot be resent. Send a new invitation instead."}},
        )

    app_stmt = select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == invitation.application_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        app_stmt = app_stmt.with_for_update()
    application = (await db.execute(app_stmt)).scalar_one_or_none()
    if application is None or application.status != "approved":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "APPLICATION_NOT_APPROVED", "message": "Only approved applications can receive partner invitations."}},
        )

    partner_stmt = select(AgencyPartner).where(AgencyPartner.application_id == application.id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        partner_stmt = partner_stmt.with_for_update()
    partner = (await db.execute(partner_stmt)).scalar_one_or_none()
    if partner is not None and partner.status in ("active", "suspended", "deactivated"):
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "PARTNER_NOT_ELIGIBLE", "message": f"Partner account is already '{partner.status}'."}},
        )

    now = _utc_now()
    is_expired = invitation.status == "expired" or _ensure_utc(invitation.expires_at) <= now

    # Enforce cooldown only while an unexpired invitation was recently sent
    if not is_expired and invitation.last_sent_at is not None:
        elapsed = (now - _ensure_utc(invitation.last_sent_at)).total_seconds()
        cooldown = int(settings.PARTNER_INVITATION_RESEND_COOLDOWN_SECONDS)
        if elapsed < cooldown:
            retry_after = max(1, int(cooldown - elapsed))
            raise HTTPException(
                status_code=http_status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "error": {
                        "code": "RESEND_COOLDOWN_ACTIVE",
                        "message": f"Invitation was recently sent. Please wait {retry_after} seconds before resending.",
                    }
                },
            )

    raw_token, new_hash = generate_partner_invitation_token_pair()
    new_expires = now + timedelta(hours=int(settings.PARTNER_INVITATION_EXPIRY_HOURS))
    new_resend_count = int(invitation.resend_count or 0) + 1

    upd_inv = await db.execute(
        update(AgencyPartnerInvitation)
        .where(
            AgencyPartnerInvitation.id == invitation.id,
            AgencyPartnerInvitation.status.in_(("pending", "expired")),
        )
        .values(
            token_hash=new_hash,
            status="pending",
            expires_at=new_expires,
            resend_count=new_resend_count,
            last_sent_at=now,
            updated_at=now,
        )
    )
    if (upd_inv.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_CONFLICT", "message": "Invitation status changed concurrently."}},
        )

    await record_audit_event(
        db=db,
        action="PARTNER_INVITATION_RESENT",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "invitation_id": str(invitation.id),
            "resend_count": new_resend_count,
            "expires_at": new_expires.isoformat(),
        },
    )

    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_CONFLICT", "message": "Another active invitation already exists for this application."}},
        ) from exc

    await db.refresh(invitation)

    email_status = _dispatch_partner_invitation_email_safe(
        invitation=invitation,
        full_name=application.full_name,
        application_reference=application.application_reference,
        raw_token=raw_token,
        business_name=application.business_name,
        applicant_email=application.business_email,
    )

    detail = await _build_admin_application_detail(db, application)
    return AdminPartnerInviteActionResponse(
        application=detail,
        invitation=_to_invitation_summary(invitation, _utc_now()),
        partner=_to_partner_summary(partner),
        email_status=email_status,
        message="Partner invitation rotated and resent.",
    )


async def revoke_partner_invitation(
    db: AsyncSession,
    *,
    invitation_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerInviteActionResponse:
    """Revokes a pending partner invitation cleanly so the token can never be accepted."""
    inv_stmt = select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.id == invitation_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        inv_stmt = inv_stmt.with_for_update()

    invitation = (await db.execute(inv_stmt)).scalar_one_or_none()
    if invitation is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PARTNER_INVITATION_NOT_FOUND", "message": "Partner invitation not found."}},
        )

    if invitation.status == "accepted":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "Accepted invitations cannot be revoked."}},
        )
    if invitation.status == "revoked":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_REVOKED", "message": "This invitation has already been revoked."}},
        )

    now = _utc_now()
    upd_rev = await db.execute(
        update(AgencyPartnerInvitation)
        .where(
            AgencyPartnerInvitation.id == invitation.id,
            AgencyPartnerInvitation.status.in_(("pending", "expired")),
        )
        .values(status="revoked", revoked_at=now, updated_at=now)
    )
    if (upd_rev.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_CONFLICT", "message": "Invitation state changed concurrently."}},
        )

    application = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == invitation.application_id)
        )
    ).scalar_one()
    partner = (
        await db.execute(
            select(AgencyPartner).where(AgencyPartner.application_id == application.id)
        )
    ).scalar_one_or_none()

    await record_audit_event(
        db=db,
        action="PARTNER_INVITATION_REVOKED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "invitation_id": str(invitation.id),
        },
    )

    await db.commit()
    await db.refresh(invitation)

    detail = await _build_admin_application_detail(db, application)
    return AdminPartnerInviteActionResponse(
        application=detail,
        invitation=_to_invitation_summary(invitation, now),
        partner=_to_partner_summary(partner),
        email_status="skipped",
        message="Partner invitation has been revoked.",
    )


async def validate_partner_invitation_token(
    db: AsyncSession,
    *,
    raw_token: str,
) -> PartnerInvitationValidateResponse:
    """
    Validates a partner invitation token without revealing whether arbitrary emails or user accounts exist.
    """
    computed_hash = hash_partner_invitation_token(raw_token)
    invitation = (
        await db.execute(
            select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.token_hash == computed_hash)
        )
    ).scalar_one_or_none()

    if not invitation or not hmac.compare_digest(invitation.token_hash, computed_hash):
        return PartnerInvitationValidateResponse(
            valid=False,
            status="invalid",
            message="This invitation link is invalid or unrecognized.",
        )

    if invitation.status == "revoked":
        return PartnerInvitationValidateResponse(
            valid=False,
            status="revoked",
            message="This partner invitation has been revoked.",
        )

    if invitation.status == "accepted":
        return PartnerInvitationValidateResponse(
            valid=False,
            status="accepted",
            message="This partner invitation has already been accepted.",
        )

    now = _utc_now()
    if invitation.status == "expired" or _ensure_utc(invitation.expires_at) <= now:
        if invitation.status == "pending":
            await db.execute(
                update(AgencyPartnerInvitation)
                .where(
                    AgencyPartnerInvitation.id == invitation.id,
                    AgencyPartnerInvitation.status == "pending",
                )
                .values(status="expired", updated_at=now)
            )
            await db.commit()
        return PartnerInvitationValidateResponse(
            valid=False,
            status="expired",
            message="This partner invitation has expired. Please contact SiteSecura to request a new invitation.",
        )

    application = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == invitation.application_id)
        )
    ).scalar_one_or_none()
    partner = (
        await db.execute(
            select(AgencyPartner).where(AgencyPartner.application_id == invitation.application_id)
        )
    ).scalar_one_or_none()

    if application is None or application.status != "approved" or (
        partner is not None and partner.status in ("active", "suspended", "deactivated")
    ):
        return PartnerInvitationValidateResponse(
            valid=False,
            status="unavailable",
            message="This partner invitation is no longer available for activation.",
        )

    return PartnerInvitationValidateResponse(
        valid=True,
        status="pending",
        message="Valid invitation ready for verified partner account activation.",
        business_name=application.business_name,
        application_reference=application.application_reference,
        invited_email=invitation.invited_email,
        expires_at=_ensure_utc(invitation.expires_at),
    )


async def accept_partner_invitation(
    db: AsyncSession,
    *,
    raw_token: str,
    token_data: Dict[str, Any],
) -> PartnerInvitationAcceptResponse:
    """
    Atomically verifies the authenticated user's verified email matches the invited business email,
    claims the single-use invitation, and activates a dedicated AgencyPartner profile in one transaction.
    Dispatches confirmation email strictly after commit.
    """
    if not token_data or not token_data.get("uid"):
        raise HTTPException(
            status_code=http_status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "AUTHENTICATION_REQUIRED", "message": "Authentication is required to accept a partner invitation."}},
        )

    if not token_data.get("email_verified", False):
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "EMAIL_VERIFICATION_REQUIRED",
                    "message": "Please verify your email address before accepting your partner invitation.",
                }
            },
        )

    computed_hash = hash_partner_invitation_token(raw_token)
    inv_stmt = select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.token_hash == computed_hash)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        inv_stmt = inv_stmt.with_for_update()

    invitation = (await db.execute(inv_stmt)).scalar_one_or_none()
    if not invitation or not hmac.compare_digest(invitation.token_hash, computed_hash):
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INVALID_INVITATION_TOKEN", "message": "Invitation token is invalid or unrecognized."}},
        )

    if invitation.status == "revoked":
        raise HTTPException(
            status_code=http_status.HTTP_410_GONE,
            detail={"error": {"code": "INVITATION_REVOKED", "message": "This partner invitation has been revoked."}},
        )
    if invitation.status == "accepted":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "This partner invitation has already been accepted."}},
        )

    now = _utc_now()
    if invitation.status == "expired" or _ensure_utc(invitation.expires_at) <= now:
        if invitation.status == "pending":
            await db.execute(
                update(AgencyPartnerInvitation)
                .where(
                    AgencyPartnerInvitation.id == invitation.id,
                    AgencyPartnerInvitation.status == "pending",
                )
                .values(status="expired", updated_at=now)
            )
            await db.commit()
        raise HTTPException(
            status_code=http_status.HTTP_410_GONE,
            detail={"error": {"code": "INVITATION_EXPIRED", "message": "This partner invitation has expired."}},
        )

    token_email_norm = normalize_partner_email(token_data.get("email") or "")
    invited_email = normalize_partner_email(invitation.invited_email)
    if not token_email_norm or token_email_norm != invited_email:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "INVITATION_EMAIL_MISMATCH",
                    "message": "This invitation was sent to a different email address. Please sign in using the invited business email.",
                }
            },
        )

    user, current_org = await get_or_create_user(db, token_data)
    if not user.is_active:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "ACCOUNT_DISABLED", "message": "This user account has been disabled."}},
        )

    if normalize_partner_email(user.email) != token_email_norm:
        user.email = token_email_norm
        user.updated_at = now
        await db.flush()

    auth_email = normalize_partner_email(user.email)
    if auth_email != invited_email:
        raise HTTPException(
            status_code=http_status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "INVITATION_EMAIL_MISMATCH",
                    "message": "This invitation was sent to a different email address. Please sign in using the invited business email.",
                }
            },
        )

    app_stmt = select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == invitation.application_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        app_stmt = app_stmt.with_for_update()
    application = (await db.execute(app_stmt)).scalar_one_or_none()
    if application is None or application.status != "approved":
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "APPLICATION_NOT_APPROVED", "message": "The linked partner application is not in an approved state."}},
        )

    # Ensure authenticated user is not already linked to another partner profile
    existing_user_partner = (
        await db.execute(
            select(AgencyPartner).where(AgencyPartner.user_id == user.id)
        )
    ).scalar_one_or_none()
    if existing_user_partner is not None and existing_user_partner.application_id != application.id:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "USER_ALREADY_LINKED_TO_PARTNER",
                    "message": "This SiteSecura account is already linked to another partner profile.",
                }
            },
        )

    partner_stmt = select(AgencyPartner).where(AgencyPartner.application_id == application.id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        partner_stmt = partner_stmt.with_for_update()
    partner = (await db.execute(partner_stmt)).scalar_one_or_none()

    if partner is not None:
        if partner.status in ("suspended", "deactivated"):
            raise HTTPException(
                status_code=http_status.HTTP_403_FORBIDDEN,
                detail={
                    "error": {
                        "code": "PARTNER_NOT_ELIGIBLE",
                        "message": f"Partner profile cannot be activated while status is '{partner.status}'.",
                    }
                },
            )
        if partner.status == "active":
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "PARTNER_ALREADY_ACTIVE",
                        "message": "This partner profile is already active.",
                    }
                },
            )

    # Atomic single-use claim guards concurrent replays across PostgreSQL and SQLite
    claim_res = await db.execute(
        update(AgencyPartnerInvitation)
        .where(
            and_(
                AgencyPartnerInvitation.id == invitation.id,
                AgencyPartnerInvitation.status == "pending",
            )
        )
        .values(
            status="accepted",
            accepted_at=now,
            updated_at=now,
        )
    )
    if (claim_res.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "INVITATION_ALREADY_ACCEPTED",
                    "message": "This partner invitation has already been processed.",
                }
            },
        )

    if partner is None:
        partner_ref = await _generate_unique_partner_reference(db, now)
        partner = AgencyPartner(
            partner_reference=partner_ref,
            application_id=application.id,
            user_id=user.id,
            status="active",
            activated_at=now,
        )
        db.add(partner)
    else:
        act_res = await db.execute(
            update(AgencyPartner)
            .where(
                and_(
                    AgencyPartner.id == partner.id,
                    AgencyPartner.status == "invited",
                )
            )
            .values(
                user_id=user.id,
                status="active",
                activated_at=now,
                updated_at=now,
            )
        )
        if (act_res.rowcount or 0) != 1:
            await db.rollback()
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={"error": {"code": "PARTNER_ALREADY_ACTIVE", "message": "Partner account activation conflicted with a concurrent request."}},
            )

    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "PARTNER_ACTIVATION_CONFLICT", "message": "Unable to link partner account due to an existing linkage."}},
        ) from exc

    partner_id = partner.id
    db.expire(partner)
    refreshed_partner = (
        await db.execute(select(AgencyPartner).where(AgencyPartner.id == partner_id))
    ).scalar_one()

    partner_ref_val = refreshed_partner.partner_reference
    activated_at_val = refreshed_partner.activated_at or now
    business_name_val = application.business_name
    full_name_val = application.full_name
    app_ref_val = application.application_reference
    user_id_val = user.id
    user_email_val = user.email
    org_id_val = current_org.id if current_org else None

    await record_audit_event(
        db=db,
        action="PARTNER_INVITATION_ACCEPTED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=org_id_val,
        user_id=user_id_val,
        entity_id=app_ref_val,
        metadata={
            "application_reference": app_ref_val,
            "partner_reference": partner_ref_val,
            "invitation_id": str(invitation.id),
            "partner_status": "active",
        },
    )

    await db.commit()

    email_status = _dispatch_partner_activation_email_safe(
        partner_reference=partner_ref_val,
        business_name=business_name_val,
        full_name=full_name_val,
        recipient_email=user_email_val,
        user_id=user_id_val,
        organization_id=org_id_val,
    )

    return PartnerInvitationAcceptResponse(
        partner_reference=partner_ref_val,
        status="active",
        business_name=business_name_val,
        application_reference=app_ref_val,
        activated_at=activated_at_val,
        activation_email_status=email_status,
        message="Your SiteSecura Agency Partner account is now active.",
    )


def build_partner_me_response(
    *,
    user: User,
    partner: AgencyPartner,
    application: AgencyPartnerApplication,
) -> PartnerMeResponse:
    return PartnerMeResponse(
        partner_reference=partner.partner_reference,
        status=partner.status,  # type: ignore[arg-type]
        activated_at=partner.activated_at or partner.created_at,
        business_name=application.business_name,
        application_reference=application.application_reference,
        user_email=user.email,
        user_name=user.name,
    )


def build_partner_dashboard_response(
    *,
    partner: AgencyPartner,
    application: AgencyPartnerApplication,
    referral_metrics: Optional[PartnerReferralMetrics] = None,
    payout_profile_submitted: bool = False,
    payout_profile_verified: bool = False,
) -> PartnerDashboardResponse:
    is_approved = application.status == "approved"
    is_active = partner.status == "active"
    metrics = referral_metrics or PartnerReferralMetrics()
    total_referrals = int(metrics.total or 0)
    has_submitted_referral = total_referrals > 0
    return PartnerDashboardResponse(
        partner_reference=partner.partner_reference,
        status="active",
        activated_at=partner.activated_at or partner.created_at,
        application_reference=application.application_reference,
        business_name=application.business_name,
        full_name=application.full_name,
        referral_metrics=metrics,
        commission_structure=PartnerCommissionStructure(
            first_eligible_payment_percent=50,
            recurring_eligible_payment_percent=20,
            duration_note="20% recurring commission applies for the lifetime of the eligible referred subscription.",
            eligibility_note="Commission eligibility is subject to verified customer attribution, eligible subscription revenue excluding applicable taxes, and the partner program terms.",
        ),
        onboarding_checklist=[
            PartnerChecklistItem(
                key="application_approved",
                label="Application approved",
                completed=is_approved,
                detail=f"Application {application.application_reference} approved by SiteSecura Admin.",
            ),
            PartnerChecklistItem(
                key="account_activated",
                label="Partner account activated",
                completed=is_active,
                detail=f"Partner profile {partner.partner_reference} activated for your verified account.",
            ),
            PartnerChecklistItem(
                key="payout_profile_submitted",
                label="Payout profile submitted",
                completed=payout_profile_submitted,
                detail=(
                    "Active payout destination recorded for commission settlement."
                    if payout_profile_submitted
                    else "Add your Bank Transfer or UPI payout details in Payout Profile."
                ),
            ),
            PartnerChecklistItem(
                key="payout_profile_verified",
                label="Payout details verified",
                completed=payout_profile_verified,
                detail=(
                    "Your payout details are verified by SiteSecura Admin."
                    if payout_profile_verified
                    else "Awaiting SiteSecura Admin verification of your submitted payout details."
                ),
            ),
            PartnerChecklistItem(
                key="first_referral_submitted",
                label="First referral submitted",
                completed=has_submitted_referral,
                detail=(
                    f"{total_referrals} client referral(s) submitted from your partner portal."
                    if has_submitted_referral
                    else "Submit your first client referral from the Refer a Client workflow."
                ),
            ),
        ],
        upcoming_capabilities=[],
    )


async def get_partner_dashboard_data(
    db: AsyncSession,
    *,
    partner: AgencyPartner,
    application: AgencyPartnerApplication,
    referral_metrics: Optional[PartnerReferralMetrics] = None,
) -> PartnerDashboardResponse:
    active_profile_count = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerPayoutProfile.id)).where(
                    AgencyPartnerPayoutProfile.partner_id == partner.id,
                    AgencyPartnerPayoutProfile.is_active.is_(True),
                )
            )
        ).scalar()
        or 0
    )
    verified_profile_count = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerPayoutProfile.id)).where(
                    AgencyPartnerPayoutProfile.partner_id == partner.id,
                    AgencyPartnerPayoutProfile.is_active.is_(True),
                    AgencyPartnerPayoutProfile.verification_status == "verified",
                )
            )
        ).scalar()
        or 0
    )
    return build_partner_dashboard_response(
        partner=partner,
        application=application,
        referral_metrics=referral_metrics,
        payout_profile_submitted=active_profile_count > 0,
        payout_profile_verified=verified_profile_count > 0,
    )


def build_partner_profile_response(
    *,
    partner: AgencyPartner,
    application: AgencyPartnerApplication,
) -> PartnerProfileResponse:
    return PartnerProfileResponse(
        partner_reference=partner.partner_reference,
        status=partner.status,  # type: ignore[arg-type]
        activated_at=partner.activated_at or partner.created_at,
        application_reference=application.application_reference,
        business_name=application.business_name,
        full_name=application.full_name,
        business_email=application.business_email,
        phone_country_code=application.phone_country_code,
        phone_number=application.phone_number,
        country=application.country,
        website_url=application.website_url,
        business_type=application.business_type,
        city=application.city,
        region=application.region,
    )


# =========================================================================
# Phase 1M: Admin Agency Partner Center, Directory, Settings & Test Preview
# =========================================================================

_PARTNER_EMAIL_TEMPLATES: tuple[str, ...] = (
    "partner_application_ack",
    "partner_application_internal",
    "partner_application_approved",
    "partner_application_rejected",
    "partner_invitation",
    "partner_invitation_test",
    "partner_activation_confirmation",
    "partner_referral_customer_confirmation",
    "partner_referral_customer_confirmed",
    "partner_referral_attribution_approved",
    "partner_referral_outcome_update",
    "partner_referral_partner_status",
    "partner_commission_first",
    "partner_commission_recurring",
    "partner_commission_reversed",
    "partner_payout_profile_status",
    "partner_payout_under_review",
    "partner_payout_approved",
    "partner_payout_rejected",
    "partner_payout_processing",
    "partner_payout_paid",
    "partner_payout_failed",
)


async def _group_count_map(db: AsyncSession, model: Any, col: Any) -> Dict[str, int]:
    rows = (await db.execute(select(col, func.count(model.id)).group_by(col))).all()
    return {str(k): int(v or 0) for k, v in rows if k is not None}


async def get_admin_agency_partner_overview(
    db: AsyncSession,
) -> AdminAgencyPartnerOverviewResponse:
    """
    Aggregates real database metrics across applications, partner accounts, invitations,
    referrals, attributions, commissions, payout profiles, payouts, email deliveries,
    and recent partner audit events for /admin/agency-partners & /admin/agency-partners/analytics.
    """
    now = _utc_now()
    apps_by_status = await _group_count_map(db, AgencyPartnerApplication, AgencyPartnerApplication.status)
    partners_by_status = await _group_count_map(db, AgencyPartner, AgencyPartner.status)
    invs_by_status = await _group_count_map(db, AgencyPartnerInvitation, AgencyPartnerInvitation.status)
    refs_by_status = await _group_count_map(db, AgencyPartnerReferral, AgencyPartnerReferral.status)
    profiles_by_status = {
        str(k): int(v or 0)
        for k, v in (
            await db.execute(
                select(AgencyPartnerPayoutProfile.verification_status, func.count(AgencyPartnerPayoutProfile.id))
                .where(AgencyPartnerPayoutProfile.is_active.is_(True))
                .group_by(AgencyPartnerPayoutProfile.verification_status)
            )
        ).all()
        if k is not None
    }
    payouts_by_status = await _group_count_map(db, AgencyPartnerPayout, AgencyPartnerPayout.status)
    batches_by_status = await _group_count_map(db, AgencyPartnerPayoutBatch, AgencyPartnerPayoutBatch.status)

    active_attributions = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerAttribution.id)).where(
                    AgencyPartnerAttribution.status == "active"
                )
            )
        ).scalar()
        or 0
    )

    # Approved applications that do not yet have any pending or accepted invitation
    approved_app_ids = {
        row[0]
        for row in (
            await db.execute(
                select(AgencyPartnerApplication.id).where(AgencyPartnerApplication.status == "approved")
            )
        ).all()
    }
    apps_with_active_or_used_invite = {
        row[0]
        for row in (
            await db.execute(
                select(AgencyPartnerInvitation.application_id).where(
                    or_(
                        AgencyPartnerInvitation.status == "accepted",
                        and_(
                            AgencyPartnerInvitation.status == "pending",
                            AgencyPartnerInvitation.expires_at > now,
                        ),
                    )
                )
            )
        ).all()
    }
    approved_awaiting_invitation = len(approved_app_ids - apps_with_active_or_used_invite)

    active_pending_invs = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerInvitation.id)).where(
                    AgencyPartnerInvitation.status == "pending",
                    AgencyPartnerInvitation.expires_at > now,
                )
            )
        ).scalar()
        or 0
    )

    expired_or_revoked_invs = int(
        (
            await db.execute(
                select(func.count(AgencyPartnerInvitation.id)).where(
                    or_(
                        AgencyPartnerInvitation.status.in_(("expired", "revoked")),
                        and_(
                            AgencyPartnerInvitation.status == "pending",
                            AgencyPartnerInvitation.expires_at <= now,
                        ),
                    )
                )
            )
        ).scalar()
        or 0
    )

    # Currency-separated commissions & payouts
    commission_totals: Dict[str, int] = {}
    for curr, total_minor in (
        await db.execute(
            select(
                AgencyPartnerCommissionLedger.currency,
                func.coalesce(func.sum(AgencyPartnerCommissionLedger.commission_amount_minor), 0),
            )
            .where(AgencyPartnerCommissionLedger.status != "voided")
            .group_by(AgencyPartnerCommissionLedger.currency)
        )
    ).all():
        commission_totals[str(curr).upper()] = int(total_minor or 0)

    eligible_unsettled: Dict[str, int] = {}
    for curr, total_minor in (
        await db.execute(
            select(
                AgencyPartnerCommissionLedger.currency,
                func.coalesce(func.sum(AgencyPartnerCommissionLedger.commission_amount_minor), 0),
            )
            .where(AgencyPartnerCommissionLedger.status == "eligible")
            .group_by(AgencyPartnerCommissionLedger.currency)
        )
    ).all():
        eligible_unsettled[str(curr).upper()] = int(total_minor or 0)

    payout_paid: Dict[str, int] = {}
    for curr, total_minor in (
        await db.execute(
            select(
                AgencyPartnerPayout.currency,
                func.coalesce(func.sum(AgencyPartnerPayout.net_payout_amount_minor), 0),
            )
            .where(AgencyPartnerPayout.status == "paid")
            .group_by(AgencyPartnerPayout.currency)
        )
    ).all():
        payout_paid[str(curr).upper()] = int(total_minor or 0)

    email_status_rows = (
        await db.execute(
            select(EmailDelivery.status, func.count(EmailDelivery.id))
            .where(EmailDelivery.template_id.in_(_PARTNER_EMAIL_TEMPLATES))
            .group_by(EmailDelivery.status)
        )
    ).all()
    email_counts_map = {str(st): int(cnt or 0) for st, cnt in email_status_rows}
    email_counts = AdminAgencyPartnerEmailCounts(
        total=sum(email_counts_map.values()),
        queued_or_pending=email_counts_map.get("pending", 0) + email_counts_map.get("processing", 0),
        sent_or_delivered=email_counts_map.get("sent", 0) + email_counts_map.get("delivered", 0),
        failed_or_bounced=email_counts_map.get("failed", 0) + email_counts_map.get("bounced", 0) + email_counts_map.get("complained", 0),
    )

    # Recent audit events across partner entity types
    partner_audit_entities = (
        "AGENCY_PARTNER_APPLICATION",
        "AGENCY_PARTNER",
        "AGENCY_PARTNER_REFERRAL",
        "AGENCY_PARTNER_COMMISSION",
        "AGENCY_PARTNER_PAYOUT_PROFILE",
        "AGENCY_PARTNER_PAYOUT",
        "AGENCY_PARTNER_PAYOUT_BATCH",
    )
    audit_rows = (
        await db.execute(
            select(AuditLog)
            .where(AuditLog.entity_type.in_(partner_audit_entities))
            .order_by(desc(AuditLog.created_at))
            .limit(12)
        )
    ).scalars().all()
    actor_ids = {r.user_id for r in audit_rows if r.user_id is not None}
    actor_map: Dict[uuid.UUID, User] = {}
    if actor_ids:
        for u in (await db.execute(select(User).where(User.id.in_(actor_ids)))).scalars().all():
            actor_map[u.id] = u

    recent_activity = [
        AdminPartnerAuditEventItem(
            id=r.id,
            action=r.action,
            actor_id=r.user_id,
            actor_name=actor_map[r.user_id].name if r.user_id in actor_map else None,
            actor_email=actor_map[r.user_id].email if r.user_id in actor_map else None,
            metadata=r.metadata_json or {},
            created_at=r.created_at,
        )
        for r in audit_rows
    ]

    return AdminAgencyPartnerOverviewResponse(
        applications_total=sum(apps_by_status.values()),
        applications_by_status=apps_by_status,
        partners_total=sum(partners_by_status.values()),
        partners_by_status=partners_by_status,
        invitations_by_status=invs_by_status,
        referrals_total=sum(refs_by_status.values()),
        referrals_by_status=refs_by_status,
        active_attributions=active_attributions,
        payout_profiles_by_status=profiles_by_status,
        commission_totals_by_currency=commission_totals,
        eligible_unsettled_by_currency=eligible_unsettled,
        payout_paid_by_currency=payout_paid,
        payouts_by_status=payouts_by_status,
        payout_batches_by_status=batches_by_status,
        email_deliveries=email_counts,
        pending_actions=AdminAgencyPartnerPendingActions(
            pending_applications=apps_by_status.get("pending", 0),
            under_review_applications=apps_by_status.get("under_review", 0),
            approved_awaiting_invitation=approved_awaiting_invitation,
            pending_invitations=active_pending_invs,
            expired_or_revoked_invitations=expired_or_revoked_invs,
            referrals_awaiting_admin_review=refs_by_status.get("customer_confirmed", 0) + refs_by_status.get("under_review", 0),
            pending_payout_profiles=profiles_by_status.get("pending_review", 0),
            pending_payouts=payouts_by_status.get("pending_review", 0) + payouts_by_status.get("approved", 0) + payouts_by_status.get("processing", 0),
            draft_or_pending_batches=batches_by_status.get("draft", 0) + batches_by_status.get("pending_review", 0),
        ),
        recent_activity=recent_activity,
    )


async def list_admin_partners_directory(
    db: AsyncSession,
    *,
    search: Optional[str] = None,
    status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> AdminPartnerDirectoryListResponse:
    """Lists AgencyPartner accounts joined with application, linked user, referral, payout, and commission metrics."""
    clean_search = (search or "").strip()
    clean_status = (status or "").strip().lower() or None

    base_stmt = select(AgencyPartner, AgencyPartnerApplication).join(
        AgencyPartnerApplication, AgencyPartner.application_id == AgencyPartnerApplication.id
    )
    count_stmt = select(func.count(AgencyPartner.id)).join(
        AgencyPartnerApplication, AgencyPartner.application_id == AgencyPartnerApplication.id
    )

    filters = []
    if clean_status:
        filters.append(AgencyPartner.status == clean_status)
    if clean_search:
        like_pat = f"%{clean_search}%"
        filters.append(
            or_(
                AgencyPartner.partner_reference.ilike(like_pat),
                AgencyPartnerApplication.application_reference.ilike(like_pat),
                AgencyPartnerApplication.business_name.ilike(like_pat),
                AgencyPartnerApplication.full_name.ilike(like_pat),
                AgencyPartnerApplication.business_email.ilike(like_pat),
            )
        )

    if filters:
        base_stmt = base_stmt.where(and_(*filters))
        count_stmt = count_stmt.where(and_(*filters))

    total = int((await db.execute(count_stmt)).scalar() or 0)
    safe_page = max(1, page)
    safe_size = min(100, max(1, page_size))
    total_pages = max(1, (total + safe_size - 1) // safe_size)
    offset = (safe_page - 1) * safe_size

    rows = (
        await db.execute(
            base_stmt.order_by(desc(AgencyPartner.created_at)).offset(offset).limit(safe_size)
        )
    ).all()

    status_counts = await _group_count_map(db, AgencyPartner, AgencyPartner.status)

    partner_ids = [p.id for p, _ in rows]
    user_ids = [p.user_id for p, _ in rows if p.user_id is not None]

    user_email_map: Dict[uuid.UUID, str] = {}
    if user_ids:
        for u in (await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all():
            user_email_map[u.id] = u.email

    ref_counts: Dict[uuid.UUID, int] = {}
    attr_counts: Dict[uuid.UUID, int] = {}
    profile_status_map: Dict[uuid.UUID, str] = {}
    comm_map: Dict[uuid.UUID, Dict[str, int]] = {}

    if partner_ids:
        for pid, cnt in (
            await db.execute(
                select(AgencyPartnerReferral.partner_id, func.count(AgencyPartnerReferral.id))
                .where(AgencyPartnerReferral.partner_id.in_(partner_ids))
                .group_by(AgencyPartnerReferral.partner_id)
            )
        ).all():
            ref_counts[pid] = int(cnt or 0)

        for pid, cnt in (
            await db.execute(
                select(AgencyPartnerAttribution.partner_id, func.count(AgencyPartnerAttribution.id))
                .where(
                    AgencyPartnerAttribution.partner_id.in_(partner_ids),
                    AgencyPartnerAttribution.status == "active",
                )
                .group_by(AgencyPartnerAttribution.partner_id)
            )
        ).all():
            attr_counts[pid] = int(cnt or 0)

        for prof in (
            await db.execute(
                select(AgencyPartnerPayoutProfile)
                .where(
                    AgencyPartnerPayoutProfile.partner_id.in_(partner_ids),
                    AgencyPartnerPayoutProfile.is_active.is_(True),
                )
                .order_by(desc(AgencyPartnerPayoutProfile.is_default), desc(AgencyPartnerPayoutProfile.created_at))
            )
        ).scalars().all():
            # Verified takes precedence if a partner has multiple active profiles
            existing = profile_status_map.get(prof.partner_id)
            if existing != "verified":
                profile_status_map[prof.partner_id] = prof.verification_status

        for pid, curr, total_minor in (
            await db.execute(
                select(
                    AgencyPartnerCommissionLedger.partner_id,
                    AgencyPartnerCommissionLedger.currency,
                    func.coalesce(func.sum(AgencyPartnerCommissionLedger.commission_amount_minor), 0),
                )
                .where(
                    AgencyPartnerCommissionLedger.partner_id.in_(partner_ids),
                    AgencyPartnerCommissionLedger.status != "voided",
                )
                .group_by(AgencyPartnerCommissionLedger.partner_id, AgencyPartnerCommissionLedger.currency)
            )
        ).all():
            comm_map.setdefault(pid, {})[str(curr).upper()] = int(total_minor or 0)

    items = [
        AdminPartnerDirectoryItem(
            id=partner.id,
            partner_reference=partner.partner_reference,
            status=partner.status,  # type: ignore[arg-type]
            activated_at=partner.activated_at,
            created_at=partner.created_at,
            application_id=application.id,
            application_reference=application.application_reference,
            business_name=application.business_name,
            full_name=application.full_name,
            business_email=application.business_email,
            country=application.country,
            linked_user_id=partner.user_id,
            linked_user_email=user_email_map.get(partner.user_id) if partner.user_id else None,
            referral_count=ref_counts.get(partner.id, 0),
            active_attribution_count=attr_counts.get(partner.id, 0),
            payout_profile_status=profile_status_map.get(partner.id),
            commission_earned_minor_by_currency=comm_map.get(partner.id, {}),
        )
        for partner, application in rows
    ]

    return AdminPartnerDirectoryListResponse(
        items=items,
        total=total,
        page=safe_page,
        page_size=safe_size,
        total_pages=total_pages,
        status_counts=status_counts,
    )


def get_admin_partner_program_settings() -> AdminPartnerProgramSettingsResponse:
    """Returns read-only server-configured Agency Partner policies and email runtime health."""
    notes: List[str] = []
    hold_days = settings.get_valid_partner_commission_hold_days()
    inr_thresh = settings.get_valid_partner_payout_threshold_minor("inr")
    usd_thresh = settings.get_valid_partner_payout_threshold_minor("usd")

    if hold_days is None:
        notes.append(
            "PARTNER_COMMISSION_HOLD_DAYS is unset or invalid; payout batch creation and automatic hold promotion fail closed."
        )
    else:
        notes.append(
            f"Commission hold policy is active at {hold_days} days (UTC) before automatic promotion to eligible."
        )

    if inr_thresh is None or usd_thresh is None:
        notes.append(
            "One or both currency minimum payout thresholds (INR/USD) are unset or invalid; payout batch creation for unset currencies fails closed."
        )
    else:
        notes.append(
            f"Minimum payout thresholds enforced per currency: INR {inr_thresh / 100:,.2f} ({inr_thresh} paise), USD ${usd_thresh / 100:,.2f} ({usd_thresh} cents)."
        )

    if not (settings.PARTNER_PAYOUT_ENCRYPTION_KEY and str(settings.PARTNER_PAYOUT_ENCRYPTION_KEY).strip()):
        notes.append("PARTNER_PAYOUT_ENCRYPTION_KEY is not configured; payout detail encryption cannot persist new banking destinations.")

    return AdminPartnerProgramSettingsResponse(
        first_payment_commission_percent=50,
        recurring_payment_commission_percent=20,
        commission_eligibility_note="50% on first eligible subscription payment; 20% recurring for active attributed lifetime, excluding taxes/refunds.",
        invitation_expiry_hours=int(settings.PARTNER_INVITATION_EXPIRY_HOURS),
        invitation_resend_cooldown_seconds=int(settings.PARTNER_INVITATION_RESEND_COOLDOWN_SECONDS),
        referral_expiry_hours=int(settings.PARTNER_REFERRAL_EXPIRY_HOURS),
        referral_resend_cooldown_seconds=int(settings.PARTNER_REFERRAL_RESEND_COOLDOWN_SECONDS),
        payout_require_verified_profile=bool(settings.PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE),
        payout_encryption_configured=bool(
            settings.PARTNER_PAYOUT_ENCRYPTION_KEY and str(settings.PARTNER_PAYOUT_ENCRYPTION_KEY).strip()
        ),
        commission_hold_days=hold_days,
        payout_min_threshold_inr_paise=inr_thresh,
        payout_min_threshold_usd_cents=usd_thresh,
        email_provider=str(settings.EMAIL_PROVIDER),
        email_from=str(settings.EMAIL_FROM),
        email_reply_to=settings.EMAIL_REPLY_TO,
        email_app_url=str(settings.EMAIL_APP_URL),
        email_hash_secret_configured=bool(
            settings.EMAIL_HASH_SECRET and str(settings.EMAIL_HASH_SECRET).strip()
        ),
        policy_notes=notes,
    )


async def preview_partner_invitation_email_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
) -> AdminPartnerInvitationPreviewResponse:
    """
    Renders a safe, non-activating preview of the partner invitation email using the exact
    server template engine without creating or exposing any live invitation token.
    """
    application = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
        )
    ).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "PARTNER_APPLICATION_NOT_FOUND",
                    "message": "Partner application not found.",
                }
            },
        )

    app_url = get_email_app_base_url(settings)
    preview_cta_url = f"{app_url}/partner/accept-invitation#preview-only-non-activating"
    expires_preview = (
        _utc_now() + timedelta(hours=int(settings.PARTNER_INVITATION_EXPIRY_HOURS))
    ).strftime("%Y-%m-%d %H:%M UTC")
    support_email = settings.EMAIL_REPLY_TO or "support@sitesecura.com"

    subject, html_body, text_body = render_partner_invitation_email(
        full_name=application.full_name,
        application_reference=application.application_reference,
        expires_at=expires_preview,
        accept_url=preview_cta_url,
        business_name=application.business_name,
        applicant_email=application.business_email,
        support_email=support_email,
        is_test_preview=False,
    )
    sender = resolve_sender_identity(template_id="partner_invitation")

    return AdminPartnerInvitationPreviewResponse(
        application_id=application.id,
        application_reference=application.application_reference,
        applicant_name=application.full_name,
        applicant_email=application.business_email,
        business_name=application.business_name,
        application_status=application.status,  # type: ignore[arg-type]
        sender_from=sender.formatted_from,
        reply_to=sender.reply_to,
        email_provider=str(settings.EMAIL_PROVIDER),
        subject=subject,
        html_body=html_body,
        text_body=text_body,
        preview_cta_url=preview_cta_url,
        expires_at_preview=expires_preview,
        warning_banner=(
            "Safe Preview Only — Uses a non-activating sample link (#preview-only-non-activating). "
            "No live invitation token was generated, exposed, or emailed."
        ),
    )


async def send_partner_invitation_test_email_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
    recipient_email: Optional[str] = None,
) -> AdminPartnerInvitationTestSendResponse:
    """
    Sends a clearly labeled non-activating admin test preview of the partner invitation template.
    Never creates/modifies AgencyPartner or AgencyPartnerInvitation records and never bypasses the
    live partner_invitation pre-send guard.
    """
    application = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
        )
    ).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "PARTNER_APPLICATION_NOT_FOUND",
                    "message": "Partner application not found.",
                }
            },
        )

    raw_recipient = (recipient_email or admin_user.email or "").strip().lower()
    if not raw_recipient or "\r" in raw_recipient or "\n" in raw_recipient or "\x00" in raw_recipient:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_RECIPIENT", "message": "A valid recipient email address is required."}},
        )
    try:
        validated = _validate_email_addr(raw_recipient, check_deliverability=False)
        clean_recipient = validated.normalized.lower()
    except EmailNotValidError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_RECIPIENT", "message": f"Invalid recipient email: {exc}"}},
        ) from exc

    app_url = get_email_app_base_url(settings)
    test_cta_url = f"{app_url}/partner/accept-invitation#test-preview-non-activating"
    expires_preview = (
        _utc_now() + timedelta(hours=int(settings.PARTNER_INVITATION_EXPIRY_HOURS))
    ).strftime("%Y-%m-%d %H:%M UTC")
    support_email = settings.EMAIL_REPLY_TO or "support@sitesecura.com"
    correlation_id = f"invtest_{uuid.uuid4().hex[:12]}"

    subject, _, text_body = render_partner_invitation_email(
        full_name=application.full_name,
        application_reference=application.application_reference,
        expires_at=expires_preview,
        accept_url=test_cta_url,
        business_name=application.business_name,
        applicant_email=application.business_email,
        support_email=support_email,
        is_test_preview=True,
    )

    delivery_id: Optional[uuid.UUID] = None
    delivery_status = "pending"
    provider_name: Optional[str] = str(settings.EMAIL_PROVIDER)
    provider_msg_id: Optional[str] = None
    success = False

    sync_db = None
    try:
        sync_db = get_sync_db()
        dispatch_res = EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=clean_recipient,
            subject=subject,
            text_content=text_body,
            category="support",
            scope="partner_invitation_test",
            event_key=f"partner_inv_test:{application.application_reference}:{correlation_id}",
            template_id="partner_invitation_test",
            template_context={
                "full_name": application.full_name,
                "business_name": application.business_name,
                "applicant_email": application.business_email,
                "support_email": support_email,
                "application_reference": application.application_reference,
                "expires_at": expires_preview,
                "accept_url": test_cta_url,
                "is_test_preview": True,
            },
            commit=True,
        )
        delivery_id = getattr(dispatch_res, "delivery_id", None)
        if delivery_id is not None:
            from app.tasks.email_tasks import maybe_execute_local_delivery_without_worker

            maybe_execute_local_delivery_without_worker(sync_db, delivery_id)
        delivery_status = str(getattr(dispatch_res, "status", "pending") or "pending")
        success = bool(dispatch_res and (dispatch_res.enqueued or delivery_status in ("sent", "delivered", "pending", "processing")))
        if delivery_id is not None:
            ledger_row = (
                await db.execute(select(EmailDelivery).where(EmailDelivery.id == delivery_id))
            ).scalar_one_or_none()
            if ledger_row is not None:
                delivery_status = ledger_row.status
                provider_name = ledger_row.provider
                provider_msg_id = ledger_row.provider_message_id
    finally:
        if sync_db is not None:
            sync_db.close()

    await record_audit_event(
        db=db,
        action="PARTNER_INVITATION_TEST_EMAIL_SENT",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "recipient_domain": clean_recipient.split("@", 1)[1] if "@" in clean_recipient else "",
            "delivery_id": str(delivery_id) if delivery_id else None,
            "template_id": "partner_invitation_test",
            "status": delivery_status,
            "is_test_preview": True,
        },
    )
    await db.commit()

    return AdminPartnerInvitationTestSendResponse(
        success=success,
        delivery_id=delivery_id,
        status=delivery_status,
        provider=provider_name,
        provider_message_id=provider_msg_id,
        recipient_email=clean_recipient,
        subject=subject,
        message=f"Non-activating test invitation preview queued for {clean_recipient} (status: {delivery_status}).",
    )


async def _resolve_application_email_delivery(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    delivery_id: uuid.UUID,
) -> Tuple[AgencyPartnerApplication, EmailDelivery]:
    application = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
        )
    ).scalar_one_or_none()
    if application is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "PARTNER_APPLICATION_NOT_FOUND",
                    "message": "Partner application not found.",
                }
            },
        )

    delivery = (
        await db.execute(select(EmailDelivery).where(EmailDelivery.id == delivery_id))
    ).scalar_one_or_none()
    if delivery is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "EMAIL_DELIVERY_NOT_FOUND",
                    "message": "Email delivery record not found.",
                }
            },
        )

    # Verify strict ownership linkage between application and delivery record
    from app.repositories.email_ledger import compute_email_hmac_hash

    allowed_hashes = {compute_email_hmac_hash(normalize_email(application.business_email))}
    inv_rows = (
        await db.execute(
            select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.application_id == application.id)
        )
    ).scalars().all()
    for inv in inv_rows:
        allowed_hashes.add(compute_email_hmac_hash(normalize_email(inv.invited_email)))

    belongs = delivery.recipient_hash in allowed_hashes
    if not belongs and delivery.template_id == "partner_invitation_test":
        audit_match = (
            await db.execute(
                select(AuditLog)
                .where(
                    AuditLog.entity_type == "AGENCY_PARTNER_APPLICATION",
                    AuditLog.entity_id == application.application_reference,
                    AuditLog.action == "PARTNER_INVITATION_TEST_EMAIL_SENT",
                )
                .order_by(desc(AuditLog.created_at))
                .limit(20)
            )
        ).scalars().all()
        for row in audit_match:
            if str((row.metadata_json or {}).get("delivery_id") or "") == str(delivery.id):
                belongs = True
                break

    if not belongs:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "EMAIL_DELIVERY_NOT_FOUND",
                    "message": "Email delivery does not belong to this partner application.",
                }
            },
        )
    return application, delivery


async def retry_partner_email_delivery_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    delivery_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerApplicationDetailResponse:
    """
    Safely retries a stuck (`pending`) or failed (`failed`) EmailDelivery belonging to an
    application without creating duplicate invitations or duplicate provider sends for
    already-accepted/delivered messages.
    """
    application, delivery = await _resolve_application_email_delivery(
        db, application_id=application_id, delivery_id=delivery_id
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

    if delivery.template_id == "partner_invitation":
        dp = (delivery.metadata_json or {}).get("dispatch_payload") or {}
        tc = dp.get("template_context") or {}
        inv_id_raw = tc.get("invitation_id")
        inv_row = None
        if inv_id_raw:
            try:
                inv_row = (
                    await db.execute(
                        select(AgencyPartnerInvitation).where(
                            AgencyPartnerInvitation.id == uuid.UUID(str(inv_id_raw))
                        )
                    )
                ).scalar_one_or_none()
            except (ValueError, TypeError):
                inv_row = None
        now_utc = _utc_now()
        if (
            inv_row is None
            or inv_row.status != "pending"
            or _ensure_utc(inv_row.expires_at) <= now_utc
        ):
            raise HTTPException(
                status_code=http_status.HTTP_409_CONFLICT,
                detail={
                    "error": {
                        "code": "INVITATION_NOT_ACTIVE",
                        "message": "The associated partner invitation is no longer pending or has expired. Use Resend Invitation to issue a fresh invitation.",
                    }
                },
            )

    prev_status = delivery.status
    now_utc = _utc_now()
    if prev_status == "failed":
        delivery.status = "pending"
        delivery.scheduled_at = None
        delivery.updated_at = now_utc

    await record_audit_event(
        db=db,
        action="PARTNER_EMAIL_DELIVERY_RETRIED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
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
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
        )
    ).scalar_one()
    return await _build_admin_application_detail(db, refreshed)


async def sync_partner_email_delivery_status_admin(
    db: AsyncSession,
    *,
    application_id: uuid.UUID,
    delivery_id: uuid.UUID,
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerApplicationDetailResponse:
    """
    Queries Resend read-only for the authoritative event state (`sent`, `delivered`, `bounced`,
    `complained`, `failed`) of an existing provider_message_id and updates local ledger state.
    """
    application, delivery = await _resolve_application_email_delivery(
        db, application_id=application_id, delivery_id=delivery_id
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
        action="PARTNER_EMAIL_DELIVERY_SYNCED",
        entity_type="AGENCY_PARTNER_APPLICATION",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=application.application_reference,
        metadata={
            "application_reference": application.application_reference,
            "delivery_id": str(delivery.id),
            "provider_message_id": outcome.get("provider_message_id"),
            "last_event": outcome.get("last_event"),
            "updated": outcome.get("updated"),
        },
    )
    await db.commit()
    db.expire_all()
    refreshed = (
        await db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == application_id)
        )
    ).scalar_one()
    return await _build_admin_application_detail(db, refreshed)


_ALLOWED_PARTNER_ACCOUNT_TRANSITIONS: Dict[str, frozenset[str]] = {
    "active": frozenset({"suspended", "deactivated"}),
    "suspended": frozenset({"active", "deactivated"}),
    "deactivated": frozenset({"active"}),
    "invited": frozenset(),
}


async def update_partner_status_admin(
    db: AsyncSession,
    *,
    partner_id: uuid.UUID,
    target_status: str,
    reason: str,
    admin_notes: Optional[str],
    admin_user: User,
    admin_org_id: Optional[uuid.UUID],
) -> AdminPartnerAccountStatusUpdateResponse:
    """
    Safely transitions an AgencyPartner account status (active <-> suspended <-> deactivated)
    with row locking, conditional update, and audit logging. Preserves all financial history.
    """
    stmt = select(AgencyPartner).where(AgencyPartner.id == partner_id)
    if db.bind is not None and db.bind.dialect.name == "postgresql":
        stmt = stmt.with_for_update()

    partner = (await db.execute(stmt)).scalar_one_or_none()
    if partner is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PARTNER_NOT_FOUND", "message": "Partner account not found."}},
        )

    prev_status = partner.status
    clean_target = (target_status or "").strip().lower()
    if prev_status == clean_target:
        return AdminPartnerAccountStatusUpdateResponse(
            partner_id=partner.id,
            partner_reference=partner.partner_reference,
            previous_status=prev_status,  # type: ignore[arg-type]
            new_status=clean_target,  # type: ignore[arg-type]
            message=f"Partner {partner.partner_reference} is already '{clean_target}'.",
        )

    allowed = _ALLOWED_PARTNER_ACCOUNT_TRANSITIONS.get(prev_status, frozenset())
    if clean_target not in allowed:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "INVALID_PARTNER_STATUS_TRANSITION",
                    "message": f"Cannot transition partner account from '{prev_status}' to '{clean_target}'.",
                }
            },
        )

    now = _utc_now()
    upd = await db.execute(
        update(AgencyPartner)
        .where(AgencyPartner.id == partner.id, AgencyPartner.status == prev_status)
        .values(status=clean_target, updated_at=now)
    )
    if (upd.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail={"error": {"code": "PARTNER_STATUS_CONFLICT", "message": "Partner status changed concurrently."}},
        )

    await record_audit_event(
        db=db,
        action="ADMIN_PARTNER_STATUS_UPDATED",
        entity_type="AGENCY_PARTNER",
        organization_id=admin_org_id,
        user_id=admin_user.id,
        entity_id=partner.partner_reference,
        metadata={
            "partner_id": str(partner.id),
            "partner_reference": partner.partner_reference,
            "previous_status": prev_status,
            "new_status": clean_target,
            "reason": reason[:500],
            "has_admin_notes": bool(admin_notes and admin_notes.strip()),
        },
    )
    await db.commit()

    return AdminPartnerAccountStatusUpdateResponse(
        partner_id=partner.id,
        partner_reference=partner.partner_reference,
        previous_status=prev_status,  # type: ignore[arg-type]
        new_status=clean_target,  # type: ignore[arg-type]
        message=f"Partner {partner.partner_reference} updated from '{prev_status}' to '{clean_target}'.",
    )
