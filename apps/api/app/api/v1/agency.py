"""
Scanly API - Agency & Team Management Endpoints
"""
import os
import glob
import uuid
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.security import get_current_user_token
from app.core.permissions import require_feature, get_plan_config
from app.models.user import User, Organization, OrganizationMember, OrganizationInvitation
from app.schemas.shared import (
    TeamInviteRequest,
    TeamMemberResponse,
    TeamInvitationResponse,
    TeamInvitationAcceptRequest,
    TeamInvitationAcceptResponse,
    WhiteLabelSettingsUpdate,
    OrganizationResponse,
)
from app.services.audit_service import record_audit_event
from app.services.agency_invitation_service import (
    create_organization_invitation,
    list_organization_invitations,
    revoke_organization_invitation,
    resend_organization_invitation,
    accept_organization_invitation,
    dispatch_invitation_email_after_commit,
)

router = APIRouter(prefix="/agency", tags=["Agency & Teams"])


@router.get("/members", response_model=List[TeamMemberResponse])
async def list_team_members(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Lists team members in the user's organization."""
    require_feature(auth.plan, "team_members_allowed")

    stmt = (
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(OrganizationMember.organization_id == auth.organization.id)
    )
    result = await db.execute(stmt)
    rows = result.all()

    resp: List[TeamMemberResponse] = []
    for member, u in rows:
        resp.append(
            TeamMemberResponse(
                id=member.id,
                user_id=u.id,
                email=u.email,
                name=u.name,
                role=member.role,
                created_at=member.created_at,
            )
        )
    return resp


@router.post("/invite", response_model=TeamInvitationResponse, status_code=status.HTTP_201_CREATED)
async def invite_team_member(
    invite_in: TeamInviteRequest,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """
    Creates a cryptographic pending team invitation and sends an invite email via EMAIL-3.
    Never grants active organization membership before verified authenticated acceptance,
    and never exposes raw invitation tokens in responses or logs.
    """
    inv, raw_token = await create_organization_invitation(
        db,
        auth=auth,
        invited_email=invite_in.email,
        role=invite_in.role,
    )
    await db.commit()
    await db.refresh(inv)

    dispatch_invitation_email_after_commit(
        invitation=inv,
        organization_name=auth.organization.name,
        inviter_name=auth.user.name or auth.user.email,
        raw_token=raw_token,
        invited_by_user_id=auth.user.id,
    )
    return TeamInvitationResponse.model_validate(inv)


@router.get("/invitations", response_model=List[TeamInvitationResponse])
async def list_team_invitations(
    status_filter: Optional[str] = Query(None, alias="status"),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Lists workspace team invitations (pending, accepted, revoked, expired) without exposing tokens."""
    invitations = await list_organization_invitations(db, auth=auth, status_filter=status_filter)
    return [TeamInvitationResponse.model_validate(inv) for inv in invitations]


@router.post("/invitations/{invitation_id}/revoke", response_model=TeamInvitationResponse)
async def revoke_team_invitation(
    invitation_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Revokes an existing workspace invitation so its token can no longer be accepted."""
    inv = await revoke_organization_invitation(db, invitation_id=invitation_id, auth=auth)
    await db.commit()
    await db.refresh(inv)
    return TeamInvitationResponse.model_validate(inv)


@router.post("/invitations/{invitation_id}/resend", response_model=TeamInvitationResponse)
async def resend_team_invitation(
    invitation_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Rotates invitation token hash, extends expiry, and dispatches a fresh invitation email."""
    inv, raw_token = await resend_organization_invitation(db, invitation_id=invitation_id, auth=auth)
    await db.commit()
    await db.refresh(inv)

    dispatch_invitation_email_after_commit(
        invitation=inv,
        organization_name=auth.organization.name,
        inviter_name=auth.user.name or auth.user.email,
        raw_token=raw_token,
        invited_by_user_id=auth.user.id,
    )
    return TeamInvitationResponse.model_validate(inv)


@router.post("/invitations/accept", response_model=TeamInvitationAcceptResponse)
async def accept_team_invitation(
    payload: TeamInvitationAcceptRequest,
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
):
    """
    Accepts a pending workspace invitation using the authenticated Firebase user's verified email.
    Never accepts an unauthenticated user_id or email override from request payload.
    """
    inv, org, member, user = await accept_organization_invitation(
        db,
        raw_token=payload.token,
        token_data=token_data,
    )
    await db.commit()
    await db.refresh(member)

    return TeamInvitationAcceptResponse(
        status="accepted",
        organization_id=org.id,
        organization_name=org.name,
        role=inv.role,
        member=TeamMemberResponse(
            id=member.id,
            user_id=user.id,
            email=user.email,
            name=user.name,
            role=member.role,
            created_at=member.created_at,
        ),
    )


@router.delete("/members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_team_member(
    member_id: uuid.UUID,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Removes a member from the organization (restricted to owners and admins)."""
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can remove team members."}},
        )

    stmt = select(OrganizationMember).where(
        OrganizationMember.id == member_id,
        OrganizationMember.organization_id == auth.organization.id,
    )
    res = await db.execute(stmt)
    member = res.scalar_one_or_none()
    if not member:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member not found.")

    if member.user_id == auth.organization.owner_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot remove organization owner.")

    await record_audit_event(
        db=db,
        action="MEMBER_REMOVED",
        entity_type="ORGANIZATION_MEMBER",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(member.id),
        metadata={"removed_user_id": str(member.user_id), "role": member.role},
    )

    await db.delete(member)
    await db.commit()
    return None


@router.patch("/members/{member_id}/role", response_model=TeamMemberResponse)
async def change_member_role(
    member_id: uuid.UUID,
    role_in: Dict[str, str],
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Updates a team member's role within the organization."""
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can change member roles."}},
        )

    new_role = role_in.get("role")
    if new_role not in ("admin", "member", "viewer"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid role specified.")

    stmt = (
        select(OrganizationMember, User)
        .join(User, User.id == OrganizationMember.user_id)
        .where(
            OrganizationMember.id == member_id,
            OrganizationMember.organization_id == auth.organization.id,
        )
    )
    res = await db.execute(stmt)
    row = res.first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team member not found.")

    member, u = row
    if member.user_id == auth.user.id:
        await record_audit_event(
            db=db,
            action="ROLE_CHANGE_REJECTED",
            entity_type="ORGANIZATION_MEMBER",
            organization_id=auth.organization.id,
            user_id=auth.user.id,
            entity_id=str(member.id),
            metadata={"reason": "Attempted self role modification"},
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "CANNOT_MODIFY_OWN_ROLE", "message": "You cannot modify your own workspace role."}},
        )
    if member.user_id == auth.organization.owner_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "CANNOT_MODIFY_OWNER", "message": "Cannot modify the organization owner's role."}},
        )
    if new_role == "admin" and auth.role != "owner" and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners can assign admin roles."}},
        )

    old_role = member.role
    member.role = new_role

    await record_audit_event(
        db=db,
        action="ROLE_CHANGED",
        entity_type="ORGANIZATION_MEMBER",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(member.id),
        metadata={"target_user_id": str(member.user_id), "old_role": old_role, "new_role": new_role},
    )

    await db.commit()
    return TeamMemberResponse(
        id=member.id,
        user_id=u.id,
        email=u.email,
        name=u.name,
        role=member.role,
        created_at=member.created_at,
    )


@router.get("/white-label", response_model=OrganizationResponse)
async def get_white_label_settings(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves custom branding & white-label settings."""
    return OrganizationResponse.model_validate(auth.organization)


@router.patch("/white-label", response_model=OrganizationResponse)
async def update_white_label_settings(
    settings_in: WhiteLabelSettingsUpdate,
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Updates custom agency branding for PDF reports and dashboard (Agency Plan)."""
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can update branding."}},
        )

    require_feature(auth.plan, "white_label")

    org = auth.organization
    if settings_in.brand_name is not None:
        org.brand_name = settings_in.brand_name
    if settings_in.logo_url is not None:
        org.logo_url = settings_in.logo_url
    if settings_in.primary_color is not None:
        org.primary_color = settings_in.primary_color
    if settings_in.footer_text is not None:
        org.footer_text = settings_in.footer_text

    await record_audit_event(
        db=db,
        action="BRANDING_UPDATED",
        entity_type="ORGANIZATION",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(org.id),
        metadata={"brand_name": org.brand_name},
    )

    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


MAX_LOGO_SIZE = 2 * 1024 * 1024  # 2 MB


def _get_branding_dir(org_id: uuid.UUID) -> str:
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../..", "storage", "branding", str(org_id)))
    os.makedirs(base_dir, exist_ok=True)
    return base_dir


def _validate_image_bytes(content: bytes, filename: str) -> str:
    """
    Validates that the uploaded content is a legitimate image (PNG, JPEG, WebP, or SVG).
    Returns the normalized extension (e.g. '.png', '.jpg', '.webp', '.svg').
    """
    if len(content) > MAX_LOGO_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "FILE_TOO_LARGE", "message": "Logo file size must not exceed 2MB."}},
        )

    # Magic byte checks
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    elif content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    elif content.startswith(b"RIFF") and b"WEBP" in content[:16]:
        return ".webp"
    elif b"<svg" in content[:512].lower() or b"<?xml" in content[:128].lower():
        if b"<svg" in content.lower():
            return ".svg"

    # Fallback to extension check if magic bytes start with common signatures
    ext = os.path.splitext(filename)[1].lower()
    if ext in (".png", ".jpg", ".jpeg") and (content.startswith(b"\x89PNG") or content.startswith(b"\xff\xd8")):
        return ".jpg" if ext in (".jpg", ".jpeg") else ".png"

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail={"error": {"code": "INVALID_IMAGE_TYPE", "message": "Invalid image format. Supported formats: PNG, JPG/JPEG, WEBP, SVG."}},
    )


@router.post("/white-label/logo", response_model=OrganizationResponse)
async def upload_white_label_logo(
    file: UploadFile = File(...),
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Uploads custom agency branding logo for PDF reports and dashboard (Agency Plan)."""
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can upload branding logo."}},
        )

    require_feature(auth.plan, "white_label")

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "EMPTY_FILE", "message": "Uploaded file is empty."}},
        )

    ext = _validate_image_bytes(content, file.filename or "")
    branding_dir = _get_branding_dir(auth.organization.id)

    # Remove any existing logo files
    for old_file in glob.glob(os.path.join(branding_dir, "logo.*")):
        try:
            os.remove(old_file)
        except OSError:
            pass

    target_path = os.path.join(branding_dir, f"logo{ext}")
    with open(target_path, "wb") as f:
        f.write(content)

    org = auth.organization
    org.logo_url = f"/api/v1/agency/white-label/logo/{org.id}"

    await record_audit_event(
        db=db,
        action="AGENCY_LOGO_UPLOADED",
        entity_type="ORGANIZATION",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(org.id),
        metadata={"filename": file.filename, "file_ext": ext, "file_size": len(content)},
    )

    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.delete("/white-label/logo", response_model=OrganizationResponse)
async def delete_white_label_logo(
    auth: AuthContext = Depends(get_current_auth_context),
    db: AsyncSession = Depends(get_db),
):
    """Removes custom agency logo (Agency Plan)."""
    if auth.role not in ("owner", "admin") and not auth.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can remove branding logo."}},
        )

    require_feature(auth.plan, "white_label")

    branding_dir = _get_branding_dir(auth.organization.id)
    for old_file in glob.glob(os.path.join(branding_dir, "logo.*")):
        try:
            os.remove(old_file)
        except OSError:
            pass

    org = auth.organization
    org.logo_url = None

    await record_audit_event(
        db=db,
        action="AGENCY_LOGO_DELETED",
        entity_type="ORGANIZATION",
        organization_id=auth.organization.id,
        user_id=auth.user.id,
        entity_id=str(org.id),
        metadata={},
    )

    await db.commit()
    await db.refresh(org)
    return OrganizationResponse.model_validate(org)


@router.get("/white-label/logo/{org_id}")
async def get_white_label_logo(org_id: uuid.UUID):
    """Serves the uploaded custom agency logo."""
    branding_dir = _get_branding_dir(org_id)
    matching_files = glob.glob(os.path.join(branding_dir, "logo.*"))
    if not matching_files:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Logo not found.")

    file_path = matching_files[0]
    ext = os.path.splitext(file_path)[1].lower()
    media_type_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".svg": "image/svg+xml",
    }
    media_type = media_type_map.get(ext, "application/octet-stream")
    return FileResponse(
        file_path,
        media_type=media_type,
        headers={"Cache-Control": "public, max-age=3600"},
    )

