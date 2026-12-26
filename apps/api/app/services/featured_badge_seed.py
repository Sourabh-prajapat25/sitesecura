"""
Scanly API - Idempotent Seed Helper for Initial Homepage "Featured On" Directory Badges
All initial records default strictly to `is_active=False` and truthful `verification_status`.
Safe to run repeatedly without duplicating records or overwriting admin customizations.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.featured_badge import FeaturedBadge

logger = logging.getLogger(__name__)


def build_initial_featured_badge_records() -> List[Dict[str, Any]]:
    """
    Returns canonical seed definitions for the four initial directories inspected
    during Phase 1 and Phase 2. Every record starts inactive (`is_active=False`).
    """
    now_utc = datetime.now(timezone.utc)

    launched_tools_snippet = (
        '<a href="https://launched.tools/tools/sitesecura" target="_blank" rel="noopener" '
        'style="display:inline-flex;align-items:center;gap:8px;background:#FFFFFF;border:1px solid #D4D7C9;'
        'border-radius:10px;padding:8px 12px;text-decoration:none;font-family:sans-serif">'
        '<span style="width:22px;height:22px;border-radius:6px;background:#C6F94E;display:inline-flex;'
        'align-items:center;justify-content:center">'
        '<svg width="13" height="13" viewBox="128 120 264 264">'
        '<path d="M214 120 L392 120 L392 298 Z" fill="#15170F"></path>'
        '<path d="M156 356 L322 190" stroke="#15170F" stroke-width="78" fill="none"></path>'
        "</svg></span>"
        '<span style="display:flex;flex-direction:column;line-height:1.2">'
        '<span style="font-weight:700;font-size:12px;color:#15170F">Featured on launched.tools</span>'
        '<span style="font-size:10px;color:#878C79">REVIEWED ✓</span>'
        "</span></a>"
    )

    turbo0_snippet = (
        '<a href="https://turbo0.com/item/sitesecura" target="_blank" rel="noopener noreferrer">'
        '<img src="https://img.turbo0.com/badge-listed-light.svg" alt="Listed on Turbo0" '
        'style="height: 54px; width: auto;" /></a>'
    )

    return [
        {
            "platform_name": "Launched.tools",
            "slug": "launched-tools",
            "eyebrow_text": "Featured on",
            "listing_url": "https://launched.tools/tools/sitesecura",
            "asset_type": "custom_emblem_text",
            "badge_image_path": None,
            "external_image_url": None,
            "alt_text": "Featured on Launched.tools",
            "surface_theme": "light",
            "open_in_new_tab": True,
            "rel_policy": "noopener noreferrer",
            "display_order": 0,
            "is_active": False,
            "verification_status": "pending_listing",
            "last_verified_at": now_utc,
            "last_http_status": 404,
            "verification_notes": (
                "Listing URL https://launched.tools/tools/sitesecura returned HTTP 404 during inspection. "
                "launched.tools/submit specifies free listings publish once their reciprocal badge verifies on "
                "sitesecura.com. Keep inactive until listing verification completes; do not show 'REVIEWED' claim "
                "until confirmed."
            ),
            "embed_snippet_raw": launched_tools_snippet,
            "custom_emblem_json": {
                "emblem_kind": "launched_tools",
                "display_title": "Featured on launched.tools",
                "accent_bg": "#C6F94E",
                "accent_fg": "#15170F",
                "border_color": "#D4D7C9",
                "subtitle": None,
                "suppress_unverified_claim": "REVIEWED",
            },
        },
        {
            "platform_name": "Launchtory",
            "slug": "launchtory",
            "eyebrow_text": "Listed on",
            "listing_url": "https://launchtory.com/projects/sitesecura",
            "asset_type": "text_pill",
            "badge_image_path": None,
            "external_image_url": None,
            "alt_text": "Listed on Launchtory",
            "surface_theme": "light",
            "open_in_new_tab": True,
            "rel_policy": "noopener noreferrer",
            "display_order": 1,
            "is_active": False,
            "verification_status": "unavailable",
            "last_verified_at": now_utc,
            "last_http_status": 503,
            "verification_notes": (
                "URL https://launchtory.com/projects/sitesecura returned HTTP 503 Service Unavailable with "
                "title 'Project unavailable | Launchtory' and meta robots 'noindex, nofollow'. No official "
                "Launchtory badge graphic exists; render as a native SiteSecura text pill once public listing is live."
            ),
            "embed_snippet_raw": None,
            "custom_emblem_json": {
                "emblem_kind": "monogram",
                "display_title": "Listed on Launchtory",
                "monogram": "L",
            },
        },
        {
            "platform_name": "ToolDirs",
            "slug": "tooldirs",
            "eyebrow_text": "FEATURED ON",
            "listing_url": "https://tooldirs.com",
            "asset_type": "custom_emblem_text",
            "badge_image_path": None,
            "external_image_url": "https://tooldirs.com/badge/badge_dark.svg",
            "alt_text": "Featured on ToolDirs",
            "surface_theme": "dark",
            "open_in_new_tab": True,
            "rel_policy": "noopener noreferrer",
            "display_order": 2,
            "is_active": False,
            "verification_status": "needs_review",
            "last_verified_at": now_utc,
            "last_http_status": 200,
            "verification_notes": (
                "Direct SiteSecura profile URL on tooldirs.com is unconfirmed (/tool/sitesecura and /tools/sitesecura "
                "returned HTTP 404; homepage returned HTTP 200 without SiteSecura mention). Inspected upstream SVG "
                "assets: actual viewBox is 139x44 (not 200x54). Phase 1 observed broken white-on-white text in "
                "badge_light.svg (Phase 2 recheck observed #000000 fill, both embedding ~70 KB base64 PNG). Keep "
                "inactive until exact listing URL is verified; prefer verified dark badge inside a dark pill or a "
                "clean custom emblem card preserving 139:44 aspect ratio."
            ),
            "embed_snippet_raw": None,
            "custom_emblem_json": {
                "emblem_kind": "tooldirs",
                "display_title": "ToolDirs.com",
                "natural_width": 139,
                "natural_height": 44,
                "dark_asset_url": "https://tooldirs.com/badge/badge_dark.svg",
                "light_asset_url": "https://tooldirs.com/badge/badge_light.svg",
            },
        },
        {
            "platform_name": "Turbo0",
            "slug": "turbo0",
            "eyebrow_text": "Listed on",
            "listing_url": "https://turbo0.com/item/sitesecura",
            "asset_type": "external_url",
            "badge_image_path": None,
            "external_image_url": "https://img.turbo0.com/badge-listed-light.svg",
            "alt_text": "Listed on Turbo0",
            "surface_theme": "light",
            "open_in_new_tab": True,
            "rel_policy": "noopener noreferrer",
            "display_order": 3,
            "is_active": False,
            "verification_status": "unverified",
            "last_verified_at": now_utc,
            "last_http_status": 200,
            "verification_notes": (
                "HTTP check returned 200 OK for https://turbo0.com/item/sitesecura (mentions SiteSecura, "
                "title 'SiteSecura - Management - Turbo0', meta robots 'noindex, nofollow') and HTTP 200 "
                "image/svg+xml for https://img.turbo0.com/badge-listed-light.svg (viewBox 0 0 481.56 160.97, "
                "white #fff/#fefefe pill background with crisp dark outline/text, ratio ~2.99:1). Remains marked "
                "'unverified' and inactive until administrator reviews public indexability and confirms homepage inclusion."
            ),
            "embed_snippet_raw": turbo0_snippet,
            "custom_emblem_json": {
                "natural_width": 482,
                "natural_height": 161,
                "recommended_height_px": 54,
            },
        },
    ]


async def seed_initial_featured_badges(db: AsyncSession) -> Dict[str, Any]:
    """
    Idempotently inserts missing initial directory badge records.
    Never modifies existing rows, never activates records automatically, and never creates duplicate slugs.
    """
    records = build_initial_featured_badge_records()
    slugs = [r["slug"] for r in records]
    existing_res = await db.execute(
        select(FeaturedBadge.slug).where(FeaturedBadge.slug.in_(slugs))
    )
    existing_slugs = set(existing_res.scalars().all())

    created_slugs: List[str] = []
    skipped_slugs: List[str] = []

    for rec in records:
        if rec["slug"] in existing_slugs:
            skipped_slugs.append(rec["slug"])
            continue
        badge = FeaturedBadge(id=uuid.uuid4(), **rec)
        # Hard invariant: seed helper never auto-activates records
        badge.is_active = False
        db.add(badge)
        created_slugs.append(rec["slug"])

    if created_slugs:
        await db.commit()

    return {
        "created": created_slugs,
        "skipped": skipped_slugs,
        "total_defined": len(records),
    }


async def _run_cli() -> None:
    from app.db.session import AsyncSessionLocal

    async with AsyncSessionLocal() as session:
        summary = await seed_initial_featured_badges(session)
        print(f"Featured badge seed summary: {summary}")


if __name__ == "__main__":
    asyncio.run(_run_cli())
