"""
SiteSecura EMAIL-2 — Persistent Email Delivery, Suppression & Webhook Event Ledger Tests

Covers:
1. SQLAlchemy models, constrained statuses, timezone-aware timestamps, and payload/metadata bounds.
2. EmailDeliveryRepository (create, get by id/idempotency/provider_message_id, concurrency/duplicate handling,
   atomic attempt_count increment, state transition policy, out-of-order complaint protection, pagination, tenant isolation,
   transaction non-commit ownership, ON DELETE SET NULL retention).
3. EmailSuppressionRepository (normalization, keyed HMAC privacy hashing, missing secret fail-closed,
   idempotent updates, category separation, inactive/expired handling, complaint persistence).
4. EmailWebhookEventRepository (idempotent insertion, provider-scoped uniqueness, lookup, retryable queue query,
   atomic attempt increment, payload minimization & size bounds, sanitized error codes).
5. Migration 020 verification (offline PostgreSQL DDL up/down + disposable SQLite Alembic 019->020->019->020).
"""
import os
import sys
import uuid
import hashlib
from datetime import datetime, timedelta, timezone
import pytest
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.core.config import Settings, settings
from app.db.base import Base
import app.models  # noqa: F401
from app.models.email import (
    EMAIL_DELIVERY_STATUSES,
    EMAIL_SUPPRESSION_TYPES,
    EMAIL_WEBHOOK_PROCESSING_STATUSES,
    EmailDelivery,
    EmailSuppression,
    EmailWebhookEvent,
)
from app.models.user import Organization, User
from app.repositories.email_ledger import (
    EmailDeliveryRepository,
    EmailLedgerTransitionError,
    EmailPrivacyConfigError,
    EmailSuppressionRepository,
    EmailTenantAccessError,
    EmailWebhookEventRepository,
    build_email_idempotency_key,
    compute_email_hmac_hash,
    evaluate_delivery_transition,
    minimize_webhook_payload,
    normalize_email,
)


TEST_EMAIL_HASH_SECRET = "email2-test-hmac-secret-32bytes-minimum-safe"


@pytest.fixture(autouse=True)
def _isolated_privacy_secret(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_HASH_SECRET", TEST_EMAIL_HASH_SECRET)


@pytest.fixture()
def ledger_db(tmp_path):
    db_file = tmp_path / "email2_ledger.sqlite3"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )

    @event.listens_for(engine, "connect")
    def _set_fk(dbapi_connection, _):
        cur = dbapi_connection.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    try:
        yield SessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def _create_org_and_user(db, *, name="Org A", email="owner@orga.com"):
    org = Organization(id=uuid.uuid4(), name=name, type="personal")
    user = User(
        id=uuid.uuid4(),
        firebase_uid=f"uid_{uuid.uuid4().hex[:12]}",
        email=email,
        name=name,
        role="pro",
        organization_id=org.id,
    )
    db.add(org)
    db.flush()
    org.owner_id = user.id
    db.add(user)
    db.flush()
    return org, user


# =========================================================================
# 1. Model, Constraints, Bounds & Retention Tests
# =========================================================================

def test_models_instantiate_with_defaults_and_status_constraints(ledger_db):
    with ledger_db() as db:
        org, user = _create_org_and_user(db)
        delivery = EmailDelivery(
            organization_id=org.id,
            user_id=user.id,
            recipient_email="alice@client.com",
            recipient_hash="a" * 64,
            idempotency_key="org:1:alert:score_drop:u:1",
            template_id="score_drop",
            category="monitoring",
        )
        supp = EmailSuppression(
            email_hash="b" * 64,
            recipient_email="b***@client.com",
            suppression_type="hard_bounce",
            source="resend_webhook",
        )
        evt = EmailWebhookEvent(
            provider="resend",
            provider_event_id="svix_evt_001",
            event_type="email.delivered",
            payload_hash="c" * 64,
        )
        db.add_all([delivery, supp, evt])
        db.commit()

        assert delivery.status == "pending"
        assert delivery.attempt_count == 0
        assert delivery.is_retryable_failure is False
        assert delivery.created_at.tzinfo is not None
        assert delivery.updated_at.tzinfo is not None

        assert supp.is_active is True
        assert evt.processing_status == "received"
        assert evt.attempt_count == 0
        assert evt.received_at.tzinfo is not None

    # Invalid ORM statuses raise ValueError immediately
    with pytest.raises(ValueError, match="Invalid delivery status"):
        EmailDelivery(
            recipient_email="a@b.com",
            recipient_hash="0" * 64,
            idempotency_key="k1",
            status="invalid_status",
        )
    with pytest.raises(ValueError, match="Invalid suppression_type"):
        EmailSuppression(
            email_hash="0" * 64,
            suppression_type="not_a_type",
            source="manual",
        )
    with pytest.raises(ValueError, match="Invalid webhook processing_status"):
        EmailWebhookEvent(
            provider="resend",
            provider_event_id="e1",
            event_type="email.sent",
            processing_status="bad_proc",
            payload_hash="0" * 64,
        )

    # DB CHECK constraints reject invalid status via raw SQL
    with ledger_db() as db:
        with pytest.raises(IntegrityError):
            db.execute(
                text(
                    "INSERT INTO email_deliveries (id, recipient_email, recipient_hash, provider, idempotency_key, category, status, attempt_count, is_retryable_failure) "
                    "VALUES (:id, 'a@b.com', :h, 'resend', 'k_raw', 'transactional', 'bogus_status', 0, 0)"
                ),
                {"id": uuid.uuid4().hex, "h": "0" * 64},
            )
            db.flush()
        db.rollback()


def test_model_metadata_and_payload_privacy_limits():
    # Reject sensitive or raw HTML keys in delivery metadata
    for forbidden_key in ("html_body", "raw_html", "api_key", "svix-signature", "authorization"):
        with pytest.raises(ValueError, match="sensitive or raw body key"):
            EmailDelivery(
                recipient_email="a@b.com",
                recipient_hash="0" * 64,
                idempotency_key="k_meta",
                metadata_json={forbidden_key: "secret_or_html"},
            )

    # Enforce metadata > 50 keys & > 16 KB
    with pytest.raises(ValueError, match="maximum of 50"):
        EmailDelivery(
            recipient_email="a@b.com",
            recipient_hash="0" * 64,
            idempotency_key="k_keys",
            metadata_json={f"k{i}": i for i in range(51)},
        )
    with pytest.raises(ValueError, match="maximum serialized size"):
        EmailWebhookEvent(
            provider="resend",
            provider_event_id="e_big",
            event_type="email.sent",
            payload_hash="0" * 64,
            payload={"note": "x" * 20_000},
        )


def test_historical_deliveries_survive_user_and_org_deletion(ledger_db):
    with ledger_db() as db:
        org, user = _create_org_and_user(db)
        delivery, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="keepme@client.com",
            idempotency_key=f"org:{org.id}:welcome:signup:u:{user.id}",
            organization_id=org.id,
            user_id=user.id,
        )
        delivery_id = delivery.id
        db.commit()

        # Delete User and Organization
        db.delete(user)
        db.flush()
        db.delete(org)
        db.commit()

    # Query from a fresh session so SQLite ON DELETE SET NULL is read directly from DB
    with ledger_db() as read_db:
        retained = EmailDeliveryRepository.get_by_id(read_db, delivery_id)
        assert retained is not None
        assert retained.user_id is None
        assert retained.organization_id is None
        assert retained.recipient_hash == compute_email_hmac_hash("keepme@client.com")


# =========================================================================
# 2. EmailDeliveryRepository & Transition Safety Tests
# =========================================================================

def test_delivery_repository_crud_idempotency_and_provider_message_id(ledger_db):
    with ledger_db() as db:
        org, user = _create_org_and_user(db)
        idem = build_email_idempotency_key(
            scope="monitoring",
            event_key="score_drop_123",
            user_id=user.id,
            organization_id=org.id,
        )
        d1, created1 = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="  Admin@OrgA.com ",
            idempotency_key=idem,
            category="monitoring",
            template_id="score_drop",
            organization_id=org.id,
            user_id=user.id,
        )
        assert created1 is True
        assert d1.recipient_email == "admin@orga.com"
        assert d1.status == "pending"

        # Duplicate idempotency_key returns existing record safely
        d2, created2 = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="admin@orga.com",
            idempotency_key=idem,
            organization_id=org.id,
        )
        assert created2 is False
        assert d2.id == d1.id

        # Duplicate with on_duplicate="raise" raises ValueError
        with pytest.raises(ValueError, match="Duplicate delivery idempotency_key"):
            EmailDeliveryRepository.create_pending_delivery(
                db,
                recipient_email="admin@orga.com",
                idempotency_key=idem,
                organization_id=org.id,
                on_duplicate="raise",
            )

        # Lookup helpers
        assert EmailDeliveryRepository.get_by_idempotency_key(db, idem).id == d1.id
        assert EmailDeliveryRepository.get_by_provider_message_id(db, "resend", None) is None

        # Atomic attempt count increment
        assert EmailDeliveryRepository.increment_attempt_count(db, d1.id) == 1
        assert EmailDeliveryRepository.increment_attempt_count(db, d1.id) == 2

        # Processing -> Provider acceptance (`sent`, NOT `delivered`)
        EmailDeliveryRepository.update_status(db, d1.id, "processing")
        accepted = EmailDeliveryRepository.record_provider_acceptance(
            db,
            d1.id,
            provider_message_id="re_msg_999111",
        )
        assert accepted.status == "sent"
        assert accepted.sent_at is not None
        assert accepted.delivered_at is None
        assert EmailDeliveryRepository.get_by_provider_message_id(db, "resend", "re_msg_999111").id == d1.id

        # Conflicting provider_message_id assignment rejected cleanly
        d_other, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="other@orga.com",
            idempotency_key=f"org:{org.id}:other:2",
            organization_id=org.id,
        )
        with pytest.raises(ValueError, match="already assigned"):
            EmailDeliveryRepository.record_provider_acceptance(db, d_other.id, "re_msg_999111")
        db.commit()


def test_idempotency_key_contract_prevents_recipient_only_or_cross_tenant_collisions():
    # Recipient alone is forbidden
    with pytest.raises(ValueError):
        build_email_idempotency_key(scope="", event_key="evt1", recipient_hash="abc")
    with pytest.raises(ValueError):
        build_email_idempotency_key(scope="billing", event_key="evt1")

    u1, u2 = uuid.uuid4(), uuid.uuid4()
    o1, o2 = uuid.uuid4(), uuid.uuid4()
    k_u1 = build_email_idempotency_key(scope="billing", event_key="inv_1", user_id=u1, organization_id=o1)
    k_u2 = build_email_idempotency_key(scope="billing", event_key="inv_1", user_id=u2, organization_id=o1)
    k_o2 = build_email_idempotency_key(scope="billing", event_key="inv_1", user_id=u1, organization_id=o2)
    assert k_u1 != k_u2
    assert k_u1 != k_o2
    assert len(k_u1) <= 256


def test_delivery_state_transition_policy_and_out_of_order_protection(ledger_db):
    with ledger_db() as db:
        org, _ = _create_org_and_user(db)
        d, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="user@client.com",
            idempotency_key=f"org:{org.id}:state_test:1",
            organization_id=org.id,
        )

        # Valid lifecycle -> delivered -> complained
        _, u1 = EmailDeliveryRepository.update_status(db, d.id, "processing")
        _, u2 = EmailDeliveryRepository.update_status(db, d.id, "sent")
        _, u3 = EmailDeliveryRepository.update_status(db, d.id, "delivered")
        # Duplicate delivered event is idempotent no-op
        _, u_dup = EmailDeliveryRepository.update_status(db, d.id, "delivered")
        # Complaint after delivered succeeds and freezes terminal state
        row, u4 = EmailDeliveryRepository.update_status(db, d.id, "complained")
        assert (u1, u2, u3, u_dup, u4) == (True, True, True, False, True)
        complaint_ts = row.complained_at
        assert complaint_ts is not None

        # Delayed `delivered` or `sent` event MUST NOT erase complaint
        row_after, u_stale = EmailDeliveryRepository.update_status(
            db, d.id, "delivered", provider_event_id="svix_late_delivery"
        )
        assert u_stale is False
        assert row_after.status == "complained"
        assert row_after.complained_at == complaint_ts
        assert len(row_after.metadata_json["ignored_events"]) == 1

        # Strict mode rejects invalid transition explicitly
        with pytest.raises(EmailLedgerTransitionError):
            EmailDeliveryRepository.update_status(db, d.id, "delivered", strict=True)

        # Failed retryable -> pending requires allow_retry=True
        d2, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email="retry@client.com",
            idempotency_key=f"org:{org.id}:retry_test:1",
            organization_id=org.id,
        )
        EmailDeliveryRepository.update_status(db, d2.id, "processing")
        EmailDeliveryRepository.record_failure(
            db,
            d2.id,
            error_code="RATE_LIMIT",
            error_message="Timeout contacting retry@client.com with key re_live_secret_123456",
            retryable=True,
            mark_failed=True,
        )
        assert "[REDACTED_EMAIL]" in d2.last_error_message
        assert "[REDACTED_TOKEN]" in d2.last_error_message
        assert "re_live_secret" not in d2.last_error_message

        with pytest.raises(EmailLedgerTransitionError):
            EmailDeliveryRepository.update_status(db, d2.id, "pending", allow_retry=False, strict=True)
        _, retried = EmailDeliveryRepository.update_status(db, d2.id, "pending", allow_retry=True)
        assert retried is True


def test_delivery_tenant_isolation_pagination_and_tx_ownership(ledger_db):
    with ledger_db() as db:
        org_a, _ = _create_org_and_user(db, name="Tenant A", email="a@tenanta.com")
        org_b, _ = _create_org_and_user(db, name="Tenant B", email="b@tenantb.com")

        da, _ = EmailDeliveryRepository.create_pending_delivery(
            db, recipient_email="r1@tenanta.com", idempotency_key="org:a:1", organization_id=org_a.id
        )
        db.flush()
        db_row, _ = EmailDeliveryRepository.create_pending_delivery(
            db, recipient_email="r2@tenantb.com", idempotency_key="org:b:1", organization_id=org_b.id
        )
        db.commit()

        # Cross-tenant get & list must fail isolation check
        assert EmailDeliveryRepository.get_by_id(db, da.id, organization_id=org_b.id) is None
        assert EmailDeliveryRepository.get_by_id(db, da.id, organization_id=None, require_tenant_scope=True) is None

        list_a = EmailDeliveryRepository.list_deliveries(db, organization_id=org_a.id)
        list_b = EmailDeliveryRepository.list_deliveries(db, organization_id=org_b.id)
        assert [x.id for x in list_a] == [da.id]
        assert [x.id for x in list_b] == [db_row.id]

        # SQL injection-like filter strings are safely parameterized
        assert EmailDeliveryRepository.list_deliveries(db, category="'; DROP TABLE email_deliveries; --") == []

        # Cross-tenant idempotency key collision raises EmailTenantAccessError
        with pytest.raises(EmailTenantAccessError):
            EmailDeliveryRepository.create_pending_delivery(
                db, recipient_email="evil@tenantb.com", idempotency_key="org:a:1", organization_id=org_b.id
            )

        # Low-level repository calls flush only, never commit -> rollback reverts uncommitted insert
        d_uncommitted, _ = EmailDeliveryRepository.create_pending_delivery(
            db, recipient_email="temp@tenanta.com", idempotency_key="org:a:uncommitted", organization_id=org_a.id
        )
        uncommitted_id = d_uncommitted.id
        db.rollback()
        assert EmailDeliveryRepository.get_by_id(db, uncommitted_id) is None


# =========================================================================
# 3. Suppression Repository & Keyed HMAC Privacy Tests
# =========================================================================

def test_suppression_normalization_hmac_and_missing_secret_fail_safe(monkeypatch):
    # Equivalent addresses normalize cleanly to same keyed HMAC
    h1 = compute_email_hmac_hash("  Alice.Smith@Example.COM ")
    h2 = compute_email_hmac_hash("alice.smith@example.com")
    assert h1 == h2
    assert len(h1) == 64

    # Must NOT match plain unsalted SHA-256
    plain_sha = hashlib.sha256(b"alice.smith@example.com").hexdigest()
    assert h1 != plain_sha

    # Different addresses produce distinct hashes
    assert h1 != compute_email_hmac_hash("bob.smith@example.com")

    # Missing or default insecure secret fails closed cleanly
    bad_cfg = Settings.create_isolated(
        SECRET_KEY="development-secret-key-scanly-replace-in-production",
        EMAIL_HASH_SECRET=None,
    )
    with pytest.raises(EmailPrivacyConfigError, match="Email hash secret is not configured"):
        compute_email_hmac_hash("alice@example.com", cfg=bad_cfg)


def test_suppression_categories_idempotency_and_complaint_protection(ledger_db):
    with ledger_db() as db:
        target = "victim@client.com"
        s1, c1 = EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email=target,
            suppression_type="unsubscribe",
            source="user_preference",
            reason_code="digest_opt_out",
        )
        s2, c2 = EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email=target,
            suppression_type="complaint",
            source="resend_webhook",
            provider_event_id="svix_cmp_1",
            reason_code="spam_complaint",
        )
        assert c1 is True and c2 is True
        assert s1.recipient_email == "v***@client.com"  # No plaintext PII in suppression table

        # Repeated suppression insert is idempotent
        s2_dup, c2_dup = EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email="  VICTIM@client.com ",
            suppression_type="complaint",
            source="resend_webhook",
            provider_event_id="svix_cmp_2",
        )
        assert c2_dup is False
        assert s2_dup.id == s2.id

        # Deactivating marketing/digest unsubscribe leaves complaint untouched and active
        EmailSuppressionRepository.deactivate_suppression(
            db, recipient_email=target, suppression_type="unsubscribe"
        )
        assert EmailSuppressionRepository.is_suppressed(db, target, suppression_types=["unsubscribe"]) is False
        assert EmailSuppressionRepository.is_suppressed(db, target, suppression_types=["complaint"]) is True
        assert EmailSuppressionRepository.is_suppressed(db, target) is True

        # Idempotent update on deactivated suppression does NOT silently reactivate unless reactivate=True
        sub_again, _ = EmailSuppressionRepository.add_or_update_suppression(
            db, recipient_email=target, suppression_type="unsubscribe", reactivate=False
        )
        assert sub_again.is_active is False

        # Expired temporary suppression is ignored
        future_past = datetime.now(timezone.utc) - timedelta(minutes=5)
        EmailSuppressionRepository.add_or_update_suppression(
            db,
            recipient_email="soft@client.com",
            suppression_type="soft_bounce",
            expires_at=future_past,
        )
        assert EmailSuppressionRepository.is_suppressed(db, "soft@client.com") is False
        db.commit()


# =========================================================================
# 4. Webhook Event Ledger Repository Tests
# =========================================================================

def test_webhook_event_ledger_idempotency_minimization_and_retries(ledger_db):
    with ledger_db() as db:
        raw_payload = {
            "type": "email.bounced",
            "created_at": "2026-12-09T00:00:00Z",
            "data": {
                "email_id": "re_msg_abc123",
                "to": ["secret-recipient@client.com"],
                "html": "<html><body>Top Secret</body></html>",
                "headers": {"Authorization": "Bearer re_secret_xyz"},
                "bounce": {"type": "Permanent", "subType": "Suppressed", "message": "550 bounce for secret-recipient@client.com"},
            },
        }
        ev1, created1 = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="svix_evt_100",
            event_type="email.bounced",
            provider_message_id="re_msg_abc123",
            payload=raw_payload,
        )
        assert created1 is True
        # Minimized payload must never store raw HTML, Authorization headers, or `to` recipient list
        assert "html" not in ev1.payload
        assert "headers" not in ev1.payload
        assert "to" not in ev1.payload
        assert "secret-recipient@client.com" not in str(ev1.payload)

        # Duplicate provider event returns existing safely
        ev1_dup, created2 = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id="svix_evt_100",
            event_type="email.bounced",
            payload=raw_payload,
        )
        assert created2 is False
        assert ev1_dup.id == ev1.id

        # Same provider_event_id under another provider allowed (provider-scoped uniqueness)
        ev_other, created_other = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="postmark",
            provider_event_id="svix_evt_100",
            event_type="Bounce",
            payload={"type": "Bounce"},
        )
        assert created_other is True and ev_other.id != ev1.id

        # Lookup, retry queue & atomic attempt increment
        found = EmailWebhookEventRepository.find_by_provider_event_id(db, "resend", "svix_evt_100")
        assert found.id == ev1.id
        assert EmailWebhookEventRepository.increment_attempt_count(db, ev1.id) == 1
        EmailWebhookEventRepository.mark_failed(db, ev1.id, error_code="TRANSIENT_DB_LOCK")
        retryable = EmailWebhookEventRepository.find_pending_or_retryable_events(db, provider="resend", max_attempts=3)
        assert [r.id for r in retryable] == [ev1.id]

        EmailWebhookEventRepository.mark_processed(db, ev1.id)
        assert EmailWebhookEventRepository.find_pending_or_retryable_events(db, provider="resend", max_attempts=3) == []
        db.commit()


# =========================================================================
# 5. Migration 020 Schema Parity & Disposable SQLite Alembic Lifecycle
# =========================================================================

def test_alembic_020_offline_postgres_ddl_and_sqlite_upgrade_downgrade(tmp_path, monkeypatch, capsys):
    import app.db.session as session_module

    alembic_ini = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api", "alembic.ini"))
    cfg = AlembicConfig(alembic_ini)

    # 1. Offline PostgreSQL SQL verification (019 -> 020 and downgrade 020 -> 019)
    alembic_command.upgrade(cfg, "019_dodo_webhook_ledger:020_email_delivery_ledger", sql=True)
    pg_ddl = capsys.readouterr().out
    for expected in (
        "CREATE TABLE email_deliveries",
        "CREATE TABLE email_suppressions",
        "CREATE TABLE email_webhook_events",
        "uq_email_deliveries_idempotency_key",
        "uq_email_deliveries_provider_message_id",
        "uq_email_suppressions_email_hash_type",
        "uq_email_webhook_events_provider_event_id",
        "ON DELETE SET NULL",
    ):
        assert expected in pg_ddl

    alembic_command.downgrade(cfg, "020_email_delivery_ledger:019_dodo_webhook_ledger", sql=True)
    pg_down_ddl = capsys.readouterr().out
    assert "DROP TABLE email_webhook_events" in pg_down_ddl
    assert "DROP TABLE email_suppressions" in pg_down_ddl
    assert "DROP TABLE email_deliveries" in pg_down_ddl

    # 2. Disposable SQLite upgrade (019 -> 020) and downgrade (020 -> 019) and re-upgrade
    sqlite_path = tmp_path / "alembic_email2_test.sqlite3"
    sqlite_sync_url = f"sqlite:///{sqlite_path}"
    sqlite_async_url = f"sqlite+aiosqlite:///{sqlite_path}"
    engine = create_engine(sqlite_sync_url)
    # Create pre-020 tables (everything in Base.metadata EXCEPT the 3 new email ledger tables)
    pre020_tables = [
        t for name, t in Base.metadata.tables.items()
        if name not in ("email_deliveries", "email_suppressions", "email_webhook_events")
    ]
    Base.metadata.create_all(bind=engine, tables=pre020_tables)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(128) NOT NULL PRIMARY KEY)"))
        conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('019_dodo_webhook_ledger')"))
    engine.dispose()

    disposable_async_engine = create_async_engine(sqlite_async_url)
    monkeypatch.setattr(session_module, "async_engine", disposable_async_engine)
    monkeypatch.setattr(settings, "DATABASE_URL", sqlite_async_url)
    monkeypatch.setattr(settings, "DATABASE_URL_SYNC", sqlite_sync_url)

    try:
        alembic_command.upgrade(cfg, "020_email_delivery_ledger")

        check_engine = create_engine(sqlite_sync_url)
        insp = inspect(check_engine)
        tables = set(insp.get_table_names())
        assert {"email_deliveries", "email_suppressions", "email_webhook_events"}.issubset(tables)

        deliv_indexes = {i["name"] for i in insp.get_indexes("email_deliveries")}
        assert "ix_email_deliveries_org_created" in deliv_indexes
        assert "ix_email_deliveries_provider_msg" in deliv_indexes
        supp_uqs = {u["name"] for u in insp.get_unique_constraints("email_suppressions")}
        assert "uq_email_suppressions_email_hash_type" in supp_uqs
        wh_uqs = {u["name"] for u in insp.get_unique_constraints("email_webhook_events")}
        assert "uq_email_webhook_events_provider_event_id" in wh_uqs
        check_engine.dispose()

        # Verify clean downgrade back to 019 and re-upgrade to 020
        alembic_command.downgrade(cfg, "019_dodo_webhook_ledger")
        down_engine = create_engine(sqlite_sync_url)
        down_tables = set(inspect(down_engine).get_table_names())
        assert "email_deliveries" not in down_tables
        assert "email_suppressions" not in down_tables
        assert "email_webhook_events" not in down_tables
        down_engine.dispose()

        alembic_command.upgrade(cfg, "020_email_delivery_ledger")
        reup_engine = create_engine(sqlite_sync_url)
        assert {"email_deliveries", "email_suppressions", "email_webhook_events"}.issubset(
            set(inspect(reup_engine).get_table_names())
        )
        reup_engine.dispose()
    finally:
        import asyncio
        import logging
        # Alembic env.py invokes fileConfig(..., disable_existing_loggers=True); re-enable app loggers for sibling tests
        for lg in logging.root.manager.loggerDict.values():
            if isinstance(lg, logging.Logger) and lg.name.startswith("app"):
                lg.disabled = False
        asyncio.run(disposable_async_engine.dispose())
