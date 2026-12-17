"""
SiteSecura - Phase 1N: Real Partner Email Delivery Retry, Resend Sync, Webhook Lifecycle,
Local No-Worker Fallback, & Approval/Invitation Separation Tests.
"""
import asyncio
import hashlib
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
import app.services.partner_application_service as partner_app_module
import app.tasks.email_tasks as email_tasks_module
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.email import EmailDelivery, EmailSuppression, EmailWebhookEvent
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerInvitation,
)
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    build_email_idempotency_key,
    compute_email_hmac_hash,
    normalize_email,
)
from app.services.email_providers.base import EmailDeliveryResult
from app.services.email_webhook_service import process_email_webhook_event

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_phase1n_partner.sqlite3")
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
def isolated_phase1n_db(monkeypatch):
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


ADMIN_HEADERS = {"Authorization": "Bearer dev-token-admin1n-admin"}
AGENCY_HEADERS = {"Authorization": "Bearer dev-token-agency1n-agency"}


def _seed_approved_app_and_pending_invite(
    *,
    business_email: str = "applicant1n@example.com",
    inv_status: str = "pending",
    expired: bool = False,
) -> tuple[AgencyPartnerApplication, AgencyPartner, AgencyPartnerInvitation, str]:
    raw_token = "tok_phase1n_" + uuid.uuid4().hex
    tok_hash = partner_account_module.hash_partner_invitation_token(raw_token)
    sealed_tok = partner_account_module.seal_partner_invitation_token(raw_token)
    app_row = AgencyPartnerApplication(
        id=uuid.uuid4(),
        application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
        full_name="Sam Rivera",
        business_email=business_email,
        phone_country_code="+1",
        phone_number="4155550111",
        country="United States",
        business_name="Rivera Security Ops",
        website_url="https://rivera.example",
        business_type="Web Development Agency",
        city="Austin",
        region="Texas",
        client_website_count="6-20",
        client_categories=["Small Businesses"],
        partnership_interests=["Refer clients"],
        submission_fingerprint=uuid.uuid4().hex + uuid.uuid4().hex,
        status="approved",
        reviewed_at=datetime.now(timezone.utc),
    )
    partner = AgencyPartner(
        id=uuid.uuid4(),
        partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
        application_id=app_row.id,
        status="invited",
    )
    exp_at = (
        datetime.now(timezone.utc) - timedelta(hours=2)
        if expired
        else datetime.now(timezone.utc) + timedelta(days=7)
    )
    inv = AgencyPartnerInvitation(
        id=uuid.uuid4(),
        application_id=app_row.id,
        partner_id=partner.id,
        invited_email=business_email,
        token_hash=tok_hash,
        status=inv_status,
        expires_at=exp_at,
        resend_count=0,
        last_sent_at=datetime.now(timezone.utc),
    )
    with TestingSyncSessionLocal() as db:
        db.add_all([app_row, partner, inv])
        db.commit()
        db.refresh(app_row)
        db.refresh(partner)
        db.refresh(inv)
    return app_row, partner, inv, sealed_tok


# =========================================================================
# 1. Safe Retry Endpoint & Pre-Send/No-Duplicate Guarantees
# =========================================================================

def test_retry_pending_and_failed_delivery_executes_without_duplicate_invitation():
    app_row, partner, inv, sealed_tok = _seed_approved_app_and_pending_invite()
    other_app, _, _, _ = _seed_approved_app_and_pending_invite(business_email="other@example.com")

    deliv_id = uuid.uuid4()
    norm_email = normalize_email(app_row.business_email)
    with TestingSyncSessionLocal() as db:
        db.add(
            EmailDelivery(
                id=deliv_id,
                recipient_email=norm_email,
                recipient_hash=compute_email_hmac_hash(norm_email),
                provider="resend",
                idempotency_key=build_email_idempotency_key(
                    scope="partner_invitation",
                    event_key=f"partner_inv:{inv.id}:v0",
                    recipient_hash=compute_email_hmac_hash(norm_email),
                ),
                template_id="partner_invitation",
                category="support",
                status="failed",
                attempt_count=1,
                last_error_code="TIMEOUT",
                last_error_message="Transient timeout",
                is_retryable_failure=True,
                metadata_json={
                    "dispatch_payload": {
                        "subject": "You're Invited to Join the SiteSecura Agency Partner Program",
                        "template_id": "partner_invitation",
                        "template_context": {
                            "full_name": app_row.full_name,
                            "business_name": app_row.business_name,
                            "applicant_email": norm_email,
                            "application_reference": app_row.application_reference,
                            "expires_at": "2026-12-21 12:00 UTC",
                            "invitation_id": str(inv.id),
                            "sealed_partner_invite_token": sealed_tok,
                        },
                    }
                },
            )
        )
        db.commit()

    client = TestClient(app)

    # RBAC: paid agency SaaS user cannot retry or sync
    assert (
        client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/email-deliveries/{deliv_id}/retry",
            headers=AGENCY_HEADERS,
        ).status_code
        == 403
    )

    # Cross-application ownership check rejects mismatched application_id
    assert (
        client.post(
            f"/api/v1/admin/partner-applications/{other_app.id}/email-deliveries/{deliv_id}/retry",
            headers=ADMIN_HEADERS,
        ).status_code
        == 404
    )

    # Valid admin retry calls Resend via _execute_claimed_delivery without duplicating partner/invite
    with patch.object(
        email_tasks_module, "has_active_email_worker", return_value=False
    ), patch.object(
        email_tasks_module.default_email_service,
        "send_template_email",
        return_value=EmailDeliveryResult(
            success=True,
            provider="resend",
            provider_message_id="re_msg_retry_ok_01",
            status="provider_accepted",
            attempts=1,
        ),
    ) as mock_send:
        r_retry = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/email-deliveries/{deliv_id}/retry",
            headers=ADMIN_HEADERS,
        )
    assert r_retry.status_code == 200, r_retry.text
    assert mock_send.call_count == 1
    assert mock_send.call_args.kwargs["to_email"] == norm_email
    assert mock_send.call_args.kwargs["template_id"] == "partner_invitation"
    assert "accept_url" in mock_send.call_args.kwargs["template_context"]
    assert "https://sitesecura.com/partner/accept-invitation#token=" in mock_send.call_args.kwargs["template_context"]["accept_url"]

    body = r_retry.json()
    matched = [d for d in body["email_deliveries"] if d["id"] == str(deliv_id)]
    assert len(matched) == 1
    assert matched[0]["status"] == "sent"
    assert matched[0]["provider_message_id"] == "re_msg_retry_ok_01"
    assert matched[0]["can_retry"] is False
    assert matched[0]["recipient_email"] == norm_email

    # Repeating retry on already-'sent' row is blocked cleanly (no duplicate send!)
    r_dup = client.post(
        f"/api/v1/admin/partner-applications/{app_row.id}/email-deliveries/{deliv_id}/retry",
        headers=ADMIN_HEADERS,
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["detail"]["error"]["code"] == "DELIVERY_NOT_RETRYABLE"

    with TestingSyncSessionLocal() as db:
        assert (
            db.execute(
                select(func.count(AgencyPartnerInvitation.id)).where(
                    AgencyPartnerInvitation.application_id == app_row.id
                )
            ).scalar()
            == 1
        )
        assert (
            db.execute(
                select(func.count(AgencyPartner.id)).where(
                    AgencyPartner.application_id == app_row.id
                )
            ).scalar()
            == 1
        )
        # Replay claim by an async Celery worker wakes up later -> rejected as already_processed
        replay_res = email_tasks_module.execute_email_delivery_now(deliv_id)
        assert replay_res["status"] == "already_processed"


def test_retry_blocked_when_partner_invitation_is_expired_or_revoked():
    app_row, _, inv, sealed_tok = _seed_approved_app_and_pending_invite(inv_status="revoked")
    deliv_id = uuid.uuid4()
    norm_email = normalize_email(app_row.business_email)
    with TestingSyncSessionLocal() as db:
        db.add(
            EmailDelivery(
                id=deliv_id,
                recipient_email=norm_email,
                recipient_hash=compute_email_hmac_hash(norm_email),
                provider="resend",
                idempotency_key=f"inv-rev-{uuid.uuid4().hex}",
                template_id="partner_invitation",
                category="support",
                status="pending",
                metadata_json={
                    "dispatch_payload": {
                        "template_id": "partner_invitation",
                        "template_context": {
                            "invitation_id": str(inv.id),
                            "sealed_partner_invite_token": sealed_tok,
                        },
                    }
                },
            )
        )
        db.commit()

    client = TestClient(app)
    r_rev = client.post(
        f"/api/v1/admin/partner-applications/{app_row.id}/email-deliveries/{deliv_id}/retry",
        headers=ADMIN_HEADERS,
    )
    assert r_rev.status_code == 409
    assert r_rev.json()["detail"]["error"]["code"] == "INVITATION_NOT_ACTIVE"


# =========================================================================
# 2. Resend Delivery Sync & Webhook Lifecycle Verification
# =========================================================================

def test_sync_resend_status_distinguishes_sent_from_delivered_and_webhooks(monkeypatch):
    app_row, _, inv, _ = _seed_approved_app_and_pending_invite()
    deliv_id = uuid.uuid4()
    norm_email = normalize_email(app_row.business_email)
    msg_id = f"re_msg_{uuid.uuid4().hex[:12]}"
    with TestingSyncSessionLocal() as db:
        db.add(
            EmailDelivery(
                id=deliv_id,
                recipient_email=norm_email,
                recipient_hash=compute_email_hmac_hash(norm_email),
                provider="resend",
                provider_message_id=msg_id,
                idempotency_key=build_email_idempotency_key(
                    scope="partner_invitation",
                    event_key=f"partner_inv:{inv.id}:v0",
                    recipient_hash=compute_email_hmac_hash(norm_email),
                ),
                template_id="partner_invitation",
                category="support",
                status="sent",
                sent_at=datetime.now(timezone.utc),
                attempt_count=1,
            )
        )
        db.commit()

    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test_validkey_0123456789abcdef")

    client = TestClient(app)

    # 1. Resend reports last_event="sent" -> must NOT mark as delivered
    with patch("resend.Emails.get", return_value={"id": msg_id, "last_event": "sent"}):
        r1 = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/email-deliveries/{deliv_id}/sync-status",
            headers=ADMIN_HEADERS,
        )
    assert r1.status_code == 200
    d1 = [d for d in r1.json()["email_deliveries"] if d["id"] == str(deliv_id)][0]
    assert d1["status"] == "sent"
    assert d1["delivered_at"] is None

    # 2. Resend reports last_event="delivered" -> transitions cleanly to delivered with delivered_at
    with patch("resend.Emails.get", return_value={"id": msg_id, "last_event": "delivered"}):
        r2 = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/email-deliveries/{deliv_id}/sync-status",
            headers=ADMIN_HEADERS,
        )
    assert r2.status_code == 200
    d2 = [d for d in r2.json()["email_deliveries"] if d["id"] == str(deliv_id)][0]
    assert d2["status"] == "delivered"
    assert d2["delivered_at"] is not None

    # 3. Webhook bounce/complaint test on another delivery + idempotency
    deliv2_id = uuid.uuid4()
    msg2_id = f"re_msg_{uuid.uuid4().hex[:12]}"
    with TestingSyncSessionLocal() as db:
        db.add(
            EmailDelivery(
                id=deliv2_id,
                recipient_email="bounced1n@example.com",
                recipient_hash=compute_email_hmac_hash("bounced1n@example.com"),
                provider="resend",
                provider_message_id=msg2_id,
                idempotency_key=f"bounce-{uuid.uuid4().hex}",
                template_id="partner_invitation",
                category="support",
                status="sent",
                sent_at=datetime.now(timezone.utc),
                attempt_count=1,
            )
        )
        evt = EmailWebhookEvent(
            id=uuid.uuid4(),
            provider="resend",
            provider_event_id=f"svix_evt_{uuid.uuid4().hex[:10]}",
            event_type="email.bounced",
            provider_message_id=msg2_id,
            processing_status="received",
            payload_hash=hashlib.sha256(b"test-bounce").hexdigest(),
            payload={"created_at": datetime.now(timezone.utc).isoformat(), "bounce": {"type": "Permanent", "subType": "General"}},
        )
        db.add(evt)
        db.commit()

        res_evt = process_email_webhook_event(db, evt.id)
        assert res_evt["status"] == "processed"
        # Duplicate processing is idempotent
        res_dup = process_email_webhook_event(db, evt.id)
        assert res_dup["status"] == "already_completed"

        reloaded_d2 = db.execute(select(EmailDelivery).where(EmailDelivery.id == deliv2_id)).scalar_one()
        assert reloaded_d2.status == "bounced"
        sup = db.execute(
            select(EmailSuppression).where(
                EmailSuppression.email_hash == compute_email_hmac_hash("bounced1n@example.com")
            )
        ).scalar_one_or_none()
        assert sup is not None and sup.is_active is True
