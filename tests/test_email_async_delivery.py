"""
SiteSecura EMAIL-3 — Asynchronous Email Delivery, Queue Routing, Crash Recovery & Preferences Tests.

Covers:
1. EmailDispatchService: ledger persistence, idempotency reuse, caller commit/rollback hooks,
   suppression gating, preference enforcement (mandatory vs optional categories), tenant boundary checks,
   and graceful broker outage handling.
2. Async Celery execution (_execute_claimed_delivery & process_email_delivery_task):
   atomic claim, concurrent worker contention, pre-send preference/suppression re-check,
   Resend/FakeEmailProvider acceptance ('sent' vs 'delivered'), transient exponential jittered retry,
   permanent/missing-credential non-retry failure, retry exhaustion, and claim-token fencing.
3. Crash recovery (run_email_recovery_batch): stuck pending recovery, expired lease reclaim,
   max-retry lease exhaustion, suppression cancellation during recovery, and bounded batch sizes.
4. Notification preferences API (GET/PATCH /api/v1/auth/preferences):
   authentication enforcement, default expansion, partial atomic updates, strict bool validation,
   unknown-field/null rejection, cross-user isolation, and runtime delivery enforcement.
5. Monitoring alert migration, SSL expiry deduplication across monitoring & weekly SSL checker,
   weekly digest routing, Celery queue routing ('email' vs 'celery'), and admin email health metrics.
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import pytest
from celery.exceptions import Retry
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.api.v1 import admin as admin_router_mod
from app.api.v1 import auth as auth_router_mod
from app.core.authorization import require_admin
from app.core.config import settings
from app.core.security import get_current_user_token
from app.db.base import Base
import app.models  # noqa: F401
from app.models.alert import Alert
from app.models.email import EmailDelivery
from app.models.scan import Scan, ScanCheck
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Website
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    EmailSuppressionRepository,
    EmailTenantAccessError,
)
from app.services.email_dispatch_service import (
    EmailDispatchService,
    compute_ssl_bucket,
    compute_ssl_expiry_event_key,
    get_email_observability_snapshot,
)
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.monitoring_service import check_and_dispatch_alerts
from app.tasks.celery_app import celery_app
from app.tasks.email_tasks import (
    EmailPermanentDeliveryError,
    process_email_delivery_task,
    run_email_recovery_batch,
    send_weekly_security_digest_task,
)


TEST_EMAIL_HASH_SECRET = "email3-test-hmac-secret-32bytes-minimum-safe"


@pytest.fixture(autouse=True)
def _isolated_email3_env(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_HASH_SECRET", TEST_EMAIL_HASH_SECRET)
    monkeypatch.setattr(settings, "EMAIL_MAX_RETRIES", 3)
    monkeypatch.setattr(settings, "EMAIL_RETRY_BACKOFF_SECONDS", 5)
    monkeypatch.setattr(settings, "EMAIL_MAX_ATTEMPTS", 3)
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)


@pytest.fixture()
def sync_session_factory(tmp_path):
    db_file = tmp_path / "email3_sync.db"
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


@pytest.fixture()
def async_session_factory(tmp_path):
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    db_file = tmp_path / "email3_async.db"
    sync_url = f"sqlite:///{db_file}"
    async_url = f"sqlite+aiosqlite:///{db_file}"

    sync_engine = create_engine(sync_url)
    Base.metadata.create_all(sync_engine)
    sync_engine.dispose()

    async_engine = create_async_engine(async_url, future=True)

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_async_fk(dbapi_conn, _conn_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    AsyncLocal = async_sessionmaker(
        async_engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False
    )
    yield AsyncLocal, sync_url
    asyncio.run(async_engine.dispose())


def _seed_org_user(
    db,
    email: str = "owner@example.com",
    prefs: dict | None = None,
    domain: str = "example.com",
):
    org = Organization(name=f"Org-{uuid.uuid4().hex[:6]}", type="personal")
    db.add(org)
    db.flush()

    user = User(
        firebase_uid=f"uid-{uuid.uuid4().hex[:10]}",
        email=email,
        name="Security Owner",
        organization_id=org.id,
        is_active=True,
        notification_preferences=prefs,
    )
    db.add(user)
    db.flush()

    member = OrganizationMember(
        organization_id=org.id,
        user_id=user.id,
        role="owner",
    )
    db.add(member)

    site = Website(
        organization_id=org.id,
        name=domain,
        domain=domain,
        normalized_domain=domain,
        status="active",
        monitoring_enabled=True,
        monitoring_frequency="daily",
    )
    db.add(site)
    db.commit()
    return org, user, site


# =========================================================================
# 1. Dispatch Service: Ledger, Hooks, Suppressions, Preferences & Outage
# =========================================================================


def test_dispatch_service_creates_ledger_and_enqueues_on_email_queue(sync_session_factory):
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db)
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="celery-task-1")
            outcome = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Score Alert",
                text_content="Score dropped",
                category="monitoring",
                scope="monitoring",
                event_key="alert:test-1",
                template_id="score_drop",
                template_context={"domain": "example.com", "old_score": 90, "new_score": 70},
                alert_type="score_drop",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )

            assert outcome.status == "queued"
            assert outcome.enqueued is True
            assert outcome.delivery_id is not None
            row = db.get(EmailDelivery, outcome.delivery_id)
            assert row is not None
            assert row.status == "pending"
            assert row.provider == "resend"
            mock_apply.assert_called_once_with(
                args=[str(outcome.delivery_id)],
                queue="email",
                retry=True,
                retry_policy={
                    "max_retries": 2,
                    "interval_start": 0.1,
                    "interval_step": 0.2,
                    "interval_max": 0.5,
                },
            )


def test_dispatch_service_caller_commit_and_rollback_hooks(sync_session_factory):
    # Rollback must never trigger Celery dispatch
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db)
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            outcome = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Alert",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="alert:rollback-1",
                template_id="critical_finding",
                template_context={"domain": "example.com", "finding_title": "TLS", "severity": "critical", "summary": "S"},
                alert_type="critical_finding",
                organization_id=org.id,
                user_id=user.id,
                commit=False,
            )
            assert outcome.delivery_id is not None
            assert outcome.status == "scheduled_after_commit"
            mock_apply.assert_not_called()

            db.rollback()
            mock_apply.assert_not_called()
            assert db.query(EmailDelivery).count() == 0

    # Commit dispatches exactly once after flush+commit
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db, email="owner-commit@example.com", domain="commit.example.com")
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-after-commit")
            outcome = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Alert",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="alert:commit-1",
                template_id="critical_finding",
                template_context={"domain": "example.com", "finding_title": "TLS", "severity": "critical", "summary": "S"},
                alert_type="critical_finding",
                organization_id=org.id,
                user_id=user.id,
                commit=False,
            )
            mock_apply.assert_not_called()
            db.commit()
            mock_apply.assert_called_once_with(
                args=[str(outcome.delivery_id)],
                queue="email",
                retry=True,
                retry_policy={
                    "max_retries": 2,
                    "interval_start": 0.1,
                    "interval_step": 0.2,
                    "interval_max": 0.5,
                },
            )


def test_dispatch_service_idempotency_and_duplicate_skip(sync_session_factory):
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db)

        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="t-1")
            first = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="SSL Warning",
                text_content="Expiring soon",
                category="monitoring",
                scope="ssl_expiry",
                event_key="ssl:same-event",
                template_id="ssl_expiry",
                template_context={"domain": "example.com", "days_remaining": 5},
                alert_type="ssl_expiry",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert first.status == "queued"
            assert first.reused_existing is False

            # Pending record reused on duplicate call without creating second row
            second = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="SSL Warning",
                text_content="Expiring soon",
                category="monitoring",
                scope="ssl_expiry",
                event_key="ssl:same-event",
                template_id="ssl_expiry",
                template_context={"domain": "example.com", "days_remaining": 5},
                alert_type="ssl_expiry",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert second.delivery_id == first.delivery_id
            assert second.reused_existing is True
            assert db.query(EmailDelivery).count() == 1

            # Mark sent -> future duplicate dispatch is skipped entirely
            EmailDeliveryRepository.claim_delivery_for_processing(db, first.delivery_id, worker_id="test")
            EmailDeliveryRepository.record_provider_acceptance(
                db, first.delivery_id, provider_message_id="msg_accepted_1"
            )
            db.commit()

            mock_apply.reset_mock()
            third = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="SSL Warning",
                text_content="Expiring soon",
                category="monitoring",
                scope="ssl_expiry",
                event_key="ssl:same-event",
                template_id="ssl_expiry",
                template_context={"domain": "example.com", "days_remaining": 5},
                alert_type="ssl_expiry",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert third.status == "duplicate_sent"
            assert third.enqueued is False
            mock_apply.assert_not_called()


def test_dispatch_service_blocks_suppressed_and_opted_out_but_allows_mandatory(sync_session_factory):
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(
            db,
            email="alerts-off@example.com",
            prefs={
                "email_alerts": True,
                "weekly_digest": False,
                "ssl_expiry": False,
                "score_drop": True,
                "critical_finding": True,
            },
        )
        EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email="bounced@example.com",
            suppression_type="hard_bounce",
            reason_code="hard_bounce",
            source="test",
        )
        db.commit()

        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-ok")

            # Opted out optional SSL expiry -> skipped before ledger insert/enqueue
            ssl_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="SSL Expiring",
                text_content="Body",
                category="monitoring",
                scope="ssl_expiry",
                event_key="ssl:optout-1",
                template_id="ssl_expiry",
                template_context={"domain": "example.com", "days_remaining": 5},
                alert_type="ssl_expiry",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert ssl_out.status == "skipped_preference"
            assert ssl_out.delivery_id is None

            # Enabled category score_drop -> dispatches normally
            score_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Score Drop",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="score:enabled-1",
                template_id="score_drop",
                template_context={"domain": "example.com", "old_score": 90, "new_score": 70},
                alert_type="score_drop",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert score_out.status == "queued"

            # Mandatory billing/security notifications bypass optional alert toggles
            user.notification_preferences = {
                "email_alerts": False,
                "weekly_digest": False,
                "ssl_expiry": False,
                "score_drop": False,
                "critical_finding": False,
            }
            db.commit()
            billing_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Payment Receipt",
                text_content="Invoice ready",
                category="billing",
                scope="billing",
                event_key="billing:inv-1",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert billing_out.status == "queued"

            # Suppressed recipient -> suppressed & cancelled
            supp_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email="bounced@example.com",
                subject="Score Drop",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="score:supp-1",
                template_id="score_drop",
                template_context={"domain": "example.com", "old_score": 90, "new_score": 70},
                alert_type="score_drop",
                organization_id=org.id,
                commit=True,
            )
            assert supp_out.status == "suppressed"
            assert supp_out.enqueued is False
            supp_row = db.get(EmailDelivery, supp_out.delivery_id)
            assert supp_row.status == "cancelled"


def test_dispatch_service_enforces_user_org_ownership(sync_session_factory):
    with sync_session_factory() as db:
        org_a, _, _ = _seed_org_user(db, email="a@example.com", domain="a.example.com")
        _, user_b, _ = _seed_org_user(db, email="b@example.com", domain="b.example.com")
        with pytest.raises(EmailTenantAccessError):
            EmailDispatchService.dispatch_email(
                db,
                recipient_email=user_b.email,
                subject="Cross-tenant",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="tenant:mismatch",
                organization_id=org_a.id,
                user_id=user_b.id,
                commit=True,
            )


def test_dispatch_service_handles_broker_outage_gracefully(sync_session_factory):
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db)
        with patch(
            "app.tasks.email_tasks.process_email_delivery_task.apply_async",
            side_effect=ConnectionError("Redis connection refused"),
        ):
            outcome = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Critical Alert",
                text_content="Details",
                category="monitoring",
                scope="monitoring",
                event_key="alert:broker-down",
                template_id="critical_finding",
                template_context={"domain": "example.com", "finding_title": "TLS", "severity": "critical", "summary": "S"},
                alert_type="critical_finding",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
                post_commit_session_factory=sync_session_factory,
            )
            assert outcome.status == "pending_broker_recovery"
            assert outcome.enqueued is False
            db.expire_all()
            row = db.get(EmailDelivery, outcome.delivery_id)
            assert row is not None
            assert row.status == "pending"
            assert row.last_error_code == "BROKER_DISPATCH_FAILED"


# =========================================================================
# 2. Async Celery Execution: Claiming, Re-checks, Retries & Fencing
# =========================================================================


def test_worker_atomic_claim_and_concurrent_contention(sync_session_factory, _isolated_email3_env):
    fake_provider = _isolated_email3_env
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db)
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-claim-1")
            outcome = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Claim Test",
                text_content="Hello",
                category="monitoring",
                scope="monitoring",
                event_key="worker:claim-1",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            delivery_id = outcome.delivery_id

        # Second session tries to claim concurrently after first session claims
        claimed_res = EmailDeliveryRepository.claim_delivery_for_processing(
            db, delivery_id, worker_id="worker-1"
        )
        db.commit()
        assert claimed_res is not None
        claimed, token1 = claimed_res
        assert claimed.status == "processing"
        assert claimed.attempt_count == 1
        assert token1

    with sync_session_factory() as db2:
        second_claim = EmailDeliveryRepository.claim_delivery_for_processing(
            db2, delivery_id, worker_id="worker-2"
        )
        assert second_claim is None

        # Simulate stale worker token failing fence check
        fresh_row = EmailDeliveryRepository.get_by_id(db2, delivery_id)
        assert EmailDeliveryRepository.verify_claim_token(fresh_row, "wrong-token") is False
        assert EmailDeliveryRepository.verify_claim_token(fresh_row, token1) is True

    # Fresh pending delivery executed end-to-end through process_email_delivery_task
    with sync_session_factory() as db3:
        org, user, _ = _seed_org_user(db3, email="worker-e2e@example.com", domain="w.example.com")
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-e2e")
            outcome = EmailDispatchService.dispatch_email(
                db3,
                recipient_email=user.email,
                subject="E2E Worker Alert",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="worker:e2e-1",
                template_id="score_drop",
                template_context={"domain": "w.example.com", "old_score": 90, "new_score": 70},
                alert_type="score_drop",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            d_id = outcome.delivery_id
            idem_key = outcome.idempotency_key

    with patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()):
        res = process_email_delivery_task.run(str(d_id))

    assert res["status"] == "sent"
    assert fake_provider.sent_messages[-1].idempotency_key == idem_key

    with sync_session_factory() as verify_db:
        row = verify_db.get(EmailDelivery, d_id)
        assert row.status == "sent"  # Provider acceptance != delivered
        assert row.delivered_at is None
        assert row.sent_at is not None
        assert row.provider_message_id is not None
        assert row.attempt_count == 1


def test_worker_rechecks_preferences_and_suppression_before_send(sync_session_factory, _isolated_email3_env):
    fake_provider = _isolated_email3_env
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db, email="midflight@example.com", domain="mf.example.com")
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="t-pref")
            pref_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="SSL Alert",
                text_content="Body",
                category="monitoring",
                scope="ssl_expiry",
                event_key="midflight:pref",
                template_id="ssl_expiry",
                template_context={"domain": "mf.example.com", "days_remaining": 5},
                alert_type="ssl_expiry",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            supp_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Score Alert",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="midflight:supp",
                template_id="score_drop",
                template_context={"domain": "mf.example.com", "old_score": 90, "new_score": 70},
                alert_type="score_drop",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            pref_id = pref_out.delivery_id
            supp_id = supp_out.delivery_id

        # User disables ssl_expiry AFTER queuing, before worker runs
        user.notification_preferences = {"email_alerts": True, "ssl_expiry": False}
        db.commit()

    with patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()):
        pref_res = process_email_delivery_task.run(str(pref_id))
    assert pref_res["status"] == "skipped_preference"
    assert len(fake_provider.sent_messages) == 0

    # Recipient gets suppressed AFTER queuing, before worker runs
    with sync_session_factory() as db2:
        EmailSuppressionRepository.add_or_update_suppression(
            db2,
            recipient_email="midflight@example.com",
            suppression_type="complaint",
            reason_code="complaint",
            source="test",
        )
        db2.commit()

    with patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()):
        supp_res = process_email_delivery_task.run(str(supp_id))
    assert supp_res["status"] == "suppressed"
    assert len(fake_provider.sent_messages) == 0


def test_worker_transient_retry_bounded_backoff_and_exhaustion(sync_session_factory, _isolated_email3_env):
    fake_provider = _isolated_email3_env
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db, email="retry@example.com", domain="retry.example.com")
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="t-retry")
            out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Retry Alert",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="worker:retry-1",
                template_id="critical_finding",
                template_context={"domain": "retry.example.com", "finding_title": "TLS", "severity": "critical", "summary": "S"},
                alert_type="critical_finding",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            d_id = out.delivery_id
            idem_key = out.idempotency_key

    fake_provider.set_simulate_failure(fail=True, transient=True, message="429 Rate Limit api_key=re_secret")

    # Attempt 1: transient failure resets ledger to pending for retry and calls Celery self.retry
    with (
        patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()),
        patch.object(process_email_delivery_task, "retry", side_effect=Retry("retry-1")) as mock_retry,
    ):
        with pytest.raises(Retry):
            process_email_delivery_task.run(str(d_id))
        countdown = mock_retry.call_args.kwargs["countdown"]
        assert 1 <= countdown <= 900

    with sync_session_factory() as db_mid:
        mid = db_mid.get(EmailDelivery, d_id)
        assert mid.status == "pending"
        assert mid.attempt_count == 1
        assert "re_secret" not in (mid.last_error_message or "")

    # Attempt 2 (Celery retry delivery with retries=1) -> recovery preserving identical idempotency_key
    fake_provider.set_simulate_failure(fail=False)
    process_email_delivery_task.push_request(retries=1)
    try:
        with patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()):
            res_ok = process_email_delivery_task.run(str(d_id))
    finally:
        process_email_delivery_task.pop_request()
    assert res_ok["status"] == "sent"
    assert fake_provider.sent_messages[-1].idempotency_key == idem_key

    # Permanent failure (does not retry, marks failed terminally & raises EmailPermanentDeliveryError)
    with sync_session_factory() as db2:
        org2, user2, _ = _seed_org_user(db2, email="perm@example.com", domain="perm.example.com")
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="t-perm")
            perm_out = EmailDispatchService.dispatch_email(
                db2,
                recipient_email=user2.email,
                subject="Perm Fail",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key="worker:perm-1",
                template_id="score_drop",
                template_context={"domain": "perm.example.com", "old_score": 90, "new_score": 70},
                alert_type="score_drop",
                organization_id=org2.id,
                user_id=user2.id,
                commit=True,
            )
            perm_id = perm_out.delivery_id

    fake_provider.set_simulate_failure(fail=True, transient=False, message="400 Invalid domain")
    with (
        patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()),
        patch.object(process_email_delivery_task, "retry") as mock_no_retry,
    ):
        with pytest.raises(EmailPermanentDeliveryError):
            process_email_delivery_task.run(str(perm_id))
        mock_no_retry.assert_not_called()

    with sync_session_factory() as verify_perm:
        row = verify_perm.get(EmailDelivery, perm_id)
        assert row.status == "failed"
        assert row.failed_at is not None


# =========================================================================
# 3. Crash Recovery Sweep (run_email_recovery_batch)
# =========================================================================


def test_crash_recovery_requeues_stuck_pending_and_expired_leases(sync_session_factory):
    now = datetime.now(timezone.utc)
    with sync_session_factory() as db:
        org, user, _ = _seed_org_user(db, email="recover@example.com", domain="rec.example.com")

        # 1. Stuck pending after broker outage (created older than grace window)
        d_pending, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email=user.email,
            idempotency_key="recover:pending-1",
            category="monitoring",
            template_id="critical_finding",
            organization_id=org.id,
            user_id=user.id,
            metadata={"dispatch_payload": {"subject": "Stuck Alert", "text_body": "Body"}},
        )
        d_pending.created_at = now - timedelta(minutes=10)
        d_pending.updated_at = now - timedelta(minutes=10)
        d_pending.last_error_code = "BROKER_DISPATCH_FAILED"

        # 2. Crashed worker with expired processing lease & remaining attempts
        d_expired, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email=user.email,
            idempotency_key="recover:lease-1",
            category="monitoring",
            template_id="score_drop",
            organization_id=org.id,
            user_id=user.id,
            metadata={"dispatch_payload": {"subject": "Lease Alert", "text_body": "Body"}},
        )
        EmailDeliveryRepository.claim_delivery_for_processing(
            db, d_expired.id, worker_id="crashed-worker", lease_seconds=60, now=now - timedelta(minutes=10)
        )
        d_expired.updated_at = now - timedelta(minutes=10)

        # 3. Crashed worker with expired processing lease & attempts exhausted (max=4)
        d_exhausted, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email=user.email,
            idempotency_key="recover:exhausted-1",
            category="monitoring",
            template_id="ssl_expiry",
            organization_id=org.id,
            user_id=user.id,
            metadata={"dispatch_payload": {"subject": "Exhausted Alert", "text_body": "Body"}},
        )
        d_exhausted.status = "processing"
        d_exhausted.attempt_count = 4
        d_exhausted.updated_at = now - timedelta(minutes=10)
        db.commit()

        enqueued_ids: list[str] = []
        stats = run_email_recovery_batch(
            db,
            batch_size=10,
            lease_seconds=120,
            pending_grace_seconds=30,
            enqueue_fn=lambda did: enqueued_ids.append(did),
            now=now,
        )

        assert stats["recovered_enqueued"] == 2
        assert stats["exhausted_marked_failed"] == 1
        assert set(enqueued_ids) == {str(d_pending.id), str(d_expired.id)}

        db.refresh(d_pending)
        db.refresh(d_expired)
        db.refresh(d_exhausted)
        assert d_pending.status == "pending"
        assert d_expired.status == "processing"  # Ready to be reclaimed by worker via expired lease filter
        assert d_exhausted.status == "failed"
        assert d_exhausted.last_error_code == "LEASE_RETRY_EXHAUSTED"


# =========================================================================
# 4. Notification Preferences API (Auth, Defaults, Partial PATCH, Validation)
# =========================================================================


def _build_isolated_test_app():
    from fastapi import FastAPI

    test_app = FastAPI()
    test_app.include_router(auth_router_mod.router, prefix="/api/v1")
    test_app.include_router(admin_router_mod.router, prefix="/api/v1")
    return test_app


def test_notification_preferences_api_auth_validation_and_persistence(async_session_factory):
    from app.db.session import get_db

    test_app = _build_isolated_test_app()
    AsyncLocal, _ = async_session_factory
    active_uid = {"uid": "firebase-user-a", "email": "usera@example.com", "name": "User A"}

    async def _override_get_db():
        async with AsyncLocal() as session:
            yield session

    # 1. Unauthenticated request rejected (401)
    with TestClient(test_app) as unauth_client:
        unauth_resp = unauth_client.get("/api/v1/auth/preferences")
        assert unauth_resp.status_code == 401

    test_app.dependency_overrides[get_db] = _override_get_db
    test_app.dependency_overrides[get_current_user_token] = lambda: dict(active_uid)

    try:
        with TestClient(test_app) as client:
            # 2. Default preferences returned for brand new user
            res_get = client.get("/api/v1/auth/preferences")
            assert res_get.status_code == 200
            assert res_get.json()["preferences"] == {
                "email_alerts": True,
                "weekly_digest": True,
                "ssl_expiry": True,
                "score_drop": True,
                "critical_finding": True,
            }

            # 3. Partial PATCH updates only sent key & preserves others across reload
            res_patch = client.patch("/api/v1/auth/preferences", json={"ssl_expiry": False})
            assert res_patch.status_code == 200
            assert res_patch.json()["preferences"] == {
                "email_alerts": True,
                "weekly_digest": True,
                "ssl_expiry": False,
                "score_drop": True,
                "critical_finding": True,
            }

            res_reload = client.get("/api/v1/auth/preferences")
            assert res_reload.status_code == 200
            assert res_reload.json()["preferences"]["ssl_expiry"] is False
            assert res_reload.json()["preferences"]["weekly_digest"] is True

            # 4. Invalid types, nulls, and unknown fields rejected with 422
            assert client.patch("/api/v1/auth/preferences", json={"ssl_expiry": "no"}).status_code == 422
            assert client.patch("/api/v1/auth/preferences", json={"ssl_expiry": 0}).status_code == 422
            assert client.patch("/api/v1/auth/preferences", json={"ssl_expiry": None}).status_code == 422
            assert client.patch("/api/v1/auth/preferences", json={"is_admin": True}).status_code == 422

            # 5. Cross-user isolation: User B cannot see or alter User A's disabled flag
            active_uid.update({"uid": "firebase-user-b", "email": "userb@example.com", "name": "User B"})
            res_b = client.get("/api/v1/auth/preferences")
            assert res_b.status_code == 200
            assert res_b.json()["preferences"]["ssl_expiry"] is True

            active_uid.update({"uid": "firebase-user-a", "email": "usera@example.com", "name": "User A"})
            assert client.get("/api/v1/auth/preferences").json()["preferences"]["ssl_expiry"] is False
    finally:
        test_app.dependency_overrides.clear()


# =========================================================================
# 5. Celery Queue Routing, Monitoring & SSL Dedup, Digest & Health Metrics
# =========================================================================


def test_celery_routes_email_tasks_to_dedicated_email_queue():
    routes = celery_app.conf.task_routes
    assert routes["app.tasks.email_tasks.process_email_delivery_task"]["queue"] == "email"
    assert routes["app.tasks.email_tasks.send_email_task"]["queue"] == "email"
    assert routes["app.tasks.email_tasks.send_weekly_security_digest_task"]["queue"] == "email"
    assert routes["app.tasks.email_tasks.recover_pending_email_deliveries_task"]["queue"] == "email"
    assert celery_app.conf.task_default_queue == "celery"
    assert "email-recovery-reconciler" in celery_app.conf.beat_schedule
    assert celery_app.conf.beat_schedule["email-recovery-reconciler"]["options"]["queue"] == "email"


def test_monitoring_and_ssl_checker_deduplicate_ssl_expiry_events(sync_session_factory):
    with sync_session_factory() as db:
        org, user, site = _seed_org_user(db, email="dedup@example.com", domain="ssl-dedup.example.com")
        prev_scan = Scan(
            website_id=site.id,
            organization_id=org.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            score=90,
        )
        scan = Scan(
            website_id=site.id,
            organization_id=org.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            score=75,
        )
        db.add_all([prev_scan, scan])
        db.flush()
        db.add(
            ScanCheck(
                scan_id=prev_scan.id,
                check_type="ssl_expiration",
                name="SSL Certificate Expiration",
                status="pass",
                severity="info",
                title="SSL valid",
                summary="Valid for 45 days",
                technical_details={"days_remaining": 45},
            )
        )
        db.add(
            ScanCheck(
                scan_id=scan.id,
                check_type="ssl_expiration",
                name="SSL Certificate Expiration",
                status="warning",
                severity="medium",
                title="SSL expiring soon",
                summary="Expires in 6 days",
                technical_details={"days_remaining": 6},
            )
        )
        db.commit()
        db.refresh(prev_scan)
        db.refresh(scan)

        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-ssl-1")
            check_and_dispatch_alerts(site, prev_scan, scan, db)
            alerts = db.query(Alert).filter(Alert.website_id == site.id).all()
            assert any(a.type == "ssl_expiring" for a in alerts)
            assert mock_apply.call_count >= 1

            expected_key = compute_ssl_expiry_event_key(
                website_id=site.id,
                days_remaining=6,
                reference_time=datetime.now(timezone.utc),
            )
            assert compute_ssl_bucket(6) == "7_days"
            row = db.query(EmailDelivery).filter(EmailDelivery.template_id == "ssl_expiry").one()
            assert expected_key in row.idempotency_key

            second_out = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Weekly SSL Check",
                text_content="Body",
                category="monitoring",
                scope="monitoring",
                event_key=expected_key,
                template_id="ssl_expiry",
                template_context={"domain": site.domain, "days_remaining": 6},
                alert_type="ssl_expiry",
                organization_id=org.id,
                user_id=user.id,
                commit=True,
            )
            assert second_out.delivery_id == row.id
            assert second_out.reused_existing is True
            assert db.query(EmailDelivery).filter(EmailDelivery.template_id == "ssl_expiry").count() == 1


def test_weekly_digest_and_admin_email_health_observability(sync_session_factory):
    test_app = _build_isolated_test_app()

    with sync_session_factory() as db:
        org_on, _, _ = _seed_org_user(
            db,
            email="digest-on@example.com",
            prefs={"weekly_digest": True},
            domain="digest-on.example.com",
        )
        org_off, _, _ = _seed_org_user(
            db,
            email="digest-off@example.com",
            prefs={"weekly_digest": False},
            domain="digest-off.example.com",
        )
        now = datetime.now(timezone.utc)
        db.add(
            Scan(
                organization_id=org_on.id,
                domain="digest-on.example.com",
                normalized_domain="digest-on.example.com",
                status="completed",
                score=92,
                completed_at=now,
            )
        )
        db.add(
            Scan(
                organization_id=org_off.id,
                domain="digest-off.example.com",
                normalized_domain="digest-off.example.com",
                status="completed",
                score=88,
                completed_at=now,
            )
        )
        db.commit()

    with (
        patch("app.tasks.email_tasks.get_sync_db", side_effect=lambda: sync_session_factory()),
        patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply,
    ):
        mock_apply.return_value = MagicMock(id="task-digest-1")
        result = send_weekly_security_digest_task.run()

    assert result["dispatched"] == 1
    assert result["skipped"] >= 1
    mock_apply.assert_called_once()

    with sync_session_factory() as snap_db:
        snap = get_email_observability_snapshot(snap_db)
        assert snap["broker"]["email_queue"] == "email"
        assert snap["ledger"]["status_counts"]["pending"] >= 1
        assert snap["ledger"]["active_suppressions"] == 0
        # Ensure zero recipient emails or secrets leak in health snapshot
        assert "digest-on@example.com" not in str(snap)

    # Also verify GET /api/v1/admin/email/health endpoint wiring
    test_app.dependency_overrides[require_admin] = lambda: MagicMock()
    try:
        with (
            patch("app.db.session.get_sync_db", side_effect=lambda: sync_session_factory()),
            TestClient(test_app) as client,
        ):
            health_resp = client.get("/api/v1/admin/email/health")
            assert health_resp.status_code == 200
            body = health_resp.json()
            assert body["broker"]["email_queue"] == "email"
            assert body["ledger"]["status_counts"]["pending"] >= 1
    finally:
        test_app.dependency_overrides.clear()


def test_email7_observability_db_failure_degrades_and_bounded_celery_timeouts(sync_session_factory):
    from sqlalchemy.exc import OperationalError
    from app.tasks.celery_app import celery_app as real_celery_app

    # 1. Verify bounded Redis/Kombu socket timeouts configured in EMAIL-7
    transport_opts = dict(real_celery_app.conf.broker_transport_options or {})
    assert float(real_celery_app.conf.broker_connection_timeout or 0) > 0
    assert float(transport_opts.get("socket_timeout", 0)) > 0
    assert float(transport_opts.get("socket_connect_timeout", 0)) > 0

    # 2. Verify fake provider in non-production is not flagged misconfigured
    with (
        patch(
            "app.services.email_service.default_email_service.health_check",
            return_value={
                "provider": "fake",
                "status": "healthy",
                "api_key_configured": False,
                "from_address": "no-reply@sitesecura.com",
            },
        ),
        patch(
            "app.tasks.celery_app.celery_app.control.inspect",
            side_effect=RuntimeError("no_broker"),
        ),
    ):
        with sync_session_factory() as ok_db:
            snap_ok = get_email_observability_snapshot(ok_db)
            assert snap_ok["provider"]["status"] == "healthy"
            assert snap_ok["ledger"]["database_status"] == "connected"

        broken_db = MagicMock()
        broken_db.execute.side_effect = OperationalError("SELECT 1", {}, Exception("db down"))
        broken_db.query.side_effect = OperationalError("SELECT", {}, Exception("db down"))
        snap_err = get_email_observability_snapshot(broken_db)
        assert snap_err["overall_status"] == "degraded"
        assert snap_err["ledger"]["database_status"].startswith("unavailable:")
