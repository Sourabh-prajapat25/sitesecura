"""
Scanly API - Homepage Directory "Featured On" Badge Model
Strictly separate from customer website verification badges (app.models.verification).
"""
import uuid
from datetime import datetime
from typing import Any, Dict, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    false as sa_false,
    true as sa_true,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

FEATURED_BADGE_ASSET_TYPES: tuple[str, ...] = (
    "uploaded_asset",
    "custom_emblem_text",
    "text_pill",
    "external_url",
    "parsed_snippet",
)

FEATURED_BADGE_VERIFICATION_STATUSES: tuple[str, ...] = (
    "unverified",
    "pending_listing",
    "verified_live",
    "needs_review",
    "unavailable",
)

FEATURED_BADGE_SURFACE_THEMES: tuple[str, ...] = (
    "light",
    "dark",
    "auto",
)


class FeaturedBadge(Base, TimestampMixin):
    """
    Administrator-managed directory and featured listing badges displayed in the
    homepage 'Featured On' showcase (integrated on the homepage in Phase 3).
    """

    __tablename__ = "featured_badges"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    platform_name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(
        String(100), unique=True, index=True, nullable=False
    )
    eyebrow_text: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    listing_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    asset_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="text_pill", server_default="text_pill"
    )
    badge_image_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    external_image_url: Mapped[Optional[str]] = mapped_column(
        String(1024), nullable=True
    )
    alt_text: Mapped[str] = mapped_column(String(200), nullable=False)
    surface_theme: Mapped[str] = mapped_column(
        String(16), nullable=False, default="light", server_default="light"
    )
    open_in_new_tab: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa_true()
    )
    rel_policy: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="noopener noreferrer",
        server_default="noopener noreferrer",
    )
    display_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0", index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa_false(), index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unverified",
        server_default="unverified",
        index=True,
    )
    last_verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Administrator-only reference metadata; never exposed publicly or executed
    embed_snippet_raw: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Structured visual metadata (dimensions, emblem kind, subtitle, hex tokens) — never executable HTML
    custom_emblem_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON, nullable=True
    )
    created_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    __table_args__ = (
        Index(
            "ix_featured_badges_active_order",
            "is_active",
            "display_order",
            "created_at",
        ),
        CheckConstraint(
            "asset_type IN ('uploaded_asset', 'custom_emblem_text', 'text_pill', 'external_url', 'parsed_snippet')",
            name="ck_featured_badges_asset_type",
        ),
        CheckConstraint(
            "verification_status IN ('unverified', 'pending_listing', 'verified_live', 'needs_review', 'unavailable')",
            name="ck_featured_badges_verification_status",
        ),
        CheckConstraint(
            "surface_theme IN ('light', 'dark', 'auto')",
            name="ck_featured_badges_surface_theme",
        ),
    )
