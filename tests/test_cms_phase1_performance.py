"""
SiteSecura Blog - Phase 1 Performance Engineering Tests
Covers:
1. Blog listing summary payload (omits full content/faqs, preserves reading_time_minutes, search across content, wildcard escaping)
2. Bounded SQL-scored related posts (limit cap, score priority, published-only filter, metadata-free fallback)
3. Public HTTP Cache-Control / Vary / ETag / 304 Not Modified vs non-cached 404 & admin no-store
4. Companion blog WebP generation (PNG, RGBA transparency, JPEG EXIF strip/orientation, WebP, non-upscaling, invalid rejection, delete cleanup, missing-variant fallback)
5. Non-blocking Next.js cache revalidation webhook trigger on publish/update/unpublish/delete
"""

import io
import os
import sys
import uuid
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Tuple

import pytest
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker, selectinload

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.cms import BlogPost, BlogCategory, BlogTag, BlogAuthor, BlogPostTag, MediaAsset
from app.core.rate_limit import _memory_rate_limits
from app.core.config import settings
from app.api.v1 import cms as cms_module
from app.services.image_processing import (
    derive_blog_variant_keys,
    generate_blog_webp_variants,
    process_and_validate_image,
)
from app.services.media_storage import media_storage

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_cms_phase1_perf.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _sqlite_fk_pragma(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingAsyncSessionLocal = async_sessionmaker(
    bind=test_async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

test_sync_engine = create_engine(
    TEST_SYNC_DB_URL,
    connect_args={"check_same_thread": False},
)

TestingSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def override_get_db():
    async with TestingAsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def override_get_sync_db():
    return TestingSyncSessionLocal()


@pytest.fixture(autouse=True, scope="module")
def setup_test_database():
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass

    Base.metadata.create_all(bind=test_sync_engine)

    async def init_async():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(init_async())
    yield

    try:
        test_sync_engine.dispose()
    except Exception:
        pass
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clean_state(monkeypatch, tmp_path):
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "SyncSessionLocal", TestingSyncSessionLocal)
    monkeypatch.setattr(session_module, "get_sync_db", override_get_sync_db)
    media_dir = str(tmp_path / "media")
    os.makedirs(media_dir, exist_ok=True)
    monkeypatch.setattr(media_storage, "root_dir", media_dir)
    _memory_rate_limits.clear()
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)


def _create_admin_fixture() -> dict:
    uid = "cmsperfadmin"
    email = "admin_perf@sitesecura.test"

    async def _seed():
        async with TestingAsyncSessionLocal() as session:
            existing = (
                await session.execute(select(User).where(User.firebase_uid == uid))
            ).scalar_one_or_none()
            if existing:
                return existing
            org_id = uuid.uuid4()
            user_id = uuid.uuid4()
            org = Organization(
                id=org_id,
                name="CMS Perf Test Org",
                type="personal",
                owner_id=user_id,
            )
            session.add(org)
            user = User(
                id=user_id,
                email=email,
                firebase_uid=uid,
                name="CMS Perf Admin",
                role="admin",
                organization_id=org_id,
                is_active=True,
            )
            session.add(user)
            session.add(
                OrganizationMember(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    user_id=user_id,
                    role="admin",
                )
            )
            await session.commit()
            return user

    asyncio.run(_seed())
    return {"Authorization": f"Bearer dev-token-{uid}-admin"}


def _make_image_bytes(fmt: str, size: Tuple[int, int], mode: str = "RGB", exif_orientation: int = None) -> bytes:
    color = (30, 144, 255, 180) if mode == "RGBA" else (30, 144, 255)
    img = Image.new(mode, size, color)
    buf = io.BytesIO()
    kwargs = {}
    if fmt.upper() == "JPEG" and exif_orientation is not None:
        exif = Image.Exif()
        exif[274] = exif_orientation  # Orientation tag
        kwargs["exif"] = exif.tobytes()
    img.save(buf, format=fmt.upper(), **kwargs)
    return buf.getvalue()


class TestBlogListingSummaryAndSearch:
    def test_summary_excludes_content_and_faqs_computes_reading_time_and_searches_body(self, client):
        now = datetime.now(timezone.utc)

        async def _seed():
            async with TestingAsyncSessionLocal() as session:
                cat = BlogCategory(id=uuid.uuid4(), name="Headers", slug=f"headers-{uuid.uuid4().hex[:6]}")
                session.add(cat)
                await session.flush()

                words_440 = " ".join(["security"] * 440)
                p1 = BlogPost(
                    id=uuid.uuid4(),
                    title="Guide With Long Content",
                    slug=f"long-guide-{uuid.uuid4().hex[:6]}",
                    excerpt="Short visible summary.",
                    content=f"{words_440} UNIQUE_BODY_TOKEN_987",
                    status="published",
                    published_at=now - timedelta(hours=2),
                    category_id=cat.id,
                    is_featured=True,
                )
                p2 = BlogPost(
                    id=uuid.uuid4(),
                    title="Guide With 100% TLS Coverage",
                    slug=f"tls-pct-{uuid.uuid4().hex[:6]}",
                    excerpt="Percent literal matching check.",
                    content="Brief overview about TLS configuration.",
                    status="published",
                    published_at=now - timedelta(hours=1),
                    category_id=cat.id,
                    is_featured=False,
                )
                draft = BlogPost(
                    id=uuid.uuid4(),
                    title="Secret Draft Post",
                    slug=f"secret-draft-{uuid.uuid4().hex[:6]}",
                    excerpt="Hidden draft",
                    content="UNIQUE_BODY_TOKEN_987",
                    status="draft",
                )
                session.add_all([p1, p2, draft])
                await session.commit()
                return p1.slug, p2.slug, draft.slug

        slug1, slug2, draft_slug = asyncio.run(_seed())

        # Paginated listing omits full Markdown body & FAQs, includes accurate reading_time_minutes
        resp = client.get("/api/v1/blog/posts?page=1&page_size=9")
        assert resp.status_code == 200
        assert "public" in resp.headers.get("cache-control", "")
        assert resp.headers.get("vary") == "Accept-Encoding"
        data = resp.json()
        by_slug = {item["slug"]: item for item in data["items"]}
        assert slug1 in by_slug
        assert slug2 in by_slug
        assert draft_slug not in by_slug
        assert "content" not in by_slug[slug1]
        assert "faqs" not in by_slug[slug1]
        assert by_slug[slug1]["reading_time_minutes"] == 3  # 441 words -> ceil(441/220) == 3
        assert by_slug[slug2]["reading_time_minutes"] == 1

        # Unpaginated (?all=true) also returns summary items without content
        all_resp = client.get("/api/v1/blog/posts?all=true")
        assert all_resp.status_code == 200
        all_items = all_resp.json()
        assert isinstance(all_items, list)
        assert all("content" not in item for item in all_items)

        # Search query matching ONLY post body still matches without returning content
        q_resp = client.get("/api/v1/blog/posts?page=1&page_size=9&q=UNIQUE_BODY_TOKEN_987")
        assert q_resp.status_code == 200
        q_slugs = [i["slug"] for i in q_resp.json()["items"]]
        assert q_slugs == [slug1]

        # LIKE wildcard escaping: '100%' only matches literal '%' title/excerpt, not every post
        pct_resp = client.get("/api/v1/blog/posts?page=1&page_size=9&q=100%25")
        assert pct_resp.status_code == 200
        pct_slugs = [i["slug"] for i in pct_resp.json()["items"]]
        assert pct_slugs == [slug2]


class TestBoundedRelatedPosts:
    def test_related_posts_scoring_limit_and_published_filtering(self, client):
        now = datetime.now(timezone.utc)

        async def _seed():
            async with TestingAsyncSessionLocal() as session:
                cat_a = BlogCategory(id=uuid.uuid4(), name="SSL", slug=f"ssl-{uuid.uuid4().hex[:6]}")
                cat_b = BlogCategory(id=uuid.uuid4(), name="DNS", slug=f"dns-{uuid.uuid4().hex[:6]}")
                author_a = BlogAuthor(id=uuid.uuid4(), name="Alice", slug=f"alice-{uuid.uuid4().hex[:6]}")
                tag1 = BlogTag(id=uuid.uuid4(), name="HTTPS", slug=f"https-{uuid.uuid4().hex[:6]}")
                tag2 = BlogTag(id=uuid.uuid4(), name="TLS", slug=f"tls-{uuid.uuid4().hex[:6]}")
                session.add_all([cat_a, cat_b, author_a, tag1, tag2])
                await session.flush()

                target = BlogPost(
                    id=uuid.uuid4(),
                    title="Target SSL Post",
                    slug=f"target-ssl-{uuid.uuid4().hex[:6]}",
                    excerpt="Target post",
                    content="Target body",
                    status="published",
                    published_at=now - timedelta(days=1),
                    category_id=cat_a.id,
                    author_id=author_a.id,
                )
                session.add(target)
                await session.flush()
                session.add_all([
                    BlogPostTag(blog_post_id=target.id, tag_id=tag1.id),
                    BlogPostTag(blog_post_id=target.id, tag_id=tag2.id),
                ])

                # Highest score (+3 cat +4 two shared tags +1 author = 8)
                best = BlogPost(
                    id=uuid.uuid4(),
                    title="Best Match",
                    slug=f"best-match-{uuid.uuid4().hex[:6]}",
                    excerpt="Best",
                    content="Body",
                    status="published",
                    published_at=now - timedelta(days=5),
                    category_id=cat_a.id,
                    author_id=author_a.id,
                )
                session.add(best)
                await session.flush()
                session.add_all([
                    BlogPostTag(blog_post_id=best.id, tag_id=tag1.id),
                    BlogPostTag(blog_post_id=best.id, tag_id=tag2.id),
                ])

                # Second highest (+3 cat +2 one tag = 5)
                second = BlogPost(
                    id=uuid.uuid4(),
                    title="Second Match",
                    slug=f"second-match-{uuid.uuid4().hex[:6]}",
                    excerpt="Second",
                    content="Body",
                    status="published",
                    published_at=now - timedelta(days=2),
                    category_id=cat_a.id,
                )
                session.add(second)
                await session.flush()
                session.add(BlogPostTag(blog_post_id=second.id, tag_id=tag1.id))

                # Draft with high match score must NEVER appear
                draft_high = BlogPost(
                    id=uuid.uuid4(),
                    title="Hidden Draft Match",
                    slug=f"draft-match-{uuid.uuid4().hex[:6]}",
                    excerpt="Draft",
                    content="Body",
                    status="draft",
                    category_id=cat_a.id,
                    author_id=author_a.id,
                )
                session.add(draft_high)

                # Additional published fillers (total > 8 published posts)
                for idx in range(7):
                    session.add(
                        BlogPost(
                            id=uuid.uuid4(),
                            title=f"Filler Post {idx}",
                            slug=f"filler-{idx}-{uuid.uuid4().hex[:6]}",
                            excerpt="Filler",
                            content="Body",
                            status="published",
                            published_at=now - timedelta(hours=idx + 1),
                            category_id=cat_b.id,
                        )
                    )

                # Post with zero category/tags/author
                orphan = BlogPost(
                    id=uuid.uuid4(),
                    title="Orphan Post",
                    slug=f"orphan-{uuid.uuid4().hex[:6]}",
                    excerpt="No metadata",
                    content="Minimal article",
                    status="published",
                    published_at=now - timedelta(minutes=30),
                )
                session.add(orphan)
                await session.commit()
                return target.slug, best.slug, second.slug, draft_high.slug, orphan.slug

        target_slug, best_slug, second_slug, draft_slug, orphan_slug = asyncio.run(_seed())

        # Related endpoint capped at <= 6 (route uses limit=4; detail uses limit=3), sorted by SQL score first
        rel_resp = client.get(f"/api/v1/blog/posts/{target_slug}/related")
        assert rel_resp.status_code == 200
        rel_items = rel_resp.json()
        assert len(rel_items) == 4
        assert rel_items[0]["slug"] == best_slug
        assert rel_items[1]["slug"] == second_slug
        assert all(item["slug"] not in {target_slug, draft_slug} for item in rel_items)
        assert all("content" not in item for item in rel_items)

        detail_resp = client.get(f"/api/v1/blog/posts/{target_slug}")
        assert detail_resp.status_code == 200
        assert len(detail_resp.json()["related_posts"]) == 3

        # Hard internal clamp limit <= 6 even if limit=50 requested
        async def _check_clamp():
            async with TestingAsyncSessionLocal() as session:
                t = (
                    await session.execute(
                        select(BlogPost)
                        .options(selectinload(BlogPost.tags))
                        .where(BlogPost.slug == target_slug)
                    )
                ).scalar_one()
                capped = await cms_module._get_related_posts(session, t, limit=50)
                return len(capped)

        assert asyncio.run(_check_clamp()) == 6

        # Metadata-less post still receives recent fallback without crashing
        orphan_resp = client.get(f"/api/v1/blog/posts/{orphan_slug}/related")
        assert orphan_resp.status_code == 200
        assert len(orphan_resp.json()) == 4


class TestCacheHeadersAndConditionalRequests:
    def test_public_etag_304_404_no_public_cache_and_admin_no_store(self, client):
        admin_headers = _create_admin_fixture()
        now = datetime.now(timezone.utc)
        slug = f"etag-post-{uuid.uuid4().hex[:6]}"

        async def _seed():
            async with TestingAsyncSessionLocal() as session:
                post = BlogPost(
                    id=uuid.uuid4(),
                    title="ETag Caching Guide",
                    slug=slug,
                    excerpt="Caching test",
                    content="Cache-Control verification body.",
                    status="published",
                    published_at=now - timedelta(hours=1),
                )
                session.add(post)
                await session.commit()

        asyncio.run(_seed())

        # First GET on published post sets ETag + Last-Modified + public Cache-Control
        res1 = client.get(f"/api/v1/blog/posts/{slug}")
        assert res1.status_code == 200
        etag = res1.headers.get("etag")
        assert etag
        assert res1.headers.get("last-modified")
        assert "public" in res1.headers.get("cache-control", "")
        assert res1.headers.get("vary") == "Accept-Encoding"

        # Matching If-None-Match returns 304 Not Modified
        res304 = client.get(f"/api/v1/blog/posts/{slug}", headers={"If-None-Match": etag})
        assert res304.status_code == 304
        assert res304.headers.get("etag") == etag
        assert "public" in res304.headers.get("cache-control", "")

        # Non-matching If-None-Match returns full 200
        res200 = client.get(f"/api/v1/blog/posts/{slug}", headers={"If-None-Match": '"stale-etag"'})
        assert res200.status_code == 200
        assert res200.json()["slug"] == slug

        # 404 must NOT receive public Cache-Control
        missing = client.get(f"/api/v1/blog/posts/missing-{uuid.uuid4().hex[:6]}")
        assert missing.status_code == 404
        assert "public" not in missing.headers.get("cache-control", "").lower()

        # Public taxonomy endpoints set public Cache-Control & accurate category post_count
        cat_resp = client.get("/api/v1/blog/categories")
        assert cat_resp.status_code == 200
        assert "public" in cat_resp.headers.get("cache-control", "")
        assert isinstance(cat_resp.json(), list)
        if cat_resp.json():
            assert "post_count" in cat_resp.json()[0]

        for ep in ("/api/v1/blog/tags", "/api/v1/blog/authors"):
            tax_resp = client.get(ep)
            assert tax_resp.status_code == 200
            assert "public" in tax_resp.headers.get("cache-control", "")

        # Admin endpoints MUST return Cache-Control: no-store
        admin_resp = client.get("/api/v1/admin/blog/posts", headers=admin_headers)
        assert admin_resp.status_code == 200
        assert "no-store" in admin_resp.headers.get("cache-control", "")
        assert admin_resp.headers.get("pragma") == "no-cache"


class TestBlogImageVariantsAndMediaLifecycle:
    def test_generate_blog_webp_variants_formats_transparency_exif_and_non_upscale(self):
        # 1. Key derivation
        keys = derive_blog_variant_keys("blog/hero-banner.png")
        assert keys == {
            "optimized": "blog/hero-banner.webp",
            "thumbnail": "blog/hero-banner_card.webp",
        }

        # 2. Large RGBA PNG preserves alpha transparency & downscales to <=1200 and <=640
        large_png = _make_image_bytes("PNG", (2000, 1000), mode="RGBA")
        variants = generate_blog_webp_variants(large_png, "blog/sample.png")
        assert len(variants) == 2
        assert variants["optimized"]["storage_key"] == "blog/sample.webp"
        assert variants["thumbnail"]["storage_key"] == "blog/sample_card.webp"

        with Image.open(io.BytesIO(variants["optimized"]["bytes"])) as hero_img:
            assert hero_img.format == "WEBP"
            assert hero_img.size == (1200, 600)
            assert "A" in hero_img.getbands()

        with Image.open(io.BytesIO(variants["thumbnail"]["bytes"])) as card_img:
            assert card_img.format == "WEBP"
            assert card_img.size == (640, 320)

        # 3. Small image never upscaled beyond source width
        small_png = _make_image_bytes("PNG", (420, 210), mode="RGB")
        small_variants = generate_blog_webp_variants(small_png, "blog/small.png")
        with Image.open(io.BytesIO(small_variants["optimized"]["bytes"])) as hero_sm:
            assert hero_sm.size == (420, 210)
        with Image.open(io.BytesIO(small_variants["thumbnail"]["bytes"])) as card_sm:
            assert card_sm.size == (420, 210)

        # 4. Rotated JPEG (EXIF Orientation=6) transposed & EXIF stripped
        rotated_jpg = _make_image_bytes("JPEG", (800, 400), mode="RGB", exif_orientation=6)
        meta = process_and_validate_image(rotated_jpg, "rotated.jpg", "image/jpeg")
        assert meta["width"] == 400 and meta["height"] == 800
        jpg_variants = generate_blog_webp_variants(meta["processed_bytes"], "blog/rotated.jpg")
        with Image.open(io.BytesIO(jpg_variants["optimized"]["bytes"])) as webp_from_jpg:
            assert webp_from_jpg.size == (400, 800)
            assert not webp_from_jpg.getexif()

        # 5. WebP input also generates non-overwriting _opt.webp and _card.webp cleanly
        src_webp = _make_image_bytes("WEBP", (1600, 900), mode="RGB")
        webp_variants = generate_blog_webp_variants(src_webp, "blog/native.webp")
        assert webp_variants["optimized"]["storage_key"] == "blog/native_opt.webp"
        assert webp_variants["thumbnail"]["storage_key"] == "blog/native_card.webp"
        with Image.open(io.BytesIO(webp_variants["thumbnail"]["bytes"])) as webp_card:
            assert webp_card.size == (640, 360)

    def test_upload_preserves_original_populates_variants_and_delete_cleans_all(self, client):
        admin_headers = _create_admin_fixture()

        # Reject invalid/unsupported format
        gif_bytes = _make_image_bytes("GIF", (100, 100), mode="RGB")
        bad_resp = client.post(
            "/api/v1/admin/blog/media",
            headers=admin_headers,
            files={"file": ("anim.gif", gif_bytes, "image/gif")},
        )
        assert bad_resp.status_code == 400

        # Reject corrupt bytes disguised as PNG
        corrupt_resp = client.post(
            "/api/v1/admin/blog/media",
            headers=admin_headers,
            files={"file": ("broken.png", b"not-a-real-image", "image/png")},
        )
        assert corrupt_resp.status_code == 400

        # Valid PNG upload preserves original PNG + generates both WebP companion derivatives
        png_bytes = _make_image_bytes("PNG", (1600, 800), mode="RGB")
        up_resp = client.post(
            "/api/v1/admin/blog/media",
            headers=admin_headers,
            files={"file": ("diagram.png", png_bytes, "image/png")},
            data={"alt_text": "Security architecture diagram"},
        )
        assert up_resp.status_code == 201
        asset = up_resp.json()
        storage_key = asset["storage_key"]
        assert storage_key.endswith(".png")
        assert asset["public_url"].endswith(storage_key)
        variant_keys = derive_blog_variant_keys(storage_key)
        assert asset["optimized_url"].endswith(variant_keys["optimized"])
        assert asset["thumbnail_url"].endswith(variant_keys["thumbnail"])
        assert media_storage.exists(storage_key)
        assert media_storage.exists(variant_keys["optimized"])
        assert media_storage.exists(variant_keys["thumbnail"])

        # Fallback: removing WebP derivative causes response to gracefully omit only that variant URL
        media_storage.delete(variant_keys["thumbnail"])
        list_resp = client.get("/api/v1/admin/blog/media", headers=admin_headers)
        assert list_resp.status_code == 200
        item = next(i for i in list_resp.json()["items"] if i["id"] == asset["id"])
        assert item["public_url"].endswith(storage_key)
        assert item["optimized_url"].endswith(variant_keys["optimized"])
        assert item["thumbnail_url"] is None

        # Delete removes original + remaining companion WebP files
        del_resp = client.delete(f"/api/v1/admin/blog/media/{asset['id']}", headers=admin_headers)
        assert del_resp.status_code == 200
        assert not media_storage.exists(storage_key)
        assert not media_storage.exists(variant_keys["optimized"])
        assert not media_storage.exists(variant_keys["thumbnail"])


class TestBlogRevalidationWebhook:
    def test_revalidation_triggered_on_publish_and_non_blocking_on_failure(self, client, monkeypatch):
        admin_headers = _create_admin_fixture()

        captured = []

        class _FakeResponse:
            status_code = 200

        class _FakeAsyncClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def post(self, url, json=None, headers=None):
                captured.append({"url": url, "json": json, "headers": headers})
                return _FakeResponse()

        monkeypatch.setattr(settings, "NEXT_REVALIDATE_URL", "http://127.0.0.1:3000/api/revalidate/blog")
        monkeypatch.setattr(settings, "BLOG_REVALIDATE_SECRET", "super-secret-token-for-test")
        monkeypatch.setattr(cms_module.httpx, "AsyncClient", _FakeAsyncClient)

        # Creating a draft should NOT trigger revalidation
        draft_slug = f"draft-reval-{uuid.uuid4().hex[:6]}"
        r_draft = client.post(
            "/api/v1/admin/blog/posts",
            headers=admin_headers,
            json={
                "title": "Draft Security Guide",
                "slug": draft_slug,
                "excerpt": "Short draft summary for testing.",
                "content": "# Draft Security Guide\n\nDetailed security guide content exceeding validation minimums.",
                "status": "draft",
            },
        )
        assert r_draft.status_code == 201
        assert len(captured) == 0

        # Publishing that post triggers revalidation with secret header
        post_id = r_draft.json()["id"]
        pub_slug = f"pub-reval-{uuid.uuid4().hex[:6]}"
        r_pub = client.patch(
            f"/api/v1/admin/blog/posts/{post_id}",
            headers=admin_headers,
            json={"slug": pub_slug, "status": "published"},
        )
        assert r_pub.status_code == 200
        assert len(captured) == 1
        assert captured[0]["url"] == "http://127.0.0.1:3000/api/revalidate/blog"
        assert captured[0]["headers"]["x-revalidate-secret"] == "super-secret-token-for-test"
        assert captured[0]["json"]["slug"] == pub_slug
        assert captured[0]["json"]["old_slug"] == draft_slug

        # Failing Next.js endpoint must NEVER break CMS mutations
        class _FailingAsyncClient(_FakeAsyncClient):
            async def post(self, url, json=None, headers=None):
                raise RuntimeError("Next.js server unreachable")

        monkeypatch.setattr(cms_module.httpx, "AsyncClient", _FailingAsyncClient)
        r_del = client.delete(f"/api/v1/admin/blog/posts/{post_id}", headers=admin_headers)
        assert r_del.status_code == 200
