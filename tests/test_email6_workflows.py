"""
SiteSecura EMAIL-6 — Availability Incident Lifecycle, Secure Tokenized Team Invitations
& Support Conversation System Verification Suite.

All external email sends are isolated via FakeEmailProvider and mock Celery tasks.
"""
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.api.v1 import admin as admin_router_mod
from app.api.v1 import agency as agency_router_mod
from app.api.v1 import cms as cms_router_mod
from app.api.v1 import websites as websites_router_mod
from app.core.authorization import AuthContext, get_current_auth_context, require_admin
from app.core.config import settings
from app.core.security import get_current_user_token
from app.db.base import Base
from app.db.session import get_db
import app.models  # noqa: F401
from app.models.billing import Subscription
from app.models.cms import SupportTicket, SupportTicketMessage
from app.models.email import EmailDelivery
from app.models.scan import Scan, ScanCheck
from app.models.user import Organization, OrganizationInvitation, OrganizationMember, User
from app.models.website import Monitoring, MonitoringIncident, Website
from app.services.agency_invitation_service import (
    hash_invitation_token,
    unseal_invitation_token,
)
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.email_templates import (
    REGISTERED_EMAIL_TEMPLATES,
    render_monitoring_recovery_alert,
    render_support_ticket_public_reply_email,
    render_team_invitation_email,
)
from app.services.monitoring_incident_service import (
    evaluate_scan_availability,
    record_availability_probe_result,
)


TEST_EMAIL_HASH_SECRET = "email6-test-hmac-secret-32bytes-minimum-safe"


@pytest.fixture(autouse=True)
def _isolated_email6_env(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_HASH_SECRET", TEST_EMAIL_HASH_SECRET)
    monkeypatch.setattr(settings, "EMAIL_REPLY_TO", "support@sitesecura.com")
    monkeypatch.setattr(settings, "EMAIL_SUPPORT_INBOX", "inbox@sitesecura.com")
    monkeypatch.setattr(settings, "NEXT_PUBLIC_APP_URL", "https://sitesecura.com")
    monkeypatch.setattr(settings, "MONITORING_DOWN_CONFIRMATION_THRESHOLD", 2)
    monkeypatch.setattr(settings, "TEAM_INVITATION_EXPIRY_HOURS", 72)
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)


@pytest.fixture()
def shared_sqlite_factories(tmp_path):
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    db_file = tmp_path / "email6_workflows.db"
    sync_url = f"sqlite:///{db_file}"
    async_url = f"sqlite+aiosqlite:///{db_file}"

    sync_engine = create_engine(sync_url, connect_args={"check_same_thread": False})

    @event.listens_for(sync_engine, "connect")
    def _enable_sync_fk(dbapi_conn, _conn_record):
        dbapi_conn.isolation_level = None
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    @event.listens_for(sync_engine, "begin")
    def _emit_sync_begin(conn):
        conn.exec_driver_sql("BEGIN")

    Base.metadata.create_all(bind=sync_engine)
    SyncLocal = sessionmaker(bind=sync_engine, autoflush=False, expire_on_commit=False)

    async_engine = create_async_engine(async_url, connect_args={"check_same_thread": False})

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_async_fk(dbapi_conn, _conn_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    AsyncLocal = async_sessionmaker(bind=async_engine, class_=AsyncSession, expire_on_commit=False)

    yield SyncLocal, AsyncLocal

    asyncio.run(async_engine.dispose())
    sync_engine.dispose()


def _seed_org_user_site(
    db,
    *,
    plan: str = "pro",
    org_role: str = "owner",
    email: str = "owner@example.com",
    domain: str = "app.example.com",
    monitoring_enabled: bool = True,
):
    org = Organization(id=uuid.uuid4(), name="Acme Sec Org", type="agency" if plan == "agency" else "personal")
    db.add(org)
    db.flush()

    user = User(
        id=uuid.uuid4(),
        firebase_uid=f"uid_{uuid.uuid4().hex[:8]}",
        email=email,
        name="Owner User",
        role=plan,
        organization_id=org.id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    org.owner_id = user.id

    member = OrganizationMember(
        id=uuid.uuid4(),
        organization_id=org.id,
        user_id=user.id,
        role=org_role,
    )
    db.add(member)

    sub = Subscription(
        id=uuid.uuid4(),
        organization_id=org.id,
        plan=plan,
        status="active",
        billing_interval="month",
    )
    db.add(sub)

    site = Website(
        id=uuid.uuid4(),
        organization_id=org.id,
        name="Primary App",
        domain=domain,
        normalized_domain=domain,
        status="active",
        monitoring_enabled=monitoring_enabled,
        monitoring_frequency="daily",
    )
    db.add(site)
    db.flush()

    mon = Monitoring(
        id=uuid.uuid4(),
        organization_id=org.id,
        website_id=site.id,
        enabled=monitoring_enabled,
        status="active" if monitoring_enabled else "paused",
        frequency="daily",
    )
    db.add(mon)
    db.commit()
    return org, user, member, site, mon


# =========================================================================
# 0. Alembic Migration 021 & Schema Compatibility
# =========================================================================


def test_alembic_021_upgrade_downgrade_and_postgres_ddl(tmp_path, monkeypatch, capsys):
    from sqlalchemy.ext.asyncio import create_async_engine
    import app.db.session as session_mod

    api_dir = Path(__file__).resolve().parents[1] / "apps" / "api"
    alembic_ini = api_dir / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(api_dir / "alembic"))

    db_path = tmp_path / "alembic_021.db"
    db_url = f"sqlite:///{db_path}"
    async_db_url = f"sqlite+aiosqlite:///{db_path}"
    cfg.set_main_option("sqlalchemy.url", db_url)
    monkeypatch.setattr(settings, "DATABASE_URL", async_db_url)
    monkeypatch.setattr(settings, "DATABASE_URL_SYNC", db_url)
    monkeypatch.setenv("DATABASE_URL_SYNC", db_url)

    sqlite_async = create_async_engine(async_db_url)
    monkeypatch.setattr(session_mod, "async_engine", sqlite_async)
    engine = create_engine(db_url)
    try:
        # Build base pre-021 tables (migrations 001..003 use PG-only ALTER constraints),
        # remove 021 tables/columns to simulate an exact 020 database, then test real Alembic 020 <-> 021.
        Base.metadata.create_all(bind=engine)
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS support_ticket_messages"))
            conn.execute(text("DROP TABLE IF EXISTS organization_invitations"))
            conn.execute(text("DROP TABLE IF EXISTS monitoring_incidents"))
            # Recreate pre-021 monitoring table without availability_status / consecutive_down_count
            conn.execute(text("DROP TABLE IF EXISTS monitoring"))
            conn.execute(
                text(
                    """
                    CREATE TABLE monitoring (
                        id CHAR(32) PRIMARY KEY,
                        organization_id CHAR(32) REFERENCES organizations(id) ON DELETE CASCADE,
                        website_id CHAR(32) NOT NULL UNIQUE REFERENCES websites(id) ON DELETE CASCADE,
                        enabled BOOLEAN NOT NULL DEFAULT 1,
                        frequency VARCHAR(50) NOT NULL DEFAULT 'weekly',
                        status VARCHAR(50) NOT NULL DEFAULT 'active',
                        last_scan_id CHAR(32),
                        last_run_at DATETIME,
                        next_run_at DATETIME,
                        last_success_at DATETIME,
                        last_failure_at DATETIME,
                        last_error TEXT,
                        execution_state VARCHAR(50) NOT NULL DEFAULT 'idle',
                        last_dispatched_at DATETIME,
                        last_scan_started_at DATETIME,
                        current_execution_id CHAR(32),
                        retry_count INTEGER NOT NULL DEFAULT 0,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                    )
                    """
                )
            )
            org_id = uuid.uuid4().hex
            user_id = uuid.uuid4().hex
            site_id = uuid.uuid4().hex
            mon_id = uuid.uuid4().hex
            tck_id = uuid.uuid4().hex
            conn.execute(
                text("INSERT INTO organizations (id, name, type) VALUES (:id, 'Legacy Org', 'personal')"),
                {"id": org_id},
            )
            conn.execute(
                text("INSERT INTO users (id, firebase_uid, email, role, is_active) VALUES (:id, 'leg_uid', 'leg@example.com', 'free', 1)"),
                {"id": user_id},
            )
            conn.execute(
                text("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled) VALUES (:id, :oid, 'Leg', 'leg.com', 'leg.com', 'active', 1)"),
                {"id": site_id, "oid": org_id},
            )
            conn.execute(
                text("INSERT INTO monitoring (id, organization_id, website_id, enabled, frequency, status, execution_state, retry_count) VALUES (:id, :oid, :wid, 1, 'daily', 'active', 'idle', 0)"),
                {"id": mon_id, "oid": org_id, "wid": site_id},
            )
            conn.execute(
                text("INSERT INTO support_tickets (id, user_id, organization_id, subject, message, status, priority) VALUES (:id, :uid, :oid, 'Old Ticket', 'Legacy body', 'open', 'normal')"),
                {"id": tck_id, "uid": user_id, "oid": org_id},
            )

        command.stamp(cfg, "020_email_delivery_ledger")
        command.upgrade(cfg, "021_email6_incidents_invites_support")
        insp = inspect(engine)
        tables = set(insp.get_table_names())
        assert {"monitoring_incidents", "organization_invitations", "support_ticket_messages"}.issubset(tables)

        mon_cols = {c["name"] for c in insp.get_columns("monitoring")}
        assert {"availability_status", "consecutive_down_count"}.issubset(mon_cols)

        # Verify downgrade -> re-upgrade cycle cleanly removes and recreates 021 objects while preserving pre-021 data
        command.downgrade(cfg, "020_email_delivery_ledger")
        insp2 = inspect(engine)
        assert "monitoring_incidents" not in set(insp2.get_table_names())
        command.upgrade(cfg, "021_email6_incidents_invites_support")
        assert "monitoring_incidents" in set(inspect(engine).get_table_names())

        with engine.connect() as conn:
            assert conn.execute(text("SELECT COUNT(*) FROM support_tickets WHERE subject = 'Old Ticket'")).scalar() == 1
            assert conn.execute(text("SELECT availability_status FROM monitoring LIMIT 1")).scalar() == "unknown"

        # Verify offline PostgreSQL partial-unique-index DDL generation
        capsys.readouterr()
        monkeypatch.setattr(
            settings,
            "DATABASE_URL_SYNC",
            "postgresql+psycopg2://scanly:scanly@localhost:5432/scanly",
        )
        sql_cfg = Config(str(alembic_ini))
        sql_cfg.set_main_option("script_location", str(api_dir / "alembic"))
        command.upgrade(sql_cfg, "020_email_delivery_ledger:021_email6_incidents_invites_support", sql=True)
        pg_ddl = capsys.readouterr().out
        assert "TIMESTAMP WITH TIME ZONE" in pg_ddl
        assert "CREATE UNIQUE INDEX uq_monitoring_incidents_one_open_per_website" in pg_ddl
        assert "WHERE status = 'open'" in pg_ddl
        assert "CREATE UNIQUE INDEX uq_org_invitations_pending_org_email" in pg_ddl
        assert "WHERE status = 'pending'" in pg_ddl
    finally:
        asyncio.run(sqlite_async.dispose())
        engine.dispose()


# =========================================================================
# 1. Workflow A — Monitoring Availability & Incident Lifecycle
# =========================================================================


def test_monitoring_incident_threshold_recovery_and_deduplication(shared_sqlite_factories):
    SyncLocal, _ = shared_sqlite_factories
    with SyncLocal() as db:
        org, user, _member, site, mon = _seed_org_user_site(db)

        down_scan_1 = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={
                "availability_probe": {
                    "ssrf_rejected": False,
                    "http_available": False,
                    "https_available": False,
                    "error_code": "timed out",
                }
            },
        )
        down_scan_2 = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={
                "availability_probe": {
                    "ssrf_rejected": False,
                    "http_available": False,
                    "https_available": False,
                    "error_code": "connection timeout",
                }
            },
        )
        down_scan_3 = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={
                "availability_probe": {
                    "ssrf_rejected": False,
                    "http_available": True,
                    "https_available": True,
                    "http_status": 503,
                    "https_status": 503,
                }
            },
        )
        recovery_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={
                "availability_probe": {
                    "ssrf_rejected": False,
                    "http_available": True,
                    "https_available": True,
                    "http_status": 301,
                    "https_status": 200,
                }
            },
        )
        db.add_all([down_scan_1, down_scan_2, down_scan_3, recovery_scan])
        db.commit()

        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async"):
            # Probe 1 (threshold=2): enters degraded state without opening incident or emailing
            inc1 = record_availability_probe_result(
                db, website=site, mon=mon, scan=down_scan_1, confirmation_threshold=2
            )
            assert inc1 is None
            assert mon.availability_status == "degraded"
            assert mon.consecutive_down_count == 1
            assert db.query(EmailDelivery).count() == 0

            # Probe 2 (threshold reached): opens single OPEN incident & queues downtime email once
            inc2 = record_availability_probe_result(
                db, website=site, mon=mon, scan=down_scan_2, confirmation_threshold=2
            )
            assert inc2 is not None
            assert inc2.status == "open"
            assert inc2.failure_count == 2
            assert mon.availability_status == "down"
            assert db.query(EmailDelivery).filter(EmailDelivery.template_id == "downtime").count() == 1

            # Probe 3 (ongoing downtime): increments failure_count cleanly with NO second incident/email
            inc3 = record_availability_probe_result(
                db, website=site, mon=mon, scan=down_scan_3, confirmation_threshold=2
            )
            assert inc3 is not None and inc3.id == inc2.id
            assert inc3.failure_count == 3
            assert db.query(MonitoringIncident).filter(MonitoringIncident.status == "open").count() == 1
            assert db.query(EmailDelivery).filter(EmailDelivery.template_id == "downtime").count() == 1

            # Probe 4 (recovery): closes OPEN -> RECOVERED and queues monitoring_recovery email once
            inc4 = record_availability_probe_result(
                db, website=site, mon=mon, scan=recovery_scan, confirmation_threshold=2
            )
            assert inc4 is not None and inc4.id == inc2.id
            assert inc4.status == "recovered"
            assert inc4.recovered_at is not None
            assert inc4.recovery_scan_id == recovery_scan.id
            assert mon.availability_status == "up"
            assert mon.consecutive_down_count == 0
            assert db.query(EmailDelivery).filter(EmailDelivery.template_id == "monitoring_recovery").count() == 1

            # Repeat healthy probe sends ZERO duplicate recovery emails
            inc5 = record_availability_probe_result(
                db, website=site, mon=mon, scan=recovery_scan, confirmation_threshold=2
            )
            assert inc5 is None
            assert db.query(EmailDelivery).filter(EmailDelivery.template_id == "monitoring_recovery").count() == 1


def test_monitoring_incident_worker_crash_ssrf_and_fencing_never_open_incident(shared_sqlite_factories):
    SyncLocal, AsyncLocal = shared_sqlite_factories
    with SyncLocal() as db:
        org, user, _member, site, mon = _seed_org_user_site(db)
        active_exec_id = uuid.uuid4()
        stale_exec_id = uuid.uuid4()
        mon.current_execution_id = active_exec_id

        failed_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="failed",
            error_message="SoftTimeLimitExceeded in Celery worker",
            scan_type="monitoring",
        )
        ssrf_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={"availability_probe": {"ssrf_rejected": True, "http_available": False, "https_available": False}},
        )
        stale_down_scan = Scan(
            id=uuid.uuid4(),
            organization_id=org.id,
            website_id=site.id,
            domain=site.domain,
            normalized_domain=site.normalized_domain,
            status="completed",
            scan_type="monitoring",
            scan_metadata={"availability_probe": {"ssrf_rejected": False, "http_available": False, "https_available": False}},
        )
        db.add_all([failed_scan, ssrf_scan, stale_down_scan])
        db.commit()

        assert evaluate_scan_availability(failed_scan).outcome == "inconclusive"
        assert evaluate_scan_availability(ssrf_scan).outcome == "inconclusive"

        # Worker failure / SSRF / stale fencing ID must never open an incident
        assert record_availability_probe_result(db, website=site, mon=mon, scan=failed_scan, execution_id=active_exec_id, confirmation_threshold=1) is None
        assert record_availability_probe_result(db, website=site, mon=mon, scan=ssrf_scan, execution_id=active_exec_id, confirmation_threshold=1) is None
        assert record_availability_probe_result(db, website=site, mon=mon, scan=stale_down_scan, execution_id=stale_exec_id, confirmation_threshold=1) is None
        assert db.query(MonitoringIncident).count() == 0

        # Disabled monitoring also never opens an incident
        mon.enabled = False
        mon.current_execution_id = None
        db.commit()
        assert record_availability_probe_result(db, website=site, mon=mon, scan=stale_down_scan, confirmation_threshold=1) is None
        assert db.query(MonitoringIncident).count() == 0

        # Partial unique index enforces at most ONE open incident per website at DB level
        now = datetime.now(timezone.utc)
        db.add(MonitoringIncident(
            id=uuid.uuid4(), website_id=site.id, organization_id=org.id, status="open",
            opened_at=now, last_checked_at=now, failure_count=1, failure_reason_code="timeout", failure_summary="Down 1",
        ))
        db.commit()
        with pytest.raises(IntegrityError):
            db.add(MonitoringIncident(
                id=uuid.uuid4(), website_id=site.id, organization_id=org.id, status="open",
                opened_at=now, last_checked_at=now, failure_count=1, failure_reason_code="timeout", failure_summary="Down 2",
            ))
            db.commit()
        db.rollback()
        db.refresh(user)
        db.refresh(org)
        db.refresh(_member)
        db.refresh(site)
        site_id_val = site.id
        db.expunge_all()

    # Tenant isolation on GET /api/v1/websites/{id}/incidents
    other_org = Organization(id=uuid.uuid4(), name="Other Org", type="personal")
    other_user = User(id=uuid.uuid4(), firebase_uid="other_u", email="other@example.com", role="pro", is_active=True)
    with SyncLocal() as db:
        other_org.owner_id = other_user.id
        db.add_all([other_org, other_user])
        db.commit()
        other_mem = OrganizationMember(id=uuid.uuid4(), organization_id=other_org.id, user_id=other_user.id, role="owner")
        db.add(other_mem)
        db.commit()

    app = FastAPI()
    app.include_router(websites_router_mod.router, prefix="/api/v1")

    async def _override_db():
        async with AsyncLocal() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db

    try:
        # Owner org succeeds
        app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
            user=user, organization=org, membership=_member, plan="pro", role="owner"
        )
        with TestClient(app) as client:
            r_own = client.get(f"/api/v1/websites/{site_id_val}/incidents")
            assert r_own.status_code == 200
            assert len(r_own.json()) == 1
            assert r_own.json()[0]["status"] == "open"

            # Cross-tenant org gets strict 404
            app.dependency_overrides[get_current_auth_context] = lambda: AuthContext(
                user=other_user, organization=other_org, membership=other_mem, plan="pro", role="owner"
            )
            r_cross = client.get(f"/api/v1/websites/{site_id_val}/incidents")
            assert r_cross.status_code == 404
    finally:
        app.dependency_overrides.clear()


# =========================================================================
# 2. Workflow B — Secure Tokenized Team Invitations
# =========================================================================


def test_team_invitation_create_accept_revoke_resend_and_security(shared_sqlite_factories):
    SyncLocal, AsyncLocal = shared_sqlite_factories
    with SyncLocal() as db:
        org, owner, owner_mem, _site, _mon = _seed_org_user_site(db, plan="pro", email="owner@acme.com")
        admin_u = User(
            id=uuid.uuid4(),
            firebase_uid="uid_admin",
            email="secadmin@acme.com",
            name="Sec Admin",
            role="pro",
            organization_id=org.id,
            is_active=True,
        )
        db.add(admin_u)
        db.flush()
        admin_mem = OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=admin_u.id, role="admin")
        db.add(admin_mem)
        db.commit()

    app = FastAPI()
    app.include_router(agency_router_mod.router, prefix="/api/v1")

    async def _override_db():
        async with AsyncLocal() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    current_auth = {"ctx": AuthContext(user=owner, organization=org, membership=owner_mem, plan="pro", role="owner")}
    current_tok = {"tok": {"uid": "uid_alice", "email": "alice@invited.com", "name": "Alice", "email_verified": True}}
    app.dependency_overrides[get_current_auth_context] = lambda: current_auth["ctx"]
    app.dependency_overrides[get_current_user_token] = lambda: current_tok["tok"]

    try:
        with (
            patch("app.services.agency_invitation_service.get_sync_db", side_effect=lambda: SyncLocal()),
            patch("app.tasks.email_tasks.process_email_delivery_task.apply_async"),
            TestClient(app) as client,
        ):
            # 1. Privilege escalation guard: admin CANNOT invite an admin
            current_auth["ctx"] = AuthContext(user=admin_u, organization=org, membership=admin_mem, plan="pro", role="admin")
            r_esc = client.post("/api/v1/agency/invite", json={"email": "boss@acme.com", "role": "admin"})
            assert r_esc.status_code == 403

            # 2. Owner creates valid pending invitation for alice@invited.com
            current_auth["ctx"] = AuthContext(user=owner, organization=org, membership=owner_mem, plan="pro", role="owner")
            r_inv = client.post("/api/v1/agency/invite", json={"email": "Alice@Invited.com", "role": "member"})
            assert r_inv.status_code == 201
            body = r_inv.json()
            assert body["status"] == "pending"
            assert body["invited_email"] == "alice@invited.com"
            assert "token" not in json.dumps(body).lower()

            # Active membership MUST NOT exist yet, and raw_token MUST NOT appear in DB plaintext!
            with SyncLocal() as db:
                inv_row = db.query(OrganizationInvitation).filter(OrganizationInvitation.id == uuid.UUID(body["id"])).one()
                deliv = db.query(EmailDelivery).filter(
                    EmailDelivery.idempotency_key.contains(body["id"])
                ).order_by(EmailDelivery.created_at.desc()).first()
                if not deliv:
                    deliv = db.query(EmailDelivery).filter(EmailDelivery.template_id == "team_invitation").order_by(EmailDelivery.created_at.desc()).first()
                assert deliv is not None
                sealed_1 = deliv.metadata_json["dispatch_payload"]["template_context"]["sealed_invite_token"]
                raw_token_1 = unseal_invitation_token(sealed_1)
                assert raw_token_1 not in json.dumps(deliv.metadata_json)
                assert inv_row.token_hash == hash_invitation_token(raw_token_1)
                assert inv_row.token_hash != raw_token_1
                assert db.query(OrganizationMember).filter(OrganizationMember.organization_id == org.id).count() == 2
                deliv_id = deliv.id

            # Execute worker delivery outside read session and verify link renders + sealed token is scrubbed post-send
            from app.tasks.email_tasks import _execute_claimed_delivery
            from app.services.email_providers import get_email_provider
            res_task = _execute_claimed_delivery(
                delivery_id=deliv_id,
                task_retries=0,
                max_retries=3,
                worker_id="email6-test-worker",
                session_factory=SyncLocal,
            )
            assert res_task["status"] == "sent"
            fake_prov = get_email_provider()
            assert any(f"token={raw_token_1}" in m.html_body for m in fake_prov.sent_messages)
            with SyncLocal() as db:
                deliv_after = db.query(EmailDelivery).filter(EmailDelivery.id == deliv_id).one()
                post_tc = deliv_after.metadata_json["dispatch_payload"]["template_context"]
                assert "sealed_invite_token" not in post_tc
                assert "accept_url" not in post_tc

            # Duplicate pending invite rejected (409)
            r_dup = client.post("/api/v1/agency/invite", json={"email": "alice@invited.com", "role": "member"})
            assert r_dup.status_code == 409

            # Resend rotates token hash and invalidates old token
            r_resend = client.post(f"/api/v1/agency/invitations/{body['id']}/resend")
            assert r_resend.status_code == 200
            assert r_resend.json()["resend_count"] == 1
            with SyncLocal() as db:
                deliv2 = (
                    db.query(EmailDelivery)
                    .filter(EmailDelivery.template_id == "team_invitation")
                    .order_by(EmailDelivery.created_at.desc())
                    .first()
                )
                raw_token_2 = unseal_invitation_token(
                    deliv2.metadata_json["dispatch_payload"]["template_context"]["sealed_invite_token"]
                )
            assert raw_token_2 != raw_token_1

            # Old token rejected
            assert client.post("/api/v1/agency/invitations/accept", json={"token": raw_token_1}).status_code == 404

            # Mismatched email rejected
            current_tok["tok"] = {"uid": "uid_mallory", "email": "mallory@evil.com", "name": "Mallory", "email_verified": True}
            assert client.post("/api/v1/agency/invitations/accept", json={"token": raw_token_2}).status_code == 403

            # Unverified Firebase email rejected
            current_tok["tok"] = {"uid": "uid_alice", "email": "alice@invited.com", "name": "Alice", "email_verified": False}
            assert client.post("/api/v1/agency/invitations/accept", json={"token": raw_token_2}).status_code == 403

            # Verified matching Alice accepts cleanly -> creates membership atomically
            current_tok["tok"] = {"uid": "uid_alice", "email": "alice@invited.com", "name": "Alice", "email_verified": True}
            r_acc = client.post("/api/v1/agency/invitations/accept", json={"token": raw_token_2})
            assert r_acc.status_code == 200
            acc_data = r_acc.json()
            assert acc_data["status"] == "accepted"
            assert acc_data["organization_id"] == str(org.id)
            assert acc_data["role"] == "member"

            # Single-use replay attack rejected
            r_replay = client.post("/api/v1/agency/invitations/accept", json={"token": raw_token_2})
            assert r_replay.status_code == 409

            # Invite + revoke lifecycle invalidates token
            r_bob = client.post("/api/v1/agency/invite", json={"email": "bob@invited.com", "role": "viewer"})
            assert r_bob.status_code == 201
            bob_id = r_bob.json()["id"]
            with SyncLocal() as db:
                deliv_bob = (
                    db.query(EmailDelivery)
                    .filter(EmailDelivery.recipient_email == "bob@invited.com")
                    .order_by(EmailDelivery.created_at.desc())
                    .first()
                )
                bob_token = unseal_invitation_token(
                    deliv_bob.metadata_json["dispatch_payload"]["template_context"]["sealed_invite_token"]
                )
            r_rev = client.post(f"/api/v1/agency/invitations/{bob_id}/revoke")
            assert r_rev.status_code == 200 and r_rev.json()["status"] == "revoked"
            current_tok["tok"] = {"uid": "uid_bob", "email": "bob@invited.com", "name": "Bob", "email_verified": True}
            assert client.post("/api/v1/agency/invitations/accept", json={"token": bob_token}).status_code == 410
    finally:
        app.dependency_overrides.clear()


def test_team_invitation_expired_token_rejected(shared_sqlite_factories):
    SyncLocal, AsyncLocal = shared_sqlite_factories
    raw_expired = "expired_token_value_32_bytes_minimum_safe"
    with SyncLocal() as db:
        org, owner, _owner_mem, _site, _mon = _seed_org_user_site(db, plan="pro")
        db.add(OrganizationInvitation(
            id=uuid.uuid4(),
            organization_id=org.id,
            invited_email="late@example.com",
            role="member",
            token_hash=hash_invitation_token(raw_expired),
            status="pending",
            invited_by_user_id=owner.id,
            expires_at=datetime.now(timezone.utc) - timedelta(hours=2),
        ))
        db.commit()

    app = FastAPI()
    app.include_router(agency_router_mod.router, prefix="/api/v1")

    async def _override_db():
        async with AsyncLocal() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user_token] = lambda: {
        "uid": "uid_late", "email": "late@example.com", "name": "Late", "email_verified": True
    }
    try:
        with TestClient(app) as client:
            res = client.post("/api/v1/agency/invitations/accept", json={"token": raw_expired})
            assert res.status_code == 410
        with SyncLocal() as db:
            inv = db.query(OrganizationInvitation).first()
            assert inv.status == "expired"
    finally:
        app.dependency_overrides.clear()


# =========================================================================
# 3. Workflow C — Support Ticket Conversation & Visibility Isolation
# =========================================================================


def test_support_conversation_public_vs_internal_isolation_and_emails(shared_sqlite_factories):
    SyncLocal, AsyncLocal = shared_sqlite_factories
    with SyncLocal() as db:
        org, cust_user, _mem, _site, _mon = _seed_org_user_site(db, plan="pro", email="cust@example.com")
        admin_user = User(
            id=uuid.uuid4(), firebase_uid="adm_uid", email="staff@sitesecura.com",
            name="Staff Agent", role="admin", is_active=True,
        )
        other_user = User(
            id=uuid.uuid4(), firebase_uid="oth_uid", email="stranger@other.com",
            name="Stranger", role="free", is_active=True,
        )
        db.add_all([admin_user, other_user])
        db.flush()
        other_org = Organization(id=uuid.uuid4(), name="Stranger Org", type="personal", owner_id=other_user.id)
        db.add(other_org)
        db.flush()
        other_user.organization_id = other_org.id
        ticket = SupportTicket(
            id=uuid.uuid4(),
            user_id=cust_user.id,
            organization_id=org.id,
            subject="TLS Alert Question",
            message="Initial customer question body",
            status="open",
            priority="normal",
        )
        db.add(ticket)
        db.commit()

    app = FastAPI()
    app.include_router(cms_router_mod.router, prefix="/api/v1")
    app.include_router(admin_router_mod.router, prefix="/api/v1")

    async def _override_db():
        async with AsyncLocal() as s:
            yield s

    cust_token = {"tok": {"uid": cust_user.firebase_uid, "email": cust_user.email, "email_verified": True}}
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user_token] = lambda: cust_token["tok"]
    app.dependency_overrides[require_admin] = lambda: AuthContext(
        user=admin_user, organization=org, membership=MagicMock(), plan="admin", role="admin"
    )

    try:
        with (
            patch("app.services.support_conversation_service.get_sync_db", side_effect=lambda: SyncLocal()),
            patch("app.tasks.email_tasks.process_email_delivery_task.apply_async"),
            TestClient(app) as client,
        ):
            # 1. Admin creates INTERNAL note -> zero customer email dispatched!
            r_int = client.post(
                f"/api/v1/admin/support/tickets/{ticket.id}/messages",
                json={"body": "SECRET INTERNAL TRIAGE NOTE: check billing flags", "visibility": "internal"},
            )
            assert r_int.status_code == 201
            assert r_int.json()["visibility"] == "internal"
            with SyncLocal() as db:
                assert db.query(EmailDelivery).count() == 0

            # 2. Admin creates PUBLIC reply -> customer email IS queued via EMAIL-3!
            r_pub = client.post(
                f"/api/v1/admin/support/tickets/{ticket.id}/messages",
                json={"body": "Hello! Please enable TLS 1.3 in Nginx.", "visibility": "public"},
            )
            assert r_pub.status_code == 201
            with SyncLocal() as db:
                deliveries = db.query(EmailDelivery).filter(
                    EmailDelivery.template_id == "support_ticket_public_reply"
                ).all()
                assert len(deliveries) == 1
                assert deliveries[0].recipient_email == "cust@example.com"

            # 3. Admin GET /messages sees BOTH internal and public notes
            r_adm_msgs = client.get(f"/api/v1/admin/support/tickets/{ticket.id}/messages")
            assert r_adm_msgs.status_code == 200
            assert [m["visibility"] for m in r_adm_msgs.json()] == ["internal", "public"]

            # 4. Customer GET /support/tickets/{id} sees ONLY public reply (internal note strictly omitted!)
            r_cust = client.get(f"/api/v1/support/tickets/{ticket.id}")
            assert r_cust.status_code == 200
            cust_detail = r_cust.json()
            assert "SECRET INTERNAL TRIAGE NOTE" not in json.dumps(cust_detail)
            assert len(cust_detail["messages"]) == 1
            assert cust_detail["messages"][0]["body"] == "Hello! Please enable TLS 1.3 in Nginx."

            # 5. Customer cannot mass-assign visibility='internal' on /replies
            r_mass = client.post(
                f"/api/v1/support/tickets/{ticket.id}/replies",
                json={"message": "Trying to forge internal", "visibility": "internal"},
            )
            assert r_mass.status_code == 422

            # 6. Valid customer public reply notifies internal staff inbox (never customer)
            r_rep = client.post(
                f"/api/v1/support/tickets/{ticket.id}/replies",
                json={"message": "Thanks, TLS 1.3 enabled and verified!"},
            )
            assert r_rep.status_code == 201
            with SyncLocal() as db:
                staff_alerts = db.query(EmailDelivery).filter(
                    EmailDelivery.template_id == "support_ticket_customer_reply_internal"
                ).all()
                assert len(staff_alerts) == 1
                assert staff_alerts[0].recipient_email == "inbox@sitesecura.com"

            # 7. Cross-tenant user gets strict 404 on customer ticket GET and reply POST
            cust_token["tok"] = {"uid": other_user.firebase_uid, "email": other_user.email, "email_verified": True}
            assert client.get(f"/api/v1/support/tickets/{ticket.id}").status_code == 404
            assert client.post(f"/api/v1/support/tickets/{ticket.id}/replies", json={"message": "snooping"}).status_code == 404
    finally:
        app.dependency_overrides.clear()


# =========================================================================
# 4. Template Escaping & CTA Validation
# =========================================================================


def test_email6_templates_escape_xss_and_validate_cta_urls():
    assert {
        "monitoring_recovery",
        "team_invitation",
        "support_ticket_public_reply",
        "support_ticket_customer_reply_internal",
    }.issubset(REGISTERED_EMAIL_TEMPLATES)

    subj1, html1, _ = render_monitoring_recovery_alert(
        domain="evil<script>alert(1)</script>.com",
        incident_duration_label="5m",
        recovery_summary="Recovered <img src=x onerror=alert(1)>",
        website_id="site-1",
    )
    assert "<script>" not in html1 and "&lt;script&gt;" in html1
    assert "<img src=x" not in html1
    assert "&lt;img src=x onerror=alert(1)&gt;" in html1

    # Invalid javascript: CTA URL rejected loudly
    with pytest.raises(ValueError, match="Unsafe CTA URL scheme"):
        render_team_invitation_email(
            organization_name="<b>Org</b>",
            inviter_name="<script>x</script>",
            role="member",
            accept_url="javascript:alert(1)",
        )
    _subj2, html2, _ = render_team_invitation_email(
        organization_name="<b>Org</b>",
        inviter_name="<script>x</script>",
        role="member",
        accept_url="https://sitesecura.com/accept-invite?token=safe",
    )
    assert "https://sitesecura.com/accept-invite?token=safe" in html2
    assert "<script>x</script>" not in html2

    _subj3, html3, _ = render_support_ticket_public_reply_email(
        user_name="Alice <b/>",
        ticket_ref="ABC123",
        ticket_subject="Help <script>",
        reply_body="Here is <script>bad()</script>",
        responder_name="Agent",
    )
    assert "<script>bad()</script>" not in html3
    assert "&lt;script&gt;bad()&lt;/script&gt;" in html3
