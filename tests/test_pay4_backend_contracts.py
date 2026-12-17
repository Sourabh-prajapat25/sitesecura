"""
SiteSecura PAY-4 — Backend Contract Verification for Checkout,
Authoritative Session-Status Reconciliation Metadata & Plan Catalogs.
Runs on isolated SQLite with zero live network calls.
"""
import os
import sys
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app as fastapi_app
from app.core.authorization import AuthContext, get_current_auth_context
from app.core.config import settings
from app.core.rate_limit import _memory_rate_limits
from app.db.base import Base
from app.db.session import get_db
import app.models  # noqa: F401
from app.models.alert import AuditLog
from app.models.billing import Subscription
from app.models.user import Organization, User
from app.services.payment_providers import DodoPaymentProvider


@pytest.fixture()
def pay4_db(tmp_path):
    db_file = tmp_path / "pay4_contracts.sqlite3"
    sync_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )
    Base.metadata.create_all(bind=sync_engine)
    SyncLocal = sessionmaker(bind=sync_engine, autocommit=False, autoflush=False, expire_on_commit=False)

    async_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 15.0},
    )
    AsyncLocal = sessionmaker(
        bind=async_engine,
        class_=AsyncSession,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    try:
        yield SyncLocal, AsyncLocal
    finally:
        import asyncio
        loop = asyncio.new_event_loop()
        loop.run_until_complete(async_engine.dispose())
        loop.close()
        Base.metadata.drop_all(bind=sync_engine)
        sync_engine.dispose()


def test_pay4_dodo_checkout_and_session_status_returns_verified_billing_metadata(pay4_db, monkeypatch):
    _memory_rate_limits.clear()
    SyncLocal, AsyncLocal = pay4_db

    monkeypatch.setattr(settings, "ENABLE_DODO", True)
    monkeypatch.setattr(settings, "DODO_API_KEY", "dodo_test_key_pay4")
    monkeypatch.setattr(settings, "DODO_ENVIRONMENT", "test_mode")
    monkeypatch.setattr(settings, "DODO_PRODUCT_PRO_MONTHLY", "pdt_pay4_pro_m")
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")

    fake_client = MagicMock()
    fake_client.checkout_sessions.create.return_value = SimpleNamespace(
        session_id="cks_pay4_123",
        checkout_url="https://test.checkout.dodopayments.com/session/cks_pay4_123",
    )
    fake_client.checkout_sessions.retrieve.return_value = SimpleNamespace(
        session_id="cks_pay4_123",
        payment_status="succeeded",
        payment_id="pay_pay4_123",
    )
    fake_client.payments.retrieve.return_value = SimpleNamespace(
        payment_id="pay_pay4_123",
        status="succeeded",
        currency="USD",
        total_amount=4900,
        tax=0,
        product_id="pdt_pay4_pro_m",
        subscription_id="sub_dodo_pay4_123",
        customer=SimpleNamespace(customer_id="cus_dodo_pay4_123"),
        metadata={"organization_id": None, "plan": "pro", "interval": "month"},
    )
    monkeypatch.setattr(DodoPaymentProvider, "_get_client", lambda self: fake_client)

    with SyncLocal() as sdb:
        org = Organization(id=uuid.uuid4(), name="PAY4 USD Org")
        user = User(
            id=uuid.uuid4(),
            firebase_uid="fb_pay4_owner",
            organization_id=org.id,
            email="pay4@sitesecura-test.com",
            name="PAY4 Owner",
            role="member",
        )
        sub = Subscription(
            id=uuid.uuid4(),
            organization_id=org.id,
            plan="free",
            status="active",
            provider="none",
            currency="inr",
            amount_cents=0,
        )
        sdb.add_all([org, user, sub])
        sdb.commit()

    fake_client.payments.retrieve.return_value.metadata["organization_id"] = str(org.id)

    async def _override_db():
        async with AsyncLocal() as adb:
            yield adb

    async def _override_auth():
        return AuthContext(user=user, organization=org, membership=None, plan="free", role="owner")

    fastapi_app.dependency_overrides[get_db] = _override_db
    fastapi_app.dependency_overrides[get_current_auth_context] = _override_auth
    try:
        client = TestClient(fastapi_app)
        checkout_res = client.post(
            "/api/v1/billing/checkout",
            json={"plan": "pro", "interval": "month", "currency": "usd"},
        )
        assert checkout_res.status_code == 200
        chk = checkout_res.json()
        assert chk["provider"] == "dodo"
        assert chk["currency"] == "usd"
        assert chk["amount"] == 4900
        assert chk["checkout_url"] == "https://test.checkout.dodopayments.com/session/cks_pay4_123"

        # Find persisted opaque session_ref generated by server
        with SyncLocal() as sdb:
            audit_row = sdb.query(AuditLog).filter(AuditLog.entity_id == "cks_pay4_123").one()
            session_ref = audit_row.metadata_json["checkout_correlation_id"]
            assert session_ref.startswith("dodo_ref_")

        # Polling /billing/session-status via opaque session_ref returns verified PAY-4 metadata
        status_res = client.get(f"/api/v1/billing/session-status?session_id={session_ref}")
        assert status_res.status_code == 200
        body = status_res.json()
        assert body["status"] == "complete"
        assert body["is_active"] is True
        assert body["provider"] == "dodo"
        assert body["plan"] == "pro"
        assert body["billing_interval"] == "month"
        assert body["currency"] == "usd"
        assert body["amount"] == 4900
        assert body["subscription_status"] == "active"

        # Pending state test on distinct session ref does NOT return is_active=True
        fake_client.checkout_sessions.retrieve.return_value = SimpleNamespace(
            session_id="cks_pay4_123",
            payment_status="processing",
            payment_id=None,
        )
        # Existing succeeded tx fast-path returns active for completed session; test distinct pending audit
        with SyncLocal() as sdb:
            sdb.add(
                AuditLog(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    user_id=user.id,
                    action="CHECKOUT_INITIATED",
                    entity_type="BILLING",
                    entity_id="cks_pay4_pending",
                    metadata_json={
                        "provider": "dodo",
                        "plan": "basic",
                        "interval": "month",
                        "currency": "usd",
                        "checkout_correlation_id": "dodo_ref_pending_test",
                    },
                )
            )
            sdb.commit()

        fake_client.checkout_sessions.retrieve.return_value = SimpleNamespace(
            session_id="cks_pay4_pending",
            payment_status="failed",
            payment_id=None,
        )
        fail_res = client.get("/api/v1/billing/session-status?session_id=dodo_ref_pending_test")
        assert fail_res.status_code == 200
        assert fail_res.json()["status"] == "failed"
        assert fail_res.json()["is_active"] is False
    finally:
        fastapi_app.dependency_overrides.clear()
        _memory_rate_limits.clear()
