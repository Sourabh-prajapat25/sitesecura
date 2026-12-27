"""
Scanly API - Pydantic Schemas and Security Validators for Homepage "Featured On" Badges
"""
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
import re
import uuid
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.featured_badge import (
    FEATURED_BADGE_ASSET_TYPES,
    FEATURED_BADGE_SURFACE_THEMES,
    FEATURED_BADGE_VERIFICATION_STATUSES,
)
from scanner.network.safety import BLOCKED_HOSTNAMES, DOMAIN_REGEX, is_safe_ip

BadgeAssetType = Literal[
    "uploaded_asset",
    "custom_emblem_text",
    "text_pill",
    "external_url",
    "parsed_snippet",
]

BadgeVerificationStatus = Literal[
    "unverified",
    "pending_listing",
    "verified_live",
    "needs_review",
    "unavailable",
]

BadgeSurfaceTheme = Literal["light", "dark", "auto"]

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_SAFE_REL_TOKENS = {"noopener", "noreferrer", "nofollow", "ugc", "sponsored"}
_MEDIA_PREFIX = "/api/v1/media/"
_BADGE_STORAGE_PREFIX = "featured-badges/"
_SAFE_STORAGE_KEY_RE = re.compile(r"^featured-badges/[a-zA-Z0-9/_\-\.]+$")
_HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")

_ALLOWED_CUSTOM_EMBLEM_KEYS = {
    "emblem_kind",
    "display_title",
    "subtitle",
    "accent_bg",
    "accent_fg",
    "border_color",
    "monogram",
    "natural_width",
    "natural_height",
    "recommended_height_px",
    "suppress_unverified_claim",
    "dark_asset_url",
    "light_asset_url",
}


def _clean_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    cleaned = " ".join(str(value).replace("\x00", "").split()).strip()
    return cleaned or None


def normalize_featured_badge_slug(raw: str) -> str:
    cleaned = (raw or "").replace("\x00", "").strip().lower()
    cleaned = re.sub(r"[^a-z0-9\-]+", "-", cleaned)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-")
    if not cleaned or len(cleaned) < 2 or len(cleaned) > 100 or not _SLUG_RE.match(cleaned):
        raise ValueError(
            "Slug must contain 2-100 lowercase alphanumeric characters or hyphens."
        )
    return cleaned


def validate_strict_https_url(raw: str, field_label: str = "URL") -> str:
    """
    Validates an external URL strictly:
    - HTTPS scheme ONLY (rejects http:, javascript:, data:, vbscript:, file:, etc.)
    - Rejects embedded credentials, spaces, backslashes, control characters
    - Rejects internal/blocked hostnames (localhost, *.local, *.internal, metadata)
    - Rejects raw IP addresses that fail is_safe_ip or any raw IP literals
    """
    if raw is None:
        raise ValueError(f"{field_label} is required.")
    cleaned = str(raw).replace("\x00", "").strip()
    if not cleaned:
        raise ValueError(f"{field_label} is required.")
    if len(cleaned) > 1024:
        raise ValueError(f"{field_label} must not exceed 1024 characters.")
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in cleaned) or "\\" in cleaned:
        raise ValueError(
            f"{field_label} contains invalid whitespace or control characters."
        )

    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if scheme != "https":
        raise ValueError(f"{field_label} must use the HTTPS protocol (https://).")
    if parsed.username or parsed.password:
        raise ValueError(f"{field_label} must not contain embedded credentials.")
    if not parsed.netloc:
        raise ValueError(f"{field_label} must include a valid hostname.")

    hostname = (parsed.hostname or "").strip().strip("[]").lower().rstrip(".")
    if not hostname:
        raise ValueError(f"{field_label} must include a valid hostname.")

    if hostname in BLOCKED_HOSTNAMES or any(
        hostname.endswith(f".{b}") for b in BLOCKED_HOSTNAMES
    ):
        raise ValueError(f"{field_label} targets a restricted local/internal hostname.")

    # Reject any raw IPv4/IPv6 host literal (covers private, loopback, link-local, metadata)
    try:
        import ipaddress

        ipaddress.ip_address(hostname)
        is_safe, reason = is_safe_ip(hostname)
        if not is_safe:
            raise ValueError(f"{field_label} targets a restricted IP: {reason}")
        raise ValueError(
            f"{field_label} must use a public domain name rather than a raw IP address."
        )
    except ValueError as exc:
        msg = str(exc)
        if "restricted" in msg or "must use a public domain name" in msg:
            raise

    if not DOMAIN_REGEX.match(hostname):
        raise ValueError(f"{field_label} does not contain a valid domain name.")

    return cleaned


def normalize_managed_badge_image_path(raw: Optional[str]) -> Optional[str]:
    """
    Validates and normalizes SiteSecura-managed badge asset keys.
    Accepts either `featured-badges/...` or `/api/v1/media/featured-badges/...`.
    Strictly blocks traversal, schemes, query strings, or paths outside `featured-badges/`.
    """
    if raw is None:
        return None
    cleaned = str(raw).replace("\x00", "").strip()
    if not cleaned:
        return None
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in cleaned):
        raise ValueError("Managed badge image path contains invalid characters.")
    if "://" in cleaned or cleaned.startswith("//") or "\\" in cleaned:
        raise ValueError("Managed badge image path must be a relative SiteSecura asset key.")
    if "?" in cleaned or "#" in cleaned:
        raise ValueError("Managed badge image path cannot contain query or fragment strings.")

    if cleaned.startswith(_MEDIA_PREFIX):
        cleaned = cleaned[len(_MEDIA_PREFIX) :]
    cleaned = cleaned.lstrip("/")

    if ".." in cleaned.split("/") or "." in cleaned.split("/"):
        raise ValueError("Managed badge image path cannot contain directory traversal.")
    if not cleaned.startswith(_BADGE_STORAGE_PREFIX) or not _SAFE_STORAGE_KEY_RE.match(cleaned):
        raise ValueError(
            "Managed badge image path must reside strictly under featured-badges/."
        )
    return cleaned


def normalize_rel_policy(raw: Optional[str]) -> str:
    tokens = [t.strip().lower() for t in (raw or "").split() if t.strip()]
    kept = []
    for tok in tokens:
        if tok not in _SAFE_REL_TOKENS:
            raise ValueError(f"Unsupported link rel token: {tok}")
        if tok not in kept:
            kept.append(tok)
    if "noopener" not in kept:
        kept.insert(0, "noopener")
    if "noreferrer" not in kept:
        kept.insert(1, "noreferrer")
    return " ".join(kept)


def sanitize_custom_emblem_metadata(
    raw: Optional[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("custom_emblem_json must be an object.")
    cleaned: Dict[str, Any] = {}
    for k, v in raw.items():
        if k not in _ALLOWED_CUSTOM_EMBLEM_KEYS:
            raise ValueError(f"Unsupported custom emblem metadata key: {k}")
        if v is None:
            cleaned[k] = None
        elif k in ("natural_width", "natural_height", "recommended_height_px"):
            iv = int(v)
            if iv < 1 or iv > 4096:
                raise ValueError(f"{k} must be between 1 and 4096.")
            cleaned[k] = iv
        elif k in ("accent_bg", "accent_fg", "border_color"):
            sv = str(v).strip()
            if not _HEX_COLOR_RE.match(sv):
                raise ValueError(f"{k} must be a valid hex color.")
            cleaned[k] = sv
        elif k in ("dark_asset_url", "light_asset_url"):
            cleaned[k] = validate_strict_https_url(str(v), k)
        else:
            sv = _clean_text(str(v))
            if sv and ("<" in sv or ">" in sv):
                raise ValueError(f"{k} cannot contain raw HTML angle brackets.")
            cleaned[k] = sv[:160] if sv else None
    return cleaned


class _FeaturedBadgeBaseValidation(BaseModel):
    @field_validator("asset_type", check_fields=False)
    @classmethod
    def _v_asset_type(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if v not in FEATURED_BADGE_ASSET_TYPES:
            raise ValueError(f"asset_type must be one of {FEATURED_BADGE_ASSET_TYPES}")
        return v

    @field_validator("surface_theme", check_fields=False)
    @classmethod
    def _v_surface_theme(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if v not in FEATURED_BADGE_SURFACE_THEMES:
            raise ValueError(
                f"surface_theme must be one of {FEATURED_BADGE_SURFACE_THEMES}"
            )
        return v

    @field_validator("verification_status", check_fields=False)
    @classmethod
    def _v_verification_status(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if v not in FEATURED_BADGE_VERIFICATION_STATUSES:
            raise ValueError(
                f"verification_status must be one of {FEATURED_BADGE_VERIFICATION_STATUSES}"
            )
        return v


class FeaturedBadgeCreateRequest(_FeaturedBadgeBaseValidation):
    model_config = ConfigDict(extra="forbid")

    platform_name: str = Field(..., min_length=2, max_length=120)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=100)
    eyebrow_text: Optional[str] = Field(default="Featured on", max_length=60)
    listing_url: str = Field(..., min_length=8, max_length=1024)
    asset_type: BadgeAssetType = "text_pill"
    badge_image_path: Optional[str] = Field(default=None, max_length=512)
    external_image_url: Optional[str] = Field(default=None, max_length=1024)
    alt_text: Optional[str] = Field(default=None, max_length=200)
    surface_theme: BadgeSurfaceTheme = "light"
    open_in_new_tab: bool = True
    rel_policy: str = Field(default="noopener noreferrer", max_length=64)
    display_order: int = Field(default=0, ge=0, le=10000)
    is_active: bool = False
    verification_status: BadgeVerificationStatus = "unverified"
    verification_notes: Optional[str] = Field(default=None, max_length=4000)
    embed_snippet_raw: Optional[str] = Field(default=None, max_length=8192)
    custom_emblem_json: Optional[Dict[str, Any]] = None

    @field_validator("platform_name")
    @classmethod
    def _v_platform_name(cls, v: str) -> str:
        cleaned = _clean_text(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Platform name must contain at least 2 characters.")
        return cleaned

    @field_validator("eyebrow_text")
    @classmethod
    def _v_eyebrow(cls, v: Optional[str]) -> Optional[str]:
        return _clean_text(v)

    @field_validator("listing_url")
    @classmethod
    def _v_listing_url(cls, v: str) -> str:
        return validate_strict_https_url(v, "listing_url")

    @field_validator("badge_image_path")
    @classmethod
    def _v_badge_image_path(cls, v: Optional[str]) -> Optional[str]:
        return normalize_managed_badge_image_path(v)

    @field_validator("external_image_url")
    @classmethod
    def _v_external_image_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not str(v).strip():
            return None
        return validate_strict_https_url(v, "external_image_url")

    @field_validator("alt_text")
    @classmethod
    def _v_alt_text(cls, v: Optional[str]) -> Optional[str]:
        return _clean_text(v)

    @field_validator("rel_policy")
    @classmethod
    def _v_rel_policy(cls, v: str) -> str:
        return normalize_rel_policy(v)

    @field_validator("verification_notes")
    @classmethod
    def _v_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = str(v).replace("\x00", "").strip()
        return cleaned or None

    @field_validator("custom_emblem_json")
    @classmethod
    def _v_custom_emblem(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return sanitize_custom_emblem_metadata(v)

    @model_validator(mode="after")
    def _finalize_and_check(self) -> "FeaturedBadgeCreateRequest":
        self.slug = normalize_featured_badge_slug(self.slug or self.platform_name)
        if not self.alt_text:
            self.alt_text = f"Featured on {self.platform_name}"[:200]
        if self.asset_type == "uploaded_asset" and not self.badge_image_path:
            raise ValueError(
                "badge_image_path is required when asset_type is 'uploaded_asset'."
            )
        if self.asset_type == "external_url" and not self.external_image_url:
            raise ValueError(
                "external_image_url is required when asset_type is 'external_url'."
            )
        if (
            self.asset_type == "parsed_snippet"
            and not self.external_image_url
            and not self.badge_image_path
        ):
            raise ValueError(
                "A validated image URL or uploaded asset is required for 'parsed_snippet'."
            )
        return self


class FeaturedBadgeUpdateRequest(_FeaturedBadgeBaseValidation):
    model_config = ConfigDict(extra="forbid")

    platform_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=100)
    eyebrow_text: Optional[str] = Field(default=None, max_length=60)
    listing_url: Optional[str] = Field(default=None, min_length=8, max_length=1024)
    asset_type: Optional[BadgeAssetType] = None
    badge_image_path: Optional[str] = Field(default=None, max_length=512)
    external_image_url: Optional[str] = Field(default=None, max_length=1024)
    alt_text: Optional[str] = Field(default=None, min_length=2, max_length=200)
    surface_theme: Optional[BadgeSurfaceTheme] = None
    open_in_new_tab: Optional[bool] = None
    rel_policy: Optional[str] = Field(default=None, max_length=64)
    display_order: Optional[int] = Field(default=None, ge=0, le=10000)
    is_active: Optional[bool] = None
    verification_status: Optional[BadgeVerificationStatus] = None
    verification_notes: Optional[str] = Field(default=None, max_length=4000)
    embed_snippet_raw: Optional[str] = Field(default=None, max_length=8192)
    custom_emblem_json: Optional[Dict[str, Any]] = None

    @field_validator("platform_name")
    @classmethod
    def _v_platform_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _clean_text(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Platform name must contain at least 2 characters.")
        return cleaned

    @field_validator("slug")
    @classmethod
    def _v_slug(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_featured_badge_slug(v)

    @field_validator("eyebrow_text")
    @classmethod
    def _v_eyebrow(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _clean_text(v) or ""

    @field_validator("listing_url")
    @classmethod
    def _v_listing_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_strict_https_url(v, "listing_url")

    @field_validator("badge_image_path")
    @classmethod
    def _v_badge_image_path(cls, v: Optional[str]) -> Optional[str]:
        return normalize_managed_badge_image_path(v)

    @field_validator("external_image_url")
    @classmethod
    def _v_external_image_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if not str(v).strip():
            return ""
        return validate_strict_https_url(v, "external_image_url")

    @field_validator("alt_text")
    @classmethod
    def _v_alt_text(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = _clean_text(v)
        if not cleaned or len(cleaned) < 2:
            raise ValueError("Alt text must contain at least 2 characters.")
        return cleaned

    @field_validator("rel_policy")
    @classmethod
    def _v_rel_policy(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return normalize_rel_policy(v)

    @field_validator("verification_notes")
    @classmethod
    def _v_notes(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return str(v).replace("\x00", "").strip()

    @field_validator("custom_emblem_json")
    @classmethod
    def _v_custom_emblem(cls, v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        return sanitize_custom_emblem_metadata(v)


class FeaturedBadgeReorderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    badge_ids: List[uuid.UUID] = Field(..., min_length=1, max_length=200)

    @field_validator("badge_ids")
    @classmethod
    def _v_unique_ids(cls, v: List[uuid.UUID]) -> List[uuid.UUID]:
        if len(set(v)) != len(v):
            raise ValueError("badge_ids cannot contain duplicates.")
        return v


class FeaturedBadgeSnippetParseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snippet: str = Field(..., min_length=1, max_length=8192)


class FeaturedBadgeSnippetParseResponse(BaseModel):
    is_valid: bool
    listing_url: str
    image_url: Optional[str] = None
    alt_text: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    label_text: Optional[str] = None
    has_image: bool = False
    recommended_asset_type: BadgeAssetType = "parsed_snippet"
    warnings: List[str] = Field(default_factory=list)


class FeaturedBadgePublicItem(BaseModel):
    """Strictly minimal public DTO — excludes notes, snippets, audit IDs, and HTTP errors."""

    id: uuid.UUID
    platform_name: str
    slug: str
    eyebrow_text: Optional[str] = None
    listing_url: str
    asset_type: BadgeAssetType
    image_url: Optional[str] = None
    alt_text: str
    surface_theme: BadgeSurfaceTheme
    open_in_new_tab: bool
    rel_policy: str
    display_order: int
    custom_emblem: Optional[Dict[str, Any]] = None


class FeaturedBadgePublicListResponse(BaseModel):
    items: List[FeaturedBadgePublicItem]
    total: int


class FeaturedBadgeAdminItem(BaseModel):
    id: uuid.UUID
    platform_name: str
    slug: str
    eyebrow_text: Optional[str] = None
    listing_url: str
    asset_type: BadgeAssetType
    badge_image_path: Optional[str] = None
    external_image_url: Optional[str] = None
    image_url: Optional[str] = None
    alt_text: str
    surface_theme: BadgeSurfaceTheme
    open_in_new_tab: bool
    rel_policy: str
    display_order: int
    is_active: bool
    verification_status: BadgeVerificationStatus
    last_verified_at: Optional[datetime] = None
    last_http_status: Optional[int] = None
    verification_notes: Optional[str] = None
    embed_snippet_raw: Optional[str] = None
    custom_emblem_json: Optional[Dict[str, Any]] = None
    created_by_user_id: Optional[uuid.UUID] = None
    updated_by_user_id: Optional[uuid.UUID] = None
    created_at: datetime
    updated_at: datetime


class FeaturedBadgeSummaryCounts(BaseModel):
    total: int
    active: int
    pending_verification: int
    needs_review_or_unavailable: int


class FeaturedBadgeAdminListResponse(BaseModel):
    items: List[FeaturedBadgeAdminItem]
    summary: FeaturedBadgeSummaryCounts


class FeaturedBadgeVerifyResponse(BaseModel):
    badge: FeaturedBadgeAdminItem
    http_status: Optional[int] = None
    final_url: Optional[str] = None
    mentions_sitesecura: Optional[bool] = None
    has_noindex: Optional[bool] = None
    suggested_status: BadgeVerificationStatus
    summary: str


class FeaturedBadgeUploadAssetResponse(BaseModel):
    storage_key: str
    public_url: str
    mime_type: str
    file_size: int
    width: Optional[int] = None
    height: Optional[int] = None
    checksum: str
