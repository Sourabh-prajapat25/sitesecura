"""
SiteSecura — Featured On Badges Phase 2 Comprehensive Security, API, Seed & Migration Suite
"""
import asyncio
import importlib.util
import io
import os
import sys
import uuid
from contextlib import asynccontextmanager
from typing import Any, Dict, List

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import create_engine, inspect, select, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
API_DIR = os.path.join(ROOT_DIR, "apps", "api")
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from apps.api.main import app
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db, get_sync_db
from app.models.alert import AuditLog
from app.models.featured_badge import FeaturedBadge
from app.models.user import Organization, OrganizationMember, User
from app.services.featured_badge_seed import seed_initial_featured_badges
from app.services.featured_badge_service import (
    parse_badge_html_snippet,
    trigger_featured_badges_revalidation,
    verify_badge_listing_url,
)
from app.services.image_processing import process_and_validate_image


def _make_raster_bytes(fmt: str = "PNG", width: int = 160, height: int = 48) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(8, 102, 233))
    img.save(buf, format=fmt)
    return buf.getvalue()


def _load_migration_031():
    mig_path = os.path.join(
        API_DIR, "alembic", "versions", "031_featured_badges.py"
    )
    spec = importlib.util.spec_from_file_location("mig_031_featured_badges", mig_path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def db_ctx(tmp_path_factory):
    tmp_dir = tmp_path_factory.mktemp("featured_badges_db")
    db_file = str(tmp_dir / "featured_badges_test.sqlite3")
    async_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    sync_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(async_engine.sync_engine, "connect")
    def _fk_on(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    AsyncLocal = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    SyncLocal = sessionmaker(
        bind=sync_engine,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )

    Base.metadata.create_all(bind=sync_engine)
    yield {
        "async_engine": async_engine,
        "sync_engine": sync_engine,
        "AsyncLocal": AsyncLocal,
        "SyncLocal": SyncLocal,
    }
    sync_engine.dispose()
    asyncio.run(async_engine.dispose())


@pytest.fixture()
def isolated_env(db_ctx, tmp_path, monkeypatch):
    media_dir = str(tmp_path / "media")
    monkeypatch.setattr(settings, "MEDIA_ROOT", media_dir)

    async def _override_get_db():
        async with db_ctx["AsyncLocal"]() as session:
            try:
                yield session
            finally:
                await session.close()

    def _override_get_sync_db():
        with db_ctx["SyncLocal"]() as session:
            yield session

    # Reset featured_badges and audit_logs rows cleanly before each test
    with db_ctx["SyncLocal"]() as s:
        s.query(FeaturedBadge).delete()
        s.query(AuditLog).delete()
        s.query(OrganizationMember).delete()
        s.query(Organization).delete()
        s.query(User).delete()

        admin_user = User(
            id=uuid.uuid4(),
            firebase_uid=f"admin-{uuid.uuid4().hex[:8]}",
            email="admin@sitesecura.test",
            name="Test Admin",
            role="admin",
            is_active=True,
        )
        member_user = User(
            id=uuid.uuid4(),
            firebase_uid=f"user-{uuid.uuid4().hex[:8]}",
            email="member@sitesecura.test",
            name="Regular User",
            role="pro",
            is_active=True,
        )
        s.add_all([admin_user, member_user])
        s.flush()

        admin_org = Organization(
            id=uuid.uuid4(), name="Admin Org", type="personal", owner_id=admin_user.id
        )
        member_org = Organization(
            id=uuid.uuid4(),
            name="Member Org",
            type="personal",
            owner_id=member_user.id,
        )
        s.add_all([admin_org, member_org])
        s.flush()

        admin_mem = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=admin_org.id,
            user_id=admin_user.id,
            role="owner",
        )
        member_mem = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=member_org.id,
            user_id=member_user.id,
            role="owner",
        )
        s.add_all([admin_mem, member_mem])
        s.commit()

        admin_ctx = AuthContext(
            user=admin_user,
            organization=admin_org,
            membership=admin_mem,
            plan="enterprise",
            role="owner",
        )
        member_ctx = AuthContext(
            user=member_user,
            organization=member_org,
            membership=member_mem,
            plan="pro",
            role="owner",
        )

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_sync_db] = _override_get_sync_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", db_ctx["AsyncLocal"])
    monkeypatch.setattr(session_module, "SyncSessionLocal", db_ctx["SyncLocal"])
    _memory_rate_limits.clear()

    yield {
        "client": TestClient(app),
        "admin_ctx": admin_ctx,
        "member_ctx": member_ctx,
        "SyncLocal": db_ctx["SyncLocal"],
        "AsyncLocal": db_ctx["AsyncLocal"],
    }

    app.dependency_overrides.clear()


# ==========================================
# 1. Authorization Tests (Real require_admin)
# ==========================================
def test_admin_endpoints_enforce_authentication_and_admin_role(isolated_env):
    client: TestClient = isolated_env["client"]
    badge_uuid = str(uuid.uuid4())

    # Public endpoint succeeds anonymously
    pub = client.get("/api/v1/featured-badges")
    assert pub.status_code == 200
    assert pub.json() == {"items": [], "total": 0}

    # Unauthenticated requests blocked on every admin endpoint
    for method, path, kwargs in [
        ("GET", "/api/v1/admin/featured-badges", {}),
        (
            "POST",
            "/api/v1/admin/featured-badges",
            {"json": {"platform_name": "X", "listing_url": "https://example.com"}},
        ),
        ("PATCH", f"/api/v1/admin/featured-badges/{badge_uuid}", {"json": {"is_active": True}}),
        ("DELETE", f"/api/v1/admin/featured-badges/{badge_uuid}", {}),
        ("POST", "/api/v1/admin/featured-badges/reorder", {"json": {"badge_ids": [badge_uuid]}}),
        ("POST", f"/api/v1/admin/featured-badges/{badge_uuid}/verify-url", {}),
        ("POST", "/api/v1/admin/featured-badges/parse-snippet", {"json": {"snippet": "<a href='https://example.com'>x</a>"}}),
        ("POST", "/api/v1/admin/featured-badges/revalidate", {}),
    ]:
        res = getattr(client, method.lower())(path, **kwargs)
        assert res.status_code in (401, 403), f"{method} {path} unexpectedly returned {res.status_code}"

    # Authenticated non-admin blocked with 403 Forbidden by require_admin
    app.dependency_overrides[get_current_auth_context] = lambda: isolated_env["member_ctx"]
    for method, path, kwargs in [
        ("GET", "/api/v1/admin/featured-badges", {}),
        (
            "POST",
            "/api/v1/admin/featured-badges",
            {"json": {"platform_name": "X", "listing_url": "https://example.com"}},
        ),
        ("PATCH", f"/api/v1/admin/featured-badges/{badge_uuid}", {"json": {"is_active": True}}),
        ("DELETE", f"/api/v1/admin/featured-badges/{badge_uuid}", {}),
        ("POST", "/api/v1/admin/featured-badges/reorder", {"json": {"badge_ids": [badge_uuid]}}),
        ("POST", f"/api/v1/admin/featured-badges/{badge_uuid}/verify-url", {}),
    ]:
        res = getattr(client, method.lower())(path, **kwargs)
        assert res.status_code == 403, f"Non-admin {method} {path} returned {res.status_code}"


# ==========================================
# 2. CRUD, Duplicate Slug, Public Projection & Audit Logs
# ==========================================
def test_admin_crud_reorder_public_visibility_and_audit_logs(isolated_env):
    client: TestClient = isolated_env["client"]
    app.dependency_overrides[get_current_auth_context] = lambda: isolated_env["admin_ctx"]

    # Create two badges (inactive by default)
    r1 = client.post(
        "/api/v1/admin/featured-badges",
        json={
            "platform_name": "Alpha Directory",
            "listing_url": "https://alpha.example.com/sitesecura",
            "asset_type": "text_pill",
            "verification_notes": "SECRET_ADMIN_NOTE_DO_NOT_LEAK",
            "embed_snippet_raw": '<a href="https://alpha.example.com/sitesecura">Alpha</a>',
        },
    )
    assert r1.status_code == 201, r1.text
    b1 = r1.json()
    assert b1["slug"] == "alpha-directory"
    assert b1["is_active"] is False
    assert b1["verification_status"] == "unverified"

    r2 = client.post(
        "/api/v1/admin/featured-badges",
        json={
            "platform_name": "Beta Catalog",
            "slug": "beta-catalog",
            "listing_url": "https://beta.example.com/item/sitesecura",
            "asset_type": "external_url",
            "external_image_url": "https://beta.example.com/badge.png",
            "is_active": True,
            "verification_status": "verified_live",
            "verification_notes": "INTERNAL_VERIFICATION_NOTE",
            "display_order": 1,
        },
    )
    assert r2.status_code == 201
    b2 = r2.json()

    # Duplicate slug rejected 409
    dup = client.post(
        "/api/v1/admin/featured-badges",
        json={
            "platform_name": "Alpha Clone",
            "slug": "alpha-directory",
            "listing_url": "https://alpha2.example.com",
            "asset_type": "text_pill",
        },
    )
    assert dup.status_code == 409

    # Invalid UUID & missing record
    assert client.patch("/api/v1/admin/featured-badges/not-a-uuid", json={"is_active": True}).status_code == 422
    assert client.delete(f"/api/v1/admin/featured-badges/{uuid.uuid4()}").status_code == 404

    # Public endpoint returns active badge ONLY and excludes admin-only fields
    pub1 = client.get("/api/v1/featured-badges")
    assert pub1.status_code == 200
    pub_items = pub1.json()["items"]
    assert len(pub_items) == 1
    assert pub_items[0]["slug"] == "beta-catalog"
    for forbidden_key in (
        "verification_notes",
        "embed_snippet_raw",
        "created_by_user_id",
        "updated_by_user_id",
        "last_http_status",
        "verification_status",
    ):
        assert forbidden_key not in pub_items[0]

    # Activate Alpha and verify ordering via reorder endpoint
    act = client.patch(
        f"/api/v1/admin/featured-badges/{b1['id']}",
        json={"is_active": True},
    )
    assert act.status_code == 200 and act.json()["is_active"] is True

    reord = client.post(
        "/api/v1/admin/featured-badges/reorder",
        json={"badge_ids": [b2["id"], b1["id"]]},
    )
    assert reord.status_code == 200
    pub2 = client.get("/api/v1/featured-badges").json()["items"]
    assert [p["slug"] for p in pub2] == ["beta-catalog", "alpha-directory"]

    # Reverse order
    client.post(
        "/api/v1/admin/featured-badges/reorder",
        json={"badge_ids": [b1["id"], b2["id"]]},
    )
    pub3 = client.get("/api/v1/featured-badges").json()["items"]
    assert [p["slug"] for p in pub3] == ["alpha-directory", "beta-catalog"]

    # Deactivate Beta & delete Alpha
    deact = client.patch(
        f"/api/v1/admin/featured-badges/{b2['id']}",
        json={"is_active": False, "platform_name": "Beta Updated"},
    )
    assert deact.status_code == 200
    assert client.delete(f"/api/v1/admin/featured-badges/{b1['id']}").status_code == 200

    # Verify audit trail recorded every action
    with isolated_env["SyncLocal"]() as s:
        actions = {
            row[0]
            for row in s.execute(
                select(AuditLog.action).where(AuditLog.entity_type == "FEATURED_BADGE")
            ).fetchall()
        }
    for expected in (
        "FEATURED_BADGE.CREATED",
        "FEATURED_BADGE.ACTIVATED",
        "FEATURED_BADGE.DEACTIVATED",
        "FEATURED_BADGE.REORDERED",
        "FEATURED_BADGE.DELETED",
    ):
        assert expected in actions, f"Missing audit event {expected}; got {actions}"


# ==========================================
# 3. Strict URL & SSRF Verification Security
# ==========================================
@pytest.mark.parametrize(
    "bad_url",
    [
        "http://example.com/tool",
        "ftp://example.com/tool",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "https://user:pass@example.com/tool",
        "https://localhost/tool",
        "https://127.0.0.1/tool",
        "https://10.0.0.1/tool",
        "https://169.254.169.254/latest/meta-data",
        "https://[::1]/tool",
        "https://[fc00::1]/tool",
        "https://internal.local/tool",
    ],
)
def test_schema_rejects_unsafe_urls(isolated_env, bad_url):
    client: TestClient = isolated_env["client"]
    app.dependency_overrides[get_current_auth_context] = lambda: isolated_env["admin_ctx"]
    res = client.post(
        "/api/v1/admin/featured-badges",
        json={
            "platform_name": "Bad Target",
            "listing_url": bad_url,
            "asset_type": "text_pill",
        },
    )
    assert res.status_code == 422


def test_verify_url_blocks_private_dns_and_unsafe_redirects(isolated_env):
    async def _run():
        async with isolated_env["AsyncLocal"]() as db:
            badge = FeaturedBadge(
                id=uuid.uuid4(),
                platform_name="Verify Target",
                slug="verify-target",
                listing_url="https://directory.example.com/sitesecura",
                asset_type="text_pill",
                alt_text="Verify Target",
                is_active=False,
                verification_status="unverified",
            )
            db.add(badge)
            await db.commit()
            await db.refresh(badge)

            actor_id = isolated_env["admin_ctx"].user.id

            # A. Private/loopback/metadata DNS blocked
            for bad_ip in ("127.0.0.1", "10.0.0.8", "169.254.169.254", "::1", "fc00::1"):
                with pytest.raises(Exception) as exc_info:
                    await verify_badge_listing_url(
                        db=db,
                        badge=badge,
                        actor_user_id=actor_id,
                        dns_resolver=lambda _h, _p, ip=bad_ip: [ip],
                    )
                assert "SSRF" in str(getattr(exc_info.value, "detail", exc_info.value))

            # B. DNS rebinding / unsafe redirect hop blocked
            call_counter = {"n": 0}

            def _rebinding_resolver(hostname: str, _port: int) -> List[str]:
                if hostname == "internal-rebind.example.com":
                    return ["169.254.169.254"]
                call_counter["n"] += 1
                return ["93.184.216.34"]

            def _redirect_transport(request: httpx.Request) -> httpx.Response:
                return httpx.Response(
                    status_code=302,
                    headers={"Location": "https://internal-rebind.example.com/secret"},
                )

            @asynccontextmanager
            async def _redirect_client():
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(_redirect_transport),
                    follow_redirects=False,
                ) as c:
                    yield c

            with pytest.raises(Exception) as redir_exc:
                await verify_badge_listing_url(
                    db=db,
                    badge=badge,
                    actor_user_id=actor_id,
                    dns_resolver=_rebinding_resolver,
                    http_client_factory=_redirect_client,
                )
            assert "unsafe redirect" in str(getattr(redir_exc.value, "detail", redir_exc.value)).lower()

            # C. Valid 200 live listing marks verified_live but NEVER auto-activates
            @asynccontextmanager
            async def _live_client():
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(
                        lambda _req: httpx.Response(
                            200,
                            text="<html><title>SiteSecura</title><body>SiteSecura security posture</body></html>",
                        )
                    ),
                    follow_redirects=False,
                ) as c:
                    yield c

            res_live = await verify_badge_listing_url(
                db=db,
                badge=badge,
                actor_user_id=actor_id,
                dns_resolver=lambda _h, _p: ["93.184.216.34"],
                http_client_factory=_live_client,
            )
            assert res_live["suggested_status"] == "verified_live"
            assert res_live["badge"].verification_status == "verified_live"
            assert res_live["badge"].is_active is False

            # D. 200 with meta noindex stays needs_review
            @asynccontextmanager
            async def _noindex_client():
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(
                        lambda _req: httpx.Response(
                            200,
                            text='<html><head><meta name="robots" content="noindex, nofollow"/></head><body>SiteSecura</body></html>',
                        )
                    ),
                    follow_redirects=False,
                ) as c:
                    yield c

            res_noindex = await verify_badge_listing_url(
                db=db,
                badge=badge,
                actor_user_id=actor_id,
                dns_resolver=lambda _h, _p: ["93.184.216.34"],
                http_client_factory=_noindex_client,
            )
            assert res_noindex["suggested_status"] == "needs_review"
            assert res_noindex["has_noindex"] is True

            # E. 503 Unavailable
            @asynccontextmanager
            async def _503_client():
                async with httpx.AsyncClient(
                    transport=httpx.MockTransport(
                        lambda _req: httpx.Response(503, text="<title>Project unavailable</title>")
                    ),
                    follow_redirects=False,
                ) as c:
                    yield c

            res_503 = await verify_badge_listing_url(
                db=db,
                badge=badge,
                actor_user_id=actor_id,
                dns_resolver=lambda _h, _p: ["93.184.216.34"],
                http_client_factory=_503_client,
            )
            assert res_503["suggested_status"] == "unavailable"
            assert res_503["badge"].is_active is False

    asyncio.run(_run())


# ==========================================
# 4. Image & SVG Upload Security
# ==========================================
def test_badge_image_and_svg_upload_security_and_isolation(isolated_env):
    client: TestClient = isolated_env["client"]
    app.dependency_overrides[get_current_auth_context] = lambda: isolated_env["admin_ctx"]

    # Valid PNG, WebP, JPG accepted and served
    for fmt, ext, mime in [
        ("PNG", ".png", "image/png"),
        ("WEBP", ".webp", "image/webp"),
        ("JPEG", ".jpg", "image/jpeg"),
    ]:
        data = _make_raster_bytes(fmt=fmt)
        up = client.post(
            "/api/v1/admin/featured-badges/upload-asset",
            files={"file": (f"badge{ext}", data, mime)},
        )
        assert up.status_code == 201, up.text
        body = up.json()
        assert body["storage_key"].startswith("featured-badges/")
        served = client.get(body["public_url"])
        assert served.status_code == 200
        assert served.headers.get("x-content-type-options") == "nosniff"

    # Clean vector SVG accepted and served with strict sandbox CSP
    clean_svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 32"><rect width="100" height="32" rx="6" fill="#081426"/><path d="M10 10 L20 20" stroke="#38BDF8"/></svg>'
    up_svg = client.post(
        "/api/v1/admin/featured-badges/upload-asset",
        files={"file": ("clean.svg", clean_svg, "image/svg+xml")},
    )
    assert up_svg.status_code == 201, up_svg.text
    served_svg = client.get(up_svg.json()["public_url"])
    assert served_svg.status_code == 200
    assert "sandbox" in served_svg.headers.get("content-security-policy", "")
    assert "default-src 'none'" in served_svg.headers.get("content-security-policy", "")

    # Invalid file signature & malformed image rejected
    assert (
        client.post(
            "/api/v1/admin/featured-badges/upload-asset",
            files={"file": ("fake.png", b"NOT_A_REAL_PNG_FILE_PAYLOAD", "image/png")},
        ).status_code
        == 400
    )

    # Oversized raster (> 1 MB) rejected
    assert (
        client.post(
            "/api/v1/admin/featured-badges/upload-asset",
            files={"file": ("huge.png", b"\x89PNG\r\n\x1a\n" + (b"0" * (1024 * 1024 + 64)), "image/png")},
        ).status_code
        == 413
    )

    # Unsafe SVGs rejected (script, foreignObject, event attrs, external ref, XXE/DOCTYPE)
    unsafe_svgs = [
        b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><foreignObject><div>xss</div></foreignObject></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"><rect width="10" height="10"/></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><a href="https://evil.example"><rect width="10" height="10"/></a></svg>',
        b'<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.example/leak.png" width="10" height="10"/></svg>',
        b'<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"></svg>',
    ]
    for bad_svg in unsafe_svgs:
        bad_res = client.post(
            "/api/v1/admin/featured-badges/upload-asset",
            files={"file": ("bad.svg", bad_svg, "image/svg+xml")},
        )
        assert bad_res.status_code == 400, f"Expected 400 for unsafe SVG {bad_svg!r}, got {bad_res.status_code}"

    # General CMS image validator still strictly blocks SVG
    with pytest.raises(Exception):
        process_and_validate_image(clean_svg, "clean.svg", "image/svg+xml")


# ==========================================
# 5. Safe HTML Snippet Parser
# ==========================================
def test_html_snippet_parser_safety_and_extraction():
    valid = parse_badge_html_snippet(
        '<a href="https://turbo0.com/item/sitesecura" target="_blank" rel="noopener noreferrer">'
        '<img src="https://img.turbo0.com/badge-listed-light.svg" alt="Listed on Turbo0" style="height: 54px; width: auto;" />'
        "</a>"
    )
    assert valid.is_valid is True
    assert valid.listing_url == "https://turbo0.com/item/sitesecura"
    assert valid.image_url == "https://img.turbo0.com/badge-listed-light.svg"
    assert valid.alt_text == "Listed on Turbo0"
    assert valid.height == 54
    assert valid.recommended_asset_type == "parsed_snippet"

    # Missing image gracefully recommends text_pill
    no_img = parse_badge_html_snippet(
        '<a href="https://launchtory.com/projects/sitesecura">Listed on Launchtory</a>'
    )
    assert no_img.is_valid is True
    assert no_img.has_image is False
    assert no_img.recommended_asset_type == "text_pill"
    assert no_img.label_text == "Listed on Launchtory"

    # Reject missing anchor, multiple anchors, script, event handlers, js/data URLs
    bad_snippets = [
        '<img src="https://example.com/a.svg" alt="x" />',
        '<a href="https://a.example">A</a><a href="https://b.example">B</a>',
        '<a href="https://a.example"><script>alert(1)</script></a>',
        '<a href="https://a.example" onclick="steal()">Link</a>',
        '<a href="javascript:alert(1)">Bad</a>',
        '<a href="https://a.example"><img src="data:image/svg+xml;base64,PHN2Zz4=" /></a>',
    ]
    for s in bad_snippets:
        with pytest.raises(Exception):
            parse_badge_html_snippet(s)


# ==========================================
# 6. Idempotent Initial Seeding & Non-Blocking Revalidation
# ==========================================
def test_seed_four_initial_records_idempotently_and_inactive(isolated_env):
    async def _run():
        async with isolated_env["AsyncLocal"]() as db:
            first = await seed_initial_featured_badges(db)
            assert set(first["created"]) == {
                "launched-tools",
                "launchtory",
                "tooldirs",
                "turbo0",
            }
            second = await seed_initial_featured_badges(db)
            assert second["created"] == []
            assert set(second["skipped"]) == {
                "launched-tools",
                "launchtory",
                "tooldirs",
                "turbo0",
            }

            rows = (
                await db.execute(select(FeaturedBadge).order_by(FeaturedBadge.display_order))
            ).scalars().all()
            assert len(rows) == 4
            assert all(r.is_active is False for r in rows)

    asyncio.run(_run())

    # Revalidation gracefully handles missing secret or network error
    assert asyncio.run(trigger_featured_badges_revalidation("test_offline")) in (
        False,
        True,
    )


# ==========================================
# 7. Migration 031 Upgrade & Downgrade Check
# ==========================================
def test_migration_031_upgrade_and_downgrade_reversibility(tmp_path):
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    mig_db = tmp_path / "mig_check.sqlite3"
    engine = create_engine(f"sqlite:///{mig_db}")
    with engine.begin() as conn:
        # Minimal users table to satisfy ForeignKey("users.id")
        conn.exec_driver_sql("CREATE TABLE users (id CHAR(32) PRIMARY KEY)")

        ctx = MigrationContext.configure(conn)
        op_proxy = Operations(ctx)
        mig = _load_migration_031()
        orig_op = mig.op
        mig.op = op_proxy
        try:
            mig.upgrade()
            insp = inspect(conn)
            assert insp.has_table("featured_badges")
            count_row = conn.exec_driver_sql(
                "SELECT count(*) FROM featured_badges"
            ).scalar()
            assert count_row == 4
            active_count = conn.exec_driver_sql(
                "SELECT count(*) FROM featured_badges WHERE is_active = 1"
            ).scalar()
            assert active_count == 0

            mig.downgrade()
            insp_after = inspect(conn)
            assert not insp_after.has_table("featured_badges")
        finally:
            mig.op = orig_op
    engine.dispose()
