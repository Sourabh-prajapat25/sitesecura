"""SiteSecura SOCIAL-A1 Static Asset, Metadata & Crawler Configuration Tests."""

from __future__ import annotations

import glob
import os
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "apps" / "web"
PUBLIC_OG_DIR = WEB_DIR / "public" / "og"
APP_DIR = WEB_DIR / "src" / "app"

EXPECTED_OG_ASSETS = [
    # Legacy A1/OG1 fallback assets preserved intact
    "sitesecura-og.png",
    "sitesecura-scanner-og.png",
    "sitesecura-monitoring-og.png",
    "sitesecura-pricing-og.png",
    "sitesecura-blog-og.png",
    "sitesecura-docs-og.png",
    # OG3 Light-Theme 15-image collection
    "sitesecura-home-v2.png",
    "sitesecura-pricing-v2.png",
    "sitesecura-features-v2.png",
    "sitesecura-scanner-v2.png",
    "sitesecura-monitoring-v2.png",
    "sitesecura-ai-advisor-v2.png",
    "sitesecura-reports-v2.png",
    "sitesecura-agency-v2.png",
    "sitesecura-partners-v2.png",
    "sitesecura-tools-v2.png",
    "sitesecura-blog-v2.png",
    "sitesecura-docs-v2.png",
    "sitesecura-company-v2.png",
    "sitesecura-trust-v2.png",
    "sitesecura-status-v2.png",
]

PRIVATE_ROBOTS_FILES = [
    APP_DIR / "admin" / "layout.tsx",
    APP_DIR / "dashboard" / "layout.tsx",
    APP_DIR / "scan" / "layout.tsx",
    APP_DIR / "auth" / "layout.tsx",
    APP_DIR / "billing" / "layout.tsx",
    APP_DIR / "onboarding" / "layout.tsx",
    APP_DIR / "login" / "layout.tsx",
    APP_DIR / "register" / "layout.tsx",
    APP_DIR / "forgot-password" / "layout.tsx",
    APP_DIR / "verify-email" / "layout.tsx",
    APP_DIR / "verified" / "[token]" / "page.tsx",
]


def _read_png_dimensions(path: Path) -> tuple[int, int]:
    raw = path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} is not a valid PNG signature"
    assert raw[12:16] == b"IHDR", f"{path.name} missing IHDR chunk"
    width, height = struct.unpack(">II", raw[16:24])
    return width, height


def test_og_png_assets_exist_with_exact_1200x630_dimensions():
    for filename in EXPECTED_OG_ASSETS:
        asset_path = PUBLIC_OG_DIR / filename
        assert asset_path.is_file(), f"Missing OG asset: {asset_path}"
        width, height = _read_png_dimensions(asset_path)
        assert (width, height) == (1200, 630), (
            f"{filename} expected 1200x630, got {width}x{height}"
        )
        size_bytes = asset_path.stat().st_size
        assert 10_000 < size_bytes < 5 * 1024 * 1024, (
            f"{filename} unexpected size {size_bytes} bytes"
        )


def test_seo_library_has_no_broken_default_images_and_supports_raster_filtering():
    seo_src = (WEB_DIR / "src" / "lib" / "seo.ts").read_text(encoding="utf-8")
    assert "/images/og-default.png" not in seo_src
    assert "/images/logo.png" not in seo_src
    assert "isRasterSocialImageUrl" in seo_src
    assert "resolveSocialImage" in seo_src
    assert "buildSocialMetadata" in seo_src
    assert "/og/sitesecura-blog-v2.png" in seo_src
    assert "/og/sitesecura-home-v2.png" in seo_src


def test_public_pages_use_raster_social_images_not_svg():
    homepage_src = (APP_DIR / "page.tsx").read_text(encoding="utf-8")
    assert "sitesecura-logo.svg" not in homepage_src
    assert "SOCIAL_OG_IMAGES.default.path" in homepage_src

    layout_src = (APP_DIR / "layout.tsx").read_text(encoding="utf-8")
    assert "SOCIAL_OG_IMAGES.default.path" in layout_src

    features_src = (APP_DIR / "features" / "page.tsx").read_text(encoding="utf-8")
    assert "sitesecura-logo.svg" not in features_src

    about_src = (APP_DIR / "about" / "page.tsx").read_text(encoding="utf-8")
    assert "/icon.svg" not in about_src

    # Every public page/layout defining openGraph or twitter must either delegate
    # to buildSocialMetadata / buildArticleMetadata or include explicit images.
    for path_str in glob.glob(str(APP_DIR / "**" / "*.tsx"), recursive=True):
        file_path = Path(path_str)
        rel = file_path.relative_to(APP_DIR).as_posix()
        if rel.startswith(("admin/", "dashboard/")):
            continue
        text = file_path.read_text(encoding="utf-8")
        if "export const metadata" in text or "export function generateMetadata" in text or "export async function generateMetadata" in text:
            if "openGraph" in text or "twitter" in text:
                uses_helper = (
                    "buildSocialMetadata(" in text
                    or "buildArticleMetadata(" in text
                    or ("SOCIAL_OG_IMAGES" in text and "images:" in text)
                )
                assert uses_helper, f"{rel} defines openGraph/twitter without social image helper"


def test_robots_ts_allows_public_og_and_cms_media_while_disallowing_private_areas():
    robots_src = (APP_DIR / "robots.ts").read_text(encoding="utf-8")
    assert "/api/v1/media/" in robots_src
    assert "/og/" in robots_src
    for disallowed in ("/api/", "/dashboard/", "/admin/", "/scan/", "/auth/", "/billing/", "/verified/"):
        assert disallowed in robots_src


LEGAL_AND_TRUST_FILES = [
    APP_DIR / "privacy" / "page.tsx",
    APP_DIR / "terms" / "page.tsx",
    APP_DIR / "cookies" / "page.tsx",
    APP_DIR / "refunds" / "page.tsx",
    APP_DIR / "fair-usage" / "page.tsx",
    APP_DIR / "authorized-scanning" / "page.tsx",
    APP_DIR / "responsible-disclosure" / "page.tsx",
    APP_DIR / "security" / "page.tsx",
    APP_DIR / "service-availability" / "page.tsx",
    APP_DIR / "subprocessors" / "page.tsx",
    APP_DIR / "partners" / "terms" / "page.tsx",
]


def test_private_layouts_remain_noindex():
    for file_path in PRIVATE_ROBOTS_FILES:
        text = file_path.read_text(encoding="utf-8")
        assert re.search(r"index\s*:\s*false", text), (
            f"Private route missing index: false -> {file_path}"
        )


def test_legal_trust_and_home_pages_use_centralized_build_social_metadata():
    seo_src = (WEB_DIR / "src" / "lib" / "seo.ts").read_text(encoding="utf-8")
    referenced_og_files = set(re.findall(r'"/og/([^"]+)"', seo_src))
    assert referenced_og_files, "Expected SOCIAL_OG_IMAGES to reference /og/* files"
    for filename in referenced_og_files:
        assert (PUBLIC_OG_DIR / filename).is_file(), f"Preset references missing OG asset: {filename}"

    homepage_src = (APP_DIR / "page.tsx").read_text(encoding="utf-8")
    assert "buildSocialMetadata(" in homepage_src
    assert "export function generateMetadata" in homepage_src
    assert "const PRODUCTION_SITE_URL" not in homepage_src

    for file_path in LEGAL_AND_TRUST_FILES:
        text = file_path.read_text(encoding="utf-8")
        assert "buildSocialMetadata(" in text, f"{file_path} must delegate to buildSocialMetadata()"
        assert 'preset: "trust"' in text, f"{file_path} must use trust OG preset"
        assert "absoluteTitle: true" in text, f"{file_path} must preserve absoluteTitle"
        if file_path.parts[-3:] == ("partners", "terms", "page.tsx"):
            assert re.search(r"index\s*:\s*false", text), "/partners/terms must remain noindex"
        else:
            assert re.search(r"index\s*:\s*true", text), f"{file_path} must remain index: true"
