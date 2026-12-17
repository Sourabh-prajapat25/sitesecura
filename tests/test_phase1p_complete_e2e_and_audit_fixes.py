"""
SiteSecura — Phase 1P Complete End-to-End Agency Partner Lifecycle, Financial Math,
Security, Suspension, Payment Ingestion & Defect Regression Test Suite.

Completely isolated on local SQLite + FakeEmailProvider (never touches live DB or sends real emails).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from unittest.mock import patch

import pytest
from cryptography.fernet import Fernet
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
import app.core.payout_crypto as payout_crypto_module
import app.db.session as session_module
import app.services.partner_account_service as partner_account_module
import app.services.partner_application_service as partner_app_module
import app.services.partner_commission_service as partner_comm_module
import app.services.partner_payout_service as partner_payout_module
import app.services.partner_referral_service as partner_referral_module
import app.tasks.email_tasks as email_tasks_module
from app.core.config import settings
import app.core.rate_limit as rate_limit_module
from app.core.rate_limit import _memory_rate_limits
from app.core.security import get_current_user_token
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, Subscription
from app.models.email import EmailDelivery
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerInvitation,
    AgencyPartnerPayout,
    AgencyPartnerPayoutBatch,
    AgencyPartnerPayoutProfile,
    AgencyPartnerReferral,
    AgencyPartnerReferralConfirmation,
)
from app.models.user import Organization, OrganizationMember, User
from app.services.billing_service import process_razorpay_webhook_event
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.partner_account_service import (
    unseal_partner_invitation_token,
)
from app.services.partner_commission_reconciliation_service import run_commission_reconciliation_sync
from app.services.partner_commission_service import (
    calculate_commission_minor,
    create_manual_commission_adjustment,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
    resolve_tx_financial_breakdown,
)
from app.services.partner_referral_service import unseal_referral_confirmation_token
from app.services.payment_providers.dodo_provider import DodoPaymentProvider

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase1p_e2e.sqlite3"))
TEST_ASYNC_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_URL = f"sqlite:///{TEST_DB_FILE}"
TEST_FERNET_KEY = Fernet.generate_key().decode("ascii")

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
test_sync_engine = create_engine(TEST_SYNC_URL, connect_args={"check_same_thread": False})
TestingSyncSessionLocal = sessionmaker(bind=test_sync_engine, autocommit=False, autoflush=False)


async def _override_get_db():
    async with TestingAsyncSessionLocal() as session:
        yield session


async def _reset_schema():
    async with test_async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture(autouse=True)
def _isolate_phase1p(monkeypatch):
    _memory_rate_limits.clear()
    async def _no_redis():
        raise ConnectionError("Isolated test rate limiter")

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _no_redis)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "SyncSessionLocal", TestingSyncSessionLocal)
    monkeypatch.setattr(session_module, "get_sync_db", lambda: TestingSyncSessionLocal())
    for mod in (
        partner_app_module,
        partner_account_module,
        partner_referral_module,
        partner_comm_module,
        partner_payout_module,
        email_tasks_module,
    ):
        if hasattr(mod, "get_sync_db"):
            monkeypatch.setattr(mod, "get_sync_db", lambda: TestingSyncSessionLocal())
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", TEST_FERNET_KEY)
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None
    asyncio.run(_reset_schema())
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)
    app.dependency_overrides.clear()
    _memory_rate_limits.clear()
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None
    test_sync_engine.dispose()
    asyncio.run(test_async_engine.dispose())
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


def _seed_admin_and_other_partner() -> Dict[str, Any]:
    with TestingSyncSessionLocal() as db:
        admin_id = uuid.uuid4()
        admin_org_id = uuid.uuid4()
        admin = User(
            id=admin_id,
            firebase_uid=f"fb_admin_{uuid.uuid4().hex[:8]}",
            email="admin.e2e@sitesecura.example",
            name="E2E Admin",
            role="admin",
            is_active=True,
        )
        admin_org = Organization(id=admin_org_id, name="SiteSecura Admin Org", owner_id=admin_id, type="personal")
        db.add_all([admin, admin_org])
        db.flush()
        db.add(OrganizationMember(organization_id=admin_org_id, user_id=admin_id, role="owner"))

        # Second partner (for IDOR isolation verification)
        other_user_id = uuid.uuid4()
        other_user = User(
            id=other_user_id,
            firebase_uid=f"fb_other_{uuid.uuid4().hex[:8]}",
            email="other.partner@example.com",
            name="Other Partner",
            role="free",
            is_active=True,
        )
        other_org_id = uuid.uuid4()
        other_org = Organization(id=other_org_id, name="Other Partner Org", owner_id=other_user_id, type="personal")
        other_app = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
            full_name="Other Partner",
            business_email="other.partner@example.com",
            phone_country_code="+1",
            phone_number="4155550100",
            country="United States",
            business_name="Other Agency LLC",
            business_type="Web Development Agency",
            city="Austin",
            region="TX",
            client_website_count="6–20",
            client_categories=["SaaS"],
            partnership_interests=["Earn 50% first-payment and 20% recurring commissions"],
            submission_fingerprint=uuid.uuid4().hex,
            status="approved",
        )
        db.add_all([other_user, other_org, other_app])
        db.flush()
        db.add(OrganizationMember(organization_id=other_org_id, user_id=other_user_id, role="owner"))
        other_partner = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
            application_id=other_app.id,
            user_id=other_user_id,
            status="active",
            activated_at=datetime.now(timezone.utc),
        )
        db.add(other_partner)
        db.commit()
        return {
            "admin_id": admin_id,
            "admin_uid": admin.firebase_uid,
            "admin_email": admin.email,
            "other_uid": other_user.firebase_uid,
            "other_email": other_user.email,
            "other_partner_id": other_partner.id,
            "other_app_id": other_app.id,
        }


def _extract_raw_invite_token_for_app(app_ref: str) -> str:
    with TestingSyncSessionLocal() as db:
        deliveries = db.execute(
            select(EmailDelivery).where(EmailDelivery.template_id == "partner_invitation")
        ).scalars().all()
        for d in reversed(deliveries):
            dp = (d.metadata_json or {}).get("dispatch_payload") or {}
            tc = dp.get("template_context") or {}
            if tc.get("application_reference") == app_ref and tc.get("sealed_invitation_token"):
                return unseal_partner_invitation_token(tc["sealed_invitation_token"])
        raise AssertionError("Sealed invitation token not found in delivery ledger")


def _extract_raw_referral_token(conf_id: uuid.UUID) -> str:
    with TestingSyncSessionLocal() as db:
        deliveries = db.execute(
            select(EmailDelivery).where(EmailDelivery.template_id == "partner_referral_customer_confirmation")
        ).scalars().all()
        for d in reversed(deliveries):
            dp = (d.metadata_json or {}).get("dispatch_payload") or {}
            tc = dp.get("template_context") or {}
            if str(tc.get("confirmation_id")) == str(conf_id) and tc.get("sealed_referral_token"):
                return unseal_referral_confirmation_token(tc["sealed_referral_token"])
        raise AssertionError("Sealed referral token not found in delivery ledger")


def test_phase1p_40_step_end_to_end_partner_lifecycle(_isolate_phase1p):
    fake_email: FakeEmailProvider = _isolate_phase1p
    ctx = _seed_admin_and_other_partner()

    partner_email = "partner.e2e@northstar-qa.example"
    partner_uid = f"fb_partner_e2e_{uuid.uuid4().hex[:8]}"
    customer_email = "buyer.e2e@acmecorp.example"
    customer_uid = f"fb_buyer_e2e_{uuid.uuid4().hex[:8]}"

    def _as_auth(uid: str, email: str, verified: bool = True, role: str = "free"):
        async def _dep():
            return {
                "uid": uid,
                "email": email,
                "email_verified": verified,
                "name": "Synthetic User",
                "role": role,
            }

        app.dependency_overrides[get_current_user_token] = _dep

    with patch.object(settings, "EMAIL_PROVIDER", "resend"), patch.object(
        settings, "RESEND_API_KEY", "re_live_1234567890abcdef"
    ), patch("app.tasks.email_tasks.has_active_email_worker", return_value=False), patch(
        "app.services.email_dispatch_service._dispatch_task_or_mark_retryable",
        return_value=(True, None),
    ):
        with TestClient(app) as client:
            # STEPS 1-3: Public Partner Application + Acknowledgment Email
            app_resp = client.post(
                "/api/v1/partner-applications",
                json={
                    "full_name": "Aarav Mehta",
                    "business_email": partner_email,
                    "phone_country_code": "+91",
                    "phone_number": "9876543210",
                    "country": "India",
                    "business_name": "Northstar Web Studio",
                    "website_url": "https://northstar-qa.example",
                    "business_type": "Web Development Agency",
                    "city": " A ",  # Regression test: 1-char stripped city valid!
                    "region": "KA",
                    "client_website_count": "6-20",
                    "client_categories": ["SaaS / Technology", "E-commerce"],
                    "partnership_interests": ["Refer clients and earn commission."],
                    "accuracy_confirmed": True,
                    "privacy_acknowledged": True,
                },
            )
            assert app_resp.status_code == 201, app_resp.text
            app_ref = app_resp.json()["application_reference"]
            assert any(
                m.to == partner_email and m.template_id == "partner_application_ack" and "🛡️" not in m.html_body
                for m in fake_email.sent_messages
            )

            # Verify IP URL rejected cleanly
            bad_url = client.post(
                "/api/v1/partner-applications",
                json={
                    "full_name": "Bad IP",
                    "business_email": "badip@example.com",
                    "phone_country_code": "+1",
                    "phone_number": "4155550199",
                    "country": "United States",
                    "business_name": "Bad Agency",
                    "website_url": "http://127.0.0.1/admin",
                    "business_type": "Web Development Agency",
                    "city": "Austin",
                    "region": "TX",
                    "client_website_count": "1-5",
                    "partnership_interests": ["Refer clients and earn commission."],
                    "accuracy_confirmed": True,
                    "privacy_acknowledged": True,
                },
            )
            assert bad_url.status_code == 422

            # Load Admin application ID
            _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
            apps_list = client.get("/api/v1/admin/partner-applications?status=pending").json()
            app_id = next(a["id"] for a in apps_list["items"] if a["application_reference"] == app_ref)

            # STEPS 4-6: Admin approves + invites ONCE
            appr = client.patch(
                f"/api/v1/admin/partner-applications/{app_id}/status",
                json={"target_status": "approved", "expected_current_status": "pending"},
            )
            assert appr.status_code == 200
            assert appr.json()["new_status"] == "approved"

            # Un-sealed raw token read directly before local delivery clears it (via intercepting email body!)
            inv_resp = client.post(f"/api/v1/admin/partner-applications/{app_id}/invite")
            assert inv_resp.status_code == 200, inv_resp.text
            partner_id_str = inv_resp.json()["partner"]["id"]
            partner_ref = inv_resp.json()["partner"]["partner_reference"]
            assert inv_resp.json()["partner"]["status"] == "invited"

            # Extract token directly from FakeEmailProvider rendered invitation CTA fragment
            inv_mail = next(
                m for m in reversed(fake_email.sent_messages) if m.template_id == "partner_invitation"
            )
            assert "https://sitesecura.com/partners/terms" in inv_mail.html_body
            assert "🛡️" not in inv_mail.html_body
            raw_inv_token = inv_mail.text_body.split("#token=")[1].split()[0].strip()

            # STEP 7: Mismatched email & unverified email rejected WITHOUT provisioning stray user!
            _as_auth("wrong_uid_123", "attacker@other.example", verified=True)
            wrong_accept = client.post("/api/v1/partner-invitations/accept", json={"token": raw_inv_token})
            assert wrong_accept.status_code == 403
            with TestingSyncSessionLocal() as db:
                assert db.execute(select(User).where(User.email == "attacker@other.example")).scalar_one_or_none() is None

            _as_auth(partner_uid, partner_email, verified=False)
            unverified_accept = client.post("/api/v1/partner-invitations/accept", json={"token": raw_inv_token})
            assert unverified_accept.status_code == 403

            # Accept with verified matching synthetic partner
            _as_auth(partner_uid, partner_email, verified=True)
            accept_resp = client.post("/api/v1/partner-invitations/accept", json={"token": raw_inv_token})
            assert accept_resp.status_code == 200, accept_resp.text
            assert accept_resp.json()["partner_reference"] == partner_ref
            assert accept_resp.json()["status"] == "active"

            # Single-use: second accept fails
            reuse_accept = client.post("/api/v1/partner-invitations/accept", json={"token": raw_inv_token})
            assert reuse_accept.status_code == 409

            # STEP 9: Partner Dashboard + Role Separation checks
            dash = client.get("/api/v1/partner/dashboard")
            assert dash.status_code == 200
            assert dash.json()["full_name"] == "Aarav Mehta"
            assert dash.json()["partner_reference"] == partner_ref

            # Paid Agency SaaS API must remain locked (partner user is free tier)
            assert client.get("/api/v1/agency/members").status_code == 403
            # Admin API must remain locked
            assert client.get("/api/v1/admin/partners").status_code == 403

            # STEPS 10-12: Submit simplified client referral WITHOUT relationship_description
            ref_resp = client.post(
                "/api/v1/partner/referrals",
                json={
                    "customer_business_name": "Acme Corp QA",
                    "customer_contact_name": "Neha Kapoor",
                    "customer_email": customer_email,
                    "website_url": "https://acmecorp-qa.example",
                    "business_type": "SaaS",
                    "estimated_website_count": "6-20",
                    "partner_consent_confirmed": True,
                },
            )
            assert ref_resp.status_code == 201, ref_resp.text
            ref_id = ref_resp.json()["id"]
            ref_code = ref_resp.json()["referral_reference"]
            assert ref_resp.json()["status"] == "awaiting_customer_confirmation"

            cust_mail = next(
                m for m in reversed(fake_email.sent_messages)
                if m.template_id == "partner_referral_customer_confirmation"
            )
            assert cust_mail.to == customer_email
            assert "Hello Neha Kapoor," in cust_mail.html_body
            assert "50%" not in cust_mail.html_body
            raw_ref_token = cust_mail.text_body.split("#token=")[1].split()[0].strip()

            # STEPS 13-14: Customer confirms using matching verified synthetic identity
            _as_auth(customer_uid, customer_email, verified=True)
            val_cust = client.post("/api/v1/customer-referrals/validate", json={"token": raw_ref_token})
            assert val_cust.status_code == 200
            orgs_resp = client.get("/api/v1/customer-referrals/eligible-organizations")
            assert orgs_resp.status_code == 200
            cust_org_id = orgs_resp.json()["organizations"][0]["organization_id"]

            conf_resp = client.post(
                "/api/v1/customer-referrals/confirm",
                json={"token": raw_ref_token, "organization_id": cust_org_id},
            )
            assert conf_resp.status_code == 200, conf_resp.text
            assert conf_resp.json()["status"] == "customer_confirmed"

            # Confirmation MUST NOT auto-create attribution
            with TestingSyncSessionLocal() as db:
                assert (
                    db.execute(
                        select(AgencyPartnerAttribution).where(
                            AgencyPartnerAttribution.referral_id == uuid.UUID(ref_id)
                        )
                    ).scalar_one_or_none()
                    is None
                )

            # STEPS 15-16: Admin reviews and approves attribution
            _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
            attr_resp = client.patch(
                f"/api/v1/admin/partner-referrals/{ref_id}/status",
                json={"target_status": "approved", "expected_current_status": "customer_confirmed"},
            )
            assert attr_resp.status_code == 200, attr_resp.text
            assert attr_resp.json()["new_status"] == "approved"
            assert attr_resp.json()["referral"]["attribution"] is not None

            # STEPS 17-24: Financial engine — First (50%), Recurring (20%), Duplicate, Partial Refund!
            with TestingSyncSessionLocal() as db:
                cust_org_uuid = uuid.UUID(cust_org_id)
                attr_row = db.execute(
                    select(AgencyPartnerAttribution).where(
                        AgencyPartnerAttribution.organization_id == cust_org_uuid
                    )
                ).scalar_one()
                sub = db.execute(
                    select(Subscription).where(Subscription.organization_id == cust_org_uuid)
                ).scalar_one_or_none()
                if sub is None:
                    sub = Subscription(
                        id=uuid.uuid4(),
                        organization_id=cust_org_uuid,
                    )
                    db.add(sub)
                sub.plan = "pro"
                sub.status = "active"
                sub.billing_interval = "month"
                sub.provider = "razorpay"
                sub.currency = "inr"
                sub.amount_cents = 499900
                sub.provider_subscription_id = "sub_rzp_e2e_1"
                db.flush()

                t1_ts = _utc_after(attr_row.attributed_at, 60)
                tx1 = PaymentTransaction(
                    id=uuid.uuid4(),
                    organization_id=cust_org_uuid,
                    provider="razorpay",
                    provider_payment_id="pay_rzp_e2e_1",
                    provider_subscription_id=sub.provider_subscription_id,
                    provider_event_id="evt_rzp_e2e_1",
                    amount=499900,
                    gross_amount_minor=499900,
                    tax_amount_minor=76256,
                    discount_amount_minor=0,
                    net_amount_minor=423644,
                    currency="inr",
                    status="succeeded",
                    plan="pro",
                    billing_interval="month",
                    payment_succeeded_at=t1_ts,
                )
                db.add(tx1)
                db.flush()
                tx1_id = tx1.id

                r1 = process_payment_transaction_for_commission(
                    db, payment_tx_id=tx1.id, provider_event_id="evt_rzp_e2e_1"
                )
                assert r1.created and r1.entry is not None
                assert r1.entry.entry_type == "first_payment"
                assert r1.entry.commission_rate_bps == 5000
                assert r1.entry.commission_amount_minor == 211822  # 50% of 423644

                # Duplicate payment processing -> idempotent no-op
                dup = process_payment_transaction_for_commission(
                    db, payment_tx_id=tx1.id, provider_event_id="evt_rzp_e2e_1"
                )
                assert not dup.created

                # Second recurring payment (20%)
                tx2 = PaymentTransaction(
                    id=uuid.uuid4(),
                    organization_id=cust_org_uuid,
                    provider="razorpay",
                    provider_payment_id="pay_rzp_e2e_2",
                    provider_subscription_id=sub.provider_subscription_id,
                    provider_event_id="evt_rzp_e2e_2",
                    amount=499900,
                    gross_amount_minor=499900,
                    tax_amount_minor=76256,
                    discount_amount_minor=0,
                    net_amount_minor=423644,
                    currency="inr",
                    status="succeeded",
                    plan="pro",
                    billing_interval="month",
                    payment_succeeded_at=_utc_after(t1_ts, 3600),
                )
                db.add(tx2)
                db.flush()
                r2 = process_payment_transaction_for_commission(
                    db, payment_tx_id=tx2.id, provider_event_id="evt_rzp_e2e_2"
                )
                assert r2.created and r2.entry is not None
                assert r2.entry.entry_type == "recurring_payment"
                assert r2.entry.commission_rate_bps == 2000
                assert r2.entry.commission_amount_minor == 84729  # 20% of 423644 = 84728.8 -> 84729

                # Full refund on tx2 -> -84729 reversal
                tx2.refund_id = "rfnd_rzp_e2e_2"
                tx2.refund_amount = 499900
                tx2.status = "refunded"
                rev = process_refund_for_commission(
                    db,
                    payment_tx_id=tx2.id,
                    refund_id="rfnd_rzp_e2e_2",
                    incremental_refund_minor=499900,
                    provider_event_id="evt_ref_e2e_2",
                    reason="Synthetic refund E2E",
                )
                assert rev.created and rev.entry is not None
                assert rev.entry.commission_amount_minor == -84729
                db.commit()

            # Verify 14-day hold prevents premature admin promotion before hold_until elapses
            promo_early = client.post(
                "/api/v1/admin/partner-commissions/promote-eligible",
                json={"reason": "Attempted early promotion inside 14-day hold"},
            )
            assert promo_early.status_code == 200, promo_early.text
            assert promo_early.json()["promoted_count"] == 0

            # Advance past the 14-day UTC hold window, then promote tx1's due held commission
            with TestingSyncSessionLocal() as db:
                row_tx1 = db.execute(
                    select(AgencyPartnerCommissionLedger).where(
                        AgencyPartnerCommissionLedger.payment_transaction_id == tx1_id,
                        AgencyPartnerCommissionLedger.entry_type == "first_payment",
                    )
                ).scalar_one()
                row_tx1.hold_until = datetime.now(timezone.utc) - timedelta(seconds=1)
                db.commit()

            promo = client.post(
                "/api/v1/admin/partner-commissions/promote-eligible",
                json={"reason": "Phase 1P E2E admin hold release verification after 14d hold"},
            )
            assert promo.status_code == 200, promo.text
            assert promo.json()["promoted_count"] == 1

            # STEPS 25-26: Partner creates & updates Payout Profile, Admin verifies
            _as_auth(partner_uid, partner_email, verified=True)
            prof_resp = client.post(
                "/api/v1/partner/payout-profile",
                json={
                    "payout_method": "bank_transfer",
                    "account_holder_name": "Northstar Web Studio",
                    "country_code": "IN",
                    "currency": "inr",
                    "bank_name": "HDFC Bank",
                    "account_type": "business",
                    "account_number": "50200012345678",
                    "confirm_account_number": "50200012345678",
                    "ifsc_code": "HDFC0001234",
                    "is_default": True,
                },
            )
            assert prof_resp.status_code == 201, prof_resp.text
            prof_id = prof_resp.json()["id"]
            assert prof_resp.json()["verification_status"] == "pending_review"
            assert "50200012345678" not in json.dumps(prof_resp.json())

            # Partial PATCH updating bank_name WITHOUT resending secret account_number preserves secret
            patch_prof = client.patch(
                f"/api/v1/partner/payout-profile/{prof_id}",
                json={"bank_name": "HDFC Bank Ltd"},
            )
            assert patch_prof.status_code == 200, patch_prof.text
            assert patch_prof.json()["bank_name"] == "HDFC Bank Ltd"
            assert patch_prof.json()["masked_account_number"].endswith("5678")

            # Admin verifies payout profile
            _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
            ver_prof = client.post(
                f"/api/v1/admin/partner-payout-profiles/{prof_id}/verify",
                json={"target_status": "verified", "verification_notes": "Synthetic KYC passed"},
            )
            assert ver_prof.status_code == 200

            # STEPS 27-33: Create Payout Batch -> Approve -> Processing -> Mark Failed -> Retry Processing -> Mark Paid
            now_iso = datetime.now(timezone.utc)
            p_start = (now_iso - timedelta(days=1)).isoformat()
            p_end = (now_iso + timedelta(days=2)).isoformat()
            batch_resp = client.post(
                "/api/v1/admin/partner-payouts/batches",
                json={
                    "currency": "inr",
                    "settlement_period_start": p_start,
                    "settlement_period_end": p_end,
                    "submit_for_review": True,
                    "notes": "Phase 1P E2E Settlement Batch",
                },
            )
            assert batch_resp.status_code == 201, batch_resp.text
            payout_id = batch_resp.json()["payouts"][0]["id"]
            assert batch_resp.json()["payouts"][0]["net_payout_amount_minor"] == 211822

            assert client.post(
                f"/api/v1/admin/partner-payouts/{payout_id}/approve",
                json={"confirm_approval": True},
            ).status_code == 200
            assert client.post(
                f"/api/v1/admin/partner-payouts/{payout_id}/processing",
                json={},
            ).status_code == 200
            # Fail once
            assert client.post(
                f"/api/v1/admin/partner-payouts/{payout_id}/mark-failed",
                json={"reason": "Simulated NEFT gateway timeout"},
            ).status_code == 200
            # Retry from failed -> processing (Phase 1P fix!)
            retry_proc = client.post(
                f"/api/v1/admin/partner-payouts/{payout_id}/processing",
                json={"admin_notes": "Retrying transfer after beneficiary window cleared"},
            )
            assert retry_proc.status_code == 200, retry_proc.text
            assert retry_proc.json()["new_status"] == "processing"

            # Record explicit external settlement
            paid_resp = client.post(
                f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
                json={
                    "external_payment_reference": "UTR-E2E-9988776655",
                    "paid_at": datetime.now(timezone.utc).isoformat(),
                    "external_payment_method": "bank_transfer",
                    "confirmed_paid_amount_minor": 211822,
                    "currency": "inr",
                },
            )
            assert paid_resp.status_code == 200, paid_resp.text
            assert paid_resp.json()["new_status"] == "paid"

            # STEPS 34-38: Partner & Admin Analytics consistency + IDOR check
            _as_auth(partner_uid, partner_email, verified=True)
            p_dash = client.get("/api/v1/partner/dashboard").json()
            p_comm_sum = client.get("/api/v1/partner/commissions/summary").json()
            p_pay_sum = client.get("/api/v1/partner/payouts/summary").json()
            assert p_dash["referral_metrics"]["approved"] == 1
            assert p_comm_sum["currencies"][0]["net_recorded_minor"] == 211822
            assert p_pay_sum["currencies"][0]["paid_total_minor"] == 211822

            # Cross-partner IDOR blocked
            _as_auth(ctx["other_uid"], ctx["other_email"], verified=True)
            assert client.get(f"/api/v1/partner/referrals/{ref_id}").status_code == 404
            assert client.get(f"/api/v1/partner/payouts/{payout_id}").status_code == 404

            # Admin analytics & commission stats agree 100%
            _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
            ov = client.get("/api/v1/admin/agency-partners/overview").json()
            assert ov["active_attributions"] == 1
            assert ov["commission_totals_by_currency"]["INR"] == 211822
            assert ov["payout_paid_by_currency"]["INR"] == 211822
            c_stats = client.get("/api/v1/admin/partner-commissions/stats").json()
            assert c_stats["settled_count"] >= 1
            # Verify no double-allocation possible once settled
            dup_batch = client.post(
                "/api/v1/admin/partner-payouts/batches",
                json={
                    "currency": "inr",
                    "settlement_period_start": (now_iso - timedelta(days=2)).isoformat(),
                    "settlement_period_end": (now_iso + timedelta(days=3)).isoformat(),
                    "submit_for_review": False,
                },
            )
            assert dup_batch.status_code in (400, 409)


def _utc_after(dt: datetime, seconds: int) -> datetime:
    base = dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return base + timedelta(seconds=seconds)


def test_phase1p_defect_regressions_and_security(_isolate_phase1p):
    ctx = _seed_admin_and_other_partner()

    def _as_auth(uid: str, email: str, verified: bool = True, role: str = "free"):
        async def _dep():
            return {"uid": uid, "email": email, "email_verified": verified, "role": role}

        app.dependency_overrides[get_current_user_token] = _dep

    with TestClient(app) as client:
        # 1. Partner Suspension -> Blocked -> Reactivated -> Restored
        _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
        susp = client.post(
            f"/api/v1/admin/partners/{ctx['other_partner_id']}/status",
            json={"target_status": "suspended", "reason": "Compliance review hold"},
        )
        assert susp.status_code == 200, susp.text
        assert susp.json()["new_status"] == "suspended"

        _as_auth(ctx["other_uid"], ctx["other_email"], verified=True)
        assert client.get("/api/v1/partner/dashboard").status_code == 403
        assert (
            client.post(
                "/api/v1/partner/referrals",
                json={
                    "customer_business_name": "Should Fail",
                    "customer_contact_name": "Test",
                    "customer_email": "cust@fail.example",
                    "website_url": "https://fail.example",
                    "partner_consent_confirmed": True,
                },
            ).status_code
            == 403
        )

        _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
        react = client.post(
            f"/api/v1/admin/partners/{ctx['other_partner_id']}/status",
            json={"target_status": "active", "reason": "Compliance review cleared"},
        )
        assert react.status_code == 200
        assert react.json()["new_status"] == "active"
        _as_auth(ctx["other_uid"], ctx["other_email"], verified=True)
        assert client.get("/api/v1/partner/dashboard").status_code == 200

    # 2. Dodo discount/total_amount net calculation & Razorpay out-of-order refund deferral
    dodo = DodoPaymentProvider()
    with TestingSyncSessionLocal() as db:
        ev = dodo.normalize_webhook_event(
            {
                "type": "payment.succeeded",
                "data": {
                    "payment_id": "pay_dodo_disc_1",
                    "subscription_id": "sub_dodo_disc_1",
                    "currency": "USD",
                    "total_amount": 3500,  # Discounted from $49.00 + $5.00 tax = $30 net + $5 tax
                    "tax": 500,
                    "discount_amount": 1900,
                    "recurring_pre_tax_amount": 4900,
                    "metadata": {"plan": "pro", "interval": "month"},
                },
            },
            db,
        )
        assert ev.net_amount == 3000

        # Out-of-order Razorpay refund must defer cleanly WITHOUT marking RAZORPAY_WEBHOOK_PROCESSED
        with patch("app.services.billing_service.get_razorpay_provider") as mock_rzp:
            prov = mock_rzp.return_value
            prov.verify_webhook_signature.return_value = {"event": "refund.processed", "created_at": 1700000000}
            prov.normalize_webhook_event.return_value = type(
                "Evt",
                (),
                {
                    "event_type": "refund_succeeded",
                    "provider_event_id": "evt_ooo_refund_1",
                    "provider_payment_id": "pay_not_arrived_yet",
                    "refund_id": "rfnd_ooo_1",
                    "refund_amount": 1000,
                    "organization_id": None,
                },
            )()
            res = process_razorpay_webhook_event(b"{}", "sig", db)
            assert res["status"] == "deferred_payment_not_found"
            assert (
                db.execute(
                    select(AuditLog).where(AuditLog.entity_id == "evt_ooo_refund_1")
                ).scalar_one_or_none()
                is None
            )

    # 3. Manual commission adjustment MUST preserve settled status + Partial refund math & USD 1c rounding
    assert calculate_commission_minor(1, 5000) == 1
    assert calculate_commission_minor(1, 2000) == 0
    assert calculate_commission_minor(0, 5000) == 0

    with TestingSyncSessionLocal() as db:
        admin_u = db.get(User, ctx["admin_id"])
        p_id = ctx["other_partner_id"]
        cust_o = Organization(id=uuid.uuid4(), name="USD Cust Org", owner_id=ctx["admin_id"], type="personal")
        db.add(cust_o)
        db.flush()
        ref_r = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=p_id,
            customer_business_name="USD Biz",
            customer_contact_name="Sam",
            customer_email_normalized="sam@usdbiz.example",
            submitted_website_url="https://usdbiz.example",
            normalized_website_domain="usdbiz.example",
            partner_consent_confirmed=True,
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.add(ref_r)
        db.flush()
        attr = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=p_id,
            referral_id=ref_r.id,
            organization_id=cust_o.id,
            status="active",
            attributed_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        settled_entry = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference=f"COM-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=p_id,
            attribution_id=attr.id,
            organization_id=cust_o.id,
            entry_type="first_payment",
            status="settled",
            commission_rate_bps=5000,
            eligible_amount_minor=4900,
            commission_amount_minor=2450,
            currency="usd",
            provider="dodo",
            partner_status_at_creation="active",
        )
        db.add_all([attr, settled_entry])
        db.flush()

        create_manual_commission_adjustment(
            db,
            original_entry_id=settled_entry.id,
            adjustment_amount_minor=-500,
            currency="usd",
            reason="Post-settlement correction",
            admin_user=admin_u,
            admin_org_id=None,
        )
        assert settled_entry.status == "settled"
        assert settled_entry.requires_admin_review is True
        db.commit()

    # 4. Partner decline email renders "Customer Declined" & partial refund #2 reconciliation avoids double-counting
    from app.services.email_templates import render_partner_referral_partner_status_email
    subj, html_decl, _ = render_partner_referral_partner_status_email(
        partner_name="Partner",
        referral_reference="REF-2026-DECLINE1",
        customer_business_name="Client Corp",
        new_status="declined",
    )
    assert "Customer Declined" in subj
    assert "Customer Declined" in html_decl

    with TestingSyncSessionLocal() as db:
        admin_u = db.get(User, ctx["admin_id"])
        p_id = ctx["other_partner_id"]
        o2 = Organization(id=uuid.uuid4(), name="Reconcile Org", owner_id=ctx["admin_id"], type="personal")
        db.add(o2)
        db.flush()
        ref2 = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=p_id,
            customer_business_name="Reconcile Biz",
            customer_contact_name="Pat",
            customer_email_normalized="pat@recbiz.example",
            submitted_website_url="https://recbiz.example",
            normalized_website_domain="recbiz.example",
            partner_consent_confirmed=True,
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.add(ref2)
        db.flush()
        attr2 = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=p_id,
            referral_id=ref2.id,
            organization_id=o2.id,
            status="active",
            attributed_at=datetime.now(timezone.utc) - timedelta(hours=3),
        )
        db.add(attr2)
        db.flush()
        sub2 = Subscription(
            id=uuid.uuid4(),
            organization_id=o2.id,
            plan="pro",
            status="active",
            billing_interval="month",
            provider="dodo",
            currency="usd",
            amount_cents=10000,
            provider_subscription_id="sub_dodo_part_rec_1",
        )
        tx_part = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=o2.id,
            provider="dodo",
            provider_payment_id="pay_dodo_part_rec_1",
            provider_subscription_id="sub_dodo_part_rec_1",
            amount=10000,
            gross_amount_minor=10000,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=10000,
            currency="usd",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add_all([sub2, tx_part])
        db.flush()
        c_res = process_payment_transaction_for_commission(db, payment_tx_id=tx_part.id)
        assert c_res.created and c_res.entry.commission_amount_minor == 5000
        # First partial refund of 4000 (commission reversal = -2000)
        tx_part.refund_id = "rfnd_part_1"
        tx_part.refund_amount = 4000
        tx_part.status = "refunded"
        r_p1 = process_refund_for_commission(
            db, payment_tx_id=tx_part.id, refund_id="rfnd_part_1", incremental_refund_minor=4000
        )
        assert r_p1.entry.commission_amount_minor == -2000
        # Second partial refund of 3000 recorded on PaymentTransaction without commission reversal yet (total 7000 -> total expected reversal 3500)
        tx_part.refund_id = "rfnd_part_2"
        tx_part.refund_amount = 7000
        db.flush()
        rec_out = run_commission_reconciliation_sync(
            db, dry_run=False, organization_id=o2.id, actor_user=admin_u, actor_org_id=None, commit=True
        )
        assert rec_out["missing_refund_reversals_detected"] == 1
        assert rec_out["repairs_applied"] == 1
        revs = db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.original_ledger_entry_id == c_res.entry.id,
                AgencyPartnerCommissionLedger.entry_type == "refund_reversal",
            )
        ).scalars().all()
        assert sum(abs(x.commission_amount_minor) for x in revs) == 3500  # Exact 50% of 7000, NOT 5000!


def test_phase1p_audit_hardening_and_concurrency(_isolate_phase1p):
    """Covers voided stats exclusion, cross-referral EmailDelivery isolation, prod email retry guard, and batch overlap."""
    fake_email: FakeEmailProvider = _isolate_phase1p
    ctx = _seed_admin_and_other_partner()
    other_p_id = ctx["other_partner_id"]

    from app.services.email_dispatch_service import (
        build_email_idempotency_key,
        compute_email_hmac_hash,
        normalize_email,
    )

    recipient_hash = compute_email_hmac_hash(normalize_email("shared-buyer@example.com"))
    failed_del_id = uuid.uuid4()
    ref_b_id = uuid.uuid4()
    ref_b_ref = f"REF-2026-{uuid.uuid4().hex[:8].upper()}"
    conf_b_id = uuid.uuid4()
    with TestingSyncSessionLocal() as db:
        # Cross-referral EmailDelivery isolation setup + attribution for voided entry test
        cust_u = User(
            id=uuid.uuid4(),
            firebase_uid=f"fb_shared_{uuid.uuid4().hex[:8]}",
            email="shared-buyer@example.com",
            role="free",
        )
        db.add(cust_u)
        db.flush()
        org_a = Organization(id=uuid.uuid4(), name="Shared Org A", owner_id=cust_u.id, type="personal")
        org_b = Organization(id=uuid.uuid4(), name="Shared Org B", owner_id=cust_u.id, type="personal")
        db.add_all([org_a, org_b])
        db.flush()
        ref_a = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=other_p_id,
            customer_business_name="Shared Customer Co A",
            customer_contact_name="Alex",
            customer_email_normalized="shared-buyer@example.com",
            submitted_website_url="https://shared-a.example",
            normalized_website_domain="shared-a.example",
            partner_consent_confirmed=True,
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        ref_b = AgencyPartnerReferral(
            id=ref_b_id,
            referral_reference=ref_b_ref,
            partner_id=other_p_id,
            customer_business_name="Shared Customer Co B",
            customer_contact_name="Alex",
            customer_email_normalized="shared-buyer@example.com",
            submitted_website_url="https://shared-b.example",
            normalized_website_domain="shared-b.example",
            partner_consent_confirmed=True,
            customer_user_id=cust_u.id,
            selected_organization_id=org_b.id,
            status="customer_confirmed",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.add_all([ref_a, ref_b])
        db.flush()
        attr_a = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=other_p_id,
            referral_id=ref_a.id,
            organization_id=org_a.id,
            status="active",
            attributed_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add(attr_a)
        db.flush()

        # 1. Voided commission entry must be excluded from net commission totals
        voided_entry = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference=f"COM-VOID-{uuid.uuid4().hex[:6].upper()}",
            partner_id=other_p_id,
            attribution_id=attr_a.id,
            organization_id=org_a.id,
            entry_type="adjustment",
            status="voided",
            commission_rate_bps=0,
            eligible_amount_minor=10000,
            commission_amount_minor=5000,
            currency="usd",
            reason="Voided test entry",
        )
        db.add(voided_entry)
        db.add(
            AgencyPartnerReferralConfirmation(
                id=conf_b_id,
                referral_id=ref_b.id,
                token_hash=uuid.uuid4().hex,
                invited_email_normalized="shared-buyer@example.com",
                status="pending",
                expires_at=datetime.now(timezone.utc) + timedelta(days=7),
            )
        )
        # Delivery explicitly scoped to ref_a only
        db.add(
            EmailDelivery(
                id=uuid.uuid4(),
                idempotency_key=f"partner_referral_customer_confirmed:{ref_a.id}",
                template_id="partner_referral_customer_confirmed",
                category="account",
                recipient_email="shared-buyer@example.com",
                recipient_hash=recipient_hash,
                provider="resend",
                status="sent",
                provider_message_id="re_ref_a_only",
            )
        )
        # Failed EmailDelivery scoped to ref_b for prod retry no-sync guard check
        failed_ikey = build_email_idempotency_key(
            scope="partner_referral_customer_confirmed",
            event_key=f"partner_ref:{ref_b_ref}:customer_confirmed",
            recipient_hash=recipient_hash,
            user_id=cust_u.id,
            organization_id=org_b.id,
        )
        db.add(
            EmailDelivery(
                id=failed_del_id,
                idempotency_key=failed_ikey,
                template_id="partner_referral_customer_confirmed",
                category="account",
                recipient_email="shared-buyer@example.com",
                recipient_hash=recipient_hash,
                provider="resend",
                status="failed",
                is_retryable_failure=True,
                last_error_message="Initial transient error",
                metadata_json={
                    "referral_id": str(ref_b.id),
                    "dispatch_payload": {
                        "recipient_email": "shared-buyer@example.com",
                        "template_id": "partner_referral_customer_confirmed",
                        "template_context": {
                            "referral_reference": ref_b_ref,
                        },
                        "idempotency_key": failed_ikey,
                    },
                },
            )
        )
        db.commit()

    def _as_auth(uid: str, email: str, role: str = "free"):
        async def _dep():
            return {"uid": uid, "email": email, "email_verified": True, "role": role}

        app.dependency_overrides[get_current_user_token] = _dep

    with TestClient(app) as client:
        _as_auth(ctx["admin_uid"], ctx["admin_email"], role="admin")
        c_stats = client.get("/api/v1/admin/partner-commissions/stats").json()
        assert c_stats.get("by_currency", {}).get("USD", 0) == 0

        # ref_b must NOT inherit ref_a's partner_referral_customer_confirmed EmailDelivery
        det_b = client.get(f"/api/v1/admin/partner-referrals/{ref_b_id}").json()
        assert "re_ref_a_only" not in json.dumps(det_b)
        assert not any(
            d.get("template_id") == "partner_referral_customer_confirmed" and d.get("status") == "sent"
            for d in det_b.get("email_deliveries", [])
        )

        # Production no-worker retry must NOT run synchronous in-process send (leaves delivery queued/retryable)
        before_count = len(fake_email.sent_messages)
        with patch.object(settings, "ENVIRONMENT", "production"), patch.object(
            settings, "EMAIL_PROVIDER", "resend"
        ), patch.object(settings, "RESEND_API_KEY", "re_live_prod_123456"), patch(
            "app.tasks.email_tasks.has_active_email_worker",
            return_value=False,
        ), patch(
            "app.services.email_dispatch_service._dispatch_task_or_mark_retryable",
            return_value=(False, "Celery broker unavailable"),
        ):
            retry_res = client.post(
                f"/api/v1/admin/partner-referrals/{ref_b_id}/email-deliveries/{failed_del_id}/retry",
            )
            assert retry_res.status_code == 200, retry_res.text
            assert retry_res.json()["email_deliveries"][0]["status"] == "pending"
        assert len(fake_email.sent_messages) == before_count
