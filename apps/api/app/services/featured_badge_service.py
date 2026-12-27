"""
Scanly API - Featured Badge Domain Services
Includes:
- Public/admin DTO serialization (strict public projection)
- Safe non-executable HTML embed snippet parser (HTMLParser)
- SSRF-protected directory listing verification (DNS + IP + hop-by-hop redirect + size/time caps)
- Transactional badge CRUD & display ordering
- Non-blocking Next.js ISR cache revalidation webhook trigger
"""
from datetime import datetime, timezone
from html.parser import HTMLParser
import logging
import re
import socket
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import urljoin, urlparse
import uuid

from fastapi import HTTPException, status
import httpx
from sqlalchemy import asc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.featured_badge import FeaturedBadge
from app.schemas.featured_badge import (
    FeaturedBadgeAdminItem,
    FeaturedBadgeCreateRequest,
    FeaturedBadgePublicItem,
    FeaturedBadgeSnippetParseResponse,
    FeaturedBadgeSummaryCounts,
    FeaturedBadgeUpdateRequest,
    normalize_featured_badge_slug,
    validate_strict_https_url,
)
from app.services.audit_service import record_audit_event
from scanner.network.safety import BLOCKED_HOSTNAMES, is_safe_ip

logger = logging.getLogger(__name__)

VERIFY_TIMEOUT_SECONDS = 5.0
VERIFY_MAX_BYTES = 512 * 1024  # 512 KB cap
VERIFY_MAX_REDIRECTS = 3

_FORBIDDEN_SNIPPET_TAGS = {
    "script",
    "iframe",
    "object",
    "embed",
    "applet",
    "style",
    "meta",
    "base",
    "link",
    "form",
    "svg",
}
_UNSAFE_STYLE_RE = re.compile(
    r"(?:url\s*\(|expression\s*\(|@import|javascript:|vbscript:|behavior\s*:)",
    re.IGNORECASE,
)
_STYLE_DIM_RE = re.compile(
    r"\b(width|height)\s*:\s*(\d{1,4})\s*px\b", re.IGNORECASE
)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_ROBOTS_META_RE = re.compile(
    r"<meta[^>]+name=[\"']robots[\"'][^>]*>", re.IGNORECASE
)


class _BadgeSnippetHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.anchors: List[Dict[str, Optional[str]]] = []
        self.images: List[Dict[str, Optional[str]]] = []
        self.text_parts: List[str] = []
        self._in_anchor_depth = 0
        self.security_errors: List[str] = []

    def handle_starttag(
        self, tag: str, attrs: List[Tuple[str, Optional[str]]]
    ) -> None:
        tag_l = tag.lower().strip()
        if tag_l in _FORBIDDEN_SNIPPET_TAGS:
            self.security_errors.append(
                f"Prohibited HTML element '<{tag_l}>' detected in snippet."
            )
            return

        attr_map: Dict[str, Optional[str]] = {}
        for k, v in attrs:
            kl = (k or "").lower().strip()
            if not kl:
                continue
            if kl.startswith("on") or kl == "srcdoc":
                self.security_errors.append(
                    f"Executable event/attribute '{kl}' is strictly prohibited in snippets."
                )
                return
            if kl == "style" and v and _UNSAFE_STYLE_RE.search(v):
                self.security_errors.append(
                    "Unsafe CSS directive detected inside inline style attribute."
                )
                return
            attr_map[kl] = v

        if tag_l == "a":
            self._in_anchor_depth += 1
            self.anchors.append(attr_map)
        elif tag_l == "img":
            self.images.append(attr_map)

    def handle_endtag(self, tag: str) -> None:
        if tag.lower().strip() == "a" and self._in_anchor_depth > 0:
            self._in_anchor_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._in_anchor_depth > 0 and data and data.strip():
            self.text_parts.append(data.strip())


def _parse_optional_dim(raw: Optional[str]) -> Optional[int]:
    if not raw:
        return None
    m = re.match(r"^\s*(\d{1,4})(?:\.\d+)?\s*(?:px)?\s*$", str(raw), re.IGNORECASE)
    if not m:
        return None
    val = int(m.group(1))
    return val if 1 <= val <= 4096 else None


def parse_badge_html_snippet(raw_snippet: str) -> FeaturedBadgeSnippetParseResponse:
    """
    Safely extracts structured URL/image/alt metadata from pasted directory HTML snippets
    using Python's HTMLParser without ever executing or storing executable markup for rendering.
    """
    if not raw_snippet or not raw_snippet.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="HTML snippet cannot be empty.",
        )
    if len(raw_snippet) > 8192:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="HTML snippet exceeds maximum length (8192 characters).",
        )
    if "\x00" in raw_snippet:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="HTML snippet contains invalid null bytes.",
        )

    parser = _BadgeSnippetHTMLParser()
    try:
        parser.feed(raw_snippet)
        parser.close()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed HTML snippet could not be parsed safely.",
        ) from exc

    if parser.security_errors:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=parser.security_errors[0],
        )

    if len(parser.anchors) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Snippet must contain an <a href=\"https://...\"> listing link.",
        )
    if len(parser.anchors) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ambiguous snippet: contains multiple <a> links. Supply exactly one directory link.",
        )
    if len(parser.images) > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ambiguous snippet: contains multiple <img> elements. Supply at most one badge image.",
        )

    anchor = parser.anchors[0]
    raw_href = anchor.get("href")
    try:
        listing_url = validate_strict_https_url(raw_href or "", "listing_url")
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid anchor href in snippet: {exc}",
        ) from exc

    image_url: Optional[str] = None
    alt_text: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    warnings: List[str] = []

    if parser.images:
        img = parser.images[0]
        raw_src = img.get("src")
        try:
            image_url = validate_strict_https_url(raw_src or "", "image_url")
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid image src in snippet: {exc}",
            ) from exc

        alt_clean = " ".join((img.get("alt") or "").split()).strip()
        alt_text = alt_clean[:200] if alt_clean else None
        width = _parse_optional_dim(img.get("width"))
        height = _parse_optional_dim(img.get("height"))

        if img.get("style"):
            for dim_key, dim_val in _STYLE_DIM_RE.findall(img["style"] or ""):
                dv = int(dim_val)
                if 1 <= dv <= 4096:
                    if dim_key.lower() == "width" and width is None:
                        width = dv
                    elif dim_key.lower() == "height" and height is None:
                        height = dv

        if not alt_text:
            warnings.append(
                "Snippet image has empty alt text; provide descriptive accessible alt text."
            )
    else:
        warnings.append(
            "No <img> element found in snippet. You can import this link as a clean text pill (text_pill)."
        )

    joined_label = " ".join(parser.text_parts).strip()
    label_text = joined_label[:120] if joined_label else None
    if not alt_text and label_text:
        alt_text = label_text[:200]

    return FeaturedBadgeSnippetParseResponse(
        is_valid=True,
        listing_url=listing_url,
        image_url=image_url,
        alt_text=alt_text,
        width=width,
        height=height,
        label_text=label_text,
        has_image=bool(image_url),
        recommended_asset_type="parsed_snippet" if image_url else "text_pill",
        warnings=warnings,
    )


def resolve_badge_image_url(badge: FeaturedBadge) -> Optional[str]:
    if badge.asset_type == "uploaded_asset" and badge.badge_image_path:
        return f"{settings.MEDIA_PUBLIC_URL_PREFIX}/{badge.badge_image_path}"
    if badge.badge_image_path and badge.asset_type == "custom_emblem_text":
        return f"{settings.MEDIA_PUBLIC_URL_PREFIX}/{badge.badge_image_path}"
    if badge.asset_type in ("external_url", "parsed_snippet"):
        if badge.badge_image_path:
            return f"{settings.MEDIA_PUBLIC_URL_PREFIX}/{badge.badge_image_path}"
        return badge.external_image_url
    return None


def to_public_badge_dto(badge: FeaturedBadge) -> FeaturedBadgePublicItem:
    return FeaturedBadgePublicItem(
        id=badge.id,
        platform_name=badge.platform_name,
        slug=badge.slug,
        eyebrow_text=badge.eyebrow_text,
        listing_url=badge.listing_url,
        asset_type=badge.asset_type,  # type: ignore[arg-type]
        image_url=resolve_badge_image_url(badge),
        alt_text=badge.alt_text,
        surface_theme=badge.surface_theme,  # type: ignore[arg-type]
        open_in_new_tab=badge.open_in_new_tab,
        rel_policy=badge.rel_policy,
        display_order=badge.display_order,
        custom_emblem=badge.custom_emblem_json,
    )


def to_admin_badge_dto(badge: FeaturedBadge) -> FeaturedBadgeAdminItem:
    return FeaturedBadgeAdminItem(
        id=badge.id,
        platform_name=badge.platform_name,
        slug=badge.slug,
        eyebrow_text=badge.eyebrow_text,
        listing_url=badge.listing_url,
        asset_type=badge.asset_type,  # type: ignore[arg-type]
        badge_image_path=badge.badge_image_path,
        external_image_url=badge.external_image_url,
        image_url=resolve_badge_image_url(badge),
        alt_text=badge.alt_text,
        surface_theme=badge.surface_theme,  # type: ignore[arg-type]
        open_in_new_tab=badge.open_in_new_tab,
        rel_policy=badge.rel_policy,
        display_order=badge.display_order,
        is_active=badge.is_active,
        verification_status=badge.verification_status,  # type: ignore[arg-type]
        last_verified_at=badge.last_verified_at,
        last_http_status=badge.last_http_status,
        verification_notes=badge.verification_notes,
        embed_snippet_raw=badge.embed_snippet_raw,
        custom_emblem_json=badge.custom_emblem_json,
        created_by_user_id=badge.created_by_user_id,
        updated_by_user_id=badge.updated_by_user_id,
        created_at=badge.created_at,
        updated_at=badge.updated_at,
    )


def build_summary_counts(badges: List[FeaturedBadge]) -> FeaturedBadgeSummaryCounts:
    total = len(badges)
    active = sum(1 for b in badges if b.is_active)
    pending = sum(
        1 for b in badges if b.verification_status in ("unverified", "pending_listing")
    )
    flagged = sum(
        1 for b in badges if b.verification_status in ("needs_review", "unavailable")
    )
    return FeaturedBadgeSummaryCounts(
        total=total,
        active=active,
        pending_verification=pending,
        needs_review_or_unavailable=flagged,
    )


def _default_dns_resolver(hostname: str, port: int) -> List[str]:
    infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    ips: List[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0]:
            ip_val = sockaddr[0].split("%", 1)[0]
            if ip_val not in ips:
                ips.append(ip_val)
    return ips


def validate_url_dns_ssrf(
    url: str,
    dns_resolver: Optional[Callable[[str, int], List[str]]] = None,
) -> Tuple[str, List[str]]:
    """
    Validates HTTPS URL structure AND resolves DNS to ensure every target IP is safe
    (non-private, non-loopback, non-link-local, non-metadata, non-reserved).
    """
    clean_url = validate_strict_https_url(url, "listing_url")
    parsed = urlparse(clean_url)
    hostname = (parsed.hostname or "").strip().strip("[]").lower().rstrip(".")
    port = parsed.port or 443

    if hostname in BLOCKED_HOSTNAMES or any(
        hostname.endswith(f".{b}") for b in BLOCKED_HOSTNAMES
    ):
        raise ValueError(f"Blocked internal hostname: {hostname}")

    resolver_fn = dns_resolver or _default_dns_resolver
    try:
        resolved_ips = resolver_fn(hostname, port)
    except Exception as exc:
        raise ValueError(f"Could not resolve public DNS for host '{hostname}'.") from exc

    if not resolved_ips:
        raise ValueError(f"No DNS addresses resolved for host '{hostname}'.")

    for ip_str in resolved_ips:
        safe_ok, reason = is_safe_ip(ip_str)
        if not safe_ok:
            raise ValueError(
                f"DNS resolution for '{hostname}' returned unsafe target IP '{ip_str}': {reason}"
            )

    return clean_url, resolved_ips


def _analyze_verification_response(
    status_code: int, body_text: str
) -> Tuple[str, Optional[bool], Optional[bool], str]:
    lowered = (body_text or "").lower()
    mentions_sitesecura = "sitesecura" in lowered

    has_noindex = False
    for meta_tag in _ROBOTS_META_RE.findall(body_text or ""):
        if "noindex" in meta_tag.lower():
            has_noindex = True
            break

    title_match = _TITLE_RE.search(body_text or "")
    title_text = " ".join((title_match.group(1) if title_match else "").split()).strip()
    title_lower = title_text.lower()

    if status_code == 200:
        if "unavailable" in title_lower or "not found" in title_lower:
            return (
                "unavailable",
                mentions_sitesecura,
                has_noindex,
                f"HTTP 200 returned an unavailable title ('{title_text}').",
            )
        if mentions_sitesecura and not has_noindex:
            return (
                "verified_live",
                True,
                False,
                "Listing returned HTTP 200, references SiteSecura, and is indexable.",
            )
        if mentions_sitesecura and has_noindex:
            return (
                "needs_review",
                True,
                True,
                "Listing returned HTTP 200 and mentions SiteSecura, but carries meta robots noindex.",
            )
        return (
            "needs_review",
            False,
            has_noindex,
            "URL returned HTTP 200, but 'SiteSecura' was not detected in the response body.",
        )

    if status_code in (404, 410):
        return (
            "pending_listing",
            mentions_sitesecura,
            has_noindex,
            f"Listing URL returned HTTP {status_code}; listing does not appear live yet.",
        )

    if status_code in (403, 429):
        return (
            "needs_review",
            mentions_sitesecura,
            has_noindex,
            f"Directory returned HTTP {status_code} (access restricted or rate-limited; manual review required).",
        )

    if status_code >= 500:
        return (
            "unavailable",
            mentions_sitesecura,
            has_noindex,
            f"Directory returned HTTP {status_code} (service unavailable / project unavailable).",
        )

    return (
        "needs_review",
        mentions_sitesecura,
        has_noindex,
        f"Listing returned HTTP {status_code}; manual review recommended.",
    )


async def verify_badge_listing_url(
    db: AsyncSession,
    badge: FeaturedBadge,
    actor_user_id: uuid.UUID,
    ip_address: Optional[str] = None,
    dns_resolver: Optional[Callable[[str, int], List[str]]] = None,
    http_client_factory: Optional[Callable[[], httpx.AsyncClient]] = None,
) -> Dict[str, Any]:
    """
    Executes SSRF-safe bounded HTTP verification for a FeaturedBadge listing_url.
    Updates verification telemetry ONLY — never auto-activates `is_active`.
    """
    try:
        current_url, _ = validate_url_dns_ssrf(
            badge.listing_url, dns_resolver=dns_resolver
        )
    except ValueError as ssrf_err:
        now_utc = datetime.now(timezone.utc)
        badge.last_verified_at = now_utc
        badge.last_http_status = None
        badge.verification_status = "needs_review"
        badge.updated_by_user_id = actor_user_id
        await db.commit()
        await db.refresh(badge)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Listing URL failed SSRF safety verification: {ssrf_err}",
        ) from ssrf_err

    client_factory = http_client_factory or (
        lambda: httpx.AsyncClient(
            timeout=VERIFY_TIMEOUT_SECONDS,
            follow_redirects=False,
            headers={
                "User-Agent": "SiteSecura-DirectoryVerifier/1.0 (+https://sitesecura.com)"
            },
        )
    )

    final_url = current_url
    status_code: Optional[int] = None
    body_text = ""
    suggested_status = "needs_review"
    mentions_sitesecura: Optional[bool] = None
    has_noindex: Optional[bool] = None
    summary = "Verification completed."

    try:
        async with client_factory() as client:
            for _hop in range(VERIFY_MAX_REDIRECTS + 1):
                # Re-validate current hop URL & DNS before every outbound request
                validated_hop, _ = validate_url_dns_ssrf(
                    final_url, dns_resolver=dns_resolver
                )
                async with client.stream("GET", validated_hop) as resp:
                    status_code = resp.status_code
                    if 300 <= status_code < 400 and resp.headers.get("location"):
                        next_url = urljoin(validated_hop, resp.headers["location"].strip())
                        validate_url_dns_ssrf(next_url, dns_resolver=dns_resolver)
                        final_url = next_url
                        continue

                    chunks: List[bytes] = []
                    total_bytes = 0
                    async for chunk in resp.aiter_bytes():
                        if not chunk:
                            continue
                        remaining = VERIFY_MAX_BYTES - total_bytes
                        if remaining <= 0:
                            break
                        chunks.append(chunk[:remaining])
                        total_bytes += min(len(chunk), remaining)
                        if total_bytes >= VERIFY_MAX_BYTES:
                            break
                    body_text = b"".join(chunks).decode("utf-8", errors="ignore")
                    break
            else:
                suggested_status = "needs_review"
                summary = f"Exceeded maximum redirect limit ({VERIFY_MAX_REDIRECTS})."
                status_code = None

        if status_code is not None:
            suggested_status, mentions_sitesecura, has_noindex, summary = (
                _analyze_verification_response(status_code, body_text)
            )
    except ValueError as redirect_ssrf_err:
        now_utc = datetime.now(timezone.utc)
        badge.last_verified_at = now_utc
        badge.last_http_status = status_code
        badge.verification_status = "needs_review"
        badge.updated_by_user_id = actor_user_id
        await db.commit()
        await db.refresh(badge)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Blocked unsafe redirect target during verification: {redirect_ssrf_err}",
        ) from redirect_ssrf_err
    except httpx.TimeoutException:
        status_code = None
        suggested_status = "unavailable"
        summary = f"Verification request timed out after {VERIFY_TIMEOUT_SECONDS:.0f}s."
    except httpx.HTTPError as http_err:
        status_code = None
        suggested_status = "unavailable"
        summary = f"Network error during verification: {type(http_err).__name__}."

    now_utc = datetime.now(timezone.utc)
    prev_status = badge.verification_status
    badge.last_verified_at = now_utc
    badge.last_http_status = status_code
    badge.verification_status = suggested_status
    badge.updated_by_user_id = actor_user_id
    # Invariant: verification NEVER changes badge.is_active automatically

    await db.commit()
    await db.refresh(badge)

    await record_audit_event(
        db=db,
        action="featured_badge.verified",
        entity_type="featured_badge",
        user_id=actor_user_id,
        entity_id=str(badge.id),
        metadata={
            "slug": badge.slug,
            "listing_url": badge.listing_url,
            "previous_status": prev_status,
            "new_status": suggested_status,
            "http_status": status_code,
            "mentions_sitesecura": mentions_sitesecura,
            "has_noindex": has_noindex,
        },
        ip_address=ip_address,
    )
    await db.commit()

    return {
        "badge": badge,
        "http_status": status_code,
        "final_url": final_url,
        "mentions_sitesecura": mentions_sitesecura,
        "has_noindex": has_noindex,
        "suggested_status": suggested_status,
        "summary": summary,
    }


def _resolve_featured_badges_revalidate_target() -> Optional[str]:
    explicit = (getattr(settings, "FEATURED_BADGES_REVALIDATE_URL", None) or "").strip()
    if explicit:
        return explicit
    blog_url = (getattr(settings, "NEXT_REVALIDATE_URL", None) or "").strip()
    if not blog_url:
        return None
    if "/api/revalidate/blog" in blog_url:
        return blog_url.replace("/api/revalidate/blog", "/api/revalidate/featured-badges")
    parsed = urlparse(blog_url)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme}://{parsed.netloc}/api/revalidate/featured-badges"
    return None


async def trigger_featured_badges_revalidation(
    action: str = "revalidate_featured_badges",
) -> bool:
    """
    Non-blocking webhook notifier to Next.js /api/revalidate/featured-badges.
    Uses a short timeout, never logs secrets, and never blocks admin DB mutations if Next.js is down.
    """
    url = _resolve_featured_badges_revalidate_target()
    secret = (
        getattr(settings, "FEATURED_BADGES_REVALIDATE_SECRET", None)
        or getattr(settings, "BLOG_REVALIDATE_SECRET", None)
        or ""
    ).strip()
    if not url or not secret:
        return False

    try:
        async with httpx.AsyncClient(timeout=2.0) as client:
            resp = await client.post(
                url,
                json={"action": action},
                headers={"x-revalidate-secret": secret},
            )
            return resp.status_code < 400
    except Exception as exc:
        logger.warning(
            "featured_badges_revalidation_failed action=%s error_type=%s",
            action,
            type(exc).__name__,
        )
        return False


async def list_public_active_badges(db: AsyncSession) -> List[FeaturedBadge]:
    stmt = (
        select(FeaturedBadge)
        .where(FeaturedBadge.is_active.is_(True))
        .order_by(asc(FeaturedBadge.display_order), asc(FeaturedBadge.created_at))
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def list_admin_badges(db: AsyncSession) -> List[FeaturedBadge]:
    stmt = select(FeaturedBadge).order_by(
        asc(FeaturedBadge.display_order), asc(FeaturedBadge.created_at)
    )
    res = await db.execute(stmt)
    return list(res.scalars().all())


async def create_featured_badge(
    db: AsyncSession,
    payload: FeaturedBadgeCreateRequest,
    actor_user_id: uuid.UUID,
    ip_address: Optional[str] = None,
) -> FeaturedBadge:
    slug = normalize_featured_badge_slug(payload.slug or payload.platform_name)
    existing = await db.execute(select(FeaturedBadge).where(FeaturedBadge.slug == slug))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A featured badge with slug '{slug}' already exists.",
        )

    badge = FeaturedBadge(
        id=uuid.uuid4(),
        platform_name=payload.platform_name,
        slug=slug,
        eyebrow_text=payload.eyebrow_text,
        listing_url=payload.listing_url,
        asset_type=payload.asset_type,
        badge_image_path=payload.badge_image_path,
        external_image_url=payload.external_image_url,
        alt_text=payload.alt_text or f"Featured on {payload.platform_name}",
        surface_theme=payload.surface_theme,
        open_in_new_tab=payload.open_in_new_tab,
        rel_policy=payload.rel_policy,
        display_order=payload.display_order,
        is_active=payload.is_active,
        verification_status=payload.verification_status,
        verification_notes=payload.verification_notes,
        embed_snippet_raw=payload.embed_snippet_raw,
        custom_emblem_json=payload.custom_emblem_json,
        created_by_user_id=actor_user_id,
        updated_by_user_id=actor_user_id,
    )
    db.add(badge)
    try:
        await db.commit()
        await db.refresh(badge)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Badge slug '{slug}' violates uniqueness constraints.",
        ) from exc

    await record_audit_event(
        db=db,
        action="featured_badge.created",
        entity_type="featured_badge",
        user_id=actor_user_id,
        entity_id=str(badge.id),
        metadata={
            "slug": badge.slug,
            "platform_name": badge.platform_name,
            "asset_type": badge.asset_type,
            "is_active": badge.is_active,
            "verification_status": badge.verification_status,
        },
        ip_address=ip_address,
    )
    await db.commit()

    if badge.is_active:
        await trigger_featured_badges_revalidation("created_active")
    return badge


async def update_featured_badge(
    db: AsyncSession,
    badge: FeaturedBadge,
    payload: FeaturedBadgeUpdateRequest,
    actor_user_id: uuid.UUID,
    ip_address: Optional[str] = None,
) -> FeaturedBadge:
    updates = payload.model_dump(exclude_unset=True)
    if not updates:
        return badge

    before_active = badge.is_active
    before_snapshot = {
        k: getattr(badge, k)
        for k in updates.keys()
        if hasattr(badge, k) and k != "embed_snippet_raw"
    }

    if "slug" in updates and updates["slug"] != badge.slug:
        dup = await db.execute(
            select(FeaturedBadge).where(
                FeaturedBadge.slug == updates["slug"],
                FeaturedBadge.id != badge.id,
            )
        )
        if dup.scalar_one_or_none() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another badge already uses slug '{updates['slug']}'.",
            )

    if "external_image_url" in updates and updates["external_image_url"] == "":
        updates["external_image_url"] = None
    if "eyebrow_text" in updates and updates["eyebrow_text"] == "":
        updates["eyebrow_text"] = None

    for k, v in updates.items():
        setattr(badge, k, v)

    # Post-merge invariant check
    if badge.asset_type == "uploaded_asset" and not badge.badge_image_path:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="badge_image_path is required when asset_type is 'uploaded_asset'.",
        )
    if badge.asset_type == "external_url" and not badge.external_image_url:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="external_image_url is required when asset_type is 'external_url'.",
        )

    badge.updated_by_user_id = actor_user_id
    try:
        await db.commit()
        await db.refresh(badge)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Failed to update badge due to uniqueness conflict.",
        ) from exc

    after_active = badge.is_active
    if not before_active and after_active:
        audit_action = "featured_badge.activated"
    elif before_active and not after_active:
        audit_action = "featured_badge.deactivated"
    else:
        audit_action = "featured_badge.updated"

    after_snapshot = {
        k: getattr(badge, k)
        for k in updates.keys()
        if hasattr(badge, k) and k != "embed_snippet_raw"
    }

    await record_audit_event(
        db=db,
        action=audit_action,
        entity_type="featured_badge",
        user_id=actor_user_id,
        entity_id=str(badge.id),
        metadata={
            "slug": badge.slug,
            "before": before_snapshot,
            "after": after_snapshot,
        },
        ip_address=ip_address,
    )
    await db.commit()

    if before_active or after_active:
        await trigger_featured_badges_revalidation(audit_action)
    return badge


async def reorder_featured_badges(
    db: AsyncSession,
    ordered_ids: List[uuid.UUID],
    actor_user_id: uuid.UUID,
    ip_address: Optional[str] = None,
) -> List[FeaturedBadge]:
    all_badges = await list_admin_badges(db)
    by_id = {b.id: b for b in all_badges}
    missing = [str(bid) for bid in ordered_ids if bid not in by_id]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Badge ID(s) not found: {', '.join(missing)}",
        )

    # Apply explicit order first, then preserve any omitted items deterministically after
    ordered_set = set(ordered_ids)
    remainder = [b.id for b in all_badges if b.id not in ordered_set]
    final_sequence = list(ordered_ids) + remainder

    for idx, bid in enumerate(final_sequence):
        badge = by_id[bid]
        badge.display_order = idx
        badge.updated_by_user_id = actor_user_id

    await db.commit()

    await record_audit_event(
        db=db,
        action="featured_badge.reordered",
        entity_type="featured_badge",
        user_id=actor_user_id,
        entity_id=",".join(str(x) for x in final_sequence[:10]),
        metadata={
            "ordered_ids": [str(x) for x in final_sequence],
            "count": len(final_sequence),
        },
        ip_address=ip_address,
    )
    await db.commit()

    await trigger_featured_badges_revalidation("reordered")
    return await list_admin_badges(db)


async def delete_featured_badge(
    db: AsyncSession,
    badge: FeaturedBadge,
    actor_user_id: uuid.UUID,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    badge_id = str(badge.id)
    slug = badge.slug
    was_active = badge.is_active
    platform_name = badge.platform_name

    await db.delete(badge)
    await db.commit()

    await record_audit_event(
        db=db,
        action="featured_badge.deleted",
        entity_type="featured_badge",
        user_id=actor_user_id,
        entity_id=badge_id,
        metadata={
            "slug": slug,
            "platform_name": platform_name,
            "was_active": was_active,
        },
        ip_address=ip_address,
    )
    await db.commit()

    if was_active:
        await trigger_featured_badges_revalidation("deleted_active")

    return {"status": "deleted", "id": badge_id, "slug": slug}
