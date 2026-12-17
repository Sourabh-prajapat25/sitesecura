"""
SiteSecura — Phase 1R Commission Hold (14 Days UTC) & Currency Minimum Threshold
(INR ₹1,000 / USD $25) Comprehensive Policy, Boundary, Celery & PostgreSQL 16 Concurrency Suite.

Safety Guarantees:
- Operates strictly on isolated PostgreSQL database `scanly_test_phase1q` (asserts DB != `scanly`).
- Never calls production payment gateways, never sends real emails (FakeEmailProvider),
  never mutates live `.env` or production database.
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import sys
from types import SimpleNamespace
import uuid
from urllib.parse import urlparse, urlunparse

import psycopg2
import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import Settings, settings  # noqa: E402
import app.core.payout_crypto as payout_crypto_module  # noqa: E402
import app.core.rate_limit as rate_limit_module  # noqa: E402
from app.core.rate_limit import _memory_rate_limits  # noqa: E402
import app.db.session as session_module  # noqa: E402
from app.models.billing import PaymentTransaction, Subscription  # noqa: E402
from app.models.partner import (  # noqa: E402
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
from app.models.user import Organization, OrganizationMember, User  # noqa: E402
from app.services.email_providers import FakeEmailProvider, set_email_provider  # noqa: E402
import app.services.partner_account_service as partner_account_module  # noqa: E402
from app.services.partner_account_service import get_admin_partner_program_settings  # noqa: E402
import app.services.partner_commission_service as partner_comm_module  # noqa: E402
from app.services.partner_commission_service import (  # noqa: E402
    get_partner_commission_summary_async,
    process_dispute_for_commission,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
    promote_commission_entries_eligible_admin,
    promote_due_held_commissions_sync,
)
import app.services.partner_payout_service as partner_payout_module  # noqa: E402
from app.services.partner_payout_service import (  # noqa: E402
    create_payout_batch_async,
    get_partner_payout_summary_async,
    preview_payout_batch_async,
    transition_payout_status_async,
)
from app.services.partner_payout_reconciliation_service import run_payout_reconciliation_async  # noqa: E402
from app.tasks.celery_app import celery_app  # noqa: E402
import app.tasks.worker as worker_module  # noqa: E402

TEST_PG_DB_NAME = "scanly_test_phase1q"
TEST_FERNET_KEY = Fernet.generate_key().decode("ascii")


def _build_test_pg_urls() -> tuple[str, str]:
    parsed = urlparse(settings.DATABASE_URL.replace("+asyncpg", ""))
    assert parsed.hostname, "Expected Postgres host in DATABASE_URL"
    live_db = parsed.path.lstrip("/")
    assert live_db != TEST_PG_DB_NAME, "Safety guard: must not target live DB"
    sync_url = urlunparse(parsed._replace(scheme="postgresql+psycopg2", path=f"/{TEST_PG_DB_NAME}"))
    async_url = urlunparse(parsed._replace(scheme="postgresql+asyncpg", path=f"/{TEST_PG_DB_NAME}"))
    return sync_url, async_url


SYNC_PG_URL, ASYNC_PG_URL = _build_test_pg_urls()
pg_sync_engine = create_engine(SYNC_PG_URL, pool_pre_ping=True, pool_size=8, max_overflow=8)
PgSyncSessionLocal = sessionmaker(bind=pg_sync_engine, autocommit=False, autoflush=False)


def _new_pg_async_session_factory():
    eng = create_async_engine(ASYNC_PG_URL, pool_pre_ping=True, pool_size=6, max_overflow=6)
    return eng, async_sessionmaker(eng, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="module", autouse=True)
def _verify_pg_db_ready():
    parsed = urlparse(SYNC_PG_URL)
    conn = psycopg2.connect(
        host=parsed.hostname,
        port=parsed.port or 5432,
        user=parsed.username,
        password=parsed.password,
        dbname=TEST_PG_DB_NAME,
    )
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT version_num FROM alembic_version LIMIT 1")
            row = cur.fetchone()
            assert row is not None, "Expected isolated PG test DB migrated to Alembic head"
    finally:
        conn.close()
    yield
    pg_sync_engine.dispose()


def _truncate_partner_tables():
    tables = [
        "agency_partner_payout_items",
        "agency_partner_payouts",
        "agency_partner_payout_batches",
        "agency_partner_commission_ledger",
        "agency_partner_payout_profiles",
        "agency_partner_attributions",
        "agency_partner_referral_confirmations",
        "agency_partner_referrals",
        "agency_partner_invitations",
        "agency_partners",
        "agency_partner_applications",
        "payment_transactions",
        "subscriptions",
        "audit_logs",
        "organization_members",
        "organizations",
        "users",
    ]
    with pg_sync_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {', '.join(tables)} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def _isolate_phase1r(monkeypatch):
    _memory_rate_limits.clear()

    async def _no_redis():
        raise ConnectionError("Isolated PG test rate limiter")

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _no_redis)
    monkeypatch.setattr(settings, "DATABASE_URL", ASYNC_PG_URL)
    monkeypatch.setattr(session_module, "SyncSessionLocal", PgSyncSessionLocal)
    monkeypatch.setattr(session_module, "get_sync_db", lambda: PgSyncSessionLocal())
    for mod in (partner_account_module, partner_comm_module, partner_payout_module, worker_module):
        if hasattr(mod, "get_sync_db"):
            monkeypatch.setattr(mod, "get_sync_db", lambda: PgSyncSessionLocal())
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", 100000)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", 2500)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE", True)
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None

    _truncate_partner_tables()
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)
    _memory_rate_limits.clear()
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None


def _seed_partner_and_org(*, partner_status: str = "active", currency: str = "inr") -> dict:
    with PgSyncSessionLocal() as db:
        admin_id = uuid.uuid4()
        partner_user_id = uuid.uuid4()
        cust_user_id = uuid.uuid4()
        cust_org_id = uuid.uuid4()
        app_id = uuid.uuid4()
        partner_id = uuid.uuid4()
        ref_id = uuid.uuid4()
        attr_id = uuid.uuid4()
        sub_id = uuid.uuid4()
        profile_id = uuid.uuid4()

        admin_org_id = uuid.uuid4()
        p_org_id = uuid.uuid4()

        admin_u = User(
            id=admin_id,
            firebase_uid=f"adm-{admin_id.hex[:8]}",
            email=f"adm-{admin_id.hex[:8]}@sitesecura.test",
            name="Finance Admin",
            role="admin",
            is_active=True,
        )
        partner_u = User(
            id=partner_user_id,
            firebase_uid=f"ptr-{partner_user_id.hex[:8]}",
            email=f"ptr-{partner_user_id.hex[:8]}@agency.test",
            name="Agency Partner",
            role="free",
            is_active=True,
        )
        cust_u = User(
            id=cust_user_id,
            firebase_uid=f"cst-{cust_user_id.hex[:8]}",
            email=f"cst-{cust_user_id.hex[:8]}@client.test",
            name="Client Owner",
            role="free",
            is_active=True,
        )
        admin_org = Organization(id=admin_org_id, name="Admin Org 1R", owner_id=admin_id, type="personal")
        p_org = Organization(id=p_org_id, name="Partner Org 1R", owner_id=partner_user_id, type="personal")
        org = Organization(id=cust_org_id, name="Client Org Phase 1R", owner_id=cust_user_id, type="team")
        db.add_all([admin_u, partner_u, cust_u, admin_org, p_org, org])
        db.flush()
        db.add_all([
            OrganizationMember(organization_id=admin_org_id, user_id=admin_id, role="owner"),
            OrganizationMember(organization_id=p_org_id, user_id=partner_user_id, role="owner"),
            OrganizationMember(organization_id=cust_org_id, user_id=cust_user_id, role="owner"),
        ])

        app_row = AgencyPartnerApplication(
            id=app_id,
            application_reference=f"SP-1R-{app_id.hex[:8].upper()}",
            full_name="Partner Lead",
            business_email=partner_u.email,
            phone_country_code="+91",
            phone_number="9876543210",
            business_name="Studio 1R",
            business_type="Web Development Agency",
            country="India" if currency == "inr" else "United States",
            city="Bengaluru" if currency == "inr" else "Austin",
            region="KA" if currency == "inr" else "TX",
            client_website_count="6-20",
            client_categories=["SaaS"],
            partnership_interests=["Refer clients"],
            submission_fingerprint=uuid.uuid4().hex,
            status="approved",
        )
        db.add(app_row)
        db.flush()

        partner = AgencyPartner(
            id=partner_id,
            partner_reference=f"PART-1R-{partner_id.hex[:8].upper()}",
            application_id=app_id,
            user_id=partner_user_id,
            status=partner_status,
            activated_at=datetime.now(timezone.utc) - timedelta(days=40),
        )
        db.add(partner)
        db.flush()

        referral = AgencyPartnerReferral(
            id=ref_id,
            referral_reference=f"REF-1R-{ref_id.hex[:8].upper()}",
            partner_id=partner_id,
            customer_business_name="Client Org Phase 1R",
            customer_contact_name="Client Owner",
            customer_email_normalized=cust_u.email,
            submitted_website_url="https://client1r.example.com",
            normalized_website_domain="client1r.example.com",
            partner_consent_confirmed=True,
            customer_user_id=cust_user_id,
            selected_organization_id=cust_org_id,
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.add(referral)
        db.flush()

        attribution = AgencyPartnerAttribution(
            id=attr_id,
            referral_id=ref_id,
            partner_id=partner_id,
            customer_user_id=cust_user_id,
            organization_id=cust_org_id,
            status="active",
            attributed_at=datetime.now(timezone.utc) - timedelta(days=30),
        )
        sub = Subscription(
            id=sub_id,
            organization_id=cust_org_id,
            provider="razorpay" if currency == "inr" else "dodo",
            provider_subscription_id=f"sub_1r_{sub_id.hex[:8]}",
            plan="pro",
            billing_interval="month",
            status="active",
        )
        profile = AgencyPartnerPayoutProfile(
            id=profile_id,
            profile_reference=f"PPROF-1R-{profile_id.hex[:8].upper()}",
            partner_id=partner_id,
            payout_method="upi" if currency == "inr" else "bank_transfer",
            account_holder_name="Studio 1R",
            country_code="IN" if currency == "inr" else "US",
            currency=currency,
            upi_id_encrypted="enc_dummy_upi" if currency == "inr" else None,
            upi_id_masked="1r***@oksbi" if currency == "inr" else None,
            bank_name="US Test Bank" if currency == "usd" else None,
            account_type="business" if currency == "usd" else None,
            account_number_encrypted="enc_dummy_acct" if currency == "usd" else None,
            account_number_last4="5678" if currency == "usd" else None,
            routing_number_encrypted="enc_dummy_rtn" if currency == "usd" else None,
            routing_last4="0123" if currency == "usd" else None,
            is_default=True,
            is_active=True,
            verification_status="verified",
            verified_at=datetime.now(timezone.utc),
        )
        db.add_all([attribution, sub, profile])
        db.commit()
        return {
            "admin_id": admin_id,
            "partner_id": partner_id,
            "partner_user_id": partner_user_id,
            "cust_org_id": cust_org_id,
            "attribution_id": attr_id,
            "sub_id": sub_id,
            "profile_id": profile_id,
        }


# ---------------------------------------------------------------------------
# 1. Configuration Defaults, Validators & Isolated Validation
# ---------------------------------------------------------------------------


def test_phase1r_defaults_and_validators():
    fresh = Settings.create_isolated(ENVIRONMENT="test")
    assert fresh.PARTNER_COMMISSION_HOLD_DAYS == 14
    assert fresh.PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE == 100000
    assert fresh.PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS == 2500

    # Valid boundary accepts 1..365 for hold days and >0 up to cap for thresholds
    assert fresh.get_valid_partner_commission_hold_days() == 14
    assert fresh.get_valid_partner_payout_threshold_minor("inr") == 100000
    assert fresh.get_valid_partner_payout_threshold_minor("usd") == 2500

    # Reject bool, 0, negative, string-bool, and overly large values in Settings validators
    for bad_hold in (True, False, 0, -1, 366, "bad"):
        with pytest.raises(ValueError):
            Settings.create_isolated(ENVIRONMENT="test", PARTNER_COMMISSION_HOLD_DAYS=bad_hold)

    for bad_inr in (True, False, 0, -100, 100_000_001, "invalid"):
        with pytest.raises(ValueError):
            Settings.create_isolated(ENVIRONMENT="test", PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE=bad_inr)

    for bad_usd in (True, False, 0, -25, 1_000_001, "invalid"):
        with pytest.raises(ValueError):
            Settings.create_isolated(ENVIRONMENT="test", PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS=bad_usd)

    # Admin settings API service reflects active defaults accurately
    admin_cfg = get_admin_partner_program_settings()
    assert admin_cfg.commission_hold_days == 14
    assert admin_cfg.payout_min_threshold_inr_paise == 100000
    assert admin_cfg.payout_min_threshold_usd_cents == 2500
    assert any("14 days" in n for n in admin_cfg.policy_notes)
    assert any("1,000.00" in n for n in admin_cfg.policy_notes)


# ---------------------------------------------------------------------------
# 2. 14-Day Hold Policy, UTC Boundaries, Admin Blocking & Fail-Closed Config
# ---------------------------------------------------------------------------


def test_phase1r_14day_hold_creation_utc_boundaries_and_admin_blocking(monkeypatch):
    ctx = _seed_partner_and_org(currency="inr")

    with PgSyncSessionLocal() as db:
        tx = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["cust_org_id"],
            provider="razorpay",
            provider_payment_id="pay_1r_hold_1",
            amount=399900,
            gross_amount_minor=399900,
            tax_amount_minor=0,
            net_amount_minor=399900,
            currency="inr",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=datetime.now(timezone.utc),
        )
        db.add(tx)
        db.flush()

        res = process_payment_transaction_for_commission(db, payment_tx_id=tx.id)
        db.commit()
        assert res.created is True
        entry = res.entry
        assert entry is not None
        assert entry.status == "held"
        assert entry.hold_until is not None
        assert entry.created_at is not None
        assert (entry.hold_until - entry.created_at) == timedelta(days=14)
        entry_id = entry.id
        exact_hold_until = entry.hold_until

    # -1 second before UTC hold expiry: NOT promoted
    with PgSyncSessionLocal() as db:
        before_res = promote_due_held_commissions_sync(
            db, now_utc=exact_hold_until - timedelta(seconds=1)
        )
        assert before_res["promoted_count"] == 0
        assert db.get(AgencyPartnerCommissionLedger, entry_id).status == "held"

    # Admin early promotion while hold_until > now: skipped (cannot bypass 14-day hold)
    async def _early_admin():
        eng, sf = _new_pg_async_session_factory()
        try:
            async with sf() as db:
                adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                return await promote_commission_entries_eligible_admin(
                    db, admin_user=adm, admin_org_id=None, reason="Attempt premature release", entry_ids=[entry_id]
                )
        finally:
            await eng.dispose()

    early_admin_res = asyncio.run(_early_admin())
    assert early_admin_res["promoted_count"] == 0
    assert early_admin_res["skipped_count"] == 1

    # Invalid runtime config values fail closed in promotion helper
    for bad in (None, False, 0, -5, 400):
        monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", bad)
        with PgSyncSessionLocal() as db:
            bad_res = promote_due_held_commissions_sync(db, now_utc=exact_hold_until + timedelta(days=1))
            assert bad_res["promoted_count"] == 0
            assert "fail-closed" in bad_res["reason"]

    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)

    # Requires-admin-review entry stays blocked even after 14-day hold expires
    ctx_susp = _seed_partner_and_org(partner_status="suspended", currency="inr")
    with PgSyncSessionLocal() as db:
        tx_s = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx_susp["cust_org_id"],
            provider="razorpay",
            provider_payment_id="pay_1r_susp_1",
            amount=399900,
            gross_amount_minor=399900,
            tax_amount_minor=0,
            net_amount_minor=399900,
            currency="inr",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=datetime.now(timezone.utc),
        )
        db.add(tx_s)
        db.flush()
        susp_res = process_payment_transaction_for_commission(db, payment_tx_id=tx_s.id)
        db.commit()
        assert susp_res.entry.requires_admin_review is True
        susp_entry_id = susp_res.entry.id

    # Exactly at hold_until (`==`): active non-review entry promotes cleanly; suspended review entry remains held
    with PgSyncSessionLocal() as db:
        eq_res = promote_due_held_commissions_sync(db, now_utc=exact_hold_until)
        assert eq_res["promoted_count"] == 1
        assert entry_id in eq_res["promoted_entry_ids"]
        assert db.get(AgencyPartnerCommissionLedger, entry_id).status == "eligible"

    with PgSyncSessionLocal() as db:
        after_susp = promote_due_held_commissions_sync(
            db, now_utc=exact_hold_until + timedelta(days=30)
        )
        assert after_susp["promoted_count"] == 0
        assert db.get(AgencyPartnerCommissionLedger, susp_entry_id).status == "held"


# ---------------------------------------------------------------------------
# 3. Celery Beat Schedule & Task Execution Idempotency
# ---------------------------------------------------------------------------


def test_phase1r_celery_beat_and_task_execution():
    schedule = celery_app.conf.beat_schedule or {}
    assert "partner-commission-hold-promoter" in schedule
    assert schedule["partner-commission-hold-promoter"]["task"] == "app.tasks.worker.promote_due_held_partner_commissions_task"

    ctx = _seed_partner_and_org(currency="inr")
    due_id = uuid.uuid4()
    not_due_id = uuid.uuid4()
    now_utc = datetime.now(timezone.utc)

    with PgSyncSessionLocal() as db:
        db.add_all([
            AgencyPartnerCommissionLedger(
                id=due_id,
                entry_reference=f"COM-1R-DUE-{due_id.hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["cust_org_id"],
                entry_type="first_payment",
                status="held",
                commission_rate_bps=5000,
                eligible_amount_minor=250000,
                commission_amount_minor=125000,
                currency="inr",
                hold_until=now_utc - timedelta(seconds=1),
                created_at=now_utc - timedelta(days=14, seconds=1),
            ),
            AgencyPartnerCommissionLedger(
                id=not_due_id,
                entry_reference=f"COM-1R-FUT-{not_due_id.hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["cust_org_id"],
                entry_type="recurring_payment",
                status="held",
                commission_rate_bps=2000,
                eligible_amount_minor=250000,
                commission_amount_minor=50000,
                currency="inr",
                hold_until=now_utc + timedelta(days=1),
                created_at=now_utc - timedelta(days=13),
            ),
        ])
        db.commit()

    first_run = worker_module.promote_due_held_partner_commissions_task()
    assert first_run["promoted_count"] == 1
    assert first_run["reason"] == "completed"

    # Re-running the Celery task immediately is a safe idempotent no-op
    second_run = worker_module.promote_due_held_partner_commissions_task()
    assert second_run["promoted_count"] == 0

    with PgSyncSessionLocal() as db:
        assert db.get(AgencyPartnerCommissionLedger, due_id).status == "eligible"
        assert db.get(AgencyPartnerCommissionLedger, not_due_id).status == "held"


# ---------------------------------------------------------------------------
# 4. Refunds & Chargebacks Before Hold Expiry
# ---------------------------------------------------------------------------


def test_phase1r_refund_and_chargeback_before_hold_expiry():
    ctx = _seed_partner_and_org(currency="inr")
    now_utc = datetime.now(timezone.utc)

    with PgSyncSessionLocal() as db:
        # tx_full: ₹4,000 -> ₹2,000 commission -> full refund before 14d -> never promoted
        tx_full = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["cust_org_id"],
            provider="razorpay",
            provider_payment_id="pay_1r_full_ref",
            amount=400000,
            gross_amount_minor=400000,
            tax_amount_minor=0,
            net_amount_minor=400000,
            currency="inr",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=now_utc,
        )
        # tx_part: ₹10,000 -> 20% recurring = ₹2,000 -> 25% partial refund (-₹500) -> net ₹1,500 >= ₹1,000 threshold!
        tx_part = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["cust_org_id"],
            provider="razorpay",
            provider_payment_id="pay_1r_part_ref",
            amount=1000000,
            gross_amount_minor=1000000,
            tax_amount_minor=0,
            net_amount_minor=1000000,
            currency="inr",
            status="succeeded",
            plan="agency",
            payment_succeeded_at=now_utc,
        )
        # tx_cb: ₹4,000 -> ₹800 recurring commission -> confirmed chargeback before expiry
        tx_cb = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["cust_org_id"],
            provider="razorpay",
            provider_payment_id="pay_1r_cb",
            amount=400000,
            gross_amount_minor=400000,
            tax_amount_minor=0,
            net_amount_minor=400000,
            currency="inr",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=now_utc,
        )
        db.add_all([tx_full, tx_part, tx_cb])
        db.flush()

        c_full = process_payment_transaction_for_commission(db, payment_tx_id=tx_full.id).entry
        c_part = process_payment_transaction_for_commission(db, payment_tx_id=tx_part.id).entry
        c_cb = process_payment_transaction_for_commission(db, payment_tx_id=tx_cb.id).entry
        assert c_full.status == "held" and c_part.status == "held" and c_cb.status == "held"

        tx_full.status = "refunded"
        tx_full.refund_amount = 400000
        process_refund_for_commission(
            db,
            payment_tx_id=tx_full.id,
            refund_id="rfnd_full_1r",
            incremental_refund_minor=400000,
            reason="Full refund during 14d hold",
        )

        tx_part.status = "partially_refunded"
        tx_part.refund_amount = 250000
        process_refund_for_commission(
            db,
            payment_tx_id=tx_part.id,
            refund_id="rfnd_part_1r",
            incremental_refund_minor=250000,
            reason="25% partial refund during 14d hold",
        )

        tx_cb.dispute_status = "lost"
        process_dispute_for_commission(
            db,
            payment_tx_id=tx_cb.id,
            dispute_id="disp_lost_1r",
            dispute_status="lost",
        )
        db.commit()
        full_id, part_id, cb_id = c_full.id, c_part.id, c_cb.id

    # Before 14 days elapse: preview excludes partial refund entry because hold_until is still future
    async def _preview_window(end_dt: datetime):
        eng, sf = _new_pg_async_session_factory()
        try:
            async with sf() as db:
                return await preview_payout_batch_async(
                    db,
                    payload=SimpleNamespace(
                        currency="inr",
                        settlement_period_start=now_utc - timedelta(days=1),
                        settlement_period_end=end_dt,
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                    ),
                )
        finally:
            await eng.dispose()

    pre_expiry_preview = asyncio.run(_preview_window(now_utc + timedelta(days=1)))
    assert pre_expiry_preview["eligible_partner_count"] == 0
    assert any(x["reason_code"] == "future_hold_until" for x in pre_expiry_preview["excluded_items"])

    # Fast-forward created_at / hold_until past 14 days on adjusted entry cleanly to test post-expiry net payout
    with PgSyncSessionLocal() as db:
        db.execute(
            text(
                "UPDATE agency_partner_commission_ledger "
                "SET hold_until = :expired "
                "WHERE hold_until IS NOT NULL"
            ),
            {"expired": now_utc - timedelta(seconds=5)},
        )
        db.commit()

        # Re-running hold promotion after expiry ignores already-reversed entries (`c_full`, `c_cb`)
        promo = promote_due_held_commissions_sync(db, now_utc=now_utc)
        assert promo["promoted_count"] == 0
        assert db.get(AgencyPartnerCommissionLedger, full_id).status == "reversed"
        assert db.get(AgencyPartnerCommissionLedger, cb_id).status == "reversed"
        assert db.get(AgencyPartnerCommissionLedger, part_id).status == "adjusted"

    # Post-expiry preview excludes full refund & chargeback completely and nets ONLY partial refund (200,000 - 50,000 = 150,000)
    post_expiry_preview = asyncio.run(_preview_window(now_utc + timedelta(days=1)))
    assert post_expiry_preview["eligible_partner_count"] == 1
    assert post_expiry_preview["total_payout_amount_minor"] == 150000
    assert post_expiry_preview["included_partners"][0]["gross_commission_amount_minor"] == 200000
    assert post_expiry_preview["included_partners"][0]["reversal_amount_minor"] == 50000


# ---------------------------------------------------------------------------
# 5. INR (49999/50000/99999/100000/150000) & USD (1000/2499/2500/3000) + Fail-Closed
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "currency,amount_minor,expect_eligible",
    [
        ("inr", 49999, False),   # ₹499.99 blocked
        ("inr", 50000, False),   # ₹500.00 blocked
        ("inr", 99999, False),   # ₹999.99 blocked
        ("inr", 100000, True),   # ₹1,000.00 allowed (exact threshold)
        ("inr", 150000, True),   # ₹1,500.00 allowed
        ("usd", 1000, False),    # $10.00 blocked
        ("usd", 2499, False),    # $24.99 blocked
        ("usd", 2500, True),     # $25.00 allowed (exact threshold)
        ("usd", 3000, True),     # $30.00 allowed
    ],
)
def test_phase1r_inr_and_usd_threshold_boundaries(currency, amount_minor, expect_eligible):
    ctx = _seed_partner_and_org(currency=currency)
    now_utc = datetime.now(timezone.utc)

    with PgSyncSessionLocal() as db:
        db.add(
            AgencyPartnerCommissionLedger(
                id=uuid.uuid4(),
                entry_reference=f"COM-1R-B-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["cust_org_id"],
                entry_type="recurring_payment",
                status="eligible",
                commission_rate_bps=2000,
                eligible_amount_minor=amount_minor * 5,
                commission_amount_minor=amount_minor,
                currency=currency,
                created_at=now_utc - timedelta(days=20),
                hold_until=now_utc - timedelta(days=6),
            )
        )
        db.commit()

    async def _run_check():
        eng, sf = _new_pg_async_session_factory()
        try:
            async with sf() as db:
                adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                partner_row = (await db.execute(select(AgencyPartner).where(AgencyPartner.id == ctx["partner_id"]))).scalar_one()

                comm_summary = await get_partner_commission_summary_async(db, partner=partner_row)
                bucket = comm_summary["currencies"][0]
                assert bucket["eligible_minor"] == amount_minor
                assert bucket["meets_minimum_threshold"] is expect_eligible

                prev = await preview_payout_batch_async(
                    db,
                    payload=SimpleNamespace(
                        currency=currency,
                        settlement_period_start=now_utc - timedelta(days=30),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                    ),
                )
                assert prev["policy_ready"] is True
                if expect_eligible:
                    assert prev["eligible_partner_count"] == 1
                    assert prev["total_payout_amount_minor"] == amount_minor
                    batch_res = await create_payout_batch_async(
                        db,
                        admin_user=adm,
                        admin_org_id=None,
                        payload=SimpleNamespace(
                            currency=currency,
                            settlement_period_start=now_utc - timedelta(days=30),
                            settlement_period_end=now_utc + timedelta(days=1),
                            partner_id=None,
                            include_pending_if_no_hold_policy=False,
                            submit_for_review=True,
                            notes="Boundary test",
                        ),
                    )
                    assert batch_res["batch"]["total_payout_amount_minor"] == prev["total_payout_amount_minor"]
                else:
                    assert prev["eligible_partner_count"] == 0
                    assert prev["excluded_items"][0]["reason_code"] == "below_minimum_threshold"
                    with pytest.raises(HTTPException) as exc_info:
                        await create_payout_batch_async(
                            db,
                            admin_user=adm,
                            admin_org_id=None,
                            payload=SimpleNamespace(
                                currency=currency,
                                settlement_period_start=now_utc - timedelta(days=30),
                                settlement_period_end=now_utc + timedelta(days=1),
                                partner_id=None,
                                include_pending_if_no_hold_policy=False,
                                submit_for_review=True,
                                notes="Below threshold test",
                            ),
                        )
                    assert exc_info.value.status_code == 400
        finally:
            await eng.dispose()

    asyncio.run(_run_check())


def test_phase1r_missing_or_invalid_policy_fails_closed(monkeypatch):
    ctx = _seed_partner_and_org(currency="inr")
    now_utc = datetime.now(timezone.utc)
    with PgSyncSessionLocal() as db:
        db.add(
            AgencyPartnerCommissionLedger(
                id=uuid.uuid4(),
                entry_reference=f"COM-1R-FC-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["cust_org_id"],
                entry_type="first_payment",
                status="eligible",
                commission_rate_bps=5000,
                eligible_amount_minor=400000,
                commission_amount_minor=200000,
                currency="inr",
                created_at=now_utc - timedelta(days=15),
                hold_until=now_utc - timedelta(days=1),
            )
        )
        db.commit()

    async def _try_create(curr: str):
        eng, sf = _new_pg_async_session_factory()
        try:
            async with sf() as db:
                adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                with pytest.raises(HTTPException) as exc:
                    await create_payout_batch_async(
                        db,
                        admin_user=adm,
                        admin_org_id=None,
                        payload=SimpleNamespace(
                            currency=curr,
                            settlement_period_start=now_utc - timedelta(days=30),
                            settlement_period_end=now_utc + timedelta(days=1),
                            partner_id=None,
                            include_pending_if_no_hold_policy=True,
                            submit_for_review=True,
                            notes="Fail-closed test",
                        ),
                    )
                assert exc.value.status_code == 400
                assert exc.value.detail["error"]["code"] == "PAYOUT_POLICY_NOT_CONFIGURED"
        finally:
            await eng.dispose()

    for bad_hold in (None, False, 0, -3):
        monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", bad_hold)
        asyncio.run(_try_create("inr"))

    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)
    for bad_thresh in (None, True, 0, -100):
        monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", bad_thresh)
        asyncio.run(_try_create("inr"))
        monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", 100000)

        monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", bad_thresh)
        asyncio.run(_try_create("usd"))
        monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", 2500)


# ---------------------------------------------------------------------------
# 6. Currency Isolation & Payout Lifecycle Recovery / Settlement / Reconciliation
# ---------------------------------------------------------------------------


def test_phase1r_currency_isolation_and_payout_lifecycle():
    ctx = _seed_partner_and_org(currency="inr")
    now_utc = datetime.now(timezone.utc)
    # Add verified USD payout profile for the SAME partner + mixed INR (50,000 < ₹1,000) & USD (2,500 == $25)
    with PgSyncSessionLocal() as db:
        usd_prof = AgencyPartnerPayoutProfile(
            id=uuid.uuid4(),
            profile_reference=f"PPROF-USD-{uuid.uuid4().hex[:6].upper()}",
            partner_id=ctx["partner_id"],
            payout_method="bank_transfer",
            account_holder_name="Studio 1R USD",
            country_code="US",
            currency="usd",
            bank_name="Mercury",
            account_type="business",
            account_number_encrypted="enc_dummy_usd_acct",
            account_number_last4="9999",
            routing_number_encrypted="enc_dummy_usd_rtn",
            routing_last4="0123",
            is_default=False,
            is_active=True,
            verification_status="verified",
            verified_at=datetime.now(timezone.utc),
        )
        inr_entry = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference=f"COM-1R-INR-{uuid.uuid4().hex[:6].upper()}",
            partner_id=ctx["partner_id"],
            attribution_id=ctx["attribution_id"],
            organization_id=ctx["cust_org_id"],
            entry_type="recurring_payment",
            status="eligible",
            commission_rate_bps=2000,
            eligible_amount_minor=250000,
            commission_amount_minor=50000,  # ₹500 < ₹1,000 threshold
            currency="inr",
            created_at=now_utc - timedelta(days=15),
            hold_until=now_utc - timedelta(days=1),
        )
        usd_entry = AgencyPartnerCommissionLedger(
            id=uuid.uuid4(),
            entry_reference=f"COM-1R-USD-{uuid.uuid4().hex[:6].upper()}",
            partner_id=ctx["partner_id"],
            attribution_id=ctx["attribution_id"],
            organization_id=ctx["cust_org_id"],
            entry_type="first_payment",
            status="eligible",
            commission_rate_bps=5000,
            eligible_amount_minor=5000,
            commission_amount_minor=2500,  # $25 == $25 threshold
            currency="usd",
            created_at=now_utc - timedelta(days=15),
            hold_until=now_utc - timedelta(days=1),
        )
        db.add_all([usd_prof, inr_entry, usd_entry])
        db.commit()
        inr_id, usd_id = inr_entry.id, usd_entry.id

    async def _lifecycle():
        eng, sf = _new_pg_async_session_factory()
        try:
            async with sf() as db:
                adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                partner_row = (await db.execute(select(AgencyPartner).where(AgencyPartner.id == ctx["partner_id"]))).scalar_one()

                p_summary = await get_partner_payout_summary_async(db, partner=partner_row)
                assert p_summary["policy_configured"] is True
                assert "1,000" in p_summary["threshold_notice"]
                assert "25" in p_summary["threshold_notice"]

                # INR stays blocked; USD qualifies cleanly with zero cross-currency mixing
                inr_prev = await preview_payout_batch_async(
                    db,
                    payload=SimpleNamespace(
                        currency="inr",
                        settlement_period_start=now_utc - timedelta(days=20),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                    ),
                )
                assert inr_prev["eligible_partner_count"] == 0

                usd_prev = await preview_payout_batch_async(
                    db,
                    payload=SimpleNamespace(
                        currency="usd",
                        settlement_period_start=now_utc - timedelta(days=20),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                    ),
                )
                assert usd_prev["eligible_partner_count"] == 1
                assert usd_prev["total_payout_amount_minor"] == 2500

                # Create batch 1 -> Reject payout -> verify entry released back to eligible
                b1 = await create_payout_batch_async(
                    db,
                    admin_user=adm,
                    admin_org_id=None,
                    payload=SimpleNamespace(
                        currency="usd",
                        settlement_period_start=now_utc - timedelta(days=20),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                        submit_for_review=True,
                        notes="Batch 1 USD",
                    ),
                )
                p1_id = b1["payouts"][0]["id"]
                await transition_payout_status_async(
                    db,
                    payout_id=p1_id,
                    admin_user=adm,
                    admin_org_id=None,
                    action="reject",
                    reason="Reject to verify eligibility release",
                )

                b1_row = (
                    await db.execute(
                        select(AgencyPartnerPayoutBatch).where(AgencyPartnerPayoutBatch.id == b1["batch"]["id"])
                    )
                ).scalar_one()
                b1_row.status = "cancelled"
                await db.commit()

                b_retry = await create_payout_batch_async(
                    db,
                    admin_user=adm,
                    admin_org_id=None,
                    payload=SimpleNamespace(
                        currency="usd",
                        settlement_period_start=now_utc - timedelta(days=20),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                        submit_for_review=True,
                        notes="USD Retry Batch",
                    ),
                )
                p2_id = b_retry["payouts"][0]["id"]
                await transition_payout_status_async(
                    db,
                    payout_id=p2_id,
                    admin_user=adm,
                    admin_org_id=None,
                    action="approve",
                    confirm_approval=True,
                )
                await transition_payout_status_async(
                    db,
                    payout_id=p2_id,
                    admin_user=adm,
                    admin_org_id=None,
                    action="processing",
                )
                await transition_payout_status_async(
                    db,
                    payout_id=p2_id,
                    admin_user=adm,
                    admin_org_id=None,
                    action="mark_paid",
                    external_payment_reference="WIRE-1R-USD-001",
                    paid_at=datetime.now(timezone.utc),
                    external_payment_method="bank_transfer",
                    confirmed_paid_amount_minor=2500,
                    currency="usd",
                )

                recon = await run_payout_reconciliation_async(db, dry_run=True)
                assert recon["discrepancies_found"] == 0
        finally:
            await eng.dispose()

    asyncio.run(_lifecycle())
    with PgSyncSessionLocal() as db:
        assert db.get(AgencyPartnerCommissionLedger, usd_id).status == "settled"
        assert db.get(AgencyPartnerCommissionLedger, inr_id).status == "eligible"


# ---------------------------------------------------------------------------
# 7. Real PostgreSQL 16 Concurrency Validation
# ---------------------------------------------------------------------------


def test_phase1r_pg16_concurrent_promotion_refund_and_batching():
    ctx = _seed_partner_and_org(currency="inr")
    now_utc = datetime.now(timezone.utc)

    # Seed 10 due held entries + 2 active non-due held entries (1 of which races with refund)
    due_ids = []
    with PgSyncSessionLocal() as db:
        for i in range(10):
            eid = uuid.uuid4()
            due_ids.append(eid)
            db.add(
                AgencyPartnerCommissionLedger(
                    id=eid,
                    entry_reference=f"COM-1R-CON-{i}-{eid.hex[:4].upper()}",
                    partner_id=ctx["partner_id"],
                    attribution_id=ctx["attribution_id"],
                    organization_id=ctx["cust_org_id"],
                    entry_type="recurring_payment",
                    status="held",
                    commission_rate_bps=2000,
                    eligible_amount_minor=150000,
                    commission_amount_minor=30000,  # ₹300 each => ₹3,000 total (>= ₹1,000)
                    currency="inr",
                    hold_until=now_utc - timedelta(minutes=1),
                    created_at=now_utc - timedelta(days=14, minutes=1),
                )
            )

        tx_race = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["cust_org_id"],
            provider="razorpay",
            provider_payment_id="pay_1r_race_ref",
            amount=300000,
            gross_amount_minor=300000,
            tax_amount_minor=0,
            net_amount_minor=300000,
            currency="inr",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=now_utc - timedelta(days=15),
        )
        db.add(tx_race)
        db.flush()
        race_comm = process_payment_transaction_for_commission(db, payment_tx_id=tx_race.id).entry
        race_comm.hold_until = now_utc - timedelta(minutes=1)
        db.commit()
        tx_race_id = tx_race.id
        race_comm_id = race_comm.id

    # Race 4 concurrent promotion threads + 1 concurrent refund thread against PostgreSQL 16
    def _worker_promote(_idx: int):
        with PgSyncSessionLocal() as db:
            return promote_due_held_commissions_sync(db, now_utc=now_utc, limit=50)

    def _worker_refund():
        with PgSyncSessionLocal() as db:
            tx_row = db.get(PaymentTransaction, tx_race_id)
            tx_row.status = "refunded"
            tx_row.refund_amount = 300000
            res = process_refund_for_commission(
                db,
                payment_tx_id=tx_race_id,
                refund_id="rfnd_pg_race_1r",
                incremental_refund_minor=300000,
                reason="Concurrent refund race",
            )
            db.commit()
            return res

    with ThreadPoolExecutor(max_workers=5) as pool:
        futs = [pool.submit(_worker_promote, i) for i in range(4)]
        f_ref = pool.submit(_worker_refund)
        prom_results = [f.result() for f in futs]
        ref_res = f_ref.result()

    assert ref_res.created is True
    # The 10 non-refunded due entries must be promoted exactly once total
    all_promoted = [eid for r in prom_results for eid in r["promoted_entry_ids"]]
    assert len(all_promoted) == len(set(all_promoted))
    for eid in due_ids:
        assert eid in all_promoted

    # Regardless of which thread won the row lock first on race_comm, a refund_reversal was inserted cleanly
    with PgSyncSessionLocal() as db:
        rev_count = db.execute(
            select(func.count(AgencyPartnerCommissionLedger.id)).where(
                AgencyPartnerCommissionLedger.original_ledger_entry_id == race_comm_id,
                AgencyPartnerCommissionLedger.entry_type == "refund_reversal",
            )
        ).scalar_one()
        assert rev_count == 1

    # Concurrent batch creation on PostgreSQL 16: exactly 1 succeeds, others conflict cleanly
    def _race_batch(idx: int):
        async def _go():
            eng, sf = _new_pg_async_session_factory()
            try:
                async with sf() as db:
                    adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                    return await create_payout_batch_async(
                        db,
                        admin_user=adm,
                        admin_org_id=None,
                        payload=SimpleNamespace(
                            currency="inr",
                            settlement_period_start=now_utc - timedelta(days=20),
                            settlement_period_end=now_utc + timedelta(days=1),
                            partner_id=None,
                            include_pending_if_no_hold_policy=False,
                            submit_for_review=True,
                            notes=f"Concurrent Batch {idx}",
                        ),
                    )
            finally:
                await eng.dispose()

        try:
            res = asyncio.run(_go())
            return ("ok", res["batch"]["id"])
        except Exception as exc:
            return ("err", str(exc))

    with ThreadPoolExecutor(max_workers=3) as pool:
        batch_outcomes = [f.result() for f in [pool.submit(_race_batch, i) for i in range(3)]]

    successes = [o for o in batch_outcomes if o[0] == "ok"]
    assert len(successes) == 1
    with PgSyncSessionLocal() as db:
        assert db.execute(select(func.count(AgencyPartnerPayout.id))).scalar_one() == 1
