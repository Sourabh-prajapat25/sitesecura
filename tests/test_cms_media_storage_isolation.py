"""
SiteSecura — Phase 2.2 CMS Media Storage Isolation Regression Suite.

Verifies that test overrides of settings.MEDIA_ROOT and media_storage.root_dir
isolate uploaded originals and generated WebP derivatives inside temporary
test directories without leaking files into repository storage.
"""

import io
import os
import sys
import uuid
import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
API_DIR = os.path.join(ROOT_DIR, "apps", "api")
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from apps.api.main import app
from app.core.authorization import AuthContext, require_admin
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db, get_sync_db
from app.models.user import Organization, OrganizationMember, User
from app.services.image_processing import derive_blog_variant_keys
from app.services.media_storage import MediaStorage, media_storage


def _snapshot_tree(path: str) -> set[tuple[str, int]]:
    if not os.path.exists(path):
        return set()
    items: set[tuple[str, int]] = set()
    for walk_root, _, files in os.walk(path):
        for fn in files:
            full = os.path.join(walk_root, fn)
            items.add((os.path.relpath(full, path), os.path.getsize(full)))
    return items


def _make_png_bytes(width: int = 800, height: int = 420) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=(21, 94, 239))
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_global_media_storage_dynamically_tracks_settings_media_root(tmp_path, monkeypatch):
    isolated_dir = str(tmp_path / "isolated_dynamic_root")
    monkeypatch.setattr(settings, "MEDIA_ROOT", isolated_dir)

    assert media_storage.root_dir == os.path.abspath(isolated_dir)
    saved_path = media_storage.save(b"abc123", "blog/2026/01/dynamic-check.txt")
    assert saved_path.startswith(os.path.abspath(isolated_dir))
    assert os.path.isfile(saved_path)
    assert media_storage.delete("blog/2026/01/dynamic-check.txt") is True
    assert not media_storage.exists("blog/2026/01/dynamic-check.txt")


def test_explicit_root_instance_remains_isolated(tmp_path):
    explicit_dir = tmp_path / "explicit_root"
    instance = MediaStorage(root_dir=str(explicit_dir))
    saved = instance.save(b"hello", "blog/test/explicit.bin")
    assert saved == os.path.abspath(str(explicit_dir / "blog" / "test" / "explicit.bin"))
    assert instance.exists("blog/test/explicit.bin")
    assert instance.delete("blog/test/explicit.bin") is True


def test_upload_and_webp_derivatives_stay_isolated_and_clean_on_repeat_runs(tmp_path, monkeypatch):
    repo_root_storage = os.path.join(ROOT_DIR, "storage", "media")
    repo_api_storage = os.path.join(API_DIR, "storage", "media")
    before_repo_root = _snapshot_tree(repo_root_storage)
    before_repo_api = _snapshot_tree(repo_api_storage)

    isolated_media_dir = str(tmp_path / "cms_upload_isolation")
    db_file = str(tmp_path / "isolation_test.sqlite3")
    async_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        echo=False,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(async_engine.sync_engine, "connect")
    def _fk_on(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    AsyncSess = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)
    sync_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    SyncSess = sessionmaker(bind=sync_engine, expire_on_commit=False)

    async def _override_db():
        async with AsyncSess() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    def _override_sync_db():
        return SyncSess()

    admin_holder = {}

    async def _init():
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with AsyncSess() as s:
            org_id = uuid.uuid4()
            user_id = uuid.uuid4()
            org = Organization(id=org_id, name="Iso Org", type="personal", owner_id=user_id)
            user = User(
                id=user_id,
                firebase_uid="iso_admin_uid",
                email="iso-admin@sitesecura.com",
                name="Iso Admin",
                role="admin",
                organization_id=org_id,
                is_active=True,
            )
            member = OrganizationMember(organization_id=org_id, user_id=user_id, role="owner")
            s.add(org)
            s.add(user)
            s.add(member)
            await s.commit()
            admin_holder["ctx"] = AuthContext(
                user=user,
                organization=org,
                membership=member,
                plan="agency",
                role="owner",
            )

    asyncio.run(_init())

    monkeypatch.setattr(settings, "MEDIA_ROOT", isolated_media_dir)
    monkeypatch.setattr(session_module, "AsyncSessionLocal", AsyncSess)
    monkeypatch.setattr(session_module, "SyncSessionLocal", SyncSess)
    monkeypatch.setattr(session_module, "get_sync_db", _override_sync_db)
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_sync_db] = _override_sync_db
    app.dependency_overrides[require_admin] = lambda: admin_holder["ctx"]
    _memory_rate_limits.clear()

    try:
        client = TestClient(app)
        for _run in range(2):
            res = client.post(
                "/api/v1/admin/blog/media",
                files={"file": ("diagram.png", _make_png_bytes(), "image/png")},
                data={"alt_text": "Isolation regression image"},
            )
            assert res.status_code == 201, res.text
            payload = res.json()
            storage_key = payload["storage_key"]
            variant_keys = derive_blog_variant_keys(storage_key)

            # Originals and WebP derivatives must reside strictly inside isolated_media_dir
            orig_abs = os.path.join(isolated_media_dir, *storage_key.split("/"))
            opt_abs = os.path.join(isolated_media_dir, *variant_keys["optimized"].split("/"))
            thumb_abs = os.path.join(isolated_media_dir, *variant_keys["thumbnail"].split("/"))
            assert os.path.isfile(orig_abs)
            assert os.path.isfile(opt_abs)
            assert os.path.isfile(thumb_abs)

            # Cleanup via API deletes both original and WebP derivatives
            del_res = client.delete(
                f"/api/v1/admin/blog/media/{payload['id']}",
            )
            assert del_res.status_code == 200, del_res.text
            assert not os.path.exists(orig_abs)
            assert not os.path.exists(opt_abs)
            assert not os.path.exists(thumb_abs)

        # Repository media storage directories must be completely unchanged
        assert _snapshot_tree(repo_root_storage) == before_repo_root
        assert _snapshot_tree(repo_api_storage) == before_repo_api
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_sync_db, None)
        app.dependency_overrides.pop(require_admin, None)
        sync_engine.dispose()
        asyncio.run(async_engine.dispose())
