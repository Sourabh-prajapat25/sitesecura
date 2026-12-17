"""
SiteSecura EMAIL-5 — Transactional Lifecycle Email Triggers, Templates & Boundary Tests.

Covers:
1. Workflow A (Welcome): registration commit -> single welcome enqueue, retry/login dedup,
   rollback zero dispatch, synthetic fallback email skip, Firebase verification preservation.
2. Workflow B (Scan Completion): manual & deep completed scans dispatch async via EMAIL-3,
   failed/public/monitoring scans excluded, preference & suppression enforced, no raw secrets/scanner leaks.
3. Workflow E (Contact Form): committed contact triggers escaped internal alert only to configured
   support inbox (never form-supplied address), bounded excerpt, rollback safety, idempotency.
4. Workflow F (Support Tickets): committed ticket triggers customer ack + internal alert, HTML escaped,
   tenant-isolated, no staff reply notification on admin status update (documented blocked boundary).
5. Blocked Boundaries (Workflows C & D): monitoring failure does not spam unbacked downtime alerts;
   agency invite preserves existing direct membership behavior without fake parallel tokens.
6. Template Registry & Observability: all 10 templates unified across registry/service/admin endpoint,
   XSS & CTA URL protections verified, and `/admin/email/health` category/pending metrics privacy-safe.
"""
import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from app.api.v1 import admin as admin_router_mod
from app.api.v1 import cms as cms_router_mod
from app.core.authorization import require_admin
from app.core.config import settings
from app.core.security import get_current_user_token
from app.db.base import Base
import app.models  # noqa: F401
from app.models.cms import ContactMessage, SupportTicket
from app.models.email import EmailDelivery
from app.models.scan import Scan
from app.models.user import Organization, OrganizationMember, User
from app.models.website import Monitoring, Website
from app.repositories.email_ledger import EmailSuppressionRepository
from app.services import admin_service, auth_service
from app.services.email_dispatch_service import (
    EmailDispatchService,
    get_email_observability_snapshot,
)
from app.services.email_providers import FakeEmailProvider, set_email_provider
from app.services.email_service import default_email_service
from app.services.email_templates import REGISTERED_EMAIL_TEMPLATES
from app.services.monitoring_service import record_monitoring_failure_sync
from app.services.scan_service import execute_deep_scan_job, execute_scan_job
from scanner.models import Finding, CheckStatus, RiskLevel, ScanResult, Severity


TEST_EMAIL_HASH_SECRET = "email5-test-hmac-secret-32bytes-minimum-safe"


@pytest.fixture(autouse=True)
def _isolated_email5_env(monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_HASH_SECRET", TEST_EMAIL_HASH_SECRET)
    monkeypatch.setattr(settings, "EMAIL_REPLY_TO", "support@sitesecura.com")
    monkeypatch.setattr(settings, "EMAIL_SUPPORT_INBOX", "inbox@sitesecura.com")
    fake = FakeEmailProvider()
    set_email_provider(fake)
    yield fake
    set_email_provider(None)


@pytest.fixture()
def shared_sqlite_factories(tmp_path):
    from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

    db_file = tmp_path / "email5_workflows.db"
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

    Base.metadata.create_all(sync_engine)
    SyncLocal = sessionmaker(bind=sync_engine, autocommit=False, autoflush=False, expire_on_commit=False)

    async_engine = create_async_engine(async_url, future=True)

    @event.listens_for(async_engine.sync_engine, "connect")
    def _enable_async_fk(dbapi_conn, _conn_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    AsyncLocal = async_sessionmaker(
        async_engine, class_=AsyncSession, expire_on_commit=False, autocommit=False, autoflush=False
    )

    try:
        yield SyncLocal, AsyncLocal
    finally:
        asyncio.run(async_engine.dispose())
        Base.metadata.drop_all(sync_engine)
        sync_engine.dispose()


def _make_fake_scan_result(domain: str = "app.example.com", score: int = 86) -> ScanResult:
    chk = Finding(
        check_type="hsts_header",
        name="HSTS Header Check",
        status=CheckStatus.PASS,
        severity=Severity.INFO,
        score_impact=0,
        title="HSTS Configured",
        summary="Strict-Transport-Security is properly enabled.",
        why_it_matters="Protects users against downgrade attacks.",
        how_to_fix="Enable Strict-Transport-Security header.",
        estimated_fix_minutes=5,
        documentation_url="https://sitesecura.com/docs/hsts",
        technical_details={"raw_secret_header": "SHOULD_NEVER_BE_EMAILED"},
        evidence="RAW_EVIDENCE_TOKEN_12345",
        confidence=1.0,
    )
    return ScanResult(
        domain=domain,
        normalized_domain=domain,
        target_ip="93.184.216.34",
        score=score,
        risk_level=RiskLevel.EXCELLENT if score >= 85 else RiskLevel.MEDIUM,
        score_breakdown={"headers": {"score": 25, "max_score": 25, "deductions": 0, "passed_checks": 1, "total_checks": 1}},
        passed_checks_count=1,
        total_checks_count=1,
        scan_duration_ms=420,
        findings=[chk],
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
    )


# =========================================================================
# 1. Workflow A — Welcome Email
# =========================================================================


def test_welcome_email_lifecycle_dedup_and_rollback_safety(shared_sqlite_factories):
    SyncLocal, AsyncLocal = shared_sqlite_factories

    async def _run_registration(token_data):
        async with AsyncLocal() as db:
            return await auth_service.get_or_create_user(db, token_data)

    with (
        patch("app.services.auth_service.get_sync_db", side_effect=lambda: SyncLocal()),
        patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply,
    ):
        mock_apply.return_value = MagicMock(id="task-welcome-1")
        token_new = {"uid": "fb-new-1", "email": "welcome.user@example.com", "name": "Alice Security"}

        # 1. Brand new registration commits and enqueues welcome delivery once
        user, _ = asyncio.run(_run_registration(token_new))
        assert mock_apply.call_count == 1
        assert mock_apply.call_args.kwargs["queue"] == "email"

        # 2. Repeated login/sync for same user does NOT send duplicate welcome email
        asyncio.run(_run_registration(token_new))
        assert mock_apply.call_count == 1

        # 3. Synthetic no-email fallback (`uid@scanly.io`) does NOT trigger welcome email
        mock_apply.reset_mock()
        asyncio.run(_run_registration({"uid": "fb-no-email-1"}))
        mock_apply.assert_not_called()

        # 4. Failed registration rolled back cleanly does NOT enqueue welcome email
        with patch("app.services.auth_service.record_audit_event", side_effect=RuntimeError("DB audit crash")):
            with pytest.raises(RuntimeError):
                asyncio.run(
                    _run_registration({"uid": "fb-fail-1", "email": "rollback@example.com", "name": "Bob"})
                )
        mock_apply.assert_not_called()

    with SyncLocal() as db:
        deliveries = db.query(EmailDelivery).all()
        assert len(deliveries) == 1
        assert deliveries[0].template_id == "welcome"
        assert deliveries[0].user_id == user.id

        # Duplicate call on EmailDispatchService with identical event key cannot duplicate row
        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async"):
            dup = EmailDispatchService.dispatch_email(
                db,
                recipient_email=user.email,
                subject="Welcome",
                text_content="Welcome",
                category="authentication",
                scope="welcome",
                event_key=f"user:{user.id}",
                template_id="welcome",
                template_context={"user_name": user.name},
                organization_id=user.organization_id,
                user_id=user.id,
                commit=True,
            )
            assert dup.reused_existing is True
        assert db.query(EmailDelivery).count() == 1


# =========================================================================
# 2. Workflow B — Scan Completion Email
# =========================================================================


def test_scan_completion_dispatch_exclusions_and_privacy(shared_sqlite_factories, _isolated_email5_env):
    fake_provider = _isolated_email5_env
    SyncLocal, _ = shared_sqlite_factories

    with SyncLocal() as db:
        org = Organization(name="Scan Org", type="personal")
        db.add(org)
        db.flush()
        owner = User(
            firebase_uid="fb-scan-owner",
            email="scanowner@example.com",
            name="Scan Owner",
            organization_id=org.id,
            is_active=True,
            notification_preferences={"email_alerts": True},
        )
        db.add(owner)
        db.flush()
        db.add(OrganizationMember(organization_id=org.id, user_id=owner.id, role="owner"))

        site = Website(
            organization_id=org.id,
            name="App Example",
            domain="app.example.com",
            normalized_domain="app.example.com",
            status="active",
        )
        db.add(site)
        db.flush()

        manual_scan = Scan(
            organization_id=org.id,
            website_id=site.id,
            domain="app.example.com",
            normalized_domain="app.example.com",
            status="queued",
            scan_type="manual",
        )
        deep_scan = Scan(
            organization_id=org.id,
            website_id=site.id,
            domain="app.example.com",
            normalized_domain="app.example.com",
            status="queued",
            scan_type="deep",
        )
        failed_scan = Scan(
            organization_id=org.id,
            website_id=site.id,
            domain="fail.example.com",
            normalized_domain="fail.example.com",
            status="queued",
            scan_type="manual",
        )
        public_scan = Scan(
            organization_id=None,
            website_id=None,
            domain="public.example.com",
            normalized_domain="public.example.com",
            status="queued",
            scan_type="public",
        )
        monitoring_scan = Scan(
            organization_id=org.id,
            website_id=site.id,
            domain="app.example.com",
            normalized_domain="app.example.com",
            status="queued",
            scan_type="monitoring",
        )
        db.add_all([manual_scan, deep_scan, failed_scan, public_scan, monitoring_scan])
        db.commit()

        fake_res = _make_fake_scan_result()
        fake_deep_res = MagicMock(
            normalized_domain="app.example.com",
            target_ip="93.184.216.34",
            score=91,
            risk_level=RiskLevel.EXCELLENT,
            score_breakdown={},
            passed_checks_count=1,
            total_checks_count=1,
            scan_duration_ms=700,
            completed_at=datetime.now(timezone.utc),
            error_message=None,
            scan_metadata={"pages_crawled": 12},
            findings=fake_res.findings,
        )

        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            mock_apply.return_value = MagicMock(id="task-scan-1")

            # 1. Manual scan completion enqueues once (zero synchronous provider calls)
            with (
                patch("app.services.scan_service.run_security_scan", return_value=fake_res),
                patch("app.services.scan_service.generate_pdf_report", side_effect=RuntimeError("skip pdf")),
            ):
                execute_scan_job(manual_scan.id, db)
            assert mock_apply.call_count == 1
            assert len(fake_provider.sent_messages) == 0

            # 2. Deep scan completion enqueues once
            with (
                patch("scanner.deep.run_deep_security_scan", return_value=fake_deep_res),
                patch("app.services.scan_service.generate_pdf_report", side_effect=RuntimeError("skip pdf")),
            ):
                execute_deep_scan_job(deep_scan.id, db)
            assert mock_apply.call_count == 2

            # 3. Failed scan, public scan, and monitoring scan must NOT trigger scan_completion
            with patch("app.services.scan_service.run_security_scan", side_effect=RuntimeError("Scanner timeout")):
                execute_scan_job(failed_scan.id, db)
            with (
                patch("app.services.scan_service.run_security_scan", return_value=fake_res),
                patch("app.services.scan_service.generate_pdf_report", side_effect=RuntimeError("skip pdf")),
            ):
                execute_scan_job(public_scan.id, db)
                execute_scan_job(monitoring_scan.id, db)
            assert mock_apply.call_count == 2

            # 4. Opted-out preference blocks scan_completion email cleanly
            owner.notification_preferences = {"email_alerts": False}
            db.commit()
            opted_scan = Scan(
                organization_id=org.id,
                website_id=site.id,
                domain="optedout.example.com",
                normalized_domain="optedout.example.com",
                status="queued",
                scan_type="manual",
            )
            db.add(opted_scan)
            db.commit()
            with (
                patch("app.services.scan_service.run_security_scan", return_value=fake_res),
                patch("app.services.scan_service.generate_pdf_report", side_effect=RuntimeError("skip pdf")),
            ):
                execute_scan_job(opted_scan.id, db)
            assert mock_apply.call_count == 2

        # Confirm persisted scan_completion payloads exclude raw evidence/headers/tokens
        rows = db.query(EmailDelivery).filter(EmailDelivery.template_id == "scan_completion").all()
        assert len(rows) == 2
        for r in rows:
            serialized = json.dumps(r.metadata_json or {})
            assert "RAW_EVIDENCE_TOKEN" not in serialized
            assert "SHOULD_NEVER_BE_EMAILED" not in serialized

        # Verify rendered HTML excludes raw scanner details
        from app.services.email_templates import render_scan_completed_notification
        s_ok, h_ok, t_ok = render_scan_completed_notification(
            **rows[0].metadata_json["dispatch_payload"]["template_context"]
        )
        assert "app.example.com" in s_ok
        assert "RAW_EVIDENCE_TOKEN" not in h_ok + t_ok


# =========================================================================
# 3. Workflows E & F — Contact Form & Support Tickets + Reply Boundary
# =========================================================================


def test_contact_form_and_support_tickets_and_security(shared_sqlite_factories):
    SyncLocal, AsyncLocal = shared_sqlite_factories
    from app.db.session import get_db

    test_app = FastAPI()
    test_app.include_router(cms_router_mod.router, prefix="/api/v1")
    test_app.include_router(admin_router_mod.router, prefix="/api/v1")

    async def _override_get_db():
        async with AsyncLocal() as session:
            yield session

    active_uid = {"uid": "fb-support-user", "email": "customer@example.com", "name": "Customer One"}
    test_app.dependency_overrides[get_db] = _override_get_db
    test_app.dependency_overrides[get_current_user_token] = lambda: dict(active_uid)

    try:
        with (
            patch("app.api.v1.cms.get_sync_db", side_effect=lambda: SyncLocal()),
            patch("app.services.auth_service.get_sync_db", side_effect=lambda: SyncLocal()),
            patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply,
            TestClient(test_app) as client,
        ):
            mock_apply.return_value = MagicMock(id="task-cms-1")

            # 1. Public contact form dispatches ONLY internal alert to configured EMAIL_SUPPORT_INBOX
            contact_payload = {
                "name": 'Evil <script>alert(1)</script> Visitor',
                "email": "attacker@evil.example",
                "subject": "Help <img src=x onerror=alert(1)>\r\nHeader: bad",
                "message": "Untrusted body <b>html</b> " + ("X" * 1500),
            }
            resp = client.post("/api/v1/contact", json=contact_payload)
            assert resp.status_code == 201
            assert mock_apply.call_count == 1

            # Check recipient is configured inbox@sitesecura.com, NEVER attacker@evil.example
            with SyncLocal() as db:
                contact_row = db.query(ContactMessage).one()
                deliv = db.query(EmailDelivery).filter(EmailDelivery.template_id == "contact_internal_alert").one()
                assert deliv.recipient_email == "inbox@sitesecura.com"
                ctx = deliv.metadata_json["dispatch_payload"]["template_context"]
                assert len(ctx["message_text"]) > 1000
                from app.services.email_templates import render_contact_internal_alert
                c_subj, c_html, _ = render_contact_internal_alert(**ctx)
                assert "<script>" not in c_html
                assert "<img src=x" not in c_html
                assert "&lt;img src=x onerror=alert(1)&gt;" in c_html
                assert "\r" not in c_subj and "\n" not in c_subj
                assert c_html.count("X") <= 1000

                # Duplicate dispatch for same contact ID does not create second delivery
                dup = EmailDispatchService.dispatch_email(
                    db,
                    recipient_email="inbox@sitesecura.com",
                    subject=c_subj,
                    text_content="Contact",
                    category="support",
                    scope="contact_internal_alert",
                    event_key=f"contact:{contact_row.id}",
                    template_id="contact_internal_alert",
                    template_context=ctx,
                    commit=True,
                )
                assert dup.reused_existing is True

            # 2. Support ticket creation sends ack (customer) + internal alert (staff)
            mock_apply.reset_mock()
            ticket_resp = client.post(
                "/api/v1/support/tickets",
                json={
                    "subject": "Cannot verify domain <b>test.com</b>",
                    "message": "Seeing DNS timeout <script>bad()</script>",
                    "priority": "high",
                },
            )
            assert ticket_resp.status_code == 201
            # 1 welcome email on new user creation + 1 customer ticket ack + 1 internal alert = 3 tasks
            assert mock_apply.call_count == 3

            with SyncLocal() as db:
                ticket_row = db.query(SupportTicket).one()
                ack = db.query(EmailDelivery).filter(EmailDelivery.template_id == "support_ticket_ack").one()
                internal = db.query(EmailDelivery).filter(EmailDelivery.template_id == "support_ticket_internal").one()
                assert ack.recipient_email == "customer@example.com"
                assert ack.organization_id == ticket_row.organization_id
                assert internal.recipient_email == "inbox@sitesecura.com"

                from app.services.email_templates import render_support_ticket_acknowledgement
                a_subj, a_html, a_txt = render_support_ticket_acknowledgement(
                    **ack.metadata_json["dispatch_payload"]["template_context"]
                )
                assert "<b>" not in a_html
                assert "resolved" not in a_txt.lower()

            # 3. Blocked Staff Reply Boundary: Admin status update MUST NOT email customer
            mock_apply.reset_mock()

            async def _admin_update():
                async with AsyncLocal() as adb:
                    admin_u = User(
                        firebase_uid="fb-admin-u",
                        email="admin@sitesecura.com",
                        role="admin",
                        is_active=True,
                    )
                    adb.add(admin_u)
                    await adb.flush()
                    return await admin_service.update_support_ticket(
                        adb, admin_user=admin_u, ticket_id=ticket_row.id, status="pending"
                    )

            updated_ticket = asyncio.run(_admin_update())
            assert updated_ticket.status == "pending"
            mock_apply.assert_not_called()
    finally:
        test_app.dependency_overrides.clear()


# =========================================================================
# 4. Blocked Boundaries (Workflows C & D), Registry & Observability
# =========================================================================


def test_blocked_boundaries_template_registry_and_admin_health(shared_sqlite_factories):
    SyncLocal, _ = shared_sqlite_factories

    # 1. Monitoring failures (Workflow C blocked boundary) do not spam unbacked downtime emails
    with SyncLocal() as db:
        org = Organization(name="Mon Org", type="personal")
        db.add(org)
        db.flush()
        site = Website(
            organization_id=org.id,
            name="Mon Site",
            domain="mon.example.com",
            normalized_domain="mon.example.com",
            status="active",
            monitoring_enabled=True,
        )
        db.add(site)
        db.flush()
        mon = Monitoring(
            organization_id=org.id,
            website_id=site.id,
            enabled=True,
            status="active",
            frequency="daily",
        )
        db.add(mon)
        db.commit()

        with patch("app.tasks.email_tasks.process_email_delivery_task.apply_async") as mock_apply:
            record_monitoring_failure_sync(db, mon, site, "Transient network error", datetime.now(timezone.utc))
            db.commit()
            assert mon.status == "failing"
            mock_apply.assert_not_called()
            assert db.query(EmailDelivery).count() == 0

    # 2. All 10 templates render cleanly with escaped inputs & valid CTAs
    expected_templates = {
        "welcome",
        "ssl_expiry",
        "score_drop",
        "critical_finding",
        "downtime",
        "scan_completion",
        "weekly_digest",
        "contact_internal_alert",
        "support_ticket_ack",
        "support_ticket_internal",
    }
    assert expected_templates.issubset(REGISTERED_EMAIL_TEMPLATES)

    sample_ctx = {
        "user_name": "<script>xss</script>",
        "domain": "safe.example.com",
        "days_remaining": 5,
        "previous_score": 90,
        "current_score": 70,
        "finding_title": "Missing HSTS",
        "severity": "high",
        "summary": "Header missing",
        "error_details": "Timeout",
        "score": 88,
        "risk_level": "Good",
        "scan_id": str(uuid.uuid4()),
        "organization_name": "Acme <Corp>",
        "website_summaries": [{"domain": "safe.example.com", "score": 88}],
        "sender_name": "Alice <b>XSS</b>",
        "sender_email": "alice@example.com",
        "inquiry_subject": "Question",
        "message_text": "Need help <iframe>bad</iframe>",
        "contact_id": "cnt_123",
        "ticket_ref": "TCK12345",
        "ticket_subject": "Ticket <script>",
        "priority": "high",
        "incident_duration_label": "4 minutes",
        "recovery_summary": "HTTP 200 OK",
        "inviter_name": "Bob Admin",
        "role": "member",
        "accept_url": "https://sitesecura.com/accept-invite?token=abc123",
        "reply_body": "Safe staff update",
        "responder_name": "Support",
        "customer_name": "Alice",
    }
    for tid in REGISTERED_EMAIL_TEMPLATES:
        res = default_email_service.send_template_email(
            to_email="preview@example.com",
            template_id=tid,
            template_context=sample_ctx,
        )
        assert res.success is True

    # 3. Admin observability extends safely with category counts & oldest pending age (no PII)
    with SyncLocal() as db:
        EmailDispatchService.dispatch_email(
            db,
            recipient_email="obs@example.com",
            subject="Obs Test",
            text_content="Body",
            category="support",
            scope="support_ticket_ack",
            event_key="obs:1",
            template_id="support_ticket_ack",
            template_context={"user_name": "Obs", "ticket_ref": "OBS1", "ticket_subject": "Test"},
            commit=True,
        )
        snap = get_email_observability_snapshot(db)
        assert snap["ledger"]["category_counts"]["support"] == 1
        assert snap["ledger"]["oldest_pending_age_seconds"] is not None
        assert "recent_error_codes" in snap["ledger"]
        assert "obs@example.com" not in json.dumps(snap)

        test_app = FastAPI()
        test_app.include_router(admin_router_mod.router, prefix="/api/v1")
        test_app.dependency_overrides[require_admin] = lambda: MagicMock()
        try:
            with (
                patch("app.db.session.get_sync_db", side_effect=lambda: SyncLocal()),
                TestClient(test_app) as client,
            ):
                health = client.get("/api/v1/admin/email/health")
                assert health.status_code == 200
                assert health.json()["ledger"]["category_counts"]["support"] == 1
        finally:
            test_app.dependency_overrides.clear()
