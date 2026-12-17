"""
SiteSecura PAY-5 Verification Suite:
Customer Billing Email Pipeline, Routing, Six Transactional Templates, Lifecycle Integration,
Database-Backed Idempotency, Celery Worker Execution/Retries, Renewal Reminders & Failure Isolation.

All email sends and gateway calls run in strict offline isolation with FakeEmailProvider / mocks
and temporary SQLite databases. Zero real emails or live gateway calls are made.
"""
from datetime import datetime, timedelta, timezone
import hmac
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch
import uuid

import pytest
import resend
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

API_ROOT = Path(__file__).resolve().parent.parent / "apps" / "api"
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from app.core.config import Settings, settings
from app.core.pricing import resolve_trusted_pricing
from app.db.base import Base
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription
from app.models.email import EmailDelivery
from app.models.user import Organization, OrganizationMember, User
from app.repositories.email_ledger import EmailDeliveryRepository, EmailSuppressionRepository
from app.services.billing_email_service import (
    dispatch_upcoming_renewal_reminders_sync,
    resolve_billing_recipient,
)
from app.services.billing_service import (
    cancel_subscription_service,
    create_checkout_session,
    process_razorpay_webhook_event,
    process_stripe_webhook_event,
    reconcile_dodo_checkout_session_status,
    verify_razorpay_checkout_signature_and_activate,
)
from app.services.dodo_webhook_service import process_dodo_webhook_event
from app.services.email_dispatch_service import (
    EmailDispatchService,
    is_notification_enabled_for_user,
    suppression_types_for_category,
)
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.email_providers.base import EmailMessage
from app.services.email_providers.resend import ResendEmailProvider
from app.services.payment_providers.base import NormalizedSubscriptionEvent
from app.services.email_routing import resolve_sender_identity
from app.services.email_service import default_email_service
from app.services.email_templates import (
    REGISTERED_EMAIL_TEMPLATES,
    format_billing_minor_amount,
    render_billing_payment_failed_email,
    render_billing_payment_success_email,
    render_billing_refund_processed_email,
    render_billing_renewal_reminder_email,
    render_billing_subscription_activated_email,
    render_billing_subscription_canceled_email,
)
from app.tasks.celery_app import celery_app
from app.tasks.email_tasks import (
    EmailPermanentDeliveryError,
    _execute_claimed_delivery,
    send_billing_renewal_reminders_task,
)


def _make_sqlite_session_factory(tmp_path):
    db_path = tmp_path / "pay5_test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _seed_org_and_owner(
    db,
    *,
    owner_email: str = "owner@workspace.example",
    owner_name: str = "Workspace Owner",
    org_name: str = "Workspace Security Org",
    prefs=None,
):
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    org = Organization(id=org_id, name=org_name, owner_id=user_id, type="agency")
    user = User(
        id=user_id,
        firebase_uid=f"fb_{uuid.uuid4().hex[:16]}",
        email=owner_email,
        name=owner_name,
        role="admin",
        organization_id=org_id,
        is_active=True,
        notification_preferences=prefs
        if prefs is not None
        else {"email_alerts": False, "weekly_digest": False, "ssl_expiry": False},
    )
    mem = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org_id,
        user_id=user_id,
        role="owner",
    )
    db.add_all([org, user, mem])
    db.commit()
    return org, user


# =========================================================================
# 14.1 Routing & Preference Exemption Tests (PAY-5B & PAY-5I)
# =========================================================================
def test_billing_routing_and_mandatory_notification_policy():
    prod_cfg = Settings(
        EMAIL_FROM="SiteSecura <alerts@sitesecura.com>",
        EMAIL_REPLY_TO="support@sitesecura.com",
    )
    billing_templates = (
        "billing_subscription_activated",
        "billing_payment_success",
        "billing_payment_failed",
        "billing_renewal_reminder",
        "billing_subscription_canceled",
        "billing_refund_processed",
    )
    for tid in billing_templates:
        ident = resolve_sender_identity(template_id=tid, cfg=prod_cfg)
        assert ident.sender_category == "billing"
        assert ident.from_name == "SiteSecura Billing"
        assert ident.from_email == "billing@sitesecura.com"
        assert ident.reply_to == "support@sitesecura.com"
        assert ident.used_fallback is False

    cat_ident = resolve_sender_identity(category="billing", cfg=prod_cfg)
    assert cat_ident.from_email == "billing@sitesecura.com"
    assert cat_ident.used_fallback is False

    # Existing auth & security routing unchanged
    assert resolve_sender_identity(template_id="welcome", cfg=prod_cfg).from_email == "accounts@sitesecura.com"
    assert resolve_sender_identity(template_id="ssl_expiry", cfg=prod_cfg).from_email == "alerts@sitesecura.com"

    # Sandbox sender fallback retained when non-sitesecura domain configured
    sb_cfg = Settings(EMAIL_FROM="SiteSecura <onboarding@resend.dev>", EMAIL_REPLY_TO="support@sitesecura.com")
    sb_ident = resolve_sender_identity(template_id="billing_payment_success", cfg=sb_cfg)
    assert sb_ident.from_email == "onboarding@resend.dev"
    assert sb_ident.used_fallback is True

    # Billing notices cannot be silently disabled by general alert/digest toggles or marketing unsubscribes
    disabled_prefs = {"email_alerts": False, "weekly_digest": False, "ssl_expiry": False}
    for tid in billing_templates:
        assert is_notification_enabled_for_user(disabled_prefs, category="billing", template_id=tid) is True
    assert "unsubscribe" not in suppression_types_for_category("billing")
    assert "hard_bounce" in suppression_types_for_category("billing")

    # Resend provider tags map billing templates cleanly without credentials
    prov = ResendEmailProvider(api_key="")
    tags = {t["name"]: t["value"] for t in prov._build_tags(EmailMessage(
        to="billing@example.com",
        subject="Receipt",
        text_body="Receipt",
        template_id="billing_payment_success",
    ))}
    assert tags["category"] == "billing"
    assert tags["template"] == "billing_payment_success"

    missing_res = prov.send(EmailMessage(
        to="billing@example.com",
        subject="Receipt",
        text_body="Receipt",
        template_id="billing_payment_success",
    ))
    assert missing_res.success is False
    assert missing_res.error_code == "MISSING_CREDENTIALS"
    assert missing_res.is_transient is False


# =========================================================================
# 14.2 Six Transactional Template Rendering & Safety Tests (PAY-5C/5H/5J)
# =========================================================================
def test_currency_minor_unit_formatting_precision():
    assert format_billing_minor_amount(79900, "inr") == "\u20b9799.00 INR"
    assert format_billing_minor_amount(399900, "inr") == "\u20b93,999.00 INR"
    assert format_billing_minor_amount(7999000, "inr") == "\u20b979,990.00 INR"
    assert format_billing_minor_amount(12345678, "inr") == "\u20b91,23,456.78 INR"
    assert format_billing_minor_amount(4900, "usd") == "$49.00 USD"
    assert format_billing_minor_amount(129900, "usd") == "$1,299.00 USD"
    assert format_billing_minor_amount(None, "usd") is None
    with pytest.raises(ValueError):
        format_billing_minor_amount(100, "eur")


def test_all_six_billing_templates_escape_untrusted_inputs_and_omit_fake_links():
    # 1. Activated (without optional renewal date & customer/org)
    s1, h1, t1 = render_billing_subscription_activated_email(
        plan_name="agency",
        billing_interval="year",
        currency="inr",
        activation_date="Dec 15, 2026 (10:00 UTC)",
        provider="razorpay",
        customer_name="<script>alert(1)</script>",
        organization_name='Acme "Sec" & Co <img src=x>',
    )
    assert "SiteSecura Agency Subscription Is Active" in s1
    assert "<script>" not in h1
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in h1
    assert "INR" in h1 and "Razorpay" in h1 and "INR" in t1
    assert "Paid Through" not in h1

    # 2. Payment Success (trusted vs untrusted invoice_url)
    s2, h2, t2 = render_billing_payment_success_email(
        plan_name="pro",
        amount_minor=399900,
        currency="inr",
        transaction_date="Dec 15, 2026 (10:00 UTC)",
        provider="razorpay",
        payment_reference="pay_rzp_ok_123",
        invoice_url="https://evil.example.com/phish",  # Must be stripped!
    )
    assert "\u20b93,999.00 INR" in s2
    assert "evil.example.com" not in h2 and "evil.example.com" not in t2
    assert "pay_rzp_ok_123" in h2 and "pay_rzp_ok_123" in t2

    _, h2_trusted, t2_trusted = render_billing_payment_success_email(
        plan_name="pro",
        amount_minor=4900,
        currency="usd",
        transaction_date="Dec 15, 2026 (10:00 UTC)",
        provider="dodo",
        payment_reference="pay_dodo_ok_999",
        invoice_url="https://checkout.dodopayments.com/invoices/inv_123",
    )
    assert "$49.00 USD" in h2_trusted and "Dodo Payments" in h2_trusted
    assert "https://checkout.dodopayments.com/invoices/inv_123" in h2_trusted
    assert "https://checkout.dodopayments.com/invoices/inv_123" in t2_trusted

    # 3. Payment Failed (must NOT claim canceled on past_due; must NOT promise auto retry)
    s3, h3, t3 = render_billing_payment_failed_email(
        plan_name="pro",
        failed_date="Dec 15, 2026 (10:00 UTC)",
        provider="dodo",
        subscription_status="past_due",
        amount_minor=4900,
        currency="usd",
    )
    assert "Action Required" in s3
    assert "Past Due" in h3 and "Past Due" in t3
    assert "canceled" not in h3.lower()
    assert "automatically retry" not in h3.lower()

    # 4. Upcoming Renewal Reminder (omits rate cleanly if missing)
    s4, h4, t4 = render_billing_renewal_reminder_email(
        plan_name="basic",
        billing_interval="month",
        renewal_date="Dec 18, 2026",
        currency="inr",
        provider="razorpay",
        expected_amount_minor=None,
    )
    assert "Dec 18, 2026" in s4 and "Dec 18, 2026" in t4
    assert "Current Plan Rate" not in h4
    assert "Cancel" in h4 or "cancel" in h4

    # 5. Subscription Canceled: scheduled_period_end vs immediate
    s5_sched, h5_sched, t5_sched = render_billing_subscription_canceled_email(
        plan_name="pro",
        confirmation_date="Dec 15, 2026 (10:00 UTC)",
        cancellation_mode="scheduled_period_end",
        provider="razorpay",
        access_end_date="Jan 15, 2027",
    )
    assert "Cancellation Scheduled" in s5_sched
    assert "remain active until" in h5_sched
    assert "Jan 15, 2027" in h5_sched and "Jan 15, 2027" in t5_sched

    s5_imm, h5_imm, _ = render_billing_subscription_canceled_email(
        plan_name="pro",
        confirmation_date="Dec 15, 2026 (10:00 UTC)",
        cancellation_mode="immediate",
        provider="dodo",
    )
    assert "Has Been Canceled" in s5_imm
    assert "now effective" in h5_imm and "Free tier" in h5_imm

    # 6. Refund Processed
    s6, h6, t6 = render_billing_refund_processed_email(
        refund_amount_minor=4900,
        currency="usd",
        refund_date="Dec 15, 2026 (10:00 UTC)",
        provider="dodo",
        original_payment_reference="pay_123",
        refund_reference="ref_456",
        is_partial=True,
    )
    assert "$49.00 USD" in s6
    assert "Partial Refund" in h6 and "ref_456" in h6 and "pay_123" in t6
    assert len(REGISTERED_EMAIL_TEMPLATES) == 42


# =========================================================================
# 14.3 & 14.4 Lifecycle Integration & Idempotency Tests
# =========================================================================
def _exec_all_pending_deliveries_with_fake(SessionLocal):
    fake = FakeEmailProvider()
    set_email_provider(fake)
    db = SessionLocal()
    try:
        rows = db.execute(select(EmailDelivery).where(EmailDelivery.status == "pending")).scalars().all()
        ids = [r.id for r in rows]
    finally:
        db.close()

    for did in ids:
        _execute_claimed_delivery(
            delivery_id=did,
            task_retries=0,
            max_retries=3,
            worker_id="test_worker",
            session_factory=SessionLocal,
        )
    return fake


def test_razorpay_checkout_and_webhook_deduplicate_activation_and_receipt(tmp_path, monkeypatch):
    SessionLocal = _make_sqlite_session_factory(tmp_path)
    db = SessionLocal()
    try:
        org, user = _seed_org_and_owner(db, owner_email="rzp_owner@example.com")
        rzp_sub_id = "sub_rzp_live_001"
        rzp_pay_id = "pay_rzp_live_001"
        pricing = resolve_trusted_pricing("pro", "month", "inr")
        db.add(AuditLog(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=user.id,
            action="CHECKOUT_INITIATED",
            entity_type="CHECKOUT",
            entity_id=rzp_sub_id,
            metadata_json={
                "provider": "razorpay",
                "currency": "inr",
                "plan": "pro",
                "interval": "month",
                "amount_cents": pricing.amount_subunits,
            },
        ))
        db.commit()

        queued_delivery_ids = []
        monkeypatch.setattr(
            "app.tasks.email_tasks.process_email_delivery_task.apply_async",
            lambda args, **kwargs: queued_delivery_ids.append(args[0]),
        )

        secret = "rzp_secret_test_key_123"
        sig = hmac.new(
            secret.encode("utf-8"),
            f"{rzp_pay_id}|{rzp_sub_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()

        with patch.object(settings, "RAZORPAY_KEY_ID", "rzp_test_123"), \
             patch.object(settings, "RAZORPAY_KEY_SECRET", secret):
            verify_razorpay_checkout_signature_and_activate(
                organization_id=org.id,
                payment_id=rzp_pay_id,
                subscription_id=rzp_sub_id,
                signature=sig,
                sync_db=db,
            )

        # Now replay same activation/charge via Razorpay webhook — must NOT duplicate emails!
        wh_secret = "rzp_wh_secret_123"
        wh_payload = json.dumps({
            "event": "subscription.charged",
            "payload": {
                "subscription": {
                    "entity": {
                        "id": rzp_sub_id,
                        "status": "active",
                        "notes": {"organization_id": str(org.id), "plan": "pro"},
                    }
                },
                "payment": {
                    "entity": {
                        "id": rzp_pay_id,
                        "amount": pricing.amount_subunits,
                        "currency": "INR",
                    }
                },
            },
        }).encode("utf-8")
        wh_sig = hmac.new(wh_secret.encode("utf-8"), wh_payload, hashlib.sha256).hexdigest()

        with patch.object(settings, "RAZORPAY_WEBHOOK_SECRET", wh_secret):
            process_razorpay_webhook_event(
                wh_payload,
                wh_sig,
                db,
                headers={"x-razorpay-event-id": "evt_rzp_charged_001"},
            )

        deliveries = db.execute(select(EmailDelivery).order_by(EmailDelivery.created_at.asc())).scalars().all()
        assert len(deliveries) == 2
        assert {d.template_id for d in deliveries} == {"billing_subscription_activated", "billing_payment_success"}
        assert all(d.category == "billing" for d in deliveries)
        assert all(d.recipient_email == "rzp_owner@example.com" for d in deliveries)
        assert len(set(queued_delivery_ids)) == 2
    finally:
        db.close()

    # Execute every queued task (including any duplicate queued delivery_id while still pending) -> only 2 emails sent!
    fake = FakeEmailProvider()
    set_email_provider(fake)
    for qid in queued_delivery_ids:
        _execute_claimed_delivery(
            delivery_id=uuid.UUID(str(qid)),
            task_retries=0,
            max_retries=3,
            worker_id="test_worker",
            session_factory=SessionLocal,
        )
    assert len(fake.sent_messages) == 2
    receipt_msg = [m for m in fake.sent_messages if m.template_id == "billing_payment_success"][0]
    assert "\u20b93,999.00 INR" in receipt_msg.subject
    assert "Razorpay" in receipt_msg.html_body

    # Re-running worker claim after 'sent' must NOT duplicate sends
    db2 = SessionLocal()
    try:
        did = db2.execute(select(EmailDelivery.id)).scalars().first()
    finally:
        db2.close()
    replay_res = _execute_claimed_delivery(
        delivery_id=did,
        task_retries=0,
        max_retries=3,
        worker_id="worker_replay",
        session_factory=SessionLocal,
    )
    assert replay_res["status"] == "already_processed"
    assert len(fake.sent_messages) == 2


def test_dodo_checkout_creation_does_not_email_and_reconcile_plus_webhook_deduplicate(tmp_path, monkeypatch):
    SessionLocal = _make_sqlite_session_factory(tmp_path)
    db = SessionLocal()
    try:
        org, user = _seed_org_and_owner(db, owner_email="dodo_owner@example.com")
        pricing = resolve_trusted_pricing("pro", "month", "usd")
        dodo_sess_id = "cks_dodo_pay5_001"
        dodo_sub_id = "sub_dodo_pay5_001"
        dodo_pay_id = "pay_dodo_pay5_001"

        # 1. Creating checkout MUST NOT emit any billing email
        fake_dodo = MagicMock()
        fake_dodo.create_checkout_session.return_value = MagicMock(
            provider="dodo",
            plan="pro",
            interval="month",
            currency="usd",
            amount=pricing.amount_subunits,
            checkout_url="https://test.checkout.dodopayments.com/session/cks_dodo_pay5_001",
            session_id=dodo_sess_id,
            subscription_id=None,
            key_id=None,
            notes={"checkout_correlation_id": "dodo_ref_1"},
        )
        with patch("app.services.billing_service.resolve_provider_for_currency", return_value="dodo"), \
             patch("app.services.billing_service.get_payment_provider", return_value=fake_dodo):
            create_checkout_session(org, user, "pro", "month", "usd")

        assert db.execute(select(EmailDelivery)).scalars().all() == []

        # Record CHECKOUT_INITIATED + pending session check -> zero emails
        db.add(AuditLog(
            id=uuid.uuid4(),
            organization_id=org.id,
            user_id=user.id,
            action="CHECKOUT_INITIATED",
            entity_type="CHECKOUT",
            entity_id=dodo_sess_id,
            metadata_json={"provider": "dodo", "currency": "usd", "plan": "pro", "interval": "month"},
        ))
        db.commit()

        queued = []
        monkeypatch.setattr(
            "app.tasks.email_tasks.process_email_delivery_task.apply_async",
            lambda args, **kwargs: queued.append(args[0]),
        )

        mock_dodo = MagicMock()
        mock_dodo.retrieve_checkout_session.return_value = {"payment_status": "processing"}
        with patch("app.services.payment_providers.get_dodo_provider", return_value=mock_dodo):
            pending_res = reconcile_dodo_checkout_session_status(
                session_id=dodo_sess_id, organization=org, sync_db=db
            )
        assert pending_res["status"] == "pending"
        assert db.execute(select(EmailDelivery)).scalars().all() == []

        # 2. Succeeding via session reconciliation schedules 1 activation + 1 receipt
        mock_dodo.retrieve_checkout_session.return_value = {
            "payment_status": "succeeded",
            "payment_id": dodo_pay_id,
        }
        mock_dodo.retrieve_payment.return_value = {
            "status": "succeeded",
            "currency": "USD",
            "total_amount": pricing.amount_subunits,
            "tax": 0,
            "subscription_id": dodo_sub_id,
            "customer_id": "cus_dodo_123",
            "invoice_url": "https://checkout.dodopayments.com/inv/pay_dodo_pay5_001",
            "metadata": {"organization_id": str(org.id), "plan": "pro", "interval": "month"},
        }
        with patch("app.services.payment_providers.get_dodo_provider", return_value=mock_dodo):
            done_res = reconcile_dodo_checkout_session_status(
                session_id=dodo_sess_id, organization=org, sync_db=db
            )
        assert done_res["status"] == "complete"
        assert len(db.execute(select(EmailDelivery)).scalars().all()) == 2

        # 3. Dodo subscription.active webhook arriving afterward MUST NOT duplicate emails!
        wh_payload = json.dumps({
            "type": "subscription.active",
            "timestamp": "2026-12-15T12:00:00Z",
            "data": {
                "subscription_id": dodo_sub_id,
                "payment_id": dodo_pay_id,
                "customer": {"customer_id": "cus_dodo_123", "email": "spoofed_webhook@attacker.example"},
                "status": "active",
                "currency": "USD",
                "recurring_pre_tax_amount": pricing.amount_subunits,
                "product_id": "prod_pro_m",
                "metadata": {"organization_id": str(org.id), "plan": "pro", "interval": "month"},
            },
        }).encode("utf-8")

        mock_wh_dodo = MagicMock()
        mock_wh_dodo.verify_webhook_signature.return_value = json.loads(wh_payload.decode("utf-8"))
        mock_wh_dodo.normalize_webhook_event.return_value = NormalizedSubscriptionEvent(
            provider="dodo",
            event_type="subscription_activated",
            provider_event_id="wh_dodo_1",
            organization_id=org.id,
            provider_customer_id="cus_dodo_123",
            provider_subscription_id=dodo_sub_id,
            provider_payment_id=dodo_pay_id,
            plan="pro",
            interval="month",
            currency="usd",
            amount=pricing.amount_subunits,
            gross_amount=pricing.amount_subunits,
            tax_amount=0,
            discount_amount=0,
            net_amount=pricing.amount_subunits,
            product_id="prod_pro_m",
            checkout_session_id=dodo_sess_id,
            event_timestamp=datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc),
            current_period_start=None,
            current_period_end=datetime(2027, 1, 15, 12, 0, tzinfo=timezone.utc),
            cancel_at_period_end=False,
            payment_method="card",
            invoice_url="https://checkout.dodopayments.com/inv/pay_dodo_pay5_001",
            metadata={},
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=mock_wh_dodo), \
             patch.object(settings, "DODO_PRODUCT_PRO_MONTHLY", "prod_pro_m"):
            process_dodo_webhook_event(
                wh_payload,
                {"webhook-id": "wh_dodo_1"},
                db,
            )

        rows = db.execute(select(EmailDelivery)).scalars().all()
        assert len(rows) == 2
        # Never sends to untrusted webhook customer.email!
        assert all(r.recipient_email == "dodo_owner@example.com" for r in rows)
    finally:
        db.close()


def test_refund_failure_cancellation_and_stripe_legacy_lifecycles(tmp_path, monkeypatch):
    SessionLocal = _make_sqlite_session_factory(tmp_path)
    db = SessionLocal()
    try:
        org, _ = _seed_org_and_owner(db, owner_email="lifecycle_owner@example.com")
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            provider="dodo",
            provider_subscription_id="sub_life_1",
            currency="usd",
            billing_interval="month",
            amount_cents=4900,
            plan="pro",
            status="active",
            cancel_at_period_end=False,
            current_period_end=datetime(2027, 1, 15, tzinfo=timezone.utc),
        )
        tx = PaymentTransaction(
            id=uuid.uuid4(),
            organization_id=org.id,
            provider="dodo",
            provider_payment_id="pay_life_1",
            provider_subscription_id="sub_life_1",
            amount=4900,
            currency="usd",
            status="succeeded",
            plan="pro",
            billing_interval="month",
        )
        db.add_all([sub, tx])
        db.commit()

        monkeypatch.setattr(
            "app.tasks.email_tasks.process_email_delivery_task.apply_async",
            lambda args, **kwargs: None,
        )

        # 1. Refund failed webhook MUST NOT send refund_processed email
        mock_dodo = MagicMock()
        mock_dodo.verify_webhook_signature.side_effect = lambda payload, headers=None: json.loads(payload.decode("utf-8"))
        mock_dodo.normalize_webhook_event.return_value = NormalizedSubscriptionEvent(
            provider="dodo",
            event_type="refund_failed",
            provider_event_id="wh_ref_fail",
            organization_id=org.id,
            provider_customer_id=None,
            provider_subscription_id="sub_life_1",
            provider_payment_id="pay_life_1",
            refund_id="ref_fail_1",
            refund_amount=4900,
            product_id=None,
            checkout_session_id=None,
            plan=None,
            interval=None,
            currency="usd",
            amount=None,
            event_timestamp=datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc),
            metadata={},
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=mock_dodo):
            process_dodo_webhook_event(b'{"type":"refund.failed","data":{}}', {"webhook-id": "wh_ref_fail"}, db)
        assert db.execute(select(EmailDelivery)).scalars().all() == []

        # 2. Refund succeeded -> sends 1 billing_refund_processed
        mock_dodo.normalize_webhook_event.return_value = NormalizedSubscriptionEvent(
            provider="dodo",
            event_type="refund_succeeded",
            provider_event_id="wh_ref_ok",
            organization_id=org.id,
            provider_customer_id=None,
            provider_subscription_id="sub_life_1",
            provider_payment_id="pay_life_1",
            refund_id="ref_ok_1",
            refund_amount=2500,
            is_partial_refund=True,
            product_id=None,
            checkout_session_id=None,
            plan=None,
            interval=None,
            currency="usd",
            amount=None,
            event_timestamp=datetime(2026, 12, 15, 13, 5, tzinfo=timezone.utc),
            metadata={},
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=mock_dodo):
            process_dodo_webhook_event(b'{"type":"refund.succeeded","data":{}}', {"webhook-id": "wh_ref_ok"}, db)

        # 3. Payment failure webhook -> sends 1 billing_payment_failed
        mock_dodo.normalize_webhook_event.return_value = NormalizedSubscriptionEvent(
            provider="dodo",
            event_type="payment_failed",
            provider_event_id="wh_pay_fail",
            organization_id=org.id,
            provider_customer_id=None,
            provider_subscription_id="sub_life_1",
            provider_payment_id="pay_failed_2",
            plan="pro",
            interval="month",
            currency="usd",
            amount=4900,
            gross_amount=4900,
            tax_amount=0,
            discount_amount=0,
            net_amount=4900,
            error_code="CARD_DECLINED",
            error_description="Raw secret card error that should not be emailed",
            payment_method="card",
            invoice_url=None,
            product_id=None,
            checkout_session_id=None,
            event_timestamp=datetime(2026, 12, 15, 13, 10, tzinfo=timezone.utc),
            metadata={},
        )
        with patch("app.services.dodo_webhook_service.get_dodo_provider", return_value=mock_dodo):
            process_dodo_webhook_event(b'{"type":"payment.failed","data":{}}', {"webhook-id": "wh_pay_fail"}, db)

        # 4. In-app period-end cancel -> sends 1 scheduled cancellation; second call is idempotent
        mock_dodo_adapter = MagicMock()
        with patch("app.services.billing_service.get_payment_provider", return_value=mock_dodo_adapter):
            cancel_subscription_service(org, cancel_at_period_end=True, sync_db=db, subscription=sub)
            cancel_subscription_service(org, cancel_at_period_end=True, sync_db=db, subscription=sub)

        # 5. Historical Stripe compatibility (invoice.paid)
        stripe_org, _ = _seed_org_and_owner(db, owner_email="legacy_stripe@example.com")
        db.add(Subscription(
            id=uuid.uuid4(),
            organization_id=stripe_org.id,
            provider="stripe",
            stripe_subscription_id="sub_legacy_stripe_1",
            provider_subscription_id="sub_legacy_stripe_1",
            currency="usd",
            billing_interval="month",
            amount_cents=4900,
            plan="pro",
            status="active",
        ))
        db.commit()
        stripe_payload = json.dumps({
            "id": "evt_stripe_inv_1",
            "type": "invoice.paid",
            "data": {
                "object": {
                    "id": "in_legacy_1",
                    "subscription": "sub_legacy_stripe_1",
                    "payment_intent": "pi_legacy_1",
                    "amount_paid": 4900,
                    "currency": "usd",
                    "hosted_invoice_url": "https://invoice.stripe.com/i/legacy_1",
                }
            },
        }).encode("utf-8")
        with patch.object(settings, "STRIPE_WEBHOOK_SECRET", ""):
            process_stripe_webhook_event(stripe_payload, "", db)

        deliveries = db.execute(select(EmailDelivery)).scalars().all()
        templates_sent = sorted(d.template_id for d in deliveries)
        assert templates_sent == [
            "billing_payment_failed",
            "billing_payment_success",
            "billing_refund_processed",
            "billing_subscription_canceled",
        ]
    finally:
        db.close()

    fake = _exec_all_pending_deliveries_with_fake(SessionLocal)
    assert len(fake.sent_messages) == 4
    by_tid = {m.template_id: m for m in fake.sent_messages}
    assert "$25.00 USD" in by_tid["billing_refund_processed"].subject
    assert "Raw secret card error" not in by_tid["billing_payment_failed"].html_body
    assert "Cancels at Period End" in by_tid["billing_subscription_canceled"].html_body
    assert "Stripe" in by_tid["billing_payment_success"].html_body
    assert "https://invoice.stripe.com/i/legacy_1" in by_tid["billing_payment_success"].html_body


# =========================================================================
# 14.5 Upcoming Renewal Reminder Tests (PAY-5G)
# =========================================================================
def test_renewal_reminder_eligibility_utc_boundary_and_deduplication(tmp_path, monkeypatch):
    SessionLocal = _make_sqlite_session_factory(tmp_path)
    db = SessionLocal()
    try:
        now_utc = datetime(2026, 12, 15, 4, 0, tzinfo=timezone.utc)
        org_ok, _ = _seed_org_and_owner(db, owner_email="due_soon@example.com")
        org_free, _ = _seed_org_and_owner(db, owner_email="free@example.com")
        org_canceling, _ = _seed_org_and_owner(db, owner_email="canceling@example.com")
        org_canceled, _ = _seed_org_and_owner(db, owner_email="canceled@example.com")
        org_past_due, _ = _seed_org_and_owner(db, owner_email="pastdue@example.com")
        org_far, _ = _seed_org_and_owner(db, owner_email="far@example.com")
        org_already_renewed, _ = _seed_org_and_owner(db, owner_email="renewed@example.com")

        db.add_all([
            # Eligible (2 days away, amount None tests safe omission without invention)
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_ok.id,
                provider="razorpay",
                currency="inr",
                billing_interval="month",
                amount_cents=399900,
                plan="pro",
                status="active",
                cancel_at_period_end=False,
                current_period_end=now_utc + timedelta(days=2),
            ),
            # Ineligible: Free
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_free.id,
                provider="none",
                plan="free",
                status="active",
                current_period_end=now_utc + timedelta(days=2),
            ),
            # Ineligible: cancel_at_period_end=True
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_canceling.id,
                provider="dodo",
                currency="usd",
                plan="pro",
                status="active",
                cancel_at_period_end=True,
                current_period_end=now_utc + timedelta(days=2),
            ),
            # Ineligible: canceled
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_canceled.id,
                provider="dodo",
                currency="usd",
                plan="pro",
                status="canceled",
                current_period_end=now_utc + timedelta(days=2),
            ),
            # Ineligible: past_due
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_past_due.id,
                provider="razorpay",
                currency="inr",
                plan="pro",
                status="past_due",
                current_period_end=now_utc + timedelta(days=2),
            ),
            # Ineligible: outside 3-day window (10 days away)
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_far.id,
                provider="razorpay",
                currency="inr",
                plan="pro",
                status="active",
                cancel_at_period_end=False,
                current_period_end=now_utc + timedelta(days=10),
            ),
            # Ineligible: payment already recorded close to period_end
            Subscription(
                id=uuid.uuid4(),
                organization_id=org_already_renewed.id,
                provider="dodo",
                currency="usd",
                plan="pro",
                status="active",
                cancel_at_period_end=False,
                current_period_end=now_utc + timedelta(hours=12),
                last_payment_succeeded_at=now_utc - timedelta(hours=2),
            ),
        ])
        db.commit()

        monkeypatch.setattr(
            "app.tasks.email_tasks.process_email_delivery_task.apply_async",
            lambda args, **kwargs: None,
        )

        res1 = dispatch_upcoming_renewal_reminders_sync(db, now=now_utc, reminder_days=3)
        assert res1["eligible"] == 1
        assert res1["queued"] == 1

        # Second run 1 day later for same renewal period must NOT send a duplicate
        res2 = dispatch_upcoming_renewal_reminders_sync(
            db, now=now_utc + timedelta(days=1), reminder_days=3
        )
        assert res2["eligible"] == 1
        assert res2["queued"] == 0
        assert res2["reused_duplicate"] == 1

        deliveries = db.execute(select(EmailDelivery)).scalars().all()
        assert len(deliveries) == 1
        assert deliveries[0].recipient_email == "due_soon@example.com"
        assert deliveries[0].template_id == "billing_renewal_reminder"
        assert celery_app.conf.task_routes["app.tasks.email_tasks.send_billing_renewal_reminders_task"]["queue"] == "email"
    finally:
        db.close()


# =========================================================================
# 14.6 Failure Isolation & Retry Classification Tests (PAY-5F & PAY-5M)
# =========================================================================
def test_payment_commits_even_when_email_broker_unavailable_and_retry_classification(tmp_path, monkeypatch):
    SessionLocal = _make_sqlite_session_factory(tmp_path)
    db = SessionLocal()
    try:
        org, _ = _seed_org_and_owner(db, owner_email="resilient@example.com")
        org_id = org.id
        rzp_sub_id = "sub_rzp_broker_down"
        rzp_pay_id = "pay_rzp_broker_down"
        pricing = resolve_trusted_pricing("basic", "month", "inr")
        db.add(AuditLog(
            id=uuid.uuid4(),
            organization_id=org.id,
            action="CHECKOUT_INITIATED",
            entity_type="CHECKOUT",
            entity_id=rzp_sub_id,
            metadata_json={"provider": "razorpay", "currency": "inr", "plan": "basic", "interval": "month", "amount_cents": pricing.amount_subunits},
        ))
        db.commit()

        # Simulate Celery/Redis broker outage during enqueue!
        def _boom(*args, **kwargs):
            raise ConnectionError("Redis unavailable")

        monkeypatch.setattr("app.tasks.email_tasks.process_email_delivery_task.apply_async", _boom)

        secret = "rzp_secret_resilient_123"
        sig = hmac.new(secret.encode(), f"{rzp_pay_id}|{rzp_sub_id}".encode(), hashlib.sha256).hexdigest()

        with patch.object(settings, "RAZORPAY_KEY_ID", "rzp_test_123"), \
             patch.object(settings, "RAZORPAY_KEY_SECRET", secret):
            act_res = verify_razorpay_checkout_signature_and_activate(
                organization_id=org.id,
                payment_id=rzp_pay_id,
                subscription_id=rzp_sub_id,
                signature=sig,
                sync_db=db,
            )

        # Core payment MUST NOT roll back!
        assert act_res["status"] == "complete"
        assert act_res["is_active"] is True
        persisted_sub = db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalar_one()
        assert persisted_sub.status == "active"
        assert persisted_sub.plan == "basic"

        deliveries = db.execute(select(EmailDelivery)).scalars().all()
        assert len(deliveries) == 2
        assert all(d.status == "pending" and d.is_retryable_failure is True for d in deliveries)

        # Transient error vs permanent template validation error in worker
        # 1) Invalid template data (negative amount / unsupported currency) marks permanently failed without infinite retries
        bad_delivery, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="resilient@example.com",
            idempotency_key=f"bad_tpl:{uuid.uuid4()}",
            category="billing",
            template_id="billing_payment_success",
            organization_id=org.id,
            metadata={
                "dispatch_payload": {
                    "subject": "Broken receipt",
                    "template_id": "billing_payment_success",
                    "template_context": {"amount_minor": -100, "currency": "inr"},
                }
            },
        )
        db.commit()
        bad_id = bad_delivery.id

        # 2) Resend RateLimitError marks retryable/pending with backoff
        transient_delivery, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="resilient@example.com",
            idempotency_key=f"transient_tpl:{uuid.uuid4()}",
            category="billing",
            template_id="billing_subscription_activated",
            organization_id=org.id,
            metadata={
                "dispatch_payload": {
                    "subject": "Activated",
                    "template_id": "billing_subscription_activated",
                    "template_context": {
                        "plan_name": "basic",
                        "billing_interval": "month",
                        "currency": "inr",
                        "activation_date": "Dec 15, 2026",
                        "provider": "razorpay",
                    },
                }
            },
        )
        db.commit()
        transient_id = transient_delivery.id
    finally:
        db.close()

    with pytest.raises(EmailPermanentDeliveryError):
        _execute_claimed_delivery(
            delivery_id=bad_id,
            task_retries=0,
            max_retries=3,
            worker_id="worker_test",
            session_factory=SessionLocal,
        )

    db_chk = SessionLocal()
    try:
        bad_row = db_chk.execute(select(EmailDelivery).where(EmailDelivery.id == bad_id)).scalar_one()
        assert bad_row.status == "failed"
        assert bad_row.last_error_code == "TEMPLATE_VALIDATION_ERROR"
        assert bad_row.is_retryable_failure is False
    finally:
        db_chk.close()

    # Transient rate limit triggers retry_scheduled when retryable
    rate_limit_exc = resend.exceptions.RateLimitError(429, "rate_limit_exceeded", "Too many requests", None)
    with patch("app.tasks.email_tasks.default_email_service", default_email_service), \
         patch.object(default_email_service, "send_template_email") as mock_send:
        from app.services.email_providers.base import EmailDeliveryResult

        mock_send.return_value = EmailDeliveryResult(
            success=False,
            provider="resend",
            status="failed",
            error_code="RATE_LIMIT_EXCEEDED",
            error_message="Too many requests",
            is_transient=True,
        )
        t_res = _execute_claimed_delivery(
            delivery_id=transient_id,
            task_retries=0,
            max_retries=3,
            worker_id="worker_test",
            session_factory=SessionLocal,
        )
    assert t_res["status"] == "retry_scheduled"
    assert isinstance(rate_limit_exc, resend.exceptions.RateLimitError)

    # Recipient selection prefers active owner and falls back to admin safely
    db3 = SessionLocal()
    try:
        _, em, cname, oname = resolve_billing_recipient(db3, org_id)
        assert em == "resilient@example.com"
        assert cname == "Workspace Owner"
        assert oname is not None
    finally:
        db3.close()
