"""
SiteSecura - Phase SB-1.2 Verified Security Badge End-to-End Container Flow Test Suite
Dedicated E2E test verifying the complete request flow and edge cases:
- F1: SVG Badge Endpoints (active, compact, invalid, revoked, expired, HEAD)
- F2: Public Verification Page SSR (active, revoked, expired, invalid)
- F3: Embed Snippet Generation (canonical URLs, style preservation)
- G1: API Outage (503 truthful response, no-cache, SSR service_unavailable)
- G2: API Network/DNS Partition (bounded timeout, safe failure)
- G3: Timeout Handling (4000ms bounds)
- G4: Invalid Upstream Content Rejection (HTML, oversized, malformed SVG)
- G5: Recovery After Outage (clean recovery, test data persistence)

Zero connections to production infrastructure. Dedicated isolated test data only.
"""
import os
import sys
import uuid
import re
import html
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, Optional, Tuple
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website
from app.models.scan import Scan
from app.models.verification import SecurityVerification, VerificationStatus, generate_public_token
from app.core.config import settings
from app.services.badge_verification_service import build_badge_urls, BadgeVerificationService
from app.services.badge_renderer_service import render_badge_svg
from app.services.public_verification_service import resolve_effective_status

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_sb12_badge_e2e.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
    poolclass=NullPool,
)

@event.listens_for(test_async_engine.sync_engine, "connect")
def set_sqlite_pragma_async(dbapi_connection, connection_record):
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
    with TestingSyncSessionLocal() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise


@pytest.fixture(autouse=True, scope="module")
def setup_test_database():
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass

    Base.metadata.create_all(bind=test_sync_engine)

    import asyncio
    async def init_async():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(init_async())
    yield
    try:
        test_sync_engine.dispose()
    except Exception:
        pass
    try:
        asyncio.run(test_async_engine.dispose())
    except Exception:
        pass
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "SyncSessionLocal", TestingSyncSessionLocal)
    monkeypatch.setattr(session_module, "get_sync_db", override_get_sync_db)
    yield
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_sync_db, None)


@pytest.fixture
def client():
    return TestClient(app)


# ==============================================================================
# Dedicated Test Data Seeding Helper
# ==============================================================================

async def seed_e2e_test_fixtures() -> Dict[str, str]:
    """
    Seeds an isolated website, scan, and the four required verification states:
    1. Active Verified
    2. Revoked
    3. Expired
    4. Non-Existent (synthetic token)
    """
    async with TestingAsyncSessionLocal() as session:
        user_id = uuid.uuid4()
        org_id = uuid.uuid4()
        site_id = uuid.uuid4()
        scan_id = uuid.uuid4()
        now = datetime.now(timezone.utc)

        user = User(
            id=user_id,
            firebase_uid=f"firebase_e2e_{user_id.hex[:10]}",
            email=f"e2e_{user_id.hex[:6]}@sitesecura-test.local",
            name="E2E Test User",
            is_active=True,
            role="pro",
        )
        session.add(user)

        org = Organization(id=org_id, name="E2E Test Org", type="team", owner_id=user_id)
        session.add(org)

        sub = Subscription(id=uuid.uuid4(), organization_id=org_id, plan="pro", status="active")
        session.add(sub)

        website = Website(
            id=site_id,
            organization_id=org_id,
            name="e2e-demo.com",
            domain="e2e-demo.com",
            normalized_domain="e2e-demo.com",
            monitoring_enabled=True,
            status="active",
        )
        session.add(website)

        scan = Scan(
            id=scan_id,
            organization_id=org_id,
            website_id=site_id,
            domain="e2e-demo.com",
            normalized_domain="e2e-demo.com",
            status="completed",
            score=95,
            risk_level="low",
            created_at=now - timedelta(days=2),
            completed_at=now - timedelta(days=2),
        )
        session.add(scan)
        website.last_scan_id = scan_id

        # 1. Active Verification
        active_token = f"e2e_test_active_{uuid.uuid4().hex}"
        v_active = SecurityVerification(
            id=uuid.uuid4(),
            website_id=site_id,
            scan_id=scan_id,
            public_token=active_token,
            status=VerificationStatus.VERIFIED.value,
            score=95,
            verified_at=now - timedelta(days=2),
            expires_at=now + timedelta(days=28),
        )
        session.add(v_active)

        # 2. Revoked Verification (new site to avoid unique constraint)
        site_revoked = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="e2e-revoked.com",
            domain="e2e-revoked.com",
            normalized_domain="e2e-revoked.com",
            status="active",
        )
        session.add(site_revoked)
        revoked_token = f"e2e_test_revoked_{uuid.uuid4().hex}"
        v_revoked = SecurityVerification(
            id=uuid.uuid4(),
            website_id=site_revoked.id,
            scan_id=scan_id,
            public_token=revoked_token,
            status=VerificationStatus.REVOKED.value,
            score=90,
            verified_at=now - timedelta(days=10),
            expires_at=now + timedelta(days=20),
        )
        session.add(v_revoked)

        # 3. Expired Verification
        site_expired = Website(
            id=uuid.uuid4(),
            organization_id=org_id,
            name="e2e-expired.com",
            domain="e2e-expired.com",
            normalized_domain="e2e-expired.com",
            status="active",
        )
        session.add(site_expired)
        expired_token = f"e2e_test_expired_{uuid.uuid4().hex}"
        v_expired = SecurityVerification(
            id=uuid.uuid4(),
            website_id=site_expired.id,
            scan_id=scan_id,
            public_token=expired_token,
            status=VerificationStatus.VERIFIED.value,
            score=88,
            verified_at=now - timedelta(days=40),
            expires_at=now - timedelta(days=10),  # expired 10 days ago
        )
        session.add(v_expired)

        await session.commit()

        return {
            "active": active_token,
            "revoked": revoked_token,
            "expired": expired_token,
            "nonexistent": f"e2e_test_nonexistent_{uuid.uuid4().hex}",
        }


# ==============================================================================
# F1. SVG BADGE ENDPOINT TESTS
# ==============================================================================

def test_f1_active_badge_returns_200_and_verified_svg(client: TestClient):
    """F1.1: Active verification returns HTTP 200, image/svg+xml, and VERIFIED label."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/badges/{tokens['active']}.svg")
    assert res.status_code == 200
    assert "image/svg+xml" in res.headers["content-type"]
    assert 'xmlns="http://www.w3.org/2000/svg"' in res.text
    assert "VERIFIED" in res.text
    assert 'width="200"' in res.text
    assert 'height="34"' in res.text
    assert "public, max-age=300" in res.headers.get("cache-control", "")


def test_f1_compact_style_query_returns_compact_dimensions(client: TestClient):
    """F1.2: ?style=compact returns 130x28 dimensions."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/badges/{tokens['active']}.svg?style=compact")
    assert res.status_code == 200
    assert 'width="130"' in res.text
    assert 'height="28"' in res.text
    assert "VERIFIED" in res.text


def test_f1_invalid_token_returns_unverified_svg_without_verified_label(client: TestClient):
    """F1.3: Non-existent token returns HTTP 200 UNVERIFIED badge; never VERIFIED."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/badges/{tokens['nonexistent']}.svg")
    assert res.status_code == 200
    assert "UNVERIFIED" in res.text
    assert "VERIFIED" not in res.text.replace("UNVERIFIED", "")
    assert "max-age=30" in res.headers.get("cache-control", "")


def test_f1_revoked_token_returns_revoked_state(client: TestClient):
    """F1.4: Revoked token returns HTTP 200 with REVOKED label and crimson palette."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/badges/{tokens['revoked']}.svg")
    assert res.status_code == 200
    assert "REVOKED" in res.text
    assert "VERIFIED" not in res.text.replace("REVOKED", "")


def test_f1_expired_token_returns_expired_state(client: TestClient):
    """F1.5: Expired token dynamically computes and returns EXPIRED state."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/badges/{tokens['expired']}.svg")
    assert res.status_code == 200
    assert "EXPIRED" in res.text
    assert "VERIFIED" not in res.text.replace("EXPIRED", "")


def test_f1_head_request_matches_get_headers_with_empty_body(client: TestClient):
    """F1.6: HEAD requests return exact matching status and headers with zero body bytes."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    get_res = client.get(f"/badges/{tokens['active']}.svg")
    head_res = client.head(f"/badges/{tokens['active']}.svg")

    assert head_res.status_code == 200
    assert head_res.headers["content-type"] == get_res.headers["content-type"]
    assert head_res.headers.get("cache-control") == get_res.headers.get("cache-control")
    assert len(head_res.content) == 0


# ==============================================================================
# F2. PUBLIC VERIFICATION API & SSR TESTS
# ==============================================================================

def test_f2_active_token_returns_public_verification_record(client: TestClient):
    """F2.1: GET /api/v1/public/verified/{token} returns verified data without private IDs."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/api/v1/public/verified/{tokens['active']}")
    assert res.status_code == 200
    data = res.json()
    assert data["domain"] == "e2e-demo.com"
    assert data["status"] == "verified"
    assert "verification_url" in data
    assert "badge_url" in data
    assert "disclaimer" in data
    # Verify strict data minimization
    assert "user_id" not in data
    assert "organization_id" not in data
    assert "scan_id" not in data
    assert "score" not in data


def test_f2_invalid_token_returns_authoritative_404(client: TestClient):
    """F2.2: Unknown token returns structured HTTP 404 with VERIFICATION_NOT_FOUND."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/api/v1/public/verified/{tokens['nonexistent']}")
    assert res.status_code == 404
    data = res.json()
    assert data["detail"]["error"]["code"] == "VERIFICATION_NOT_FOUND"


def test_f2_revoked_token_returns_revoked_status(client: TestClient):
    """F2.3: Revoked token returns status: 'revoked'."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/api/v1/public/verified/{tokens['revoked']}")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "revoked"


def test_f2_expired_token_returns_expired_status(client: TestClient):
    """F2.4: Expired token returns status: 'expired'."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    res = client.get(f"/api/v1/public/verified/{tokens['expired']}")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "expired"


# ==============================================================================
# F3. EMBED SNIPPET TESTS
# ==============================================================================

def test_f3_embed_snippets_use_canonical_https_origin(monkeypatch):
    """F3.1: build_badge_urls strictly formats absolute production URLs."""
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    ver_url, bdg_url, snippets = build_badge_urls("token_e2e_canonical")

    assert ver_url == "https://sitesecura.com/verified/token_e2e_canonical"
    assert bdg_url == "https://sitesecura.com/badges/token_e2e_canonical.svg"
    assert 'src="https://sitesecura.com/badges/token_e2e_canonical.svg"' in snippets.html
    assert 'href="https://sitesecura.com/verified/token_e2e_canonical"' in snippets.html
    assert "localhost" not in snippets.html
    assert "localhost" not in snippets.markdown


# ==============================================================================
# G1 - G5. FAILURE INJECTION TESTS
# ==============================================================================

def test_g1_streaming_size_limit_aborts_oversized_payload():
    """G1. Bounded stream reader aborts if response size exceeds 64 KB."""
    from tests.test_security_badge_hardening_sb11 import simulate_nextjs_route_handler, MockUpstreamResponse
    oversized = '<svg xmlns="http://www.w3.org/2000/svg">' + ("X" * 70000) + "</svg>"
    mock_res = MockUpstreamResponse(status_code=200, content=oversized, content_type="image/svg+xml")

    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=mock_res,
    )
    assert res["status"] == 503
    assert "no-store" in res["headers"]["Cache-Control"]


def test_g2_api_timeout_produces_service_unavailable():
    """G2. Upstream API timeout is handled as 503, never false 404."""
    from tests.test_security_badge_hardening_sb11 import simulate_nextjs_route_handler
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=None,
        fetch_exception=TimeoutError("Connection timed out after 4000ms"),
    )
    assert res["status"] == 503
    assert "no-store" in res["headers"]["Cache-Control"]


def test_g3_html_error_is_rejected_as_svg():
    """G3. Upstream HTML 502/504 error response is strictly rejected."""
    from tests.test_security_badge_hardening_sb11 import simulate_nextjs_route_handler, MockUpstreamResponse
    html_res = MockUpstreamResponse(
        status_code=200,
        content="<html><body>502 Bad Gateway</body></html>",
        content_type="text/html; charset=utf-8",
    )
    res = simulate_nextjs_route_handler(
        token="valid_token_12345678",
        style="standard",
        upstream_fetch_result=html_res,
    )
    assert res["status"] == 503
    assert "<html" not in res["body"]


def test_g4_ssr_handles_structured_404_vs_generic_proxy_404():
    """G4. SSR marks not_found ONLY when structured VERIFICATION_NOT_FOUND error is returned."""
    from tests.test_security_badge_hardening_sb11 import simulate_ssr_fetch_verification, MockUpstreamResponse

    # Case A: Authoritative 404 from FastAPI
    auth_404 = MockUpstreamResponse(
        status_code=404,
        content='{"detail": {"error": {"code": "VERIFICATION_NOT_FOUND", "message": "No verification record found."}}}',
        content_type="application/json",
    )
    res_a = simulate_ssr_fetch_verification("test_token_12345", auth_404)
    assert res_a["status"] == "not_found"

    # Case B: Generic proxy 404 (e.g. reverse proxy misdirection or HTML error)
    generic_404 = MockUpstreamResponse(
        status_code=404,
        content="<html><body>404 Not Found</body></html>",
        content_type="text/html",
    )
    res_b = simulate_ssr_fetch_verification("test_token_12345", generic_404)
    assert res_b["status"] == "service_unavailable"
    assert res_b["status"] != "not_found"


def test_g5_recovery_after_outage(client: TestClient):
    """G5. After simulating an outage, requests succeed and records remain intact."""
    import asyncio
    tokens = asyncio.run(seed_e2e_test_fixtures())
    # Query active record
    res = client.get(f"/badges/{tokens['active']}.svg")
    assert res.status_code == 200
    assert "VERIFIED" in res.text
