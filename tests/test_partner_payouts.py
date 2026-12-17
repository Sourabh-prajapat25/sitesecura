"""
SiteSecura - Phase 1G: Partner Payout Profiles, Encrypted Credentials,
Monthly Settlement Preview/Batching, Lifecycle State Machine, Reconciliation & RBAC Tests.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import pytest
from cryptography.fernet import Fernet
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
import app.core.rate_limit as rate_limit_module
import app.db.session as session_module
from app.core.config import settings
from app.core.payout_crypto import decrypt_payout_secret, encrypt_payout_secret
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
    AgencyPartnerPayout,
    AgencyPartnerPayoutBatch,
    AgencyPartnerPayoutItem,
    AgencyPartnerPayoutProfile,
    AgencyPartnerReferral,
)
from app.models.user import Organization, OrganizationMember, User
from app.services.email_dispatch_service import EmailDispatchService

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_payouts.sqlite3")
)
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


class _DummyDispatchResult:
    def __init__(self, delivery_id: uuid.UUID, status_str: str = "queued"):
        self.id = delivery_id
        self.status = status_str
        self.enqueued = True


@pytest.fixture(autouse=True)
def setup_partner_payouts_db(monkeypatch):
    _memory_rate_limits.clear()

    async def _isolated_no_redis():
        raise ConnectionError("Isolated unit test uses in-memory rate limit fallback")

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _isolated_no_redis)
    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "sync_engine", test_sync_engine)
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)

    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com")
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", 100000)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", 2500)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE", True)

    sent_emails: List[Dict[str, Any]] = []

    def _mock_dispatch_email(db, **kwargs):
        template_id = kwargs.get("template_id") or kwargs.get("template_key") or "unknown"
        sent_emails.append({
            **kwargs,
            "template_id": template_id,
            "template_key": template_id,
            "context": kwargs.get("template_context") or {},
        })
        return _DummyDispatchResult(uuid.uuid4(), "queued")

    monkeypatch.setattr(EmailDispatchService, "dispatch_email", staticmethod(_mock_dispatch_email))

    asyncio.run(_reset_db())

    yield sent_emails

    app.dependency_overrides = prev_overrides
    asyncio.run(test_async_engine.dispose())
    test_sync_engine.dispose()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


def _auth_headers(uid: str, role: str = "user") -> Dict[str, str]:
    if role == "admin":
        return {"Authorization": f"Bearer dev-token-{uid}-admin"}
    return {"Authorization": f"Bearer dev-token-{uid}"}


def _seed_partner_and_admin(
    *,
    partner_uid: str = "partner_payout_1",
    partner_email: str = "partner1@agency.example",
    partner_status: str = "active",
    admin_uid: str = "admin_payout_1",
    admin_email: str = "admin_payout@sitesecura.com",
    country: str = "India",
    business_name: str = "SecureCraft Digital",
) -> Dict[str, Any]:
    with TestingSyncSessionLocal() as db:
        partner_user = User(
            id=uuid.uuid4(),
            firebase_uid=partner_uid,
            email=partner_email,
            name="Partner Admin",
            role="user",
            is_active=True,
        )
        admin_user = User(
            id=uuid.uuid4(),
            firebase_uid=admin_uid,
            email=admin_email,
            name="SiteSecura Admin",
            role="admin",
            is_active=True,
        )
        customer_user = User(
            id=uuid.uuid4(),
            firebase_uid=f"cust_{uuid.uuid4().hex[:8]}",
            email=f"client_{uuid.uuid4().hex[:6]}@client.example",
            name="Client Owner",
            role="user",
            is_active=True,
        )
        db.add_all([partner_user, admin_user, customer_user])
        db.flush()

        p_org = Organization(id=uuid.uuid4(), name=f"Partner Org {partner_uid}", type="personal", owner_id=partner_user.id)
        a_org = Organization(id=uuid.uuid4(), name="Admin Org", type="personal", owner_id=admin_user.id)
        c_org = Organization(id=uuid.uuid4(), name="Referred Client Co", type="team", owner_id=customer_user.id)
        db.add_all([p_org, a_org, c_org])
        db.flush()

        db.add_all([
            OrganizationMember(organization_id=p_org.id, user_id=partner_user.id, role="owner"),
            OrganizationMember(organization_id=a_org.id, user_id=admin_user.id, role="owner"),
            OrganizationMember(organization_id=c_org.id, user_id=customer_user.id, role="owner"),
        ])

        app_row = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
            full_name="Partner Admin",
            business_email=partner_email,
            phone_country_code="+91",
            phone_number="9876543210",
            country=country,
            business_name=business_name,
            business_type="Web Development Agency",
            city="Bengaluru",
            region="Karnataka",
            client_website_count="6-20",
            client_categories=["SaaS"],
            partnership_interests=["Earn commission"],
            business_description="Bundle security audits",
            submission_fingerprint=uuid.uuid4().hex,
            status="approved",
        )
        db.add(app_row)
        db.flush()

        partner = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference=f"PRT-2026-{uuid.uuid4().hex[:6].upper()}",
            user_id=partner_user.id,
            application_id=app_row.id,
            status=partner_status,
            activated_at=datetime.now(timezone.utc) - timedelta(days=30),
        )
        db.add(partner)
        db.flush()

        referral = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-{uuid.uuid4().hex[:6].upper()}",
            partner_id=partner.id,
            customer_business_name="Referred Client Co",
            customer_contact_name="Client Owner",
            customer_email_normalized=customer_user.email.lower(),
            submitted_website_url="https://client.example",
            normalized_website_domain="client.example",
            relationship_description="Built their site",
            partner_consent_confirmed=True,
            status="approved",
            customer_user_id=customer_user.id,
            selected_organization_id=c_org.id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=20),
            customer_confirmed_at=datetime.now(timezone.utc) - timedelta(days=2),
        )
        db.add(referral)
        db.flush()

        attribution = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=partner.id,
            referral_id=referral.id,
            organization_id=c_org.id,
            customer_user_id=customer_user.id,
            attributed_at=datetime.now(timezone.utc) - timedelta(days=1),
            status="active",
        )
        db.add(attribution)
        db.commit()

        return {
            "partner_user_id": partner_user.id,
            "partner_uid": partner_uid,
            "partner_id": partner.id,
            "partner_ref": partner.partner_reference,
            "admin_user_id": admin_user.id,
            "admin_uid": admin_uid,
            "customer_org_id": c_org.id,
            "attribution_id": attribution.id,
        }


def _seed_commission_entry(
    *,
    partner_id: uuid.UUID,
    attribution_id: uuid.UUID,
    organization_id: uuid.UUID,
    currency: str = "inr",
    amount_minor: int = 199950,
    entry_type: str = "first_payment",
    status: str = "eligible",
    earned_at: Optional[datetime] = None,
    hold_until: Optional[datetime] = None,
    related_entry_id: Optional[uuid.UUID] = None,
) -> uuid.UUID:
    ts = earned_at or datetime(2026, 11, 15, 12, 0, tzinfo=timezone.utc)
    with TestingSyncSessionLocal() as db:
        entry = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference=f"COM-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=partner_id,
            attribution_id=attribution_id,
            organization_id=organization_id,
            entry_type=entry_type,
            status=status,
            currency=currency,
            eligible_amount_minor=abs(amount_minor) * 2 if entry_type == "first_payment" else abs(amount_minor) * 5,
            commission_rate_bps=5000 if entry_type == "first_payment" else 2000,
            commission_amount_minor=amount_minor,
            original_ledger_entry_id=related_entry_id,
            created_at=ts,
            hold_until=hold_until,
            reason="Seeded test commission entry",
        )
        db.add(entry)
        db.commit()
        return entry.id


def _seed_verified_profile(
    *,
    partner_id: uuid.UUID,
    currency: str = "inr",
    country_code: str = "IN",
    payout_method: str = "upi",
    verification_status: str = "verified",
) -> uuid.UUID:
    with TestingSyncSessionLocal() as db:
        enc_upi = encrypt_payout_secret("agencyvault@okaxis") if payout_method == "upi" else None
        enc_acc = encrypt_payout_secret("918273645566") if payout_method == "bank_transfer" else None
        prof = AgencyPartnerPayoutProfile(
            id=uuid.uuid4(),
            profile_reference=f"PPF-2026-{uuid.uuid4().hex[:6].upper()}",
            partner_id=partner_id,
            payout_method=payout_method,
            account_holder_name="SecureCraft Digital LLP",
            country_code=country_code,
            currency=currency,
            bank_name="HDFC Bank" if payout_method == "bank_transfer" else None,
            account_type="business" if payout_method == "bank_transfer" else None,
            account_number_encrypted=enc_acc,
            account_number_last4="5566" if payout_method == "bank_transfer" else None,
            ifsc_code="HDFC0001234" if (payout_method == "bank_transfer" and country_code == "IN") else None,
            upi_id_encrypted=enc_upi,
            upi_id_masked="ag••••lt@okaxis" if payout_method == "upi" else None,
            verification_status=verification_status,
            is_default=True,
            is_active=True,
        )
        db.add(prof)
        db.commit()
        return prof.id


# ---------------------------------------------------------------------------
# 1. Fail-Closed Encryption & Masking Guarantees
# ---------------------------------------------------------------------------


def test_payout_profile_fails_closed_when_encryption_key_missing(monkeypatch):
    ctx = _seed_partner_and_admin()
    client = TestClient(app)

    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", None)
    resp_list = client.get("/api/v1/partner/payout-profile", headers=_auth_headers(ctx["partner_uid"]))
    assert resp_list.status_code == 200
    assert resp_list.json()["encryption_configured"] is False

    resp_create = client.post(
        "/api/v1/partner/payout-profile",
        headers=_auth_headers(ctx["partner_uid"]),
        json={
            "payout_method": "upi",
            "account_holder_name": "SecureCraft Digital",
            "country_code": "IN",
            "currency": "inr",
            "upi_id": "securecraft@okhdfcbank",
            "is_default": True,
        },
    )
    assert resp_create.status_code == 503
    assert resp_create.json()["detail"]["error"]["code"] == "PAYOUT_ENCRYPTION_NOT_CONFIGURED"

    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", "not-a-valid-fernet-key")
    resp_invalid = client.post(
        "/api/v1/partner/payout-profile",
        headers=_auth_headers(ctx["partner_uid"]),
        json={
            "payout_method": "upi",
            "account_holder_name": "SecureCraft Digital",
            "country_code": "IN",
            "currency": "inr",
            "upi_id": "securecraft@okhdfcbank",
        },
    )
    assert resp_invalid.status_code == 503


def test_payout_profile_encrypts_secrets_at_rest_and_masks_everywhere(setup_partner_payouts_db):
    sent_emails = setup_partner_payouts_db
    ctx = _seed_partner_and_admin()
    client = TestClient(app)

    raw_acc = "5020001234567890"
    resp = client.post(
        "/api/v1/partner/payout-profile",
        headers=_auth_headers(ctx["partner_uid"]),
        json={
            "payout_method": "bank_transfer",
            "account_holder_name": "SecureCraft Digital Pvt Ltd",
            "country_code": "IN",
            "currency": "inr",
            "bank_name": "HDFC Bank",
            "account_type": "business",
            "account_number": raw_acc,
            "confirm_account_number": raw_acc,
            "ifsc_code": "hdfc0000123",
            "is_default": True,
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert raw_acc not in json.dumps(body)
    assert body["masked_account_number"].endswith("7890")
    assert body["ifsc_code"] == "HDFC0000123"
    assert body["verification_status"] == "pending_review"

    with TestingSyncSessionLocal() as db:
        row = db.execute(select(AgencyPartnerPayoutProfile).where(AgencyPartnerPayoutProfile.id == uuid.UUID(body["id"]))).scalar_one()
        assert row.account_number_encrypted.startswith("v1:")
        assert raw_acc not in row.account_number_encrypted
        assert decrypt_payout_secret(row.account_number_encrypted) == raw_acc

        audits = db.execute(select(AuditLog).where(AuditLog.entity_id == str(row.id))).scalars().all()
        assert len(audits) == 1
        assert raw_acc not in json.dumps(audits[0].metadata_json or {})

    # Verify via admin -> partner notification email must not leak plaintext secret
    v_resp = client.post(
        f"/api/v1/admin/partner-payout-profiles/{body['id']}/verify",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "target_status": "verified",
            "verification_notes": "Verified penny check.",
            "admin_notes": "INTERNAL-ONLY-NOTE-999",
        },
    )
    assert v_resp.status_code == 200
    assert sent_emails[-1]["template_key"] == "partner_payout_profile_status"
    assert raw_acc not in json.dumps(sent_emails[-1]["context"])
    assert "INTERNAL-ONLY-NOTE-999" not in json.dumps(sent_emails[-1]["context"])

    # Partner listing hides admin_notes too
    p_list = client.get("/api/v1/partner/payout-profile", headers=_auth_headers(ctx["partner_uid"]))
    assert "INTERNAL-ONLY-NOTE-999" not in p_list.text


def test_payout_profile_validation_rejects_mismatched_and_invalid_fields():
    ctx = _seed_partner_and_admin()
    client = TestClient(app)

    # Confirm account number mismatch
    r1 = client.post(
        "/api/v1/partner/payout-profile",
        headers=_auth_headers(ctx["partner_uid"]),
        json={
            "payout_method": "bank_transfer",
            "account_holder_name": "Acme Agency",
            "country_code": "IN",
            "currency": "inr",
            "account_number": "1234567890",
            "confirm_account_number": "0987654321",
            "ifsc_code": "HDFC0001234",
        },
    )
    assert r1.status_code in (400, 422)

    # UPI only allowed for IN + INR
    r2 = client.post(
        "/api/v1/partner/payout-profile",
        headers=_auth_headers(ctx["partner_uid"]),
        json={
            "payout_method": "upi",
            "account_holder_name": "Acme Agency",
            "country_code": "US",
            "currency": "usd",
            "upi_id": "acme@okaxis",
        },
    )
    assert r2.status_code in (400, 422)

    # US bank transfer requires routing number or SWIFT
    r3 = client.post(
        "/api/v1/partner/payout-profile",
        headers=_auth_headers(ctx["partner_uid"]),
        json={
            "payout_method": "bank_transfer",
            "account_holder_name": "Acme US LLC",
            "country_code": "US",
            "currency": "usd",
            "account_number": "987654321",
            "confirm_account_number": "987654321",
        },
    )
    assert r3.status_code in (400, 422)


# ---------------------------------------------------------------------------
# 2. Eligibility, Preview, Batch Isolation & Concurrency Safety
# ---------------------------------------------------------------------------


def test_settlement_preview_is_readonly_and_explains_exclusions(monkeypatch):
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", None)
    ctx = _seed_partner_and_admin()
    _seed_verified_profile(partner_id=ctx["partner_id"], currency="inr", verification_status="verified")

    eligible_id = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="inr",
        amount_minor=199950,
        status="eligible",
        earned_at=datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc),
    )
    pending_id = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="inr",
        amount_minor=79980,
        entry_type="recurring_payment",
        status="pending",
        earned_at=datetime(2026, 11, 12, 12, 0, tzinfo=timezone.utc),
    )
    future_hold_id = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="inr",
        amount_minor=50000,
        entry_type="recurring_payment",
        status="held",
        earned_at=datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc),
        hold_until=datetime(2099, 1, 1, 0, 0, tzinfo=timezone.utc),
    )
    # USD entry should be completely ignored during INR preview
    usd_id = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="usd",
        amount_minor=2450,
        entry_type="recurring_payment",
        status="eligible",
        earned_at=datetime(2026, 11, 14, 12, 0, tzinfo=timezone.utc),
    )

    client = TestClient(app)
    resp = client.post(
        "/api/v1/admin/partner-payouts/preview",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["eligible_partner_count"] == 1
    assert data["eligible_entry_count"] == 1
    assert data["total_payout_amount_minor"] == 199950

    excluded_codes = {e["reason_code"] for e in data["excluded_items"]}
    assert "hold_policy_unresolved_or_pending" in excluded_codes
    assert "held_or_review_required" in excluded_codes
    assert str(usd_id) not in json.dumps(data)

    # Confirm preview created zero batches/payouts
    with TestingSyncSessionLocal() as db:
        assert db.execute(select(AgencyPartnerPayoutBatch)).scalars().all() == []
        assert db.execute(select(AgencyPartnerPayout)).scalars().all() == []
        assert db.get(AgencyPartnerCommissionLedger, eligible_id).status == "eligible"
        assert db.get(AgencyPartnerCommissionLedger, pending_id).status == "pending"
        assert db.get(AgencyPartnerCommissionLedger, future_hold_id).status == "held"


def test_minimum_threshold_and_unverified_profile_exclusion(monkeypatch):
    ctx = _seed_partner_and_admin()
    # Profile is pending_review (unverified)
    _seed_verified_profile(partner_id=ctx["partner_id"], currency="usd", country_code="US", payout_method="bank_transfer", verification_status="pending_review")
    _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="usd",
        amount_minor=1500,
        status="eligible",
        earned_at=datetime(2026, 11, 5, 12, 0, tzinfo=timezone.utc),
    )

    client = TestClient(app)
    r1 = client.post(
        "/api/v1/admin/partner-payouts/preview",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "usd",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
        },
    )
    assert r1.status_code == 200
    assert r1.json()["eligible_partner_count"] == 0
    assert r1.json()["excluded_items"][0]["reason_code"] == "unverified_payout_profile"

    # Now configure optional threshold = $25 (2500 cents) and make profile verified -> excluded due to threshold
    with TestingSyncSessionLocal() as db:
        prof = db.execute(select(AgencyPartnerPayoutProfile)).scalar_one()
        prof.verification_status = "verified"
        db.commit()

    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", 2500)
    r2 = client.post(
        "/api/v1/admin/partner-payouts/preview",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "usd",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
        },
    )
    assert r2.status_code == 200
    assert r2.json()["eligible_partner_count"] == 0
    assert r2.json()["excluded_items"][0]["reason_code"] == "below_minimum_threshold"


# ---------------------------------------------------------------------------
# 3. Full Settlement Lifecycle: Create Batch -> Approve -> Processing -> Paid -> Settled
# ---------------------------------------------------------------------------


def test_full_manual_payout_lifecycle_and_idempotency(setup_partner_payouts_db):
    sent_emails = setup_partner_payouts_db
    ctx = _seed_partner_and_admin()
    profile_id = _seed_verified_profile(partner_id=ctx["partner_id"], currency="inr", payout_method="upi")
    c1 = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="inr",
        amount_minor=199950,
        entry_type="first_payment",
        status="eligible",
        earned_at=datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc),
    )
    c2 = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="inr",
        amount_minor=79980,
        entry_type="recurring_payment",
        status="eligible",
        earned_at=datetime(2026, 11, 20, 10, 0, tzinfo=timezone.utc),
    )

    client = TestClient(app)
    batch_resp = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
            "notes": "Nov 2026 INR settlement",
        },
    )
    assert batch_resp.status_code == 201
    bdata = batch_resp.json()
    payout_id = bdata["payouts"][0]["id"]
    assert bdata["payouts"][0]["status"] == "pending_review"
    assert bdata["payouts"][0]["net_payout_amount_minor"] == 279930
    assert sent_emails[-1]["template_key"] == "partner_payout_under_review"

    # Duplicate active batch for same currency/period blocked with 409
    dup_resp = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
        },
    )
    assert dup_resp.status_code == 409

    # Profile is now locked while payout is pending_review
    del_resp = client.delete(f"/api/v1/partner/payout-profile/{profile_id}", headers=_auth_headers(ctx["partner_uid"]))
    assert del_resp.status_code == 409

    # Approve requires confirm_approval=True
    unconfirmed = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/approve",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"confirm_approval": False},
    )
    assert unconfirmed.status_code == 400

    # Approve with confirmation (NOT yet paid!)
    app_resp = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/approve",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"confirm_approval": True, "admin_notes": "PRIVATE-APPROVE-MEMO"},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["new_status"] == "approved"
    assert sent_emails[-1]["template_key"] == "partner_payout_approved"

    # Commissions must still be "eligible" (not "settled") when approved!
    with TestingSyncSessionLocal() as db:
        assert db.get(AgencyPartnerCommissionLedger, c1).status == "eligible"

    # Mark processing
    proc_resp = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/processing",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={},
    )
    assert proc_resp.status_code == 200
    assert proc_resp.json()["new_status"] == "processing"
    assert sent_emails[-1]["template_key"] == "partner_payout_processing"

    # Mark paid with mismatched amount must fail
    bad_amt = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-9988776655",
            "paid_at": "2026-12-02T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 1000,
            "currency": "inr",
        },
    )
    assert bad_amt.status_code == 400

    # Mark paid with matching amount & currency succeeds and settles commissions
    paid_resp = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-9988776655",
            "paid_at": "2026-12-02T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 279930,
            "currency": "inr",
        },
    )
    assert paid_resp.status_code == 200
    assert paid_resp.json()["new_status"] == "paid"
    assert sent_emails[-1]["template_key"] == "partner_payout_paid"

    # Idempotent mark-paid with identical ref returns 200 without re-sending email
    email_count_before = len(sent_emails)
    paid_retry = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-9988776655",
            "paid_at": "2026-12-02T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 279930,
            "currency": "inr",
        },
    )
    assert paid_retry.status_code == 200
    assert len(sent_emails) == email_count_before

    # Conflicting reference on already paid payout rejected 409
    paid_conflict = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-DIFFERENT-REF",
            "paid_at": "2026-12-02T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 279930,
            "currency": "inr",
        },
    )
    assert paid_conflict.status_code == 409

    # Commissions now "settled", batch completed, partner view shows Paid & never exposes PRIVATE-APPROVE-MEMO
    with TestingSyncSessionLocal() as db:
        assert db.get(AgencyPartnerCommissionLedger, c1).status == "settled"
        assert db.get(AgencyPartnerCommissionLedger, c2).status == "settled"
        batch_obj = db.get(AgencyPartnerPayoutBatch, uuid.UUID(bdata["batch"]["id"]))
        assert batch_obj.status == "completed"

    p_detail = client.get(f"/api/v1/partner/payouts/{payout_id}", headers=_auth_headers(ctx["partner_uid"]))
    assert p_detail.status_code == 200
    assert p_detail.json()["status"] == "paid"
    assert p_detail.json()["external_payment_reference"] == "UTR-9988776655"
    assert "PRIVATE-APPROVE-MEMO" not in p_detail.text


def test_rejection_releases_commissions_and_hold_failure_flows(setup_partner_payouts_db):
    ctx = _seed_partner_and_admin()
    _seed_verified_profile(partner_id=ctx["partner_id"], currency="inr", payout_method="upi")
    c1 = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="inr",
        amount_minor=150000,
        status="eligible",
        earned_at=datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc),
    )

    client = TestClient(app)
    b1 = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
        },
    ).json()
    p1_id = b1["payouts"][0]["id"]

    # Reject releases commission items so they can be included in a subsequent payout!
    rej = client.post(
        f"/api/v1/admin/partner-payouts/{p1_id}/reject",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"reason": "Waiting on updated GST declaration from agency"},
    )
    assert rej.status_code == 200
    assert rej.json()["new_status"] == "rejected"
    assert rej.json()["payout"]["items"][0]["is_released"] is True

    # Re-create batch for a fresh period covering the released commission
    b2 = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-12-01T00:00:00Z",
            "submit_for_review": True,
        },
    )
    assert b2.status_code == 201
    p2_id = b2.json()["payouts"][0]["id"]
    assert p2_id != p1_id

    # Hold -> Release Hold -> Approve -> Processing -> Failed -> Processing
    assert client.post(
        f"/api/v1/admin/partner-payouts/{p2_id}/hold",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"reason": "Manual bank name mismatch verification"},
    ).json()["new_status"] == "on_hold"

    assert client.post(
        f"/api/v1/admin/partner-payouts/{p2_id}/release-hold",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"reason": "Bank name verified via invoice"},
    ).json()["new_status"] == "pending_review"

    client.post(
        f"/api/v1/admin/partner-payouts/{p2_id}/approve",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"confirm_approval": True},
    )
    client.post(
        f"/api/v1/admin/partner-payouts/{p2_id}/processing",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={},
    )
    fail_resp = client.post(
        f"/api/v1/admin/partner-payouts/{p2_id}/mark-failed",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"reason": "UPI PSP timeout reported bank beneficiary limit"},
    )
    assert fail_resp.status_code == 200
    assert fail_resp.json()["new_status"] == "failed"


# ---------------------------------------------------------------------------
# 4. Reconciliation & Immutability Listeners
# ---------------------------------------------------------------------------


def test_reconciliation_detects_post_payout_reversal_and_payout_immutability():
    ctx = _seed_partner_and_admin()
    _seed_verified_profile(partner_id=ctx["partner_id"], currency="usd", country_code="US", payout_method="bank_transfer")
    c1 = _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="usd",
        amount_minor=5000,
        status="eligible",
        earned_at=datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc),
    )

    client = TestClient(app)
    b = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "currency": "usd",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
        },
    ).json()
    payout_id = b["payouts"][0]["id"]
    client.post(f"/api/v1/admin/partner-payouts/{payout_id}/approve", headers=_auth_headers(ctx["admin_uid"], "admin"), json={"confirm_approval": True})
    client.post(f"/api/v1/admin/partner-payouts/{payout_id}/processing", headers=_auth_headers(ctx["admin_uid"], "admin"), json={})
    client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "ACH-77665544",
            "paid_at": "2026-12-01T15:00:00Z",
            "external_payment_method": "bank_transfer",
            "confirmed_paid_amount_minor": 5000,
            "currency": "usd",
        },
    )

    # Simulate a post-payout refund reversal against that settled entry
    _seed_commission_entry(
        partner_id=ctx["partner_id"],
        attribution_id=ctx["attribution_id"],
        organization_id=ctx["customer_org_id"],
        currency="usd",
        amount_minor=-5000,
        entry_type="refund_reversal",
        status="reversed",
        related_entry_id=c1,
        earned_at=datetime(2026, 12, 3, 10, 0, tzinfo=timezone.utc),
    )

    dry = client.post(
        "/api/v1/admin/partner-payouts/reconcile",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"dry_run": True, "currency": "usd"},
    )
    assert dry.status_code == 200
    assert dry.json()["discrepancies_found"] >= 1
    assert any(it["discrepancy_type"] == "post_payout_commission_reversal" for it in dry.json()["items"])

    apply_resp = client.post(
        "/api/v1/admin/partner-payouts/reconcile",
        headers=_auth_headers(ctx["admin_uid"], "admin"),
        json={"dry_run": False, "currency": "usd"},
    )
    assert apply_resp.status_code == 200
    assert apply_resp.json()["repairs_applied"] >= 1

    with TestingSyncSessionLocal() as db:
        payout_obj = db.get(AgencyPartnerPayout, uuid.UUID(payout_id))
        assert payout_obj.post_payout_discrepancy is True

        # Immutability listener blocks deletion
        with pytest.raises(ValueError, match="cannot be deleted"):
            db.delete(payout_obj)
            db.flush()
        db.rollback()


# ---------------------------------------------------------------------------
# 5. RBAC & Partner Isolation Guarantees
# ---------------------------------------------------------------------------


def test_rbac_blocks_agency_saas_customers_suspended_and_cross_partner_access():
    p1 = _seed_partner_and_admin(partner_uid="rbac_p1", partner_email="rbac_p1@agency.example")
    p2 = _seed_partner_and_admin(partner_uid="rbac_p2", partner_email="rbac_p2@agency.example", admin_uid="rbac_admin2", admin_email="rbac_admin2@sitesecura.com")
    _seed_verified_profile(partner_id=p1["partner_id"], currency="inr", payout_method="upi")
    _seed_commission_entry(
        partner_id=p1["partner_id"],
        attribution_id=p1["attribution_id"],
        organization_id=p1["customer_org_id"],
        currency="inr",
        amount_minor=120000,
        status="eligible",
        earned_at=datetime(2026, 11, 5, 10, 0, tzinfo=timezone.utc),
    )

    with TestingSyncSessionLocal() as db:
        agency_saas_user = User(
            id=uuid.uuid4(),
            firebase_uid="saas_agency_role_user",
            email="saas_agency@client.example",
            name="Paid SaaS Agency User",
            role="agency",
            is_active=True,
        )
        susp_partner = db.get(AgencyPartner, p2["partner_id"])
        susp_partner.status = "suspended"
        db.add(agency_saas_user)
        db.commit()

    client = TestClient(app)
    b = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth_headers(p1["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
        },
    ).json()
    p1_payout_id = b["payouts"][0]["id"]

    # Paid SaaS Agency role user is NOT an active Commission Partner -> 403
    assert client.get("/api/v1/partner/payout-profile", headers=_auth_headers("saas_agency_role_user")).status_code == 403
    assert client.get("/api/v1/partner/payouts", headers=_auth_headers("saas_agency_role_user")).status_code == 403

    # Suspended partner -> 403
    assert client.get("/api/v1/partner/payouts", headers=_auth_headers("rbac_p2")).status_code == 403

    # Partner cannot hit admin payout endpoints -> 403
    assert client.get("/api/v1/admin/partner-payouts", headers=_auth_headers(p1["partner_uid"])).status_code == 403

    # Cross-partner payout detail access blocked cleanly (another active partner gets 404)
    p3 = _seed_partner_and_admin(partner_uid="rbac_p3", partner_email="rbac_p3@agency.example", admin_uid="rbac_admin3", admin_email="rbac_admin3@sitesecura.com")
    assert client.get(f"/api/v1/partner/payouts/{p1_payout_id}", headers=_auth_headers("rbac_p3")).status_code == 404


# ---------------------------------------------------------------------------
# 6. Alembic 026 Downgrade -> Upgrade Reversibility on Isolated SQLite DB
# ---------------------------------------------------------------------------


def test_alembic_026_downgrade_and_upgrade_reversibility(tmp_path):
    import importlib.util
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import inspect

    mig_path = os.path.join(_API_DIR, "alembic", "versions", "026_agency_partner_payouts.py")
    spec = importlib.util.spec_from_file_location("mig_026_iso", mig_path)
    mod_026 = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod_026)

    iso_db_path = tmp_path / "alembic_026_roundtrip.sqlite3"
    iso_sync_url = f"sqlite:///{iso_db_path}"
    iso_engine = create_engine(iso_sync_url)

    tables_025 = [
        t for name, t in Base.metadata.tables.items()
        if name not in {
            "agency_partner_payout_profiles",
            "agency_partner_payout_batches",
            "agency_partner_payouts",
            "agency_partner_payout_items",
        }
    ]
    Base.metadata.create_all(bind=iso_engine, tables=tables_025)

    def _run_op(fn):
        with iso_engine.begin() as conn:
            ctx = MigrationContext.configure(conn)
            ops = Operations(ctx)
            prev_op = getattr(mod_026, "op", None)
            mod_026.op = ops
            try:
                fn()
            finally:
                mod_026.op = prev_op

    _run_op(mod_026.upgrade)
    up_tables = set(inspect(iso_engine).get_table_names())
    assert "agency_partner_payout_profiles" in up_tables
    assert "agency_partner_payout_batches" in up_tables
    assert "agency_partner_payouts" in up_tables
    assert "agency_partner_payout_items" in up_tables

    _run_op(mod_026.downgrade)
    down_tables = set(inspect(iso_engine).get_table_names())
    assert "agency_partner_payout_profiles" not in down_tables
    assert "agency_partner_payouts" not in down_tables

    _run_op(mod_026.upgrade)
    reup_tables = set(inspect(iso_engine).get_table_names())
    assert "agency_partner_payout_items" in reup_tables
    iso_engine.dispose()
