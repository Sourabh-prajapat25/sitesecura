"""
SiteSecura — Phase 1Q Real PostgreSQL 16 Concurrency, Hold Boundaries,
Currency Thresholds, Cursor Payout Reconciliation & Admin Override Verification Suite.

Safety Guarantees:
- Creates and operates strictly on dedicated isolated PostgreSQL DB `scanly_test_phase1q`
  (asserts target DB name != 'scanly' and contains 'test').
- Runs real Alembic migrations (001 -> 028 head) on `scanly_test_phase1q`.
- Uses FakeEmailProvider & isolated test Redis bypass (never touches live DB or sends emails).
"""
from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
import subprocess
import sys
from types import SimpleNamespace
import uuid
from urllib.parse import urlparse, urlunparse
from unittest.mock import patch

import psycopg2
import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy import create_engine, delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import settings
import app.core.payout_crypto as payout_crypto_module
import app.core.rate_limit as rate_limit_module
from app.core.rate_limit import _memory_rate_limits
import app.db.session as session_module
from app.models.billing import PaymentTransaction, Subscription
from app.models.partner import (
    AgencyPartner,
    AgencyPartnerApplication,
    AgencyPartnerAttribution,
    AgencyPartnerCommissionLedger,
    AgencyPartnerInvitation,
    AgencyPartnerPayout,
    AgencyPartnerPayoutBatch,
    AgencyPartnerPayoutItem,
    AgencyPartnerPayoutProfile,
    AgencyPartnerReferral,
    AgencyPartnerReferralConfirmation,
)
from app.models.user import Organization, OrganizationMember, User
from app.services.admin_service import override_organization_plan
from app.services.email_providers import FakeEmailProvider, set_email_provider
import app.services.partner_account_service as partner_account_module
from app.services.partner_account_service import (
    hash_partner_invitation_token,
    resend_partner_invitation,
    revoke_partner_invitation,
)
import app.services.partner_commission_service as partner_comm_module
from app.services.partner_commission_service import (
    process_payment_transaction_for_commission,
    process_refund_for_commission,
    promote_commission_entries_eligible_admin,
    promote_due_held_commissions_sync,
)
import app.services.partner_payout_service as partner_payout_module
from app.services.partner_payout_service import (
    create_payout_batch_async,
    preview_payout_batch_async,
    transition_payout_status_async,
)
from app.services.partner_payout_reconciliation_service import run_payout_reconciliation_async
import app.services.partner_referral_service as partner_referral_module
from app.services.partner_referral_service import update_partner_referral_status_admin

TEST_PG_DB_NAME = "scanly_test_phase1q"
TEST_FERNET_KEY = Fernet.generate_key().decode("ascii")


def _build_test_pg_urls() -> tuple[str, str]:
    parsed = urlparse(settings.DATABASE_URL.replace("+asyncpg", ""))
    assert parsed.hostname, "Expected Postgres host in DATABASE_URL"
    live_db = parsed.path.lstrip("/")
    assert live_db != TEST_PG_DB_NAME, "Safety check: isolated DB name must differ from live DB"
    sync_url = urlunparse(parsed._replace(scheme="postgresql+psycopg2", path=f"/{TEST_PG_DB_NAME}"))
    async_url = urlunparse(parsed._replace(scheme="postgresql+asyncpg", path=f"/{TEST_PG_DB_NAME}"))
    return sync_url, async_url


def _ensure_isolated_pg_database() -> tuple[str, str]:
    parsed = urlparse(settings.DATABASE_URL.replace("+asyncpg", ""))
    admin_conn = psycopg2.connect(
        host=parsed.hostname,
        port=parsed.port or 5432,
        dbname="postgres",
        user=parsed.username,
        password=parsed.password,
    )
    admin_conn.autocommit = True
    cur = admin_conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_PG_DB_NAME,))
    exists = cur.fetchone() is not None
    if not exists:
        cur.execute(f'CREATE DATABASE "{TEST_PG_DB_NAME}"')
    cur.close()
    admin_conn.close()

    sync_url, async_url = _build_test_pg_urls()
    env = os.environ.copy()
    env["DATABASE_URL"] = async_url
    env["DATABASE_URL_SYNC"] = sync_url.replace("+psycopg2", "")
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=_API_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Alembic failed on {TEST_PG_DB_NAME}:\n{proc.stdout}\n{proc.stderr}"
    return sync_url, async_url


SYNC_PG_URL, ASYNC_PG_URL = _ensure_isolated_pg_database()
pg_sync_engine = create_engine(SYNC_PG_URL, pool_size=12, max_overflow=12)
PgSyncSessionLocal = sessionmaker(bind=pg_sync_engine, expire_on_commit=False, autocommit=False, autoflush=False)


def _new_pg_async_session_factory():
    engine = create_async_engine(ASYNC_PG_URL, pool_size=8, max_overflow=8)
    return engine, async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False)


def _truncate_partner_and_user_tables():
    tables = [
        "agency_partner_payout_items",
        "agency_partner_payouts",
        "agency_partner_payout_batches",
        "agency_partner_payout_profiles",
        "agency_partner_commission_ledger",
        "agency_partner_attributions",
        "agency_partner_referral_confirmations",
        "agency_partner_referrals",
        "agency_partner_invitations",
        "agency_partners",
        "agency_partner_applications",
        "payment_transactions",
        "subscriptions",
        "email_deliveries",
        "audit_logs",
        "organization_members",
        "organizations",
        "users",
    ]
    with pg_sync_engine.begin() as conn:
        conn.execute(text(f"TRUNCATE TABLE {', '.join(tables)} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def _isolate_phase1q(monkeypatch):
    _memory_rate_limits.clear()

    async def _no_redis():
        raise ConnectionError("Isolated PG test rate limiter")

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _no_redis)
    monkeypatch.setattr(settings, "DATABASE_URL", ASYNC_PG_URL)
    monkeypatch.setattr(session_module, "SyncSessionLocal", PgSyncSessionLocal)
    monkeypatch.setattr(session_module, "get_sync_db", lambda: PgSyncSessionLocal())
    for mod in (partner_account_module, partner_referral_module, partner_comm_module, partner_payout_module):
        if hasattr(mod, "get_sync_db"):
            monkeypatch.setattr(mod, "get_sync_db", lambda: PgSyncSessionLocal())
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", 100000)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", 2500)
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None

    _truncate_partner_and_user_tables()
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)
    _memory_rate_limits.clear()
    payout_crypto_module._cached_fernet_key = None
    payout_crypto_module._cached_fernet_instance = None


def _seed_core_partner_context(currency: str = "inr") -> dict:
    with PgSyncSessionLocal() as db:
        admin_id = uuid.uuid4()
        admin_org_id = uuid.uuid4()
        p_user_id = uuid.uuid4()
        p_org_id = uuid.uuid4()
        c_user_id = uuid.uuid4()
        c_org_id = uuid.uuid4()

        admin = User(
            id=admin_id,
            firebase_uid=f"pg_adm_{uuid.uuid4().hex[:8]}",
            email=f"adm_{uuid.uuid4().hex[:6]}@sitesecura.example",
            name="PG Admin",
            role="admin",
            is_active=True,
        )
        p_user = User(
            id=p_user_id,
            firebase_uid=f"pg_prt_{uuid.uuid4().hex[:8]}",
            email=f"prt_{uuid.uuid4().hex[:6]}@agency.example",
            name="PG Partner",
            role="free",
            is_active=True,
        )
        c_user = User(
            id=c_user_id,
            firebase_uid=f"pg_cus_{uuid.uuid4().hex[:8]}",
            email=f"cus_{uuid.uuid4().hex[:6]}@client.example",
            name="PG Customer",
            role="free",
            is_active=True,
        )
        admin_org = Organization(id=admin_org_id, name="Admin Org", owner_id=admin_id, type="personal")
        p_org = Organization(id=p_org_id, name="Partner Org", owner_id=p_user_id, type="personal")
        c_org = Organization(id=c_org_id, name="Customer Org", owner_id=c_user_id, type="personal")
        db.add_all([admin, p_user, c_user, admin_org, p_org, c_org])
        db.flush()
        db.add_all([
            OrganizationMember(organization_id=admin_org_id, user_id=admin_id, role="owner"),
            OrganizationMember(organization_id=p_org_id, user_id=p_user_id, role="owner"),
            OrganizationMember(organization_id=c_org_id, user_id=c_user_id, role="owner"),
        ])

        app_row = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
            full_name="PG Partner",
            business_email=p_user.email,
            phone_country_code="+91",
            phone_number="9876543210",
            country="India",
            business_name="PG Partner Studio",
            business_type="Web Development Agency",
            city="Bengaluru",
            region="KA",
            client_website_count="6-20",
            client_categories=["SaaS"],
            partnership_interests=["Refer clients"],
            submission_fingerprint=uuid.uuid4().hex,
            status="approved",
        )
        db.add(app_row)
        db.flush()

        partner = AgencyPartner(
            id=uuid.uuid4(),
            partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
            application_id=app_row.id,
            user_id=p_user_id,
            status="active",
            activated_at=datetime.now(timezone.utc),
        )
        db.add(partner)
        db.flush()

        profile = AgencyPartnerPayoutProfile(
            id=uuid.uuid4(),
            profile_reference=f"PPF-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=partner.id,
            payout_method="upi" if currency == "inr" else "bank_transfer",
            account_holder_name="PG Partner Studio",
            country_code="IN" if currency == "inr" else "US",
            currency=currency,
            upi_id_encrypted="enc_dummy_upi" if currency == "inr" else None,
            upi_id_masked="pg***@oksbi" if currency == "inr" else None,
            bank_name="US Test Bank" if currency == "usd" else None,
            account_type="business" if currency == "usd" else None,
            account_number_encrypted="enc_dummy_acct" if currency == "usd" else None,
            account_number_last4="5678" if currency == "usd" else None,
            routing_number_encrypted="enc_dummy_rtn" if currency == "usd" else None,
            routing_last4="0123" if currency == "usd" else None,
            verification_status="verified",
            verified_at=datetime.now(timezone.utc),
            is_default=True,
            is_active=True,
        )
        db.add(profile)

        ref = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=partner.id,
            customer_business_name="PG Customer Co",
            customer_contact_name="Buyer",
            customer_email_normalized=c_user.email,
            submitted_website_url="https://client-pg.example",
            normalized_website_domain="client-pg.example",
            partner_consent_confirmed=True,
            customer_user_id=c_user_id,
            selected_organization_id=c_org_id,
            status="approved",
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        db.add(ref)
        db.flush()

        attr = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            partner_id=partner.id,
            referral_id=ref.id,
            organization_id=c_org_id,
            status="active",
            attributed_at=datetime.now(timezone.utc) - timedelta(days=10),
        )
        db.add(attr)
        db.commit()

        return {
            "admin_id": admin.id,
            "admin_org_id": admin_org_id,
            "partner_id": partner.id,
            "partner_user_id": p_user_id,
            "customer_user_id": c_user_id,
            "customer_org_id": c_org_id,
            "customer_email": c_user.email,
            "attribution_id": attr.id,
            "profile_id": profile.id,
        }


# ---------------------------------------------------------------------------
# Scenario A: Concurrent Duplicate Payout Batch Generation (Repeated 3x)
# ---------------------------------------------------------------------------


def test_pg_scenario_a_concurrent_payout_batch_generation(_isolate_phase1q):
    for round_idx in range(3):
        _truncate_partner_and_user_tables()
        ctx = _seed_core_partner_context(currency="inr")
        now_utc = datetime.now(timezone.utc)
        entry_id = uuid.uuid4()
        with PgSyncSessionLocal() as db:
            db.add(
                AgencyPartnerCommissionLedger(
                    id=entry_id,
                    entry_reference=f"COM-PGA-{round_idx}-{uuid.uuid4().hex[:6].upper()}",
                    partner_id=ctx["partner_id"],
                    attribution_id=ctx["attribution_id"],
                    organization_id=ctx["customer_org_id"],
                    entry_type="first_payment",
                    status="eligible",
                    commission_rate_bps=5000,
                    eligible_amount_minor=400000,
                    commission_amount_minor=200000,
                    currency="inr",
                    created_at=now_utc - timedelta(days=1),
                )
            )
            db.commit()

        payload = SimpleNamespace(
            currency="inr",
            settlement_period_start=now_utc - timedelta(days=3),
            settlement_period_end=now_utc + timedelta(days=1),
            partner_id=None,
            submit_for_review=True,
            notes=f"Concurrent Batch Round {round_idx}",
            include_pending_if_no_hold_policy=False,
        )

        def _worker(_idx: int):
            async def _run():
                eng, sf = _new_pg_async_session_factory()
                try:
                    async with sf() as db:
                        adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                        return await create_payout_batch_async(
                            db, admin_user=adm, admin_org_id=ctx["admin_org_id"], payload=payload
                        )
                finally:
                    await eng.dispose()

            return asyncio.run(_run())

        with ThreadPoolExecutor(max_workers=2) as pool:
            futs = [pool.submit(_worker, i) for i in range(2)]
            successes = 0
            conflicts = 0
            for fut in futs:
                try:
                    fut.result()
                    successes += 1
                except HTTPException as exc:
                    assert exc.status_code in (400, 409)
                    conflicts += 1
            assert successes == 1 and conflicts == 1

        with PgSyncSessionLocal() as db:
            assert db.execute(select(func.count(AgencyPartnerPayoutBatch.id))).scalar_one() == 1
            assert db.execute(select(func.count(AgencyPartnerPayout.id))).scalar_one() == 1
            assert db.execute(select(func.count(AgencyPartnerPayoutItem.id))).scalar_one() == 1


# ---------------------------------------------------------------------------
# Scenario B: Simultaneous Commission Promotion & Hold Boundaries
# ---------------------------------------------------------------------------


def test_pg_scenario_b_concurrent_commission_promotion_and_boundaries(_isolate_phase1q, monkeypatch):
    ctx = _seed_core_partner_context(currency="inr")
    now_utc = datetime.now(timezone.utc)
    past_due_id = uuid.uuid4()
    exact_due_id = uuid.uuid4()
    future_id = uuid.uuid4()
    refunded_or_review_id = uuid.uuid4()

    with PgSyncSessionLocal() as db:
        db.add_all([
            AgencyPartnerCommissionLedger(
                id=past_due_id,
                entry_reference=f"COM-H1-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["customer_org_id"],
                entry_type="first_payment",
                status="held",
                commission_rate_bps=5000,
                eligible_amount_minor=100000,
                commission_amount_minor=50000,
                currency="inr",
                hold_until=now_utc - timedelta(seconds=5),
            ),
            AgencyPartnerCommissionLedger(
                id=exact_due_id,
                entry_reference=f"COM-H2-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["customer_org_id"],
                entry_type="recurring_payment",
                status="held",
                commission_rate_bps=2000,
                eligible_amount_minor=100000,
                commission_amount_minor=20000,
                currency="inr",
                hold_until=now_utc,
            ),
            AgencyPartnerCommissionLedger(
                id=future_id,
                entry_reference=f"COM-H3-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["customer_org_id"],
                entry_type="recurring_payment",
                status="held",
                commission_rate_bps=2000,
                eligible_amount_minor=100000,
                commission_amount_minor=20000,
                currency="inr",
                hold_until=now_utc + timedelta(days=5),
            ),
            AgencyPartnerCommissionLedger(
                id=refunded_or_review_id,
                entry_reference=f"COM-H4-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx["partner_id"],
                attribution_id=ctx["attribution_id"],
                organization_id=ctx["customer_org_id"],
                entry_type="recurring_payment",
                status="held",
                commission_rate_bps=2000,
                eligible_amount_minor=100000,
                commission_amount_minor=20000,
                currency="inr",
                requires_admin_review=True,
                hold_until=now_utc - timedelta(days=1),
            ),
        ])
        db.commit()

    # 1. Fail-closed check when PARTNER_COMMISSION_HOLD_DAYS is None
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", None)
    with PgSyncSessionLocal() as db:
        fc = promote_due_held_commissions_sync(db, now_utc=now_utc)
        assert fc["promoted_count"] == 0
        assert "unset" in fc["reason"]

    # 2. Configure 14-day hold and race two concurrent sync workers + explicit repeated calls
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)

    def _sync_promote(_i: int):
        with PgSyncSessionLocal() as db:
            return promote_due_held_commissions_sync(db, now_utc=now_utc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        res_list = [f.result() for f in [pool.submit(_sync_promote, 0), pool.submit(_sync_promote, 1)]]

    assert sum(r["promoted_count"] for r in res_list) == 2

    # Repeated execution is strict no-op (idempotent)
    with PgSyncSessionLocal() as db:
        repeat_res = promote_due_held_commissions_sync(db, now_utc=now_utc)
        assert repeat_res["promoted_count"] == 0
        assert db.get(AgencyPartnerCommissionLedger, past_due_id).status == "eligible"
        assert db.get(AgencyPartnerCommissionLedger, exact_due_id).status == "eligible"
        assert db.get(AgencyPartnerCommissionLedger, future_id).status == "held"
        assert db.get(AgencyPartnerCommissionLedger, refunded_or_review_id).status == "held"


# ---------------------------------------------------------------------------
# Scenario C: Concurrent Invitation Resend & Revoke
# ---------------------------------------------------------------------------


def test_pg_scenario_c_concurrent_invitation_operations(_isolate_phase1q):
    for _ in range(3):
        _truncate_partner_and_user_tables()
        ctx = _seed_core_partner_context(currency="inr")
        inv_id = uuid.uuid4()
        with PgSyncSessionLocal() as db:
            app2 = AgencyPartnerApplication(
                id=uuid.uuid4(),
                application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
                full_name="Invite Target",
                business_email="invitee@example.com",
                phone_country_code="+91",
                phone_number="9988776655",
                country="India",
                business_name="Invite Studio",
                business_type="Web Development Agency",
                city="Pune",
                region="MH",
                client_website_count="1-5",
                partnership_interests=["Refer clients"],
                submission_fingerprint=uuid.uuid4().hex,
                status="approved",
            )
            db.add(app2)
            db.flush()
            prt2 = AgencyPartner(
                id=uuid.uuid4(),
                partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
                application_id=app2.id,
                user_id=None,
                status="invited",
            )
            db.add(prt2)
            db.flush()
            db.add(
                AgencyPartnerInvitation(
                    id=inv_id,
                    partner_id=prt2.id,
                    application_id=app2.id,
                    token_hash=hash_partner_invitation_token(uuid.uuid4().hex),
                    invited_email="invitee@example.com",
                    status="pending",
                    expires_at=datetime.now(timezone.utc) + timedelta(days=7),
                    resend_count=0,
                    last_sent_at=datetime.now(timezone.utc) - timedelta(minutes=10),
                )
            )
            db.commit()

        def _op(kind: str):
            async def _run():
                eng, sf = _new_pg_async_session_factory()
                try:
                    async with sf() as db:
                        adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                        with patch(
                            "app.services.email_dispatch_service._dispatch_task_or_mark_retryable",
                            return_value=(True, None),
                        ):
                            if kind == "resend":
                                return await resend_partner_invitation(
                                    db, invitation_id=inv_id, admin_user=adm, admin_org_id=ctx["admin_org_id"]
                                )
                            return await revoke_partner_invitation(
                                db, invitation_id=inv_id, admin_user=adm, admin_org_id=ctx["admin_org_id"]
                            )
                finally:
                    await eng.dispose()

            return asyncio.run(_run())

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_op, "resend")
            f2 = pool.submit(_op, "revoke")
            outcomes = []
            for f in (f1, f2):
                try:
                    f.result()
                    outcomes.append("ok")
                except HTTPException as exc:
                    outcomes.append(exc.status_code)
            assert "ok" in outcomes

        with PgSyncSessionLocal() as db:
            inv = db.get(AgencyPartnerInvitation, inv_id)
            assert inv.status in ("pending", "revoked")


# ---------------------------------------------------------------------------
# Scenario D: Concurrent Duplicate Refund Webhook Processing
# ---------------------------------------------------------------------------


def test_pg_scenario_d_concurrent_refund_processing(_isolate_phase1q, monkeypatch):
    ctx = _seed_core_partner_context(currency="inr")
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)

    tx_id = uuid.uuid4()
    with PgSyncSessionLocal() as db:
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=ctx["customer_org_id"],
            plan="pro",
            status="active",
            billing_interval="month",
            provider="dodo",
            currency="inr",
            amount_cents=100000,
            provider_subscription_id="sub_pg_ref_d",
        )
        tx = PaymentTransaction(
            id=tx_id,
            organization_id=ctx["customer_org_id"],
            provider="dodo",
            provider_payment_id="pay_pg_ref_d",
            provider_subscription_id="sub_pg_ref_d",
            amount=100000,
            gross_amount_minor=100000,
            tax_amount_minor=0,
            discount_amount_minor=0,
            net_amount_minor=100000,
            currency="inr",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=datetime.now(timezone.utc) - timedelta(hours=2),
        )
        db.add_all([sub, tx])
        db.flush()
        cres = process_payment_transaction_for_commission(db, payment_tx_id=tx_id)
        assert cres.created and cres.entry.commission_amount_minor == 50000
        tx.refund_id = "rfnd_pg_concurrent"
        tx.refund_amount = 100000
        tx.status = "refunded"
        db.commit()

    def _refund_worker(_i: int):
        with PgSyncSessionLocal() as db:
            res = process_refund_for_commission(
                db,
                payment_tx_id=tx_id,
                refund_id="rfnd_pg_concurrent",
                incremental_refund_minor=100000,
                provider_event_id="evt_rfnd_pg_dup",
                reason="Concurrent refund race test",
            )
            db.commit()
            return res.created

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [f.result() for f in [pool.submit(_refund_worker, 0), pool.submit(_refund_worker, 1)]]

    assert results.count(True) == 1
    with PgSyncSessionLocal() as db:
        revs = db.execute(
            select(AgencyPartnerCommissionLedger).where(
                AgencyPartnerCommissionLedger.payment_transaction_id == tx_id,
                AgencyPartnerCommissionLedger.entry_type == "refund_reversal",
            )
        ).scalars().all()
        assert len(revs) == 1
        assert revs[0].commission_amount_minor == -50000


# ---------------------------------------------------------------------------
# Scenario E: Concurrent Payout State Transitions (mark_paid vs reject)
# ---------------------------------------------------------------------------


def test_pg_scenario_e_concurrent_payout_transitions(_isolate_phase1q):
    for idx in range(3):
        _truncate_partner_and_user_tables()
        ctx = _seed_core_partner_context(currency="inr")
        now_utc = datetime.now(timezone.utc)
        entry_id = uuid.uuid4()
        with PgSyncSessionLocal() as db:
            db.add(
                AgencyPartnerCommissionLedger(
                    id=entry_id,
                    entry_reference=f"COM-PGE-{idx}-{uuid.uuid4().hex[:6].upper()}",
                    partner_id=ctx["partner_id"],
                    attribution_id=ctx["attribution_id"],
                    organization_id=ctx["customer_org_id"],
                    entry_type="first_payment",
                    status="eligible",
                    commission_rate_bps=5000,
                    eligible_amount_minor=200000,
                    commission_amount_minor=100000,
                    currency="inr",
                    created_at=now_utc - timedelta(days=1),
                )
            )
            db.commit()

        async def _prep_processing():
            eng, sf = _new_pg_async_session_factory()
            try:
                async with sf() as db:
                    adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                    payload = SimpleNamespace(
                        currency="inr",
                        settlement_period_start=now_utc - timedelta(days=3),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        submit_for_review=True,
                        notes="Scenario E setup",
                        include_pending_if_no_hold_policy=False,
                    )
                    bat = await create_payout_batch_async(
                        db, admin_user=adm, admin_org_id=ctx["admin_org_id"], payload=payload
                    )
                    pid = bat["payouts"][0]["id"]
                    await transition_payout_status_async(
                        db, payout_id=pid, admin_user=adm, admin_org_id=ctx["admin_org_id"], action="approve", confirm_approval=True
                    )
                    await transition_payout_status_async(
                        db, payout_id=pid, admin_user=adm, admin_org_id=ctx["admin_org_id"], action="processing"
                    )
                    return pid
            finally:
                await eng.dispose()

        payout_id = asyncio.run(_prep_processing())

        def _race(action: str):
            async def _run():
                eng, sf = _new_pg_async_session_factory()
                try:
                    async with sf() as db:
                        adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                        return await transition_payout_status_async(
                            db,
                            payout_id=payout_id,
                            admin_user=adm,
                            admin_org_id=ctx["admin_org_id"],
                            action=action,
                            external_payment_reference="UTR-PG-123" if action == "mark_paid" else None,
                            paid_at=datetime.now(timezone.utc) if action == "mark_paid" else None,
                            confirmed_paid_amount_minor=100000 if action == "mark_paid" else None,
                            currency="inr" if action == "mark_paid" else None,
                            reason="Concurrent reject test" if action == "reject" else None,
                        )
                finally:
                    await eng.dispose()

            return asyncio.run(_run())

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_race, "mark_paid")
            f2 = pool.submit(_race, "reject")
            wins = 0
            conflicts = 0
            for f in (f1, f2):
                try:
                    f.result()
                    wins += 1
                except HTTPException as exc:
                    assert exc.status_code in (400, 409)
                    conflicts += 1
            assert wins == 1 and conflicts == 1

        with PgSyncSessionLocal() as db:
            p = db.get(AgencyPartnerPayout, payout_id)
            e = db.get(AgencyPartnerCommissionLedger, entry_id)
            assert p.status in ("paid", "rejected")
            if p.status == "paid":
                assert e.status == "settled"
            else:
                assert e.status == "eligible"


# ---------------------------------------------------------------------------
# Scenario F: Simultaneous Competing Referral Attribution on Same Org
# ---------------------------------------------------------------------------


def test_pg_scenario_f_concurrent_attribution_for_same_org(_isolate_phase1q):
    for round_idx in range(3):
        _truncate_partner_and_user_tables()
        ctx = _seed_core_partner_context(currency="inr")
        ref1_id = uuid.uuid4()
        ref2_id = uuid.uuid4()
        target_org_id = uuid.uuid4()

        with PgSyncSessionLocal() as db:
            c2_user = User(
                id=uuid.uuid4(),
                firebase_uid=f"pg_c2_{uuid.uuid4().hex[:8]}",
                email=f"c2_{uuid.uuid4().hex[:6]}@targetorg.example",
                role="free",
                is_active=True,
            )
            db.add(c2_user)
            db.flush()
            target_org = Organization(id=target_org_id, name="Target Attribution Org", owner_id=c2_user.id, type="personal")
            db.add(target_org)
            db.flush()
            db.add(OrganizationMember(organization_id=target_org_id, user_id=c2_user.id, role="owner"))

            # Two partner applications/referrals targeting the exact same verified free Organization
            app_b = AgencyPartnerApplication(
                id=uuid.uuid4(),
                application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
                full_name="Partner Two",
                business_email=f"p2_{uuid.uuid4().hex[:6]}@agency.example",
                phone_country_code="+91",
                phone_number="9123456789",
                country="India",
                business_name="Partner Two LLC",
                business_type="Web Development Agency",
                city="Mumbai",
                region="MH",
                client_website_count="1-5",
                partnership_interests=["Refer clients"],
                submission_fingerprint=uuid.uuid4().hex,
                status="approved",
            )
            db.add(app_b)
            db.flush()
            prt_b = AgencyPartner(
                id=uuid.uuid4(),
                partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
                application_id=app_b.id,
                user_id=None,
                status="active",
            )
            db.add(prt_b)
            db.flush()

            for rid, pid in ((ref1_id, ctx["partner_id"]), (ref2_id, prt_b.id)):
                db.add(
                    AgencyPartnerReferral(
                        id=rid,
                        referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
                        partner_id=pid,
                        customer_business_name="Target Attribution Co",
                        customer_contact_name="Owner",
                        customer_email_normalized=c2_user.email,
                        submitted_website_url="https://target-attr.example",
                        normalized_website_domain="target-attr.example",
                        partner_consent_confirmed=True,
                        customer_user_id=c2_user.id,
                        selected_organization_id=target_org_id,
                        customer_confirmed_at=datetime.now(timezone.utc) - timedelta(minutes=5),
                        status="customer_confirmed",
                        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
                    )
                )
                db.flush()
                db.add(
                    AgencyPartnerReferralConfirmation(
                        id=uuid.uuid4(),
                        referral_id=rid,
                        token_hash=uuid.uuid4().hex,
                        invited_email_normalized=c2_user.email,
                        status="confirmed",
                        confirmed_at=datetime.now(timezone.utc) - timedelta(minutes=5),
                        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
                    )
                )
            db.commit()

        def _approve(rid: uuid.UUID):
            async def _run():
                eng, sf = _new_pg_async_session_factory()
                try:
                    async with sf() as db:
                        adm = (await db.execute(select(User).where(User.id == ctx["admin_id"]))).scalar_one()
                        return await update_partner_referral_status_admin(
                            db,
                            referral_id=rid,
                            admin_user=adm,
                            admin_org_id=ctx["admin_org_id"],
                            target_status="approved",
                        )
                finally:
                    await eng.dispose()

            return asyncio.run(_run())

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_approve, ref1_id)
            f2 = pool.submit(_approve, ref2_id)
            wins = 0
            losses = 0
            for f in (f1, f2):
                try:
                    f.result()
                    wins += 1
                except Exception:
                    losses += 1
            assert wins == 1 and losses == 1

        with PgSyncSessionLocal() as db:
            attrs = db.execute(
                select(AgencyPartnerAttribution).where(
                    AgencyPartnerAttribution.organization_id == target_org_id,
                    AgencyPartnerAttribution.status == "active",
                )
            ).scalars().all()
            assert len(attrs) == 1


# ---------------------------------------------------------------------------
# Threshold Boundaries, Cursor Reconciliation (>page size) & $0 Override Plan
# ---------------------------------------------------------------------------


def test_pg_thresholds_cursor_reconciliation_and_comp_override(_isolate_phase1q, monkeypatch):
    ctx_inr = _seed_core_partner_context(currency="inr")
    now_utc = datetime.now(timezone.utc)

    # Create USD profile + entry for same partner to verify currency-isolated thresholds
    with PgSyncSessionLocal() as db:
        db.add(
            AgencyPartnerPayoutProfile(
                id=uuid.uuid4(),
                profile_reference=f"PPF-2026-{uuid.uuid4().hex[:8].upper()}",
                partner_id=ctx_inr["partner_id"],
                payout_method="bank_transfer",
                account_holder_name="PG Partner Studio",
                country_code="US",
                currency="usd",
                bank_name="US Test Bank",
                account_type="business",
                account_number_encrypted="enc_usd_acct",
                account_number_last4="4321",
                routing_number_encrypted="enc_usd_rtn",
                routing_last4="0123",
                verification_status="verified",
                verified_at=now_utc,
                is_default=False,
                is_active=True,
            )
        )
        db.add_all([
            AgencyPartnerCommissionLedger(
                id=uuid.uuid4(),
                entry_reference=f"COM-INR-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx_inr["partner_id"],
                attribution_id=ctx_inr["attribution_id"],
                organization_id=ctx_inr["customer_org_id"],
                entry_type="first_payment",
                status="eligible",
                commission_rate_bps=5000,
                eligible_amount_minor=100000,
                commission_amount_minor=50000,  # ₹500 (50,000 paise)
                currency="inr",
                created_at=now_utc - timedelta(days=1),
            ),
            AgencyPartnerCommissionLedger(
                id=uuid.uuid4(),
                entry_reference=f"COM-USD-{uuid.uuid4().hex[:6].upper()}",
                partner_id=ctx_inr["partner_id"],
                attribution_id=ctx_inr["attribution_id"],
                organization_id=ctx_inr["customer_org_id"],
                entry_type="recurring_payment",
                status="eligible",
                commission_rate_bps=2000,
                eligible_amount_minor=5000,
                commission_amount_minor=1000,  # $10 (1,000 cents)
                currency="usd",
                created_at=now_utc - timedelta(days=1),
            ),
        ])
        db.commit()

    # Set independent thresholds: INR ₹1,000 (100000 paise -> excluded), USD $10 (1000 cents -> equal boundary included!)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE", 100000)
    monkeypatch.setattr(settings, "PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS", 1000)

    async def _check_thresh_and_comp_and_recon():
        eng, sf = _new_pg_async_session_factory()
        try:
            async with sf() as db:
                adm = (await db.execute(select(User).where(User.id == ctx_inr["admin_id"]))).scalar_one()

                # INR ₹500 < ₹1,000 threshold -> blocked cleanly in preview & batch creation
                inr_prev = await preview_payout_batch_async(
                    db,
                    payload=SimpleNamespace(
                        currency="inr",
                        settlement_period_start=now_utc - timedelta(days=3),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                    ),
                )
                assert inr_prev["eligible_partner_count"] == 0
                assert inr_prev["excluded_items"][0]["reason_code"] == "below_minimum_threshold"

                # USD $10 == $10 threshold -> included in preview & batch creation (equal boundary passes)
                usd_prev = await preview_payout_batch_async(
                    db,
                    payload=SimpleNamespace(
                        currency="usd",
                        settlement_period_start=now_utc - timedelta(days=3),
                        settlement_period_end=now_utc + timedelta(days=1),
                        partner_id=None,
                        include_pending_if_no_hold_policy=False,
                    ),
                )
                assert usd_prev["eligible_partner_count"] == 1
                assert usd_prev["total_payout_amount_minor"] == 1000

                # Test Admin $0 Comp Override Plan -> 0 PaymentTransaction & 0 new commissions
                before_tx = (await db.execute(select(func.count(PaymentTransaction.id)))).scalar_one()
                before_comm = (await db.execute(select(func.count(AgencyPartnerCommissionLedger.id)))).scalar_one()
                await override_organization_plan(
                    db,
                    admin_user=adm,
                    organization_id=ctx_inr["customer_org_id"],
                    new_plan="pro",
                    reason="Phase 1Q $0 comp test",
                )
                assert (await db.execute(select(func.count(PaymentTransaction.id)))).scalar_one() == before_tx
                assert (await db.execute(select(func.count(AgencyPartnerCommissionLedger.id)))).scalar_one() == before_comm

                # Seed 5 paid payouts (discrepancies on index 0 and index 4) to test cursor pagination (limit=2)
                bat = AgencyPartnerPayoutBatch(
                    id=uuid.uuid4(),
                    batch_reference=f"PBAT-RECON-{uuid.uuid4().hex[:6].upper()}",
                    currency="inr",
                    settlement_period_start=now_utc - timedelta(days=30),
                    settlement_period_end=now_utc - timedelta(days=10),
                    total_partners=1,
                    total_payout_amount_minor=5000,
                    status="completed",
                )
                db.add(bat)
                await db.flush()
                for idx in range(5):
                    db.add(
                        AgencyPartnerPayout(
                            id=uuid.uuid4(),
                            payout_reference=f"PAYOUT-R{idx}-{uuid.uuid4().hex[:5].upper()}",
                            batch_id=bat.id,
                            partner_id=ctx_inr["partner_id"],
                            payout_profile_id=ctx_inr["profile_id"],
                            payout_method_snapshot="upi",
                            masked_destination_snapshot="pg***@oksbi",
                            currency="inr",
                            settlement_period_start=bat.settlement_period_start - timedelta(days=idx + 1),
                            settlement_period_end=bat.settlement_period_end - timedelta(days=idx + 1),
                            gross_commission_amount_minor=1000,
                            reversal_amount_minor=0,
                            adjustment_amount_minor=0,
                            net_payout_amount_minor=1000 if idx not in (0, 4) else 999,
                            entry_count=1,
                            status="paid",
                            external_payment_reference="UTR-OK" if idx not in (0, 4) else None,
                            paid_at=now_utc if idx not in (0, 4) else None,
                            created_at=now_utc + timedelta(seconds=idx),
                        )
                    )
                await db.commit()

                # Page through with limit=2 manually via cursor
                p1 = await run_payout_reconciliation_async(db, dry_run=True, limit=2)
                assert p1["scanned_payouts"] == 2 and p1["has_more"] is True
                p2 = await run_payout_reconciliation_async(
                    db,
                    dry_run=True,
                    limit=2,
                    cursor_after_created_at=p1["next_cursor_created_at"],
                    cursor_after_id=p1["next_cursor_id"],
                )
                assert p2["scanned_payouts"] == 2 and p2["has_more"] is True
                p3 = await run_payout_reconciliation_async(
                    db,
                    dry_run=True,
                    limit=2,
                    cursor_after_created_at=p2["next_cursor_created_at"],
                    cursor_after_id=p2["next_cursor_id"],
                )
                assert p3["scanned_payouts"] == 1 and p3["has_more"] is False
                assert (p1["discrepancies_found"] + p2["discrepancies_found"] + p3["discrepancies_found"]) == 7

                # Single call with scan_all=True, limit=2 traverses all 5 payouts cleanly
                all_scan = await run_payout_reconciliation_async(db, dry_run=True, limit=2, scan_all=True)
                assert all_scan["scanned_payouts"] == 5
                assert all_scan["discrepancies_found"] == 7
                assert all_scan["has_more"] is False
        finally:
            await eng.dispose()

    asyncio.run(_check_thresh_and_comp_and_recon())
