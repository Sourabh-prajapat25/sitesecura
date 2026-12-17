"""
SiteSecura — Safe Blog Media WebP Derivative Generator
Scans MEDIA_ROOT/blog for original PNG/JPEG/WebP media assets and generates
non-destructive companion `.webp` (hero <=1200px) and `_card.webp` (card <=640px)
variants without overwriting or modifying original source files.

Usage:
  python scripts/optimize_blog_media.py [--root <dir>] [--force]
"""
import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
API_DIR = os.path.join(PROJECT_ROOT, "apps", "api")
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from app.core.config import settings
from app.services.image_processing import (
    derive_blog_variant_keys,
    generate_blog_webp_variants,
)
from app.services.media_storage import MediaStorage


def optimize_existing_blog_media(media_root: str, force: bool = False) -> dict:
    storage = MediaStorage(root_dir=media_root)
    blog_dir = os.path.join(storage.root_dir, "blog")
    summary = {"scanned_originals": 0, "generated": 0, "skipped_existing": 0, "errors": 0, "items": []}

    if not os.path.isdir(blog_dir):
        return summary

    for dirpath, _, filenames in os.walk(blog_dir):
        for fname in sorted(filenames):
            lower = fname.lower()
            # Skip already-generated derivative filenames
            if lower.endswith("_card.webp") or lower.endswith("_opt.webp"):
                continue
            ext = os.path.splitext(lower)[1]
            if ext not in (".png", ".jpg", ".jpeg", ".webp"):
                continue
            # If `.webp` exists alongside a `.png`/`.jpg` with same stem, treat `.webp` as derivative
            stem = os.path.splitext(fname)[0]
            if ext == ".webp" and any(
                os.path.isfile(os.path.join(dirpath, f"{stem}{orig_ext}"))
                for orig_ext in (".png", ".jpg", ".jpeg")
            ):
                continue

            full_path = os.path.join(dirpath, fname)
            rel_key = os.path.relpath(full_path, storage.root_dir).replace("\\", "/")
            variant_keys = derive_blog_variant_keys(rel_key)
            summary["scanned_originals"] += 1

            need_opt = force or not storage.exists(variant_keys["optimized"])
            need_thumb = force or not storage.exists(variant_keys["thumbnail"])
            if not need_opt and not need_thumb:
                summary["skipped_existing"] += 1
                continue

            try:
                with open(full_path, "rb") as f:
                    raw_bytes = f.read()
                variants = generate_blog_webp_variants(raw_bytes, rel_key)
                saved = {}
                for role, info in variants.items():
                    if force or not storage.exists(info["storage_key"]):
                        storage.save(info["bytes"], info["storage_key"])
                        summary["generated"] += 1
                    saved[role] = {
                        "key": info["storage_key"],
                        "width": info["width"],
                        "height": info["height"],
                        "bytes": info["file_size"],
                    }
                summary["items"].append({
                    "original": rel_key,
                    "original_bytes": len(raw_bytes),
                    "variants": saved,
                })
            except Exception as exc:
                summary["errors"] += 1
                summary["items"].append({"original": rel_key, "error": str(exc)})

    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate non-destructive WebP variants for blog media.")
    parser.add_argument("--root", default=None, help="Override MEDIA_ROOT path")
    parser.add_argument("--force", action="store_true", help="Overwrite existing derivative files")
    args = parser.parse_args()

    resolved_root = args.root or os.path.join(API_DIR, "storage", "media")
    if not os.path.isdir(resolved_root):
        resolved_root = settings.MEDIA_ROOT

    import json
    result = optimize_existing_blog_media(resolved_root, force=args.force)
    print(json.dumps(result, indent=2))
