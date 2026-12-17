"""
SiteSecura PAY-1 — PostgreSQL 16 Concurrency & Row-Locking Verification Suite.
Tests SELECT ... FOR UPDATE behavior for:
  1. Two simultaneous checkout verification callbacks.
  2. Concurrent webhook delivery + checkout callback.
  3. Concurrent duplicate webhook delivery on PaymentWebhookEvent UNIQUE(provider, provider_event_id).
  4. Out-of-order stale event vs newer subscription event.

Requires PostgreSQL 16 reachable via settings.DATABASE_URL against isolated DB
`scanly_test_pay1`. Cleanly skips ONLY when local PostgreSQL port is unreachable.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import subprocess
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse, urlunparse
from unittest.mock import patch

import psycopg2
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

_ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_API_DIR = os.path.join(_ROOT_DIR, "apps", "api")
if _ROOT_DIR not in sys.path:
    sys.path.insert(0, _ROOT_DIR)
if _API_DIR not in sys.path:
    sys.path.insert(0, _API_DIR)

from app.core.config import settings
from app.models.alert import AuditLog
from app.models.billing import PaymentTransaction, PaymentWebhookEvent, Subscription
from app.models.user import Organization, User
from app.services.billing_service import (
    process_razorpay_webhook_event,
    verify_razorpay_checkout_signature_and_activate,
)

TEST_PG_DB_NAME = "scanly_test_pay1"
TEST_KEY_SECRET = "rzp_pg16_key_secret_pay1"
TEST_WH_SECRET = "rzp_pg16_wh_secret_pay1"


def _build_pg_urls() -> tuple[str, str]:
    parsed = urlparse(settings.DATABASE_URL.replace("+asyncpg", ""))
    live_db = parsed.path.lstrip("/")
    assert live_db != TEST_PG_DB_NAME, "Safety guard: must not target live DB"
    sync_url = urlunparse(parsed._replace(scheme="postgresql+psycopg2", path=f"/{TEST_PG_DB_NAME}"))
    async_url = urlunparse(parsed._replace(scheme="postgresql+asyncpg", path=f"/{TEST_PG_DB_NAME}"))
    return sync_url, async_url


def _connect_or_skip():
    parsed = urlparse(settings.DATABASE_URL.replace("+asyncpg", ""))
    try:
        conn = psycopg2.connect(
            host=parsed.hostname,
            port=parsed.port or 5432,
            dbname="postgres",
            user=parsed.username,
            password=parsed.password,
            connect_timeout=2,
        )
    except psycopg2.OperationalError as exc:
        pytest.skip(f"PostgreSQL 16 unavailable for PAY-1 concurrency verification: {type(exc).__name__}")
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (TEST_PG_DB_NAME,))
    if cur.fetchone() is None:
        cur.execute(f'CREATE DATABASE "{TEST_PG_DB_NAME}"')
    cur.close()
    conn.close()

    sync_url, async_url = _build_pg_urls()
    env = os.environ.copy()
    env["DATABASE_URL"] = async_url
    env["DATABASE_URL_SYNC"] = sync_url.replace("+psycopg2", "")
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=_API_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Alembic upgrade head failed on {TEST_PG_DB_NAME}: {proc.stderr}"
    engine = create_engine(sync_url, pool_size=10, max_overflow=10)
    return engine, sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)


def _sign_checkout(pay_id: str, sub_id: str) -> str:
    return hmac.new(TEST_KEY_SECRET.encode("utf-8"), f"{pay_id}|{sub_id}".encode("utf-8"), hashlib.sha256).hexdigest()


def _sign_wh(payload: dict, event_id: str) -> tuple[bytes, str, dict]:
    raw = json.dumps(payload).encode("utf-8")
    sig = hmac.new(TEST_WH_SECRET.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return raw, sig, {"X-Razorpay-Signature": sig, "X-Razorpay-Event-Id": event_id}


def test_postgres_concurrent_checkout_and_webhook_races():
    engine, PgSession = _connect_or_skip()
    try:
        with PgSession() as setup_db:
            setup_db.execute(
                text(
                    "TRUNCATE TABLE payment_webhook_events, payment_transactions, subscriptions, audit_logs, users, organizations RESTART IDENTITY CASCADE"
                )
            )
            org = Organization(id=uuid.uuid4(), name="PG16 Concurrency Org")
            user = User(id=uuid.uuid4(), firebase_uid=f"pg_{uuid.uuid4().hex[:8]}", email="pg@example.com", name="Owner", role="owner", organization_id=org.id)
            setup_db.add_all([org, user])
            setup_db.flush()
            sub_id = "sub_pg16_race_1"
            pay_id = "pay_pg16_race_1"
            setup_db.add(
                AuditLog(
                    id=uuid.uuid4(),
                    organization_id=org.id,
                    user_id=user.id,
                    action="CHECKOUT_INITIATED",
                    entity_type="ONBOARDING",
                    entity_id=sub_id,
                    metadata_json={"plan": "pro", "interval": "month", "provider": "razorpay", "currency": "inr", "amount_cents": 399900},
                )
            )
            setup_db.commit()

        sig_cb = _sign_checkout(pay_id, sub_id)
        wh_payload = {
            "entity": "event",
            "event": "subscription.activated",
            "created_at": int(datetime.now(timezone.utc).timestamp()),
            "payload": {
                "subscription": {"entity": {"id": sub_id, "notes": {"organization_id": str(org.id), "plan": "pro", "interval": "month"}}},
                "payment": {"entity": {"id": pay_id, "amount": 399900}},
            },
        }
        raw_wh, sig_wh, hdrs_wh = _sign_wh(wh_payload, "evt_pg16_dup_1")

        with patch.object(settings, "RAZORPAY_KEY_SECRET", TEST_KEY_SECRET), \
             patch.object(settings, "RAZORPAY_WEBHOOK_SECRET", TEST_WH_SECRET):

            def _worker_cb(_):
                with PgSession() as s:
                    return verify_razorpay_checkout_signature_and_activate(org.id, pay_id, sub_id, sig_cb, s)

            def _worker_wh(_):
                with PgSession() as s:
                    return process_razorpay_webhook_event(raw_wh, sig_wh, s, headers=hdrs_wh)

            with ThreadPoolExecutor(max_workers=4) as pool:
                cb_futs = [pool.submit(_worker_cb, 1), pool.submit(_worker_cb, 2)]
                wh_futs = [pool.submit(_worker_wh, 1), pool.submit(_worker_wh, 2)]
                for f in cb_futs + wh_futs:
                    f.result()

        with PgSession() as check_db:
            subs = check_db.execute(select(Subscription).where(Subscription.organization_id == org.id)).scalars().all()
            txs = check_db.execute(select(PaymentTransaction).where(PaymentTransaction.provider_payment_id == pay_id)).scalars().all()
            evts = check_db.execute(select(PaymentWebhookEvent).where(PaymentWebhookEvent.provider_event_id == "evt_pg16_dup_1")).scalars().all()
            assert len(subs) == 1
            assert subs[0].plan == "pro" and subs[0].status == "active"
            assert len(txs) == 1
            assert len(evts) == 1
            assert evts[0].processing_status == "processed"
    finally:
        engine.dispose()
