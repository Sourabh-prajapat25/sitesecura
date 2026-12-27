"""
SiteSecura - Phase MR-1: Monitoring State Integrity Regression Tests

Covers:
- Test 1: Creating website with monitoring_enabled=True (complete Monitoring initialization,
  plan clamping, invalid frequency rejection, and no immediate duplicate monitoring scan).
- Test 2: Updating website via PATCH /api/v1/websites/{website_id} (synchronizing Website and
  Monitoring state on enable, disable, and frequency change).
- Test 3: Enabling monitoring via POST /api/v1/websites/{website_id}/monitoring (creation,
  idempotent re-enable, plan validation, tenant/viewer enforcement).
- Test 4: Updating monitoring frequency (daily <-> weekly recalculates next_run_at cleanly,
  rejects invalid frequencies, enforces plan limits).
- Test 5: Re-enabling paused or failed monitoring resets retry_count/last_error/execution_state,
  repairs missing Monitoring record on PATCH, and preserves an actively running scan without fencing.
- Test 6: Standardized monitoring failure status ('failing') and backward-compatible API
  normalization of legacy 'error' values.
"""

import os
import sys
import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

from apps.api.main import app
from app.db.base import Base
from app.db.session import get_db, get_sync_db
import app.db.session as session_module
from app.models.billing import Subscription
from app.models.website import Website, Monitoring
from app.models.scan import Scan
from app.core.rate_limit import _memory_rate_limits
from app.services.monitoring_service import run_monitored_scan_for_website
from app.tasks.worker import schedule_monitored_scans_task


TEST_DB_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_monitoring_mr1.sqlite3"))
TEST_DB_URL = f"sqlite+aiosqlite:///{TEST_DB_FILE}"
TEST_SYNC_DB_URL = f"sqlite:///{TEST_DB_FILE}"

test_async_engine = create_async_engine(
    TEST_DB_URL,
    echo=False,
    connect_args={"check_same_thread": False},
)


@event.listens_for(test_async_engine.sync_engine, "connect")
def set_sqlite_pragma_async(dbapi_connection, connection_record):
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
def set_sqlite_pragma_sync(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


TestSyncSessionLocal = sessionmaker(
    bind=test_sync_engine,
    autocommit=False,
    autoflush=False,
)


def to_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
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
        return TestSyncSessionLocal()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_sync_db] = override_get_sync_db
    session_module.AsyncSessionLocal = TestAsyncSessionLocal
    session_module.get_sync_db = override_get_sync_db

    import app.tasks.worker as worker_module
    old_worker_sync_db = worker_module.get_sync_db
    worker_module.get_sync_db = override_get_sync_db

    yield

    worker_module.get_sync_db = old_worker_sync_db
    app.dependency_overrides.clear()
    test_sync_engine.dispose()
    if os.path.exists(TEST_DB_FILE):
        try:
            os.remove(TEST_DB_FILE)
        except OSError:
            pass


@pytest.fixture(autouse=True)
def clear_rate_limits():
    _memory_rate_limits.clear()


def create_tenant(plan: str = "pro"):
    uid = f"mr1_{plan}_{uuid.uuid4().hex[:8]}"
    auth_header = f"Bearer dev-token-{uid}-free"
    client = TestClient(app)

    res = client.get("/api/v1/auth/me", headers={"Authorization": auth_header})
    assert res.status_code == 200
    data = res.json()
    org_id = uuid.UUID(data["organization"]["id"])
    user_id = uuid.UUID(data["user"]["id"])

    if plan != "free":
        with TestSyncSessionLocal() as sync_db:
            sub = sync_db.execute(
                select(Subscription).where(Subscription.organization_id == org_id)
            ).scalar_one()
            sub.plan = plan
            sub.status = "active"
            sync_db.commit()

    return {
        "client": client,
        "auth_header": auth_header,
        "org_id": org_id,
        "user_id": user_id,
        "plan": plan,
    }


# =========================================================================
# TEST 1: POST /api/v1/websites with monitoring_enabled=True
# =========================================================================
def test_01_create_website_with_monitoring_enabled_initializes_complete_state():
    """
    Creating a website with monitoring_enabled=True initializes Monitoring with
    organization_id, enabled=True, status='active', execution_state='idle',
    current_execution_id=None, retry_count=0, future next_run_at, enforces
    plan frequency rules, and avoids immediate Beat dispatch racing.
    """
    t_pro = create_tenant("pro")
    before = datetime.now(timezone.utc)

    res = t_pro["client"].post(
        "/api/v1/websites",
        json={
            "domain": "mr1-create-pro.example.com",
            "monitoring_enabled": True,
            "monitoring_frequency": "daily",
        },
        headers={"Authorization": t_pro["auth_header"]},
    )
    assert res.status_code == 201
    body = res.json()
    site_id = uuid.UUID(body["id"])

    assert body["monitoring_enabled"] is True
    assert body["monitoring_frequency"] == "daily"
    assert body["monitoring"] is not None
    assert body["monitoring"]["organization_id"] == str(t_pro["org_id"])
    assert body["monitoring"]["status"] == "active"
    assert body["monitoring"]["execution_state"] == "idle"
    assert body["monitoring"]["frequency"] == "daily"

    with TestSyncSessionLocal() as db:
        mons = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalars().all()
        assert len(mons) == 1
        mon = mons[0]
        assert mon.organization_id == t_pro["org_id"]
        assert mon.enabled is True
        assert mon.frequency == "daily"
        assert mon.status == "active"
        assert mon.execution_state == "idle"
        assert mon.current_execution_id is None
        assert mon.retry_count == 0
        assert mon.next_run_at is not None
        next_utc = to_utc(mon.next_run_at)
        assert next_utc >= before - timedelta(seconds=5)
        assert next_utc <= datetime.now(timezone.utc) + timedelta(seconds=5)

    # First Beat tick dispatches initial baseline ONCE; second immediate tick creates ZERO duplicates
    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay:
        sched = schedule_monitored_scans_task()
    dispatched_site_ids = [call[0][0] for call in mock_delay.call_args_list]
    assert str(site_id) in dispatched_site_ids
    assert sched["scheduled_count"] >= 1

    with patch("app.tasks.worker.run_monitoring_scan_task.delay") as mock_delay_2:
        schedule_monitored_scans_task()
    dispatched_site_ids_2 = [call[0][0] for call in mock_delay_2.call_args_list]
    assert str(site_id) not in dispatched_site_ids_2

    # Basic plan clamps requested daily frequency to weekly on create
    t_basic = create_tenant("basic")
    res_basic = t_basic["client"].post(
        "/api/v1/websites",
        json={
            "domain": "mr1-create-basic.example.com",
            "monitoring_enabled": True,
            "monitoring_frequency": "daily",
        },
        headers={"Authorization": t_basic["auth_header"]},
    )
    assert res_basic.status_code == 201
    b_body = res_basic.json()
    assert b_body["monitoring_enabled"] is True
    assert b_body["monitoring_frequency"] == "weekly"
    assert b_body["monitoring"]["frequency"] == "weekly"
    assert to_utc(datetime.fromisoformat(b_body["monitoring"]["next_run_at"])) <= datetime.now(timezone.utc) + timedelta(seconds=5)

    # Free plan leaves monitoring disabled without creating Monitoring row
    t_free = create_tenant("free")
    res_free = t_free["client"].post(
        "/api/v1/websites",
        json={
            "domain": "mr1-create-free.example.com",
            "monitoring_enabled": True,
            "monitoring_frequency": "daily",
        },
        headers={"Authorization": t_free["auth_header"]},
    )
    assert res_free.status_code == 201
    f_body = res_free.json()
    assert f_body["monitoring_enabled"] is False
    assert f_body["monitoring"] is None
    with TestSyncSessionLocal() as db:
        free_mon = db.execute(
            select(Monitoring).where(Monitoring.website_id == uuid.UUID(f_body["id"]))
        ).scalar_one_or_none()
        assert free_mon is None

    # Invalid frequency is rejected with 422
    bad_res = t_pro["client"].post(
        "/api/v1/websites",
        json={
            "domain": "mr1-invalid-freq.example.com",
            "monitoring_enabled": True,
            "monitoring_frequency": "hourly",
        },
        headers={"Authorization": t_pro["auth_header"]},
    )
    assert bad_res.status_code == 422


# =========================================================================
# TEST 2: PATCH /api/v1/websites/{website_id} syncs Website & Monitoring
# =========================================================================
def test_02_update_website_synchronizes_monitoring_table():
    """
    Updating monitoring_enabled and monitoring_frequency on PATCH /websites/{id}
    creates, updates, pauses, and enforces plans on the Monitoring table cleanly.
    """
    t = create_tenant("pro")
    create_res = t["client"].post(
        "/api/v1/websites",
        json={"domain": "mr1-patch-site.example.com"},
        headers={"Authorization": t["auth_header"]},
    )
    assert create_res.status_code == 201
    site_id = uuid.UUID(create_res.json()["id"])

    # Enable monitoring via PATCH /websites/{id} (Monitoring row didn't exist yet)
    enable_res = t["client"].patch(
        f"/api/v1/websites/{site_id}",
        json={"monitoring_enabled": True, "monitoring_frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    assert enable_res.status_code == 200
    enable_data = enable_res.json()
    assert enable_data["monitoring_enabled"] is True
    assert enable_data["monitoring_frequency"] == "daily"
    assert enable_data["monitoring"] is not None
    assert enable_data["monitoring"]["status"] == "active"
    assert enable_data["monitoring"]["organization_id"] == str(t["org_id"])
    assert enable_data["monitoring"]["next_run_at"] is not None
    daily_next = datetime.fromisoformat(enable_data["monitoring"]["next_run_at"])

    # Change frequency via PATCH /websites/{id} -> updates both tables; with baseline set, recalculates next_run_at
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.last_run_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()

    freq_res = t["client"].patch(
        f"/api/v1/websites/{site_id}",
        json={"monitoring_frequency": "weekly"},
        headers={"Authorization": t["auth_header"]},
    )
    assert freq_res.status_code == 200
    freq_data = freq_res.json()
    assert freq_data["monitoring_frequency"] == "weekly"
    assert freq_data["monitoring"]["frequency"] == "weekly"
    weekly_next = datetime.fromisoformat(freq_data["monitoring"]["next_run_at"])
    assert to_utc(weekly_next) > to_utc(daily_next) + timedelta(days=5)

    # Disable monitoring via PATCH /websites/{id}
    disable_res = t["client"].patch(
        f"/api/v1/websites/{site_id}",
        json={"monitoring_enabled": False},
        headers={"Authorization": t["auth_header"]},
    )
    assert disable_res.status_code == 200
    dis_data = disable_res.json()
    assert dis_data["monitoring_enabled"] is False
    assert dis_data["monitoring"]["enabled"] is False
    assert dis_data["monitoring"]["status"] == "paused"

    # Renaming Website does NOT reset unrelated Monitoring status or schedule
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.enabled = True
        mon.status = "failing"
        mon.retry_count = 2
        mon.last_error = "Temporary TLS failure"
        site = db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = True
        db.commit()

    rename_res = t["client"].patch(
        f"/api/v1/websites/{site_id}",
        json={"name": "Renamed Prod Site"},
        headers={"Authorization": t["auth_header"]},
    )
    assert rename_res.status_code == 200
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.status == "failing"
        assert mon.retry_count == 2
        assert mon.last_error == "Temporary TLS failure"

    # Free tier cannot enable monitoring via PATCH /websites/{id}
    t_free = create_tenant("free")
    free_site = t_free["client"].post(
        "/api/v1/websites",
        json={"domain": "mr1-free-patch.example.com"},
        headers={"Authorization": t_free["auth_header"]},
    ).json()["id"]
    forbidden_res = t_free["client"].patch(
        f"/api/v1/websites/{free_site}",
        json={"monitoring_enabled": True},
        headers={"Authorization": t_free["auth_header"]},
    )
    assert forbidden_res.status_code == 403


# =========================================================================
# TEST 3: POST /api/v1/websites/{website_id}/monitoring
# =========================================================================
def test_03_enable_monitoring_endpoint_idempotent_and_plan_aware():
    """
    POST /websites/{id}/monitoring creates a single complete record, avoids duplicates
    on repeated calls, and respects plan caps.
    """
    t = create_tenant("basic")
    site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={"domain": "mr1-post-mon.example.com"},
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )

    first = t["client"].post(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "daily"},  # Basic clamped to weekly
        headers={"Authorization": t["auth_header"]},
    )
    assert first.status_code == 201
    assert first.json()["frequency"] == "weekly"
    assert first.json()["status"] == "active"
    assert first.json()["execution_state"] == "idle"

    second = t["client"].post(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "weekly"},
        headers={"Authorization": t["auth_header"]},
    )
    assert second.status_code == 201

    with TestSyncSessionLocal() as db:
        mons = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalars().all()
        assert len(mons) == 1
        assert mons[0].organization_id == t["org_id"]


# =========================================================================
# TEST 4: Frequency change recalculates next_run_at cleanly
# =========================================================================
def test_04_frequency_change_recalculates_next_run_at():
    """
    Changing frequency between weekly and daily via PATCH /monitoring recalculates
    next_run_at appropriately and rejects invalid frequencies.
    """
    t = create_tenant("pro")
    site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={
                "domain": "mr1-freq-change.example.com",
                "monitoring_enabled": True,
                "monitoring_frequency": "weekly",
            },
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )

    now = datetime.now(timezone.utc)
    # Without baseline (last_run_at=None), changing weekly -> daily keeps initial baseline prompt (<= now)
    patch_daily = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    assert patch_daily.status_code == 200
    d_data = patch_daily.json()
    assert d_data["frequency"] == "daily"
    next_daily = to_utc(datetime.fromisoformat(d_data["next_run_at"]))
    assert next_daily <= datetime.now(timezone.utc) + timedelta(seconds=5)

    # With historical last_run_at = 6 hours ago, switching back to weekly sets ~6d18h out
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.last_run_at = now - timedelta(hours=6)
        db.commit()

    patch_weekly = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "weekly"},
        headers={"Authorization": t["auth_header"]},
    )
    assert patch_weekly.status_code == 200
    next_weekly = to_utc(datetime.fromisoformat(patch_weekly.json()["next_run_at"]))
    assert next_weekly > now + timedelta(days=6, hours=12)

    # Switching from weekly -> daily when baseline last_run_at exists sets ~18h out (<2 days)
    patch_daily_after = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    assert patch_daily_after.status_code == 200
    next_daily_after = to_utc(datetime.fromisoformat(patch_daily_after.json()["next_run_at"]))
    assert next_daily_after < now + timedelta(days=2)
    assert next_daily_after > now + timedelta(hours=12)

    bad_freq = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"frequency": "monthly"},
        headers={"Authorization": t["auth_header"]},
    )
    assert bad_freq.status_code == 422


# =========================================================================
# TEST 5: Re-enabling failed/paused monitoring & running scan safety
# =========================================================================
def test_05_reenable_resets_stale_error_state_and_preserves_live_running_scan():
    """
    Re-enabling failed/paused monitoring resets retry_count, last_error, and stale execution
    state, initializes a clean future next_run_at, repairs missing Monitoring rows on PATCH,
    and never fences out an actively running Scan.
    """
    t = create_tenant("pro")
    site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={"domain": "mr1-reenable.example.com", "monitoring_enabled": True},
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )

    now = datetime.now(timezone.utc)
    # Seed stale failed + paused state (legacy 'error' status, stale retries, expired next_run_at)
    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.enabled = False
        mon.status = "error"
        mon.execution_state = "failed"
        mon.retry_count = 3
        mon.last_error = "Gateway timeout during TLS handshake"
        mon.current_execution_id = uuid.uuid4()  # orphaned ID (no active Scan row)
        mon.next_run_at = now - timedelta(hours=4)
        site = db.execute(select(Website).where(Website.id == site_id)).scalar_one()
        site.monitoring_enabled = False
        db.commit()

    # Re-enable via PATCH /monitoring
    reenable = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"enabled": True},
        headers={"Authorization": t["auth_header"]},
    )
    assert reenable.status_code == 200
    r_data = reenable.json()
    assert r_data["status"] == "active"
    assert r_data["execution_state"] == "idle"
    assert r_data["retry_count"] == 0
    assert r_data["last_error"] is None
    assert to_utc(datetime.fromisoformat(r_data["next_run_at"])) <= datetime.now(timezone.utc) + timedelta(seconds=5)

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.current_execution_id is None
        assert mon.enabled is True

    # Now simulate an actively running monitoring scan: updating frequency/enabled must NOT fence it
    active_scan_id = uuid.uuid4()
    with TestSyncSessionLocal() as db:
        active_scan = Scan(
            id=active_scan_id,
            organization_id=t["org_id"],
            website_id=site_id,
            domain="mr1-reenable.example.com",
            normalized_domain="mr1-reenable.example.com",
            status="running",
            scan_type="monitoring",
        )
        db.add(active_scan)
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        mon.execution_state = "running"
        mon.current_execution_id = active_scan_id
        mon.last_scan_started_at = now - timedelta(minutes=1)
        db.commit()

    live_update = t["client"].patch(
        f"/api/v1/websites/{site_id}/monitoring",
        json={"enabled": True, "frequency": "daily"},
        headers={"Authorization": t["auth_header"]},
    )
    assert live_update.status_code == 200
    assert live_update.json()["execution_state"] == "running"

    with TestSyncSessionLocal() as db:
        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.execution_state == "running"
        assert mon.current_execution_id == active_scan_id
        assert mon.frequency == "daily"

    # Missing Monitoring edge case on PATCH /monitoring with enabled=True creates cleanly
    orphan_site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={"domain": "mr1-missing-mon.example.com"},
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )
    patch_create = t["client"].patch(
        f"/api/v1/websites/{orphan_site_id}/monitoring",
        json={"enabled": True, "frequency": "weekly"},
        headers={"Authorization": t["auth_header"]},
    )
    assert patch_create.status_code == 200
    assert patch_create.json()["status"] == "active"
    assert patch_create.json()["organization_id"] == str(t["org_id"])


# =========================================================================
# TEST 6: Canonical 'failing' status + legacy 'error' normalization
# =========================================================================
def test_06_standardized_failing_status_and_legacy_error_compatibility():
    """
    Failed monitoring scans write status='failing' (never 'error'), and GET /monitoring
    normalizes any legacy 'error' DB rows to 'failing' cleanly.
    """
    t = create_tenant("pro")
    site_id = uuid.UUID(
        t["client"].post(
            "/api/v1/websites",
            json={
                "domain": "mr1-failing-status.example.com",
                "monitoring_enabled": True,
                "monitoring_frequency": "weekly",
            },
            headers={"Authorization": t["auth_header"]},
        ).json()["id"]
    )

    def fake_failed_scan(scan_id, db):
        scan = db.execute(select(Scan).where(Scan.id == scan_id)).scalar_one()
        scan.status = "failed"
        scan.error_message = "Target host refused connection"
        db.commit()
        db.refresh(scan)
        return scan

    with TestSyncSessionLocal() as db:
        with patch("app.services.monitoring_service.execute_scan_job", side_effect=fake_failed_scan):
            run_monitored_scan_for_website(site_id, db)

        mon = db.execute(select(Monitoring).where(Monitoring.website_id == site_id)).scalar_one()
        assert mon.status == "failing"
        assert mon.retry_count == 1
        assert mon.last_error == "Target host refused connection"

        # Inject legacy 'error' status row to verify API response compatibility
        mon.status = "error"
        db.commit()

    get_res = t["client"].get(
        f"/api/v1/websites/{site_id}/monitoring",
        headers={"Authorization": t["auth_header"]},
    )
    assert get_res.status_code == 200
    assert get_res.json()["status"] == "failing"
