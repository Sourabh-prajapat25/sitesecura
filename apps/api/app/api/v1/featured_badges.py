"""
Scanly API - Homepage "Featured On" Directory Badge Endpoints (Public & Admin)
Strictly separate from customer website verification badges (/api/v1/badges, /api/v1/badge).
"""
from datetime import datetime, timezone
import os
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.authorization import AuthContext, require_admin
from app.core.config import settings
from app.db.session import get_db
from app.models.featured_badge import FeaturedBadge
from app.schemas.featured_badge import (
    FeaturedBadgeAdminItem,
    FeaturedBadgeAdminListResponse,
    FeaturedBadgeCreateRequest,
    FeaturedBadgePublicListResponse,
    FeaturedBadgeReorderRequest,
    FeaturedBadgeSnippetParseRequest,
    FeaturedBadgeSnippetParseResponse,
    FeaturedBadgeUpdateRequest,
    FeaturedBadgeUploadAssetResponse,
    FeaturedBadgeVerifyResponse,
)
from app.services.audit_service import record_audit_event
from app.services.featured_badge_service import (
    build_summary_counts,
    create_featured_badge,
    delete_featured_badge,
    list_admin_badges,
    list_public_active_badges,
    parse_badge_html_snippet,
    reorder_featured_badges,
    to_admin_badge_dto,
    to_public_badge_dto,
    trigger_featured_badges_revalidation,
    update_featured_badge,
    verify_badge_listing_url,
)
from app.services.media_storage import media_storage
from app.services.svg_sanitizer import process_and_validate_badge_asset

router = APIRouter(tags=["Featured Badges"])

_BADGE_MIME_MAP = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}


def _client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:50]
    return request.client.host[:50] if request.client and request.client.host else None


async def _get_badge_or_404(
    db: AsyncSession, badge_id: uuid.UUID
) -> FeaturedBadge:
    res = await db.execute(select(FeaturedBadge).where(FeaturedBadge.id == badge_id))
    badge = res.scalar_one_or_none()
    if badge is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Featured badge not found.",
        )
    return badge


# ==========================================
# Public Endpoints
# ==========================================
@router.get(
    "/featured-badges",
    response_model=FeaturedBadgePublicListResponse,
    status_code=status.HTTP_200_OK,
)
async def get_public_featured_badges(
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    """
    Anonymous public endpoint returning active homepage Featured On badges
    sorted by ascending display_order. Never exposes admin notes, raw snippets,
    verification diagnostics, or actor metadata.
    """
    badges = await list_public_active_badges(db)
    response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=300"
    items = [to_public_badge_dto(b) for b in badges]
    return FeaturedBadgePublicListResponse(items=items, total=len(items))


@router.get("/media/featured-badges/{asset_path:path}")
async def serve_featured_badge_asset(asset_path: str):
    """
    Isolated serving route for SiteSecura-managed Featured Badge assets (rasters & sanitized SVGs).
    Enforces strict sandbox CSP headers on SVG responses so vector assets never execute scripts.
    """
    if (
        not asset_path
        or ".." in asset_path
        or "\\" in asset_path
        or "\0" in asset_path
    ):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    clean_rel = asset_path.lstrip("/")
    storage_key = f"featured-badges/{clean_rel}"
    abs_path = media_storage.get_path(storage_key)
    if not abs_path:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    ext = os.path.splitext(abs_path)[1].lower()
    media_type = _BADGE_MIME_MAP.get(ext)
    if not media_type:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found.")

    headers = {
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": "inline",
        "Cache-Control": "public, max-age=31536000, immutable",
    }
    if ext == ".svg":
        headers["Content-Security-Policy"] = "default-src 'none'; style-src 'none'; sandbox"

    return FileResponse(abs_path, media_type=media_type, headers=headers)


# ==========================================
# Admin Management Endpoints (Require Admin)
# ==========================================
@router.get(
    "/admin/featured-badges",
    response_model=FeaturedBadgeAdminListResponse,
    status_code=status.HTTP_200_OK,
)
async def admin_list_featured_badges(
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    badges = await list_admin_badges(db)
    return FeaturedBadgeAdminListResponse(
        items=[to_admin_badge_dto(b) for b in badges],
        summary=build_summary_counts(badges),
    )


@router.post(
    "/admin/featured-badges",
    response_model=FeaturedBadgeAdminItem,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_featured_badge(
    payload: FeaturedBadgeCreateRequest,
    request: Request,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    badge = await create_featured_badge(
        db=db,
        payload=payload,
        actor_user_id=auth.user.id,
        ip_address=_client_ip(request),
    )
    return to_admin_badge_dto(badge)


@router.post(
    "/admin/featured-badges/parse-snippet",
    response_model=FeaturedBadgeSnippetParseResponse,
    status_code=status.HTTP_200_OK,
)
async def admin_parse_featured_badge_snippet(
    payload: FeaturedBadgeSnippetParseRequest,
    auth: AuthContext = Depends(require_admin),
):
    return parse_badge_html_snippet(payload.snippet)


@router.post(
    "/admin/featured-badges/upload-asset",
    response_model=FeaturedBadgeUploadAssetResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_upload_featured_badge_asset(
    request: Request,
    file: UploadFile = File(...),
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if not file or not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No badge asset file was uploaded.",
        )

    raw_bytes = await file.read()
    processed = process_and_validate_badge_asset(
        raw_bytes=raw_bytes,
        original_filename=file.filename,
        declared_content_type=file.content_type or "",
    )

    asset_id = uuid.uuid4().hex
    now_utc = datetime.now(timezone.utc)
    stored_filename = f"{asset_id}{processed['extension']}"
    storage_key = f"featured-badges/{now_utc.year}/{now_utc.month:02d}/{stored_filename}"

    try:
        media_storage.save(processed["processed_bytes"], storage_key)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save uploaded badge asset.",
        ) from exc

    public_url = f"{settings.MEDIA_PUBLIC_URL_PREFIX}/{storage_key}"

    await record_audit_event(
        db=db,
        action="featured_badge.asset_uploaded",
        entity_type="featured_badge",
        user_id=auth.user.id,
        entity_id=asset_id,
        metadata={
            "storage_key": storage_key,
            "mime_type": processed["mime_type"],
            "file_size": processed["file_size"],
            "width": processed.get("width"),
            "height": processed.get("height"),
        },
        ip_address=_client_ip(request),
    )
    await db.commit()

    return FeaturedBadgeUploadAssetResponse(
        storage_key=storage_key,
        public_url=public_url,
        mime_type=processed["mime_type"],
        file_size=processed["file_size"],
        width=processed.get("width"),
        height=processed.get("height"),
        checksum=processed["checksum"],
    )


@router.post(
    "/admin/featured-badges/reorder",
    response_model=FeaturedBadgeAdminListResponse,
    status_code=status.HTTP_200_OK,
)
async def admin_reorder_featured_badges(
    payload: FeaturedBadgeReorderRequest,
    request: Request,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    badges = await reorder_featured_badges(
        db=db,
        ordered_ids=payload.badge_ids,
        actor_user_id=auth.user.id,
        ip_address=_client_ip(request),
    )
    return FeaturedBadgeAdminListResponse(
        items=[to_admin_badge_dto(b) for b in badges],
        summary=build_summary_counts(badges),
    )


@router.post(
    "/admin/featured-badges/revalidate",
    status_code=status.HTTP_200_OK,
)
async def admin_trigger_featured_badges_revalidate(
    auth: AuthContext = Depends(require_admin),
):
    revalidated = await trigger_featured_badges_revalidation("manual_admin_refresh")
    return {"ok": True, "revalidated": revalidated}


@router.patch(
    "/admin/featured-badges/{badge_id}",
    response_model=FeaturedBadgeAdminItem,
    status_code=status.HTTP_200_OK,
)
async def admin_update_featured_badge(
    badge_id: uuid.UUID,
    payload: FeaturedBadgeUpdateRequest,
    request: Request,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    badge = await _get_badge_or_404(db, badge_id)
    updated = await update_featured_badge(
        db=db,
        badge=badge,
        payload=payload,
        actor_user_id=auth.user.id,
        ip_address=_client_ip(request),
    )
    return to_admin_badge_dto(updated)


@router.post(
    "/admin/featured-badges/{badge_id}/verify-url",
    response_model=FeaturedBadgeVerifyResponse,
    status_code=status.HTTP_200_OK,
)
async def admin_verify_featured_badge_url(
    badge_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    badge = await _get_badge_or_404(db, badge_id)
    result = await verify_badge_listing_url(
        db=db,
        badge=badge,
        actor_user_id=auth.user.id,
        ip_address=_client_ip(request),
    )
    return FeaturedBadgeVerifyResponse(
        badge=to_admin_badge_dto(result["badge"]),
        http_status=result["http_status"],
        final_url=result["final_url"],
        mentions_sitesecura=result["mentions_sitesecura"],
        has_noindex=result["has_noindex"],
        suggested_status=result["suggested_status"],
        summary=result["summary"],
    )


@router.delete(
    "/admin/featured-badges/{badge_id}",
    status_code=status.HTTP_200_OK,
)
async def admin_delete_featured_badge(
    badge_id: uuid.UUID,
    request: Request,
    auth: AuthContext = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    badge = await _get_badge_or_404(db, badge_id)
    return await delete_featured_badge(
        db=db,
        badge=badge,
        actor_user_id=auth.user.id,
        ip_address=_client_ip(request),
    )
