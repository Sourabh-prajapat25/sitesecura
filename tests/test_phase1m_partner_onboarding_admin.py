"""
SiteSecura - Phase 1M: Agency Partner Admin Center, Invitation Email Redesign,
Preview/Test Send, Onboarding Checklist & Cross-Layer Isolation Tests.
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from apps.api.main import app
import app.db.session as session_module
import app.services.partner_account_service as partner_account_module
import app.services.partner_application_service as partner_app_module
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerInvitation,
    AgencyPartnerPayoutProfile,
    AgencyPartnerReferral,
)
from app.models.user import Organization, User
from app.repositories.email_ledger import compute_email_hmac_hash, normalize_email
from app.services.email_dispatch_service import EmailDispatchResult
from app.services.email_providers.fake import FakeEmailProvider
from app.services.email_service import EmailService
from app.services.email_templates.templates import (
    REGISTERED_EMAIL_TEMPLATES,
    render_partner_invitation_email,
)

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_phase1m_partner.sqlite3")
)
TEST_ASYNC_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_ASYNC_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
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
    TEST_SYNC_URL,
    connect_args={"check_same_thread": False},
)
TestingSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def _override_get_db():
    async with TestingAsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


def _override_get_sync_db():
    return TestingSyncSessionLocal()


@pytest.fixture(autouse=True)
def isolated_phase1m_db(monkeypatch):
    async def _reset():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_reset())
    _memory_rate_limits.clear()

    prev_get_db = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_app_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_account_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    monkeypatch.setattr(settings, "PARTNER_INVITATION_RESEND_COOLDOWN_SECONDS", 60)

    try:
        yield
    finally:
        if prev_get_db is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev_get_db
        _memory_rate_limits.clear()


@pytest.fixture(scope="module", autouse=True)
def cleanup_sqlite_file():
    yield
    test_sync_engine.dispose()
    asyncio.run(test_async_engine.dispose())
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


ADMIN_HEADERS = {"Authorization": "Bearer dev-token-admin1m-admin"}
FREE_HEADERS = {"Authorization": "Bearer dev-token-free1m-free"}
PRO_HEADERS = {"Authorization": "Bearer dev-token-pro1m-pro"}
AGENCY_HEADERS = {"Authorization": "Bearer dev-token-agency1m-agency"}


def _seed_application(
    *,
    reference: Optional[str] = None,
    full_name: str = "Jordan Taylor",
    business_email: str = "jordan@northstar.example",
    business_name: str = "Northstar Studio",
    status: str = "pending",
) -> AgencyPartnerApplication:
    ref = reference or f"SP-2026-{uuid.uuid4().hex[:8].upper()}"
    row = AgencyPartnerApplication(
        id=uuid.uuid4(),
        application_reference=ref,
        full_name=full_name,
        business_email=business_email,
        phone_country_code="+1",
        phone_number="4165550199",
        country="Canada",
        business_name=business_name,
        website_url="https://northstar.example",
        business_type="Web Development Agency",
        city="Toronto",
        region="Ontario",
        social_profile_url="https://linkedin.com/company/northstar",
        client_website_count="6-20",
        client_categories=["Small Businesses"],
        current_security_approach="Manual checks",
        partnership_interests=["Refer clients and earn commission."],
        business_description=None,
        submission_fingerprint=uuid.uuid4().hex + uuid.uuid4().hex,
        status=status,
    )
    with TestingSyncSessionLocal() as db:
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def _seed_partner_and_user(
    *,
    email: str = "activepartner@studio.example",
    partner_status: str = "active",
    business_name: str = "Beacon Web Agency",
) -> tuple[User, AgencyPartnerApplication, AgencyPartner]:
    app_row = _seed_application(
        full_name="Alex Morgan",
        business_email=email,
        business_name=business_name,
        status="approved",
    )
    with TestingSyncSessionLocal() as db:
        org = Organization(id=uuid.uuid4(), name=business_name)
        db.add(org)
        db.flush()
        user = User(
            id=uuid.uuid4(),
            firebase_uid=f"uid-{uuid.uuid4().hex[:12]}",
            email=email,
            name="Alex Morgan",
            role="member",
            organization_id=org.id,
        )
        db.add(user)
        db.flush()
        partner = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
            application_id=app_row.id,
            user_id=user.id if partner_status == "active" else None,
            status=partner_status,
            activated_at=datetime.now(timezone.utc) if partner_status == "active" else None,
        )
        db.add(partner)
        db.commit()
        db.refresh(user)
        db.refresh(partner)
    return user, app_row, partner


# =========================================================================
# 1. RBAC & Isolation Across New Admin Center Endpoints
# =========================================================================

def test_phase1m_admin_endpoints_enforce_strict_rbac():
    app_row = _seed_application(status="pending")
    client = TestClient(app)

    admin_endpoints = [
        ("GET", "/api/v1/admin/agency-partners/overview"),
        ("GET", "/api/v1/admin/partners"),
        ("GET", "/api/v1/admin/agency-partners/settings"),
        ("GET", f"/api/v1/admin/partner-applications/{app_row.id}/invitation-preview"),
        ("POST", f"/api/v1/admin/partner-applications/{app_row.id}/invitation-test-send"),
    ]

    for method, url in admin_endpoints:
        # Unauthenticated
        r_unauth = client.request(method, url)
        assert r_unauth.status_code in (401, 403), f"{method} {url} should block unauthenticated"

        # Free, Pro, and Paid Agency SaaS users must all be blocked (403)
        for hdrs in (FREE_HEADERS, PRO_HEADERS, AGENCY_HEADERS):
            r_non_admin = client.request(method, url, headers=hdrs)
            assert r_non_admin.status_code == 403, f"{method} {url} leaked to non-admin {hdrs}"

        # Admin succeeds
        if method == "POST":
            with patch.object(
                partner_account_module.EmailDispatchService,
                "dispatch_email",
                return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
            ):
                r_admin = client.request(method, url, headers=ADMIN_HEADERS, json={})
        else:
            r_admin = client.request(method, url, headers=ADMIN_HEADERS)
        assert r_admin.status_code == 200, f"{method} {url} failed for admin: {r_admin.text}"


# =========================================================================
# 2. Admin Overview, Partners Directory, Settings Real DB Aggregation
# =========================================================================

def test_admin_overview_and_partners_directory_use_real_db_and_exclude_agency_saas():
    _seed_application(status="pending")
    _, _, active_partner = _seed_partner_and_user(
        email="realpartner@agency.example",
        partner_status="active",
        business_name="Verified Horizon Agency",
    )
    # Seed a paid Agency SaaS organization/user which must NEVER appear in /admin/partners
    with TestingSyncSessionLocal() as db:
        saas_org = Organization(id=uuid.uuid4(), name="Paid SaaS Only Org")
        db.add(saas_org)
        db.flush()
        saas_user = User(
            id=uuid.uuid4(),
            firebase_uid="agencysaas-uid",
            email="saas-tier-customer@example.com",
            name="Agency SaaS Subscriber",
            role="agency",
            organization_id=saas_org.id,
        )
        db.add(saas_user)
        db.flush()

        # Add a referral, attribution, and INR commission for active_partner
        ref = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference="REF-2026-REAL0001",
            partner_id=active_partner.id,
            customer_business_name="Client Co",
            customer_contact_name="Pat",
            customer_email_normalized="pat@clientco.example",
            submitted_website_url="https://clientco.example",
            normalized_website_domain="clientco.example",
            relationship_description="Maintained client site",
            partner_consent_confirmed=True,
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.add(ref)
        db.flush()
        attr = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=active_partner.id,
            organization_id=saas_org.id,
            referral_id=ref.id,
            status="active",
            attributed_at=datetime.now(timezone.utc),
        )
        db.add(attr)
        db.flush()
        ledger = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference="COM-2026-REAL0001",
            partner_id=active_partner.id,
            attribution_id=attr.id,
            organization_id=saas_org.id,
            entry_type="first_payment",
            commission_rate_bps=5000,
            eligible_amount_minor=399900,
            commission_amount_minor=199950,
            currency="inr",
            status="eligible",
        )
        db.add(ledger)
        db.commit()

    client = TestClient(app)

    ov = client.get("/api/v1/admin/agency-partners/overview", headers=ADMIN_HEADERS)
    assert ov.status_code == 200
    body = ov.json()
    assert body["applications_total"] == 2
    assert body["applications_by_status"]["pending"] == 1
    assert body["applications_by_status"]["approved"] == 1
    assert body["partners_total"] == 1
    assert body["partners_by_status"]["active"] == 1
    assert body["referrals_total"] == 1
    assert body["active_attributions"] == 1
    assert body["commission_totals_by_currency"]["INR"] == 199950
    assert body["eligible_unsettled_by_currency"]["INR"] == 199950
    assert body["pending_actions"]["pending_applications"] == 1
    assert isinstance(body["recent_activity"], list)

    dir_resp = client.get("/api/v1/admin/partners", headers=ADMIN_HEADERS)
    assert dir_resp.status_code == 200
    dir_body = dir_resp.json()
    assert dir_body["total"] == 1
    item = dir_body["items"][0]
    assert item["business_name"] == "Verified Horizon Agency"
    assert item["linked_user_email"] == "realpartner@agency.example"
    assert item["referral_count"] == 1
    assert item["active_attribution_count"] == 1
    assert item["commission_earned_minor_by_currency"]["INR"] == 199950
    assert all(i["linked_user_email"] != "saas-tier-customer@example.com" for i in dir_body["items"])

    cfg = client.get("/api/v1/admin/agency-partners/settings", headers=ADMIN_HEADERS)
    assert cfg.status_code == 200
    cfg_body = cfg.json()
    assert cfg_body["first_payment_commission_percent"] == 50
    assert cfg_body["recurring_payment_commission_percent"] == 20
    assert cfg_body["payout_require_verified_profile"] is True


# =========================================================================
# 3. Application Approval Flow, Idempotency & No Auto-Provisioning
# =========================================================================

def test_approval_is_idempotent_and_keeps_invitation_separate():
    app_row = _seed_application(status="pending")
    client = TestClient(app)

    dispatch_calls = []

    def _capture_dispatch(db, **kwargs):
        dispatch_calls.append(kwargs)
        return EmailDispatchResult(delivery_id=None, status="pending", enqueued=True)

    with patch.object(partner_app_module.EmailDispatchService, "dispatch_email", side_effect=_capture_dispatch):
        r1 = client.patch(
            f"/api/v1/admin/partner-applications/{app_row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "approved", "expected_current_status": "pending"},
        )
    assert r1.status_code == 200
    assert r1.json()["new_status"] == "approved"
    assert r1.json()["notification_email_status"] == "queued"
    approval_calls = [c for c in dispatch_calls if c.get("template_id") == "partner_application_approved"]
    assert len(approval_calls) == 1

    # Duplicate non-stale approve is cleanly idempotent without duplicate email/partner
    with patch.object(partner_app_module.EmailDispatchService, "dispatch_email", side_effect=_capture_dispatch):
        r_dup = client.patch(
            f"/api/v1/admin/partner-applications/{app_row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "approved"},
        )
    assert r_dup.status_code == 200
    assert r_dup.json()["previous_status"] == "approved"
    assert r_dup.json()["new_status"] == "approved"
    assert r_dup.json()["notification_email_status"] == "skipped"
    approval_calls_after = [c for c in dispatch_calls if c.get("template_id") == "partner_application_approved"]
    assert len(approval_calls_after) == 1

    # Stale optimistic lock check still returns 409 STATUS_CONFLICT
    r_stale = client.patch(
        f"/api/v1/admin/partner-applications/{app_row.id}/status",
        headers=ADMIN_HEADERS,
        json={"target_status": "approved", "expected_current_status": "pending"},
    )
    assert r_stale.status_code == 409
    assert r_stale.json()["detail"]["error"]["code"] == "STATUS_CONFLICT"

    with TestingSyncSessionLocal() as db:
        assert db.execute(select(func.count(AgencyPartner.id))).scalar() == 0
        assert db.execute(select(func.count(AgencyPartnerInvitation.id))).scalar() == 0


# =========================================================================
# 4. Invitation Email Template Redesign, XSS Escaping & Valid Links
# =========================================================================

def test_partner_invitation_email_template_and_preview_rendering():
    assert "partner_invitation" in REGISTERED_EMAIL_TEMPLATES
    assert "partner_invitation_test" in REGISTERED_EMAIL_TEMPLATES

    subj, html_body, text_body = render_partner_invitation_email(
        full_name="Sam <script>alert(1)</script>",
        business_name="Acme & Co <b>Studio</b>",
        applicant_email="sam@acme.example",
        application_reference="SP-2026-1234ABCD",
        expires_at="2026-12-21 12:00 UTC",
        accept_url="https://sitesecura.com/partner/accept-invitation#token=tok_secret_123",
    )

    assert "SiteSecura Agency Partner Program" in subj
    assert "<script>" not in html_body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_body
    assert "Acme &amp; Co &lt;b&gt;Studio&lt;/b&gt;" in html_body
    assert "Activate Your Partner Account" in html_body
    assert "50% on the first eligible subscription payment" in html_body
    assert "20% on subsequent eligible recurring subscription payments" in html_body
    assert "How to Activate Your Partner Workspace" in html_body
    assert "Security Notice" in html_body
    assert "https://sitesecura.com/partners/terms" in html_body
    assert "https://sitesecura.com/partners/terms" in text_body
    assert "https://sitesecura.com/privacy" in html_body
    assert "https://sitesecura.com/terms" in html_body
    assert "tok_secret_123" in html_body
    assert "tok_secret_123" in text_body

    # Test EmailService with FakeEmailProvider for partner_invitation_test
    fake_provider = FakeEmailProvider()
    svc = EmailService(provider=fake_provider)
    res = svc.send_template_email(
        to_email="admin@sitesecura.com",
        template_id="partner_invitation_test",
        template_context={
            "full_name": "Jordan Taylor",
            "business_name": "Northstar Studio",
            "applicant_email": "jordan@northstar.example",
            "application_reference": "SP-2026-TEST9999",
            "expires_at": "2026-12-21 12:00 UTC",
            "accept_url": "https://sitesecura.com/partner/accept-invitation#test-preview-non-activating",
        },
    )
    assert res.success is True
    sent = fake_provider.sent_messages[0]
    assert sent.subject.startswith("[TEST PREVIEW]")
    assert "Admin Test Preview" in sent.html_body
    assert "#test-preview-non-activating" in sent.html_body


# =========================================================================
# 5. Preview & Controlled Test Send Endpoints + Rate Limiting + Ledger
# =========================================================================

def test_preview_and_test_send_never_create_live_tokens_and_surface_in_detail():
    app_row = _seed_application(status="pending", business_email="applicant@studio.example")
    client = TestClient(app)

    prev = client.get(
        f"/api/v1/admin/partner-applications/{app_row.id}/invitation-preview",
        headers=ADMIN_HEADERS,
    )
    assert prev.status_code == 200
    prev_body = prev.json()
    assert prev_body["application_reference"] == app_row.application_reference
    assert "#preview-only-non-activating" in prev_body["preview_cta_url"]
    assert "#preview-only-non-activating" in prev_body["html_body"]
    assert "tok_" not in prev_body["html_body"]
    assert prev_body["sender_from"] == "SiteSecura Partner Team <support@sitesecura.com>"

    # Send controlled test email to an explicit valid address (never touches live invitations)
    fake_delivery_id = uuid.uuid4()
    with TestingSyncSessionLocal() as db:
        db.add(
            EmailDelivery(
                id=fake_delivery_id,
                recipient_email="qa@sitesecura.com",
                recipient_hash=compute_email_hmac_hash("qa@sitesecura.com"),
                provider="resend",
                provider_message_id="re_msg_test_001",
                idempotency_key=f"test-idem-{uuid.uuid4().hex}",
                template_id="partner_invitation_test",
                category="support",
                status="sent",
                attempt_count=1,
            )
        )
        db.commit()

    with patch.object(
        partner_account_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=fake_delivery_id, status="sent", enqueued=True),
    ) as mock_dispatch:
        ts = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/invitation-test-send",
            headers=ADMIN_HEADERS,
            json={"recipient_email": "qa@sitesecura.com"},
        )
    assert ts.status_code == 200
    ts_body = ts.json()
    assert ts_body["is_test_preview"] is True
    assert ts_body["recipient_email"] == "qa@sitesecura.com"
    assert ts_body["subject"].startswith("[TEST PREVIEW]")
    assert ts_body["provider_message_id"] == "re_msg_test_001"
    assert mock_dispatch.call_args.kwargs["template_id"] == "partner_invitation_test"
    assert mock_dispatch.call_args.kwargs["scope"] == "partner_invitation_test"

    # Reject invalid/header-injected test recipients
    bad_ts = client.post(
        f"/api/v1/admin/partner-applications/{app_row.id}/invitation-test-send",
        headers=ADMIN_HEADERS,
        json={"recipient_email": "bad\r\n@sitesecura.com"},
    )
    assert bad_ts.status_code == 400

    # Verify application stayed pending and zero live partner/invitation rows exist
    with TestingSyncSessionLocal() as db:
        reloaded = db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == app_row.id)
        ).scalar_one()
        assert reloaded.status == "pending"
        assert db.execute(select(func.count(AgencyPartner.id))).scalar() == 0
        assert db.execute(select(func.count(AgencyPartnerInvitation.id))).scalar() == 0

    # Detail endpoint surfaces full EmailDelivery observability including test preview row
    detail = client.get(
        f"/api/v1/admin/partner-applications/{app_row.id}",
        headers=ADMIN_HEADERS,
    )
    assert detail.status_code == 200
    deliveries = detail.json()["email_deliveries"]
    test_items = [d for d in deliveries if d["template_id"] == "partner_invitation_test"]
    assert len(test_items) == 1
    assert test_items[0]["provider_message_id"] == "re_msg_test_001"
    assert test_items[0]["attempt_count"] == 1

    # Rate limit: 5 requests per 60s per admin (ts + bad_ts already used 2 slots -> 3 more allowed, 6th returns 429)
    with patch.object(
        partner_account_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        for _ in range(3):
            r_ok = client.post(
                f"/api/v1/admin/partner-applications/{app_row.id}/invitation-test-send",
                headers=ADMIN_HEADERS,
                json={"recipient_email": "qa@sitesecura.com"},
            )
            assert r_ok.status_code == 200
        r_429 = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/invitation-test-send",
            headers=ADMIN_HEADERS,
            json={"recipient_email": "qa@sitesecura.com"},
        )
        assert r_429.status_code == 429


# =========================================================================
# 6. Full Invitation Lifecycle + Partner Portal Checklist Real State
# =========================================================================

def test_partner_invitation_lifecycle_and_real_onboarding_checklist():
    app_row = _seed_application(status="pending", business_email="founderbright@example.com")
    client = TestClient(app)

    # Approve application
    with patch.object(
        partner_app_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        r_app = client.patch(
            f"/api/v1/admin/partner-applications/{app_row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "approved"},
        )
    assert r_app.status_code == 200

    # Issue invitation capturing sealed token via mocked dispatch
    captured_inv_ctx = {}

    def _capture_inv_dispatch(db, **kwargs):
        captured_inv_ctx.update(kwargs.get("template_context") or {})
        return EmailDispatchResult(delivery_id=None, status="pending", enqueued=True)

    with patch.object(
        partner_account_module.EmailDispatchService,
        "dispatch_email",
        side_effect=_capture_inv_dispatch,
    ):
        r_inv = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/invite",
            headers=ADMIN_HEADERS,
        )
    assert r_inv.status_code == 200
    assert captured_inv_ctx.get("business_name") == app_row.business_name
    assert captured_inv_ctx.get("applicant_email") == app_row.business_email
    raw_token = partner_account_module.unseal_partner_invitation_token(
        captured_inv_ctx["sealed_partner_invite_token"]
    )

    # Wrong-email user cannot accept invitation
    wrong_headers = {"Authorization": "Bearer dev-token-wrongemail-member"}
    r_wrong = client.post(
        "/api/v1/partner-invitations/accept",
        headers=wrong_headers,
        json={"token": raw_token},
    )
    assert r_wrong.status_code == 403

    # Seed matching user & accept invitation cleanly
    with TestingSyncSessionLocal() as db:
        org = Organization(id=uuid.uuid4(), name="Bright Studio Org")
        db.add(org)
        db.flush()
        partner_user = User(
            id=uuid.uuid4(),
            firebase_uid="founderbright-uid",
            email="founderbright@example.com",
            name="Founder Bright",
            role="member",
            organization_id=org.id,
        )
        db.add(partner_user)
        db.commit()

    partner_headers = {"Authorization": "Bearer dev-token-founderbright-member"}
    # Paid Agency SaaS user CANNOT access /partner/dashboard
    assert client.get("/api/v1/partner/dashboard", headers=AGENCY_HEADERS).status_code == 403

    # Pre-create dev token identity matching dev-token pattern? Check dev token parsing in test:
    # Actually let's use partner user mapped directly via email or verify accept creates/links user cleanly!
    # For SQLite tests `dev-token-<uid>-<role>` generates `<uid>@example.com` unless user already exists by firebase_uid.
    with TestingSyncSessionLocal() as db:
        existing_u = db.execute(
            select(User).where(User.email == "founderbright@example.com")
        ).scalar_one()
        existing_u.firebase_uid = "founderbright"
        db.commit()

    with patch.object(
        partner_account_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        r_acc = client.post(
            "/api/v1/partner-invitations/accept",
            headers=partner_headers,
            json={"token": raw_token},
        )
    assert r_acc.status_code == 200
    assert r_acc.json()["status"] == "active"

    # Single-use token replay fails cleanly
    r_replay = client.post(
        "/api/v1/partner-invitations/accept",
        headers=partner_headers,
        json={"token": raw_token},
    )
    assert r_replay.status_code in (400, 409)

    # Check Partner Dashboard 5-item checklist before payout profile & referral
    dash1 = client.get("/api/v1/partner/dashboard", headers=partner_headers)
    assert dash1.status_code == 200
    d1_body = dash1.json()
    assert "next partner release" not in str(d1_body).lower()
    chk1 = {item["key"]: item["completed"] for item in d1_body["onboarding_checklist"]}
    assert chk1 == {
        "application_approved": True,
        "account_activated": True,
        "payout_profile_submitted": False,
        "payout_profile_verified": False,
        "first_referral_submitted": False,
    }

    # Add unverified payout profile & a referral directly in DB -> submitted=True, verified=False, referral=True
    with TestingSyncSessionLocal() as db:
        partner_row = db.execute(
            select(AgencyPartner).where(AgencyPartner.application_id == app_row.id)
        ).scalar_one()
        db.add(
            AgencyPartnerPayoutProfile(
                id=uuid.uuid4(),
                profile_reference="PPF-2026-TEST0001",
                partner_id=partner_row.id,
                payout_method="upi",
                account_holder_name="Founder Bright",
                country_code="IN",
                currency="inr",
                upi_id_encrypted="enc_upi_val",
                upi_id_masked="fou***@oksbi",
                verification_status="pending_review",
                is_default=True,
                is_active=True,
            )
        )
        db.add(
            AgencyPartnerReferral(
                id=uuid.uuid4(),
                referral_reference="REF-2026-TEST0001",
                partner_id=partner_row.id,
                customer_business_name="Prospect Co",
                customer_contact_name="Chris",
                customer_email_normalized="chris@prospect.example",
                submitted_website_url="https://prospect.example",
                normalized_website_domain="prospect.example",
                relationship_description="Website client",
                partner_consent_confirmed=True,
                status="awaiting_customer_confirmation",
                expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            )
        )
        db.commit()

    dash2 = client.get("/api/v1/partner/dashboard", headers=partner_headers)
    assert dash2.status_code == 200
    chk2 = {item["key"]: item["completed"] for item in dash2.json()["onboarding_checklist"]}
    assert chk2["payout_profile_submitted"] is True
    assert chk2["payout_profile_verified"] is False
    assert chk2["first_referral_submitted"] is True

    # Verify payout profile by admin -> payout_profile_verified becomes True
    with TestingSyncSessionLocal() as db:
        prof = db.execute(
            select(AgencyPartnerPayoutProfile).where(
                AgencyPartnerPayoutProfile.profile_reference == "PPF-2026-TEST0001"
            )
        ).scalar_one()
        prof.verification_status = "verified"
        prof.verified_at = datetime.now(timezone.utc)
        db.commit()

    dash3 = client.get("/api/v1/partner/dashboard", headers=partner_headers)
    assert dash3.status_code == 200
    chk3 = {item["key"]: item["completed"] for item in dash3.json()["onboarding_checklist"]}
    assert all(chk3.values())
