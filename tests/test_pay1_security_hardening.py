"""
SiteSecura PAY-1 — Payment Security, Webhook Idempotency, Cross-Provider Isolation,
RBAC, Return URL Validation, Request Size & Rate-Limit Regression Suite.
Runs against isolated SQLite + mocked Redis/gateways with zero live network calls.
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker
from standardwebhooks import Webhook

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app as fastapi_app
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.models  # noqa: F401
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription
from app.models.user import Organization, OrganizationMember, User
from app.services.billing_service import (
    process_razorpay_webhook_event,
    sanitize_return_url,
    verify_razorpay_checkout_signature_and_activate,
)
from app.services.dodo_webhook_service import process_dodo_webhook_event
from app.services.payment_providers import RazorpayPaymentProvider, StripePaymentProvider

TEST_RZP_KEY_SECRET = "rzp_unit_secret_key_for_pay1"
TEST_RZP_WH_SECRET = "rzp_unit_whsec_for_pay1_tests"
TEST_DODO_WH_SECRET = "whsec_" + base64.b64encode(b"pay1-dodo-webhook-secret-32byte!").decode("ascii")


def _sign_rzp_checkout(payment_id: str, subscription_id: str, secret: str = TEST_RZP_KEY_SECRET) -> str:
    return hmac.new(secret.encode("utf-8"), f"{payment_id}|{subscription_id}".encode("utf-8"), hashlib.sha256).hexdigest()


def _sign_rzp_webhook(payload_dict: dict | bytes, secret: str = TEST_RZP_WH_SECRET, event_id: str = "evt_pay1_rzp_001") -> tuple[bytes, str, dict]:
    raw = payload_dict if isinstance(payload_dict, bytes) else json.dumps(payload_dict).encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    headers = {
        "Content-Type": "application/json",
        "X-Razorpay-Signature": sig,
        "X-Razorpay-Event-Id": event_id,
    }
    return raw, sig, headers


def _sign_dodo_webhook(payload_dict: dict, msg_id: str = "msg_pay1_dodo_1") -> tuple[bytes, dict]:
    raw = json.dumps(payload_dict).encode("utf-8")
    now = datetime.now(timezone.utc)
    sig = Webhook(TEST_DODO_WH_SECRET).sign(msg_id, now, raw.decode("utf-8"))
    return raw, {
        "Content-Type": "application/json",
        "webhook-id": msg_id,
        "webhook-timestamp": str(int(now.timestamp())),
        "webhook-signature": sig,
    }


@pytest.fixture()
def isolated_db(tmp_path):
    db_file = tmp_path / "pay1_security.sqlite3"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )

    @event.listens_for(engine, "connect")
    def _set_sqlite_isolation(dbapi_connection, _connection_record):
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _emit_sqlite_begin(conn):
        # Prevent pysqlite from dropping BEGIN and autocommitting RELEASE SAVEPOINT
        # mid-transaction, while serializing concurrent writers cleanly under SQLite
        # where SELECT ... FOR UPDATE is unavailable.
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    try:
        yield SessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def reset_state(monkeypatch):
    _memory_rate_limits.clear()
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_pay1_unit")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", TEST_RZP_KEY_SECRET)
    monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", TEST_RZP_WH_SECRET)
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_pay1_test_key")
    monkeypatch.setattr(settings, "DODO_WEBHOOK_SECRET", TEST_DODO_WH_SECRET)
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_pay1_pro_m")
    yield
    fastapi_app.dependency_overrides.pop(get_current_auth_context, None)


# =========================================================================
# PAY-1B & PAY-1C — Razorpay Checkout & Fail-Closed Webhook Verification
# =========================================================================
def test_razorpay_checkout_signature_matrix(monkeypatch):
    prov = RazorpayPaymentProvider()
    valid_sig = _sign_rzp_checkout("pay_123", "sub_123")
    assert prov.verify_checkout_signature("pay_123", "sub_123", valid_sig) is True
    assert prov.verify_checkout_signature("pay_123", "sub_123", "0" * 64) is False
    assert prov.verify_checkout_signature("pay_123", "sub_123", "") is False
    assert prov.verify_checkout_signature("pay_123", "sub_123", None) is False  # type: ignore[arg-type]
    assert prov.verify_checkout_signature("pay_123", "sub_123", "not-valid-hex!") is False
    assert prov.verify_checkout_signature("pay_other", "sub_123", valid_sig) is False

    for env_name in ("development", "staging", "production"):
        monkeypatch.setattr(settings, "ENVIRONMENT", env_name)
        assert prov.verify_checkout_signature("pay_1", "sub_real", "mock_sig_123456") is False
        assert prov.verify_checkout_signature("pay_1", "sub_mock_rzp_123", "mock_sig_123456") is False
        assert prov.verify_checkout_signature("pay_1", "sub_mock_rzp_123", _sign_rzp_checkout("pay_1", "sub_mock_rzp_123")) is False

    # Missing or placeholder RAZORPAY_KEY_SECRET fails closed in all environments
    for env_name in ("development", "staging", "production"):
        monkeypatch.setattr(settings, "ENVIRONMENT", env_name)
        monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "")
        assert prov.verify_checkout_signature("pay_123", "sub_123", valid_sig) is False
        monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "rzp_test_placeholder_secret")
        assert prov.verify_checkout_signature("pay_123", "sub_123", valid_sig) is False


def test_razorpay_webhook_verification_fail_closed_across_environments(monkeypatch):
    prov = RazorpayPaymentProvider()
    payload = {"entity": "event", "event": "subscription.activated", "payload": {}}
    raw, sig, _ = _sign_rzp_webhook(payload)

    assert prov.verify_webhook_signature(raw, sig)["event"] == "subscription.activated"

    for env_name in ("development", "staging", "production"):
        monkeypatch.setattr(settings, "ENVIRONMENT", env_name)
        monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "")
        with pytest.raises(ValueError) as exc_missing:
            prov.verify_webhook_signature(raw, sig)
        assert TEST_RZP_WH_SECRET not in str(exc_missing.value)

        monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", "rzp_whsec_placeholder_value")
        with pytest.raises(ValueError):
            prov.verify_webhook_signature(raw, sig)

        monkeypatch.setattr(settings, "RAZORPAY_WEBHOOK_SECRET", TEST_RZP_WH_SECRET)
        with pytest.raises(ValueError) as exc_bad:
            prov.verify_webhook_signature(raw, "a" * 64)
        assert TEST_RZP_WH_SECRET not in str(exc_bad.value)


# =========================================================================
# PAY-1A & PAY-1E — Cross-Provider Isolation & Monotonic Event Ordering
# =========================================================================
def test_cross_provider_and_replacement_razorpay_isolation(isolated_db):
    db = isolated_db()
    org = Organization(id=uuid.uuid4(), name="Switch Org")
    user = User(id=uuid.uuid4(), firebase_uid="fb_sw1", email="sw@example.com", name="Owner", role="owner", organization_id=org.id)
    db.add_all([org, user])

    t0 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    t1 = t0 + timedelta(hours=1)

    # Scenario A: Organization had R1, then activated Dodo D1
    sub = Subscription(
        organization_id=org.id,
        provider="dodo",
        provider_customer_id="cus_dodo_1",
        provider_subscription_id="sub_dodo_active_1",
        razorpay_subscription_id="sub_rzp_old_1",
        plan="pro",
        billing_interval="month",
        currency="usd",
        status="active",
        last_webhook_event_at=t1,
        last_payment_succeeded_at=t1,
    )
    db.add(sub)
    db.commit()

    # Delayed Razorpay cancel, halt, fail, and old charge for R1 arrive AFTER Dodo activation
    for idx, (evt_name, extra_payload) in enumerate(
        [
            ("subscription.cancelled", {}),
            ("subscription.halted", {}),
            ("payment.failed", {"payment": {"entity": {"id": "pay_rzp_fail_old", "subscription_id": "sub_rzp_old_1", "amount": 79900}}}),
            ("subscription.charged", {"payment": {"entity": {"id": "pay_rzp_chg_old", "subscription_id": "sub_rzp_old_1", "amount": 79900}}}),
        ],
        start=1,
    ):
        payload = {
            "entity": "event",
            "event": evt_name,
            "created_at": int(t0.timestamp()),
            "payload": {
                "subscription": {"entity": {"id": "sub_rzp_old_1", "notes": {"organization_id": str(org.id), "plan": "basic"}}},
                **extra_payload,
            },
        }
        raw, sig, hdrs = _sign_rzp_webhook(payload, event_id=f"evt_old_r1_{idx}")
        res = process_razorpay_webhook_event(raw, sig, db, headers=hdrs)
        assert res["status"] == "ignored"

        db.refresh(sub)
        assert sub.provider == "dodo"
        assert sub.provider_subscription_id == "sub_dodo_active_1"
        assert sub.plan == "pro"
        assert sub.status == "active"

    # Scenario B & C: Replacement Razorpay subscription R2 rejects events from R1 or wrong sub ID
    sub.provider = "razorpay"
    sub.provider_subscription_id = "sub_rzp_new_2"
    sub.razorpay_subscription_id = "sub_rzp_new_2"
    sub.currency = "inr"
    sub.status = "active"
    sub.plan = "agency"
    sub.last_webhook_event_at = t1
    db.commit()

    for bad_sub_id, evt_id in [("sub_rzp_old_1", "evt_cancel_r1_late"), ("sub_wrong_999", "evt_cancel_wrong")]:
        p_cancel = {
            "entity": "event",
            "event": "subscription.cancelled",
            "created_at": int((t1 + timedelta(minutes=5)).timestamp()),
            "payload": {"subscription": {"entity": {"id": bad_sub_id, "notes": {"organization_id": str(org.id)}}}},
        }
        raw, sig, hdrs = _sign_rzp_webhook(p_cancel, event_id=evt_id)
        res = process_razorpay_webhook_event(raw, sig, db, headers=hdrs)
        assert res["status"] == "ignored"
        assert res["reason"] == "subscription_id_mismatch"
        db.refresh(sub)
        assert sub.status == "active"
        assert sub.plan == "agency"
        assert sub.razorpay_subscription_id == "sub_rzp_new_2"

    # Scenario E: Stale older payment.failed (timestamp before last_payment_succeeded_at) rejected even for matching R2
    p_stale = {
        "entity": "event",
        "event": "payment.failed",
        "created_at": int(t0.timestamp()),
        "payload": {
            "subscription": {"entity": {"id": "sub_rzp_new_2", "notes": {"organization_id": str(org.id)}}},
            "payment": {"entity": {"id": "pay_stale_fail", "subscription_id": "sub_rzp_new_2", "amount": 799900}},
        },
    }
    raw_s, sig_s, hdrs_s = _sign_rzp_webhook(p_stale, event_id="evt_stale_fail_r2")
    res_s = process_razorpay_webhook_event(raw_s, sig_s, db, headers=hdrs_s)
    assert res_s["status"] == "ignored"
    db.refresh(sub)
    assert sub.status == "active"

    # Scenario D: Duplicate valid failure does not re-transition or double-record
    p_valid_fail = {
        "entity": "event",
        "event": "payment.failed",
        "created_at": int((t1 + timedelta(minutes=10)).timestamp()),
        "payload": {
            "subscription": {"entity": {"id": "sub_rzp_new_2", "notes": {"organization_id": str(org.id)}}},
            "payment": {"entity": {"id": "pay_fail_dup_1", "subscription_id": "sub_rzp_new_2", "amount": 799900}},
        },
    }
    raw_f, sig_f, hdrs_f = _sign_rzp_webhook(p_valid_fail, event_id="evt_fail_dup_01")
    assert process_razorpay_webhook_event(raw_f, sig_f, db, headers=hdrs_f)["status"] == "processed"
    assert process_razorpay_webhook_event(raw_f, sig_f, db, headers=hdrs_f)["reason"] == "duplicate"
    db.refresh(sub)
    assert sub.status == "past_due"
    db.close()


def test_razorpay_missing_created_at_does_not_fabricate_utc_now(isolated_db):
    db = isolated_db()
    prov = RazorpayPaymentProvider()
    org_id = uuid.uuid4()
    ev = prov.normalize_webhook_event(
        {
            "event": "subscription.activated",
            "payload": {
                "subscription": {"entity": {"id": "sub_undated_1", "notes": {"organization_id": str(org_id), "plan": "pro"}}},
                "payment": {"entity": {"id": "pay_undated_1", "amount": 399900}},
            },
        },
        db,
        webhook_event_id="evt_undated_001",
    )
    assert ev.event_timestamp is None
    assert ev.provider_event_id == "evt_undated_001"
    db.close()


# =========================================================================
# PAY-1D & PAY-1F — Webhook Header Contract, Recovery & Checkout Concurrency
# =========================================================================
def test_razorpay_webhook_header_idempotency_and_failure_recovery(isolated_db):
    db = isolated_db()
    org = Organization(id=uuid.uuid4(), name="Idemp Org")
    db.add(org)
    db.commit()

    payload = {
        "entity": "event",
        "event": "subscription.activated",
        "created_at": int(datetime.now(timezone.utc).timestamp()),
        "payload": {
            "subscription": {"entity": {"id": "sub_idemp_1", "notes": {"organization_id": str(org.id), "plan": "basic", "interval": "month"}}},
            "payment": {"entity": {"id": "pay_idemp_1", "amount": 79900}},
        },
    }
    raw, sig, hdrs = _sign_rzp_webhook(payload, event_id="evt_http_rzp_01")

    with patch("app.api.v1.billing.get_sync_db", side_effect=lambda: isolated_db()):
        client = TestClient(fastapi_app)

        # Missing X-Razorpay-Event-Id -> 400
        no_id_hdrs = {"Content-Type": "application/json", "X-Razorpay-Signature": sig}
        r_missing = client.post("/api/v1/billing/webhooks/razorpay", content=raw, headers=no_id_hdrs)
        assert r_missing.status_code == 400
        assert r_missing.json()["detail"] == "Invalid webhook payload or signature"

        # Malformed X-Razorpay-Event-Id -> 400
        bad_id_hdrs = {**hdrs, "X-Razorpay-Event-Id": "bad event id!!"}
        r_bad = client.post("/api/v1/billing/webhooks/razorpay", content=raw, headers=bad_id_hdrs)
        assert r_bad.status_code == 400

        # Valid webhook succeeds and persists to PaymentWebhookEvent
        r_ok = client.post("/api/v1/billing/webhooks/razorpay", content=raw, headers=hdrs)
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "processed"

        # Duplicate X-Razorpay-Event-Id -> 200 duplicate ignored
        r_dup = client.post("/api/v1/billing/webhooks/razorpay", content=raw, headers=hdrs)
        assert r_dup.status_code == 200
        assert r_dup.json()["reason"] == "duplicate"

    # Failed processing recovery test (first call raises mid-flight -> failed ledger row -> retry succeeds)
    fail_payload = {
        "entity": "event",
        "event": "subscription.charged",
        "created_at": int(datetime.now(timezone.utc).timestamp()),
        "payload": {
            "subscription": {"entity": {"id": "sub_idemp_1", "notes": {"organization_id": str(org.id), "plan": "basic"}}},
            "payment": {"entity": {"id": "pay_recover_1", "amount": 79900}},
        },
    }
    raw_r, sig_r, hdrs_r = _sign_rzp_webhook(fail_payload, event_id="evt_recover_rzp_01")

    with patch("app.services.billing_service.restore_subscription_monitoring_sync", side_effect=RuntimeError("transient error")):
        with pytest.raises(RuntimeError):
            process_razorpay_webhook_event(raw_r, sig_r, db, headers=hdrs_r)

    row = db.execute(select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "evt_recover_rzp_01")).scalar_one()
    assert row.processing_status == "failed"

    retry_res = process_razorpay_webhook_event(raw_r, sig_r, db, headers=hdrs_r)
    assert retry_res["status"] == "processed"
    db.refresh(row)
    assert row.processing_status == "processed"
    assert row.attempt_count == 2
    db.close()


def test_checkout_verification_and_webhook_concurrency_sqlite(isolated_db):
    db = isolated_db()
    org = Organization(id=uuid.uuid4(), name="Concurrent Org")
    user = User(id=uuid.uuid4(), firebase_uid="fb_conc", email="conc@example.com", name="Owner", role="owner", organization_id=org.id)
    db.add_all([org, user])
    sub_id = "sub_conc_rzp_1"
    pay_id = "pay_conc_rzp_1"
    db.add(
        AuditLog(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=user.id,
            action="CHECKOUT_INITIATED",
            entity_type="ONBOARDING",
            entity_id=sub_id,
            metadata_json={"plan": "pro", "interval": "month", "provider": "razorpay", "currency": "inr", "amount_cents": 399900},
        )
    )
    db.commit()
    db.close()

    sig = _sign_rzp_checkout(pay_id, sub_id)

    def _run_verify(_idx: int):
        s = isolated_db()
        try:
            return verify_razorpay_checkout_signature_and_activate(org.id, pay_id, sub_id, sig, s)
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_run_verify, [1, 2]))
    assert all(r["status"] == "complete" and r["plan"] == "pro" for r in results)

    verify_db = isolated_db()
    assert len(verify_db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalars().all()) == 1
    assert len(verify_db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == pay_id)).scalars().all()) == 1
    assert len(
        verify_db.execute(
            select(AuditLog).where(AuditLog.organization_id == org.id, AuditLog.action == "RAZORPAY_CHECKOUT_VERIFIED")
        ).scalars().all()
    ) == 1
    verify_db.close()


# =========================================================================
# PAY-1H — Return URL Sanitization
# =========================================================================
@pytest.mark.parametrize(
    "raw_url,env_name,expected_safe",
    [
        ("https://sitesecura.com/billing/success", "production", "https://sitesecura.com/billing/success"),
        ("https://app.sitesecura.com/dashboard/billing", "production", "https://app.sitesecura.com/dashboard/billing"),
        ("http://localhost:3000/billing/success", "development", "http://localhost:3000/billing/success"),
        ("http://localhost:3000/billing/success", "production", None),
        ("http://localhost:3000/billing/success", "staging", None),
        ("javascript:alert(1)", "development", None),
        ("javascript://sitesecura.com/%0aalert(1)", "production", None),
        ("data:text/html,<script>alert(1)</script>", "development", None),
        ("https://sitesecura.com@evil.com/steal", "production", None),
        ("https://sitesecura.com.evil.com/steal", "production", None),
        ("https://evil.com/redirect", "production", None),
        ("http://169.254.169.254/latest/meta-data/", "development", None),
        ("http://10.0.0.1/admin", "development", None),
        ("/\\evil.com/bad", "production", None),
    ],
)
def test_sanitize_return_url_security_matrix(monkeypatch, raw_url, env_name, expected_safe):
    monkeypatch.setattr(settings, "ENVIRONMENT", env_name)
    monkeypatch.setattr(
        settings,
        "NEXT_PUBLIC_APP_URL",
        "https://sitesecura.com" if env_name in ("production", "staging") else "http://localhost:3000",
    )
    out = sanitize_return_url(raw_url, "/dashboard/billing")
    if expected_safe is not None:
        assert out == expected_safe
    else:
        assert out == f"{settings.NEXT_PUBLIC_APP_URL}/dashboard/billing"


# =========================================================================
# PAY-1I, PAY-1G & PAY-1J — Billing RBAC, Size/Rate Limits & Error Sanitization
# =========================================================================
def test_billing_and_onboarding_rbac_enforcement(isolated_db):
    db = isolated_db()
    org = Organization(id=uuid.uuid4(), name="RBAC Org")
    owner_u = User(id=uuid.uuid4(), firebase_uid="fb_own", email="owner@rbac.com", role="member", organization_id=org.id)
    member_u = User(id=uuid.uuid4(), firebase_uid="fb_mem", email="member@rbac.com", role="member", organization_id=org.id)
    other_org = Organization(id=uuid.uuid4(), name="Other Org")
    db.add_all([org, other_org, owner_u, member_u])
    db.add(AuditLog(id=uuid.uuid4(), organization_id=other_org.id, action="CHECKOUT_INITIATED", entity_type="ONBOARDING", entity_id="cs_foreign_1", metadata_json={"plan": "pro"}))
    db.commit()

    owner_ctx = AuthContext(
        user=owner_u,
        organization=org,
        membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=owner_u.id, role="owner"),
        plan="free",
        role="owner",
    )
    member_ctx = AuthContext(
        user=member_u,
        organization=org,
        membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=member_u.id, role="member"),
        plan="free",
        role="member",
    )

    client = TestClient(fastapi_app)

    # Unauthenticated -> 401
    assert client.get("/api/v1/billing/history").status_code == 401
    assert client.get("/api/v1/billing/session-status?session_id=sub_x").status_code == 401
    assert client.post("/api/v1/onboarding/cancel-checkout").status_code == 401

    # Ordinary member -> allowed on shared billing operations (/history, /session-status),
    # while onboarding checkout/cancel-checkout remains strictly owner/admin-only (403).
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: member_ctx
    from app.db.session import get_db

    async def _member_db_override():
        class _AsyncWrap:
            async def execute(self, stmt):
                return db.execute(stmt)
            async def commit(self):
                db.commit()
            def add(self, obj):
                db.add(obj)
        yield _AsyncWrap()

    fastapi_app.dependency_overrides[get_db] = _member_db_override
    try:
        try:
            assert client.get("/api/v1/billing/history").status_code == 200
            r_mem_status = client.get("/api/v1/billing/session-status?session_id=sub_x")
            assert r_mem_status.status_code == 200
            assert r_mem_status.json()["is_active"] is False
            assert client.post("/api/v1/onboarding/cancel-checkout").status_code == 403
            assert client.post(
                "/api/v1/onboarding/checkout",
                json={"plan": "basic", "interval": "month", "currency": "inr"},
            ).status_code == 403

            # Missing membership / empty workspace role (even if user.role == "admin") -> 403 across shared billing
            no_mem_admin = User(id=uuid.uuid4(), firebase_uid="fb_nmem", email="nmem@rbac.com", role="admin", organization_id=org.id)
            no_mem_ctx = AuthContext(
                user=no_mem_admin,
                organization=org,
                membership=None,
                plan="free",
                role="",
            )
            fastapi_app.dependency_overrides[get_current_auth_context] = lambda: no_mem_ctx
            assert client.get("/api/v1/billing/history").status_code == 403
            assert client.get("/api/v1/billing/session-status?session_id=sub_x").status_code == 403
        finally:
            db.rollback()
            fastapi_app.dependency_overrides.pop(get_db, None)

        # Owner allowed + cross-org checkout session rejected 404
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_ctx
        with patch("apps.api.main.async_engine"), patch("app.api.v1.billing.get_sync_db", side_effect=lambda: isolated_db()):
            # Foreign cancel-checkout session returns 404 via AsyncMock override isn't needed if checking DB session directly:
            async def _db_override():
                class _AsyncWrap:
                    async def execute(self, stmt):
                        return db.execute(stmt)
                    async def commit(self):
                        db.commit()
                    def add(self, obj):
                        db.add(obj)
                yield _AsyncWrap()

            fastapi_app.dependency_overrides[get_db] = _db_override
            try:
                r_hist = client.get("/api/v1/billing/history")
                assert r_hist.status_code == 200
                r_foreign_cancel = client.post("/api/v1/onboarding/cancel-checkout?session_id=cs_foreign_1")
                assert r_foreign_cancel.status_code == 404
                r_own_cancel = client.post("/api/v1/onboarding/cancel-checkout")
                assert r_own_cancel.status_code == 200

                # Admin role allowed + staging blocks mock sessions
                admin_u = User(id=uuid.uuid4(), firebase_uid="fb_adm", email="adm@rbac.com", role="member", organization_id=org.id)
                admin_ctx = AuthContext(
                    user=admin_u,
                    organization=org,
                    membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=admin_u.id, role="admin"),
                    plan="free",
                    role="admin",
                )
                fastapi_app.dependency_overrides[get_current_auth_context] = lambda: admin_ctx
                assert client.get("/api/v1/billing/history").status_code == 200
                old_env = settings.ENVIRONMENT
                try:
                    settings.ENVIRONMENT = "staging"
                    r_stg_mock = client.get("/api/v1/billing/session-status?session_id=sub_mock_rzp_123")
                    assert r_stg_mock.status_code == 400
                finally:
                    settings.ENVIRONMENT = old_env
            finally:
                fastapi_app.dependency_overrides.pop(get_db, None)
    finally:
        db.close()


def test_webhook_and_checkout_size_limits_and_error_sanitization(monkeypatch):
    org = Organization(id=uuid.uuid4(), name="Size Org")
    user = User(id=uuid.uuid4(), email="sz@example.com", name="Sz", role="owner")
    owner_ctx = AuthContext(
        user=user,
        organization=org,
        membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"),
        plan="free",
        role="owner",
    )
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_ctx
    client = TestClient(fastapi_app)

    # Oversized webhook body (> PAYMENT_WEBHOOK_MAX_BODY_BYTES) -> 413
    monkeypatch.setattr(settings, "PAYMENT_WEBHOOK_MAX_BODY_BYTES", 128)
    r_big_wh = client.post(
        "/api/v1/billing/webhooks/razorpay",
        content=b"x" * 256,
        headers={"X-Razorpay-Signature": "a" * 64, "X-Razorpay-Event-Id": "evt_big_1"},
    )
    assert r_big_wh.status_code == 413

    # Oversized checkout body (> BILLING_REQUEST_MAX_BODY_BYTES) -> 413
    monkeypatch.setattr(settings, "BILLING_REQUEST_MAX_BODY_BYTES", 64)
    r_big_chk = client.post(
        "/api/v1/billing/checkout",
        content=json.dumps({"plan": "pro", "interval": "month", "currency": "inr", "padding": "x" * 128}),
        headers={"Content-Type": "application/json"},
    )
    assert r_big_chk.status_code == 413

    # Gateway error sanitization (never leaks internal str(e) or secrets)
    prov = RazorpayPaymentProvider()
    mock_client = MagicMock()
    mock_client.subscription.create.side_effect = RuntimeError("internal_secret_rzp_key_leak")
    prov._client = mock_client
    with pytest.raises(HTTPException) as exc_rzp:
        prov.create_checkout_session(org, user, "basic", "month", "inr")
    assert exc_rzp.value.status_code == 502
    assert "internal_secret_rzp_key_leak" not in str(exc_rzp.value.detail)

    st_prov = StripePaymentProvider()
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_real_key_for_sanitize")
    with patch("stripe.checkout.Session.create", side_effect=RuntimeError("raw_stripe_internal_leak")):
        with pytest.raises(HTTPException) as exc_st:
            st_prov.create_checkout_session(org, user, "basic", "month", "usd")
    assert exc_st.value.status_code == 502
    assert "raw_stripe_internal_leak" not in str(exc_st.value.detail)


def test_billing_rate_limiting_and_redis_fail_closed_in_prod(monkeypatch, isolated_db):
    org = Organization(id=uuid.uuid4(), name="RL Org")
    user = User(id=uuid.uuid4(), email="rl@example.com", role="owner")
    owner_ctx = AuthContext(
        user=user,
        organization=org,
        membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"),
        plan="free",
        role="owner",
    )
    fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_ctx
    client = TestClient(fastapi_app)

    from app.db.session import get_db

    async def _mock_db():
        m = AsyncMock()
        res = MagicMock()
        res.scalar_one_or_none.return_value = None
        m.execute.return_value = res
        yield m

    fastapi_app.dependency_overrides[get_db] = _mock_db
    try:
        # 1. Production + Redis down -> /billing/cancel (fail_closed=True) returns 503
        monkeypatch.setattr(settings, "ENVIRONMENT", "production")
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("redis down")):
            r_503 = client.post("/api/v1/billing/cancel", json={"cancel_at_period_end": True})
            assert r_503.status_code == 503

        # 2. Checkout rate limit (20/min -> 21st returns 429) in dev/in-memory
        monkeypatch.setattr(settings, "ENVIRONMENT", "test")
        _memory_rate_limits.clear()
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("redis down")), \
             patch("app.api.v1.billing.create_checkout_session", return_value={"checkout_url": "", "session_id": "sub_1", "provider": "razorpay", "plan": "basic", "interval": "month", "currency": "inr", "amount": 79900}), \
             patch("app.api.v1.billing.record_checkout_initiated", new_callable=AsyncMock):
            for _ in range(20):
                assert client.post("/api/v1/billing/checkout", json={"plan": "basic", "interval": "month", "currency": "inr"}).status_code == 200
            assert client.post("/api/v1/billing/checkout", json={"plan": "basic", "interval": "month", "currency": "inr"}).status_code == 429

        # 3. Session polling rate limit (60/min -> 61st returns 429)
        _memory_rate_limits.clear()
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("redis down")):
            for _ in range(60):
                assert client.get("/api/v1/billing/session-status?session_id=sub_poll_1").status_code == 200
            assert client.get("/api/v1/billing/session-status?session_id=sub_poll_1").status_code == 429

        # 4. Legitimate webhook retries succeed even under Redis outage (high headroom 600/min, fail_closed=False)
        _memory_rate_limits.clear()
        raw, sig, hdrs = _sign_rzp_webhook({"event": "subscription.halted", "payload": {}}, event_id="evt_retry_ok")
        with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("redis down")), \
             patch("app.api.v1.billing.get_sync_db", side_effect=lambda: isolated_db()):
            for _ in range(3):
                r_wh = client.post("/api/v1/billing/webhooks/razorpay", content=raw, headers=hdrs)
                assert r_wh.status_code == 200
    finally:
        fastapi_app.dependency_overrides.pop(get_db, None)


def test_phase6_cancel_disabled_provider_and_razorpay_session_status_fallback(isolated_db, monkeypatch):
    """
    Phase 6 payment safety:
      1. Existing subscription cancellation fails closed (503) in staging/prod when credentials are unconfigured,
         and succeeds using configured credentials even if new checkouts are disabled (ENABLE_DODO=False).
      2. Razorpay /billing/session-status fallback records PaymentTransaction & monitoring restoration.
    """
    with isolated_db() as db:
        org = Organization(id=uuid.uuid4(), name="Cancel Policy Org")
        user = User(id=uuid.uuid4(), firebase_uid="fb_cancelp_1", email="cancelp@example.com", name="CP", role="pro")
        db.add_all([org, user])
        db.flush()
        db.add(OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"))
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            provider="dodo",
            provider_subscription_id="sub_dodo_live_1",
            plan="pro",
            status="active",
            currency="usd",
            billing_interval="month",
        )
        db.add(sub)
        db.commit()

        from app.db.session import get_db

        async def _async_db():
            class _Wrap:
                async def execute(self, stmt):
                    return db.execute(stmt)
                async def flush(self):
                    db.flush()
                async def commit(self):
                    db.commit()
                async def refresh(self, obj):
                    db.refresh(obj)
                def add(self, obj):
                    db.add(obj)
                async def run_sync(self, fn):
                    return fn(db)
            yield _Wrap()

        owner_ctx = AuthContext(
            user=user,
            organization=org,
            membership=OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"),
            plan="pro",
            role="owner",
        )
        fastapi_app.dependency_overrides[get_db] = _async_db
        fastapi_app.dependency_overrides[get_current_auth_context] = lambda: owner_ctx
        client = TestClient(fastapi_app)
        try:
            # 1a. ENABLE_DODO=False with unconfigured API key must fail closed 503 and preserve active sub
            monkeypatch.setattr(settings, "ENABLE_DODO", False)
            monkeypatch.setattr(settings, "DODO_API_KEY", None)
            from app.services.payment_providers import get_dodo_provider
            dodo_prov = get_dodo_provider()
            old_client = dodo_prov._client
            dodo_prov._client = None
            try:
                with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
                    r_503 = client.post("/api/v1/billing/cancel", json={"cancel_at_period_end": True})
                assert r_503.status_code == 503
                db.refresh(sub)
                assert sub.cancel_at_period_end is False

                # 1b. ENABLE_DODO=False WITH configured SDK client still drains/cancels existing sub cleanly
                mock_dodo_client = MagicMock()
                dodo_prov._client = mock_dodo_client
                with patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
                    r_ok = client.post("/api/v1/billing/cancel", json={"cancel_at_period_end": True})
                assert r_ok.status_code == 200
                mock_dodo_client.subscriptions.update.assert_called_once_with(
                    "sub_dodo_live_1", cancel_at_next_billing_date=True
                )
            finally:
                dodo_prov._client = old_client

            # 2. Razorpay session-status fallback records PaymentTransaction when webhook delayed
            sub.provider = "razorpay"
            sub.currency = "inr"
            sub.status = "incomplete"
            sub.plan = "free"
            sub.cancel_at_period_end = False
            db.commit()

            monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_fallback_ok")
            monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "secret_fallback_ok_123")
            fake_rzp = MagicMock()
            fake_rzp.subscription.fetch.return_value = {
                "id": "sub_rzp_fallback_1",
                "status": "active",
                "customer_id": "cust_rzp_fb_1",
                "notes": {
                    "organization_id": str(org.id),
                    "plan": "basic",
                    "interval": "month",
                },
            }
            with patch("razorpay.Client", return_value=fake_rzp), \
                 patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("no redis")):
                r_fb = client.get("/api/v1/billing/session-status?session_id=sub_rzp_fallback_1")
            assert r_fb.status_code == 200
            body = r_fb.json()
            assert body["is_active"] is True
            assert body["plan"] == "basic"
            tx = db.execute(
                select(PaymentTransaction).where(
                    PaymentTransaction.provider_payment_id == "rzp_sync_sub_rzp_fallback_1"
                )
            ).scalar_one_or_none()
            assert tx is not None
            assert tx.amount == 79900
        finally:
            fastapi_app.dependency_overrides.pop(get_db, None)
            fastapi_app.dependency_overrides.pop(get_current_auth_context, None)
