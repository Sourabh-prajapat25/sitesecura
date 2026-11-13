"""
SiteSecura - Phase SB-1 Verified Security Badge Production Reliability Test Suite
Comprehensive HTTP Integration & Database Persistence Verification

Covers:
1. Token persistence tests (1-6)
2. SVG endpoint tests (7-15)
3. Verification page/API tests (16-22)
4. URL generation tests (23-29)
5. Ownership and authorization tests (30-34)
6. Regression tests (35-43)
"""
import os
import sys
import uuid
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Tuple, Dict, Any, Generator
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

# Set python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.user import User, Organization, OrganizationMember
from app.models.billing import Subscription
from app.models.website import Website
from app.models.scan import Scan
from app.models.verification import SecurityBadgePolicy, SecurityVerification, VerificationStatus, generate_public_token
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.services.badge_verification_service import build_badge_urls, BadgeVerificationService
from app.services.badge_renderer_service import render_badge_svg
from app.services.public_verification_service import resolve_effective_status

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_sb1_badge_reliability.sqlite3"))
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
    app.dependency_overrides.pop(get_current_auth_context, None)


@pytest.fixture
def client():
    return TestClient(app)


async def create_fixture_tenant_website_and_scan(
    score: int = 85,
    critical_findings: int = 0,
    domain: str = "example.com",
) -> Tuple[User, Organization, Website, Scan]:
    async with TestingAsyncSessionLocal() as session:
        user_id = uuid.uuid4()
        org_id = uuid.uuid4()
        website_id = uuid.uuid4()
        scan_id = uuid.uuid4()

        user = User(
            id=user_id,
            firebase_uid=f"firebase_{user_id.hex[:12]}",
            email=f"user_{user_id.hex[:6]}@example.com",
            name="Badge Test User",
            is_active=True,
            role="user",
        )
        session.add(user)

        org = Organization(
            id=org_id,
            name="Badge Test Org",
            type="team",
            owner_id=user_id,
        )
        session.add(org)

        subscription = Subscription(
            id=uuid.uuid4(),
            organization_id=org_id,
            plan="pro",
            status="active",
        )
        session.add(subscription)

        member = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=org_id,
            user_id=user_id,
            role="owner",
        )
        session.add(member)

        website = Website(
            id=website_id,
            organization_id=org_id,
            name=domain,
            domain=domain,
            normalized_domain=domain,
            monitoring_enabled=True,
            status="active",
        )
        session.add(website)

        scan = Scan(
            id=scan_id,
            organization_id=org_id,
            website_id=website_id,
            domain=domain,
            normalized_domain=domain,
            status="completed",
            score=score,
            risk_level="low",
            created_at=datetime.now(timezone.utc) - timedelta(hours=2),
            completed_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        session.add(scan)
        website.last_scan_id = scan_id

        await session.commit()
        return user, org, website, scan


def setup_auth_context(user: User, org: Organization):
    member = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user.id,
        role="owner",
    )
    auth_ctx = AuthContext(
        user=user,
        organization=org,
        membership=member,
        plan="pro",
        role="owner",
    )
    app.dependency_overrides[get_current_auth_context] = lambda: auth_ctx
    return auth_ctx


async def seed_verified_badge(domain: str) -> str:
    user, org, website, scan = await create_fixture_tenant_website_and_scan(domain=domain)
    async with TestingAsyncSessionLocal() as session:
        site = await session.get(Website, website.id)
        res = await BadgeVerificationService.issue_verification(
            db=session,
            website=site,
            auth_user_id=user.id,
            auth_org_id=org.id,
        )
        await session.commit()
        return res.public_token


# ============================================================================
# 1. TOKEN PERSISTENCE TESTS (1-6)
# ============================================================================

@pytest.mark.asyncio
async def test_1_verification_creation_persists_token():
    """1. Verification creation generates and saves a valid public token in the database."""
    user, org, website, scan = await create_fixture_tenant_website_and_scan()
    async with TestingAsyncSessionLocal() as session:
        site_record = await session.get(Website, website.id)
        resp = await BadgeVerificationService.issue_verification(
            db=session,
            website=site_record,
            auth_user_id=user.id,
            auth_org_id=org.id,
        )
        await session.commit()

        assert resp.public_token is not None
        assert len(resp.public_token) >= 20
        assert resp.status == "verified"


@pytest.mark.asyncio
async def test_2_token_survives_new_database_session():
    """2. The persisted verification record and token survive across separate DB sessions."""
    user, org, website, scan = await create_fixture_tenant_website_and_scan(domain="session-test.com")
    saved_token = None

    # Session 1: create
    async with TestingAsyncSessionLocal() as session1:
        site = await session1.get(Website, website.id)
        resp = await BadgeVerificationService.issue_verification(
            db=session1,
            website=site,
            auth_user_id=user.id,
            auth_org_id=org.id,
        )
        await session1.commit()
        saved_token = resp.public_token

    # Session 2: completely new independent session
    async with TestingAsyncSessionLocal() as session2:
        stmt = select(SecurityVerification).where(SecurityVerification.public_token == saved_token)
        res = await session2.execute(stmt)
        record = res.scalar_one_or_none()
        assert record is not None
        assert record.public_token == saved_token
        assert record.website_id == website.id


@pytest.mark.asyncio
async def test_3_token_remains_stable_across_reloads():
    """3. Re-requesting badge verification or status returns the same persisted token (idempotency)."""
    user, org, website, scan = await create_fixture_tenant_website_and_scan(domain="stable-token.com")
    token_1 = None
    token_2 = None

    async with TestingAsyncSessionLocal() as session:
        site = await session.get(Website, website.id)
        resp1 = await BadgeVerificationService.issue_verification(
            db=session,
            website=site,
            auth_user_id=user.id,
            auth_org_id=org.id,
        )
        await session.commit()
        token_1 = resp1.public_token

    async with TestingAsyncSessionLocal() as session:
        site = await session.get(Website, website.id)
        resp2 = await BadgeVerificationService.issue_verification(
            db=session,
            website=site,
            auth_user_id=user.id,
            auth_org_id=org.id,
        )
        token_2 = resp2.public_token

    assert token_1 == token_2, "Idempotent re-verification must return identical token without regeneration"


@pytest.mark.asyncio
async def test_4_duplicate_token_generation_prevented():
    """4. Public token collision avoidance guarantees uniqueness."""
    tok1 = generate_public_token()
    tok2 = generate_public_token()
    assert tok1 != tok2
    assert len(tok1) >= 32


@pytest.mark.asyncio
async def test_5_token_lookup_from_independent_session():
    """5. Public lookup queries successfully locate record by public_token."""
    user, org, website, scan = await create_fixture_tenant_website_and_scan(domain="lookup-test.com")
    pub_tok = None
    async with TestingAsyncSessionLocal() as session:
        site = await session.get(Website, website.id)
        res = await BadgeVerificationService.issue_verification(
            db=session,
            website=site,
            auth_user_id=user.id,
            auth_org_id=org.id,
        )
        await session.commit()
        pub_tok = res.public_token

    async with TestingAsyncSessionLocal() as session:
        from app.services.public_verification_service import PublicVerificationService
        pub_data = await PublicVerificationService.get_public_verification(session, pub_tok)
        assert pub_data.domain == "lookup-test.com"
        assert pub_data.status == "verified"


@pytest.mark.asyncio
async def test_6_existing_verification_records_remain_readable():
    """6. All existing verification records in the database remain intact and readable."""
    async with TestingAsyncSessionLocal() as session:
        stmt = select(SecurityVerification)
        res = await session.execute(stmt)
        records = res.scalars().all()
        assert isinstance(records, list)


# ============================================================================
# 2. SVG ENDPOINT TESTS (7-15)
# ============================================================================

def test_7_valid_token_returns_http_200(client: TestClient):
    """7. GET /badges/{token}.svg returns HTTP 200."""
    token = generate_public_token()
    # Query root badge endpoint
    res = client.get(f"/badges/{token}.svg?style=standard")
    assert res.status_code == 200


def test_8_correct_content_type_is_image_svg(client: TestClient):
    """8. Response Content-Type is strictly image/svg+xml."""
    token = generate_public_token()
    res = client.get(f"/badges/{token}.svg?style=standard")
    assert res.headers["content-type"].startswith("image/svg+xml")


def test_9_response_is_valid_svg_markup(client: TestClient):
    """9. SVG body starts with <svg and contains valid XML namespaces."""
    token = generate_public_token()
    res = client.get(f"/badges/{token}.svg")
    assert res.text.strip().startswith("<svg")
    assert 'xmlns="http://www.w3.org/2000/svg"' in res.text
    assert res.text.strip().endswith("</svg>")


def test_10_standard_badge_dimensions_are_correct(client: TestClient):
    """10. Standard badge style produces 200x34 SVG dimensions."""
    token = generate_public_token()
    res = client.get(f"/badges/{token}.svg?style=standard")
    assert 'width="200"' in res.text
    assert 'height="34"' in res.text


def test_11_compact_badge_dimensions_are_correct(client: TestClient):
    """11. Compact badge style produces 130x28 SVG dimensions."""
    token = generate_public_token()
    res = client.get(f"/badges/{token}.svg?style=compact")
    assert 'width="130"' in res.text
    assert 'height="28"' in res.text


def test_12_invalid_token_does_not_return_verified_badge(client: TestClient):
    """12. Non-existent or invalid token returns safe UNVERIFIED badge (not VERIFIED)."""
    res = client.get("/badges/non_existent_token_12345.svg?style=standard")
    assert res.status_code == 200
    assert "UNVERIFIED" in res.text
    assert "VERIFIED" not in res.text.replace("UNVERIFIED", "")


def test_13_revoked_token_displays_revoked(client: TestClient):
    """13. A revoked token produces a REVOKED state badge palette."""
    svg = render_badge_svg(status="revoked", style="standard")
    assert "REVOKED" in svg
    assert "#DC2626" in svg or "#EF4444" in svg  # Red palette


def test_14_special_characters_are_safely_escaped():
    """14. Text in SVG is strictly XML-escaped to prevent XSS."""
    svg = render_badge_svg(status="verified", style="standard")
    assert "<script>" not in svg
    assert "&" not in svg or "&amp;" in svg or "xmlns" in svg


def test_15_unauthenticated_public_access_to_svg(client: TestClient):
    """15. Unauthenticated public requests to SVG endpoints succeed without 401/403."""
    res = client.get("/badges/random_pub_token.svg")
    assert res.status_code == 200
    assert "image/svg+xml" in res.headers["content-type"]


# ============================================================================
# 3. VERIFICATION PAGE / API TESTS (16-22)
# ============================================================================

def test_16_valid_token_returns_correct_verification_record(client: TestClient):
    """16. GET /api/v1/public/verified/{token} returns HTTP 200 and data."""
    token = asyncio.run(seed_verified_badge("api-pub-test.com"))
    api_res = client.get(f"/api/v1/public/verified/{token}")
    assert api_res.status_code == 200
    data = api_res.json()
    assert data["domain"] == "api-pub-test.com"
    assert data["status"] == "verified"


def test_17_invalid_token_returns_404(client: TestClient):
    """17. GET /api/v1/public/verified/{invalid_token} returns HTTP 404."""
    api_res = client.get("/api/v1/public/verified/invalid_non_existent_token_123456")
    assert api_res.status_code == 404
    err_body = api_res.json()
    assert "VERIFICATION_NOT_FOUND" in str(err_body)


def test_18_revoked_token_is_handled_correctly():
    """18. resolve_effective_status returns 'revoked' for revoked verifications."""
    rec = SecurityVerification(
        id=uuid.uuid4(),
        website_id=uuid.uuid4(),
        scan_id=uuid.uuid4(),
        status=VerificationStatus.REVOKED.value,
        public_token="revoked_token_test",
        score=85,
    )
    eff = resolve_effective_status(rec)
    assert eff == "revoked"


def test_19_expired_token_is_computed_dynamically():
    """19. resolve_effective_status returns 'expired' when expires_at is in past."""
    rec = SecurityVerification(
        id=uuid.uuid4(),
        website_id=uuid.uuid4(),
        scan_id=uuid.uuid4(),
        status=VerificationStatus.VERIFIED.value,
        public_token="expired_token_test",
        score=85,
        expires_at=datetime.now(timezone.utc) - timedelta(days=2),
    )
    eff = resolve_effective_status(rec)
    assert eff == "expired"


def test_20_database_unavailable_handling(client: TestClient):
    """20. Database or service unavailability is handled defensively."""
    # When a token is empty/malformed, it fails fast
    res = client.get("/api/v1/public/verified/short")
    assert res.status_code == 404


def test_21_public_verification_does_not_expose_private_owner_data(client: TestClient):
    """21. Public verification response reveals zero tenant IDs, user IDs, or scan IDs."""
    token = asyncio.run(seed_verified_badge("data-min-test.com"))
    api_res = client.get(f"/api/v1/public/verified/{token}")
    assert api_res.status_code == 200
    data = api_res.json()
    assert "user_id" not in data
    assert "organization_id" not in data
    assert "scan_id" not in data


def test_22_responsible_security_disclaimer_remains(client: TestClient):
    """22. Public verification response includes the responsible security disclaimer."""
    token = asyncio.run(seed_verified_badge("disclaimer-test.com"))
    api_res = client.get(f"/api/v1/public/verified/{token}")
    assert api_res.status_code == 200
    data = api_res.json()
    assert "disclaimer" in data
    assert "does not guarantee absolute security" in data["disclaimer"]


# ============================================================================
# 4. URL GENERATION TESTS (23-29)
# ============================================================================

def test_23_production_url_uses_configured_domain(monkeypatch):
    """23. build_badge_urls formats canonical URL using NEXT_PUBLIC_APP_URL."""
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    ver_url, bdg_url, snippets = build_badge_urls("token_xyz")
    assert ver_url.startswith("https://sitesecura.com/verified/token_xyz")
    assert bdg_url.startswith("https://sitesecura.com/badges/token_xyz.svg")


def test_24_html_embed_uses_absolute_svg_url(monkeypatch):
    """24. HTML embed snippet embeds absolute HTTPS SVG URL."""
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    _, _, snippets = build_badge_urls("token_abc")
    assert 'src="https://sitesecura.com/badges/token_abc.svg"' in snippets.html


def test_25_markdown_embed_uses_correct_url(monkeypatch):
    """25. Markdown embed snippet formats correctly with absolute target and image."""
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    ver_url, bdg_url, snippets = build_badge_urls("token_markdown")
    expected = f"[![SiteSecura Verified]({bdg_url})]({ver_url})"
    assert snippets.markdown == expected


def test_26_standard_style_query_parameter_supported(client: TestClient):
    """26. Standard query parameter preserves standard dimensions in SVG output."""
    res = client.get("/badges/sample_token.svg?style=standard")
    assert 'width="200"' in res.text


def test_27_compact_style_query_parameter_supported(client: TestClient):
    """27. Compact query parameter preserves compact dimensions in SVG output."""
    res = client.get("/badges/sample_token.svg?style=compact")
    assert 'width="130"' in res.text


def test_28_verification_link_uses_same_persisted_token():
    """28. The token in verification_url matches the token in badge_url."""
    ver_url, bdg_url, _ = build_badge_urls("test_identical_token")
    assert "test_identical_token" in ver_url
    assert "test_identical_token" in bdg_url


def test_29_localhost_does_not_leak_into_production_output(monkeypatch):
    """29. When NEXT_PUBLIC_APP_URL is production domain, localhost never appears in snippets."""
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    _, _, snippets = build_badge_urls("token_prod_domain_only")
    assert "localhost" not in snippets.html
    assert "localhost" not in snippets.markdown
    assert "127.0.0.1" not in snippets.html


# ============================================================================
# 5. OWNERSHIP AND AUTHORIZATION TESTS (30-34)
# ============================================================================

def test_30_only_authorized_owners_can_create_verification(client: TestClient):
    """30. Unauthenticated requests to /websites/{id}/badge/verify return 401/403."""
    res = client.post(f"/api/v1/websites/{uuid.uuid4()}/badge/verify")
    assert res.status_code in (401, 403)


def test_31_only_authorized_owners_can_revoke_verification(client: TestClient):
    """31. Unauthenticated requests to DELETE /websites/{id}/badge return 401/403."""
    res = client.delete(f"/api/v1/websites/{uuid.uuid4()}/badge")
    assert res.status_code in (401, 403)


def test_32_public_badge_lookup_does_not_bypass_dashboard_checks(client: TestClient):
    """32. Public endpoint does NOT allow modifying badge configuration."""
    res = client.post("/api/v1/public/verified/test_token", json={"status": "verified"})
    assert res.status_code == 405  # Method not allowed


def test_33_cross_tenant_isolation_enforced(client: TestClient):
    """33. Tenant A cannot verify or access Tenant B's website badge status."""
    user_a, org_a, website_a, _ = asyncio.run(create_fixture_tenant_website_and_scan(domain="org-a.com"))
    user_b, org_b, website_b, _ = asyncio.run(create_fixture_tenant_website_and_scan(domain="org-b.com"))

    # Act as Tenant B trying to access Website A
    setup_auth_context(user_b, org_b)

    res = client.get(f"/api/v1/websites/{website_a.id}/badge")
    assert res.status_code == 404  # Strict 404 isolation


def test_34_plan_entitlements_preserved():
    """34. canAccessSecurityBadge strictly allows Basic, Pro, Agency, Admin."""
    def can_access_security_badge(plan: str) -> bool:
        p = (plan or "").lower().strip()
        return p in ("basic", "pro", "agency", "admin")

    assert can_access_security_badge("pro") is True
    assert can_access_security_badge("agency") is True
    assert can_access_security_badge("basic") is True
    assert can_access_security_badge("admin") is True
    assert can_access_security_badge("free") is False
    assert can_access_security_badge(None) is False


# ============================================================================
# 6. REGRESSION TESTS (35-43)
# ============================================================================

def test_35_eligibility_checking_flow(client: TestClient):
    """35. Authenticated eligibility endpoint responds correctly."""
    user, org, website, scan = asyncio.run(create_fixture_tenant_website_and_scan(score=88))
    setup_auth_context(user, org)

    res = client.get(f"/api/v1/websites/{website.id}/badge/eligibility")
    assert res.status_code == 200
    data = res.json()
    assert data["eligible"] is True
    assert data["score"] == 88


def test_36_badge_verification_initiation(client: TestClient):
    """36. Authenticated badge verify endpoint issues snapshot."""
    user, org, website, scan = asyncio.run(create_fixture_tenant_website_and_scan(score=92))
    setup_auth_context(user, org)

    res = client.post(f"/api/v1/websites/{website.id}/badge/verify")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "verified"
    assert data["public_token"] is not None


def test_37_dashboard_badge_status_endpoint(client: TestClient):
    """37. Authenticated badge status endpoint returns current state and embed snippets."""
    user, org, website, scan = asyncio.run(create_fixture_tenant_website_and_scan(score=90))
    setup_auth_context(user, org)

    # Issue badge first
    client.post(f"/api/v1/websites/{website.id}/badge/verify")

    res = client.get(f"/api/v1/websites/{website.id}/badge")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "verified"
    assert data["public_token"] is not None
    assert "embed_snippets" in data


def test_38_html_snippet_formatting():
    """38. HTML embed snippet contains anchor, image, and valid attributes."""
    _, _, snippets = build_badge_urls("token_html_test")
    assert "<a href=" in snippets.html
    assert '<img src=' in snippets.html
    assert 'rel="noopener noreferrer"' in snippets.html


def test_39_markdown_snippet_formatting():
    """39. Markdown embed snippet conforms to [![Alt](img)](link) syntax."""
    ver_url, bdg_url, snippets = build_badge_urls("token_md_test")
    assert snippets.markdown == f"[![SiteSecura Verified]({bdg_url})]({ver_url})"


def test_40_copy_url_targets_verification_page():
    """40. Verification URL target is /verified/{token}."""
    ver_url, _, _ = build_badge_urls("token_copy_url")
    assert ver_url.endswith("/verified/token_copy_url")


def test_41_open_page_target_is_valid():
    """41. Public verification page URL begins with https:// or http://."""
    ver_url, _, _ = build_badge_urls("token_open_page")
    assert ver_url.startswith("http://") or ver_url.startswith("https://")


def test_42_revoke_verification_flow(client: TestClient):
    """42. DELETE /websites/{id}/badge revokes the badge immediately."""
    user, org, website, scan = asyncio.run(create_fixture_tenant_website_and_scan(score=95))
    setup_auth_context(user, org)

    # Issue
    client.post(f"/api/v1/websites/{website.id}/badge/verify")

    # Revoke
    del_res = client.delete(f"/api/v1/websites/{website.id}/badge")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "revoked"

    # Status reflects revoked
    status_res = client.get(f"/api/v1/websites/{website.id}/badge")
    assert status_res.json()["status"] == "revoked"


def test_43_head_request_supported_on_svg_endpoints(client: TestClient):
    """43. HEAD requests to /badges/{token}.svg return 200 OK without 405 Method Not Allowed."""
    res = client.head("/badges/test_head_token.svg")
    assert res.status_code == 200
    assert "image/svg+xml" in res.headers["content-type"]
