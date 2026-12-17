"""
Regression & Asset Validation Suite — SiteSecura Brand Logo, Favicon & Google Search Icon
Verifies:
1. All coordinated square favicon and app icon assets exist with exact dimensions and valid headers.
2. Multi-resolution favicon.ico embeds 16x16, 32x32, and 48x48 frames.
3. Vector favicon.svg and app/icon.svg use a 1:1 square viewBox with valid XML/SVG markup.
4. Root layout declares a single consistent favicon strategy without SVG-in-apple-touch-icon or non-square icons.
5. Robots rules do not block public favicon or brand icon paths.
"""
from pathlib import Path
import struct
import xml.etree.ElementTree as ET
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "apps" / "web"
PUBLIC_DIR = WEB_DIR / "public"
APP_DIR = WEB_DIR / "src" / "app"


def _read_png_ihdr(path: Path) -> tuple[int, int]:
    raw = path.read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"{path.name} invalid PNG signature"
    assert raw[12:16] == b"IHDR", f"{path.name} missing IHDR"
    return struct.unpack(">II", raw[16:24])


def test_square_raster_favicon_and_app_icons_exist_with_exact_dimensions():
    expected_pngs = {
        "favicon-32x32.png": (32, 32, "RGBA"),
        "favicon-48x48.png": (48, 48, "RGBA"),
        "favicon-96x96.png": (96, 96, "RGBA"),
        "apple-touch-icon.png": (180, 180, "RGB"),  # Opaque background per Apple HIG
        "android-chrome-192x192.png": (192, 192, "RGBA"),
        "android-chrome-512x512.png": (512, 512, "RGBA"),
    }
    for filename, (exp_w, exp_h, exp_mode) in expected_pngs.items():
        p = PUBLIC_DIR / filename
        assert p.is_file(), f"Missing favicon PNG: {p}"
        assert _read_png_ihdr(p) == (exp_w, exp_h)
        with Image.open(p) as im:
            assert im.size == (exp_w, exp_h)
            assert im.width == im.height, f"{filename} must be 1:1 square"
            assert im.mode == exp_mode
            if exp_mode == "RGBA":
                assert im.getbbox() is not None


def test_multi_resolution_favicon_ico_contains_48x48_for_google_search():
    ico_path = PUBLIC_DIR / "favicon.ico"
    assert ico_path.is_file()
    with Image.open(ico_path) as ico:
        assert ico.format == "ICO"
        sizes = set(ico.info.get("sizes", []))
        assert {(16, 16), (32, 32), (48, 48)}.issubset(sizes), (
            f"favicon.ico missing required resolutions; found {sizes}"
        )


def test_vector_favicon_svg_and_app_icon_svg_are_valid_and_square():
    for svg_path in (PUBLIC_DIR / "favicon.svg", APP_DIR / "icon.svg"):
        assert svg_path.is_file(), f"Missing SVG icon: {svg_path}"
        content = svg_path.read_text(encoding="utf-8")
        assert "data:image/png" not in content, f"{svg_path.name} must not embed bitmap data URIs"
        root = ET.fromstring(content)
        assert root.tag.endswith("svg")
        assert root.attrib.get("width") == root.attrib.get("height"), f"{svg_path.name} must be square"
        vb_parts = [float(x) for x in root.attrib["viewBox"].split()]
        assert len(vb_parts) == 4 and vb_parts[2] == vb_parts[3] and vb_parts[2] > 0


def test_layout_favicon_metadata_is_consistent_and_google_compliant():
    layout_src = (APP_DIR / "layout.tsx").read_text(encoding="utf-8")
    assert '"/favicon.ico"' in layout_src
    assert '"/favicon-48x48.png"' in layout_src
    assert '"/favicon-96x96.png"' in layout_src
    assert '"/favicon-32x32.png"' in layout_src
    assert '"/favicon.svg"' in layout_src
    assert '"/apple-touch-icon.png"' in layout_src
    # Must never point metadata.icons or apple-touch-icon at non-square /brand/sitesecura-logo.svg
    icons_block = layout_src.split("icons:", 1)[1].split("verification:", 1)[0]
    assert "sitesecura-logo.svg" not in icons_block


def test_robots_does_not_disallow_favicon_or_brand_assets():
    robots_src = (APP_DIR / "robots.ts").read_text(encoding="utf-8")
    for blocked_pattern in ("/favicon", "/brand", "/*.png", "/*.ico", "/*.svg"):
        assert blocked_pattern not in robots_src
