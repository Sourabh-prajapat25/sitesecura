"""
Scanly API - Isolated Badge Asset Processor & Strict SVG Sanitizer
Never alters or weakens general CMS image processing in app.services.image_processing.
"""
import hashlib
import os
import re
from typing import Any, Dict, Optional
import xml.etree.ElementTree as stdlib_et

try:
    import defusedxml.ElementTree as safe_et  # type: ignore
except ImportError:  # pragma: no cover - fallback pre-hardens stdlib XML parsing
    safe_et = None

from fastapi import HTTPException, status

from app.services.image_processing import (
    process_and_validate_image,
    sanitize_filename,
)

MAX_BADGE_RASTER_BYTES = 1 * 1024 * 1024  # 1 MB limit for badge rasters
MAX_BADGE_SVG_BYTES = 100 * 1024  # 100 KB limit for sanitized badge SVGs

_ALLOWED_SVG_TAGS = {
    "svg",
    "g",
    "path",
    "rect",
    "circle",
    "ellipse",
    "line",
    "polyline",
    "polygon",
    "defs",
    "lineargradient",
    "radialgradient",
    "stop",
    "title",
    "desc",
    "clippath",
    "text",
    "tspan",
}

_FORBIDDEN_SVG_TAGS = {
    "script",
    "foreignobject",
    "iframe",
    "object",
    "embed",
    "image",
    "use",
    "a",
    "style",
    "link",
    "meta",
    "audio",
    "video",
    "canvas",
    "animate",
    "animatemotion",
    "animatetransform",
    "set",
    "handler",
}

_ALLOWED_SVG_ATTRS = {
    "id",
    "viewbox",
    "width",
    "height",
    "xmlns",
    "fill",
    "fill-opacity",
    "fill-rule",
    "clip-rule",
    "clip-path",
    "stroke",
    "stroke-width",
    "stroke-opacity",
    "stroke-linecap",
    "stroke-linejoin",
    "stroke-dasharray",
    "stroke-dashoffset",
    "opacity",
    "d",
    "x",
    "y",
    "x1",
    "y1",
    "x2",
    "y2",
    "cx",
    "cy",
    "r",
    "rx",
    "ry",
    "dx",
    "dy",
    "points",
    "transform",
    "offset",
    "stop-color",
    "stop-opacity",
    "gradientunits",
    "gradienttransform",
    "preserveaspectratio",
    "font-family",
    "font-size",
    "font-weight",
    "letter-spacing",
    "text-anchor",
    "dominant-baseline",
    "role",
    "aria-label",
}

_LOCAL_URL_FRAGMENT_RE = re.compile(r"^url\(#[-a-zA-Z0-9_]+\)$", re.IGNORECASE)
_UNSAFE_XML_DECL_RE = re.compile(
    r"<!\s*(?:doctype|entity|element|attlist|notation)|<\?\s*xml-stylesheet",
    re.IGNORECASE,
)


def _local_name(tag_or_attr: str) -> str:
    if "}" in tag_or_attr:
        return tag_or_attr.rsplit("}", 1)[-1]
    return tag_or_attr


def _validate_svg_attribute_value(attr_lower: str, value: str) -> None:
    stripped = (value or "").strip()
    lowered = stripped.lower()

    if any(
        bad in lowered
        for bad in ("javascript:", "vbscript:", "data:", "@import", "expression(", "<script")
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"SVG attribute '{attr_lower}' contains unsafe active content.",
        )

    if "http://" in lowered or "https://" in lowered or "//" in lowered:
        # Namespace URI on root <svg xmlns="http://www.w3.org/2000/svg"> is allowed strictly for xmlns
        if attr_lower == "xmlns" and stripped in (
            "http://www.w3.org/2000/svg",
            "http://www.w3.org/2000/svg/",
        ):
            return
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"External references are prohibited in SVG badge assets ('{attr_lower}').",
        )

    if "url(" in lowered:
        if attr_lower in ("fill", "stroke", "clip-path") and _LOCAL_URL_FRAGMENT_RE.match(stripped):
            return
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only local fragment references url(#id) are allowed in SVG attribute '{attr_lower}'.",
        )


def _sanitize_svg_element(elem: stdlib_et.Element, depth: int = 0) -> stdlib_et.Element:
    if depth > 24:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SVG nesting depth exceeds safety limit.",
        )

    raw_tag = str(elem.tag)
    if raw_tag.startswith("<") or callable(elem.tag):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported XML construct in SVG.",
        )

    tag_local = _local_name(raw_tag)
    tag_lower = tag_local.lower()
    if tag_lower in _FORBIDDEN_SVG_TAGS or tag_lower not in _ALLOWED_SVG_TAGS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported or prohibited SVG element '<{tag_local}>'.",
        )

    clean_attrs: Dict[str, str] = {}
    for attr_key, attr_val in elem.attrib.items():
        attr_local = _local_name(attr_key)
        attr_lower = attr_local.lower()

        if attr_lower.startswith("on"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Event handler attribute '{attr_local}' is strictly prohibited in SVG.",
            )
        if attr_lower in ("href", "xlink:href", "src", "style"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Attribute '{attr_local}' is prohibited in SVG badge assets.",
            )
        if attr_lower not in _ALLOWED_SVG_ATTRS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Disallowed SVG attribute '{attr_local}'.",
            )
        _validate_svg_attribute_value(attr_lower, str(attr_val))
        # Preserve canonical camelCase for standard SVG attributes where helpful
        clean_key = (
            "viewBox"
            if attr_lower == "viewbox"
            else "preserveAspectRatio"
            if attr_lower == "preserveaspectratio"
            else "gradientUnits"
            if attr_lower == "gradientunits"
            else "gradientTransform"
            if attr_lower == "gradienttransform"
            else attr_lower
        )
        clean_attrs[clean_key] = str(attr_val)

    if tag_lower == "svg":
        clean_attrs["xmlns"] = "http://www.w3.org/2000/svg"

    clean_elem = stdlib_et.Element(
        tag_local if tag_lower != "clippath" else "clipPath", clean_attrs
    )
    if elem.text and elem.text.strip():
        if "<" in elem.text or ">" in elem.text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Text node contains prohibited markup.",
            )
        clean_elem.text = elem.text.strip()

    for child in list(elem):
        clean_child = _sanitize_svg_element(child, depth=depth + 1)
        clean_elem.append(clean_child)

    return clean_elem


def _parse_numeric_dimension(raw: Optional[str]) -> Optional[int]:
    if not raw:
        return None
    m = re.match(r"^\s*(\d+(?:\.\d+)?)\s*(?:px)?\s*$", str(raw), re.IGNORECASE)
    if not m:
        return None
    val = int(round(float(m.group(1))))
    return val if 1 <= val <= 4096 else None


def sanitize_and_validate_svg(raw_bytes: bytes, original_filename: str) -> Dict[str, Any]:
    if len(raw_bytes) > MAX_BADGE_SVG_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="SVG badge exceeds maximum allowed size of 100 KB.",
        )
    if len(raw_bytes) < 16 or b"\x00" in raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SVG file is empty or contains invalid binary bytes.",
        )

    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SVG file must be valid UTF-8 text.",
        ) from exc

    if _UNSAFE_XML_DECL_RE.search(text):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="DOCTYPE, entity declarations, and XML stylesheets are strictly prohibited in SVG.",
        )

    try:
        parser = safe_et if safe_et is not None else stdlib_et
        root = parser.fromstring(text)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded SVG is malformed and could not be safely parsed.",
        ) from exc

    if _local_name(str(root.tag)).lower() != "svg":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Root element of SVG upload must be <svg>.",
        )

    clean_root = _sanitize_svg_element(root)
    serialized = stdlib_et.tostring(clean_root, encoding="utf-8", method="xml")

    width = _parse_numeric_dimension(clean_root.attrib.get("width"))
    height = _parse_numeric_dimension(clean_root.attrib.get("height"))
    if (width is None or height is None) and clean_root.attrib.get("viewBox"):
        parts = re.split(r"[\s,]+", clean_root.attrib["viewBox"].strip())
        if len(parts) == 4:
            try:
                vb_w = int(round(float(parts[2])))
                vb_h = int(round(float(parts[3])))
                if width is None and 1 <= vb_w <= 4096:
                    width = vb_w
                if height is None and 1 <= vb_h <= 4096:
                    height = vb_h
            except ValueError:
                pass

    return {
        "processed_bytes": serialized,
        "width": width,
        "height": height,
        "file_size": len(serialized),
        "mime_type": "image/svg+xml",
        "format": "SVG",
        "checksum": hashlib.sha256(serialized).hexdigest(),
        "extension": ".svg",
        "sanitized_filename": sanitize_filename(original_filename),
    }


def process_and_validate_badge_asset(
    raw_bytes: bytes,
    original_filename: str,
    declared_content_type: str = "",
) -> Dict[str, Any]:
    """
    Isolated validator for admin Featured Badge uploads:
    - Raster images (PNG, WebP, JPG/JPEG): max 1 MB, decoded & re-encoded via Pillow (EXIF stripped)
    - Vector SVG: max 100 KB, strict XML/element/attribute allowlist sanitization
    """
    ext = os.path.splitext((original_filename or "").strip().lower())[1]
    mime = (declared_content_type or "").split(";")[0].strip().lower()
    head = raw_bytes[:1024].lstrip().lower()

    is_svg_candidate = (
        ext == ".svg"
        or mime == "image/svg+xml"
        or head.startswith(b"<svg")
        or (head.startswith(b"<?xml") and b"<svg" in head)
    )

    if is_svg_candidate:
        if ext and ext != ".svg":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SVG payload does not match its file extension.",
            )
        return sanitize_and_validate_svg(raw_bytes, original_filename)

    if len(raw_bytes) > MAX_BADGE_RASTER_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Badge raster image exceeds the maximum allowed size of 1 MB.",
        )

    return process_and_validate_image(
        raw_bytes=raw_bytes,
        original_filename=original_filename,
        declared_content_type=declared_content_type,
    )
