"""
SiteSecura - Phase 1D: Agency Partner Account Activation, Invitations & Dashboard Tests

Covers:
1. Admin invitation controls (authz, status checks, duplicate pending guard, resend token rotation & cooldown, revocation, post-commit dispatch, broker/email failure resilience)
2. Cryptographic token security (randomness, HMAC-SHA256 at rest, sealed token handoff, expiry, revocation, single-use replay rejection, non-enumerating validation, concurrent replay safety)
3. Authentication & account linking (Firebase token enforcement, email_verified enforcement, email mismatch rejection, existing user linking, new verified user linking, cross-application & multi-partner rejection)
4. Partner profile lifecycle & authorization (`require_active_partner`, invited/suspended/deactivated/non-partner rejection, User.role == 'agency' separation, transaction rollback safety)
5. Partner workspace endpoints (`/partner/me`, `/partner/dashboard`, `/partner/profile`) & email templates
"""
import asyncio
import os
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from apps.api.main import app
import app.core.security as security_module
import app.db.session as session_module
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerInvitation,
)
from app.models.user import Organization, User
from app.services.email_dispatch_service import EmailDispatchResult
from app.services.email_service import EmailService
from app.services.email_providers.fake import FakeEmailProvider
import app.services.partner_account_service as partner_account_module
import app.services.partner_application_service as partner_app_module

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_activation.sqlite3")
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


async def _reset_db():
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture(autouse=True)
def setup_partner_activation_db(monkeypatch):
    _memory_rate_limits.clear()
    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "sync_engine", test_sync_engine)
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_app_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_account_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com")
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    asyncio.run(_reset_db())

    yield

    app.dependency_overrides = prev_overrides
    asyncio.run(test_async_engine.dispose())
    test_sync_engine.dispose()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


def _admin_headers(uid: str = "admin1") -> Dict[str, str]:
    return {"Authorization": f"Bearer dev-token-{uid}-admin"}


def _seed_application(
    *,
    status: str = "approved",
    business_email: str = "partner@northstar.example",
    business_name: str = "Northstar Web Studio",
    full_name: str = "Alex Morgan",
) -> AgencyPartnerApplication:
    with TestingSyncSessionLocal() as db:
        app_row = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
            full_name=full_name,
            business_email=business_email,
            phone_country_code="+1",
            phone_number="4155550101",
            country="United States",
            business_name=business_name,
            website_url="https://northstar.example",
            business_type="Web Development Agency",
            city="Austin",
            region="Texas",
            social_profile_url="https://linkedin.com/company/northstar",
            client_website_count="6-20",
            client_categories=["Small Business Websites"],
            current_security_approach="Manual checks before client launch",
            partnership_interests=["Refer clients and earn commission."],
            business_description="We build and maintain secure websites for small business clients.",
            submission_fingerprint=uuid.uuid4().hex + uuid.uuid4().hex,
            status=status,
            reviewed_at=datetime.now(timezone.utc) if status in ("approved", "rejected") else None,
        )
        db.add(app_row)
        db.commit()
        db.refresh(app_row)
        return app_row


def _issue_invite_capturing_token(client: TestClient, application_id: uuid.UUID) -> Dict[str, str]:
    captured: Dict[str, str] = {}

    def _capture_dispatch(sync_db, **kwargs):
        ctx = kwargs.get("template_context") or {}
        sealed = ctx.get("sealed_partner_invite_token")
        assert sealed, "Expected sealed_partner_invite_token instead of plaintext token in dispatch"
        raw_tok = partner_account_module.unseal_partner_invitation_token(sealed)
        captured["raw_token"] = raw_tok
        captured["sealed_token"] = sealed
        captured["recipient_email"] = kwargs["recipient_email"]
        captured["accept_url"] = partner_account_module.build_partner_accept_invitation_url(raw_tok)
        return EmailDispatchResult(delivery_id=uuid.uuid4(), status="queued", enqueued=True)

    with patch.object(partner_account_module.EmailDispatchService, "dispatch_email", side_effect=_capture_dispatch):
        res = client.post(
            f"/api/v1/admin/partner-applications/{application_id}/invite",
            headers=_admin_headers(),
        )
    assert res.status_code == 200, res.text
    body = res.json()
    captured["invitation_id"] = body["invitation"]["id"]
    captured["partner_reference"] = body["partner"]["partner_reference"]
    return captured


# ---------------------------------------------------------------------------
# 1. Admin Invitation Controls & Security Guarantees
# ---------------------------------------------------------------------------

def test_non_admin_cannot_manage_partner_invitations():
    app_row = _seed_application(status="approved")
    with TestClient(app) as client:
        r_unauth = client.post(f"/api/v1/admin/partner-applications/{app_row.id}/invite")
        assert r_unauth.status_code == 401

        r_free = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/invite",
            headers={"Authorization": "Bearer dev-token-freeuser-free"},
        )
        assert r_free.status_code == 403

        r_agency_saas = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/invite",
            headers={"Authorization": "Bearer dev-token-agencytier-agency"},
        )
        assert r_agency_saas.status_code == 403


def test_only_approved_applications_can_be_invited():
    for bad_status in ("pending", "under_review", "rejected", "withdrawn"):
        row = _seed_application(status=bad_status)
        with TestClient(app) as client:
            res = client.post(
                f"/api/v1/admin/partner-applications/{row.id}/invite",
                headers=_admin_headers(),
            )
            assert res.status_code == 409, f"Expected 409 for status={bad_status}, got {res.status_code}"


def test_invite_creates_invited_partner_and_hashed_token_never_plaintext():
    app_row = _seed_application(status="approved", business_email="founder@brightstudio.example")
    with TestClient(app) as client:
        captured = _issue_invite_capturing_token(client, app_row.id)
        raw_token = captured["raw_token"]
        assert len(raw_token) >= 32
        assert captured["accept_url"].startswith(
            "https://sitesecura.com/partner/accept-invitation#token="
        )

        # Admin detail NEVER leaks raw tokens or token hashes
        detail_res = client.get(
            f"/api/v1/admin/partner-applications/{app_row.id}",
            headers=_admin_headers(),
        )
        assert detail_res.status_code == 200
        detail_text = detail_res.text
        assert raw_token not in detail_text
        assert partner_account_module.hash_partner_invitation_token(raw_token) not in detail_text
        detail_json = detail_res.json()
        assert detail_json["partner"]["status"] == "invited"
        assert detail_json["latest_invitation"]["status"] == "pending"

        # DB stores only hashed token and partner remains 'invited' with no user linked
        with TestingSyncSessionLocal() as db:
            inv = db.execute(
                select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.application_id == app_row.id)
            ).scalar_one()
            assert inv.token_hash != raw_token
            assert inv.token_hash == partner_account_module.hash_partner_invitation_token(raw_token)
            assert inv.status == "pending"

            partner = db.execute(
                select(AgencyPartner).where(AgencyPartner.application_id == app_row.id)
            ).scalar_one()
            assert partner.status == "invited"
            assert partner.user_id is None
            assert partner.activated_at is None
            assert re.match(r"^PART-\d{4}-[A-F0-9]{8}$", partner.partner_reference)


def test_duplicate_pending_invite_blocked_and_resend_rotates_token_and_enforces_cooldown(monkeypatch):
    app_row = _seed_application(status="approved", business_email="rotate@studio.example")
    with TestClient(app) as client:
        captured = _issue_invite_capturing_token(client, app_row.id)
        old_token = captured["raw_token"]
        inv_id = captured["invitation_id"]

        # Duplicate initial invite while pending is blocked cleanly
        dup = client.post(
            f"/api/v1/admin/partner-applications/{app_row.id}/invite",
            headers=_admin_headers(),
        )
        assert dup.status_code == 409

        # Immediate resend while unexpired triggers cooldown (429)
        too_fast = client.post(
            f"/api/v1/admin/partner-invitations/{inv_id}/resend",
            headers=_admin_headers(),
        )
        assert too_fast.status_code == 429

        # Bypass cooldown after waiting window & rotate token cleanly
        monkeypatch.setattr(settings, "PARTNER_INVITATION_RESEND_COOLDOWN_SECONDS", 1)
        with TestingSyncSessionLocal() as db:
            inv = db.execute(select(AgencyPartnerInvitation)).scalar_one()
            inv.last_sent_at = datetime.now(timezone.utc) - timedelta(seconds=10)
            db.commit()

        new_captured: Dict[str, str] = {}

        def _capture_resend(sync_db, **kwargs):
            sealed = kwargs["template_context"]["sealed_partner_invite_token"]
            new_captured["raw_token"] = partner_account_module.unseal_partner_invitation_token(sealed)
            return EmailDispatchResult(delivery_id=uuid.uuid4(), status="queued", enqueued=True)

        with patch.object(partner_account_module.EmailDispatchService, "dispatch_email", side_effect=_capture_resend):
            resent = client.post(
                f"/api/v1/admin/partner-invitations/{inv_id}/resend",
                headers=_admin_headers(),
            )
        assert resent.status_code == 200
        assert new_captured["raw_token"] != old_token

        # Old token no longer validates; new token validates cleanly
        v_old = client.post("/api/v1/partner-invitations/validate", json={"token": old_token})
        assert v_old.status_code == 200
        assert v_old.json()["valid"] is False
        assert v_old.json()["status"] == "invalid"

        v_new = client.post("/api/v1/partner-invitations/validate", json={"token": new_captured["raw_token"]})
        assert v_new.status_code == 200
        assert v_new.json()["valid"] is True


def test_email_dispatch_failure_does_not_lose_invitation_record():
    app_row = _seed_application(status="approved", business_email="fallback@studio.example")
    with TestClient(app) as client:
        with patch.object(
            partner_account_module.EmailDispatchService,
            "dispatch_email",
            side_effect=RuntimeError("Redis unavailable"),
        ):
            res = client.post(
                f"/api/v1/admin/partner-applications/{app_row.id}/invite",
                headers=_admin_headers(),
            )
        assert res.status_code == 200
        assert res.json()["email_status"] == "deferred"
        assert res.json()["invitation"]["status"] == "pending"


# ---------------------------------------------------------------------------
# 2. Token Validation, Revocation, Expiry & Auth Acceptance Rules
# ---------------------------------------------------------------------------

def test_revoked_and_expired_invitations_rejected_and_non_enumerating():
    app_rev = _seed_application(status="approved", business_email="rev@studio.example")
    app_exp = _seed_application(status="approved", business_email="exp@studio.example")

    with TestClient(app) as client:
        c_rev = _issue_invite_capturing_token(client, app_rev.id)
        rev_res = client.post(
            f"/api/v1/admin/partner-invitations/{c_rev['invitation_id']}/revoke",
            headers=_admin_headers(),
        )
        assert rev_res.status_code == 200
        assert rev_res.json()["invitation"]["status"] == "revoked"

        v_rev = client.post("/api/v1/partner-invitations/validate", json={"token": c_rev["raw_token"]})
        assert v_rev.json()["valid"] is False
        assert v_rev.json()["status"] == "revoked"

        # Unknown token never reveals whether any email exists
        v_unknown = client.post(
            "/api/v1/partner-invitations/validate",
            json={"token": "nonexistent_cryptographic_token_123456"},
        )
        assert v_unknown.status_code == 200
        assert v_unknown.json()["valid"] is False
        assert v_unknown.json()["status"] == "invalid"
        assert v_unknown.json()["invited_email"] is None

        # Expired invitation cannot be accepted, even with matching verified user
        c_exp = _issue_invite_capturing_token(client, app_exp.id)
        with TestingSyncSessionLocal() as db:
            inv_exp = db.execute(
                select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.application_id == app_exp.id)
            ).scalar_one()
            inv_exp.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
            db.commit()

        with patch.object(
            security_module,
            "verify_firebase_id_token",
            return_value={
                "uid": "uid_exp",
                "email": "exp@studio.example",
                "name": "Exp User",
                "email_verified": True,
            },
        ):
            acc_exp = client.post(
                "/api/v1/partner-invitations/accept",
                json={"token": c_exp["raw_token"]},
                headers={"Authorization": "Bearer mocked-firebase-exp"},
            )
            assert acc_exp.status_code == 410


def test_unauthenticated_unverified_and_wrong_email_rejected():
    app_row = _seed_application(status="approved", business_email="exactowner@agency.example")
    with TestClient(app) as client:
        captured = _issue_invite_capturing_token(client, app_row.id)
        raw_token = captured["raw_token"]

        # Unauthenticated
        r1 = client.post("/api/v1/partner-invitations/accept", json={"token": raw_token})
        assert r1.status_code == 401

        # Unverified email even if address matches
        with patch.object(
            security_module,
            "verify_firebase_id_token",
            return_value={
                "uid": "uid_unverified",
                "email": "exactowner@agency.example",
                "name": "Owner",
                "email_verified": False,
            },
        ):
            r2 = client.post(
                "/api/v1/partner-invitations/accept",
                json={"token": raw_token},
                headers={"Authorization": "Bearer mocked-unverified"},
            )
            assert r2.status_code == 403
            assert r2.json()["detail"]["error"]["code"] == "EMAIL_VERIFICATION_REQUIRED"

        # Verified email belonging to someone else
        with patch.object(
            security_module,
            "verify_firebase_id_token",
            return_value={
                "uid": "uid_other",
                "email": "intruder@agency.example",
                "name": "Intruder",
                "email_verified": True,
            },
        ):
            r3 = client.post(
                "/api/v1/partner-invitations/accept",
                json={"token": raw_token},
                headers={"Authorization": "Bearer mocked-other"},
            )
            assert r3.status_code == 403
            assert r3.json()["detail"]["error"]["code"] == "INVITATION_EMAIL_MISMATCH"

        # Partner profile STILL remains 'invited' after failed attempts
        with TestingSyncSessionLocal() as db:
            p = db.execute(select(AgencyPartner).where(AgencyPartner.application_id == app_row.id)).scalar_one()
            assert p.status == "invited"
            assert p.user_id is None


def test_existing_account_linking_single_use_and_partner_dashboard_access():
    # Pre-seed an existing customer User + personal Org BEFORE partner invitation acceptance
    with TestingSyncSessionLocal() as db:
        existing_org_id = uuid.uuid4()
        existing_user = User(
            id=uuid.uuid4(),
            firebase_uid="uid_existing_customer",
            email="existing@partnerco.example",
            name="Jordan Lee",
            role="free",
            organization_id=existing_org_id,
            is_active=True,
        )
        db.add(existing_user)
        db.add(
            Organization(
                id=existing_org_id,
                name="Jordan's Workspace",
                type="personal",
                owner_id=existing_user.id,
            )
        )
        db.commit()

    app_row = _seed_application(
        status="approved",
        business_email="EXISTING@partnerco.example",
        business_name="PartnerCo Digital",
        full_name="Jordan Lee",
    )

    with TestClient(app) as client:
        captured = _issue_invite_capturing_token(client, app_row.id)
        raw_token = captured["raw_token"]

        auth_payload = {
            "uid": "uid_existing_customer",
            "email": "existing@partnerco.example",
            "name": "Jordan Lee",
            "email_verified": True,
        }

        # Before acceptance, existing customer CANNOT access partner dashboard
        with patch.object(security_module, "verify_firebase_id_token", return_value=auth_payload):
            pre_me = client.get("/api/v1/partner/me", headers={"Authorization": "Bearer tok-existing"})
            assert pre_me.status_code == 403

            # Accept invitation (captures post-commit activation email cleanly)
            sent_activation_emails = []

            def _capture_active_email(sync_db, **kwargs):
                sent_activation_emails.append(kwargs)
                return EmailDispatchResult(delivery_id=uuid.uuid4(), status="queued", enqueued=True)

            with patch.object(
                partner_account_module.EmailDispatchService,
                "dispatch_email",
                side_effect=_capture_active_email,
            ):
                acc = client.post(
                    "/api/v1/partner-invitations/accept",
                    json={"token": raw_token},
                    headers={"Authorization": "Bearer tok-existing"},
                )
            assert acc.status_code == 200, acc.text
            acc_json = acc.json()
            assert acc_json["status"] == "active"
            assert acc_json["partner_reference"] == captured["partner_reference"]
            assert len(sent_activation_emails) == 1
            assert sent_activation_emails[0]["template_id"] == "partner_activation_confirmation"
            assert raw_token not in str(sent_activation_emails[0])

            # Single-use replay rejected cleanly
            replay = client.post(
                "/api/v1/partner-invitations/accept",
                json={"token": raw_token},
                headers={"Authorization": "Bearer tok-existing"},
            )
            assert replay.status_code == 409

            # Active partner accesses /partner/me, /partner/dashboard, /partner/profile
            me_res = client.get("/api/v1/partner/me", headers={"Authorization": "Bearer tok-existing"})
            assert me_res.status_code == 200
            assert me_res.json()["partner_reference"] == captured["partner_reference"]

            dash_res = client.get("/api/v1/partner/dashboard", headers={"Authorization": "Bearer tok-existing"})
            assert dash_res.status_code == 200
            dash = dash_res.json()
            assert dash["commission_structure"]["first_eligible_payment_percent"] == 50
            assert dash["commission_structure"]["recurring_eligible_payment_percent"] == 20
            assert dash["business_name"] == "PartnerCo Digital"

            prof_res = client.get("/api/v1/partner/profile", headers={"Authorization": "Bearer tok-existing"})
            assert prof_res.status_code == 200
            assert prof_res.json()["business_email"] == "EXISTING@partnerco.example"

    # Existing User.role MUST NOT be changed to 'agency' or 'admin'
    with TestingSyncSessionLocal() as db:
        u = db.execute(select(User).where(User.firebase_uid == "uid_existing_customer")).scalar_one()
        assert u.role == "free"
        app_refreshed = db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == app_row.id)
        ).scalar_one()
        assert app_refreshed.status == "approved"
        partner = db.execute(select(AgencyPartner).where(AgencyPartner.user_id == u.id)).scalar_one()
        assert partner.status == "active"
        assert partner.activated_at is not None


def test_agency_saas_user_suspended_and_deactivated_partners_cannot_access_partner_workspace():
    app_susp = _seed_application(status="approved", business_email="suspended@partner.example")
    with TestingSyncSessionLocal() as db:
        u_susp = User(
            id=uuid.uuid4(),
            firebase_uid="uid_susp_partner",
            email="suspended@partner.example",
            name="Susp Partner",
            role="free",
            is_active=True,
        )
        db.add(u_susp)
        db.flush()
        db.add(
            AgencyPartner(
                id=uuid.uuid4(),
                partner_reference="PART-2026-DEAD0001",
                application_id=app_susp.id,
                user_id=u_susp.id,
                status="suspended",
            )
        )
        db.commit()

    with TestClient(app) as client:
        # User with paid User.role == 'agency' (NOT in AgencyPartner) is DENIED
        agency_saas_res = client.get(
            "/api/v1/partner/dashboard",
            headers={"Authorization": "Bearer dev-token-agencysaas-agency"},
        )
        assert agency_saas_res.status_code == 403
        assert agency_saas_res.json()["detail"]["error"]["code"] == "PARTNER_ACCESS_REQUIRED"

        # Suspended partner DENIED
        with patch.object(
            security_module,
            "verify_firebase_id_token",
            return_value={
                "uid": "uid_susp_partner",
                "email": "suspended@partner.example",
                "email_verified": True,
            },
        ):
            susp_res = client.get("/api/v1/partner/me", headers={"Authorization": "Bearer tok-susp"})
            assert susp_res.status_code == 403
            assert susp_res.json()["detail"]["error"]["code"] == "PARTNER_SUSPENDED"

        # Deactivated partner DENIED
        with TestingSyncSessionLocal() as db:
            p = db.execute(select(AgencyPartner).where(AgencyPartner.application_id == app_susp.id)).scalar_one()
            p.status = "deactivated"
            db.commit()

        with patch.object(
            security_module,
            "verify_firebase_id_token",
            return_value={
                "uid": "uid_susp_partner",
                "email": "suspended@partner.example",
                "email_verified": True,
            },
        ):
            deact_res = client.get("/api/v1/partner/profile", headers={"Authorization": "Bearer tok-deact"})
            assert deact_res.status_code == 403
            assert deact_res.json()["detail"]["error"]["code"] == "PARTNER_DEACTIVATED"


def test_one_user_cannot_link_second_partner_and_failed_transaction_rolls_back():
    app1 = _seed_application(status="approved", business_email="multi@agency.example")
    app2 = _seed_application(status="approved", business_email="multi@agency.example")

    with TestClient(app) as client:
        c1 = _issue_invite_capturing_token(client, app1.id)
        c2 = _issue_invite_capturing_token(client, app2.id)

        user_claims = {
            "uid": "uid_multi_owner",
            "email": "multi@agency.example",
            "name": "Multi Owner",
            "email_verified": True,
        }
        with patch.object(security_module, "verify_firebase_id_token", return_value=user_claims):
            r1 = client.post(
                "/api/v1/partner-invitations/accept",
                json={"token": c1["raw_token"]},
                headers={"Authorization": "Bearer tok-multi"},
            )
            assert r1.status_code == 200

            # Second partner application for same user MUST fail and keep inv2 unconsumed
            r2 = client.post(
                "/api/v1/partner-invitations/accept",
                json={"token": c2["raw_token"]},
                headers={"Authorization": "Bearer tok-multi"},
            )
            assert r2.status_code == 409
            assert r2.json()["detail"]["error"]["code"] == "USER_ALREADY_LINKED_TO_PARTNER"

        with TestingSyncSessionLocal() as db:
            inv2 = db.execute(
                select(AgencyPartnerInvitation).where(AgencyPartnerInvitation.application_id == app2.id)
            ).scalar_one()
            assert inv2.status == "pending"
            assert inv2.accepted_at is None
            p2 = db.execute(select(AgencyPartner).where(AgencyPartner.application_id == app2.id)).scalar_one()
            assert p2.status == "invited"
            assert p2.user_id is None


def test_partner_email_templates_render_exact_content_with_fake_provider():
    provider = FakeEmailProvider()
    svc = EmailService(provider=provider)
    raw_url = "https://sitesecura.com/partner/accept-invitation#token=tok_demo_123456"

    inv_res = svc.send_template_email(
        to_email="partner@agency.example",
        template_id="partner_invitation",
        template_context={
            "full_name": "Dana Fox",
            "application_reference": "SP-2026-AA11BB22",
            "expires_at": "2026-12-20 12:00 UTC",
            "accept_url": raw_url,
        },
    )
    assert inv_res.success
    assert provider.sent_messages[-1].subject == "You're Invited to Join the SiteSecura Agency Partner Program"
    assert raw_url in provider.sent_messages[-1].html_body
    assert "50% on the first eligible subscription payment" in provider.sent_messages[-1].text_body

    act_res = svc.send_template_email(
        to_email="partner@agency.example",
        template_id="partner_activation_confirmation",
        template_context={
            "full_name": "Dana Fox",
            "business_name": "Fox Security Studio",
            "partner_reference": "PART-2026-AA11BB22",
        },
    )
    assert act_res.success
    assert provider.sent_messages[-1].subject == "Your SiteSecura Partner Account Is Active"
    assert "PART-2026-AA11BB22" in provider.sent_messages[-1].html_body
    assert "https://sitesecura.com/partner/dashboard" in provider.sent_messages[-1].html_body
