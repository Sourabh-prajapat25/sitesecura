"""
SiteSecura EMAIL-7 — Real PostgreSQL 16 Concurrency, Migration & Integration Verification Suite.

Executed ONLY when EMAIL7_INFRA_TESTS=1 against disposable local PostgreSQL 16 and Redis 7
containers (`sitesecura_email7_verify`), never against production, staging, or SQLite.
"""
import asyncio
import base64
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time
import uuid

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
import pytest
import resend
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

pytestmark = pytest.mark.skipif(
    os.getenv("EMAIL7_INFRA_TESTS") != "1",
    reason="Set EMAIL7_INFRA_TESTS=1 to run real PostgreSQL 16 & Redis 7 infrastructure tests",
)

PG_BASE = os.getenv(
    "EMAIL7_PG_BASE",
    "postgresql+psycopg2://email7_user:email7_local_verify_pw@127.0.0.1:55432",
)
PG_ASYNC_BASE = os.getenv(
    "EMAIL7_PG_ASYNC_BASE",
    "postgresql+asyncpg://email7_user:email7_local_verify_pw@127.0.0.1:55432",
)
FRESH_DB_URL_SYNC = f"{PG_BASE}/scanly_email7_fresh"
FRESH_DB_URL_ASYNC = f"{PG_ASYNC_BASE}/scanly_email7_fresh"
LEGACY_DB_URL_SYNC = f"{PG_BASE}/scanly_email7_legacy"
LEGACY_DB_URL_ASYNC = f"{PG_ASYNC_BASE}/scanly_email7_legacy"
DOWNGRADE_DB_URL_SYNC = f"{PG_BASE}/scanly_email7_downgrade"
DOWNGRADE_DB_URL_ASYNC = f"{PG_ASYNC_BASE}/scanly_email7_downgrade"

TEST_SECRET_KEY = "email7-verify-secret-key-at-least-32-chars"
TEST_HASH_SECRET = "email7-verify-hmac-secret-32-bytes-minimum"
TEST_WEBHOOK_SECRET = "whsec_ZW1haWw3LXRlc3Qtd2ViaG9vay1zZWNyZXQtdjE="


def _alembic_cfg(async_url: str, sync_url: str) -> Config:
    from app.core.config import settings
    import app.db.session as session_mod

    api_dir = Path(__file__).resolve().parents[1] / "apps" / "api"
    cfg = Config(str(api_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(api_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", sync_url)
    settings.DATABASE_URL = async_url
    settings.DATABASE_URL_SYNC = sync_url
    session_mod.async_engine = create_async_engine(async_url, poolclass=NullPool)
    return cfg


# -------------------------------------------------------------------------
# Multiprocessing worker entrypoints (independent OS processes + PG connections)
# -------------------------------------------------------------------------


def _mp_claim_deliveries(args):
    db_url, worker_idx, delivery_ids_str = args
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))
    from app.repositories.email_ledger import EmailDeliveryRepository

    eng = create_engine(db_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    claimed_ids = []
    try:
        with SessionLocal() as db:
            for d_str in delivery_ids_str:
                res = EmailDeliveryRepository.claim_delivery_for_processing(
                    db,
                    uuid.UUID(d_str),
                    worker_id=f"mp_worker_{worker_idx}",
                    lease_seconds=300,
                )
                if res is not None:
                    _row, tok = res
                    claimed_ids.append((d_str, tok))
                    db.commit()
    finally:
        eng.dispose()
    return claimed_ids


def _mp_claim_webhook_event(args):
    db_url, event_id_str = args
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))
    from app.repositories.email_ledger import EmailWebhookEventRepository

    eng = create_engine(db_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    try:
        with SessionLocal() as db:
            res = EmailWebhookEventRepository.claim_event_for_processing(
                db,
                uuid.UUID(event_id_str),
                lease_seconds=180,
                max_attempts=5,
            )
            db.commit()
            return res is not None
    finally:
        eng.dispose()


def _mp_record_incident_probe(args):
    db_url, site_id_str, mon_id_str, scan_id_str = args
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))
    from app.core.config import settings
    from app.models.scan import Scan
    from app.models.website import Monitoring, Website
    from app.services.monitoring_incident_service import record_availability_probe_result

    settings.MONITORING_DOWN_CONFIRMATION_THRESHOLD = 1
    eng = create_engine(db_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    try:
        with SessionLocal() as db:
            site = db.get(Website, uuid.UUID(site_id_str))
            mon = db.get(Monitoring, uuid.UUID(mon_id_str))
            scan = db.get(Scan, uuid.UUID(scan_id_str))
            inc = record_availability_probe_result(
                db,
                website=site,
                mon=mon,
                scan=scan,
                confirmation_threshold=1,
                dispatch_emails=False,
            )
            return str(inc.id) if inc else None
    finally:
        eng.dispose()


# =========================================================================
# A2 & A3: Real PG16 Legacy 020 -> 021 Upgrade & Downgrade Data Audit
# =========================================================================


def test_a2_pg16_legacy_020_to_021_upgrade_preserves_all_records():
    cfg = _alembic_cfg(LEGACY_DB_URL_ASYNC, LEGACY_DB_URL_SYNC)
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "020_email_delivery_ledger")

    eng = create_engine(LEGACY_DB_URL_SYNC)
    tag = uuid.uuid4().hex[:8]
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    site_id = uuid.uuid4()
    mon_id = uuid.uuid4()
    tck_id = uuid.uuid4()
    mem_id = uuid.uuid4()
    deliv_id = uuid.uuid4()
    sup_id = uuid.uuid4()
    evt_id = uuid.uuid4()

    with eng.begin() as conn:
        conn.execute(
            text("INSERT INTO organizations (id, name, type) VALUES (:id, 'Legacy PG Org', 'agency')"),
            {"id": org_id},
        )
        conn.execute(
            text("INSERT INTO users (id, firebase_uid, email, name, role, organization_id, is_active) VALUES (:id, :fuid, :em, 'Legacy User', 'agency', :oid, true)"),
            {"id": user_id, "fuid": f"pg_leg_{tag}", "em": f"legacy_{tag}@pg.com", "oid": org_id},
        )
        conn.execute(
            text("INSERT INTO organization_members (id, organization_id, user_id, role) VALUES (:id, :oid, :uid, 'owner')"),
            {"id": mem_id, "oid": org_id, "uid": user_id},
        )
        conn.execute(
            text("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled) VALUES (:id, :oid, 'Leg Site', :dom, :dom, 'active', true)"),
            {"id": site_id, "oid": org_id, "dom": f"legpg_{tag}.com"},
        )
        conn.execute(
            text("INSERT INTO monitoring (id, organization_id, website_id, enabled, frequency, status, execution_state, retry_count) VALUES (:id, :oid, :wid, true, 'daily', 'active', 'idle', 0)"),
            {"id": mon_id, "oid": org_id, "wid": site_id},
        )
        conn.execute(
            text("INSERT INTO support_tickets (id, user_id, organization_id, subject, message, status, priority) VALUES (:id, :uid, :oid, 'Legacy PG Ticket', 'Help needed pre-021', 'open', 'high')"),
            {"id": tck_id, "uid": user_id, "oid": org_id},
        )
        conn.execute(
            text("INSERT INTO email_deliveries (id, organization_id, user_id, recipient_email, recipient_hash, provider, idempotency_key, template_id, category, status, attempt_count, is_retryable_failure) VALUES (:id, :oid, :uid, :em, :rh, 'resend', :ik, 'welcome', 'authentication', 'delivered', 1, false)"),
            {"id": deliv_id, "oid": org_id, "uid": user_id, "em": f"legacy_{tag}@pg.com", "rh": f"hash_{tag}", "ik": f"idem_{tag}"},
        )
        conn.execute(
            text("INSERT INTO email_suppressions (id, email_hash, suppression_type, source, provider, is_active) VALUES (:id, :sh, 'hard_bounce', 'webhook', 'resend', true)"),
            {"id": sup_id, "sh": f"hash_sup_{tag}"},
        )
        conn.execute(
            text("INSERT INTO email_webhook_events (id, provider, provider_event_id, event_type, processing_status, received_at, attempt_count, payload_hash) VALUES (:id, 'resend', :peid, 'email.delivered', 'processed', now(), 1, 'legacy_hash_020')"),
            {"id": evt_id, "peid": f"svix_leg_{tag}"},
        )

    command.upgrade(cfg, "021_email6_incidents_invites_support")

    with eng.connect() as conn:
        mon_row = conn.execute(
            text("SELECT availability_status, consecutive_down_count FROM monitoring WHERE id = :id"),
            {"id": mon_id},
        ).fetchone()
        assert mon_row.availability_status == "unknown"
        assert mon_row.consecutive_down_count == 0
        assert conn.execute(text("SELECT COUNT(*) FROM organization_members WHERE id = :id"), {"id": mem_id}).scalar() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM organization_invitations")).scalar() == 0
        assert conn.execute(text("SELECT COUNT(*) FROM monitoring_incidents")).scalar() == 0
        assert conn.execute(text("SELECT subject FROM support_tickets WHERE id = :id"), {"id": tck_id}).scalar() == "Legacy PG Ticket"
        assert conn.execute(text("SELECT status FROM email_deliveries WHERE id = :id"), {"id": deliv_id}).scalar() == "delivered"
        assert conn.execute(text("SELECT suppression_type FROM email_suppressions WHERE id = :id"), {"id": sup_id}).scalar() == "hard_bounce"
        assert conn.execute(text("SELECT processing_status FROM email_webhook_events WHERE id = :id"), {"id": evt_id}).scalar() == "processed"
    eng.dispose()


def test_a3_pg16_downgrade_audit_destroys_only_021_tables():
    cfg = _alembic_cfg(DOWNGRADE_DB_URL_ASYNC, DOWNGRADE_DB_URL_SYNC)
    command.upgrade(cfg, "021_email6_incidents_invites_support")
    eng = create_engine(DOWNGRADE_DB_URL_SYNC)
    now = datetime.now(timezone.utc)
    tck_id = uuid.uuid4()
    org_id = uuid.uuid4()
    with eng.begin() as conn:
        conn.execute(text("INSERT INTO organizations (id, name, type) VALUES (:id, 'Down Org', 'personal')"), {"id": org_id})
        conn.execute(
            text("INSERT INTO support_tickets (id, organization_id, subject, message, status, priority) VALUES (:id, :oid, 'Pre-021 Survives', 'Body', 'open', 'normal')"),
            {"id": tck_id, "oid": org_id},
        )
        conn.execute(
            text("INSERT INTO support_ticket_messages (id, ticket_id, author_type, visibility, body) VALUES (:id, :tid, 'staff', 'public', '021 Reply Will Be Lost on Downgrade')"),
            {"id": uuid.uuid4(), "tid": tck_id},
        )

    command.downgrade(cfg, "020_email_delivery_ledger")
    insp = inspect(eng)
    tables = set(insp.get_table_names())
    assert "monitoring_incidents" not in tables
    assert "organization_invitations" not in tables
    assert "support_ticket_messages" not in tables
    with eng.connect() as conn:
        assert conn.execute(text("SELECT COUNT(*) FROM support_tickets WHERE id = :id"), {"id": tck_id}).scalar() == 1
    command.upgrade(cfg, "021_email6_incidents_invites_support")
    assert "monitoring_incidents" in set(inspect(eng).get_table_names())
    eng.dispose()


# =========================================================================
# B1..B5: Real PostgreSQL 16 Concurrency Tests (Multi-Process / Async)
# =========================================================================


def test_b1_pg16_email_delivery_multiprocess_skip_locked_and_lease_recovery():
    from app.core.config import settings
    from app.models.email import EmailDelivery
    from app.repositories.email_ledger import EmailDeliveryRepository

    settings.EMAIL_HASH_SECRET = TEST_HASH_SECRET
    eng = create_engine(FRESH_DB_URL_SYNC, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)

    delivery_ids = []
    with SessionLocal() as db:
        for i in range(20):
            d, _created = EmailDeliveryRepository.create_pending_delivery(
                db,
                recipient_email=f"user{i}@pgtest.com",
                idempotency_key=f"b1-mp-{uuid.uuid4().hex}-{i}",
                category="transactional",
                template_id="welcome",
            )
            delivery_ids.append(str(d.id))
        db.commit()

    # 8 independent OS worker processes racing simultaneously via SKIP LOCKED
    with ProcessPoolExecutor(max_workers=8) as pool:
        results = list(
            pool.map(
                _mp_claim_deliveries,
                [(FRESH_DB_URL_SYNC, w, delivery_ids) for w in range(8)],
            )
        )

    all_claims = [cid for worker_claims in results for cid, _tok in worker_claims]
    assert len(all_claims) == 20
    assert len(set(all_claims)) == 20  # Zero duplicate claims across 8 processes!

    # Simulate crashed worker holding an expired lease on first delivery
    stale_id_str, stale_token = next(iter(worker_claims for worker_claims in results if worker_claims))[0]
    stale_uuid = uuid.UUID(stale_id_str)
    with SessionLocal() as db:
        row = db.get(EmailDelivery, stale_uuid)
        row.updated_at = datetime.now(timezone.utc) - timedelta(seconds=600)
        db.commit()

    with SessionLocal() as db:
        reclaimed = EmailDeliveryRepository.claim_delivery_for_processing(
            db,
            stale_uuid,
            worker_id="recovery_worker",
            lease_seconds=300,
        )
        assert reclaimed is not None
        new_row, new_token = reclaimed
        assert new_token != stale_token
        db.commit()

    # Stale worker fencing check rejects stale token & accepts fresh token
    with SessionLocal() as db:
        fresh = db.get(EmailDelivery, stale_uuid)
        assert EmailDeliveryRepository.verify_claim_token(fresh, stale_token) is False
        assert EmailDeliveryRepository.verify_claim_token(fresh, new_token) is True
        EmailDeliveryRepository.record_provider_acceptance(db, fresh.id, provider_message_id=f"re_{uuid.uuid4().hex[:12]}")
        db.commit()

        # Reclaiming terminal 'sent' delivery returns None
        assert EmailDeliveryRepository.claim_delivery_for_processing(db, fresh.id) is None
    eng.dispose()


def test_b2_pg16_webhook_event_concurrent_claims_and_idempotency():
    from app.repositories.email_ledger import EmailWebhookEventRepository

    eng = create_engine(FRESH_DB_URL_SYNC, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)

    svix_id = f"msg_b2_{uuid.uuid4().hex}"
    with SessionLocal() as db:
        evt, created1 = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id=svix_id,
            event_type="email.bounced",
            payload={"type": "email.bounced", "data": {"email_id": "msg_123"}},
        )
        evt2, created2 = EmailWebhookEventRepository.insert_event_idempotently(
            db,
            provider="resend",
            provider_event_id=svix_id,
            event_type="email.bounced",
            payload={"type": "email.bounced", "data": {"email_id": "msg_123"}},
        )
        assert created1 is True and created2 is False and evt.id == evt2.id
        event_id_str = str(evt.id)
        db.commit()

    with ProcessPoolExecutor(max_workers=6) as pool:
        outcomes = list(pool.map(_mp_claim_webhook_event, [(FRESH_DB_URL_SYNC, event_id_str)] * 6))
    assert sum(1 for o in outcomes if o) == 1
    eng.dispose()


def test_b3_pg16_monitoring_incident_partial_index_and_concurrency():
    from app.models.scan import Scan
    from app.models.user import Organization
    from app.models.website import Monitoring, MonitoringIncident, Website
    from app.services.monitoring_incident_service import record_availability_probe_result

    eng = create_engine(FRESH_DB_URL_SYNC, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)

    with SessionLocal() as db:
        org = Organization(id=uuid.uuid4(), name="PG Mon Org", type="personal")
        db.add(org)
        db.flush()
        site = Website(
            id=uuid.uuid4(),
            organization_id=org.id,
            name="PG Site",
            domain=f"pg-{uuid.uuid4().hex[:6]}.com",
            normalized_domain=f"pg-{uuid.uuid4().hex[:6]}.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        db.flush()
        mon = Monitoring(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            enabled=True,
            status="active",
            frequency="daily",
        )
        down_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={"availability_probe": {"ssrf_rejected": False, "http_available": False, "https_available": False}},
        )
        up_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={"availability_probe": {"ssrf_rejected": False, "http_available": True, "https_available": True, "https_status": 200}},
        )
        db.add_all([mon, down_scan, up_scan])
        db.commit()
        site_id_s, mon_id_s, down_id_s, up_id_s = str(site.id), str(mon.id), str(down_scan.id), str(up_scan.id)

    # 6 OS processes racing to open an incident on PostgreSQL 16
    with ProcessPoolExecutor(max_workers=6) as pool:
        inc_ids = list(
            pool.map(
                _mp_record_incident_probe,
                [(FRESH_DB_URL_SYNC, site_id_s, mon_id_s, down_id_s)] * 6,
            )
        )
    assert len({x for x in inc_ids if x}) == 1

    with SessionLocal() as db:
        open_count = db.query(MonitoringIncident).filter(
            MonitoringIncident.website_id == uuid.UUID(site_id_s),
            MonitoringIncident.status == "open",
        ).count()
        assert open_count == 1

        # Recovery transitions open -> recovered; subsequent outage creates a new 2nd incident
        site_obj = db.get(Website, uuid.UUID(site_id_s))
        mon_obj = db.get(Monitoring, uuid.UUID(mon_id_s))
        up_obj = db.get(Scan, uuid.UUID(up_id_s))
        down_obj = db.get(Scan, uuid.UUID(down_id_s))

        rec = record_availability_probe_result(
            db, website=site_obj, mon=mon_obj, scan=up_obj, confirmation_threshold=1, dispatch_emails=False
        )
        assert rec.status == "recovered"

        inc2 = record_availability_probe_result(
            db, website=site_obj, mon=mon_obj, scan=down_obj, confirmation_threshold=1, dispatch_emails=False
        )
        assert inc2.id != rec.id and inc2.status == "open"
    eng.dispose()


def test_b4_pg16_invitation_concurrent_acceptance_partial_index_and_crash_recovery():
    from app.core.config import settings
    from app.models.billing import Subscription
    from app.models.email import EmailDelivery
    from app.models.user import Organization, OrganizationInvitation, OrganizationMember, User
    from app.repositories.email_ledger import EmailDeliveryRepository
    from app.services.agency_invitation_service import (
        accept_organization_invitation,
        dispatch_invitation_email_after_commit,
        generate_invitation_token_pair,
        unseal_invitation_token,
    )
    from app.services.email_providers import FakeEmailProvider, set_email_provider
    from app.tasks.email_tasks import _execute_claimed_delivery

    settings.SECRET_KEY = TEST_SECRET_KEY
    settings.EMAIL_HASH_SECRET = TEST_HASH_SECRET
    fake = FakeEmailProvider()
    set_email_provider(fake)

    sync_eng = create_engine(FRESH_DB_URL_SYNC, pool_pre_ping=True)
    SyncLocal = sessionmaker(bind=sync_eng, autoflush=False, expire_on_commit=False)
    async_eng = create_async_engine(FRESH_DB_URL_ASYNC, pool_pre_ping=True)
    AsyncLocal = async_sessionmaker(bind=async_eng, class_=AsyncSession, expire_on_commit=False)

    invited_email = f"race_{uuid.uuid4().hex[:8]}@pgtest.com"
    raw_token, tok_hash = generate_invitation_token_pair()
    with SyncLocal() as db:
        owner = User(
            id=uuid.uuid4(),
            firebase_uid=f"own_{uuid.uuid4().hex[:8]}",
            email=f"own_{uuid.uuid4().hex[:8]}@pgtest.com",
            role="pro",
            is_active=True,
        )
        db.add(owner)
        db.flush()
        org = Organization(id=uuid.uuid4(), name="Race Org", type="personal", owner_id=owner.id)
        db.add(org)
        db.flush()
        owner.organization_id = org.id
        db.add(OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=owner.id, role="owner"))
        db.add(Subscription(id=uuid.uuid4(), organization_id=org.id, plan="pro", status="active"))
        inv = OrganizationInvitation(
            id=uuid.uuid4(),
            organization_id=org.id,
            invited_email=invited_email,
            role="member",
            token_hash=tok_hash,
            status="pending",
            invited_by_user_id=owner.id,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=72),
        )
        db.add(inv)
        db.commit()
        org_id, inv_id = org.id, inv.id

        # Partial unique index rejects duplicate pending invitation on PostgreSQL
        with pytest.raises(IntegrityError):
            db.add(
                OrganizationInvitation(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    invited_email=invited_email,
                    role="viewer",
                    token_hash=f"dup_{uuid.uuid4().hex}",
                    status="pending",
                    expires_at=datetime.now(timezone.utc) + timedelta(hours=72),
                )
            )
            db.commit()
        db.rollback()

    # Workflow E: Dispatch sealed token, verify tamper detection & crash recovery before scrubbing
    from unittest.mock import patch
    with (
        patch("app.services.agency_invitation_service.get_sync_db", side_effect=lambda: SyncLocal()),
        patch("app.tasks.email_tasks.process_email_delivery_task.apply_async"),
    ):
        with SyncLocal() as db:
            inv_row = db.get(OrganizationInvitation, inv_id)
        dispatch_invitation_email_after_commit(
            invitation=inv_row,
            organization_name="Race Org",
            inviter_name="Owner",
            raw_token=raw_token,
        )

    with SyncLocal() as db:
        deliv = db.query(EmailDelivery).filter(EmailDelivery.idempotency_key.contains(str(inv_id))).one()
        sealed = deliv.metadata_json["dispatch_payload"]["template_context"]["sealed_invite_token"]
        # Tampered ciphertext rejected loudly
        tampered = sealed[:-4] + ("AAAA" if not sealed.endswith("AAAA") else "BBBB")
        with pytest.raises(Exception):
            unseal_invitation_token(tampered)
        # Simulate worker crash during processing (expired lease) BEFORE sending
        deliv.status = "processing"
        deliv.updated_at = datetime.now(timezone.utc) - timedelta(seconds=600)
        db.commit()
        deliv_id = deliv.id

    # Recovery finds expired processing lease cleanly and executes delivery
    with SyncLocal() as db:
        recoverable = EmailDeliveryRepository.find_recoverable_deliveries(db, lease_seconds=300)
        assert any(r.id == deliv_id for r in recoverable)

    res_task = _execute_claimed_delivery(
        delivery_id=deliv_id,
        task_retries=0,
        max_retries=3,
        worker_id="pg_recovered_worker",
        session_factory=SyncLocal,
    )
    assert res_task["status"] == "sent"
    assert any(f"token={raw_token}" in m.html_body for m in fake.sent_messages)

    with SyncLocal() as db:
        refreshed_d = db.get(EmailDelivery, deliv_id)
        tc_after = refreshed_d.metadata_json["dispatch_payload"]["template_context"]
        assert "sealed_invite_token" not in tc_after and "accept_url" not in tc_after

    # Verify revoked invitation queued BEFORE worker runs is cancelled pre-send cleanly
    raw_rev_tok, rev_hash = generate_invitation_token_pair()
    with SyncLocal() as db:
        rev_inv = OrganizationInvitation(
            id=uuid.uuid4(),
            organization_id=org_id,
            invited_email=f"rev_{uuid.uuid4().hex[:6]}@pgtest.com",
            role="viewer",
            token_hash=rev_hash,
            status="pending",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=72),
        )
        db.add(rev_inv)
        db.commit()
        rev_inv_id = rev_inv.id

    with (
        patch("app.services.agency_invitation_service.get_sync_db", side_effect=lambda: SyncLocal()),
        patch("app.tasks.email_tasks.process_email_delivery_task.apply_async"),
    ):
        dispatch_invitation_email_after_commit(
            invitation=rev_inv,
            organization_name="Race Org",
            inviter_name="Owner",
            raw_token=raw_rev_tok,
        )

    with SyncLocal() as db:
        r_inv = db.get(OrganizationInvitation, rev_inv_id)
        r_inv.status = "revoked"
        db.commit()
        rev_deliv = db.query(EmailDelivery).filter(EmailDelivery.idempotency_key.contains(str(rev_inv_id))).one()
        rev_deliv_id = rev_deliv.id

    sent_before = len(fake.sent_messages)
    res_cancel = _execute_claimed_delivery(
        delivery_id=rev_deliv_id,
        task_retries=0,
        max_retries=3,
        worker_id="pg_worker_cancel",
        session_factory=SyncLocal,
    )
    assert res_cancel["status"] == "cancelled_inactive_invitation"
    assert len(fake.sent_messages) == sent_before

    # Concurrent asyncio acceptance race against real PostgreSQL 16: only ONE wins, 5 fail with 409!
    async def _race_accept():
        tok_payload = {
            "uid": f"uid_{invited_email}",
            "email": invited_email,
            "name": "Race Accepter",
            "email_verified": True,
        }

        async def _attempt():
            async with AsyncLocal() as adb:
                try:
                    inv_r, _org_r, mem_r, _u_r = await accept_organization_invitation(
                        adb,
                        raw_token=raw_token,
                        token_data=tok_payload,
                    )
                    await adb.commit()
                    return ("ok", str(mem_r.id))
                except Exception as exc:
                    await adb.rollback()
                    return ("err", getattr(exc, "status_code", type(exc).__name__))

        return await asyncio.gather(*[_attempt() for _ in range(6)])

    race_outcomes = asyncio.run(_race_accept())
    assert sum(1 for k, _ in race_outcomes if k == "ok") == 1
    assert sum(1 for k, v in race_outcomes if k == "err" and v in (409, "IntegrityError")) == 5

    asyncio.run(async_eng.dispose())
    set_email_provider(None)
    sync_eng.dispose()


def test_b5_and_f_pg16_signed_webhook_suppression_and_support_visibility():
    from app.api.v1 import admin as admin_mod
    from app.api.v1 import cms as cms_mod
    from app.api.v1 import emails as emails_mod
    from app.core.authorization import AuthContext, require_admin
    from app.core.config import settings
    from app.core.security import get_current_user_token
    from app.db.session import get_db
    from app.models.cms import SupportTicket
    from app.models.email import EmailDelivery
    from app.models.user import Organization, User
    from app.repositories.email_ledger import (
        EmailDeliveryRepository,
        EmailSuppressionRepository,
        EmailWebhookEventRepository,
    )
    from app.services.email_webhook_service import process_email_webhook_event
    from app.services.support_conversation_service import (
        create_admin_ticket_message,
        create_customer_ticket_reply,
        get_customer_ticket_with_public_messages,
    )

    settings.EMAIL_HASH_SECRET = TEST_HASH_SECRET
    settings.RESEND_WEBHOOK_SECRET = TEST_WEBHOOK_SECRET
    settings.REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:56379/0")

    sync_eng = create_engine(FRESH_DB_URL_SYNC, pool_pre_ping=True)
    SyncLocal = sessionmaker(bind=sync_eng, autoflush=False, expire_on_commit=False)
    async_eng = create_async_engine(FRESH_DB_URL_ASYNC, pool_pre_ping=True)
    AsyncLocal = async_sessionmaker(bind=async_eng, class_=AsyncSession, expire_on_commit=False)

    # Create a sent delivery matching a signed webhook provider_message_id
    prov_msg_id = f"email_msg_{uuid.uuid4().hex[:12]}"
    bounced_recipient = f"bounce_{uuid.uuid4().hex[:8]}@pgtest.com"
    with SyncLocal() as db:
        d, _ = EmailDeliveryRepository.create_pending_delivery(
            db,
            recipient_email=bounced_recipient,
            idempotency_key=f"f-webhook-{uuid.uuid4().hex}",
            category="monitoring",
            template_id="downtime",
        )
        EmailDeliveryRepository.record_provider_acceptance(db, d.id, provider_message_id=prov_msg_id)

        cust = User(id=uuid.uuid4(), firebase_uid=f"c_{uuid.uuid4().hex[:8]}", email=f"cust_{uuid.uuid4().hex[:6]}@pgtest.com", role="pro", is_active=True)
        staff = User(id=uuid.uuid4(), firebase_uid=f"s_{uuid.uuid4().hex[:8]}", email=f"staff_{uuid.uuid4().hex[:6]}@pgtest.com", role="admin", is_active=True)
        db.add_all([cust, staff])
        db.flush()
        org = Organization(id=uuid.uuid4(), name="Support Race Org", type="personal", owner_id=cust.id)
        db.add(org)
        db.flush()
        cust.organization_id = org.id
        tck = SupportTicket(id=uuid.uuid4(), user_id=cust.id, organization_id=org.id, subject="PG Concurrent Support", message="Root question", status="open", priority="normal")
        db.add(tck)
        db.commit()
        delivery_id = d.id
        tck_id = tck.id

    # B5: Concurrent customer + staff public & internal replies never overwrite one another and isolate internal notes
    async def _concurrent_support_replies():
        async def _cust_reply(idx: int):
            async with AsyncLocal() as adb:
                await create_customer_ticket_reply(adb, ticket_id=tck_id, user=cust, org=org, body_text=f"Customer msg {idx}")
                await adb.commit()

        async def _staff_reply(vis: str, body: str):
            async with AsyncLocal() as adb:
                await create_admin_ticket_message(adb, admin_user=staff, ticket_id=tck_id, body_text=body, visibility=vis)
                await adb.commit()

        await asyncio.gather(
            _cust_reply(1),
            _cust_reply(2),
            _staff_reply("internal", "CONFIDENTIAL_STAFF_ONLY"),
            _staff_reply("public", "Public staff answer"),
        )
        async with AsyncLocal() as adb:
            _t, pub_msgs = await get_customer_ticket_with_public_messages(adb, ticket_id=tck_id, user=cust, org=org)
            return pub_msgs

    pub_msgs = asyncio.run(_concurrent_support_replies())
    assert len(pub_msgs) == 3
    assert all("CONFIDENTIAL_STAFF_ONLY" not in m.body for m in pub_msgs)

    # F: Signed Resend webhook ingestion + processing on PG16
    payload = {
        "type": "email.bounced",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data": {
            "email_id": prov_msg_id,
            "to": [bounced_recipient],
            "bounce": {"subType": "General", "type": "Permanent", "message": "User unknown"},
        },
    }
    raw_bytes = json.dumps(payload).encode("utf-8")
    svix_id = f"msg_wh_{uuid.uuid4().hex[:12]}"
    ts_str = str(int(time.time()))
    decoded_secret = base64.b64decode(TEST_WEBHOOK_SECRET[6:])
    signed_content = f"{svix_id}.{ts_str}.{raw_bytes.decode('utf-8')}".encode("utf-8")
    sig = f"v1,{resend.Webhooks._generate_signature(decoded_secret, signed_content)}"
    headers = {
        "svix-id": svix_id,
        "svix-timestamp": ts_str,
        "svix-signature": sig,
        "content-type": "application/json",
    }

    from unittest.mock import patch
    app = FastAPI()
    app.include_router(emails_mod.router, prefix="/api/v1")

    with (
        patch("app.api.v1.emails.get_sync_db", side_effect=lambda: SyncLocal()),
        patch("app.tasks.email_tasks.process_email_webhook_event_task.apply_async"),
        TestClient(app) as client,
    ):
        bad_headers = dict(headers, **{"svix-signature": "v1,invalid_sig=="})
        assert client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=bad_headers).status_code in (400, 401, 403)

        r_ok = client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=headers)
        assert r_ok.status_code == 200

        r_dup = client.post("/api/v1/emails/webhooks/resend", content=raw_bytes, headers=headers)
        assert r_dup.status_code == 200
        assert r_dup.json().get("duplicate") is True

    with SyncLocal() as db:
        evt = EmailWebhookEventRepository.find_by_provider_event_id(db, "resend", svix_id)
        assert evt is not None
        res_proc = process_email_webhook_event(db, evt.id)
        db.commit()
        assert res_proc["status"] in ("processed", "ignored")

        updated_deliv = db.get(EmailDelivery, delivery_id)
        assert updated_deliv.status == "bounced"
        assert EmailSuppressionRepository.is_suppressed(db, bounced_recipient) is True

    asyncio.run(async_eng.dispose())
    sync_eng.dispose()
