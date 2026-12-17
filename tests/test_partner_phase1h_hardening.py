"""
SiteSecura - Phase 1H: Comprehensive Cross-Phase Security, Financial Integrity,
IDOR Isolation, Post-Payout Dispute/Refund Safety, and Local PostgreSQL Concurrency Tests.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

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
from app.core.payout_crypto import encrypt_payout_secret
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db, sync_engine as pg_sync_engine
from app.models.billing import PaymentTransaction, Subscription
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
    AgencyPartnerReferralConfirmation,
)
from app.models.user import Organization, OrganizationMember, User
from app.schemas.partner import AdminPartnerPayoutBatchCreateRequest
from app.services.email_dispatch_service import EmailDispatchService
from app.services.partner_commission_reconciliation_service import run_commission_reconciliation_sync
from app.services.partner_commission_service import (
    process_dispute_for_commission,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
)
from app.services.partner_payout_service import create_payout_batch_async
from app.services.partner_referral_service import generate_referral_token_pair

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_phase1h_hardening.sqlite3")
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


@pytest.fixture
def isolated_sqlite(monkeypatch):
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
        sent_emails.append(kwargs)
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


def _auth(uid: str, role: str = "user") -> Dict[str, str]:
    if role == "admin":
        return {"Authorization": f"Bearer dev-token-{uid}-admin"}
    return {"Authorization": f"Bearer dev-token-{uid}"}


def _seed_two_partners_sqlite() -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    with TestingSyncSessionLocal() as db:
        adm = User(id=uuid.uuid4(), firebase_uid="p1h_admin", email="p1h_admin@sitesecura.com", name="Admin", role="admin", is_active=True)
        pa_user = User(id=uuid.uuid4(), firebase_uid="p1h_part_a", email="pa@agency.example", name="Partner A", role="user", is_active=True)
        pb_user = User(id=uuid.uuid4(), firebase_uid="p1h_part_b", email="pb@agency.example", name="Partner B", role="user", is_active=True)
        ca_user = User(id=uuid.uuid4(), firebase_uid="p1h_cust_a", email="p1h_cust_a@example.com", name="Cust A", role="user", is_active=True)
        cb_user = User(id=uuid.uuid4(), firebase_uid="p1h_cust_b", email="p1h_cust_b@example.com", name="Cust B", role="user", is_active=True)
        agency_saas = User(id=uuid.uuid4(), firebase_uid="p1h_saas_ag", email="saas_ag@client.example", name="SaaS Agency", role="agency", is_active=True)
        db.add_all([adm, pa_user, pb_user, ca_user, cb_user, agency_saas])
        db.flush()

        adm_org = Organization(id=uuid.uuid4(), name="Admin Org", type="personal", owner_id=adm.id)
        pa_org = Organization(id=uuid.uuid4(), name="Partner A Org", type="personal", owner_id=pa_user.id)
        pb_org = Organization(id=uuid.uuid4(), name="Partner B Org", type="personal", owner_id=pb_user.id)
        ca_org = Organization(id=uuid.uuid4(), name="Client A Org", type="team", owner_id=ca_user.id)
        cb_org = Organization(id=uuid.uuid4(), name="Client B Org", type="team", owner_id=cb_user.id)
        ag_org = Organization(id=uuid.uuid4(), name="SaaS Agency Org", type="agency", owner_id=agency_saas.id)
        db.add_all([adm_org, pa_org, pb_org, ca_org, cb_org, ag_org])
        db.flush()

        for u, o in [(adm, adm_org), (pa_user, pa_org), (pb_user, pb_org), (ca_user, ca_org), (cb_user, cb_org), (agency_saas, ag_org)]:
            db.add(OrganizationMember(organization_id=o.id, user_id=u.id, role="owner"))

        def _make_partner(u: User, tag: str) -> AgencyPartner:
            app_row = AgencyPartnerApplication(
                id=uuid.uuid4(),
                application_reference=f"SP-2026-{tag}001",
                full_name=u.name or tag,
                business_email=u.email,
                phone_country_code="+91",
                phone_number="9876500001",
                country="India",
                business_name=f"Studio {tag}",
                business_type="Web Development Agency",
                city="Bengaluru",
                region="Karnataka",
                client_website_count="6-20",
                client_categories=["SaaS"],
                partnership_interests=["Earn commission"],
                business_description="Security retainers",
                submission_fingerprint=uuid.uuid4().hex,
                status="approved",
            )
            db.add(app_row)
            db.flush()
            p = AgencyPartner(
                id=uuid.uuid4(),
                partner_reference=f"PRT-2026-{tag}001",
                application_id=app_row.id,
                user_id=u.id,
                status="active",
                activated_at=now - timedelta(days=20),
            )
            db.add(p)
            db.flush()
            return p

        partner_a = _make_partner(pa_user, "A")
        partner_b = _make_partner(pb_user, "B")

        raw_tok, tok_hash = generate_referral_token_pair()
        ref_a = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference="REF-2026-A100",
            partner_id=partner_a.id,
            customer_business_name="Client A Org",
            customer_contact_name="Cust A",
            customer_email_normalized=ca_user.email,
            submitted_website_url="https://clienta.example",
            normalized_website_domain="clienta.example",
            relationship_description="Built web app",
            partner_consent_confirmed=True,
            status="approved",
            selected_organization_id=ca_org.id,
            customer_user_id=ca_user.id,
            expires_at=now + timedelta(days=14),
            customer_confirmed_at=now - timedelta(days=2),
        )
        db.add(ref_a)
        db.flush()
        attr_a = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=partner_a.id,
            referral_id=ref_a.id,
            organization_id=ca_org.id,
            customer_user_id=ca_user.id,
            attributed_at=now - timedelta(days=5),
            status="active",
        )
        db.add(attr_a)

        # Pending confirmation referral belonging to Partner A sent to ca@client.example
        ref_pend = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference="REF-2026-PEND1",
            partner_id=partner_a.id,
            customer_business_name="Client A Second Brand",
            customer_contact_name="Cust A",
            customer_email_normalized=ca_user.email,
            submitted_website_url="https://clienta2.example",
            normalized_website_domain="clienta2.example",
            relationship_description="Pending conf",
            partner_consent_confirmed=True,
            status="awaiting_customer_confirmation",
            expires_at=now + timedelta(days=10),
        )
        db.add(ref_pend)
        db.flush()
        conf_row = AgencyPartnerReferralConfirmation(
            id=uuid.uuid4(),
            referral_id=ref_pend.id,
            token_hash=tok_hash,
            invited_email_normalized=ca_user.email,
            status="pending",
            expires_at=now + timedelta(days=10),
        )
        db.add(conf_row)

        prof_a = AgencyPartnerPayoutProfile(
            id=uuid.uuid4(),
            profile_reference="PP-2026-A100",
            partner_id=partner_a.id,
            payout_method="upi",
            account_holder_name="Studio A LLP",
            country_code="IN",
            currency="inr",
            upi_id_encrypted=encrypt_payout_secret("studioa@okaxis"),
            upi_id_masked="st••••a@okaxis",
            verification_status="verified",
            is_default=True,
            is_active=True,
        )
        db.add(prof_a)

        tx_a = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ca_org.id,
            provider="razorpay",
            provider_payment_id="rzp_p1h_a1",
            amount=399900,
            gross_amount_minor=399900,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=399900,
            currency="inr",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc),
        )
        db.add(tx_a)
        db.flush()

        comm_a = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference="COM-2026-A100",
            partner_id=partner_a.id,
            attribution_id=attr_a.id,
            organization_id=ca_org.id,
            payment_transaction_id=tx_a.id,
            entry_type="first_payment",
            status="eligible",
            commission_rate_bps=5000,
            eligible_amount_minor=399900,
            commission_amount_minor=199950,
            currency="inr",
            created_at=datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc),
        )
        db.add(comm_a)
        db.commit()

        return {
            "admin_uid": adm.firebase_uid,
            "pa_uid": pa_user.firebase_uid,
            "pb_uid": pb_user.firebase_uid,
            "ca_uid": ca_user.firebase_uid,
            "cb_uid": cb_user.firebase_uid,
            "saas_ag_uid": agency_saas.firebase_uid,
            "pa_id": str(partner_a.id),
            "pb_id": str(partner_b.id),
            "ca_org_id": str(ca_org.id),
            "cb_org_id": str(cb_org.id),
            "ref_a_id": str(ref_a.id),
            "comm_a_id": str(comm_a.id),
            "tx_a_id": str(tx_a.id),
            "prof_a_id": str(prof_a.id),
            "raw_conf_token": raw_tok,
        }


# ---------------------------------------------------------------------------
# 1. Cross-Phase IDOR, Role & Token Replay Isolation
# ---------------------------------------------------------------------------


def test_cross_partner_idor_tampering_and_customer_org_isolation(isolated_sqlite):
    ctx = _seed_two_partners_sqlite()
    client = TestClient(app)

    # Create a payout for Partner A
    b_res = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
        },
    )
    assert b_res.status_code == 201
    payout_a_id = b_res.json()["payouts"][0]["id"]

    # Unauthenticated calls fail 401
    assert client.get("/api/v1/partner/me").status_code == 401
    assert client.get("/api/v1/partner/payouts").status_code == 401
    assert client.get("/api/v1/admin/partner-payouts").status_code == 401

    # Paid SaaS Agency role (User.role="agency") cannot touch partner or admin endpoints -> 403
    for path in ["/api/v1/partner/dashboard", "/api/v1/partner/referrals", "/api/v1/partner/commissions", "/api/v1/partner/payouts", "/api/v1/partner/payout-profile"]:
        assert client.get(path, headers=_auth(ctx["saas_ag_uid"])).status_code == 403
    assert client.get("/api/v1/admin/partner-payouts", headers=_auth(ctx["saas_ag_uid"])).status_code == 403

    # Partner B cannot access Partner A's referral, commission, profile, or payout -> 404
    assert client.get(f"/api/v1/partner/referrals/{ctx['ref_a_id']}", headers=_auth(ctx["pb_uid"])).status_code == 404
    assert client.get(f"/api/v1/partner/commissions/{ctx['comm_a_id']}", headers=_auth(ctx["pb_uid"])).status_code == 404
    assert client.get(f"/api/v1/partner/payouts/{payout_a_id}", headers=_auth(ctx["pb_uid"])).status_code == 404
    assert client.patch(
        f"/api/v1/partner/payout-profile/{ctx['prof_a_id']}",
        headers=_auth(ctx["pb_uid"]),
        json={"is_default": False},
    ).status_code == 404
    assert client.delete(
        f"/api/v1/partner/payout-profile/{ctx['prof_a_id']}",
        headers=_auth(ctx["pb_uid"]),
    ).status_code == 404

    # Extra-forbid blocks partner_id body tampering on partner creation endpoints
    tamper_ref = client.post(
        "/api/v1/partner/referrals",
        headers=_auth(ctx["pb_uid"]),
        json={
            "partner_id": ctx["pa_id"],
            "customer_business_name": "Evil Spoof",
            "customer_contact_name": "Mallory",
            "customer_email": "mallory@example.com",
            "submitted_website_url": "https://mallory.example",
            "relationship_description": "Spoofing attempt",
            "partner_consent_confirmed": True,
        },
    )
    assert tamper_ref.status_code == 422

    # Query-string partner_id injection on Partner B listing still returns ONLY Partner B records (0 items)
    pb_comms = client.get(f"/api/v1/partner/commissions?partner_id={ctx['pa_id']}", headers=_auth(ctx["pb_uid"]))
    assert pb_comms.status_code == 200
    assert pb_comms.json()["total"] == 0

    # Customer B (different email) cannot use Customer A's confirmation token -> 403 REFERRAL_EMAIL_MISMATCH
    wrong_email_confirm = client.post(
        "/api/v1/customer-referrals/confirm",
        headers=_auth(ctx["cb_uid"]),
        json={"token": ctx["raw_conf_token"], "organization_id": ctx["cb_org_id"]},
    )
    assert wrong_email_confirm.status_code == 403
    assert wrong_email_confirm.json()["detail"]["error"]["code"] == "REFERRAL_EMAIL_MISMATCH"

    # Customer A (matching email) CANNOT confirm referral onto Client B's organization -> 403 ORGANIZATION_ACCESS_DENIED
    cross_org_confirm = client.post(
        "/api/v1/customer-referrals/confirm",
        headers=_auth(ctx["ca_uid"]),
        json={"token": ctx["raw_conf_token"], "organization_id": ctx["cb_org_id"]},
    )
    assert cross_org_confirm.status_code == 403
    assert cross_org_confirm.json()["detail"]["error"]["code"] == "ORGANIZATION_ACCESS_DENIED"

    # Token single-use decline & replay check: first decline succeeds 200, replay returns 409
    d1 = client.post(
        "/api/v1/customer-referrals/decline",
        headers=_auth(ctx["ca_uid"]),
        json={"token": ctx["raw_conf_token"], "reason": "No relationship"},
    )
    assert d1.status_code == 200
    d2 = client.post(
        "/api/v1/customer-referrals/decline",
        headers=_auth(ctx["ca_uid"]),
        json={"token": ctx["raw_conf_token"]},
    )
    assert d2.status_code == 409


# ---------------------------------------------------------------------------
# 2. Financial Hardening: Dispute/Refund State Guards & Settled Preservation
# ---------------------------------------------------------------------------


def test_pre_settlement_dispute_blocks_payout_mark_paid_and_post_payout_preserves_settled(isolated_sqlite):
    ctx = _seed_two_partners_sqlite()
    client = TestClient(app)

    # Create batch and move to approved
    b = client.post(
        "/api/v1/admin/partner-payouts/batches",
        headers=_auth(ctx["admin_uid"], "admin"),
        json={
            "currency": "inr",
            "settlement_period_start": "2026-11-01T00:00:00Z",
            "settlement_period_end": "2026-11-30T23:59:59Z",
            "submit_for_review": True,
        },
    ).json()
    payout_id = b["payouts"][0]["id"]
    client.post(f"/api/v1/admin/partner-payouts/{payout_id}/approve", headers=_auth(ctx["admin_uid"], "admin"), json={"confirm_approval": True})

    # Draft/active payouts also lock credential updates on profile
    prof_patch = client.patch(
        f"/api/v1/partner/payout-profile/{ctx['prof_a_id']}",
        headers=_auth(ctx["pa_uid"]),
        json={"upi_id": "newspoof@okaxis"},
    )
    assert prof_patch.status_code == 409

    # Open dispute arrives BEFORE mark_paid -> commission moves to 'held' (saving pre_dispute_status='eligible')
    with TestingSyncSessionLocal() as db:
        disp_res = process_dispute_for_commission(
            db, payment_tx_id=uuid.UUID(ctx["tx_a_id"]), dispute_id="dp_pre_settle", dispute_status="open"
        )
        assert disp_res.outcome == "dispute_open_held"
        db.commit()

        # Verify reconciliation open-dispute detector returns repairs_applied cleanly if previously missed
        tx_row = db.get(PaymentTransaction, uuid.UUID(ctx["tx_a_id"]))
        comm_row = db.get(AgencyPartnerCommissionLedger, uuid.UUID(ctx["comm_a_id"]))
        assert comm_row.status == "held"

    # Attempt mark_paid while commission is 'held' / disputed MUST BE BLOCKED 409
    blocked_paid = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-BLOCKED-1",
            "paid_at": "2026-12-01T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 199950,
            "currency": "inr",
        },
    )
    assert blocked_paid.status_code == 409
    assert blocked_paid.json()["detail"]["error"]["code"] == "PAYOUT_COMMISSION_STATE_CHANGED"

    # Dispute won restores prior 'eligible' status cleanly -> mark_paid now succeeds
    with TestingSyncSessionLocal() as db:
        won_res = process_dispute_for_commission(
            db, payment_tx_id=uuid.UUID(ctx["tx_a_id"]), dispute_id="dp_pre_settle", dispute_status="won"
        )
        assert won_res.outcome == "dispute_won_released"
        db.commit()
        assert db.get(AgencyPartnerCommissionLedger, uuid.UUID(ctx["comm_a_id"])).status == "eligible"

    ok_paid = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-OK-2026",
            "paid_at": "2026-12-02T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 199950,
            "currency": "inr",
        },
    )
    assert ok_paid.status_code == 200

    # Wrong currency on idempotent replay must fail 409
    wrong_curr_replay = client.post(
        f"/api/v1/admin/partner-payouts/{payout_id}/mark-paid",
        headers=_auth(ctx["admin_uid"], "admin"),
        json={
            "external_payment_reference": "UTR-OK-2026",
            "paid_at": "2026-12-02T10:00:00Z",
            "external_payment_method": "upi",
            "confirmed_paid_amount_minor": 199950,
            "currency": "usd",
        },
    )
    assert wrong_curr_replay.status_code == 409

    # Profile remains locked for credential mutations even after payout is paid!
    paid_prof_patch = client.patch(
        f"/api/v1/partner/payout-profile/{ctx['prof_a_id']}",
        headers=_auth(ctx["pa_uid"]),
        json={"upi_id": "mutateafterpaid@okaxis"},
    )
    assert paid_prof_patch.status_code == 409

    # Post-payout full refund MUST NOT erase 'settled' status of historical commission
    with TestingSyncSessionLocal() as db:
        rev_res = process_refund_for_commission(
            db,
            payment_tx_id=uuid.UUID(ctx["tx_a_id"]),
            refund_id="ref_post_payout_1",
            incremental_refund_minor=399900,
        )
        assert rev_res.created is True
        assert rev_res.entry.requires_admin_review is True
        db.commit()
        orig = db.get(AgencyPartnerCommissionLedger, uuid.UUID(ctx["comm_a_id"]))
        assert orig.status == "settled"
        assert orig.requires_admin_review is True

    # Open dispute reconciliation repair count test
    with TestingSyncSessionLocal() as db:
        tx_row = db.get(PaymentTransaction, uuid.UUID(ctx["tx_a_id"]))
        tx_row.dispute_id = "dp_rec_1"
        tx_row.dispute_status = "open"
        comm_row = db.get(AgencyPartnerCommissionLedger, uuid.UUID(ctx["comm_a_id"]))
        comm_row.requires_admin_review = False
        db.commit()

        rec = run_commission_reconciliation_sync(db, dry_run=False, commit=True)
        assert rec["missing_dispute_actions_detected"] == 1
        assert rec["repairs_applied"] == 1


# ---------------------------------------------------------------------------
# 3. Real Local PostgreSQL Concurrency Tests (First-Payment & Settlement Batch)
# ---------------------------------------------------------------------------


def test_real_postgresql_concurrent_first_payment_and_batch_creation(monkeypatch):
    def _mock_dispatch_email(db, **kwargs):
        return _DummyDispatchResult(uuid.uuid4(), "queued")

    monkeypatch.setattr(EmailDispatchService, "dispatch_email", staticmethod(_mock_dispatch_email))
    tag = f"p1h_{uuid.uuid4().hex[:8]}"
    now = datetime.now(timezone.utc)
    period_start = datetime(2025, 1, 1, 0, 0, tzinfo=timezone.utc)
    period_end = datetime(2025, 1, 31, 23, 59, 59, tzinfo=timezone.utc)
    earned_ts = datetime(2025, 1, 15, 12, 0, tzinfo=timezone.utc)

    created_ids: Dict[str, Any] = {}

    try:
        with Session(pg_sync_engine) as db:
            p_user = User(id=uuid.uuid4(), firebase_uid=f"{tag}_part", email=f"{tag}_part@example.com", name="PG Part", role="user", is_active=True)
            c_user = User(id=uuid.uuid4(), firebase_uid=f"{tag}_cust", email=f"{tag}_cust@example.com", name="PG Cust", role="user", is_active=True)
            a_user = User(id=uuid.uuid4(), firebase_uid=f"{tag}_adm", email=f"{tag}_adm@example.com", name="PG Adm", role="admin", is_active=True)
            db.add_all([p_user, c_user, a_user])
            db.flush()

            p_org = Organization(id=uuid.uuid4(), name=f"{tag} Partner Org", type="personal", owner_id=p_user.id)
            c_org = Organization(id=uuid.uuid4(), name=f"{tag} Client Org", type="team", owner_id=c_user.id)
            a_org = Organization(id=uuid.uuid4(), name=f"{tag} Admin Org", type="personal", owner_id=a_user.id)
            db.add_all([p_org, c_org, a_org])
            db.flush()

            db.add_all([
                OrganizationMember(organization_id=p_org.id, user_id=p_user.id, role="owner"),
                OrganizationMember(organization_id=c_org.id, user_id=c_user.id, role="owner"),
                OrganizationMember(organization_id=a_org.id, user_id=a_user.id, role="owner"),
                Subscription(id=uuid.uuid4(), organization_id=c_org.id, provider="dodo", plan="pro", status="active", currency="usd", billing_interval="month", amount_cents=4900),
            ])

            app_row = AgencyPartnerApplication(
                id=uuid.uuid4(),
                application_reference=f"SP-2026-{tag[:8].upper()}",
                full_name="PG Partner",
                business_email=p_user.email,
                phone_country_code="+1",
                phone_number="4155550100",
                country="United States",
                business_name=f"PG Studio {tag}",
                business_type="Web Development Agency",
                city="Austin",
                region="Texas",
                client_website_count="1-5",
                client_categories=["SaaS"],
                partnership_interests=["Earn commission"],
                business_description="PG concurrency test",
                submission_fingerprint=uuid.uuid4().hex,
                status="approved",
            )
            db.add(app_row)
            db.flush()

            partner = AgencyPartner(
                id=uuid.uuid4(),
                partner_reference=f"PRT-2026-{tag[:8].upper()}",
                application_id=app_row.id,
                user_id=p_user.id,
                status="active",
                activated_at=now - timedelta(days=30),
            )
            db.add(partner)
            db.flush()

            ref = AgencyPartnerReferral(
                id=uuid.uuid4(),
                referral_reference=f"REF-2026-{tag[:8].upper()}",
                partner_id=partner.id,
                customer_business_name="PG Client Org",
                customer_contact_name="PG Cust",
                customer_email_normalized=c_user.email,
                submitted_website_url="https://pgclient.example",
                normalized_website_domain="pgclient.example",
                relationship_description="PG concurrency",
                partner_consent_confirmed=True,
                status="approved",
                selected_organization_id=c_org.id,
                customer_user_id=c_user.id,
                expires_at=now + timedelta(days=10),
                customer_confirmed_at=earned_ts - timedelta(days=2),
            )
            db.add(ref)
            db.flush()

            attr = AgencyPartnerAttribution(
                id=uuid.uuid4(),
                partner_id=partner.id,
                referral_id=ref.id,
                organization_id=c_org.id,
                customer_user_id=c_user.id,
                attributed_at=earned_ts - timedelta(days=1),
                status="active",
            )
            db.add(attr)

            prof = AgencyPartnerPayoutProfile(
                id=uuid.uuid4(),
                profile_reference=f"PP-{tag[:8].upper()}",
                partner_id=partner.id,
                payout_method="bank_transfer",
                account_holder_name="PG Studio LLC",
                country_code="US",
                currency="usd",
                bank_name="Chase",
                account_type="business",
                account_number_encrypted="v1:mock-pg-concurrency-test-ciphertext",
                account_number_last4="9988",
                routing_number_encrypted="v1:mock-pg-routing",
                routing_last4="0021",
                verification_status="verified",
                is_default=True,
                is_active=True,
            )
            db.add(prof)

            tx1 = PaymentTransaction(
                id=uuid.uuid4(),
                organization_id=c_org.id,
                provider="dodo",
                provider_payment_id=f"{tag}_tx1",
                amount=4900,
                gross_amount_minor=4900,
                tax_amount_minor=0,
                net_amount_minor=4900,
                currency="usd",
                status="succeeded",
                plan="pro",
                billing_interval="month",
                payment_succeeded_at=earned_ts,
            )
            tx2 = PaymentTransaction(
                id=uuid.uuid4(),
                organization_id=c_org.id,
                provider="dodo",
                provider_payment_id=f"{tag}_tx2",
                amount=4900,
                gross_amount_minor=4900,
                tax_amount_minor=0,
                net_amount_minor=4900,
                currency="usd",
                status="succeeded",
                plan="pro",
                billing_interval="month",
                payment_succeeded_at=earned_ts + timedelta(seconds=1),
            )
            db.add_all([tx1, tx2])
            db.commit()

            created_ids = {
                "user_ids": [p_user.id, c_user.id, a_user.id],
                "org_ids": [p_org.id, c_org.id, a_org.id],
                "app_id": app_row.id,
                "partner_id": partner.id,
                "attr_id": attr.id,
                "admin_user": a_user,
                "admin_org_id": a_org.id,
                "tx1_id": tx1.id,
                "tx2_id": tx2.id,
            }

        # A. Concurrent first-payment race against local PostgreSQL
        def _worker_comm(tx_id: uuid.UUID) -> str:
            with Session(pg_sync_engine) as s:
                res = process_payment_transaction_for_commission(s, payment_tx_id=tx_id)
                s.commit()
                return res.entry.entry_type if res.entry else res.outcome

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_worker_comm, created_ids["tx1_id"])
            f2 = pool.submit(_worker_comm, created_ids["tx2_id"])
            outcomes = sorted([f1.result(), f2.result()])

        assert outcomes == ["first_payment", "recurring_payment"], f"Unexpected concurrent outcomes: {outcomes}"

        # Mark commissions eligible inside the test 2025-01 window and run concurrent batch creation
        with pg_sync_engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE agency_partner_commission_ledger "
                    "SET status = 'eligible', created_at = :ts, hold_until = :hold_ts "
                    "WHERE partner_id = :pid"
                ),
                {"ts": earned_ts, "hold_ts": earned_ts + timedelta(days=14), "pid": created_ids["partner_id"]},
            )

        async def _concurrent_batches():
            payload = AdminPartnerPayoutBatchCreateRequest(
                currency="usd",
                settlement_period_start=period_start,
                settlement_period_end=period_end,
                submit_for_review=True,
                notes=f"Concurrent PG test {tag}",
            )
            with Session(pg_sync_engine) as s:
                adm_obj = s.get(User, created_ids["admin_user"].id)

            local_pg_async_engine = create_async_engine(settings.DATABASE_URL, echo=False)
            LocalPgAsyncSession = async_sessionmaker(
                bind=local_pg_async_engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autocommit=False,
                autoflush=False,
            )

            async def _attempt():
                async with LocalPgAsyncSession() as adb:
                    try:
                        res = await create_payout_batch_async(
                            adb,
                            admin_user=adm_obj,
                            admin_org_id=created_ids["admin_org_id"],
                            payload=payload,
                        )
                        return ("created", res["batch"]["id"])
                    except Exception as exc:
                        await adb.rollback()
                        return ("conflict", type(exc).__name__)

            try:
                return await asyncio.gather(_attempt(), _attempt())
            finally:
                await local_pg_async_engine.dispose()

        batch_outcomes = asyncio.run(_concurrent_batches())
        created_batches = [x for x in batch_outcomes if x[0] == "created"]
        rejected_batches = [x for x in batch_outcomes if x[0] == "conflict"]
        assert len(created_batches) == 1, f"Expected strictly 1 batch, got {batch_outcomes}"
        assert len(rejected_batches) == 1, f"Expected 1 concurrent conflict, got {batch_outcomes}"

        # Verify strictly 1 payout & 2 active payout items (no duplicate/orphan items)
        with pg_sync_engine.connect() as conn:
            p_cnt = conn.execute(
                text("SELECT count(*) FROM agency_partner_payouts WHERE partner_id = :pid"),
                {"pid": created_ids["partner_id"]},
            ).scalar_one()
            item_cnt = conn.execute(
                text(
                    "SELECT count(*) FROM agency_partner_payout_items i "
                    "JOIN agency_partner_payouts p ON p.id = i.payout_id "
                    "WHERE p.partner_id = :pid"
                ),
                {"pid": created_ids["partner_id"]},
            ).scalar_one()
            assert p_cnt == 1
            assert item_cnt == 2

    finally:
        if created_ids:
            with pg_sync_engine.begin() as conn:
                pid = created_ids["partner_id"]
                payout_rows = conn.execute(
                    text("SELECT id, batch_id FROM agency_partner_payouts WHERE partner_id = :pid"),
                    {"pid": pid},
                ).fetchall()
                p_ids = [r[0] for r in payout_rows]
                b_ids = list({r[1] for r in payout_rows if r[1]})
                if p_ids:
                    conn.execute(text("DELETE FROM agency_partner_payout_items WHERE payout_id = ANY(:ids)"), {"ids": p_ids})
                    conn.execute(text("DELETE FROM agency_partner_payouts WHERE id = ANY(:ids)"), {"ids": p_ids})
                if b_ids:
                    conn.execute(text("DELETE FROM agency_partner_payout_batches WHERE id = ANY(:ids)"), {"ids": b_ids})
                conn.execute(text("DELETE FROM agency_partner_payout_profiles WHERE partner_id = :pid"), {"pid": pid})
                conn.execute(text("DELETE FROM agency_partner_commission_ledger WHERE partner_id = :pid"), {"pid": pid})
                conn.execute(text("DELETE FROM agency_partner_attributions WHERE partner_id = :pid"), {"pid": pid})
                conn.execute(text("DELETE FROM agency_partner_referrals WHERE partner_id = :pid"), {"pid": pid})
                conn.execute(text("DELETE FROM agency_partners WHERE id = :pid"), {"pid": pid})
                conn.execute(text("DELETE FROM agency_partner_applications WHERE id = :aid"), {"aid": created_ids["app_id"]})
                conn.execute(text("DELETE FROM payment_transactions WHERE organization_id = ANY(:oids)"), {"oids": created_ids["org_ids"]})
                conn.execute(text("DELETE FROM subscriptions WHERE organization_id = ANY(:oids)"), {"oids": created_ids["org_ids"]})
                conn.execute(text("DELETE FROM organization_members WHERE organization_id = ANY(:oids)"), {"oids": created_ids["org_ids"]})
                conn.execute(text("DELETE FROM audit_logs WHERE organization_id = ANY(:oids) OR user_id = ANY(:uids)"), {"oids": created_ids["org_ids"], "uids": created_ids["user_ids"]})
                conn.execute(text("DELETE FROM organizations WHERE id = ANY(:oids)"), {"oids": created_ids["org_ids"]})
                conn.execute(text("DELETE FROM users WHERE id = ANY(:uids)"), {"uids": created_ids["user_ids"]})
