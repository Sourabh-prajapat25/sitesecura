"""
SiteSecura - Phase 1C: Admin Agency Partner Application Management Tests

Covers all authorization, listing, searching, filtering, sorting, pagination,
status transitions, concurrency conflict protection, internal notes, audit history,
email dispatch after commit, privacy isolation, and non-provisioning guarantees.
"""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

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
from app.db.base import Base
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.partner import AgencyPartnerApplication
from app.models.user import User, Organization
from app.services.email_dispatch_service import EmailDispatchResult
from app.services.email_providers.fake import FakeEmailProvider
from app.services.email_service import EmailService
import app.services.partner_application_service as partner_service_module

TEST_DB_FILE = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "test_partner_admin.sqlite3")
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


@pytest.fixture(autouse=True)
def isolated_admin_partner_db(monkeypatch):
    async def _reset():
        async with test_async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_reset())
    _memory_rate_limits.clear()

    prev_get_db = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = _override_get_db
    monkeypatch.setattr(session_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(partner_service_module, "get_sync_db", _override_get_sync_db)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

    try:
        yield
    finally:
        if prev_get_db is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = prev_get_db
        _memory_rate_limits.clear()


@pytest.fixture(scope="module", autouse=True)
def cleanup_sqlite_file():
    yield
    test_sync_engine.dispose()
    asyncio.run(test_async_engine.dispose())
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


ADMIN_HEADERS = {"Authorization": "Bearer dev-token-partneradmin-admin"}
ADMIN2_HEADERS = {"Authorization": "Bearer dev-token-partneradmin2-admin"}
FREE_HEADERS = {"Authorization": "Bearer dev-token-normaluser-free"}
PRO_HEADERS = {"Authorization": "Bearer dev-token-prouser-pro"}
AGENCY_HEADERS = {"Authorization": "Bearer dev-token-agencysaas-agency"}


def _seed_application(
    *,
    reference: Optional[str] = None,
    full_name: str = "Jordan Taylor",
    business_email: str = "jordan@northstar.example",
    business_name: str = "Northstar Studio",
    business_type: str = "Web Development Agency",
    country: str = "Canada",
    status: str = "pending",
    client_website_count: str = "6–20",
    admin_notes: Optional[str] = None,
    created_offset_hours: int = 0,
    updated_offset_hours: int = 0,
) -> AgencyPartnerApplication:
    ref = reference or f"SP-2026-{uuid.uuid4().hex[:8].upper()}"
    now = datetime.now(timezone.utc)
    created_at = now + timedelta(hours=created_offset_hours)
    updated_at = now + timedelta(hours=updated_offset_hours)
    row = AgencyPartnerApplication(
        id=uuid.uuid4(),
        application_reference=ref,
        full_name=full_name,
        business_email=business_email,
        phone_country_code="+1",
        phone_number="4165550199",
        country=country,
        business_name=business_name,
        website_url="https://northstar.example",
        business_type=business_type,
        city="Toronto",
        region="Ontario",
        social_profile_url="https://linkedin.com/company/northstar",
        client_website_count=client_website_count,
        client_categories=["Small Businesses"],
        current_security_approach="Manual checks",
        partnership_interests=["Refer clients and earn commission."],
        business_description="Building and maintaining SMB websites across North America.",
        submission_fingerprint=uuid.uuid4().hex + uuid.uuid4().hex,
        status=status,
        admin_notes=admin_notes,
        created_at=created_at,
        updated_at=updated_at,
    )
    with TestingSyncSessionLocal() as db:
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


# =========================================================================
# 1. Authorization Gating
# =========================================================================

def test_non_admin_and_unauthenticated_blocked_from_all_partner_admin_endpoints():
    app_row = _seed_application()
    client = TestClient(app)

    endpoints = [
        ("GET", "/api/v1/admin/partner-applications/stats", None),
        ("GET", "/api/v1/admin/partner-applications", None),
        ("GET", f"/api/v1/admin/partner-applications/{app_row.id}", None),
        (
            "PATCH",
            f"/api/v1/admin/partner-applications/{app_row.id}/status",
            {"target_status": "under_review"},
        ),
        (
            "PATCH",
            f"/api/v1/admin/partner-applications/{app_row.id}/notes",
            {"admin_notes": "Secret check"},
        ),
    ]

    # Unauthenticated -> 401
    for method, url, payload in endpoints:
        r = client.request(method, url, json=payload)
        assert r.status_code == 401

    # Free user, Pro user, and existing Agency SaaS subscriber -> 403 ADMIN_ACCESS_REQUIRED
    for headers in (FREE_HEADERS, PRO_HEADERS, AGENCY_HEADERS):
        for method, url, payload in endpoints:
            r = client.request(method, url, headers=headers, json=payload)
            assert r.status_code == 403
            assert r.json()["detail"]["error"]["code"] == "ADMIN_ACCESS_REQUIRED"


def test_admin_can_fetch_stats_and_list():
    _seed_application(status="pending")
    _seed_application(status="under_review")
    _seed_application(status="approved")
    _seed_application(status="rejected")

    client = TestClient(app)
    stats_resp = client.get("/api/v1/admin/partner-applications/stats", headers=ADMIN_HEADERS)
    assert stats_resp.status_code == 200
    assert stats_resp.json() == {
        "total": 4,
        "pending": 1,
        "under_review": 1,
        "approved": 1,
        "rejected": 1,
        "withdrawn": 0,
    }


# =========================================================================
# 2. Search, Filter, Sort & Pagination
# =========================================================================

def test_listing_search_filters_sorting_and_pagination():
    a1 = _seed_application(
        reference="SP-2026-AAAA1111",
        full_name="Alice Walker",
        business_name="Alpha Web Studio",
        business_email="alice@alpha.example",
        business_type="Web Development Agency",
        country="United States",
        status="pending",
        created_offset_hours=-10,
        updated_offset_hours=-10,
    )
    a2 = _seed_application(
        reference="SP-2026-BBBB2222",
        full_name="Bob Patel",
        business_name="Beta WordPress Care",
        business_email="bob@beta.example",
        business_type="WordPress Agency",
        country="United Kingdom",
        status="under_review",
        created_offset_hours=-5,
        updated_offset_hours=2,
    )
    a3 = _seed_application(
        reference="SP-2026-CCCC3333",
        full_name="Cara Lin",
        business_name="Cloudflare Crafts",
        business_email="cara@crafts.example",
        business_type="SEO Agency",
        country="Singapore",
        status="approved",
        created_offset_hours=-1,
        updated_offset_hours=-1,
    )
    client = TestClient(app)

    # Search by reference, business name, and email
    r_ref = client.get(
        "/api/v1/admin/partner-applications?search=BBBB2222", headers=ADMIN_HEADERS
    )
    assert r_ref.status_code == 200
    assert [i["application_reference"] for i in r_ref.json()["items"]] == ["SP-2026-BBBB2222"]

    r_biz = client.get(
        "/api/v1/admin/partner-applications?search=Alpha%20Web", headers=ADMIN_HEADERS
    )
    assert [i["id"] for i in r_biz.json()["items"]] == [str(a1.id)]

    r_email = client.get(
        "/api/v1/admin/partner-applications?search=cara@crafts.example", headers=ADMIN_HEADERS
    )
    assert [i["id"] for i in r_email.json()["items"]] == [str(a3.id)]

    # Filter by status and business_type
    r_st = client.get(
        "/api/v1/admin/partner-applications?status=under_review", headers=ADMIN_HEADERS
    )
    assert [i["id"] for i in r_st.json()["items"]] == [str(a2.id)]

    r_bt = client.get(
        "/api/v1/admin/partner-applications?business_type=SEO%20Agency", headers=ADMIN_HEADERS
    )
    assert [i["id"] for i in r_bt.json()["items"]] == [str(a3.id)]

    # Sorting allowlist (oldest, newest, recently_updated, and reject arbitrary sort)
    r_oldest = client.get(
        "/api/v1/admin/partner-applications?sort=oldest", headers=ADMIN_HEADERS
    )
    assert [i["id"] for i in r_oldest.json()["items"]] == [str(a1.id), str(a2.id), str(a3.id)]

    r_updated = client.get(
        "/api/v1/admin/partner-applications?sort=recently_updated", headers=ADMIN_HEADERS
    )
    assert r_updated.json()["items"][0]["id"] == str(a2.id)

    r_bad_sort = client.get(
        "/api/v1/admin/partner-applications?sort=created_at;DROP%20TABLE", headers=ADMIN_HEADERS
    )
    assert r_bad_sort.status_code == 400

    # Pagination + invalid page size
    p1 = client.get(
        "/api/v1/admin/partner-applications?page=1&page_size=2", headers=ADMIN_HEADERS
    )
    p2 = client.get(
        "/api/v1/admin/partner-applications?page=2&page_size=2", headers=ADMIN_HEADERS
    )
    assert p1.status_code == 200 and len(p1.json()["items"]) == 2
    assert p1.json()["total"] == 3 and p1.json()["total_pages"] == 2
    assert len(p2.json()["items"]) == 1

    # List payload must not expose private notes, full description, or phone
    first_item = p1.json()["items"][0]
    assert "admin_notes" not in first_item
    assert "business_description" not in first_item
    assert "phone_number" not in first_item

    r_bad_size = client.get(
        "/api/v1/admin/partner-applications?page_size=101", headers=ADMIN_HEADERS
    )
    assert r_bad_size.status_code == 422


# =========================================================================
# 3. Detail View & Private Notes Isolation
# =========================================================================

def test_detail_exposes_all_fields_and_private_notes_to_admin_only():
    row = _seed_application(admin_notes="Private verification memo")
    client = TestClient(app)

    detail = client.get(
        f"/api/v1/admin/partner-applications/{row.id}", headers=ADMIN_HEADERS
    )
    assert detail.status_code == 200
    body = detail.json()
    assert body["application_reference"] == row.application_reference
    assert body["business_email"] == "jordan@northstar.example"
    assert body["admin_notes"] == "Private verification memo"
    assert body["phone_country_code"] == "+1"
    assert body["phone_number"] == "4165550199"

    # Public endpoint must not list or expose private notes
    assert client.get("/api/v1/partner-applications").status_code == 405
    assert client.get(f"/api/v1/partner-applications/{row.id}").status_code == 404


# =========================================================================
# 4. Status Transitions, Concurrency Conflict, Emails, & Audit History
# =========================================================================

def test_status_transitions_approval_does_not_create_partner_account_and_sends_email():
    row = _seed_application(status="pending")
    dispatch_calls = []

    def _capture_dispatch(db, **kwargs):
        committed = db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == row.id)
        ).scalar_one()
        assert committed.status == "approved", "Email dispatched before status committed!"
        dispatch_calls.append(kwargs)
        return EmailDispatchResult(delivery_id=None, status="pending", enqueued=True)

    client = TestClient(app)

    # 1. pending -> under_review (no decision email sent)
    with patch.object(partner_service_module.EmailDispatchService, "dispatch_email", side_effect=_capture_dispatch):
        r_rev = client.patch(
            f"/api/v1/admin/partner-applications/{row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "under_review", "expected_current_status": "pending"},
        )
    assert r_rev.status_code == 200
    assert r_rev.json()["new_status"] == "under_review"
    assert r_rev.json()["notification_email_status"] == "skipped"
    assert len(dispatch_calls) == 0

    # Count users/orgs before approval to confirm Phase 1C creates ZERO partner accounts
    with TestingSyncSessionLocal() as db:
        users_before = db.execute(select(func.count(User.id))).scalar()
        orgs_before = db.execute(select(func.count(Organization.id))).scalar()

    # 2. under_review -> approved (dispatches approval email post-commit)
    with patch.object(partner_service_module.EmailDispatchService, "dispatch_email", side_effect=_capture_dispatch):
        r_app = client.patch(
            f"/api/v1/admin/partner-applications/{row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "approved", "expected_current_status": "under_review"},
        )
    assert r_app.status_code == 200
    app_body = r_app.json()
    assert app_body["previous_status"] == "under_review"
    assert app_body["new_status"] == "approved"
    assert app_body["notification_email_status"] == "queued"
    assert app_body["application"]["reviewer"]["email"] == "partneradmin@example.com"
    assert app_body["application"]["reviewed_at"] is not None

    assert len(dispatch_calls) == 1
    assert dispatch_calls[0]["template_id"] == "partner_application_approved"
    assert (
        dispatch_calls[0]["subject"]
        == "Your SiteSecura Agency Partner Application Has Been Approved"
    )
    assert dispatch_calls[0]["event_key"] == f"partner_app:{row.application_reference}:approved"

    # Confirm no user or org was provisioned for the applicant upon approval
    with TestingSyncSessionLocal() as db:
        users_after = db.execute(select(func.count(User.id))).scalar()
        orgs_after = db.execute(select(func.count(Organization.id))).scalar()
        assert users_after == users_before
        assert orgs_after == orgs_before
        applicant_user = db.execute(
            select(User).where(User.email == row.business_email)
        ).scalar_one_or_none()
        assert applicant_user is None

    # 3. Disallow approved -> rejected
    r_invalid = client.patch(
        f"/api/v1/admin/partner-applications/{row.id}/status",
        headers=ADMIN_HEADERS,
        json={"target_status": "rejected"},
    )
    assert r_invalid.status_code == 409
    assert r_invalid.json()["detail"]["error"]["code"] == "INVALID_STATUS_TRANSITION"


def test_rejection_stores_private_reason_without_exposing_to_applicant_email():
    row = _seed_application(status="pending")
    private_reason = "Domain verification failed during manual agency vetting."
    client = TestClient(app)

    fake_provider = FakeEmailProvider()
    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ) as mock_dispatch:
        resp = client.patch(
            f"/api/v1/admin/partner-applications/{row.id}/status",
            headers=ADMIN_HEADERS,
            json={
                "target_status": "rejected",
                "expected_current_status": "pending",
                "rejection_reason": private_reason,
            },
        )
    assert resp.status_code == 200
    assert resp.json()["new_status"] == "rejected"
    assert private_reason in (resp.json()["application"]["admin_notes"] or "")
    rejection_calls = [
        c for c in mock_dispatch.call_args_list
        if c.kwargs.get("template_id") == "partner_application_rejected"
    ]
    assert len(rejection_calls) == 1
    ctx = rejection_calls[0].kwargs["template_context"]
    assert "rejection_reason" not in ctx
    assert "admin_notes" not in ctx

    # Also verify actual rendered template excludes notes & matches Section 11
    svc = EmailService(provider=fake_provider)
    svc.send_template_email(
        to_email=row.business_email,
        template_id="partner_application_rejected",
        template_context=ctx,
    )
    msg = fake_provider.sent_messages[0]
    assert msg.subject == "Update on Your SiteSecura Partner Application"
    assert private_reason not in msg.html_body
    assert private_reason not in msg.text_body

    # Disallow rejected -> approved
    r_back = client.patch(
        f"/api/v1/admin/partner-applications/{row.id}/status",
        headers=ADMIN_HEADERS,
        json={"target_status": "approved"},
    )
    assert r_back.status_code == 409


def test_concurrent_conflicting_status_updates_rejected_cleanly():
    row = _seed_application(status="pending")
    client = TestClient(app)

    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        return_value=EmailDispatchResult(delivery_id=None, status="pending", enqueued=True),
    ):
        # Admin 1 approves first
        first = client.patch(
            f"/api/v1/admin/partner-applications/{row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "approved", "expected_current_status": "pending"},
        )
        # Admin 2 still holds stale expected_current_status="pending" and clicks reject
        second = client.patch(
            f"/api/v1/admin/partner-applications/{row.id}/status",
            headers=ADMIN2_HEADERS,
            json={
                "target_status": "rejected",
                "expected_current_status": "pending",
                "rejection_reason": "Stale conflict test",
            },
        )

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["detail"]["error"]["code"] == "STATUS_CONFLICT"

    detail = client.get(
        f"/api/v1/admin/partner-applications/{row.id}", headers=ADMIN_HEADERS
    ).json()
    assert detail["status"] == "approved"
    assert detail["reviewer"]["email"] == "partneradmin@example.com"


def test_email_dispatch_failure_does_not_rollback_status_change():
    row = _seed_application(status="pending")
    client = TestClient(app)

    with patch.object(
        partner_service_module.EmailDispatchService,
        "dispatch_email",
        side_effect=RuntimeError("Simulated broker outage"),
    ):
        resp = client.patch(
            f"/api/v1/admin/partner-applications/{row.id}/status",
            headers=ADMIN_HEADERS,
            json={"target_status": "approved", "expected_current_status": "pending"},
        )

    assert resp.status_code == 200
    assert resp.json()["new_status"] == "approved"
    assert resp.json()["notification_email_status"] == "deferred"

    with TestingSyncSessionLocal() as db:
        persisted = db.execute(
            select(AgencyPartnerApplication).where(AgencyPartnerApplication.id == row.id)
        ).scalar_one()
        assert persisted.status == "approved"


def test_notes_create_update_validation_and_audit_history():
    row = _seed_application(status="pending")
    client = TestClient(app)

    # Create notes
    r1 = client.patch(
        f"/api/v1/admin/partner-applications/{row.id}/notes",
        headers=ADMIN_HEADERS,
        json={"admin_notes": "Verified agency portfolio domain."},
    )
    assert r1.status_code == 200
    assert r1.json()["admin_notes"] == "Verified agency portfolio domain."
    assert r1.json()["notes_updated_by"]["email"] == "partneradmin@example.com"
    assert r1.json()["notes_updated_at"] is not None

    # Update notes by second admin
    r2 = client.patch(
        f"/api/v1/admin/partner-applications/{row.id}/notes",
        headers=ADMIN2_HEADERS,
        json={"admin_notes": "Confirmed 12 SMB WordPress retainers."},
    )
    assert r2.status_code == 200
    assert r2.json()["admin_notes"] == "Confirmed 12 SMB WordPress retainers."
    assert r2.json()["notes_updated_by"]["email"] == "partneradmin2@example.com"
    assert len(r2.json()["audit_history"]) == 2
    assert r2.json()["audit_history"][0]["action"] == "PARTNER_APPLICATION_NOTES_UPDATED"

    # Reject overly long notes (>4000 chars)
    r_bad = client.patch(
        f"/api/v1/admin/partner-applications/{row.id}/notes",
        headers=ADMIN_HEADERS,
        json={"admin_notes": "X" * 4001},
    )
    assert r_bad.status_code == 422

    # Audit logs cannot be modified via public or admin partner routes
    audit_id = r2.json()["audit_history"][0]["id"]
    assert client.patch(f"/api/v1/admin/audit-logs/{audit_id}", headers=ADMIN_HEADERS, json={}).status_code == 404


def test_invalid_target_status_rejected():
    row = _seed_application(status="pending")
    client = TestClient(app)
    resp = client.patch(
        f"/api/v1/admin/partner-applications/{row.id}/status",
        headers=ADMIN_HEADERS,
        json={"target_status": "withdrawn"},
    )
    assert resp.status_code == 422
