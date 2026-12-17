"""
SiteSecura - Phase 1B: Agency Partner Program Intake Tests

Covers validation, persistence, reference generation, duplicate replay handling,
rate limiting, post-commit applicant/admin email dispatch, resilience on email failure,
Honeypot protection, Celery queue verification, and strict zero-GET privacy guarantees.
"""
import os
import re
import sys
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

# Ensure repo root and apps/api are importable
_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from apps.api.main import app
import app.db.session as session_module
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
import redis
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.partner import AgencyPartnerApplication
from app.services.email_dispatch_service import EmailDispatchResult
from app.services.email_service import EmailService
from app.services.email_providers.fake import FakeEmailProvider
from app.tasks.celery_app import celery_app
import app.services.partner_application_service as partner_service_module

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_applications.sqlite3")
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


def _clear_partner_rate_limit_keys():
    _memory_rate_limits.clear()
    try:
        r = redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.5)
        keys = r.keys("ratelimit:partner_applications:*")
        if keys:
            r.delete(*keys)
        r.close()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def isolated_partner_db(monkeypatch):
    """Creates a clean per-test SQLite schema and restores dependency_overrides safely."""
    import asyncio

    async def _reset():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_reset())
    _clear_partner_rate_limit_keys()

    prev_get_db = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_service_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "EMAIL_SUPPORT_INBOX", "partners-review@sitesecura.com")

    try:
        yield
    finally:
        if prev_get_db is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev_get_db
        _clear_partner_rate_limit_keys()


@pytest.fixture(scope="module", autouse=True)
def cleanup_sqlite_file():
    yield
    test_sync_engine.dispose()
    import asyncio

    asyncio.run(test_async_engine.dispose())
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


def _valid_payload(**overrides):
    base = {
        "full_name": "Alex Morgan",
        "business_email": "alex@northstarweb.example",
        "phone_country_code": "+1",
        "phone_number": "416-555-0192",
        "country": "Canada",
        "business_name": "Northstar Web Studio",
        "website_url": "https://northstarweb.example",
        "business_type": "Web Development Agency",
        "city": "Toronto",
        "region": "Ontario",
        "social_profile_url": "https://linkedin.com/company/northstarweb",
        "client_website_count": "6–20",
        "client_categories": ["Small Businesses", "E-commerce"],
        "current_security_approach": "Hosting-provider tools",
        "partnership_interests": [
            "Refer clients and earn commission.",
            "Include SiteSecura in website maintenance packages.",
        ],
        "business_description": (
            "We build and maintain 18 SMB and e-commerce websites across Canada and "
            "want to bundle SiteSecura posture checks into monthly care retainers."
        ),
        "accuracy_confirmed": True,
        "privacy_acknowledged": True,
        "company_fax_trap": "",
    }
    base.update(overrides)
    return base


def test_valid_application_persists_pending_record_and_dispatches_post_commit_emails():
    dispatch_calls = []

    def _fake_dispatch(db, **kwargs):
        # Verify application row is ALREADY committed & visible in an independent sync session
        app_ref = kwargs["template_context"]["application_reference"]
        committed_row = db.execute(
            select(AgencyPartnerApplication).where(
                AgencyPartnerApplication.application_reference == app_ref
            )
        ).scalar_one_or_none()
        assert committed_row is not None, "Email dispatched before transaction commit!"
        assert committed_row.status == "pending"
        dispatch_calls.append(kwargs)
        return EmailDispatchResult(
            delivery_id="00000000-0000-0000-0000-000000000001",
            status="pending",
            enqueued=True,
            idempotency_key=kwargs.get("event_key"),
        )

    with patch.object(partner_service_module.EmailDispatchService, "dispatch_email", side_effect=_fake_dispatch):
        client = TestClient(app)
        resp = client.post("/api/v1/partner-applications", json=_valid_payload())

    assert resp.status_code == 201
    body = resp.json()
    assert re.match(r"^SP-\d{4}-[0-9A-F]{8}$", body["application_reference"])
    assert body["status"] == "pending"
    assert body["acknowledgement_email_status"] == "queued"

    # Verify DB persistence & normalization
    with TestingSyncSessionLocal() as db:
        row = db.execute(
            select(AgencyPartnerApplication).where(
                AgencyPartnerApplication.application_reference == body["application_reference"]
            )
        ).scalar_one()
        assert row.full_name == "Alex Morgan"
        assert row.business_email == "alex@northstarweb.example"
        assert row.phone_country_code == "+1"
        assert row.phone_number == "4165550192"
        assert row.status == "pending"
        assert row.client_categories == ["Small Businesses", "E-commerce"]
        assert len(row.partnership_interests) == 2

        audit = db.execute(
            select(AuditLog).where(AuditLog.entity_id == body["application_reference"])
        ).scalar_one()
        assert audit.action == "PARTNER_APPLICATION_SUBMITTED"
        assert audit.entity_type == "AGENCY_PARTNER_APPLICATION"

    # Verify both applicant confirmation and admin notification were queued cleanly
    assert len(dispatch_calls) == 2
    applicant_call, admin_call = dispatch_calls
    assert applicant_call["recipient_email"] == "alex@northstarweb.example"
    assert applicant_call["template_id"] == "partner_application_ack"
    assert applicant_call["subject"] == "Your SiteSecura Partner Application Has Been Received"
    assert applicant_call["event_key"] == f"partner_app:{body['application_reference']}:applicant"

    assert admin_call["recipient_email"] == "partners-review@sitesecura.com"
    assert admin_call["template_id"] == "partner_application_internal"
    assert admin_call["subject"] == "New Agency Partner Application — Northstar Web Studio"
    assert admin_call["event_key"] == f"partner_app:{body['application_reference']}:admin"


def test_partner_email_templates_render_exact_required_content():
    fake_provider = FakeEmailProvider()
    svc = EmailService(provider=fake_provider)
    ack_res = svc.send_template_email(
        to_email="alex@northstarweb.example",
        template_id="partner_application_ack",
        template_context={
            "full_name": "Alex Morgan",
            "application_reference": "SP-2026-AB12CD34",
        },
    )
    assert ack_res.success is True

    admin_res = svc.send_template_email(
        to_email="partners-review@sitesecura.com",
        template_id="partner_application_internal",
        template_context={
            "full_name": "Alex Morgan",
            "business_name": "Northstar Web Studio",
            "business_email": "alex@northstarweb.example",
            "country": "Canada",
            "business_type": "Web Development Agency",
            "website_url": "https://northstarweb.example",
            "client_website_count": "6–20",
            "application_reference": "SP-2026-AB12CD34",
            "submitted_at": "2026-12-13 12:00 UTC",
            "business_description": "Maintaining 18 SMB sites in Ontario.",
            "partnership_interests": ["Refer clients and earn commission."],
        },
    )
    assert admin_res.success is True
    assert len(fake_provider.sent_messages) == 2

    ack_msg, admin_msg = fake_provider.sent_messages
    assert ack_msg.subject == "Your SiteSecura Partner Application Has Been Received"
    assert "Application Reference: SP-2026-AB12CD34" in ack_msg.text_body
    assert "does not automatically approve your participation in the program" in ack_msg.text_body
    assert "SP-2026-AB12CD34" in ack_msg.html_body

    assert admin_msg.subject == "New Agency Partner Application — Northstar Web Studio"
    assert "Northstar Web Studio" in admin_msg.html_body
    assert "SP-2026-AB12CD34" in admin_msg.html_body
    assert "Maintaining 18 SMB sites in Ontario." in admin_msg.html_body


def test_missing_required_fields_rejected():
    client = TestClient(app)
    resp = client.post("/api/v1/partner-applications", json={"full_name": "Alex"})
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "field,bad_value",
    [
        ("business_email", "not-an-email"),
        ("business_email", "missing@domain"),
        ("website_url", "javascript:alert(1)"),
        ("website_url", "ftp://northstar.example"),
        ("website_url", "northstar.example"),
        ("social_profile_url", "notaurl"),
        ("business_type", "Arbitrary Unlisted Agency"),
        ("client_website_count", "99999+"),
        ("client_categories", ["Invalid Category"]),
        ("partnership_interests", ["Give me 90% commission"]),
        ("partnership_interests", []),
        ("business_description", "A" * 1501),
        ("accuracy_confirmed", False),
        ("privacy_acknowledged", False),
    ],
)
def test_invalid_inputs_rejected_strictly(field, bad_value):
    client = TestClient(app)
    payload = _valid_payload(**{field: bad_value})
    resp = client.post("/api/v1/partner-applications", json=payload)
    assert resp.status_code == 422


def test_optional_website_and_social_urls_may_be_omitted():
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        client = TestClient(app)
        resp = client.post(
            "/api/v1/partner-applications",
            json=_valid_payload(website_url="", social_profile_url=None),
        )
    assert resp.status_code == 201
    with TestingSyncSessionLocal() as db:
        row = db.execute(select(AgencyPartnerApplication)).scalar_one()
        assert row.website_url is None
        assert row.social_profile_url is None


def test_partner_application_succeeds_without_business_description():
    """Phase 1K: submitting without business_description succeeds, stores NULL, and omits email section."""
    from app.services.email_templates.templates import render_partner_application_internal_alert

    payload = _valid_payload()
    payload.pop("business_description", None)
    dispatched_contexts = []

    def _capture_dispatch(db, **kwargs):
        dispatched_contexts.append(kwargs)
        return EmailDispatchResult(delivery_id=None, status="pending", enqueued=True)

    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        side_effect=_capture_dispatch,
    ):
        client = TestClient(app)
        resp = client.post("/api/v1/partner-applications", json=payload)

    assert resp.status_code == 201
    with TestingSyncSessionLocal() as db:
        row = db.execute(select(AgencyPartnerApplication)).scalar_one()
        assert row.business_description is None

    admin_dispatch = next(c for c in dispatched_contexts if c.get("template_id") == "partner_application_internal")
    subj, html, text = render_partner_application_internal_alert(
        full_name=admin_dispatch["template_context"]["full_name"],
        business_name=admin_dispatch["template_context"]["business_name"],
        business_email=admin_dispatch["template_context"]["business_email"],
        country=admin_dispatch["template_context"]["country"],
        business_type=admin_dispatch["template_context"]["business_type"],
        client_website_count=admin_dispatch["template_context"]["client_website_count"],
        application_reference=admin_dispatch["template_context"]["application_reference"],
        submitted_at=admin_dispatch["template_context"]["submitted_at"],
        website_url=admin_dispatch["template_context"]["website_url"],
        business_description=admin_dispatch["template_context"].get("business_description"),
        partnership_interests=admin_dispatch["template_context"].get("partnership_interests"),
    )
    assert "Business Overview" not in html
    assert "None" not in text



def test_extra_fields_including_status_or_payout_are_forbidden():
    client = TestClient(app)
    resp = client.post(
        "/api/v1/partner-applications",
        json=_valid_payload(status="approved"),
    )
    assert resp.status_code == 422


def test_honeypot_blocks_bot_submission():
    client = TestClient(app)
    resp = client.post(
        "/api/v1/partner-applications",
        json=_valid_payload(company_fax_trap="spam-bot-value"),
    )
    assert resp.status_code == 400
    with TestingSyncSessionLocal() as db:
        count = db.execute(select(func.count(AgencyPartnerApplication.id))).scalar()
        assert count == 0


def test_duplicate_identical_replay_is_idempotent_without_duplicate_records_or_emails():
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ) as mock_dispatch:
        client = TestClient(app)
        payload = _valid_payload()
        first = client.post("/api/v1/partner-applications", json=payload)
        second = client.post("/api/v1/partner-applications", json=payload)

    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["application_reference"] == second.json()["application_reference"]
    assert mock_dispatch.call_count == 2  # Only applicant + admin from the first submission

    with TestingSyncSessionLocal() as db:
        count = db.execute(select(func.count(AgencyPartnerApplication.id))).scalar()
        assert count == 1


def test_two_distinct_applications_generate_unique_references():
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        client = TestClient(app)
        r1 = client.post(
            "/api/v1/partner-applications",
            json=_valid_payload(business_email="one@agency.example", business_name="Agency One"),
        )
        r2 = client.post(
            "/api/v1/partner-applications",
            json=_valid_payload(business_email="two@agency.example", business_name="Agency Two"),
        )
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["application_reference"] != r2.json()["application_reference"]


def test_rate_limiting_enforced_per_client_host():
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        client = TestClient(app)
        for idx in range(5):
            r = client.post(
                "/api/v1/partner-applications",
                json=_valid_payload(
                    business_email=f"user{idx}@agency.example",
                    business_name=f"Agency {idx}",
                ),
            )
            assert r.status_code == 201

        blocked = client.post(
            "/api/v1/partner-applications",
            json=_valid_payload(
                business_email="user5@agency.example",
                business_name="Agency 5",
            ),
        )
    assert blocked.status_code == 429
    assert blocked.json()["detail"]["error"]["code"] == "RATE_LIMITED"


def test_email_dispatch_failure_does_not_delete_committed_application():
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        side_effect=RuntimeError("Simulated email broker outage"),
    ):
        client = TestClient(app)
        resp = client.post("/api/v1/partner-applications", json=_valid_payload())

    assert resp.status_code == 201
    body = resp.json()
    assert body["status"] == "pending"
    assert body["acknowledgement_email_status"] == "deferred"

    with TestingSyncSessionLocal() as db:
        row = db.execute(
            select(AgencyPartnerApplication).where(
                AgencyPartnerApplication.application_reference == body["application_reference"]
            )
        ).scalar_one_or_none()
        assert row is not None
        assert row.status == "pending"


def test_public_api_cannot_list_or_retrieve_applications():
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        client = TestClient(app)
        created = client.post("/api/v1/partner-applications", json=_valid_payload())
        ref = created.json()["application_reference"]

        get_list = client.get("/api/v1/partner-applications")
        get_item = client.get(f"/api/v1/partner-applications/{ref}")

    assert get_list.status_code == 405
    assert get_item.status_code == 404


def test_celery_email_queue_routing_configured():
    routes = celery_app.conf.task_routes or {}
    assert routes["app.tasks.email_tasks.process_email_delivery_task"]["queue"] == "email"
    assert routes["app.tasks.email_tasks.recover_pending_email_deliveries_task"]["queue"] == "email"
