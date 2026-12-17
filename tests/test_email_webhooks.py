"""
SiteSecura EMAIL-4 — Resend Webhook Verification, Delivery Sync & Suppression Lifecycle Tests.

Covers:
1. Svix HMAC-SHA256 verification via installed `resend==2.50.0` (`resend.Webhooks.verify`)
   against exact raw HTTP request bytes, timestamp tolerance, secret fail-closed validation,
   and header/body tampering protections.
2. FastAPI endpoint (`POST /api/v1/emails/webhooks/resend`): selective Firebase auth exemption,
   bounded request body (413), content-type enforcement (415), idempotent duplicate handling (200),
   DB outage handling (503), broker outage durable acknowledgement, and zero secret/PII leakage.
3. Webhook processing service & repository atomic lease fencing:
   `email.sent`, `email.delivered`, `email.delivery_delayed`, `email.bounced`, `email.complained`,
   `email.failed`, `email.suppressed`, non-delivery `email.opened`/`email.clicked`, unknown events,
   unmatched deliveries, and monotonic out-of-order state transition guards.
4. Automated suppression lifecycle (`complaint`, `hard_bounce`, temporary 24h `soft_bounce`,
   unclassified bounce safety, category independence, EMAIL-3 dispatch & worker re-check blocking).
5. Celery `email` queue routing, bounded transient retries, Beat webhook recovery sweep,
   stale-claim fencing, and privacy-safe `GET /api/v1/admin/email/health` webhook metrics.
"""
import base64
import json
import os
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from unittest.mock import MagicMock, patch

import pytest
import resend
from celery.exceptions import Retry
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.api.v1 import admin as admin_router_mod
from app.api.v1 import auth as auth_router_mod
from app.api.v1 import emails as emails_router_mod
from app.core.authorization import require_admin
from app.core.config import Settings, settings
from app.db.base import Base
import app.models  # noqa: F401
from app.models.email import EmailDelivery, EmailSuppression, EmailWebhookEvent
from app.models.user import Organization, User
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    EmailSuppressionRepository,
    EmailWebhookEventRepository,
)
from app.services.email_dispatch_service import (
    EmailDispatchService,
    get_email_observability_snapshot,
)
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.email_webhook_service import (
    WebhookConfigurationError,
    WebhookSignatureError,
    WebhookTransientProcessingError,
    process_email_webhook_event,
    run_email_webhook_recovery_batch,
    verify_resend_webhook_signature,
)
from app.tasks.celery_app import celery_app
from app.tasks.email_tasks import (
    _execute_claimed_delivery,
    process_email_webhook_event_task,
)


TEST_EMAIL_HASH_SECRET = "email4-test-hmac-secret-32bytes-minimum-safe"
RAW_SECRET_BYTES = b"resend_webhook_test_key_32bytes!"
TEST_WEBHOOK_SECRET = "whsec_" + base64.b64encode(RAW_SECRET_BYTES).decode("utf-8")


def _sign_webhook_payload(
    raw_bytes: bytes,
    *,
    svix_id: Optional[str] = None,
    svix_timestamp: Optional[str] = None,
    secret_b64_or_full: str = TEST_WEBHOOK_SECRET,
) -> dict[str, str]:
    msg_id = svix_id or f"msg_{uuid.uuid4().hex}"
    ts = svix_timestamp or str(int(time.time()))
    raw_sec = secret_b64_or_full[6:] if secret_b64_or_full.startswith("whsec_") else secret_b64_or_full
    decoded_secret = base64.b64decode(raw_sec)
    signed_content = f"{msg_id}.{ts}.{raw_bytes.decode('utf-8')}".encode("utf-8")
    sig = resend.Webhooks._generate_signature(decoded_secret, signed_content)
    return {
        "svix-id": msg_id,
        "svix-timestamp": ts,
        "svix-signature": f"v1,{sig}",
        "content-type": "application/json",
    }


@pytest.fixture(autouse=True)
def _isolated_email4_env(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_HASH_SECRET", TEST_EMAIL_HASH_SECRET)
    monkeypatch.setattr(settings, "RESEND_WEBHOOK_SECRET", TEST_WEBHOOK_SECRET)
    monkeypatch.setattr(settings, "EMAIL_WEBHOOK_MAX_BODY_BYTES", 262_144)
    monkeypatch.setattr(settings, "EMAIL_WEBHOOK_MAX_RETRIES", 4)
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)


@pytest.fixture()
def sync_session_factory(tmp_path):
    db_file = tmp_path / "email4_webhooks.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _conn_record):
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    @event.listens_for(engine, "begin")
    def _emit_sqlite_begin(conn):
        conn.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    try:
        yield SessionLocal
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


def _seed_sent_delivery(
    db,
    *,
    email: str = "recipient@example.com",
    provider_message_id: Optional[str] = None,
) -> tuple[Organization, User, EmailDelivery]:
    org = Organization(name=f"Org-{uuid.uuid4().hex[:6]}", type="personal")
    db.add(org)
    db.flush()

    user = User(
        firebase_uid=f"uid-{uuid.uuid4().hex[:10]}",
        email=email,
        name="Target User",
        organization_id=org.id,
        is_active=True,
        notification_preferences={"email_alerts": True, "ssl_expiry": True, "weekly_digest": True},
    )
    db.add(user)
    db.flush()

    msg_id = provider_message_id or f"re_msg_{uuid.uuid4().hex[:12]}"
    delivery, _ = EmailDeliveryRepository.create_pending_delivery(
        db,
        recipient_email=email,
        idempotency_key=f"org:{org.id}:evt:{uuid.uuid4().hex}",
        category="monitoring",
        template_id="score_drop",
        organization_id=org.id,
        user_id=user.id,
        metadata={
            "dispatch_payload": {
                "subject": "Security Alert",
                "template_id": "score_drop",
                "template_context": {"domain": "example.com", "old_score": 90, "new_score": 70},
            }
        },
    )
    EmailDeliveryRepository.update_status(db, delivery.id, "processing")
    EmailDeliveryRepository.record_provider_acceptance(db, delivery.id, provider_message_id=msg_id)
    db.commit()
    db.refresh(delivery)
    return org, user, delivery


def _build_webhook_test_app() -> FastAPI:
    test_app = FastAPI()
    test_app.include_router(emails_router_mod.router, prefix="/api/v1")
    test_app.include_router(auth_router_mod.router, prefix="/api/v1")
    test_app.include_router(admin_router_mod.router, prefix="/api/v1")
    return test_app


# =========================================================================
# 1. Signature & Raw-Body Verification Tests
# =========================================================================


def test_signature_verification_and_raw_byte_fidelity():
    payload = {
        "type": "email.delivered",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data": {"email_id": "re_msg_1", "to": ["user@example.com"], "subject": "Hi"},
    }
    raw_compact = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    headers = _sign_webhook_payload(raw_compact)

    svix_id, verified = verify_resend_webhook_signature(raw_body=raw_compact, headers=headers)
    assert svix_id == headers["svix-id"]
    assert verified["type"] == "email.delivered"

    # Signing different serialization (pretty JSON) MUST NOT verify compact bytes
    raw_pretty = json.dumps(payload, indent=2).encode("utf-8")
    with pytest.raises(WebhookSignatureError):
        verify_resend_webhook_signature(raw_body=raw_pretty, headers=headers)

    # Single byte tamper rejected
    tampered = raw_compact.replace(b"re_msg_1", b"re_msg_2")
    with pytest.raises(WebhookSignatureError):
        verify_resend_webhook_signature(raw_body=tampered, headers=headers)

    # Missing each Svix header rejected
    for missing_hdr in ("svix-id", "svix-timestamp", "svix-signature"):
        bad_headers = dict(headers)
        del bad_headers[missing_hdr]
        with pytest.raises(WebhookSignatureError):
            verify_resend_webhook_signature(raw_body=raw_compact, headers=bad_headers)

    # Expired & far-future timestamps rejected
    stale_ts = str(int(time.time()) - 3600)
    stale_hdrs = _sign_webhook_payload(raw_compact, svix_timestamp=stale_ts)
    with pytest.raises(WebhookSignatureError):
        verify_resend_webhook_signature(raw_body=raw_compact, headers=stale_hdrs)

    future_ts = str(int(time.time()) + 3600)
    future_hdrs = _sign_webhook_payload(raw_compact, svix_timestamp=future_ts)
    with pytest.raises(WebhookSignatureError):
        verify_resend_webhook_signature(raw_body=raw_compact, headers=future_hdrs)

    # Invalid/missing/empty webhook secret fails closed
    for bad_sec in (None, "", "placeholder_whsec_bad", "not_whsec_prefix", "whsec_invalid_b64!"):
        bad_cfg = Settings.create_isolated(RESEND_WEBHOOK_SECRET=bad_sec)
        with pytest.raises(WebhookConfigurationError):
            verify_resend_webhook_signature(raw_body=raw_compact, headers=headers, cfg=bad_cfg)

    # Secret must remain masked from repr/str
    isolated_cfg = Settings.create_isolated(RESEND_WEBHOOK_SECRET=TEST_WEBHOOK_SECRET)
    assert TEST_WEBHOOK_SECRET not in repr(isolated_cfg)
    assert TEST_WEBHOOK_SECRET not in str(isolated_cfg)


# =========================================================================
# 2. HTTP Endpoint Tests (Auth Exemption, Bounds, Outages, Idempotency)
# =========================================================================


def test_http_webhook_endpoint_security_idempotency_and_outage_resilience(sync_session_factory, monkeypatch):
    test_app = _build_webhook_test_app()
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "type": "email.delivered",
        "created_at": now_iso,
        "data": {"email_id": "re_msg_endpoint_1", "to": ["alice@example.com"], "subject": "Subj"},
    }
    raw_bytes = json.dumps(payload).encode("utf-8")
    headers = _sign_webhook_payload(raw_bytes)

    with (
        patch("app.api.v1.emails.get_sync_db", side_effect=lambda: sync_session_factory()),
        patch("app.core.rate_limit.get_redis_client", side_effect=ConnectionError("Redis off")),
        TestClient(test_app) as client,
    ):
        # 1. Valid request without Firebase token accepted & persisted BEFORE enqueue
        with patch("app.tasks.email_tasks.process_email_webhook_event_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-wh-1")
            resp = client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=headers)
            assert resp.status_code == 200
            body = resp.json()
            assert body["accepted"] is True
            assert body["duplicate"] is False
            assert body["enqueued"] is True
            mock_apply.assert_called_once()
            assert mock_apply.call_args.kwargs["queue"] == "email"

        # 2. Duplicate replay is idempotent 200 OK & dispatches ZERO tasks
        with patch("app.tasks.email_tasks.process_email_webhook_event_task.apply_async") as mock_dup:
            dup_resp = client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=headers)
            assert dup_resp.status_code == 200
            assert dup_resp.json()["duplicate"] is True
            mock_dup.assert_not_called()

        # 3. Invalid signature rejected (401), even with fake Firebase Bearer token, & inserts zero rows
        bad_hdrs = dict(headers)
        bad_hdrs["svix-signature"] = "v1,ZmFrZV9zaWc="
        bad_hdrs["authorization"] = "Bearer fake-firebase-token"
        with patch("app.tasks.email_tasks.process_email_webhook_event_task.apply_async") as mock_bad:
            unauth = client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=bad_hdrs)
            assert unauth.status_code == 401
            mock_bad.assert_not_called()

        # 4. Content-Type & Oversized Body guards (415 / 413)
        wrong_ct = dict(headers)
        wrong_ct["content-type"] = "text/plain"
        assert client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=wrong_ct).status_code == 415

        monkeypatch.setattr(settings, "EMAIL_WEBHOOK_MAX_BODY_BYTES", 64)
        assert client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=headers).status_code == 413
        monkeypatch.setattr(settings, "EMAIL_WEBHOOK_MAX_BODY_BYTES", 262_144)

        # 5. Malformed verified JSON & schema errors rejected (400)
        bad_json_raw = b"{not_valid_json"
        bad_json_hdrs = _sign_webhook_payload(bad_json_raw)
        assert client.post("/api/v1/emails/webhooks/resend", content=bad_json_raw, headers=bad_json_hdrs).status_code == 400

        bad_schema_raw = json.dumps({"type": "email.bounced", "created_at": now_iso, "data": {"email_id": "x"}}).encode("utf-8")
        assert (
            client.post(
                "/api/v1/emails/webhooks/resend",
                content=bad_schema_raw,
                headers=_sign_webhook_payload(bad_schema_raw),
            ).status_code
            == 400
        )

        # 6. Broker outage during enqueue still durably saves `received` event & acknowledges for recovery
        broker_payload = json.dumps(
            {
                "type": "email.sent",
                "created_at": now_iso,
                "data": {"email_id": "re_msg_broker_down", "to": ["bob@example.com"]},
            }
        ).encode("utf-8")
        with patch(
            "app.tasks.email_tasks.process_email_webhook_event_task.apply_async",
            side_effect=ConnectionError("Broker down"),
        ):
            outage_resp = client.post(
                "/api/v1/emails/webhooks/resend",
                content=broker_payload,
                headers=_sign_webhook_payload(broker_payload),
            )
            assert outage_resp.status_code == 200
            assert outage_resp.json()["status"] == "accepted_pending_recovery"
            assert outage_resp.json()["enqueued"] is False

        # 7. DB failure before durable commit returns retryable 503
        with patch(
            "app.services.email_webhook_service.EmailWebhookEventRepository.insert_event_idempotently",
            side_effect=OperationalError("stmt", {}, Exception("DB down")),
        ):
            db_err_resp = client.post(
                "/api/v1/emails/webhooks/resend",
                content=raw_bytes,
                headers=_sign_webhook_payload(raw_bytes),
            )
            assert db_err_resp.status_code == 503

        # 8. Other protected routes remain protected without Firebase auth
        assert client.get("/api/v1/auth/preferences").status_code == 401
        assert client.get("/api/v1/admin/email/health").status_code == 401

    # Verify PII & secrets were stripped in persisted ledger
    with sync_session_factory() as verify_db:
        rows = verify_db.query(EmailWebhookEvent).all()
        assert len(rows) == 2
        for r in rows:
            serialized = json.dumps(r.payload or {})
            assert "alice@example.com" not in serialized
            assert "bob@example.com" not in serialized
            assert "svix-signature" not in serialized
            assert TEST_WEBHOOK_SECRET not in serialized


# =========================================================================
# 3. Delivery Mapping & Out-of-Order Monotonic Protection Tests
# =========================================================================


def test_delivery_mapping_engagement_ignored_and_unmatched_events(sync_session_factory):
    now = datetime.now(timezone.utc)
    with sync_session_factory() as db:
        _, _, delivery = _seed_sent_delivery(db, email="lifecycle@example.com", provider_message_id="re_lc_1")

        # 1. `email.delivery_delayed` keeps truthful `sent` state & logs bounded delay metadata
        e_delay, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_delay_1",
            event_type="email.delivery_delayed",
            provider_message_id="re_lc_1",
            payload={"type": "email.delivery_delayed", "created_at": now.isoformat(), "data": {"email_id": "re_lc_1"}},
        )
        db.commit()
        res_delay = process_email_webhook_event(db, e_delay.id, now=now)
        assert res_delay["status"] == "processed"
        db.refresh(delivery)
        assert delivery.status == "sent"
        assert len(delivery.metadata_json["delivery_delays"]) == 1

        # 2. `email.opened` & `email.clicked` MUST remain `ignored` and MUST NOT prove delivery
        for idx, eng_type in enumerate(("email.opened", "email.clicked")):
            e_eng, _ = EmailWebhookEventRepository.insert_event_idempotently(
                db,
                provider="resend",
                provider_event_id=f"evt_eng_{idx}",
                event_type=eng_type,
                provider_message_id="re_lc_1",
                payload={"type": eng_type, "created_at": now.isoformat(), "data": {"email_id": "re_lc_1"}},
            )
            db.commit()
            res_eng = process_email_webhook_event(db, e_eng.id, now=now)
            assert res_eng["status"] == "ignored"
            db.refresh(delivery)
            assert delivery.status == "sent"
            assert delivery.delivered_at is None

        # 3. Unknown event type stored as ignored cleanly without retry loop
        e_unk, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_unknown_1",
            event_type="contact.updated",
            payload={"type": "contact.updated", "created_at": now.isoformat(), "data": {}},
        )
        db.commit()
        res_unk = process_email_webhook_event(db, e_unk.id, now=now)
        assert res_unk["status"] == "ignored"

        # 4. Unmatched delivery -> ignored (`UNMATCHED_DELIVERY`), zero invented deliveries/suppressions
        e_unm, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_unmatched_1",
            event_type="email.complained",
            provider_message_id="re_nonexistent_id",
            payload={"type": "email.complained", "created_at": now.isoformat(), "data": {"email_id": "re_nonexistent_id", "to": ["stranger@example.com"]}},
        )
        db.commit()
        res_unm = process_email_webhook_event(db, e_unm.id, now=now)
        assert res_unm["status"] == "unmatched"
        assert res_unm["processing_status"] == "ignored"
        db.refresh(e_unm)
        assert e_unm.last_error_code == "UNMATCHED_DELIVERY"
        assert db.query(EmailSuppression).count() == 0

        # 5. Valid `email.delivered` -> transitions to delivered
        e_deliv, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_deliv_1",
            event_type="email.delivered",
            provider_message_id="re_lc_1",
            payload={"type": "email.delivered", "created_at": now.isoformat(), "data": {"email_id": "re_lc_1"}},
        )
        db.commit()
        process_email_webhook_event(db, e_deliv.id, now=now)
        db.refresh(delivery)
        assert delivery.status == "delivered"
        assert delivery.delivered_at is not None

        # 6. Late `email.sent` MUST NOT downgrade `delivered`
        e_late_sent, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_late_sent_1",
            event_type="email.sent",
            provider_message_id="re_lc_1",
            payload={"type": "email.sent", "created_at": (now - timedelta(minutes=2)).isoformat(), "data": {"email_id": "re_lc_1"}},
        )
        db.commit()
        res_late = process_email_webhook_event(db, e_late_sent.id, now=now)
        assert res_late["transition_applied"] is False
        db.refresh(delivery)
        assert delivery.status == "delivered"

        # 7. Delayed bounce after delivered escalates to `bounced`, then complaint escalates to `complained`,
        #    and late `delivered` CANNOT clear it or create duplicate suppression
        e_late_bounce, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_bounce_after_deliv",
            event_type="email.bounced",
            provider_message_id="re_lc_1",
            payload={
                "type": "email.bounced",
                "created_at": now.isoformat(),
                "data": {"email_id": "re_lc_1", "bounce": {"type": "Permanent", "subType": "General", "message": "Late DSN bounce"}},
            },
        )
        db.commit()
        process_email_webhook_event(db, e_late_bounce.id, now=now)
        db.refresh(delivery)
        assert delivery.status == "bounced"

        e_comp, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_comp_1",
            event_type="email.complained",
            provider_message_id="re_lc_1",
            payload={"type": "email.complained", "created_at": now.isoformat(), "data": {"email_id": "re_lc_1"}},
        )
        db.commit()
        process_email_webhook_event(db, e_comp.id, now=now)
        db.refresh(delivery)
        assert delivery.status == "complained"

        # Repeated complaint/delivered events remain monotonic & idempotent across distinct suppression types
        e_late_deliv, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_late_deliv_1",
            event_type="email.delivered",
            provider_message_id="re_lc_1",
            payload={"type": "email.delivered", "created_at": now.isoformat(), "data": {"email_id": "re_lc_1"}},
        )
        db.commit()
        process_email_webhook_event(db, e_late_deliv.id, now=now)
        db.refresh(delivery)
        assert delivery.status == "complained"
        supps = EmailSuppressionRepository.get_active_suppressions(db, "lifecycle@example.com")
        assert sorted(s.suppression_type for s in supps) == ["complaint", "hard_bounce"]


# =========================================================================
# 4. Automated Suppression Policy & EMAIL-3 Enforcement Tests
# =========================================================================


def test_bounces_complaints_and_email3_suppression_enforcement(sync_session_factory, _isolated_email4_env):
    fake_provider = _isolated_email4_env
    now = datetime.now(timezone.utc)
    with sync_session_factory() as db:
        # Case A: Hard Bounce (`type="Permanent"`) -> permanent suppression + blocks EMAIL-3 dispatch
        org_h, user_h, del_hard = _seed_sent_delivery(db, email="hardbounce@example.com", provider_message_id="re_hb_1")
        e_hb, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_hb_1",
            event_type="email.bounced",
            provider_message_id="re_hb_1",
            payload={
                "type": "email.bounced",
                "created_at": now.isoformat(),
                "data": {
                    "email_id": "re_hb_1",
                    "bounce": {"type": "Permanent", "subType": "General", "message": "550 5.1.1 user unknown"},
                },
            },
        )
        db.commit()
        res_hb = process_email_webhook_event(db, e_hb.id, now=now)
        assert res_hb["suppression_applied"] == "hard_bounce"
        db.refresh(del_hard)
        assert del_hard.status == "bounced"

        # Preference updates cannot bypass hard_bounce; EMAIL-3 dispatch service suppresses automatically
        user_h.notification_preferences = {"email_alerts": True, "ssl_expiry": True, "weekly_digest": True}
        db.commit()
        blocked_out = EmailDispatchService.dispatch_email(
            db,
            recipient_email=user_h.email,
            subject="Alert",
            text_content="Body",
            category="monitoring",
            scope="monitoring",
            event_key="post_bounce_1",
            organization_id=org_h.id,
            user_id=user_h.id,
            commit=True,
        )
        assert blocked_out.status == "suppressed"
        assert blocked_out.enqueued is False

        # Case B: Soft Bounce (`type="Temporary"`, `subType="MailboxFull"`) -> 24h cooldown only, idempotent
        _, _, del_soft = _seed_sent_delivery(db, email="softbounce@example.com", provider_message_id="re_sb_1")
        for idx in (1, 2):
            e_sb, _ = EmailWebhookEventRepository.insert_event_idempotently(
                db,
                provider="resend",
                provider_event_id=f"evt_sb_{idx}",
                event_type="email.bounced",
                provider_message_id="re_sb_1",
                payload={
                    "type": "email.bounced",
                    "created_at": now.isoformat(),
                    "data": {
                        "email_id": "re_sb_1",
                        "bounce": {"type": "Temporary", "subType": "MailboxFull", "message": "Mailbox full"},
                    },
                },
            )
            db.commit()
            res_sb = process_email_webhook_event(db, e_sb.id, now=now)
            assert res_sb["suppression_applied"] == "soft_bounce"

        active_sb = EmailSuppressionRepository.get_active_suppressions(db, "softbounce@example.com", now=now)
        assert len(active_sb) == 1
        assert active_sb[0].suppression_type == "soft_bounce"
        assert active_sb[0].expires_at is not None
        # After 25h cooldown expires cleanly
        assert EmailSuppressionRepository.get_active_suppressions(
            db, "softbounce@example.com", now=now + timedelta(hours=25)
        ) == []

        # Case C: Unknown bounce classification -> bounced delivery, NEVER hard_bounce suppression
        _, _, del_unk = _seed_sent_delivery(db, email="unknownbounce@example.com", provider_message_id="re_ub_1")
        e_ub, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_ub_1",
            event_type="email.bounced",
            provider_message_id="re_ub_1",
            payload={
                "type": "email.bounced",
                "created_at": now.isoformat(),
                "data": {"email_id": "re_ub_1", "bounce": {"type": "", "subType": "Ambiguous", "message": "Deferred"}},
            },
        )
        db.commit()
        res_ub = process_email_webhook_event(db, e_ub.id, now=now)
        assert res_ub["suppression_applied"] is None
        db.refresh(del_unk)
        assert del_unk.status == "bounced"
        assert EmailSuppressionRepository.get_active_suppressions(db, "unknownbounce@example.com") == []

        # Case D: In-flight queued delivery canceled by EMAIL-3 worker after complaint webhook lands
        org_w, user_w, del_orig = _seed_sent_delivery(db, email="inflight@example.com", provider_message_id="re_comp_inf")
        queued_delivery, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email=user_w.email,
            idempotency_key=f"org:{org_w.id}:inflight:1",
            category="monitoring",
            template_id="score_drop",
            organization_id=org_w.id,
            user_id=user_w.id,
            metadata={"dispatch_payload": {"subject": "Alert", "template_id": "score_drop", "template_context": {"domain": "example.com", "old_score": 90, "new_score": 70}}},
        )
        e_inf, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_comp_inflight",
            event_type="email.complained",
            provider_message_id="re_comp_inf",
            payload={"type": "email.complained", "created_at": now.isoformat(), "data": {"email_id": "re_comp_inf"}},
        )
        db.commit()
        process_email_webhook_event(db, e_inf.id, now=now)

        worker_res = _execute_claimed_delivery(
            delivery_id=queued_delivery.id,
            task_retries=0,
            max_retries=3,
            worker_id="email-worker-1",
            session_factory=lambda: sync_session_factory(),
        )
        assert worker_res["status"] == "suppressed"
        assert len(fake_provider.sent_messages) == 0


# =========================================================================
# 5. Recovery, Concurrency Fencing, Celery Routing & Admin Health Metrics
# =========================================================================


def test_webhook_recovery_fencing_retries_and_admin_observability(sync_session_factory):
    now = datetime.now(timezone.utc)
    with sync_session_factory() as db:
        _, _, del_fail = _seed_sent_delivery(db, email="recov@example.com", provider_message_id="re_recov_1")

        # 1. Broker-outage stuck `received` event & expired lease recovery
        e_rec, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_rec_1",
            event_type="email.failed",
            provider_message_id="re_recov_1",
            payload={"type": "email.failed", "created_at": now.isoformat(), "data": {"email_id": "re_recov_1", "failed": {"reason": "daily_quota_exceeded"}}},
        )
        e_rec.updated_at = now - timedelta(minutes=5)

        e_exp, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_exp_1",
            event_type="email.delivered",
            provider_message_id="re_recov_1",
            payload={"type": "email.delivered", "created_at": now.isoformat(), "data": {"email_id": "re_recov_1"}},
        )
        e_exp.processing_status = "processing"
        e_exp.attempt_count = 5
        e_exp.updated_at = now - timedelta(minutes=10)
        db.commit()

        requeued: list[str] = []
        rec_stats = run_email_webhook_recovery_batch(
            db,
            batch_size=20,
            lease_seconds=180,
            received_grace_seconds=15,
            max_attempts=5,
            enqueue_fn=lambda eid: requeued.append(eid),
            now=now,
        )
        assert rec_stats["recovered_enqueued"] == 1
        assert rec_stats["exhausted_marked_failed"] == 1
        assert requeued == [str(e_rec.id)]

        db.refresh(e_exp)
        assert e_exp.processing_status == "failed"
        assert e_exp.last_error_code == "LEASE_RETRY_EXHAUSTED"

        # 2. Concurrent claim & stale claim fence check
        claimed = EmailWebhookEventRepository.claim_event_for_processing(db, e_rec.id, now=now)
        db.commit()
        assert claimed is not None
        # Second concurrent worker attempting to claim before lease expiry fails cleanly
        with sync_session_factory() as db_concurrent:
            assert EmailWebhookEventRepository.claim_event_for_processing(db_concurrent, e_rec.id, now=now) is None
            assert process_email_webhook_event(db_concurrent, e_rec.id, now=now)["status"] == "already_claimed"

        _, valid_attempt = claimed
        assert (
            EmailWebhookEventRepository.update_claimed_event_status(
                db, e_rec.id, valid_attempt - 1, "processed"
            )
            is None
        )
        assert (
            EmailWebhookEventRepository.update_claimed_event_status(
                db, e_rec.id, valid_attempt, "processed", delivery_id=del_fail.id
            )
            is not None
        )
        db.commit()

        # Already completed event returns already_completed safely
        assert process_email_webhook_event(db, e_rec.id, now=now)["status"] == "already_completed"

        # 3. Verify Celery transient retry handling on `process_email_webhook_event_task`
        e_retry, _ = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="evt_task_retry",
            event_type="email.delivered",
            provider_message_id="re_recov_1",
            payload={"type": "email.delivered", "created_at": now.isoformat(), "data": {"email_id": "re_recov_1"}},
        )
        db.commit()

        with (
            patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()),
            patch(
                "app.services.email_webhook_service.process_email_webhook_event",
                side_effect=WebhookTransientProcessingError("Simulated transient DB failure"),
            ),
            patch.object(process_email_webhook_event_task, "retry", side_effect=Retry("retry-wh")) as mock_retry,
        ):
            with pytest.raises(Retry):
                process_email_webhook_event_task.run(str(e_retry.id))
            assert 1 <= mock_retry.call_args.kwargs["countdown"] <= 900

        # 4. Celery routing & Beat schedule verification
        routes = celery_app.conf.task_routes
        assert routes["app.tasks.email_tasks.process_email_webhook_event_task"]["queue"] == "email"
        assert routes["app.tasks.email_tasks.recover_pending_email_webhook_events_task"]["queue"] == "email"
        assert "email-webhook-recovery-reconciler" in celery_app.conf.beat_schedule
        assert celery_app.conf.beat_schedule["email-webhook-recovery-reconciler"]["options"]["queue"] == "email"

        # 5. Admin observability metrics expose webhook telemetry cleanly without PII/secrets
        snap = get_email_observability_snapshot(db)
        assert snap["webhooks"]["secret_configured"] is True
        assert snap["webhooks"]["total_received"] >= 3
        assert snap["webhooks"]["status_counts"]["failed"] >= 1
        assert "recov@example.com" not in json.dumps(snap)
        assert TEST_WEBHOOK_SECRET not in json.dumps(snap)

        test_app = _build_webhook_test_app()
        test_app.dependency_overrides[require_admin] = lambda: MagicMock()
        try:
            with (
                patch("app.db.session.get_sync_db", side_effect=lambda: sync_session_factory()),
                TestClient(test_app) as client,
            ):
                health_resp = client.get("/api/v1/admin/email/health")
                assert health_resp.status_code == 200
                body = health_resp.json()
                assert body["webhooks"]["endpoint"] == "/api/v1/emails/webhooks/resend"
                assert body["webhooks"]["secret_configured"] is True
        finally:
            test_app.dependency_overrides.clear()
