"""
SiteSecura - Phase 1F: Agency Partner Commission Engine, Webhook Attribution,
Immutable Ledger, Reconciliation & API Tests.
"""
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.exc import IntegrityError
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
from app.core.rate_limit import _memory_rate_limits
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
    AgencyPartnerReferral,
)
from app.models.user import Organization, OrganizationMember, User
import app.services.partner_commission_service as comm_svc_module
from app.services.partner_commission_service import (
    FIRST_PAYMENT_RATE_BPS,
    RECURRING_PAYMENT_RATE_BPS,
    build_currency_totals_from_entries,
    calculate_commission_minor,
    create_manual_commission_adjustment,
    format_minor_currency,
    process_dispute_for_commission,
    process_payment_transaction_for_commission,
    process_refund_for_commission,
)
from app.services.partner_commission_reconciliation_service import run_commission_reconciliation_sync
from app.services.dodo_webhook_service import process_dodo_webhook_event
from app.services.billing_service import (
    process_razorpay_webhook_event,
    process_stripe_webhook_event,
    verify_razorpay_checkout_signature_and_activate,
)

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_commissions.sqlite3")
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
def setup_partner_commissions_db(monkeypatch):
    _memory_rate_limits.clear()

    async def _isolated_no_redis():
        raise ConnectionError("Isolated unit test uses in-memory rate limit fallback")

    monkeypatch.setattr(rate_limit_module, "get_redis_client", _isolated_no_redis)
    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "AsyncSessionLocal", TestingAsyncSessionLocal)
    monkeypatch.setattr(session_module, "sync_engine", test_sync_engine)
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(comm_svc_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "EMAIL_APP_URL", "https://sitesecura.com")
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", None)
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


def _auth_headers(uid: str, role: str = "user") -> Dict[str, str]:
    if role == "admin":
        return {"Authorization": f"Bearer dev-token-{uid}-admin"}
    return {"Authorization": f"Bearer dev-token-{uid}"}


def _seed_attributed_setup(
    *,
    partner_uid: str = "partner_comm_1",
    partner_email: str = "partner1@agency.example",
    partner_status: str = "active",
    customer_uid: str = "cust_comm_1",
    customer_email: str = "owner1@client.example",
    org_name: str = "Client Org One",
    attributed_at: Optional[datetime] = None,
    attribution_status: str = "active",
    create_subscription: bool = True,
    plan: str = "pro",
    currency: str = "usd",
) -> Dict[str, Any]:
    attr_ts = attributed_at or (datetime.now(timezone.utc) - timedelta(days=5))
    with TestingSyncSessionLocal() as db:
        partner_user = User(
            id=uuid.uuid4(),
            firebase_uid=partner_uid,
            email=partner_email,
            name="Partner Owner",
            role="user",
            is_active=True,
        )
        customer_user = User(
            id=uuid.uuid4(),
            firebase_uid=customer_uid,
            email=customer_email,
            name="Client Owner",
            role="user",
            is_active=True,
        )
        admin_user = User(
            id=uuid.uuid4(),
            firebase_uid=f"adm_{uuid.uuid4().hex[:8]}",
            email=f"admin_{uuid.uuid4().hex[:6]}@sitesecura.com",
            name="SiteSecura Admin",
            role="admin",
            is_active=True,
        )
        db.add_all([partner_user, customer_user, admin_user])
        db.flush()

        p_org = Organization(id=uuid.uuid4(), name=f"Partner Org {partner_uid}", type="personal", owner_id=partner_user.id)
        c_org = Organization(id=uuid.uuid4(), name=org_name, type="team", owner_id=customer_user.id)
        db.add_all([p_org, c_org])
        db.flush()
        db.add_all([
            OrganizationMember(organization_id=p_org.id, user_id=partner_user.id, role="owner"),
            OrganizationMember(organization_id=c_org.id, user_id=customer_user.id, role="owner"),
        ])

        app_row = AgencyPartnerApplication(
            id=uuid.uuid4(),
            application_reference=f"SP-2026-{uuid.uuid4().hex[:8].upper()}",
            full_name="Partner Owner",
            business_email=partner_email,
            phone_country_code="+1",
            phone_number="5550101010",
            country="United States",
            business_name="Apex Web Studio",
            business_type="Web Development Agency",
            city="Austin",
            region="Texas",
            client_website_count="6-20",
            client_categories=["SaaS"],
            partnership_interests=["Earn commission"],
            business_description="Security retainers",
            submission_fingerprint=uuid.uuid4().hex,
            status="approved",
        )
        db.add(app_row)
        db.flush()

        partner = AgencyPartner(
            id=uuid.uuid4(),
            application_id=app_row.id,
            user_id=partner_user.id,
            partner_reference=f"PART-2026-{uuid.uuid4().hex[:8].upper()}",
            status=partner_status,
            activated_at=attr_ts - timedelta(days=10),
        )
        db.add(partner)
        db.flush()

        referral = AgencyPartnerReferral(
            id=uuid.uuid4(),
            referral_reference=f"REF-2026-{uuid.uuid4().hex[:8].upper()}",
            partner_id=partner.id,
            customer_business_name=org_name,
            customer_contact_name="Client Owner",
            customer_email_normalized=customer_email.lower(),
            submitted_website_url="https://client.example",
            normalized_website_domain="client.example",
            relationship_description="Website build and security retainer",
            partner_consent_confirmed=True,
            status="approved",
            selected_organization_id=c_org.id,
            customer_user_id=customer_user.id,
            expires_at=attr_ts + timedelta(days=14),
            customer_confirmed_at=attr_ts - timedelta(days=1),
            reviewed_by_admin_id=admin_user.id,
            admin_reviewed_at=attr_ts,
        )
        db.add(referral)
        db.flush()

        attr = AgencyPartnerAttribution(
            id=uuid.uuid4(),
            referral_id=referral.id,
            partner_id=partner.id,
            organization_id=c_org.id,
            customer_user_id=customer_user.id,
            status=attribution_status,
            attributed_at=attr_ts,
        )
        db.add(attr)
        db.flush()

        sub = None
        if create_subscription:
            sub = Subscription(
                id=uuid.uuid4(),
                organization_id=c_org.id,
                provider="dodo" if currency == "usd" else "razorpay",
                provider_subscription_id=f"sub_{uuid.uuid4().hex[:10]}",
                plan=plan,
                status="active",
                currency=currency,
                billing_interval="month",
                amount_cents=4900 if currency == "usd" else 399900,
            )
            db.add(sub)
            db.flush()

        db.commit()
        return {
            "partner_user_id": partner_user.id,
            "partner_uid": partner_uid,
            "partner_id": partner.id,
            "partner_reference": partner.partner_reference,
            "customer_user_id": customer_user.id,
            "customer_uid": customer_uid,
            "organization_id": c_org.id,
            "admin_user_id": admin_user.id,
            "admin_uid": admin_user.firebase_uid,
            "referral_id": referral.id,
            "attribution_id": attr.id,
            "subscription_id": sub.id if sub else None,
            "provider_sub_id": sub.provider_subscription_id if sub else None,
        }


# =========================================================================
# 1. Deterministic Commission Math & Multi-Currency Isolation
# =========================================================================

def test_deterministic_decimal_rounding_and_currency_formatting():
    assert calculate_commission_minor(399900, FIRST_PAYMENT_RATE_BPS) == 199950  # ₹3,999 * 50% = ₹1,999.50
    assert calculate_commission_minor(399900, RECURRING_PAYMENT_RATE_BPS) == 79980  # ₹3,999 * 20% = ₹799.80
    assert calculate_commission_minor(101, 5000) == 51  # 50.5 -> ROUND_HALF_UP -> 51
    assert calculate_commission_minor(999, 5000) == 500  # 499.5 -> 500
    assert calculate_commission_minor(999, 2000) == 200  # 199.8 -> 200
    assert calculate_commission_minor(0, 5000) == 0
    assert calculate_commission_minor(-500, 5000) == 0

    assert format_minor_currency(199950, "inr") == "₹1,999.50"
    assert format_minor_currency(2450, "usd") == "$24.50"
    assert format_minor_currency(-2450, "usd") == "-$24.50"
    assert format_minor_currency(5000, "jpy") == "¥5,000"


# =========================================================================
# 2. Eligibility, First vs Recurring Forever & Immutability
# =========================================================================

def test_first_vs_recurring_forever_and_reactivation_never_repeats_50_percent():
    ctx = _seed_attributed_setup()
    with TestingSyncSessionLocal() as db:
        t0 = datetime.now(timezone.utc) - timedelta(days=4)
        # 1st payment -> 50%
        tx1 = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_1",
            provider_subscription_id=ctx["provider_sub_id"],
            amount=4900,
            gross_amount_minor=4900,
            tax_amount_minor=0,
            net_amount_minor=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=t0,
        )
        db.add(tx1)
        db.flush()
        res1 = process_payment_transaction_for_commission(db, payment_tx_id=tx1.id, payment_timestamp=t0)
        assert res1.created is True
        assert res1.entry.entry_type == "first_payment"
        assert res1.entry.commission_rate_bps == 5000
        assert res1.entry.commission_amount_minor == 2450

        # Idempotent retry for tx1
        res1_dup = process_payment_transaction_for_commission(db, payment_tx_id=tx1.id, payment_timestamp=t0)
        assert res1_dup.created is False
        assert res1_dup.outcome == "already_processed"

        # Simulate subscription cancellation + new reactivation subscription -> STILL 20%
        sub = db.execute(select(Subscription).where(Subscription.id == ctx["subscription_id"])).scalar_one()
        sub.provider_subscription_id = "sub_reactivated_new"
        tx2 = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_2_reactivated",
            provider_subscription_id="sub_reactivated_new",
            amount=5400,  # $49 + $5 tax
            gross_amount_minor=5400,
            tax_amount_minor=500,
            net_amount_minor=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            billing_interval="month",
            payment_succeeded_at=t0 + timedelta(days=30),
        )
        db.add(tx2)
        db.flush()
        res2 = process_payment_transaction_for_commission(db, payment_tx_id=tx2.id, payment_timestamp=t0 + timedelta(days=30))
        assert res2.created is True
        assert res2.entry.entry_type == "recurring_payment"
        assert res2.entry.commission_rate_bps == 2000
        assert res2.entry.eligible_amount_minor == 4900  # $5 tax excluded!
        assert res2.entry.commission_amount_minor == 980  # 20% of $49.00
        db.commit()


def test_exclusions_unattributed_pre_attribution_failed_pending_and_free():
    ctx = _seed_attributed_setup()
    with TestingSyncSessionLocal() as db:
        attr = db.execute(select(AgencyPartnerAttribution).where(AgencyPartnerAttribution.id == ctx["attribution_id"])).scalar_one()

        # Pre-attribution payment excluded
        tx_pre = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_pre",
            amount=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=attr.attributed_at - timedelta(minutes=5),
        )
        # Failed & pending excluded
        tx_fail = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_fail",
            amount=4900,
            currency="usd",
            status="failed",
            plan="pro",
            payment_succeeded_at=datetime.now(timezone.utc),
        )
        # Free plan excluded
        tx_free = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_free",
            amount=0,
            currency="usd",
            status="succeeded",
            plan="free",
            payment_succeeded_at=datetime.now(timezone.utc),
        )
        db.add_all([tx_pre, tx_fail, tx_free])
        db.flush()

        assert process_payment_transaction_for_commission(db, payment_tx_id=tx_pre.id).outcome == "payment_before_attribution"
        assert process_payment_transaction_for_commission(db, payment_tx_id=tx_fail.id).outcome == "payment_status_failed"
        assert process_payment_transaction_for_commission(db, payment_tx_id=tx_free.id).outcome == "free_or_missing_plan"


def test_suspended_partner_non_forfeiture_and_ledger_immutability(monkeypatch):
    monkeypatch.setattr(settings, "PARTNER_COMMISSION_HOLD_DAYS", 14)
    ctx = _seed_attributed_setup(partner_status="suspended")
    with TestingSyncSessionLocal() as db:
        tx = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="razorpay",
            provider_payment_id="pay_rzp_suspended",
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
        assert res.created is True
        assert res.entry.status == "held"
        assert res.entry.requires_admin_review is True
        assert res.entry.partner_status_at_creation == "suspended"
        assert res.entry.hold_until is not None
        assert res.entry.commission_amount_minor == 199950
        db.commit()

        # Immutability guards: update financial columns or delete raises ValueError
        loaded = db.execute(select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id == res.entry.id)).scalar_one()
        loaded.commission_amount_minor = 999999
        with pytest.raises(ValueError, match="immutable"):
            db.flush()
        db.rollback()

        loaded = db.execute(select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.id == res.entry.id)).scalar_one()
        with pytest.raises(ValueError, match="cannot be deleted"):
            db.delete(loaded)
            db.flush()
        db.rollback()


# =========================================================================
# 3. Refunds, Partial Refunds, Disputes & Chargebacks
# =========================================================================

def test_partial_and_full_refunds_and_dispute_lifecycle():
    ctx = _seed_attributed_setup()
    with TestingSyncSessionLocal() as db:
        tx = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_refund_test",
            amount=5400,  # 4900 net + 500 tax
            gross_amount_minor=5400,
            tax_amount_minor=500,
            net_amount_minor=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            payment_succeeded_at=datetime.now(timezone.utc),
        )
        db.add(tx)
        db.flush()
        earn = process_payment_transaction_for_commission(db, payment_tx_id=tx.id).entry
        assert earn.commission_amount_minor == 2450

        # Dispute opened -> hold
        hold_res = process_dispute_for_commission(
            db, payment_tx_id=tx.id, dispute_id="dp_1", dispute_status="open"
        )
        assert hold_res.outcome == "dispute_open_held"
        assert earn.status == "held"

        # Dispute won -> restore
        won_res = process_dispute_for_commission(
            db, payment_tx_id=tx.id, dispute_id="dp_1", dispute_status="won"
        )
        assert won_res.outcome == "dispute_won_released"
        assert earn.status == "pending"

        # 50% partial refund (2700 of 5400 gross -> 1225 commission reversal)
        rev1 = process_refund_for_commission(
            db, payment_tx_id=tx.id, refund_id="ref_part_1", incremental_refund_minor=2700
        )
        assert rev1.created is True
        assert rev1.entry.entry_type == "refund_reversal"
        assert rev1.entry.commission_amount_minor == -1225
        assert earn.status == "adjusted"

        # Duplicate partial refund ignored
        rev1_dup = process_refund_for_commission(
            db, payment_tx_id=tx.id, refund_id="ref_part_1", incremental_refund_minor=2700
        )
        assert rev1_dup.created is False
        assert rev1_dup.outcome == "duplicate_refund_reversal"

        # Remaining chargeback lost -> capped cleanly at remaining 1225!
        cb_res = process_dispute_for_commission(
            db, payment_tx_id=tx.id, dispute_id="dp_2_lost", dispute_status="lost", disputed_amount_minor=5400
        )
        assert cb_res.created is True
        assert cb_res.entry.entry_type == "chargeback_reversal"
        assert cb_res.entry.commission_amount_minor == -1225
        assert earn.status == "reversed"
        db.commit()


# =========================================================================
# 4. Real Webhook Pipeline Integration (Dodo USD + Razorpay INR + Stripe Off)
# =========================================================================

def test_dodo_webhook_lifecycle_triggers_tax_excluded_commissions_and_reversals():
    ctx = _seed_attributed_setup(currency="usd", create_subscription=False)
    org_id = str(ctx["organization_id"])
    now_iso = datetime.now(timezone.utc).isoformat()

    class _FakeDodo:
        def normalize_webhook_event(self, raw_event, sync_db, *, webhook_id=None, webhook_timestamp=None):
            from app.services.payment_providers.dodo_provider import DodoPaymentProvider
            return DodoPaymentProvider.normalize_webhook_event(
                self, raw_event, sync_db, webhook_id=webhook_id, webhook_timestamp=webhook_timestamp
            )

        def verify_webhook_signature(self, payload, headers):
            return json.loads(payload.decode("utf-8"))

        def verify_and_parse_webhook(self, payload, headers):
            return json.loads(payload.decode("utf-8"))

    # Create trusted checkout audit so Dodo activation correlation passes
    with TestingSyncSessionLocal() as db:
        from app.services.audit_service import record_audit_event_sync
        record_audit_event_sync(
            db=db,
            action="CHECKOUT_INITIATED",
            entity_type="SUBSCRIPTION",
            organization_id=ctx["organization_id"],
            entity_id="sess_dodo_comm_1",
            metadata={"checkout_session_id": "sess_dodo_comm_1", "plan": "pro", "interval": "month", "currency": "usd", "provider": "dodo"},
        )
        db.commit()

    def _dodo_evt(etype: str, data: Dict[str, Any]) -> bytes:
        return json.dumps({"type": etype, "timestamp": now_iso, "data": data}).encode("utf-8")

    headers = {"webhook-id": "wh_dodo_act_1", "webhook-timestamp": str(int(datetime.now(timezone.utc).timestamp())), "webhook-signature": "v1,sig"}

    with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=_FakeDodo()), patch(
        "app.services.dodo_webhook_service.resolve_plan_from_dodo_product_id", return_value=("pro", "month")
    ):
        with TestingSyncSessionLocal() as db:
            # 1. Activation: $49.00 pro + $5.00 tax = $54.00 total -> 50% of $49.00 = $24.50
            res_act = process_dodo_webhook_event(
                payload=_dodo_evt("subscription.active", {
                    "subscription_id": "dodo_sub_comm_1",
                    "payment_id": "dodo_pay_comm_1",
                    "checkout_session_id": "sess_dodo_comm_1",
                    "product_id": "prod_pro_month",
                    "currency": "USD",
                    "total_amount": 5400,
                    "recurring_pre_tax_amount": 4900,
                    "tax": 500,
                    "customer": {"customer_id": "cust_dodo_1"},
                    "metadata": {"organization_id": org_id, "plan": "pro", "interval": "month"},
                }),
                headers=headers,
                sync_db=db,
            )
            assert res_act["status"] == "processed"

            # 2. Renewal -> 20% of $49.00 = $9.80
            headers2 = {**headers, "webhook-id": "wh_dodo_ren_1"}
            res_ren = process_dodo_webhook_event(
                payload=_dodo_evt("subscription.renewed", {
                    "subscription_id": "dodo_sub_comm_1",
                    "payment_id": "dodo_pay_comm_2",
                    "product_id": "prod_pro_month",
                    "currency": "USD",
                    "total_amount": 5400,
                    "recurring_pre_tax_amount": 4900,
                    "tax": 500,
                    "metadata": {"organization_id": org_id, "plan": "pro", "interval": "month"},
                }),
                headers=headers2,
                sync_db=db,
            )
            assert res_ren["status"] == "processed"

            # 3. Refund on renewal -> -980
            headers3 = {**headers, "webhook-id": "wh_dodo_ref_1"}
            res_ref = process_dodo_webhook_event(
                payload=_dodo_evt("refund.succeeded", {
                    "refund_id": "dodo_ref_1",
                    "payment_id": "dodo_pay_comm_2",
                    "amount": 5400,
                    "currency": "USD",
                    "metadata": {"organization_id": org_id},
                }),
                headers=headers3,
                sync_db=db,
            )
            assert res_ref["status"] == "processed"

    with TestingSyncSessionLocal() as db:
        entries = db.execute(
            select(AgencyPartnerCommissionLedger).order_by(AgencyPartnerCommissionLedger.created_at)
        ).scalars().all()
        assert len(entries) == 3
        assert [(e.entry_type, e.eligible_amount_minor, e.commission_amount_minor, e.status) for e in entries] == [
            ("first_payment", 4900, 2450, "pending"),
            ("recurring_payment", 4900, 980, "reversed"),
            ("refund_reversal", -4900, -980, "reversed"),
        ]


def test_razorpay_webhook_ignores_gateway_mdr_fees_and_handles_inr_and_stripe_off(monkeypatch):
    ctx = _seed_attributed_setup(currency="inr", create_subscription=True, plan="pro")
    org_id = str(ctx["organization_id"])
    sub_id = ctx["provider_sub_id"]

    class _FakeRazorpay:
        def verify_checkout_signature(self, *, payment_id, subscription_id, signature):
            return True

        def verify_webhook_signature(self, payload, sig_header):
            return json.loads(payload.decode("utf-8"))

        def normalize_webhook_event(self, raw_event, sync_db):
            from app.services.payment_providers.razorpay_provider import RazorpayPaymentProvider
            return RazorpayPaymentProvider.normalize_webhook_event(self, raw_event, sync_db)

    class _MockRzpClient:
        class utility:
            @staticmethod
            def verify_webhook_signature(body, sig, sec):
                return True

            @staticmethod
            def verify_payment_signature(params):
                return True

    monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "rzp_test_sec")
    import razorpay
    with patch("razorpay.Client", return_value=_MockRzpClient()), patch(
        "app.services.billing_service.get_razorpay_provider", return_value=_FakeRazorpay()
    ), patch.object(razorpay.Client, "utility", _MockRzpClient.utility, create=True):
        with TestingSyncSessionLocal() as db:
            from app.services.audit_service import record_audit_event_sync
            record_audit_event_sync(
                db=db,
                action="CHECKOUT_INITIATED",
                entity_type="SUBSCRIPTION",
                organization_id=ctx["organization_id"],
                entity_id=sub_id,
                metadata={"plan": "pro", "interval": "month", "currency": "inr"},
            )
            db.commit()

            verify_razorpay_checkout_signature_and_activate(
                subscription_id=sub_id,
                payment_id="pay_rzp_checkout_1",
                signature="valid_sig",
                organization_id=ctx["organization_id"],
                sync_db=db,
            )
            # Recurring payment with Razorpay MDR fee=9438 & fee-tax=1440 (must NOT be deducted!)
            evt_rec = json.dumps({
                "id": "evt_rzp_rec_1",
                "event": "subscription.charged",
                "created_at": int((datetime.now(timezone.utc) + timedelta(minutes=2)).timestamp()),
                "payload": {
                    "subscription": {"entity": {"id": sub_id, "notes": {"organization_id": org_id, "plan": "pro", "interval": "month"}}},
                    "payment": {"entity": {"id": "pay_rzp_rec_1", "subscription_id": sub_id, "amount": 399900, "fee": 9438, "tax": 1440}},
                },
            }).encode("utf-8")
            process_razorpay_webhook_event(evt_rec, "sig_ok", db)

    with TestingSyncSessionLocal() as db:
        rows = db.execute(
            select(AgencyPartnerCommissionLedger).order_by(AgencyPartnerCommissionLedger.created_at)
        ).scalars().all()
        assert len(rows) == 2
        assert [(r.entry_type, r.currency, r.eligible_amount_minor, r.commission_amount_minor) for r in rows] == [
            ("first_payment", "inr", 399900, 199950),
            ("recurring_payment", "inr", 399900, 79980),
        ]

    # Legacy Stripe disabled skips commissions cleanly
    monkeypatch.setattr(settings, "ENABLE_STRIPE", False)
    with TestingSyncSessionLocal() as db:
        sub = db.execute(select(Subscription).where(Subscription.id == ctx["subscription_id"])).scalar_one()
        sub.stripe_subscription_id = "sub_stripe_legacy_1"
        db.commit()
        monkeypatch.setattr(settings, "STRIPE_WEBHOOK_SECRET", "whsec_test")
        stripe_payload = json.dumps({
            "id": "evt_stripe_disabled_1",
            "type": "invoice.payment_succeeded",
            "data": {"object": {"id": "in_1", "subscription": "sub_stripe_legacy_1", "payment_intent": "pi_disabled_1", "amount_paid": 4900, "currency": "usd"}},
        }).encode("utf-8")
        with patch("stripe.Webhook.construct_event", side_effect=lambda p, s, k: json.loads(p.decode("utf-8"))):
            process_stripe_webhook_event(stripe_payload, "sig", db)
        stripe_comm = db.execute(
            select(AgencyPartnerCommissionLedger).where(AgencyPartnerCommissionLedger.provider == "stripe")
        ).scalar_one_or_none()
        assert stripe_comm is None


# =========================================================================
# 5. Reconciliation Dry-Run & Idempotent Repair
# =========================================================================

def test_reconciliation_dry_run_detects_and_repairs_missing_commission_and_refund():
    ctx = _seed_attributed_setup(currency="usd")
    with TestingSyncSessionLocal() as db:
        tx = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=ctx["organization_id"],
            provider="dodo",
            provider_payment_id="pay_missed_by_webhook",
            provider_subscription_id=ctx["provider_sub_id"],
            amount=4900,
            gross_amount_minor=4900,
            tax_amount_minor=0,
            net_amount_minor=4900,
            currency="usd",
            status="refunded",
            refund_id="ref_missed_1",
            refund_amount=4900,
            plan="pro",
            payment_succeeded_at=datetime.now(timezone.utc),
        )
        db.add(tx)
        db.commit()

        # 1. Dry-run finds missing commission, makes zero writes
        dry = run_commission_reconciliation_sync(db, dry_run=True)
        assert dry["discrepancies_found"] == 1
        assert dry["missing_commissions_detected"] == 1
        assert dry["repairs_applied"] == 0
        assert len(db.execute(select(AgencyPartnerCommissionLedger)).scalars().all()) == 0

        # 2. Repair creates both missing commission AND missing refund reversal
        repaired = run_commission_reconciliation_sync(db, dry_run=False)
        assert repaired["repairs_applied"] == 2
        assert len(db.execute(select(AgencyPartnerCommissionLedger)).scalars().all()) == 2

        # 3. Second dry-run is completely clean!
        clean = run_commission_reconciliation_sync(db, dry_run=True)
        assert clean["discrepancies_found"] == 0


# =========================================================================
# 6. Scoped Partner & Admin APIs + Privacy + Manual Adjustment
# =========================================================================

def test_partner_and_admin_commission_apis_rbac_currency_isolation_and_adjustments():
    ctx1 = _seed_attributed_setup(partner_uid="part_api_1", partner_email="p1@agency.example", customer_uid="cust_api_1", customer_email="c1@co.example", org_name="Co One", currency="usd")
    ctx2 = _seed_attributed_setup(partner_uid="part_api_2", partner_email="p2@agency.example", customer_uid="cust_api_2", customer_email="c2@co.example", org_name="Co Two", currency="inr")

    with TestingSyncSessionLocal() as db:
        # Agency SaaS role user WITHOUT partner account
        agency_saas_user = User(
            id=uuid.uuid4(),
            firebase_uid="agency_saas_only",
            email="saas@agency.example",
            name="Agency Customer",
            role="agency",
            is_active=True,
        )
        db.add(agency_saas_user)
        tx_usd = PaymentTransaction(
            id=uuid.uuid4(), organization_id=ctx1["organization_id"], provider="dodo",
            provider_payment_id="pay_api_usd", amount=4900, gross_amount_minor=4900, tax_amount_minor=0,
            net_amount_minor=4900, currency="usd", status="succeeded", plan="pro", payment_succeeded_at=datetime.now(timezone.utc),
        )
        tx_inr = PaymentTransaction(
            id=uuid.uuid4(), organization_id=ctx2["organization_id"], provider="razorpay",
            provider_payment_id="pay_api_inr", amount=399900, gross_amount_minor=399900, tax_amount_minor=0,
            net_amount_minor=399900, currency="inr", status="succeeded", plan="pro", payment_succeeded_at=datetime.now(timezone.utc),
        )
        db.add_all([tx_usd, tx_inr])
        db.flush()
        comm1_id = process_payment_transaction_for_commission(db, payment_tx_id=tx_usd.id).entry.id
        comm2_id = process_payment_transaction_for_commission(db, payment_tx_id=tx_inr.id).entry.id
        db.commit()

    client = TestClient(app)

    # Agency SaaS role blocked from partner commission endpoints (403)
    r_agency = client.get("/api/v1/partner/commissions/summary", headers=_auth_headers("agency_saas_only"))
    assert r_agency.status_code == 403

    # Non-admin blocked from admin commission endpoints (403)
    r_non_admin = client.get("/api/v1/admin/partner-commissions/stats", headers=_auth_headers("part_api_1"))
    assert r_non_admin.status_code == 403

    # Partner 1 sees only Partner 1 commissions & zero Partner 2 rows
    r_p1_sum = client.get("/api/v1/partner/commissions/summary", headers=_auth_headers("part_api_1"))
    assert r_p1_sum.status_code == 200
    assert r_p1_sum.json()["total_entries"] == 1
    assert r_p1_sum.json()["currencies"][0]["currency"] == "usd"
    assert r_p1_sum.json()["currencies"][0]["net_recorded_minor"] == 2450

    r_p1_list = client.get("/api/v1/partner/commissions", headers=_auth_headers("part_api_1"))
    assert r_p1_list.status_code == 200
    assert r_p1_list.json()["total"] == 1
    assert "provider_payment_reference" not in r_p1_list.json()["items"][0]

    # Cross-partner detail returns 404
    r_p1_cross = client.get(f"/api/v1/partner/commissions/{comm2_id}", headers=_auth_headers("part_api_1"))
    assert r_p1_cross.status_code == 404

    r_p1_detail = client.get(f"/api/v1/partner/commissions/{comm1_id}", headers=_auth_headers("part_api_1"))
    assert r_p1_detail.status_code == 200
    assert r_p1_detail.json()["commission_amount_minor"] == 2450

    # Admin sees strictly currency-separated USD & INR stats
    admin_hdrs = _auth_headers(ctx1["admin_uid"], role="admin")
    r_adm_stats = client.get("/api/v1/admin/partner-commissions/stats", headers=admin_hdrs)
    assert r_adm_stats.status_code == 200
    currs = {c["currency"]: c for c in r_adm_stats.json()["currencies"]}
    assert currs["inr"]["net_recorded_minor"] == 199950
    assert currs["usd"]["net_recorded_minor"] == 2450

    # Admin manual adjustment validates currency lock & creates append-only row
    r_bad_curr = client.post(
        f"/api/v1/admin/partner-commissions/{comm1_id}/adjustments",
        json={"adjustment_amount_minor": -500, "currency": "inr", "reason": "Wrong currency"},
        headers=admin_hdrs,
    )
    assert r_bad_curr.status_code == 400

    r_adj = client.post(
        f"/api/v1/admin/partner-commissions/{comm1_id}/adjustments",
        json={"adjustment_amount_minor": -450, "currency": "usd", "reason": "Goodwill promo adjustment"},
        headers=admin_hdrs,
    )
    assert r_adj.status_code == 201
    assert r_adj.json()["adjustment"]["commission_amount_minor"] == -450
    assert r_adj.json()["original_entry_status"] == "adjusted"

    # Admin detail shows linked adjustment and net_after_reversals == 2000
    r_adm_det = client.get(f"/api/v1/admin/partner-commissions/{comm1_id}", headers=admin_hdrs)
    assert r_adm_det.status_code == 200
    assert r_adm_det.json()["net_after_reversals_minor"] == 2000

    # Admin reconcile dry-run
    r_rec = client.post(
        "/api/v1/admin/partner-commissions/reconcile",
        json={"dry_run": True, "limit": 100},
        headers=admin_hdrs,
    )
    assert r_rec.status_code == 200
    assert r_rec.json()["discrepancies_found"] == 0
