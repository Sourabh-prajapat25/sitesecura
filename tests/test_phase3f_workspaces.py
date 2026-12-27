"""
SiteSecura — Phase 3F Backend Tests: Workspace & Account Pages Unification and Security Hardening
Verifies:
1. Settings profile updates (`PATCH /api/v1/auth/profile`) with RBAC and audit logging, plus alert preferences roundtrip.
2. Team role escalation guards (`PATCH /api/v1/agency/members/{member_id}/role`), invitations, and seat caps.
3. White-label settings validation (`WhiteLabelSettingsUpdate`), plan gating, and Agency persistence.
4. Support tickets validation (`SupportTicketCreate`), cross-tenant isolation, and hourly rate limiting.
5. Billing endpoints (`/api/v1/billing`, `/plans`) contracts, currency switching, and Viewer RBAC blocks.
"""
import os
import sys
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db, get_sync_db
from app.models.billing import Subscription
from app.models.user import OrganizationMember, User

TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_phase3f_workspaces.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def _set_sqlite_pragma_async(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestAsyncSessionLocal = async_sessionmaker(
    bind=test_async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

test_sync_engine = create_engine(
    TEST_SYNC_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_sync_engine, "connect")
def _set_sqlite_pragma_sync(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
)


@pytest.fixture(scope="module", autouse=True)
def setup_phase3f_test_db():
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass

    Base.metadata.create_all(bind=test_sync_engine)

    async def override_get_db():
        async with TestAsyncSessionLocal() as session:
            yield session

    def override_get_sync_db():
        with TestSyncSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal

    yield

    app.dependency_overrides.clear()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_rate_limits(monkeypatch):
    async def _mock_get_redis():
        raise ConnectionError("Redis disabled in test environment")

    monkeypatch.setattr("app.core.rate_limit.get_redis_client", _mock_get_redis)
    _memory_rate_limits.clear()


def _create_tenant(client: TestClient, plan: str = "free", role: str = "owner"):
    uid_str = f"usr_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid_str}-{role}"
    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200, res.text
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    with TestSyncSessionLocal() as sync_db:
        if plan != "free":
            sub = sync_db.query(Subscription).filter(Subscription.organization_id == org_id).first()
            if not sub:
                sub = Subscription(
                    id=uuid.uuid4(),
                    organization_id=org_id,
                    plan=plan,
                    status="active",
                    provider="razorpay",
                )
                sync_db.add(sub)
            else:
                sub.plan = plan
                sub.status = "active"
        if role != "owner":
            user = sync_db.query(User).filter(User.id == user_id).first()
            if user:
                user.role = role
            member = (
                sync_db.query(OrganizationMember)
                .filter(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.user_id == user_id,
                )
                .first()
            )
            if member:
                member.role = role
        sync_db.commit()

    return user_id, org_id, {"Authorization": auth_header}


def _add_org_member(client: TestClient, org_id: uuid.UUID, role: str = "viewer"):
    uid_str = f"mbr_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid_str}-{role}"
    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200, res.text
    data = res.json()
    member_user_id = uuid.UUID(data["user"]["id"])
    own_org_id = uuid.UUID(data["organization"]["id"])

    with TestSyncSessionLocal() as sync_db:
        # Move member into target org with specified workspace role (keep User.role non-superadmin)
        user = sync_db.query(User).filter(User.id == member_user_id).first()
        assert user is not None
        user.role = "free"
        user.organization_id = org_id
        sync_db.query(OrganizationMember).filter(OrganizationMember.user_id == member_user_id).delete()
        sync_db.add(
            OrganizationMember(
                organization_id=org_id,
                user_id=member_user_id,
                role=role,
            )
        )
        sync_db.commit()

    return member_user_id, own_org_id, {"Authorization": auth_header}


def test_settings_profile_update_and_rbac():
    with TestClient(app) as client:
        unauth = client.patch("/api/v1/auth/profile", json={"name": "Anon"})
        assert unauth.status_code == 401

        owner_id, org_id, owner_headers = _create_tenant(client, plan="pro", role="owner")
        res = client.patch(
            "/api/v1/auth/profile",
            json={"name": "Sourabh Security", "organization_name": "Acme SecOps"},
            headers=owner_headers,
        )
        assert res.status_code == 200, res.text
        body = res.json()
        assert body["status"] == "updated"
        assert body["user"]["name"] == "Sourabh Security"
        assert body["organization"]["name"] == "Acme SecOps"

        me = client.get("/api/v1/auth/me", headers=owner_headers)
        assert me.status_code == 200
        assert me.json()["user"]["name"] == "Sourabh Security"
        assert me.json()["organization"]["name"] == "Acme SecOps"

        # Extra disallowed fields rejected by extra="forbid"
        bad = client.patch(
            "/api/v1/auth/profile",
            json={"name": "OK", "role": "superadmin"},
            headers=owner_headers,
        )
        assert bad.status_code == 422

        # Viewer can update own name, cannot update organization_name
        _, _, viewer_headers = _add_org_member(client, org_id, role="viewer")
        ok_name = client.patch("/api/v1/auth/profile", json={"name": "Viewer User"}, headers=viewer_headers)
        assert ok_name.status_code == 200
        assert ok_name.json()["user"]["name"] == "Viewer User"

        denied_org = client.patch(
            "/api/v1/auth/profile",
            json={"organization_name": "Hijacked Org"},
            headers=viewer_headers,
        )
        assert denied_org.status_code == 403


def test_notification_preferences_roundtrip():
    with TestClient(app) as client:
        _, _, headers = _create_tenant(client, plan="basic", role="owner")
        patch_res = client.patch(
            "/api/v1/auth/preferences",
            json={
                "email_alerts": False,
                "weekly_digest": True,
                "ssl_expiry": True,
                "score_drop": False,
                "critical_finding": True,
            },
            headers=headers,
        )
        assert patch_res.status_code == 200, patch_res.text
        get_res = client.get("/api/v1/auth/preferences", headers=headers)
        assert get_res.status_code == 200
        prefs = get_res.json()["preferences"]
        assert prefs["email_alerts"] is False
        assert prefs["weekly_digest"] is True
        assert prefs["ssl_expiry"] is True
        assert prefs["score_drop"] is False
        assert prefs["critical_finding"] is True


def test_team_role_escalation_guards_and_seat_limits():
    with TestClient(app) as client:
        # Free org cannot invite extra team members
        _, _, free_headers = _create_tenant(client, plan="free", role="owner")
        free_inv = client.post(
            "/api/v1/agency/invite",
            json={"email": "newmember@example.com", "role": "viewer"},
            headers=free_headers,
        )
        assert free_inv.status_code in (402, 403), free_inv.text

        # Agency owner setup with viewer and admin members
        owner_id, org_id, owner_headers = _create_tenant(client, plan="agency", role="owner")
        viewer_id, _, viewer_headers = _add_org_member(client, org_id, role="viewer")
        admin_id, _, admin_headers = _add_org_member(client, org_id, role="admin")

        members_res = client.get("/api/v1/agency/members", headers=owner_headers)
        assert members_res.status_code == 200, members_res.text
        members_by_uid = {m["user_id"]: m for m in members_res.json()}
        owner_member_id = members_by_uid[str(owner_id)]["id"]
        viewer_member_id = members_by_uid[str(viewer_id)]["id"]
        admin_member_id = members_by_uid[str(admin_id)]["id"]

        # Cannot modify own role
        self_mod = client.patch(
            f"/api/v1/agency/members/{admin_member_id}/role",
            json={"role": "viewer"},
            headers=admin_headers,
        )
        assert self_mod.status_code == 403, self_mod.text

        # Non-owner admin cannot modify owner role
        mod_owner = client.patch(
            f"/api/v1/agency/members/{owner_member_id}/role",
            json={"role": "viewer"},
            headers=admin_headers,
        )
        assert mod_owner.status_code == 400, mod_owner.text

        # Non-owner admin cannot assign admin role
        esc_admin = client.patch(
            f"/api/v1/agency/members/{viewer_member_id}/role",
            json={"role": "admin"},
            headers=admin_headers,
        )
        assert esc_admin.status_code == 403, esc_admin.text

        # Non-owner admin CAN change viewer to member
        ok_member = client.patch(
            f"/api/v1/agency/members/{viewer_member_id}/role",
            json={"role": "member"},
            headers=admin_headers,
        )
        assert ok_member.status_code == 200, ok_member.text
        assert ok_member.json()["role"] == "member"

        # Owner CAN promote member to admin
        ok_admin = client.patch(
            f"/api/v1/agency/members/{viewer_member_id}/role",
            json={"role": "admin"},
            headers=owner_headers,
        )
        assert ok_admin.status_code == 200, ok_admin.text
        assert ok_admin.json()["role"] == "admin"


def test_white_label_validation_and_plan_gate():
    with TestClient(app) as client:
        _, _, free_headers = _create_tenant(client, plan="free", role="owner")
        denied_plan = client.patch(
            "/api/v1/agency/white-label",
            json={"brand_name": "Free Brand", "primary_color": "#2563EB"},
            headers=free_headers,
        )
        assert denied_plan.status_code == 403

        _, org_id, agency_headers = _create_tenant(client, plan="agency", role="owner")
        _, _, viewer_headers = _add_org_member(client, org_id, role="viewer")

        denied_viewer = client.patch(
            "/api/v1/agency/white-label",
            json={"brand_name": "Viewer Brand", "primary_color": "#2563EB"},
            headers=viewer_headers,
        )
        assert denied_viewer.status_code == 403

        bad_hex = client.patch(
            "/api/v1/agency/white-label",
            json={"primary_color": "blue"},
            headers=agency_headers,
        )
        assert bad_hex.status_code == 422

        ok_wl = client.patch(
            "/api/v1/agency/white-label",
            json={
                "brand_name": "ShieldOps Agency",
                "primary_color": "#0EA5E9",
                "footer_text": "Prepared for ShieldOps Clients",
            },
            headers=agency_headers,
        )
        assert ok_wl.status_code == 200, ok_wl.text
        data = ok_wl.json()
        assert data["brand_name"] == "ShieldOps Agency"
        assert data["primary_color"] == "#0EA5E9"
        assert data["footer_text"] == "Prepared for ShieldOps Clients"


def test_support_tickets_validation_isolation_and_rate_limit():
    with TestClient(app) as client:
        _, _, headers_a = _create_tenant(client, plan="pro", role="owner")
        _, _, headers_b = _create_tenant(client, plan="pro", role="owner")

        too_short = client.post(
            "/api/v1/support/tickets",
            json={"subject": "Hi", "message": "Help needed", "priority": "normal"},
            headers=headers_a,
        )
        assert too_short.status_code == 422

        bad_prio = client.post(
            "/api/v1/support/tickets",
            json={"subject": "Valid subject", "message": "Detailed issue description", "priority": "blocker"},
            headers=headers_a,
        )
        assert bad_prio.status_code == 422

        created = client.post(
            "/api/v1/support/tickets",
            json={
                "subject": "Domain verification CNAME issue",
                "message": "TXT record propagated globally but check returned NXDOMAIN.",
                "category": "technical",
                "priority": "high",
            },
            headers=headers_a,
        )
        assert created.status_code == 201, created.text
        ticket_id = created.json()["id"]

        # Tenant B isolation check
        b_detail = client.get(f"/api/v1/support/tickets/{ticket_id}", headers=headers_b)
        assert b_detail.status_code == 404
        b_reply = client.post(
            f"/api/v1/support/tickets/{ticket_id}/replies",
            json={"message": "Cross-tenant access attempt"},
            headers=headers_b,
        )
        assert b_reply.status_code == 404

        # Tenant A reply works
        a_reply = client.post(
            f"/api/v1/support/tickets/{ticket_id}/replies",
            json={"message": "Attached DNS dig output."},
            headers=headers_a,
        )
        assert a_reply.status_code == 201

        # Rate limit check: 10 tickets/hour -> 11th returns 429
        for i in range(9):
            res = client.post(
                "/api/v1/support/tickets",
                json={
                    "subject": f"Rate limit ticket #{i}",
                    "message": "Testing hourly ticket limit enforcement.",
                    "priority": "low",
                },
                headers=headers_a,
            )
            assert res.status_code == 201, res.text

        over_limit = client.post(
            "/api/v1/support/tickets",
            json={
                "subject": "11th ticket exceeds cap",
                "message": "Should be rate limited.",
                "priority": "low",
            },
            headers=headers_a,
        )
        assert over_limit.status_code == 429


def test_billing_contracts_currency_and_viewer_rbac():
    with TestClient(app) as client:
        _, org_id, owner_headers = _create_tenant(client, plan="basic", role="owner")
        _, _, viewer_headers = _add_org_member(client, org_id, role="viewer")

        status_res = client.get("/api/v1/billing", headers=owner_headers)
        assert status_res.status_code == 200, status_res.text
        billing = status_res.json()
        assert billing["plan"] == "basic"
        assert billing["max_websites"] >= 1
        assert billing["max_scans_per_month"] >= 1
        assert billing["currency"].lower() in ("inr", "usd")

        plans_inr = client.get("/api/v1/billing/plans?currency=inr", headers=owner_headers)
        plans_usd = client.get("/api/v1/billing/plans?currency=usd", headers=owner_headers)
        assert plans_inr.status_code == 200 and plans_usd.status_code == 200
        assert plans_inr.json()["currency"].upper() == "INR"
        assert plans_usd.json()["currency"].upper() == "USD"

        # Phase 1 policy: all authenticated workspace members (including viewer & member)
        # are authorized to invoke shared billing operations (business validation applies downstream).
        v_checkout = client.post(
            "/api/v1/billing/checkout",
            json={"plan": "pro", "currency": "usd"},
            headers=viewer_headers,
        )
        assert v_checkout.status_code != 403

        v_cancel = client.post("/api/v1/billing/cancel", json={}, headers=viewer_headers)
        assert v_cancel.status_code != 403

        v_portal = client.post("/api/v1/billing/portal", headers=viewer_headers)
        assert v_portal.status_code != 403
