"""
SiteSecura - Secure Organization Invitation Service (EMAIL-6)
Manages cryptographic invitation tokens (hashed at rest via HMAC-SHA256),
strict tenant & privilege escalation controls, seat quotas, atomic single-use acceptance,
and post-commit EMAIL-3 team_invitation dispatch.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote

from fastapi import HTTPException, status
from sqlalchemy import func, select, update, desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import AuthContext
from app.core.config import settings
from app.core.permissions import get_plan_config, require_feature
from app.db.session import get_sync_db
from app.models.user import Organization, OrganizationInvitation, OrganizationMember, User
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_or_create_user
from app.services.email_dispatch_service import EmailDispatchService
from app.services.email_providers.base import redact_email_address
from app.services.entitlement_service import get_effective_plan

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def normalize_invite_email(email: str) -> str:
    return (email or "").strip().lower()


def _invitation_hmac_key() -> bytes:
    return hashlib.sha256(
        b"sitesecura-org-invitation-v1:" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def hash_invitation_token(raw_token: str) -> str:
    """Computes a domain-separated HMAC-SHA256 digest of a raw invitation token."""
    clean = (raw_token or "").strip()
    return hmac.new(_invitation_hmac_key(), clean.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_invitation_token_pair() -> Tuple[str, str]:
    """Generates (raw_token, token_hash); raw_token is never persisted or returned in API JSON."""
    raw_token = secrets.token_urlsafe(32)
    return raw_token, hash_invitation_token(raw_token)


def _invitation_seal_key() -> bytes:
    return hashlib.sha256(
        b"sitesecura-org-invitation-seal-v1:" + settings.SECRET_KEY.encode("utf-8")
    ).digest()


def seal_invitation_token(raw_token: str) -> str:
    """
    Encrypts + authenticates a transient invitation token for queue handoff so raw tokens
    are never persisted in plaintext inside email_deliveries metadata.
    """
    key = _invitation_seal_key()
    nonce = secrets.token_bytes(16)
    plaintext = raw_token.encode("utf-8")
    pad = hashlib.sha256(key + nonce + b":enc").digest()
    while len(pad) < len(plaintext):
        pad += hashlib.sha256(key + nonce + pad[-16:]).digest()
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, pad[: len(plaintext)]))
    tag = hmac.new(key, b"seal-v1:" + nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def unseal_invitation_token(sealed: str) -> str:
    """Decrypts and authenticates a transient sealed invitation token in worker memory."""
    key = _invitation_seal_key()
    raw = base64.urlsafe_b64decode(sealed.encode("ascii"))
    if len(raw) < 49:
        raise ValueError("Malformed sealed invitation token.")
    nonce, tag, ciphertext = raw[:16], raw[16:48], raw[48:]
    expected_tag = hmac.new(key, b"seal-v1:" + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Invalid sealed invitation token signature.")
    pad = hashlib.sha256(key + nonce + b":enc").digest()
    while len(pad) < len(ciphertext):
        pad += hashlib.sha256(key + nonce + pad[-16:]).digest()
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, pad[: len(ciphertext)]))
    return plaintext.decode("utf-8")


def build_accept_invite_url(raw_token: str) -> str:
    from app.core.config import get_email_app_base_url

    base = get_email_app_base_url()
    return f"{base}/accept-invite?token={quote(raw_token, safe='')}"


def dispatch_invitation_email_after_commit(
    *,
    invitation: OrganizationInvitation,
    organization_name: str,
    inviter_name: Optional[str],
    raw_token: str,
    invited_by_user_id: Optional[uuid.UUID] = None,
) -> None:
    """
    Dispatches EMAIL-3 team_invitation notification strictly after DB commit.
    Seals raw_token at rest inside queue metadata so plaintext tokens never touch email_deliveries.
    """
    sync_db = None
    try:
        sync_db = get_sync_db()
        clean_org = (organization_name or "SiteSecura Workspace").replace("\r", " ").replace("\n", " ").strip()[:100]
        event_key = f"invite:{invitation.id}:v{int(invitation.resend_count or 0)}"
        EmailDispatchService.dispatch_email(
            sync_db,
            recipient_email=invitation.invited_email,
            subject=f"You're invited to join {clean_org} on SiteSecura",
            text_content=(
                f"{inviter_name or 'A workspace administrator'} invited you to join {clean_org} "
                f"as {invitation.role}. Accept in your SiteSecura dashboard."
            ),
            category="team",
            scope="team_invitation",
            event_key=event_key,
            template_id="team_invitation",
            template_context={
                "organization_name": organization_name,
                "inviter_name": inviter_name or "A team administrator",
                "role": invitation.role,
                "invitation_id": str(invitation.id),
                "sealed_invite_token": seal_invitation_token(raw_token),
                "expires_hours": settings.TEAM_INVITATION_EXPIRY_HOURS,
            },
            organization_id=invitation.organization_id,
            user_id=invited_by_user_id,
            commit=True,
        )
    except Exception as exc:
        logger.warning(
            "email_metric=team_invitation_dispatch_failed invitation_id=%s recipient=%s error_type=%s",
            invitation.id,
            redact_email_address(invitation.invited_email),
            type(exc).__name__,
        )
    finally:
        if sync_db is not None:
            sync_db.close()


async def _expire_stale_pending_invitations(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    now: datetime,
) -> None:
    await db.execute(
        update(OrganizationInvitation)
        .where(
            OrganizationInvitation.organization_id == organization_id,
            OrganizationInvitation.status == "pending",
            OrganizationInvitation.expires_at <= now,
        )
        .values(status="expired", updated_at=now)
    )


async def _enforce_seat_limit(
    db: AsyncSession,
    *,
    organization_id: uuid.UUID,
    plan_name: str,
    now: datetime,
    include_pending: bool = True,
) -> None:
    plan_cfg = get_plan_config(plan_name)
    # Owner counts as 1 seat; max_team_members specifies additional invited seats
    max_additional = int(plan_cfg.get("max_team_members", 0))
    total_capacity = max_additional + 1
    member_count = int(
        (
            await db.execute(
                select(func.count(OrganizationMember.id)).where(
                    OrganizationMember.organization_id == organization_id
                )
            )
        ).scalar()
        or 0
    )
    pending_count = 0
    if include_pending:
        pending_count = int(
            (
                await db.execute(
                    select(func.count(OrganizationInvitation.id)).where(
                        OrganizationInvitation.organization_id == organization_id,
                        OrganizationInvitation.status == "pending",
                        OrganizationInvitation.expires_at > now,
                    )
                )
            ).scalar()
            or 0
        )
    if member_count + pending_count >= total_capacity:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "TEAM_MEMBER_LIMIT_REACHED",
                    "message": f"Your {plan_name} plan permits up to {max_additional} additional team member(s) including pending invitations.",
                    "upgrade_required": True,
                }
            },
        )


async def create_organization_invitation(
    db: AsyncSession,
    *,
    auth: AuthContext,
    invited_email: str,
    role: str,
) -> Tuple[OrganizationInvitation, str]:
    require_feature(auth.plan, "team_members_allowed")

    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can invite team members."}},
        )

    clean_role = (role or "member").strip().lower()
    if clean_role not in ("admin", "member", "viewer"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_INVITE_ROLE", "message": "Invitation role must be admin, member, or viewer."}},
        )

    # Prevent privilege escalation: non-owner admins may not invite workspace admins
    if clean_role == "admin" and auth.role != "owner" and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners can invite admin-level team members."}},
        )

    norm_email = normalize_invite_email(invited_email)
    if not norm_email or "@" not in norm_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_EMAIL", "message": "A valid email address is required."}},
        )

    if norm_email == normalize_invite_email(auth.user.email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "CANNOT_INVITE_SELF", "message": "You cannot invite your own account to this workspace."}},
        )

    existing_member_stmt = (
        select(OrganizationMember.id)
        .join(User, User.id == OrganizationMember.user_id)
        .where(
            OrganizationMember.organization_id == auth.organization.id,
            func.lower(User.email) == norm_email,
        )
    )
    if (await db.execute(existing_member_stmt)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "ALREADY_TEAM_MEMBER", "message": f"{norm_email} is already an active member of this organization."}},
        )

    now = _utc_now()
    await _expire_stale_pending_invitations(db, organization_id=auth.organization.id, now=now)

    existing_pending_stmt = select(OrganizationInvitation).where(
        OrganizationInvitation.organization_id == auth.organization.id,
        OrganizationInvitation.invited_email == norm_email,
        OrganizationInvitation.status == "pending",
    )
    if (await db.execute(existing_pending_stmt)).scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": {
                    "code": "INVITATION_ALREADY_PENDING",
                    "message": f"An active invitation is already pending for {norm_email}. Use resend or revoke instead.",
                }
            },
        )

    await _enforce_seat_limit(
        db,
        organization_id=auth.organization.id,
        plan_name=auth.plan,
        now=now,
        include_pending=True,
    )

    raw_token, token_hash = generate_invitation_token_pair()
    expires_at = now + timedelta(hours=int(settings.TEAM_INVITATION_EXPIRY_HOURS))

    invitation = OrganizationInvitation(
        id=uuid.uuid4(),
        organization_id=auth.organization.id,
        invited_email=norm_email,
        role=clean_role,
        token_hash=token_hash,
        status="pending",
        invited_by_user_id=auth.user.id,
        expires_at=expires_at,
        resend_count=0,
        last_sent_at=now,
    )
    db.add(invitation)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_PENDING", "message": f"An active invitation is already pending for {norm_email}."}},
        )

    await record_audit_event(
        db=db,
        action="TEAM_INVITATION_CREATED",
        entity_type="ORGANIZATION_INVITATION",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(invitation.id),
        metadata={"invited_email": norm_email, "role": clean_role, "expires_at": expires_at.isoformat()},
    )
    return invitation, raw_token


async def list_organization_invitations(
    db: AsyncSession,
    *,
    auth: AuthContext,
    status_filter: Optional[str] = None,
) -> List[OrganizationInvitation]:
    require_feature(auth.plan, "team_members_allowed")
    now = _utc_now()
    await _expire_stale_pending_invitations(db, organization_id=auth.organization.id, now=now)
    await db.commit()

    stmt = select(OrganizationInvitation).where(
        OrganizationInvitation.organization_id == auth.organization.id
    )
    if status_filter:
        stmt = stmt.where(OrganizationInvitation.status == status_filter.strip().lower())
    stmt = stmt.order_by(desc(OrganizationInvitation.created_at))
    return list((await db.execute(stmt)).scalars().all())


async def revoke_organization_invitation(
    db: AsyncSession,
    *,
    invitation_id: uuid.UUID,
    auth: AuthContext,
) -> OrganizationInvitation:
    require_feature(auth.plan, "team_members_allowed")
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can revoke invitations."}},
        )

    stmt = select(OrganizationInvitation).where(
        OrganizationInvitation.id == invitation_id,
        OrganizationInvitation.organization_id == auth.organization.id,
    )
    inv = (await db.execute(stmt)).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")

    if inv.role == "admin" and auth.role != "owner" and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners can manage admin invitations."}},
        )

    if inv.status == "accepted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "Accepted invitations cannot be revoked."}},
        )
    if inv.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_REVOKED", "message": "Invitation is already revoked."}},
        )

    now = _utc_now()
    inv.status = "revoked"
    inv.revoked_at = now
    await db.flush()

    await record_audit_event(
        db=db,
        action="TEAM_INVITATION_REVOKED",
        entity_type="ORGANIZATION_INVITATION",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(inv.id),
        metadata={"invited_email": inv.invited_email, "role": inv.role},
    )
    return inv


async def resend_organization_invitation(
    db: AsyncSession,
    *,
    invitation_id: uuid.UUID,
    auth: AuthContext,
) -> Tuple[OrganizationInvitation, str]:
    require_feature(auth.plan, "team_members_allowed")
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can resend invitations."}},
        )

    stmt = select(OrganizationInvitation).where(
        OrganizationInvitation.id == invitation_id,
        OrganizationInvitation.organization_id == auth.organization.id,
    )
    inv = (await db.execute(stmt)).scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")

    if inv.role == "admin" and auth.role != "owner" and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners can manage admin invitations."}},
        )

    if inv.status == "accepted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "Accepted invitations cannot be resent."}},
        )
    if inv.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={"error": {"code": "INVITATION_REVOKED", "message": "Revoked invitations cannot be resent. Create a new invitation instead."}},
        )

    now = _utc_now()
    if _ensure_utc(inv.expires_at) <= now or inv.status == "expired":
        inv.status = "expired"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={"error": {"code": "INVITATION_EXPIRED", "message": "Expired invitations cannot be resent. Create a new invitation instead."}},
        )

    raw_token, new_hash = generate_invitation_token_pair()
    inv.token_hash = new_hash
    inv.resend_count = int(inv.resend_count or 0) + 1
    inv.last_sent_at = now
    inv.expires_at = now + timedelta(hours=int(settings.TEAM_INVITATION_EXPIRY_HOURS))
    await db.flush()

    await record_audit_event(
        db=db,
        action="TEAM_INVITATION_RESENT",
        entity_type="ORGANIZATION_INVITATION",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(inv.id),
        metadata={"invited_email": inv.invited_email, "resend_count": inv.resend_count},
    )
    return inv, raw_token


async def accept_organization_invitation(
    db: AsyncSession,
    *,
    raw_token: str,
    token_data: Dict[str, Any],
) -> Tuple[OrganizationInvitation, Organization, OrganizationMember, User]:
    """
    Atomically accepts a cryptographic team invitation using ONLY the verified Firebase identity.
    Enforces: email verification, exact normalized email match, active/unexpired pending state,
    single-use conditional update (replay & concurrency safe), and organization seat quota.
    """
    if not token_data or not token_data.get("uid"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "AUTHENTICATION_REQUIRED", "message": "Valid authentication is required."}},
        )

    if not token_data.get("email_verified", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "EMAIL_VERIFICATION_REQUIRED", "message": "Please verify your email address before accepting a workspace invitation."}},
        )

    user, _current_org = await get_or_create_user(db, token_data)
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "ACCOUNT_DISABLED", "message": "This user account has been disabled."}},
        )

    computed_hash = hash_invitation_token(raw_token)
    inv_stmt = select(OrganizationInvitation).where(OrganizationInvitation.token_hash == computed_hash)
    inv = (await db.execute(inv_stmt)).scalar_one_or_none()
    if not inv or not hmac.compare_digest(inv.token_hash, computed_hash):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "INVALID_INVITATION_TOKEN", "message": "Invitation token is invalid or unrecognized."}},
        )

    if inv.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={"error": {"code": "INVITATION_REVOKED", "message": "This invitation has been revoked."}},
        )
    if inv.status == "accepted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "This invitation has already been accepted."}},
        )

    now = _utc_now()
    if inv.status == "expired" or _ensure_utc(inv.expires_at) <= now:
        inv.status = "expired"
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={"error": {"code": "INVITATION_EXPIRED", "message": "This invitation has expired."}},
        )

    token_email = normalize_invite_email(user.email)
    if token_email != normalize_invite_email(inv.invited_email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INVITATION_EMAIL_MISMATCH", "message": "Signed-in account email does not match the invited email address."}},
        )

    org = await db.get(Organization, inv.organization_id)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invited organization no longer exists.")

    effective_plan = await get_effective_plan(db, org.id, fallback_role="free")
    require_feature(effective_plan, "team_members_allowed")

    existing_member = (
        await db.execute(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == org.id,
                OrganizationMember.user_id == user.id,
            )
        )
    ).scalar_one_or_none()
    if existing_member:
        # Mark invitation consumed safely while preventing duplicate membership
        await db.execute(
            update(OrganizationInvitation)
            .where(OrganizationInvitation.id == inv.id, OrganizationInvitation.status == "pending")
            .values(status="accepted", accepted_by_user_id=user.id, accepted_at=now, updated_at=now)
        )
        user.organization_id = org.id
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "ALREADY_TEAM_MEMBER", "message": "You are already a member of this organization."}},
        )

    # Verify active member seat count before activating membership
    await _enforce_seat_limit(
        db,
        organization_id=org.id,
        plan_name=effective_plan,
        now=now,
        include_pending=False,
    )

    # Atomic single-use transition (guards concurrent token replay races)
    claim_stmt = (
        update(OrganizationInvitation)
        .where(
            OrganizationInvitation.id == inv.id,
            OrganizationInvitation.status == "pending",
        )
        .values(
            status="accepted",
            accepted_by_user_id=user.id,
            accepted_at=now,
            updated_at=now,
        )
    )
    claim_res = await db.execute(claim_stmt)
    if (claim_res.rowcount or 0) != 1:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "INVITATION_ALREADY_ACCEPTED", "message": "This invitation was already processed."}},
        )

    member = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user.id,
        role=inv.role,
    )
    db.add(member)
    user.organization_id = org.id
    await db.flush()
    db.expire(inv)
    await db.refresh(inv)
    await db.refresh(member)

    await record_audit_event(
        db=db,
        action="TEAM_INVITATION_ACCEPTED",
        entity_type="ORGANIZATION_INVITATION",
        organization_id=org.id,
        user_id=user.id,
        entity_id=str(inv.id),
        metadata={"invited_email": inv.invited_email, "role": inv.role, "member_id": str(member.id)},
    )
    return inv, org, member, user
