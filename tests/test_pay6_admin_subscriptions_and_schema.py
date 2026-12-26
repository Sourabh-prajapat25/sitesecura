"""
SiteSecura PAY-6 Verification Suite:
Workstream A — Admin Subscription & Billing Operations:
  - Platform-admin RBAC enforcement across all new endpoints
  - Currency-separated overview metrics (INR vs USD, zero cross-currency summation)
  - Server-side directory search, filtering, sorting & pagination + backward compatibility
  - Masked detail inspection, capability flags, read-only/deferred refund policy
  - Audited Dodo reconciliation, provider cancellation, failed webhook resync & fail-closed guards

Workstream B — ORM / Alembic Schema Alignment:
  - Single linear Alembic head (030_blog_performance_indexes on top of 029_align_subscriptions_billing_indexes)
  - Organization.onboarding_status & Subscription indexes/uniqueness parity
  - Idempotent upgrade / downgrade / re-upgrade verification on isolated SQLite DB
"""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
from unittest.mock import MagicMock, patch
import uuid

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parent.parent
API_ROOT = REPO_ROOT / "apps" / "api"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

from apps.api.main import app
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
import app.db.session as session_module
from app.db.session import get_db
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription, UsageRecord
from app.models.email import EmailDelivery
from app.models.user import Organization, OrganizationMember, User


@pytest.fixture()
def pay6_env(tmp_path):
    """Creates an isolated async + sync SQLite DB and cleanly restores FastAPI dependency overrides."""
    db_file = tmp_path / "pay6_test.db"
    async_url = f"sqlite+aiosqlite:///{db_file}"
    sync_url = f"sqlite:///{db_file}"

    sync_engine = create_engine(sync_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=sync_engine)
    SyncSession = sessionmaker(bind=sync_engine, autocommit=False, autoflush=False, expire_on_commit=False)

    async_engine = create_async_engine(async_url, connect_args={"check_same_thread": False})
    AsyncTestingSession = async_sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    state = {"role": "admin", "user": None, "org": None, "member": None}

    with SyncSession() as db:
        admin_user = User(
            id=uuid.uuid4(),
            firebase_uid="pay6-admin-uid",
            email="platform-admin@sitesecura.test",
            name="Platform Admin",
            role="admin",
            is_active=True,
        )
        admin_org = Organization(
            id=uuid.uuid4(),
            name="Platform Ops Org",
            type="personal",
            owner_id=admin_user.id,
            onboarding_status="completed",
        )
        db.add_all([admin_user, admin_org])
        db.flush()
        admin_member = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=admin_org.id,
            user_id=admin_user.id,
            role="owner",
        )
        regular_user = User(
            id=uuid.uuid4(),
            firebase_uid="pay6-user-uid",
            email="customer@acme.test",
            name="Customer Owner",
            role="free",
            is_active=True,
        )
        regular_org = Organization(
            id=uuid.uuid4(),
            name="Regular Customer Org",
            type="personal",
            owner_id=regular_user.id,
            onboarding_status="completed",
        )
        db.add_all([admin_member, regular_user, regular_org])
        db.flush()
        regular_member = OrganizationMember(
            id=uuid.uuid4(),
            organization_id=regular_org.id,
            user_id=regular_user.id,
            role="owner",
        )
        db.add(regular_member)
        db.commit()
        db.refresh(admin_user)
        db.refresh(admin_org)
        db.refresh(admin_member)
        db.refresh(regular_user)
        db.refresh(regular_org)
        db.refresh(regular_member)
        state["admin_ctx"] = (admin_user, admin_org, admin_member)
        state["user_ctx"] = (regular_user, regular_org, regular_member)

    async def _override_db():
        async with AsyncTestingSession() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    async def _override_auth():
        u, o, m = state["admin_ctx"] if state["role"] == "admin" else state["user_ctx"]
        return AuthContext(user=u, organization=o, membership=m, plan=(u.role or "free"), role=m.role)

    prev_overrides = dict(app.dependency_overrides)
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_auth_context] = _override_auth
    _memory_rate_limits.clear()

    client = TestClient(app)
    yield {
        "client": client,
        "SyncSession": SyncSession,
        "set_role": lambda r: state.__setitem__("role", r),
        "admin_user": state["admin_ctx"][0],
    }

    app.dependency_overrides.clear()
    app.dependency_overrides.update(prev_overrides)
    _memory_rate_limits.clear()
    asyncio.run(async_engine.dispose())
    sync_engine.dispose()


def _seed_tenant_subscription(
    db,
    *,
    org_name: str,
    owner_email: str,
    plan: str,
    status: str,
    provider: str,
    currency: str,
    interval: str = "month",
    amount_cents: int | None = None,
    provider_customer_id: str | None = None,
    provider_subscription_id: str | None = None,
    razorpay_subscription_id: str | None = None,
    cancel_at_period_end: bool = False,
):
    now = datetime.now(timezone.utc)
    user = User(
        id=uuid.uuid4(),
        firebase_uid=f"uid-{uuid.uuid4().hex[:10]}",
        email=owner_email,
        name=org_name,
        role=plan,
        is_active=True,
    )
    org = Organization(
        id=uuid.uuid4(),
        name=org_name,
        type="agency" if plan == "agency" else "personal",
        owner_id=user.id,
        onboarding_status="completed",
    )
    db.add_all([user, org])
    db.flush()
    db.add(OrganizationMember(id=uuid.uuid4(), organization_id=org.id, user_id=user.id, role="owner"))
    sub = Subscription(
        id=uuid.uuid4(),
        organization_id=org.id,
        provider=provider,
        currency=currency,
        billing_interval=interval,
        amount_cents=amount_cents,
        provider_customer_id=provider_customer_id,
        provider_subscription_id=provider_subscription_id,
        razorpay_subscription_id=razorpay_subscription_id,
        plan=plan,
        status=status,
        current_period_start=now - timedelta(days=10),
        current_period_end=now + timedelta(days=20),
        cancel_at_period_end=cancel_at_period_end,
        last_webhook_event_at=now - timedelta(hours=2),
        last_payment_succeeded_at=now - timedelta(days=10) if plan != "free" else None,
    )
    db.add(sub)
    db.flush()
    return user, org, sub


# =========================================================================
# Workstream B — ORM / Alembic Schema Alignment Tests
# =========================================================================

def test_workstream_b_alembic_single_head_and_orm_parity():
    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert len(heads) == 1, f"Expected a single coherent Alembic head, got {heads}"
    assert heads == ["031_featured_badges"]

    # Walk full linear chain from head to base to ensure zero missing parents or orphaned branches
    chain = [rev.revision for rev in script.walk_revisions()]
    assert chain[0] == "031_featured_badges"
    assert len(chain) == 31

    rev_031 = script.get_revision("031_featured_badges")
    assert rev_031 is not None
    assert rev_031.down_revision == "030_blog_performance_indexes"

    rev_030 = script.get_revision("030_blog_performance_indexes")
    assert rev_030 is not None
    assert rev_030.down_revision == "029_align_subscriptions_billing_indexes"

    rev_029 = script.get_revision("029_align_subscriptions_billing_indexes")
    assert rev_029 is not None
    assert rev_029.down_revision == "028_nullable_referral_relationship_description"

    # Organization ORM includes migration 013 onboarding_status
    assert "onboarding_status" in Organization.__table__.columns
    col = Organization.__table__.columns["onboarding_status"]
    assert col.nullable is False

    # Subscription ORM matches 001 uniqueness + 014 composite/custom index names + 029 lookup indexes
    sub_indexes = {idx.name: (tuple(c.name for c in idx.columns), bool(idx.unique)) for idx in Subscription.__table__.indexes}
    assert sub_indexes["ix_subscriptions_provider_sub_id"] == (("provider", "provider_subscription_id"), False)
    assert sub_indexes["ix_subscriptions_razorpay_sub_id"] == (("razorpay_subscription_id",), False)
    assert sub_indexes["ix_subscriptions_provider_customer_id"] == (("provider_customer_id",), False)
    assert sub_indexes["ix_subscriptions_provider_subscription_id"] == (("provider_subscription_id",), False)
    assert sub_indexes["ix_subscriptions_razorpay_customer_id"] == (("razorpay_customer_id",), False)
    assert sub_indexes["ix_subscriptions_stripe_customer_id"] == (("stripe_customer_id",), True)
    assert sub_indexes["ix_subscriptions_stripe_subscription_id"] == (("stripe_subscription_id",), True)


def test_workstream_b_migration_029_upgrade_downgrade_roundtrip(tmp_path, monkeypatch):
    db_file = tmp_path / "mig_029_roundtrip.db"
    sync_url = f"sqlite:///{db_file}"
    async_url = f"sqlite+aiosqlite:///{db_file}"
    eng = create_engine(sync_url)
    Base.metadata.create_all(eng)
    # Simulate DB right at 028 before 029 added the 3 lookup indexes
    with eng.begin() as conn:
        for idx_name in (
            "ix_subscriptions_provider_customer_id",
            "ix_subscriptions_provider_subscription_id",
            "ix_subscriptions_razorpay_customer_id",
        ):
            conn.exec_driver_sql(f"DROP INDEX IF EXISTS {idx_name}")

    test_async_eng = create_async_engine(async_url)
    monkeypatch.setattr(session_module, "async_engine", test_async_eng)

    cfg = Config(str(API_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", async_url)

    try:
        command.stamp(cfg, "028_nullable_referral_relationship_description")
        command.upgrade(cfg, "head")
        up_idxs = {i["name"] for i in inspect(eng).get_indexes("subscriptions")}
        assert {
            "ix_subscriptions_provider_customer_id",
            "ix_subscriptions_provider_subscription_id",
            "ix_subscriptions_razorpay_customer_id",
        } <= up_idxs

        command.downgrade(cfg, "028_nullable_referral_relationship_description")
        down_idxs = {i["name"] for i in inspect(eng).get_indexes("subscriptions")}
        assert "ix_subscriptions_provider_customer_id" not in down_idxs

        command.upgrade(cfg, "head")
        up2_idxs = {i["name"] for i in inspect(eng).get_indexes("subscriptions")}
        assert "ix_subscriptions_provider_customer_id" in up2_idxs
    finally:
        asyncio.run(test_async_eng.dispose())
        eng.dispose()


# =========================================================================
# Workstream A — RBAC, Overview, Directory, Detail & Safe Actions
# =========================================================================

def test_admin_subscription_endpoints_enforce_platform_admin_rbac(pay6_env):
    client = pay6_env["client"]
    pay6_env["set_role"]("user")
    sub_id = uuid.uuid4()
    wh_id = uuid.uuid4()

    assert client.get("/api/v1/admin/subscriptions/overview").status_code == 403
    assert client.get("/api/v1/admin/subscriptions/directory").status_code == 403
    assert client.get(f"/api/v1/admin/subscriptions/{sub_id}").status_code == 403
    assert client.post(f"/api/v1/admin/subscriptions/{sub_id}/reconcile", json={"reason": "valid reason"}).status_code == 403
    assert client.post(
        f"/api/v1/admin/subscriptions/{sub_id}/cancel",
        json={"cancel_at_period_end": True, "reason": "valid reason"},
    ).status_code == 403
    assert client.post(
        f"/api/v1/admin/subscriptions/webhooks/{wh_id}/retry",
        json={"reason": "valid reason"},
    ).status_code == 403


def test_overview_currency_isolation_and_directory_filters(pay6_env, monkeypatch):
    client = pay6_env["client"]
    SyncSession = pay6_env["SyncSession"]
    now = datetime.now(timezone.utc)

    with SyncSession() as db:
        _, rzp_org, rzp_sub = _seed_tenant_subscription(
            db,
            org_name="Mumbai FinTech Pvt",
            owner_email="billing@mumbaifintech.in",
            plan="pro",
            status="active",
            provider="razorpay",
            currency="inr",
            amount_cents=299900,
            provider_customer_id="cust_rzp_live_112233",
            razorpay_subscription_id="sub_rzp_secret_987654",
        )
        _, dodo_org, dodo_sub = _seed_tenant_subscription(
            db,
            org_name="Austin Cloud Labs",
            owner_email="ops@austincloud.io",
            plan="agency",
            status="active",
            provider="dodo",
            currency="usd",
            amount_cents=9900,
            provider_customer_id="cus_dodo_12345678",
            provider_subscription_id="sub_dodo_87654321",
            cancel_at_period_end=True,
        )
        _, hold_org, _ = _seed_tenant_subscription(
            db,
            org_name="Berlin Security GmbH",
            owner_email="sec@berlin.de",
            plan="basic",
            status="on_hold",
            provider="dodo",
            currency="usd",
            amount_cents=2900,
            provider_subscription_id="sub_dodo_hold_998877",
        )
        # Seed INR and USD transactions (must remain separated!)
        db.add_all([
            PaymentTransaction(
                id=uuid.uuid4(),
                organization_id=rzp_org.id,
                provider="razorpay",
                provider_payment_id="pay_rzp_secret_0001",
                provider_subscription_id="sub_rzp_secret_987654",
                amount=299900,
                currency="inr",
                status="succeeded",
                plan="pro",
                billing_interval="month",
                payment_succeeded_at=now - timedelta(days=2),
            ),
            PaymentTransaction(
                id=uuid.uuid4(),
                organization_id=dodo_org.id,
                provider="dodo",
                provider_payment_id="pay_dodo_secret_0002",
                provider_subscription_id="sub_dodo_87654321",
                amount=9900,
                currency="usd",
                status="succeeded",
                plan="agency",
                billing_interval="month",
                gross_amount_minor=11682,
                tax_amount_minor=1782,
                discount_amount_minor=0,
                net_amount_minor=9900,
                payment_succeeded_at=now - timedelta(days=1),
            ),
            PaymentWebhookEvent(
                id=uuid.uuid4(),
                provider="dodo",
                provider_event_id="evt_dodo_fail_1111",
                event_type="subscription.updated",
                organization_id=dodo_org.id,
                provider_subscription_id="sub_dodo_87654321",
                processing_status="failed",
                received_at=now - timedelta(hours=1),
                attempt_count=1,
                last_error_code="TRANSIENT_DB_TIMEOUT",
                safe_metadata={"subscription_id": "sub_dodo_87654321", "api_key": "should_never_leak"},
            ),
            EmailDelivery(
                id=uuid.uuid4(),
                organization_id=dodo_org.id,
                recipient_email="finance@austincloud.io",
                recipient_hash="a" * 64,
                provider="resend",
                idempotency_key=f"billing:dodo:{uuid.uuid4().hex}",
                template_id="billing_payment_success",
                category="billing",
                status="delivered",
                sent_at=now - timedelta(days=1),
                delivered_at=now - timedelta(days=1),
            ),
        ])
        db.commit()
        dodo_sub_id = str(dodo_sub.id)
        rzp_sub_id = str(rzp_sub.id)

    # 1. Backward-compatible /admin/subscriptions returns plain list
    legacy_res = client.get("/api/v1/admin/subscriptions")
    assert legacy_res.status_code == 200
    assert isinstance(legacy_res.json(), list)
    assert len(legacy_res.json()) == 3

    # 2. Overview strictly separates INR vs USD totals
    ov = client.get("/api/v1/admin/subscriptions/overview")
    assert ov.status_code == 200
    ov_data = ov.json()
    assert ov_data["total_subscriptions"] == 3
    assert ov_data["active_paid_subscriptions"] == 2
    assert ov_data["cancel_at_period_end_count"] == 1
    assert ov_data["past_due_or_on_hold_count"] == 1
    assert ov_data["failed_webhooks_count"] == 1
    inr_row = next(c for c in ov_data["currency_breakdown"] if c["currency"] == "inr")
    usd_row = next(c for c in ov_data["currency_breakdown"] if c["currency"] == "usd")
    assert inr_row["active_paid_count"] == 1
    assert inr_row["succeeded_volume_30d_minor"] == 299900
    assert usd_row["active_paid_count"] == 1
    assert usd_row["succeeded_volume_30d_minor"] == 9900

    # 3. Directory search, provider/currency/webhook filters & pagination
    res_dodo = client.get("/api/v1/admin/subscriptions/directory?provider=dodo&currency=usd&has_failed_webhook=true")
    assert res_dodo.status_code == 200
    dir_data = res_dodo.json()
    assert dir_data["total"] == 1
    assert dir_data["items"][0]["organization_name"] == "Austin Cloud Labs"
    assert dir_data["items"][0]["failed_webhook_count"] == 1

    res_search = client.get("/api/v1/admin/subscriptions/directory?search=Mumbai")
    assert res_search.status_code == 200
    assert res_search.json()["total"] == 1
    assert res_search.json()["items"][0]["id"] == rzp_sub_id

    # 4. Detail inspection masks IDs, scrubs secrets, and sets honest capability flags
    # Fail-closed guard: with Dodo credentials unconfigured in isolated RC, immediate Dodo cancellation is unavailable
    from app.services import admin_service as admin_svc
    monkeypatch.setattr(admin_svc.settings, "DODO_API_KEY", None)
    dodo_detail_no_key = client.get(f"/api/v1/admin/subscriptions/{dodo_sub_id}")
    assert dodo_detail_no_key.status_code == 200
    assert dodo_detail_no_key.json()["capabilities"]["can_cancel_immediate"] is False

    # When Dodo gateway API credentials are configured, immediate cancellation becomes eligible
    monkeypatch.setattr(admin_svc.settings, "DODO_API_KEY", "dodo_test_key_pay6_unit")
    dodo_detail = client.get(f"/api/v1/admin/subscriptions/{dodo_sub_id}")
    assert dodo_detail.status_code == 200
    det = dodo_detail.json()
    assert det["capabilities"]["can_reconcile"] is True
    assert det["capabilities"]["can_cancel_immediate"] is True
    assert det["capabilities"]["can_cancel_period_end"] is False  # already scheduled
    assert det["capabilities"]["can_refund"] is False
    assert "deferred" in det["capabilities"]["refund_reason"].lower()
    assert det["subscription"]["provider_subscription_id_masked"] != "sub_dodo_87654321"
    assert "***4321" in det["subscription"]["provider_subscription_id_masked"]
    assert det["transactions"][0]["provider_payment_id_masked"].endswith("0002")
    assert det["webhook_events"][0]["safe_metadata"]["api_key"] == "[REDACTED]"
    assert det["webhook_events"][0]["can_retry_resync"] is True
    assert det["email_deliveries"][0]["recipient_email_masked"] == "fi***@austincloud.io"

    rzp_detail = client.get(f"/api/v1/admin/subscriptions/{rzp_sub_id}").json()
    assert rzp_detail["capabilities"]["can_reconcile"] is False
    assert rzp_detail["capabilities"]["can_cancel_period_end"] is True


def test_reconcile_cancel_and_webhook_retry_operations_and_guards(pay6_env):
    client = pay6_env["client"]
    SyncSession = pay6_env["SyncSession"]
    now = datetime.now(timezone.utc)

    with SyncSession() as db:
        _, dodo_org, dodo_sub = _seed_tenant_subscription(
            db,
            org_name="Dodo Sync Org",
            owner_email="admin@dodosync.test",
            plan="basic",
            status="on_hold",
            provider="dodo",
            currency="usd",
            amount_cents=2900,
            provider_customer_id="cus_dodo_sync_11",
            provider_subscription_id="sub_dodo_sync_998877",
        )
        _, rzp_org, rzp_sub = _seed_tenant_subscription(
            db,
            org_name="Razorpay Cancel Org",
            owner_email="ops@rzpcancel.in",
            plan="pro",
            status="active",
            provider="razorpay",
            currency="inr",
            amount_cents=299900,
            razorpay_subscription_id="sub_mock_admin_cancel",
        )
        wh_dodo = PaymentWebhookEvent(
            id=uuid.uuid4(),
            provider="dodo",
            provider_event_id="evt_dodo_retry_4455",
            event_type="subscription.active",
            organization_id=dodo_org.id,
            provider_subscription_id="sub_dodo_sync_998877",
            processing_status="failed",
            received_at=now - timedelta(minutes=30),
            attempt_count=1,
            last_error_code="WORKER_RESTART",
            safe_metadata={"subscription_id": "sub_dodo_sync_998877"},
        )
        wh_rzp = PaymentWebhookEvent(
            id=uuid.uuid4(),
            provider="razorpay",
            provider_event_id="evt_rzp_fail_8899",
            event_type="subscription.charged",
            organization_id=rzp_org.id,
            provider_subscription_id="sub_mock_admin_cancel",
            processing_status="failed",
            received_at=now - timedelta(minutes=15),
            attempt_count=1,
            last_error_code="DB_LOCK",
            safe_metadata={},
        )
        db.add_all([wh_dodo, wh_rzp])
        db.commit()
        dodo_sub_id = str(dodo_sub.id)
        rzp_sub_id = str(rzp_sub.id)
        wh_dodo_id = str(wh_dodo.id)
        wh_rzp_id = str(wh_rzp.id)

    # 1. Validation: short reason rejected (422)
    bad_reason = client.post(
        f"/api/v1/admin/subscriptions/{dodo_sub_id}/reconcile",
        json={"reason": "ok"},
    )
    assert bad_reason.status_code == 422

    # 2. Reconcile Dodo rejects cross-organization mismatch cleanly (409)
    fake_dodo = MagicMock()
    fake_dodo.retrieve_subscription.return_value = {
        "subscription_id": "sub_dodo_sync_998877",
        "status": "active",
        "currency": "usd",
        "metadata": {"organization_id": str(uuid.uuid4())},
    }
    with patch("app.services.payment_providers.get_dodo_provider", return_value=fake_dodo):
        mismatch_res = client.post(
            f"/api/v1/admin/subscriptions/{dodo_sub_id}/reconcile",
            json={"reason": "Check cross-tenant safeguard"},
        )
    assert mismatch_res.status_code == 409

    # 3. Reconcile Dodo succeeds when authoritative metadata matches tenant
    fake_dodo.retrieve_subscription.return_value = {
        "subscription_id": "sub_dodo_sync_998877",
        "status": "active",
        "product_id": None,
        "customer_id": "cus_dodo_sync_11",
        "currency": "usd",
        "recurring_pre_tax_amount": 9900,
        "cancel_at_next_billing_date": True,
        "previous_billing_date": now - timedelta(days=1),
        "next_billing_date": now + timedelta(days=29),
        "metadata": {"organization_id": str(dodo_org.id)},
    }
    with patch("app.services.payment_providers.get_dodo_provider", return_value=fake_dodo):
        rec_res = client.post(
            f"/api/v1/admin/subscriptions/{dodo_sub_id}/reconcile",
            json={"reason": "Ticket #412 customer reports card updated in Dodo"},
        )
    assert rec_res.status_code == 200
    assert rec_res.json()["subscription_status"] == "active"
    assert rec_res.json()["cancel_at_period_end"] is True

    # 4. Retry failed Dodo webhook succeeds via authoritative provider resync
    with patch("app.services.payment_providers.get_dodo_provider", return_value=fake_dodo):
        wh_ok = client.post(
            f"/api/v1/admin/subscriptions/webhooks/{wh_dodo_id}/retry",
            json={"reason": "Recover Dodo webhook after worker restart"},
        )
    assert wh_ok.status_code == 200
    assert wh_ok.json()["status"] == "processed"

    # 5. Retry failed Razorpay webhook fails closed (never fakes replay)
    wh_rzp_res = client.post(
        f"/api/v1/admin/subscriptions/webhooks/{wh_rzp_id}/retry",
        json={"reason": "Attempt Razorpay replay"},
    )
    assert wh_rzp_res.status_code == 409
    assert wh_rzp_res.json()["detail"]["error"]["code"] == "WEBHOOK_RAW_PAYLOAD_NOT_STORED"

    # 6. Cancel Razorpay subscription immediately downgrades and logs audit event
    cancel_res = client.post(
        f"/api/v1/admin/subscriptions/{rzp_sub_id}/cancel",
        json={"cancel_at_period_end": False, "reason": "Chargeback escalation closure"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["plan"] == "free"
    assert cancel_res.json()["subscription_status"] == "canceled"

    with SyncSession() as db:
        actions = set(db.execute(select(AuditLog.action)).scalars().all())
        assert {
            "ADMIN_SUBSCRIPTION_RECONCILED",
            "ADMIN_WEBHOOK_RESYNC_RETRIED",
            "ADMIN_WEBHOOK_RETRY_REJECTED",
            "ADMIN_SUBSCRIPTION_CANCELLED",
        } <= actions
