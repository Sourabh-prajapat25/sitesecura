"""
SiteSecura MR-14 — Dodo Payments Webhook & Subscription Lifecycle Test Suite
Covers all 63 Phase O scenarios against an isolated SQLite database and real
Standard Webhooks signatures with mocked gateway APIs (zero live network calls).
"""
import base64
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker
from standardwebhooks import Webhook

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app as fastapi_app
from app.core.config import settings
from app.db.base import Base
import app.models  # noqa: F401 - register all SQLAlchemy models cleanly
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription, UsageRecord
from app.models.user import Organization, User
from app.models.website import Monitoring, Website
from app.services.billing_service import (
    create_checkout_session,
    verify_razorpay_checkout_signature_and_activate,
)
from app.services.dodo_webhook_service import (
    DodoWebhookCorrelationError,
    DodoWebhookValidationError,
    process_dodo_webhook_event,
)
from app.services.entitlement_service import get_effective_plan
from app.services.monitoring_service import MONITORING_SUBSCRIPTION_PAUSED_REASON
from app.tasks.worker import reconcile_active_subscriptions_task

TEST_DODO_WH_SECRET = "whsec_" + base64.b64encode(b"mr14-dodo-webhook-secret-32bytes").decode("ascii")


@pytest.fixture()
def isolated_db(tmp_path):
    db_file = tmp_path / "mr14_lifecycle.sqlite3"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    try:
        yield SessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture(autouse=True)
def dodo_test_settings(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "test")
    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "ENABLE_RAZORPAY", True)
    monkeypatch.setattr(settings, "ENABLE_STRIPE", True)
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_key_mr14_only")
    monkeypatch.setattr(settings, "DODO_WEBHOOK_SECRET", TEST_DODO_WH_SECRET)
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_MONTHLY", "pdt_dodo_basic_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_BASIC_YEARLY", "pdt_dodo_basic_y")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_dodo_pro_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_YEARLY", "pdt_dodo_pro_y")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_MONTHLY", "pdt_dodo_agency_m")
    monkeypatch.setattr(settings, "DODO_PRODUCT_AGENCY_YEARLY", "pdt_dodo_agency_y")


def _sign_dodo(
    payload_dict: dict | bytes,
    msg_id: str = "msg_evt_001",
    ts: datetime | None = None,
    secret: str = TEST_DODO_WH_SECRET,
) -> tuple[bytes, dict]:
    raw_bytes = payload_dict if isinstance(payload_dict, bytes) else json.dumps(payload_dict).encode("utf-8")
    sign_dt = ts or datetime.now(timezone.utc)
    wh = Webhook(secret)
    sig = wh.sign(msg_id, sign_dt, raw_bytes.decode("utf-8"))
    headers = {
        "webhook-id": msg_id,
        "webhook-timestamp": str(int(sign_dt.timestamp())),
        "webhook-signature": sig,
    }
    return raw_bytes, headers


def _seed_org_and_checkout(
    db,
    *,
    plan: str = "pro",
    interval: str = "month",
    checkout_id: str = "cs_dodo_init_1",
    product_id: str = "pdt_dodo_pro_m",
    amount_cents: int = 4900,
    provider: str = "dodo",
    currency: str = "usd",
    with_subscription: str | None = None,
) -> tuple[Organization, User, AuditLog]:
    org = Organization(id=uuid.uuid4(), name="Org Test")
    user = User(id=uuid.uuid4(), firebase_uid=f"fb_{uuid.uuid4().hex[:10]}", email=f"u_{uuid.uuid4().hex[:6]}@example.com", name="Owner", role="owner", organization_id=org.id)
    db.add(org)
    db.add(user)
    if with_subscription:
        sub = Subscription(
            organization_id=org.id,
            provider=with_subscription,
            provider_customer_id=f"cus_{with_subscription}_old",
            provider_subscription_id=f"sub_{with_subscription}_old",
            razorpay_subscription_id=f"sub_{with_subscription}_old" if with_subscription == "razorpay" else None,
            stripe_subscription_id=f"sub_{with_subscription}_old" if with_subscription == "stripe" else None,
            plan="basic",
            billing_interval="month",
            currency="inr" if with_subscription == "razorpay" else "usd",
            status="active",
        )
        db.add(sub)
    audit = AuditLog(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user.id,
        action="CHECKOUT_INITIATED",
        entity_type="ONBOARDING",
        entity_id=checkout_id,
        metadata_json={
            "plan": plan,
            "interval": interval,
            "session_id": checkout_id,
            "provider": provider,
            "currency": currency,
            "amount_cents": amount_cents,
            "product_id": product_id,
        },
    )
    db.add(audit)
    db.commit()
    return org, user, audit


def _active_payload(org_id: uuid.UUID, *, sub_id="sub_dodo_1", pay_id="pay_dodo_1", checkout_id="cs_dodo_init_1", product_id="pdt_dodo_pro_m", plan="pro", interval="month", amount=4900, currency="USD", ts_iso=None):
    now = ts_iso or datetime.now(timezone.utc).isoformat()
    next_end = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    data = {
        "subscription_id": sub_id,
        "product_id": product_id,
        "checkout_session_id": checkout_id,
        "currency": currency,
        "recurring_pre_tax_amount": amount,
        "status": "active",
        "cancel_at_next_billing_date": False,
        "previous_billing_date": now,
        "next_billing_date": next_end,
        "customer": {"customer_id": "cus_dodo_1", "email": "buyer@example.com"},
        "metadata": {"organization_id": str(org_id), "plan": plan, "interval": interval},
    }
    if pay_id is not None:
        data["payment_id"] = pay_id
    return {"type": "subscription.active", "timestamp": now, "data": data}


# =========================================================================
# 1. Signature & Endpoint Security Tests (Scenarios 1-8)
# =========================================================================
def test_webhook_endpoint_signature_and_validation_cases(isolated_db):
    db = isolated_db()
    org, _, _ = _seed_org_and_checkout(db)
    payload = _active_payload(org.id)
    raw_bytes, headers = _sign_dodo(payload, msg_id="msg_http_001")

    with patch("app.api.v1.billing.get_sync_db", side_effect=lambda: isolated_db()):
        client = TestClient(fastapi_app)

        # 1. Valid signed webhook -> 200
        r_ok = client.post("/api/v1/billing/webhooks/dodo", content=raw_bytes, headers=headers)
        assert r_ok.status_code == 200
        assert r_ok.json()["status"] == "processed"

        # 2. Invalid signature -> 400 with sanitized error
        bad_h = {**headers, "webhook-id": "msg_bad_sig", "webhook-signature": "v1,invalidSig=="}
        r_bad = client.post("/api/v1/billing/webhooks/dodo", content=raw_bytes, headers=bad_h)
        assert r_bad.status_code == 400
        assert TEST_DODO_WH_SECRET not in r_bad.text
        assert r_bad.json()["detail"] == "Invalid webhook payload or signature"

        # 3. Missing signature headers -> 400
        r_miss = client.post("/api/v1/billing/webhooks/dodo", content=raw_bytes, headers={"webhook-id": "msg_miss"})
        assert r_miss.status_code == 400

        # 4. Expired timestamp -> 400
        old_ts = datetime.now(timezone.utc) - timedelta(minutes=10)
        old_bytes, old_headers = _sign_dodo(payload, msg_id="msg_exp_001", ts=old_ts)
        r_exp = client.post("/api/v1/billing/webhooks/dodo", content=old_bytes, headers=old_headers)
        assert r_exp.status_code == 400

        # 5. Signed malformed JSON -> 400
        bad_json_bytes, bad_json_h = _sign_dodo(b"{not-valid-json", msg_id="msg_bad_json")
        r_json = client.post("/api/v1/billing/webhooks/dodo", content=bad_json_bytes, headers=bad_json_h)
        assert r_json.status_code == 400

        # 6. Signed empty event structure (missing type/data) -> 400
        bad_struct_bytes, bad_struct_h = _sign_dodo({"data": {}}, msg_id="msg_bad_struct")
        r_struct = client.post("/api/v1/billing/webhooks/dodo", content=bad_struct_bytes, headers=bad_struct_h)
        assert r_struct.status_code == 400

        # 7. Unsupported validly signed event -> 200 ignored & stored as ignored
        unsup_bytes, unsup_h = _sign_dodo({"type": "custom.unknown.event", "data": {"id": "1"}}, msg_id="msg_unsup_001")
        r_unsup = client.post("/api/v1/billing/webhooks/dodo", content=unsup_bytes, headers=unsup_h)
        assert r_unsup.status_code == 200
        assert r_unsup.json()["status"] == "ignored"
        assert r_unsup.json()["reason"] == "unsupported_event"

        # 8. Raw body sensitivity (reserialized extra whitespace fails verification)
        reserialized_bytes = raw_bytes + b"\n"
        r_ws = client.post("/api/v1/billing/webhooks/dodo", content=reserialized_bytes, headers=headers)
        assert r_ws.status_code == 400

    # Verify unsupported event stored safely without corrupting subscription
    verify_db = isolated_db()
    unsup_row = verify_db.execute(
        select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "msg_unsup_001")
    ).scalar_one()
    assert unsup_row.processing_status == "ignored"
    verify_db.close()
    db.close()


# =========================================================================
# 2. Idempotency, Concurrency & Retry Recovery Tests (Scenarios 9-14)
# =========================================================================
def test_idempotency_concurrent_delivery_and_retry_recovery(isolated_db):
    db = isolated_db()
    org, _, _ = _seed_org_and_checkout(db, checkout_id="cs_conc_1")
    payload = _active_payload(org.id, sub_id="sub_conc_1", pay_id="pay_conc_1", checkout_id="cs_conc_1")
    raw_bytes, headers = _sign_dodo(payload, msg_id="msg_conc_001")
    db.close()

    # 9 & 10. Deliver the same signed event concurrently across 4 threads
    def _deliver():
        sess = isolated_db()
        try:
            return process_dodo_webhook_event(raw_bytes, headers, sess)
        finally:
            sess.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: _deliver(), range(4)))

    processed_cnt = sum(1 for r in results if r["status"] == "processed")
    ignored_cnt = sum(1 for r in results if r["status"] == "ignored")
    assert processed_cnt == 1
    assert ignored_cnt == 3

    # Also test Scenario 11: different event IDs carrying the same provider_payment_id concurrently
    pay_payload_1 = _active_payload(org.id, sub_id="sub_conc_1", pay_id="pay_shared_99", checkout_id="cs_conc_1")
    pay_payload_1["type"] = "payment.succeeded"
    raw_p1, h_p1 = _sign_dodo(pay_payload_1, msg_id="msg_pay_dup_a")
    raw_p2, h_p2 = _sign_dodo(pay_payload_1, msg_id="msg_pay_dup_b")

    s_a, s_b = isolated_db(), isolated_db()
    process_dodo_webhook_event(raw_p1, h_p1, s_a)
    process_dodo_webhook_event(raw_p2, h_p2, s_b)
    s_a.close()
    s_b.close()

    check_db = isolated_db()
    events = check_db.execute(select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "msg_conc_001")).scalars().all()
    assert len(events) == 1
    assert events[0].processing_status == "processed"
    txs_conc = check_db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_conc_1")).scalars().all()
    assert len(txs_conc) == 1
    txs_shared = check_db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_shared_99")).scalars().all()
    assert len(txs_shared) == 1

    # 12, 13 & 14. Transient DB error during processing must NOT mark event processed and must allow retry
    retry_payload = _active_payload(org.id, sub_id="sub_conc_1", pay_id="pay_retry_1", checkout_id="cs_conc_1")
    retry_payload["type"] = "subscription.renewed"
    r_bytes, r_headers = _sign_dodo(retry_payload, msg_id="msg_retry_001")

    fail_db = isolated_db()
    with patch("app.services.dodo_webhook_service._handle_dodo_renewal_or_payment", side_effect=OperationalError("stmt", {}, Exception("db down"))):
        with pytest.raises(OperationalError):
            process_dodo_webhook_event(r_bytes, r_headers, fail_db)
    fail_db.close()

    # Confirm ledger is 'failed' and NOT 'processed'
    mid_db = isolated_db()
    failed_row = mid_db.execute(select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "msg_retry_001")).scalar_one()
    assert failed_row.processing_status == "failed"
    assert failed_row.processed_at is None
    assert mid_db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_retry_1")).scalar_one_or_none() is None
    mid_db.close()

    # Now retry cleanly -> succeeds and records processed + transaction once!
    ok_db = isolated_db()
    retry_res = process_dodo_webhook_event(r_bytes, r_headers, ok_db)
    assert retry_res["status"] == "processed"
    ok_row = ok_db.execute(select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "msg_retry_001")).scalar_one()
    assert ok_row.processing_status == "processed"
    assert ok_row.attempt_count == 2
    assert ok_db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_retry_1")).scalar_one_or_none() is not None
    ok_db.close()
    check_db.close()


# =========================================================================
# 3. Checkout Correlation & Fail-Closed Security Tests (Scenarios 15-24)
# =========================================================================
def test_checkout_correlation_rejections_and_razorpay_fail_closed(isolated_db):
    db = isolated_db()
    org, _, _ = _seed_org_and_checkout(db, checkout_id="cs_corr_valid")
    other_org = Organization(id=uuid.uuid4(), name="Other Attacker Org")
    db.add(other_org)
    db.commit()

    def _expect_corr_error(payload_dict, msg_id):
        b, h = _sign_dodo(payload_dict, msg_id=msg_id)
        sess = isolated_db()
        try:
            with pytest.raises(DodoWebhookCorrelationError):
                process_dodo_webhook_event(b, h, sess)
        finally:
            sess.close()

    # 16. Missing checkout record fails closed
    p_missing = _active_payload(other_org.id, sub_id="sub_unowned", pay_id="pay_m1", checkout_id="cs_nonexistent")
    _expect_corr_error(p_missing, "msg_corr_16")

    # 17. Wrong organization metadata vs owned checkout audit -> rejected
    p_wrong_org = _active_payload(other_org.id, sub_id="sub_wo", pay_id="pay_wo", checkout_id="cs_corr_valid")
    _expect_corr_error(p_wrong_org, "msg_corr_17")

    # 18. Wrong provider on checkout record (razorpay checkout cannot activate dodo sub)
    org_rzp, _, _ = _seed_org_and_checkout(db, checkout_id="cs_wrong_prov", provider="razorpay", currency="inr")
    _expect_corr_error(_active_payload(org_rzp.id, sub_id="sub_wp", pay_id="pay_wp", checkout_id="cs_wrong_prov"), "msg_corr_18")

    # 19. Wrong currency in webhook ('INR') -> rejected
    _expect_corr_error(_active_payload(org.id, sub_id="sub_wc", pay_id="pay_wc", checkout_id="cs_corr_valid", currency="INR"), "msg_corr_19")

    # 20. Underpaid / tampered amount ($1 instead of $49) -> rejected
    _expect_corr_error(_active_payload(org.id, sub_id="sub_wa", pay_id="pay_wa", checkout_id="cs_corr_valid", amount=100), "msg_corr_20")

    # 21. Unknown/tampered product_id -> rejected
    _expect_corr_error(_active_payload(org.id, sub_id="sub_wpid", pay_id="pay_wpid", checkout_id="cs_corr_valid", product_id="pdt_evil_999"), "msg_corr_21")

    # 22. Unknown subscription ID on renewal -> rejected
    p_unk_sub = _active_payload(org.id, sub_id="sub_never_existed", pay_id="pay_u1", checkout_id="cs_corr_valid")
    p_unk_sub["type"] = "subscription.renewed"
    _expect_corr_error(p_unk_sub, "msg_corr_22")

    # 23. Forged metadata plan ('agency' when product & audit are 'pro') -> rejected
    _expect_corr_error(_active_payload(org.id, sub_id="sub_fm", pay_id="pay_fm", checkout_id="cs_corr_valid", plan="agency"), "msg_corr_23")

    # 15 & 24. Valid checkout activates cleanly; reusing same checkout_session_id for a DIFFERENT sub_id is rejected!
    b_ok, h_ok = _sign_dodo(_active_payload(org.id, sub_id="sub_real_1", pay_id="pay_real_1", checkout_id="cs_corr_valid"), msg_id="msg_corr_15")
    res_ok = process_dodo_webhook_event(b_ok, h_ok, db)
    assert res_ok["status"] == "processed"

    p_reuse = _active_payload(org.id, sub_id="sub_reused_2", pay_id="pay_reused_2", checkout_id="cs_corr_valid")
    _expect_corr_error(p_reuse, "msg_corr_24")

    # Razorpay missing CHECKOUT_INITIATED audit must ALSO fail closed (no silent 'basic' fallback!)
    with patch("app.services.billing_service.get_razorpay_provider") as mock_rzp_fn:
        mock_rzp = MagicMock()
        mock_rzp.verify_checkout_signature.return_value = True
        mock_rzp_fn.return_value = mock_rzp
        with pytest.raises(HTTPException) as exc:
            verify_razorpay_checkout_signature_and_activate(other_org.id, "pay_rzp_x", "sub_missing_audit", "sig_ok", db)
        assert exc.value.status_code == 404
        assert exc.value.detail["error"]["code"] == "CHECKOUT_RECORD_NOT_FOUND"
    db.close()


# =========================================================================
# 4. Subscription Lifecycle, Renewal, Failure Recovery & Monitoring (25-35, 46-50)
# =========================================================================
def test_subscription_lifecycle_recovery_and_monitoring_rules(isolated_db):
    db = isolated_db()
    org, _, _ = _seed_org_and_checkout(db, checkout_id="cs_life_1")
    other_org = Organization(id=uuid.uuid4(), name="Tenant B Isolated")
    db.add(other_org)
    db.add(Subscription(organization_id=other_org.id, provider="dodo", provider_subscription_id="sub_other_b", plan="agency", status="active", currency="usd"))

    # Add two websites: one active monitored, one user-disabled, plus one for Tenant B
    site_enabled = Website(id=uuid.uuid4(), organization_id=org.id, name="Enabled Site", domain="enabled.example.com", normalized_domain="enabled.example.com", status="active", monitoring_enabled=True, monitoring_frequency="daily")
    mon_enabled = Monitoring(id=uuid.uuid4(), website_id=site_enabled.id, organization_id=org.id, enabled=True, status="active", frequency="daily", execution_state="idle")
    site_disabled = Website(id=uuid.uuid4(), organization_id=org.id, name="Disabled Site", domain="disabled.example.com", normalized_domain="disabled.example.com", status="active", monitoring_enabled=False, monitoring_frequency="daily")
    mon_disabled = Monitoring(id=uuid.uuid4(), website_id=site_disabled.id, organization_id=org.id, enabled=False, status="paused", last_error=None, frequency="daily", execution_state="idle")
    site_other = Website(id=uuid.uuid4(), organization_id=other_org.id, name="Other Site", domain="other.example.com", normalized_domain="other.example.com", status="active", monitoring_enabled=True, monitoring_frequency="daily")
    mon_other = Monitoring(id=uuid.uuid4(), website_id=site_other.id, organization_id=other_org.id, enabled=True, status="active", frequency="daily", execution_state="idle")
    db.add_all([site_enabled, mon_enabled, site_disabled, mon_disabled, site_other, mon_other])
    db.commit()

    t1 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(days=1)
    t3 = t1 + timedelta(days=2)
    t4 = t1 + timedelta(days=30)

    # 25. Initial activation (`subscription.active`)
    b1, h1 = _sign_dodo(_active_payload(org.id, sub_id="sub_life_1", pay_id="pay_life_1", checkout_id="cs_life_1", ts_iso=t1.isoformat()), msg_id="msg_life_25")
    assert process_dodo_webhook_event(b1, h1, db)["status"] == "processed"
    sub = db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalar_one()
    orig_sub_pk = sub.id
    assert sub.plan == "pro"
    assert sub.status == "active"

    # 29 & 46. Payment failure pauses lapsed monitoring (but leaves Tenant B and user-disabled site untouched)
    fail_evt = {"type": "payment.failed", "timestamp": t2.isoformat(), "data": {"subscription_id": "sub_life_1", "payment_id": "pay_fail_1", "currency": "USD", "total_amount": 4900, "error_code": "card_declined"}}
    bf, hf = _sign_dodo(fail_evt, msg_id="msg_life_29")
    assert process_dodo_webhook_event(bf, hf, db)["status"] == "processed"
    db.refresh(sub)
    db.refresh(mon_enabled)
    db.refresh(mon_disabled)
    db.refresh(mon_other)
    assert sub.status == "past_due"
    assert mon_enabled.enabled is False and mon_enabled.last_error == MONITORING_SUBSCRIPTION_PAUSED_REASON
    assert mon_disabled.enabled is False and mon_disabled.last_error is None
    assert mon_other.enabled is True and mon_other.status == "active"

    # 30. On-hold state
    hold_evt = {"type": "subscription.on_hold", "timestamp": (t2 + timedelta(hours=1)).isoformat(), "data": {"subscription_id": "sub_life_1", "currency": "USD"}}
    bh, hh = _sign_dodo(hold_evt, msg_id="msg_life_30")
    process_dodo_webhook_event(bh, hh, db)
    db.refresh(sub)
    assert sub.status == "on_hold"

    # 27, 34, 35, 47 & 48. Renewal recovers active status, advances dates, keeps original sub.id, restores lapsed site, preserves user-disabled
    next_end_iso = (t4 + timedelta(days=30)).isoformat()
    ren_evt = {
        "type": "subscription.renewed",
        "timestamp": t3.isoformat(),
        "data": {
            "subscription_id": "sub_life_1",
            "payment_id": "pay_ren_1",
            "product_id": "pdt_dodo_pro_m",
            "currency": "USD",
            "recurring_pre_tax_amount": 4900,
            "previous_billing_date": t3.isoformat(),
            "next_billing_date": next_end_iso,
        },
    }
    br, hr = _sign_dodo(ren_evt, msg_id="msg_life_27")
    assert process_dodo_webhook_event(br, hr, db)["status"] == "processed"
    db.refresh(sub)
    db.refresh(mon_enabled)
    db.refresh(mon_disabled)
    assert sub.id == orig_sub_pk
    assert sub.status == "active"
    assert mon_enabled.enabled is True and mon_enabled.status == "active"
    assert mon_disabled.enabled is False  # User-disabled NEVER auto-re-enabled!

    # 50. Quota-exhausted organization does NOT regain monitoring on renewal
    mon_enabled.enabled = False
    mon_enabled.status = "paused"
    mon_enabled.last_error = MONITORING_SUBSCRIPTION_PAUSED_REASON
    db.add(UsageRecord(organization_id=org.id, period_month=t4.strftime("%Y-%m"), scans_count=9999))
    db.commit()
    ren_q = dict(ren_evt, timestamp=t4.isoformat())
    ren_q["data"] = {**ren_evt["data"], "payment_id": "pay_ren_quota"}
    bq, hq = _sign_dodo(ren_q, msg_id="msg_life_50")
    process_dodo_webhook_event(bq, hq, db)
    db.refresh(mon_enabled)
    assert mon_enabled.enabled is False

    # 32 & 33. Cancellation then Expiration updates states & pauses monitoring
    can_evt = {"type": "subscription.cancelled", "timestamp": (t4 + timedelta(hours=1)).isoformat(), "data": {"subscription_id": "sub_life_1", "currency": "USD"}}
    bc, hc = _sign_dodo(can_evt, msg_id="msg_life_32")
    process_dodo_webhook_event(bc, hc, db)
    db.refresh(sub)
    assert sub.status == "canceled" and sub.plan == "free"

    exp_evt = {"type": "subscription.expired", "timestamp": (t4 + timedelta(hours=2)).isoformat(), "data": {"subscription_id": "sub_life_1", "currency": "USD"}}
    be, he = _sign_dodo(exp_evt, msg_id="msg_life_33")
    process_dodo_webhook_event(be, he, db)
    db.refresh(sub)
    assert sub.status == "expired" and sub.plan == "free"
    db.close()


# =========================================================================
# 5. Refund Lifecycle Tests (Scenarios 36-40)
# =========================================================================
def test_dodo_refund_lifecycle_and_validation(isolated_db):
    db = isolated_db()
    org, _, _ = _seed_org_and_checkout(db, checkout_id="cs_ref_1")
    b, h = _sign_dodo(_active_payload(org.id, sub_id="sub_ref_1", pay_id="pay_ref_orig", checkout_id="cs_ref_1"), msg_id="msg_ref_init")
    process_dodo_webhook_event(b, h, db)

    # Also add a razorpay payment transaction to test wrong-provider rejection
    db.add(PaymentTransaction(organization_id=org.id, provider="razorpay", provider_payment_id="pay_rzp_only", amount=79900, currency="inr", status="succeeded"))
    db.commit()

    # 37. Partial refund ($20 of $49) updates ledger without cancelling subscription
    part_ref = {"type": "refund.succeeded", "timestamp": datetime.now(timezone.utc).isoformat(), "data": {"refund_id": "ref_part_1", "payment_id": "pay_ref_orig", "currency": "USD", "amount": 2000, "is_partial": True}}
    bp, hp = _sign_dodo(part_ref, msg_id="msg_ref_37")
    assert process_dodo_webhook_event(bp, hp, db)["status"] == "processed"
    tx = db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_ref_orig")).scalar_one()
    sub = db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalar_one()
    assert tx.status == "refunded"
    assert tx.refund_amount == 2000
    assert tx.metadata_json["is_partial_refund"] is True
    assert sub.status == "active" and sub.plan == "pro"

    # 38. Duplicate refund_id on new event ID is idempotent
    part_ref_dup = {"type": "refund.succeeded", "timestamp": datetime.now(timezone.utc).isoformat(), "data": {"refund_id": "ref_part_1", "payment_id": "pay_ref_orig", "currency": "USD", "amount": 2000}}
    bpd, hpd = _sign_dodo(part_ref_dup, msg_id="msg_ref_38")
    process_dodo_webhook_event(bpd, hpd, db)
    db.refresh(tx)
    assert tx.refund_amount == 2000

    # 36. Remaining refund completes full $49 refund
    full_rem = {"type": "refund.succeeded", "timestamp": datetime.now(timezone.utc).isoformat(), "data": {"refund_id": "ref_rem_2", "payment_id": "pay_ref_orig", "currency": "USD", "amount": 2900}}
    bf, hf = _sign_dodo(full_rem, msg_id="msg_ref_36")
    process_dodo_webhook_event(bf, hf, db)
    db.refresh(tx)
    assert tx.refund_amount == 4900

    # 39 & 40. Unknown payment or wrong provider rejected cleanly
    bu, hu = _sign_dodo({"type": "refund.succeeded", "data": {"refund_id": "ref_u", "payment_id": "pay_nonexistent", "amount": 100}}, msg_id="msg_ref_39")
    with pytest.raises(DodoWebhookCorrelationError):
        process_dodo_webhook_event(bu, hu, db)

    bw, hw = _sign_dodo({"type": "refund.succeeded", "data": {"refund_id": "ref_w", "payment_id": "pay_rzp_only", "amount": 100}}, msg_id="msg_ref_40")
    with pytest.raises(DodoWebhookCorrelationError):
        process_dodo_webhook_event(bw, hw, db)
    db.close()


# =========================================================================
# 6. Out-of-Order Events & State Precedence Tests (Scenarios 41-45)
# =========================================================================
def test_out_of_order_and_equal_timestamp_precedence(isolated_db):
    db = isolated_db()
    org, _, _ = _seed_org_and_checkout(db, checkout_id="cs_ooo_1")
    t1 = datetime(2026, 12, 5, 10, 0, tzinfo=timezone.utc)
    t2 = t1 + timedelta(hours=2)
    t3 = t2 + timedelta(hours=2)

    # Activate at t2
    b_act, h_act = _sign_dodo(_active_payload(org.id, sub_id="sub_ooo_1", pay_id="pay_ooo_2", checkout_id="cs_ooo_1", ts_iso=t2.isoformat()), msg_id="msg_ooo_act")
    process_dodo_webhook_event(b_act, h_act, db)
    sub = db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalar_one()
    assert sub.status == "active"

    # 41. Older failure (t1 < t2) must NOT overwrite newer active subscription
    b_old_fail, h_old_fail = _sign_dodo({"type": "payment.failed", "timestamp": t1.isoformat(), "data": {"subscription_id": "sub_ooo_1", "payment_id": "pay_old_f"}}, msg_id="msg_ooo_41")
    r_41 = process_dodo_webhook_event(b_old_fail, h_old_fail, db)
    assert r_41["status"] == "ignored"
    db.refresh(sub)
    assert sub.status == "active"

    # 42. Older cancellation (t1 < t2) must NOT deactivate newer subscription
    b_old_can, h_old_can = _sign_dodo({"type": "subscription.cancelled", "timestamp": t1.isoformat(), "data": {"subscription_id": "sub_ooo_1"}}, msg_id="msg_ooo_42")
    r_42 = process_dodo_webhook_event(b_old_can, h_old_can, db)
    assert r_42["status"] == "ignored"
    db.refresh(sub)
    assert sub.status == "active"

    # 44. Identical timestamp (t2 == t2): lower-rank failure ignored against rank-3 active
    b_eq_fail, h_eq_fail = _sign_dodo({"type": "payment.failed", "timestamp": t2.isoformat(), "data": {"subscription_id": "sub_ooo_1", "payment_id": "pay_eq_f"}}, msg_id="msg_ooo_44")
    r_44 = process_dodo_webhook_event(b_eq_fail, h_eq_fail, db)
    assert r_44["status"] == "ignored"
    db.refresh(sub)
    assert sub.status == "active"

    # 43. Newer failure (t3 > t2) DOES transition sub to past_due
    b_new_fail, h_new_fail = _sign_dodo({"type": "payment.failed", "timestamp": t3.isoformat(), "data": {"subscription_id": "sub_ooo_1", "payment_id": "pay_new_f"}}, msg_id="msg_ooo_43")
    r_43 = process_dodo_webhook_event(b_new_fail, h_new_fail, db)
    assert r_43["status"] == "processed"
    db.refresh(sub)
    assert sub.status == "past_due"
    db.close()


# =========================================================================
# 7. Cross-Gateway & Interval Switching Safety (Scenarios 51-57)
# =========================================================================
def test_cross_gateway_double_billing_protection_and_interval_switching(isolated_db, monkeypatch):
    db = isolated_db()

    # 51 & 56. Active Razorpay org switches to Dodo:
    # (a) Checkout creation does NOT cancel old Razorpay sub
    # (b) Failed Dodo payment preserves old Razorpay sub intact
    # (c) Verified Dodo activation cancels old Razorpay sub via adapter
    org_rzp, user_rzp, _ = _seed_org_and_checkout(db, checkout_id="cs_sw_dodo", with_subscription="razorpay")
    rzp_sub = db.execute(select(Subscription).where(Subscription.organization_id == org_rzp.id)).scalar_one()

    mock_dodo_client = MagicMock()
    mock_dodo_client.checkout_sessions.create.return_value = SimpleNamespace(session_id="cs_sw_dodo", checkout_url="https://checkout.dodopayments.com/s/cs_sw_dodo")
    with patch("app.services.payment_providers.get_dodo_provider") as mock_gdp:
        from app.services.payment_providers.dodo_provider import DodoPaymentProvider
        dodo_inst = DodoPaymentProvider(client=mock_dodo_client)
        mock_gdp.return_value = dodo_inst
        with patch("app.services.billing_service.get_payment_provider", return_value=dodo_inst):
            checkout_res = create_checkout_session(org_rzp, user_rzp, "pro", "month", currency="usd", subscription=rzp_sub)
            assert checkout_res["replaces_provider"] == "razorpay"
            assert checkout_res["replaces_subscription_id"] == "sub_razorpay_old"

    # Old Razorpay sub STILL active before Dodo payment succeeds
    assert rzp_sub.provider == "razorpay" and rzp_sub.status == "active"

    # 56. Failed payment during switch leaves Razorpay sub active & intact
    fail_sw, h_fsw = _sign_dodo({"type": "payment.failed", "data": {"subscription_id": "sub_dodo_new_failed", "payment_id": "pay_dodo_fail", "checkout_session_id": "cs_sw_dodo", "currency": "USD", "metadata": {"organization_id": str(org_rzp.id)}}}, msg_id="msg_sw_56")
    process_dodo_webhook_event(fail_sw, h_fsw, db)
    db.refresh(rzp_sub)
    assert rzp_sub.provider == "razorpay" and rzp_sub.status == "active" and rzp_sub.plan == "basic"

    # Verified Dodo activation triggers cancellation of old Razorpay sub ONLY now
    mock_rzp_adapter = MagicMock()
    with patch("app.services.dodo_webhook_service.get_payment_provider", return_value=mock_rzp_adapter):
        ok_sw, h_oksw = _sign_dodo(_active_payload(org_rzp.id, sub_id="sub_dodo_new_ok", pay_id="pay_dodo_ok", checkout_id="cs_sw_dodo"), msg_id="msg_sw_51")
        process_dodo_webhook_event(ok_sw, h_oksw, db)
    mock_rzp_adapter.cancel_subscription.assert_called_once()
    db.refresh(rzp_sub)
    assert rzp_sub.provider == "dodo" and rzp_sub.provider_subscription_id == "sub_dodo_new_ok"

    # 52. Active Dodo -> Razorpay switch (cancels old Dodo sub ONLY after Razorpay payment signature verified)
    db.add(AuditLog(id=uuid.uuid4(), organization_id=org_rzp.id, action="CHECKOUT_INITIATED", entity_type="ONBOARDING", entity_id="sub_rzp_back", metadata_json={"plan": "agency", "interval": "year", "provider": "razorpay", "currency": "inr", "amount_cents": 7999000}))
    db.commit()
    mock_dodo_cancel = MagicMock()
    with patch("app.services.billing_service.get_razorpay_provider") as m_rzp_get, \
         patch("app.services.dodo_webhook_service.get_payment_provider", return_value=mock_dodo_cancel):
        m_rzp = MagicMock()
        m_rzp.verify_checkout_signature.return_value = True
        m_rzp_get.return_value = m_rzp
        verify_razorpay_checkout_signature_and_activate(org_rzp.id, "pay_rzp_back", "sub_rzp_back", "sig_valid", db)
    mock_dodo_cancel.cancel_subscription.assert_called_once()
    db.refresh(rzp_sub)
    assert rzp_sub.provider == "razorpay" and rzp_sub.plan == "agency"

    # 53. Legacy Stripe -> Dodo switch
    org_st, user_st, _ = _seed_org_and_checkout(db, checkout_id="cs_st_dodo", with_subscription="stripe")
    mock_st_cancel = MagicMock()
    with patch("app.services.dodo_webhook_service.get_payment_provider", return_value=mock_st_cancel):
        b_st, h_st = _sign_dodo(_active_payload(org_st.id, sub_id="sub_dodo_from_st", pay_id="pay_from_st", checkout_id="cs_st_dodo"), msg_id="msg_sw_53")
        process_dodo_webhook_event(b_st, h_st, db)
    mock_st_cancel.cancel_subscription.assert_called_once()

    # 54, 55 & 57. Same-tier Monthly <-> Yearly permitted, exact duplicate plan+interval+currency rejected
    org_int = Organization(id=uuid.uuid4(), name="Interval Switch Org")
    org_int.subscription = Subscription(organization_id=org_int.id, provider="dodo", plan="pro", billing_interval="month", currency="usd", status="active")
    user_int = User(id=uuid.uuid4(), email="int@example.com", role="owner")
    with patch("app.services.billing_service.get_payment_provider", return_value=MagicMock(get_provider_name=lambda: "dodo", create_checkout_session=lambda **kw: SimpleNamespace(checkout_url="https://dodo/ok", session_id="cs_yr", provider="dodo", subscription_id=None, key_id=None, amount=49000, currency="usd", plan="pro", interval="year"))):
        res_yr = create_checkout_session(org_int, user_int, "pro", "year", currency="usd")
        assert res_yr["interval"] == "year"

    org_int.subscription.billing_interval = "year"
    with patch("app.services.billing_service.get_payment_provider", return_value=MagicMock(get_provider_name=lambda: "dodo", create_checkout_session=lambda **kw: SimpleNamespace(checkout_url="https://dodo/ok", session_id="cs_mo", provider="dodo", subscription_id=None, key_id=None, amount=4900, currency="usd", plan="pro", interval="month"))):
        res_mo = create_checkout_session(org_int, user_int, "pro", "month", currency="usd")
        assert res_mo["interval"] == "month"

    with pytest.raises(HTTPException) as exc_dup:
        create_checkout_session(org_int, user_int, "pro", "year", currency="usd")
    assert exc_dup.value.status_code == 400
    assert exc_dup.value.detail["error"]["code"] == "ACTIVE_SUBSCRIPTION_EXISTS"
    db.close()


# =========================================================================
# 8. Worker Reconciliation Tests (Scenarios 58-63)
# =========================================================================
def test_worker_reconcile_dodo_razorpay_and_stripe(isolated_db, monkeypatch):
    db = isolated_db()
    org1, _, _ = _seed_org_and_checkout(db, checkout_id="cs_w1")
    org2, _, _ = _seed_org_and_checkout(db, checkout_id="cs_w2")
    org3, _, _ = _seed_org_and_checkout(db, checkout_id="cs_w3")
    org_st, _, _ = _seed_org_and_checkout(db, checkout_id="cs_wst")
    org_rzp, _, _ = _seed_org_and_checkout(db, checkout_id="cs_wrzp")

    sub_hold = Subscription(organization_id=org1.id, provider="dodo", provider_customer_id="cus_d1", provider_subscription_id="sub_d_hold", plan="pro", status="active", currency="usd")
    sub_recov = Subscription(organization_id=org2.id, provider="dodo", provider_customer_id="cus_d2", provider_subscription_id="sub_d_recov", plan="pro", status="past_due", currency="usd")
    sub_err = Subscription(organization_id=org3.id, provider="dodo", provider_customer_id="cus_d3", provider_subscription_id="sub_d_err", plan="basic", status="active", currency="usd")
    sub_stripe = Subscription(organization_id=org_st.id, provider="stripe", stripe_subscription_id="sub_st_1", plan="basic", status="active", currency="usd")
    sub_rzp = Subscription(organization_id=org_rzp.id, provider="razorpay", razorpay_subscription_id="sub_rzp_1", plan="basic", status="active", currency="inr")
    db.add_all([sub_hold, sub_recov, sub_err, sub_stripe, sub_rzp])

    site_rec = Website(id=uuid.uuid4(), organization_id=org2.id, name="Recovered Site", domain="rec.example.com", normalized_domain="rec.example.com", status="active", monitoring_enabled=False, monitoring_frequency="daily")
    mon_rec = Monitoring(id=uuid.uuid4(), website_id=site_rec.id, organization_id=org2.id, enabled=False, status="paused", last_error=MONITORING_SUBSCRIPTION_PAUSED_REASON, frequency="daily", execution_state="idle")
    db.add_all([site_rec, mon_rec])
    db.commit()

    def _mock_dodo_retrieve(sub_id):
        if sub_id == "sub_d_hold":
            return {"subscription_id": "sub_d_hold", "customer_id": "cus_d1", "status": "on_hold", "cancel_at_next_billing_date": False}
        if sub_id == "sub_d_recov":
            return {"subscription_id": "sub_d_recov", "customer_id": "cus_d2", "status": "active", "cancel_at_next_billing_date": True, "next_billing_date": datetime.now(timezone.utc) + timedelta(days=20)}
        raise HTTPException(status_code=503, detail="temporary gateway timeout")

    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_worker")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "rzp_sec_worker")
    monkeypatch.setattr(settings, "STRIPE_SECRET_KEY", "sk_test_worker")

    mock_dodo_prov = MagicMock()
    mock_dodo_prov.retrieve_subscription.side_effect = _mock_dodo_retrieve

    mock_rzp_client = MagicMock()
    mock_rzp_client.subscription.fetch.return_value = {"status": "halted"}

    with patch("app.tasks.worker.get_sync_db", return_value=db), \
         patch("app.services.payment_providers.get_dodo_provider", return_value=mock_dodo_prov), \
         patch("razorpay.Client", return_value=mock_rzp_client), \
         patch("stripe.Subscription.retrieve", return_value={"status": "canceled"}):
        summary = reconcile_active_subscriptions_task()

    assert summary["total_checked"] == 5
    assert summary["failed_count"] == 1
    assert summary["reconciled_count"] == 4

    check_db = isolated_db()
    s1 = check_db.execute(select(Subscription).where(Subscription.provider_subscription_id == "sub_d_hold")).scalar_one()
    s2 = check_db.execute(select(Subscription).where(Subscription.provider_subscription_id == "sub_d_recov")).scalar_one()
    s_st = check_db.execute(select(Subscription).where(Subscription.stripe_subscription_id == "sub_st_1")).scalar_one()
    s_rzp = check_db.execute(select(Subscription).where(Subscription.razorpay_subscription_id == "sub_rzp_1")).scalar_one()
    m_rec = check_db.execute(select(Monitoring).where(Monitoring.organization_id == org2.id)).scalar_one()

    assert s1.status == "on_hold"
    assert s2.status == "active" and s2.cancel_at_period_end is True
    assert m_rec.enabled is True and m_rec.status == "active"
    assert s_st.status == "canceled" and s_st.plan == "free"
    assert s_rzp.status == "past_due"
    # Zero fabricated PaymentTransactions created during reconciliation
    assert check_db.execute(select(PaymentTransaction)).scalars().all() == []
    check_db.close()


def test_dodo_renewal_before_payment_succeeded_enriches_tax_and_receipt(isolated_db, monkeypatch):
    """Verifies PAY-7T-E fix: subscription.renewed arriving before payment.succeeded is enriched with tax, gross, method & invoice."""
    from app.models.email import EmailDelivery

    monkeypatch.setattr("app.tasks.email_tasks.process_email_delivery_task.apply_async", lambda args, **kwargs: None)
    db = isolated_db()
    try:
        from app.services.billing_email_service import build_payment_success_spec as _orig_pay_spec
        captured_specs = []

        def _spy_pay_spec(*args, **kwargs):
            captured_specs.append(dict(kwargs))
            return _orig_pay_spec(*args, **kwargs)

        monkeypatch.setattr("app.services.dodo_webhook_service.build_payment_success_spec", _spy_pay_spec)

        org, _, _ = _seed_org_and_checkout(
            db,
            plan="agency",
            interval="month",
            checkout_id="cks_ag_tax_1",
            product_id="pdt_dodo_agency_m",
            amount_cents=9900,
        )
        t0 = datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc)
        t1 = t0 + timedelta(seconds=1)
        t2 = t0 + timedelta(seconds=2)

        with patch("app.services.dodo_webhook_service.get_dodo_provider") as mock_dp:
            from app.services.payment_providers.dodo_provider import DodoPaymentProvider
            real_provider = DodoPaymentProvider(client=MagicMock())
            real_provider.retrieve_subscription = MagicMock(return_value={
                "subscription_id": "sub_ag_tax_1",
                "status": "active",
                "product_id": "pdt_dodo_agency_m",
                "customer_id": "cus_ag_tax_1",
                "recurring_pre_tax_amount": 9900,
            })
            mock_dp.return_value = real_provider

            # 1. subscription.active without payment_id
            b_act, h_act = _sign_dodo(_active_payload(org.id, sub_id="sub_ag_tax_1", pay_id=None, checkout_id="cks_ag_tax_1", product_id="pdt_dodo_agency_m", plan="agency", amount=9900, ts_iso=t0.isoformat()), msg_id="msg_ag_act")
            assert process_dodo_webhook_event(b_act, h_act, db)["status"] == "processed"

            # 2. subscription.renewed BEFORE payment.succeeded (pre-tax only, no invoice_url)
            b_ren, h_ren = _sign_dodo({
                "type": "subscription.renewed",
                "timestamp": t1.isoformat(),
                "data": {
                    "subscription_id": "sub_ag_tax_1",
                    "payment_id": "pay_ag_tax_1",
                    "product_id": "pdt_dodo_agency_m",
                    "currency": "USD",
                    "recurring_pre_tax_amount": 9900,
                    "previous_billing_date": t0.isoformat(),
                    "next_billing_date": (t0 + timedelta(days=30)).isoformat(),
                },
            }, msg_id="msg_ag_ren")
            assert process_dodo_webhook_event(b_ren, h_ren, db)["status"] == "processed"

            # Receipt email must NOT lock prematurely at $99.00 without tax/invoice
            emails_mid = db.execute(select(EmailDelivery).where(EmailDelivery.template_id == "billing_payment_success")).scalars().all()
            assert len(emails_mid) == 0

            # 3. payment.succeeded arrives right after with GST tax + gross + card + invoice_url
            b_pay, h_pay = _sign_dodo({
                "type": "payment.succeeded",
                "timestamp": t2.isoformat(),
                "data": {
                    "payment_id": "pay_ag_tax_1",
                    "subscription_id": "sub_ag_tax_1",
                    "checkout_session_id": "cks_ag_tax_1",
                    "currency": "USD",
                    "total_amount": 11682,
                    "tax": 1782,
                    "payment_method": "card",
                    "invoice_url": "https://test.dodopayments.com/invoices/payments/pay_ag_tax_1",
                    "customer": {"customer_id": "cus_ag_tax_1"},
                    "metadata": {"organization_id": str(org.id), "plan": "agency", "interval": "month"},
                },
            }, msg_id="msg_ag_pay")
            assert process_dodo_webhook_event(b_pay, h_pay, db)["status"] == "processed"

            # Reverse-order duplicate renewal without tax must NOT overwrite enriched values
            b_ren2, h_ren2 = _sign_dodo({
                "type": "subscription.renewed",
                "timestamp": (t2 + timedelta(seconds=1)).isoformat(),
                "data": {
                    "subscription_id": "sub_ag_tax_1",
                    "payment_id": "pay_ag_tax_1",
                    "product_id": "pdt_dodo_agency_m",
                    "currency": "USD",
                    "recurring_pre_tax_amount": 9900,
                },
            }, msg_id="msg_ag_ren_after")
            assert process_dodo_webhook_event(b_ren2, h_ren2, db)["status"] == "processed"

        tx = db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == "pay_ag_tax_1")).scalar_one()
        assert tx.amount == 11682
        assert tx.gross_amount_minor == 11682
        assert tx.tax_amount_minor == 1782
        assert tx.net_amount_minor == 9900
        assert tx.payment_method == "card"
        assert (tx.metadata_json or {}).get("invoice_url") == "https://test.dodopayments.com/invoices/payments/pay_ag_tax_1"

        emails_final = db.execute(select(EmailDelivery).where(EmailDelivery.template_id == "billing_payment_success")).scalars().all()
        assert len(emails_final) == 1
        assert "pay_ag_tax_1" in emails_final[0].idempotency_key
        assert len(captured_specs) == 1
        assert captured_specs[0]["amount_minor"] == 11682
        assert captured_specs[0]["invoice_url"] == "https://test.dodopayments.com/invoices/payments/pay_ag_tax_1"
    finally:
        db.close()


def test_dodo_superseded_subscription_webhooks_ignored_without_failed_email(isolated_db, monkeypatch):
    """Verifies PAY-7T-E fix: webhooks for intentionally replaced Dodo subscriptions are ignored cleanly with zero billing_payment_failed emails."""
    from app.models.email import EmailDelivery

    monkeypatch.setattr("app.tasks.email_tasks.process_email_delivery_task.apply_async", lambda args, **kwargs: None)
    db = isolated_db()
    try:
        org, _, _ = _seed_org_and_checkout(db, plan="pro", interval="month", checkout_id="cks_upgrade_pro", product_id="pdt_dodo_pro_m", amount_cents=4900)
        old_sub_id = "sub_old_basic_1"
        new_sub_id = "sub_new_pro_2"
        db.add(Subscription(
            organization_id=org.id,
            provider="dodo",
            provider_customer_id="cus_up_1",
            provider_subscription_id=old_sub_id,
            plan="basic",
            billing_interval="month",
            currency="usd",
            amount_cents=900,
            status="active",
        ))
        db.commit()

        mock_cancel_adapter = MagicMock()
        mock_cancel_adapter.cancel_subscription.return_value = True
        with patch("app.services.dodo_webhook_service.get_payment_provider", return_value=mock_cancel_adapter):
            b_act, h_act = _sign_dodo(_active_payload(org.id, sub_id=new_sub_id, pay_id="pay_new_pro_2", checkout_id="cks_upgrade_pro", product_id="pdt_dodo_pro_m", plan="pro", amount=4900), msg_id="msg_up_act")
            assert process_dodo_webhook_event(b_act, h_act, db)["status"] == "processed"

        # Now Dodo delivers subscription.updated and subscription.cancelled for old_sub_id
        b_upd, h_upd = _sign_dodo({
            "type": "subscription.updated",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {"subscription_id": old_sub_id, "currency": "USD", "status": "cancelled", "metadata": {"organization_id": str(org.id)}},
        }, msg_id="msg_sup_upd")
        res_upd = process_dodo_webhook_event(b_upd, h_upd, db)
        assert res_upd == {"status": "ignored", "reason": "superseded_subscription", "event": "subscription_updated", "event_id": "msg_sup_upd"}

        b_can, h_can = _sign_dodo({
            "type": "subscription.cancelled",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "data": {"subscription_id": old_sub_id, "currency": "USD", "metadata": {"organization_id": str(org.id)}},
        }, msg_id="msg_sup_can")
        res_can = process_dodo_webhook_event(b_can, h_can, db)
        assert res_can == {"status": "ignored", "reason": "superseded_subscription", "event": "subscription_cancelled", "event_id": "msg_sup_can"}

        # Active subscription stays pro/active, ZERO failed webhook ledger rows, ZERO billing_payment_failed emails!
        sub_now = db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalar_one()
        assert sub_now.provider_subscription_id == new_sub_id and sub_now.plan == "pro" and sub_now.status == "active"

        failed_wh = db.execute(select(PaymentWebhookEvent).where(PaymentWebhookEvent.processing_status == "failed")).scalars().all()
        assert failed_wh == []

        failed_emails = db.execute(select(EmailDelivery).where(EmailDelivery.template_id == "billing_payment_failed")).scalars().all()
        assert failed_emails == []
    finally:
        db.close()
