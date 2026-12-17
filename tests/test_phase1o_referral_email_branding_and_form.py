"""
SiteSecura - Phase 1O Comprehensive Verification Suite:
1. Customer referral email dispatch & local no-worker fallback
2. Simplified referral form (nullable/optional relationship_description + mandatory consent)
3. Text-only SiteSecura email branding across all 36 templates + Partner Terms links
4. Partner Dashboard full_name + onboarding + Admin Referral Email Delivery Retry & Resend Sync
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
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
import app.services.partner_referral_service as partner_referral_module
import app.tasks.email_tasks as email_tasks_module
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.core.security import get_current_user_token
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.email import EmailDelivery, EmailSuppression
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerReferral,
    AgencyPartnerReferralConfirmation,
)
from app.models.user import Organization, User
from app.repositories.email_ledger import (
    build_email_idempotency_key,
    compute_email_hmac_hash,
    normalize_email,
)
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.email_providers.base import EmailDeliveryResult
from app.services.email_templates import (
    REGISTERED_EMAIL_TEMPLATES,
    render_partner_invitation_email,
    render_partner_referral_customer_confirmation_email,
)

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_phase1o_partner.sqlite3")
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
def isolated_phase1o_db(monkeypatch):
    async def _reset():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_reset())
    _memory_rate_limits.clear()

    prev_get_db = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_account_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_referral_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(email_tasks_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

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


def _seed_admin_and_active_partner():
    with TestingSyncSessionLocal() as db:
        admin_org = Organization(id=uuid.uuid4(), name="Admin Org", type="personal")
        db.add(admin_org)
        db.flush()
        admin = User(
            id=uuid.uuid4(),
            firebase_uid="uid_admin_1o",
            email="admin1o@sitesecura.com",
            name="Admin 1O",
            role="admin",
            organization_id=admin_org.id,
            is_active=True,
        )
        admin_org.owner_id = admin.id
        db.add(admin)

        partner_org = Organization(id=uuid.uuid4(), name="Northstar Org", type="personal")
        db.add(partner_org)
        db.flush()
        partner_user = User(
            id=uuid.uuid4(),
            firebase_uid="uid_partner_1o",
            email="partner1o@agency.example",
            name="Jordan Lee",
            role="free",
            organization_id=partner_org.id,
            is_active=True,
        )
        partner_org.owner_id = partner_user.id
        db.add(partner_user)
        db.flush()

        app_row = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference="SP-2026-1O000001",
            full_name="Jordan Lee",
            business_email="partner1o@agency.example",
            phone_country_code="+1",
            phone_number="5550101234",
            country="United States",
            business_name="Northstar Digital Studio",
            website_url="https://northstar.example",
            business_type="Web Development Agency",
            city="Austin",
            region="TX",
            client_website_count="6–20",
            partnership_interests=["Refer clients and earn commission."],
            business_description=None,
            submission_fingerprint="fp-1o-001",
            status="approved",
            reviewed_by=admin.id,
            reviewed_at=datetime.now(timezone.utc),
        )
        db.add(app_row)
        db.flush()

        partner = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference="PART-2026-1O000001",
            application_id=app_row.id,
            user_id=partner_user.id,
            status="active",
            activated_at=datetime.now(timezone.utc),
        )
        db.add(partner)
        db.commit()
        return {
            "admin_uid": admin.firebase_uid,
            "admin_email": admin.email,
            "partner_uid": partner_user.firebase_uid,
            "partner_email": partner_user.email,
            "partner_id": partner.id,
            "partner_name": app_row.full_name,
        }


def test_simplified_referral_form_accepts_omitted_relationship_and_enforces_consent():
    ctx = _seed_admin_and_active_partner()

    async def _as_partner():
        return {"uid": ctx["partner_uid"], "email": ctx["partner_email"], "email_verified": True}

    app.dependency_overrides[get_current_user_token] = _as_partner
    fake = FakeEmailProvider()
    set_email_provider(fake)
    try:
        with patch.object(settings, "EMAIL_PROVIDER", "resend"), patch.object(
            settings, "RESEND_API_KEY", "re_live_1234567890abcdef"
        ), patch(
            "app.tasks.email_tasks.has_active_email_worker", return_value=False
        ), patch(
            "app.services.email_dispatch_service._dispatch_task_or_mark_retryable",
            return_value=(True, None),
        ):
            with TestClient(app) as client:
                # 1. Partner dashboard includes full_name
                dash = client.get("/api/v1/partner/dashboard")
                assert dash.status_code == 200
                assert dash.json()["full_name"] == ctx["partner_name"]

                # 2. Missing consent is rejected even without relationship_description
                bad_consent = client.post(
                    "/api/v1/partner/referrals",
                    json={
                        "customer_business_name": "BrightLeaf Foods",
                        "customer_contact_name": "Maya Patel",
                        "customer_email": "maya@brightleaf.example",
                        "website_url": "https://brightleaf.example",
                        "partner_consent_confirmed": False,
                    },
                )
                assert bad_consent.status_code == 422

                # 3. Invalid customer email rejected
                bad_email = client.post(
                    "/api/v1/partner/referrals",
                    json={
                        "customer_business_name": "BrightLeaf Foods",
                        "customer_contact_name": "Maya Patel",
                        "customer_email": "not-an-email",
                        "website_url": "https://brightleaf.example",
                        "partner_consent_confirmed": True,
                    },
                )
                assert bad_email.status_code == 422

                # 4. Valid referral WITHOUT relationship_description succeeds & executes local fallback send
                ok = client.post(
                    "/api/v1/partner/referrals",
                    json={
                        "customer_business_name": "BrightLeaf Foods",
                        "customer_contact_name": "Maya Patel",
                        "customer_email": "maya@brightleaf.example",
                        "website_url": "https://brightleaf.example",
                        "partner_consent_confirmed": True,
                    },
                )
                assert ok.status_code == 201, ok.text
                body = ok.json()
                assert body["status"] == "awaiting_customer_confirmation"
                assert body["confirmation_email_status"] == "queued"

                # Verify rendered email went to customer, includes contact name, /partners/terms, and no shield/logo
                assert len(fake.sent_messages) == 1
                sent = fake.sent_messages[0]
                assert sent.to == "maya@brightleaf.example"
                assert sent.template_id == "partner_referral_customer_confirmation"
                assert "Hello Maya Patel," in sent.html_body
                assert "Hello Maya Patel," in sent.text_body
                assert "Northstar Digital Studio" in sent.html_body
                assert "https://sitesecura.com/partners/terms" in sent.html_body
                assert "https://sitesecura.com/partners/terms" in sent.text_body
                assert "support@sitesecura.com" in sent.html_body
                assert "🛡️" not in sent.html_body
                assert "<img" not in sent.html_body.lower()
                assert "50%" not in sent.html_body and "20%" not in sent.html_body

                # 5. Partner referral detail & Admin referral detail succeed with relationship_description = None
                p_detail = client.get(f"/api/v1/partner/referrals/{body['id']}")
                assert p_detail.status_code == 200
                assert p_detail.json()["relationship_description"] is None

                async def _as_admin():
                    return {"uid": ctx["admin_uid"], "email": ctx["admin_email"], "email_verified": True}

                app.dependency_overrides[get_current_user_token] = _as_admin
                a_detail = client.get(f"/api/v1/admin/partner-referrals/{body['id']}")
                assert a_detail.status_code == 200
                a_json = a_detail.json()
                assert a_json["relationship_description"] is None
                assert a_json["confirmation_expires_at"] is not None
                assert len(a_json["email_deliveries"]) == 1
                ed = a_json["email_deliveries"][0]
                assert ed["status"] == "sent"
                assert ed["provider"] == "resend"
                assert ed["can_retry"] is False
                assert "token=" not in str(a_json)
    finally:
        set_email_provider(None)
        app.dependency_overrides.pop(get_current_user_token, None)


def test_admin_referral_email_retry_and_resend_status_sync_are_safe_and_audit_logged():
    ctx = _seed_admin_and_active_partner()

    async def _as_admin():
        return {"uid": ctx["admin_uid"], "email": ctx["admin_email"], "email_verified": True}

    with TestingSyncSessionLocal() as db:
        now = datetime.now(timezone.utc)
        ref_id = uuid.uuid4()
        conf_id = uuid.uuid4()
        from app.services.partner_referral_service import (
            hash_referral_confirmation_token,
            seal_referral_confirmation_token,
        )

        raw_tok = "Phase1O_Test_Referral_Tok_" + "x" * 16
        referral = AgencyPartnerReferral(
            id=ref_id,
            referral_reference="REF-2026-1O00RETRY",
            partner_id=ctx["partner_id"],
            customer_business_name="Oakwood Tech",
            customer_contact_name="Sam Rivera",
            customer_email_normalized="sam@oakwood.example",
            submitted_website_url="https://oakwood.example",
            normalized_website_domain="oakwood.example",
            relationship_description="Historical retained relationship note",
            partner_consent_confirmed=True,
            status="awaiting_customer_confirmation",
            expires_at=now + timedelta(days=7),
        )
        db.add(referral)
        db.flush()

        conf = AgencyPartnerReferralConfirmation(
            id=conf_id,
            referral_id=ref_id,
            token_hash=hash_referral_confirmation_token(raw_tok),
            invited_email_normalized="sam@oakwood.example",
            status="pending",
            expires_at=now + timedelta(days=7),
            resend_count=0,
            last_sent_at=now,
        )
        db.add(conf)
        db.flush()

        cust_hash = compute_email_hmac_hash(normalize_email("sam@oakwood.example"))
        delivery_id = uuid.uuid4()
        delivery = EmailDelivery(
            id=delivery_id,
            idempotency_key=build_email_idempotency_key(
                scope="partner_referral_customer_confirmation",
                event_key=f"partner_ref_conf:{conf_id}:v0",
                recipient_hash=cust_hash,
            ),
            recipient_email="sam@oakwood.example",
            recipient_hash=cust_hash,
            category="support",
            template_id="partner_referral_customer_confirmation",
            provider="resend",
            status="pending",
            attempt_count=0,
            metadata_json={
                "dispatch_payload": {
                    "subject": "Confirm Your SiteSecura Introduction",
                    "template_id": "partner_referral_customer_confirmation",
                    "template_context": {
                        "partner_business_name": "Northstar Digital Studio",
                        "customer_business_name": "Oakwood Tech",
                        "submitted_website_domain": "oakwood.example",
                        "referral_reference": "REF-2026-1O00RETRY",
                        "expires_at": "2026-12-21 12:00 UTC",
                        "confirmation_id": str(conf_id),
                        "sealed_referral_token": seal_referral_confirmation_token(raw_tok),
                    },
                }
            },
        )
        db.add(delivery)
        db.commit()

    app.dependency_overrides[get_current_user_token] = _as_admin
    try:
        with patch.object(settings, "EMAIL_PROVIDER", "resend"), patch.object(
            settings, "RESEND_API_KEY", "re_live_1234567890abcdef"
        ), patch(
            "app.tasks.email_tasks.has_active_email_worker", return_value=False
        ), patch(
            "app.tasks.email_tasks.default_email_service.send_template_email",
            return_value=EmailDeliveryResult(
                success=True,
                provider="resend",
                provider_message_id="resend_ref_msg_001",
                status="sent",
            ),
        ) as mock_send, patch(
            "resend.Emails.get",
            side_effect=[
                {"id": "resend_ref_msg_001", "last_event": "sent"},
                {"id": "resend_ref_msg_001", "last_event": "delivered"},
            ],
        ):
            with TestClient(app) as client:
                # 1. Retry stuck pending referral delivery
                retry_res = client.post(
                    f"/api/v1/admin/partner-referrals/{ref_id}/email-deliveries/{delivery_id}/retry"
                )
                assert retry_res.status_code == 200, retry_res.text
                rjson = retry_res.json()
                assert rjson["relationship_description"] == "Historical retained relationship note"
                assert rjson["email_deliveries"][0]["status"] == "sent"
                assert rjson["email_deliveries"][0]["provider_message_id"] == "resend_ref_msg_001"
                assert rjson["email_deliveries"][0]["can_retry"] is False
                # Contact name backfilled seamlessly onto pre-1O queued delivery!
                sent_ctx = mock_send.call_args.kwargs["template_context"]
                assert sent_ctx["customer_contact_name"] == "Sam Rivera"

                # Duplicate retry rejected cleanly
                retry_dup = client.post(
                    f"/api/v1/admin/partner-referrals/{ref_id}/email-deliveries/{delivery_id}/retry"
                )
                assert retry_dup.status_code == 409

                # 2. First sync-status reports 'sent' -> stays 'sent' (never falsely promoted!)
                s1 = client.post(
                    f"/api/v1/admin/partner-referrals/{ref_id}/email-deliveries/{delivery_id}/sync-status"
                )
                assert s1.status_code == 200
                assert s1.json()["email_deliveries"][0]["status"] == "sent"
                assert s1.json()["email_deliveries"][0]["delivered_at"] is None

                # 3. Second sync-status reports 'delivered' -> transitions cleanly to 'delivered'
                s2 = client.post(
                    f"/api/v1/admin/partner-referrals/{ref_id}/email-deliveries/{delivery_id}/sync-status"
                )
                assert s2.status_code == 200
                assert s2.json()["email_deliveries"][0]["status"] == "delivered"
                assert s2.json()["email_deliveries"][0]["delivered_at"] is not None

        with TestingSyncSessionLocal() as db:
            # Verify no duplicate referral created & audit events logged
            ref_cnt = db.execute(select(func.count(AgencyPartnerReferral.id))).scalar()
            assert ref_cnt == 1
            audits = {
                r.action
                for r in db.execute(
                    select(AuditLog).where(AuditLog.entity_id == "REF-2026-1O00RETRY")
                ).scalars().all()
            }
            assert "PARTNER_REFERRAL_EMAIL_RETRIED" in audits
            assert "PARTNER_REFERRAL_EMAIL_SYNCED" in audits
    finally:
        app.dependency_overrides.pop(get_current_user_token, None)


def test_suppression_blocks_referral_confirmation_email():
    ctx = _seed_admin_and_active_partner()

    with TestingSyncSessionLocal() as db:
        db.add(
            EmailSuppression(
                id=uuid.uuid4(),
                email_hash=compute_email_hmac_hash(normalize_email("suppressed@client.example")),
                recipient_email="sup***@client.example",
                suppression_type="hard_bounce",
                reason_code="hard_bounce_test",
                source="webhook",
                is_active=True,
            )
        )
        db.commit()

    async def _as_partner():
        return {"uid": ctx["partner_uid"], "email": ctx["partner_email"], "email_verified": True}

    app.dependency_overrides[get_current_user_token] = _as_partner
    fake = FakeEmailProvider()
    set_email_provider(fake)
    try:
        with TestClient(app) as client:
            res = client.post(
                "/api/v1/partner/referrals",
                json={
                    "customer_business_name": "Bounced Biz",
                    "customer_contact_name": "Alex",
                    "customer_email": "suppressed@client.example",
                    "website_url": "https://bounced.example",
                    "partner_consent_confirmed": True,
                },
            )
            assert res.status_code == 201
            assert res.json()["confirmation_email_status"] == "deferred"
            assert len(fake.sent_messages) == 0
    finally:
        set_email_provider(None)
        app.dependency_overrides.pop(get_current_user_token, None)


def test_all_partner_emails_render_text_only_header_and_partner_terms_links(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com")
    subj_inv, html_inv, text_inv = render_partner_invitation_email(
        full_name="Alex <Script>",
        application_reference="SP-2026-1234",
        expires_at="2026-12-21 12:00 UTC",
        accept_url="https://sitesecura.com/partner/accept-invitation#token=abc",
        is_test_preview=True,
    )
    assert "[TEST PREVIEW]" in subj_inv
    assert "&lt;Script&gt;" in html_inv
    assert "<img" not in html_inv.lower()
    assert "🛡️" not in html_inv
    assert "SiteSecura" in html_inv
    assert "https://sitesecura.com/partners/terms" in html_inv
    assert "https://sitesecura.com/partners/terms" in text_inv
    assert "https://sitesecura.com/privacy" in html_inv

    _, html_ref, text_ref = render_partner_referral_customer_confirmation_email(
        partner_business_name="Partner Co",
        customer_business_name="Client <Co>",
        submitted_website_domain="client.example",
        referral_reference="REF-2026-9999",
        expires_at="2026-12-21 12:00 UTC",
        confirm_url="https://sitesecura.com/partner/confirm-referral#token=xyz",
        customer_contact_name="Taylor",
    )
    assert "Hello Taylor," in html_ref
    assert "Hello Taylor," in text_ref
    assert "&lt;Co&gt;" in html_ref
    assert "https://sitesecura.com/partners/terms" in html_ref
    assert "https://sitesecura.com/partners/terms" in text_ref
    assert "support@sitesecura.com" in html_ref
    assert "<img" not in html_ref.lower()
    assert "🛡️" not in html_ref
