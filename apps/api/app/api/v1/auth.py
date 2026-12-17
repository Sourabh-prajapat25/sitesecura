"""
Scanly API - Authentication & Profile Endpoints
"""

from typing import Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.db.session import get_db
from app.core.security import get_current_user_token
from app.models.user import OrganizationMember, User
from app.services.audit_service import record_audit_event
from app.services.auth_service import get_or_create_user
from app.services.entitlement_service import get_effective_plan
from app.services.onboarding_service import get_onboarding_status
from app.schemas.shared import (
    NotificationPreferencesUpdate,
    OrganizationResponse,
    UserProfileUpdate,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/me")
async def get_current_user_profile(
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
):
    """
    Returns the authenticated user's profile, active organization,
    authoritative subscription plan, and onboarding status.

    Important:
    - user.role remains the application/RBAC role.
    - plan comes from the organization's active subscription.
    - onboarding_status determines plan selection eligibility.
    """
    user, org = await get_or_create_user(db, token_data)

    plan = await get_effective_plan(
        db,
        org.id,
        fallback_role=user.role,
    )

    onboarding_info = await get_onboarding_status(
        db,
        organization=org,
        user=user,
    )

    return {
        "user": UserResponse.model_validate(user),
        "organization": OrganizationResponse.model_validate(org),
        "plan": plan,
        "onboarding_status": onboarding_info["status"],
    }


@router.post("/sync")
async def sync_firebase_user(
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
):
    """
    Syncs Firebase authenticated user with PostgreSQL database on login/register.

    Returns the authoritative organization subscription plan and onboarding status
    separately from the user's RBAC role.
    """
    user, org = await get_or_create_user(db, token_data)

    plan = await get_effective_plan(
        db,
        org.id,
        fallback_role=user.role,
    )

    onboarding_info = await get_onboarding_status(
        db,
        organization=org,
        user=user,
    )

    return {
        "status": "synced",
        "user": UserResponse.model_validate(user),
        "organization": OrganizationResponse.model_validate(org),
        "plan": plan,
        "onboarding_status": onboarding_info["status"],
    }


DEFAULT_NOTIFICATION_PREFERENCES: Dict[str, bool] = {
    "email_alerts": True,
    "weekly_digest": True,
    "ssl_expiry": True,
    "score_drop": True,
    "critical_finding": True,
}


def _normalize_notification_preferences(raw: Any) -> Dict[str, bool]:
    merged = dict(DEFAULT_NOTIFICATION_PREFERENCES)
    if isinstance(raw, dict):
        for key in DEFAULT_NOTIFICATION_PREFERENCES:
            val = raw.get(key)
            if isinstance(val, bool):
                merged[key] = val
    return merged


@router.get("/preferences")
async def get_notification_preferences(
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves the authenticated user's persisted email notification preferences."""
    user, _ = await get_or_create_user(db, token_data)
    return {"preferences": _normalize_notification_preferences(user.notification_preferences)}


@router.patch("/preferences")
async def update_notification_preferences(
    prefs_in: NotificationPreferencesUpdate,
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
):
    """Atomically updates only the authenticated user's email notification preferences."""
    user, _ = await get_or_create_user(db, token_data)
    locked_result = await db.execute(
        select(User).where(User.id == user.id).with_for_update()
    )
    locked_user = locked_result.scalar_one_or_none() or user

    current = _normalize_notification_preferences(locked_user.notification_preferences)
    updates = prefs_in.model_dump(exclude_unset=True)
    sanitized_updates = {
        k: v
        for k, v in updates.items()
        if k in DEFAULT_NOTIFICATION_PREFERENCES and isinstance(v, bool)
    }
    current.update(sanitized_updates)
    locked_user.notification_preferences = dict(current)
    flag_modified(locked_user, "notification_preferences")
    await db.commit()
    await db.refresh(locked_user)
    return {"status": "updated", "preferences": _normalize_notification_preferences(locked_user.notification_preferences)}


@router.patch("/profile")
async def update_user_profile(
    profile_in: UserProfileUpdate,
    token_data: Dict[str, Any] = Depends(get_current_user_token),
    db: AsyncSession = Depends(get_db),
):
    """
    Persists validated profile updates (display name and, for owners/admins, organization name).
    Never permits changing Firebase identity email, user role, or subscription plan.
    """
    user, org = await get_or_create_user(db, token_data)
    updated_fields: list[str] = []

    if profile_in.name is not None:
        cleaned_name = profile_in.name.strip()
        if not cleaned_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_NAME", "message": "Full name cannot be empty."}},
            )
        user.name = cleaned_name
        updated_fields.append("name")

    if profile_in.organization_name is not None:
        cleaned_org = profile_in.organization_name.strip()
        if not cleaned_org:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_ORG_NAME", "message": "Workspace name cannot be empty."}},
            )
        member_role_row = (
            await db.execute(
                select(OrganizationMember.role).where(
                    OrganizationMember.organization_id == org.id,
                    OrganizationMember.user_id == user.id,
                )
            )
        ).first()
        eff_role = (member_role_row[0] if member_role_row else user.role or "").lower()
        is_org_admin = eff_role in ("owner", "admin") or org.owner_id == user.id or (user.role or "").lower() == "admin"
        if not is_org_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": {"code": "INSUFFICIENT_PERMISSIONS", "message": "Only organization owners and admins can rename the workspace."}},
            )
        org.name = cleaned_org
        updated_fields.append("organization_name")

    if updated_fields:
        await record_audit_event(
            db=db,
            action="PROFILE_UPDATED",
            entity_type="USER",
            organization_id=org.id,
            user_id=user.id,
            entity_id=str(user.id),
            metadata={"updated_fields": updated_fields},
        )
        await db.commit()
        await db.refresh(user)
        await db.refresh(org)

    plan = await get_effective_plan(db, org.id, fallback_role=user.role)
    return {
        "status": "updated",
        "user": UserResponse.model_validate(user),
        "organization": OrganizationResponse.model_validate(org),
        "plan": plan,
    }