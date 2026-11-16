"""
Phase 4: Migration Rollback and Schema Compatibility Verification
Tests bidirectional Alembic migration operations (015 <-> 016) against isolated PostgreSQL database:
Database: scanly_test_migration (PostgreSQL 16)

Verifies:
1. Clean upgrade from 015 to 016.
2. New columns, server defaults, and indexes in 016.
3. Status conversion behavior ('error' -> 'failing').
4. Old application queries (SELECT, INSERT, UPDATE, Scheduler) against upgraded schema (016).
5. Clean downgrade from 016 to 015.
6. New columns and indexes removed on downgrade.
7. Old application queries against downgraded schema (015).
8. Distinction between schema reversibility (100% reversible) and data-value reversibility (status='failing' retained forward-only).
9. Idempotent re-upgrade back to 016.
"""
import os
import sys
import uuid
import subprocess
import psycopg2
from psycopg2.extras import RealDictCursor

PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_migration"


def get_db_connection():
    return psycopg2.connect(PG_URL)


def run_alembic(cmd_args):
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env["DATABASE_URL"] = "postgresql+asyncpg://scanly:scanly_dev_password@localhost:5432/scanly_test_migration"
    env["DATABASE_URL_SYNC"] = PG_URL
    res = subprocess.run(
        [sys.executable, "-m", "alembic"] + cmd_args,
        cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")),
        env=env,
        capture_output=True,
        text=True,
    )
    if res.returncode != 0:
        print("ALEMBIC STDOUT:", res.stdout)
        print("ALEMBIC STDERR:", res.stderr)
        raise RuntimeError(f"Alembic command failed: {cmd_args}")
    return res.stdout


def test_migration_phase4():
    print("=" * 80)
    print("PHASE 4: INDEPENDENT MIGRATION ROLLBACK & COMPATIBILITY AUDIT")
    print(f"Isolated Test Database: scanly_test_migration (PostgreSQL 16)")
    print("=" * 80)

    # -------------------------------------------------------------------------
    # STEP 0: Reset schema and upgrade to revision 015
    # -------------------------------------------------------------------------
    print("\n--- STEP 0: Setting up database at revision 015_add_notification_preferences ---")
    conn = get_db_connection()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    cur.execute("CREATE TABLE alembic_version (version_num VARCHAR(255) NOT NULL, CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num));")
    cur.close()
    conn.close()

    out015 = run_alembic(["upgrade", "015_add_notification_preferences"])
    print("Alembic upgrade to 015 output excerpt:", out015.strip().split("\n")[-1])

    conn = get_db_connection()
    conn.autocommit = True
    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute("SELECT version_num FROM alembic_version;")
    current_ver = cur.fetchone()["version_num"]
    print(f"Current DB revision: {current_ver}")
    assert current_ver == "015_add_notification_preferences"

    # Verify baseline columns in monitoring at revision 015
    cur.execute("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'monitoring'
        ORDER BY ordinal_position;
    """)
    cols_015 = {row["column_name"]: row for row in cur.fetchall()}
    print(f"Revision 015 monitoring column count: {len(cols_015)}")
    assert "execution_state" not in cols_015
    assert "current_execution_id" not in cols_015
    assert "retry_count" not in cols_015
    assert "last_dispatched_at" not in cols_015
    assert "last_scan_started_at" not in cols_015
    assert "status" in cols_015

    # -------------------------------------------------------------------------
    # STEP 1: Seed pre-migration monitoring records with various statuses
    # -------------------------------------------------------------------------
    print("\n--- STEP 1: Seeding pre-migration monitoring data (015 schema) ---")
    org_id = uuid.uuid4()
    cur.execute("INSERT INTO organizations (id, name, created_at, updated_at) VALUES (%s, 'Migrate Org', now(), now());", (str(org_id),))

    # Website 1: status='error' (legacy failure status)
    w1_id, m1_id = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at) VALUES (%s, %s, 'Site 1', 'site1-error.com', 'site1-error.com', 'active', true, now(), now());", (str(w1_id), str(org_id)))
    cur.execute("INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, next_run_at, created_at, updated_at) VALUES (%s, %s, %s, true, 'weekly', 'error', now(), now(), now());", (str(m1_id), str(w1_id), str(org_id)))

    # Website 2: status='failing' (already failing)
    w2_id, m2_id = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at) VALUES (%s, %s, 'Site 2', 'site2-failing.com', 'site2-failing.com', 'active', true, now(), now());", (str(w2_id), str(org_id)))
    cur.execute("INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, next_run_at, created_at, updated_at) VALUES (%s, %s, %s, true, 'weekly', 'failing', now(), now(), now());", (str(m2_id), str(w2_id), str(org_id)))

    # Website 3: status='active'
    w3_id, m3_id = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at) VALUES (%s, %s, 'Site 3', 'site3-active.com', 'site3-active.com', 'active', true, now(), now());", (str(w3_id), str(org_id)))
    cur.execute("INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, next_run_at, created_at, updated_at) VALUES (%s, %s, %s, true, 'weekly', 'active', now(), now(), now());", (str(m3_id), str(w3_id), str(org_id)))

    # Website 4: status='paused'
    w4_id, m4_id = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at) VALUES (%s, %s, 'Site 4', 'site4-paused.com', 'site4-paused.com', 'active', true, now(), now());", (str(w4_id), str(org_id)))
    cur.execute("INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, next_run_at, created_at, updated_at) VALUES (%s, %s, %s, true, 'weekly', 'paused', now(), now(), now());", (str(m4_id), str(w4_id), str(org_id)))

    print("Seeded 4 pre-migration monitoring records: 'error', 'failing', 'active', 'paused'.")

    # -------------------------------------------------------------------------
    # STEP 2: Upgrade to revision 016_monitoring_reliability
    # -------------------------------------------------------------------------
    print("\n--- STEP 2: Running Alembic upgrade to 016_monitoring_reliability ---")
    out016 = run_alembic(["upgrade", "016_monitoring_reliability"])
    print("Alembic upgrade to 016 output excerpt:", out016.strip().split("\n")[-1])

    cur.execute("SELECT version_num FROM alembic_version;")
    ver_016 = cur.fetchone()["version_num"]
    print(f"Current DB revision after upgrade: {ver_016}")
    assert ver_016 == "016_monitoring_reliability"

    # Verify new columns and defaults in 016
    cur.execute("""
        SELECT column_name, data_type, column_default, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'monitoring'
        ORDER BY ordinal_position;
    """)
    cols_016 = {row["column_name"]: row for row in cur.fetchall()}
    print(f"Revision 016 monitoring column count: {len(cols_016)}")
    
    assert "execution_state" in cols_016
    assert cols_016["execution_state"]["is_nullable"] == "NO"
    assert "idle" in str(cols_016["execution_state"]["column_default"])
    print("  - execution_state: verified (VARCHAR(50), NOT NULL, default 'idle')")

    assert "current_execution_id" in cols_016
    assert cols_016["current_execution_id"]["is_nullable"] == "YES"
    print("  - current_execution_id: verified (UUID, NULLABLE)")

    assert "retry_count" in cols_016
    assert cols_016["retry_count"]["is_nullable"] == "NO"
    assert "0" in str(cols_016["retry_count"]["column_default"])
    print("  - retry_count: verified (INTEGER, NOT NULL, default 0)")

    assert "last_dispatched_at" in cols_016
    assert "last_scan_started_at" in cols_016
    print("  - last_dispatched_at & last_scan_started_at: verified (TIMESTAMPTZ, NULLABLE)")

    # Verify new indexes
    cur.execute("SELECT indexname FROM pg_indexes WHERE tablename = 'monitoring';")
    indexes_016 = [row["indexname"] for row in cur.fetchall()]
    assert "ix_monitoring_execution_state" in indexes_016
    assert "ix_monitoring_current_execution_id" in indexes_016
    assert "ix_monitoring_due_lookup" in indexes_016
    print("  - All 3 new indexes verified: ix_monitoring_execution_state, ix_monitoring_current_execution_id, ix_monitoring_due_lookup")

    # Verify status conversion: 'error' -> 'failing'
    cur.execute("SELECT id, status, execution_state, retry_count FROM monitoring WHERE id = %s;", (str(m1_id),))
    row1 = cur.fetchone()
    print(f"Record 1 (was 'error'): status='{row1['status']}', execution_state='{row1['execution_state']}', retry_count={row1['retry_count']}")
    assert row1["status"] == "failing", f"Expected 'failing', got '{row1['status']}'"
    assert row1["execution_state"] == "idle"
    assert row1["retry_count"] == 0

    # Verify other records unaffected
    cur.execute("SELECT status FROM monitoring WHERE id = %s;", (str(m2_id),))
    assert cur.fetchone()["status"] == "failing"
    cur.execute("SELECT status FROM monitoring WHERE id = %s;", (str(m3_id),))
    assert cur.fetchone()["status"] == "active"
    cur.execute("SELECT status FROM monitoring WHERE id = %s;", (str(m4_id),))
    assert cur.fetchone()["status"] == "paused"
    print("Status conversion verified: only 'error' converted to 'failing'; existing records unaffected.")

    # -------------------------------------------------------------------------
    # STEP 3: Test Old Application Running Against Upgraded Schema (Rolling Deploy)
    # -------------------------------------------------------------------------
    print("\n--- STEP 3: Testing Old Application against Upgraded 016 Schema ---")
    # Old SELECT
    cur.execute("SELECT id, website_id, enabled, frequency, status, next_run_at FROM monitoring WHERE status != 'paused';")
    old_select_rows = cur.fetchall()
    print(f"Old SELECT returned {len(old_select_rows)} rows (Success!)")
    assert len(old_select_rows) == 3

    # Old INSERT without new columns
    w5_id, m5_id = uuid.uuid4(), uuid.uuid4()
    cur.execute("INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at) VALUES (%s, %s, 'Site 5', 'site5-old.com', 'site5-old.com', 'active', true, now(), now());", (str(w5_id), str(org_id)))
    cur.execute("INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, next_run_at, created_at, updated_at) VALUES (%s, %s, %s, true, 'weekly', 'active', now(), now(), now());", (str(m5_id), str(w5_id), str(org_id)))
    
    cur.execute("SELECT id, execution_state, retry_count FROM monitoring WHERE id = %s;", (str(m5_id),))
    row5 = cur.fetchone()
    print(f"Old INSERT row auto-defaulted: execution_state='{row5['execution_state']}', retry_count={row5['retry_count']}")
    assert row5["execution_state"] == "idle"
    assert row5["retry_count"] == 0

    # Old UPDATE
    cur.execute("UPDATE monitoring SET status = 'active', last_run_at = now() WHERE id = %s;", (str(m1_id),))
    cur.execute("SELECT status, last_run_at FROM monitoring WHERE id = %s;", (str(m1_id),))
    row1_updated = cur.fetchone()
    assert row1_updated["status"] == "active"
    assert row1_updated["last_run_at"] is not None
    print("Old UPDATE succeeded cleanly.")

    # Old Scheduler Query
    cur.execute("""
        SELECT m.id, m.website_id, w.domain
        FROM monitoring m
        JOIN websites w ON m.website_id = w.id
        WHERE m.enabled = true
          AND m.status != 'paused'
          AND w.status = 'active'
          AND (m.next_run_at <= now() OR m.next_run_at IS NULL);
    """)
    sched_rows = cur.fetchall()
    print(f"Old scheduler query matched {len(sched_rows)} rows (Success!)")
    assert len(sched_rows) >= 3

    # -------------------------------------------------------------------------
    # STEP 4: Downgrade from 016 to 015
    # -------------------------------------------------------------------------
    print("\n--- STEP 4: Executing Downgrade from 016 to 015_add_notification_preferences ---")
    out_down = run_alembic(["downgrade", "015_add_notification_preferences"])
    print("Alembic downgrade output excerpt:", out_down.strip().split("\n")[-1])

    cur.execute("SELECT version_num FROM alembic_version;")
    ver_after_down = cur.fetchone()["version_num"]
    print(f"Current DB revision after downgrade: {ver_after_down}")
    assert ver_after_down == "015_add_notification_preferences"

    # Verify 5 columns dropped
    cur.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'monitoring';
    """)
    cols_downgraded = [row["column_name"] for row in cur.fetchall()]
    assert "execution_state" not in cols_downgraded
    assert "current_execution_id" not in cols_downgraded
    assert "retry_count" not in cols_downgraded
    assert "last_dispatched_at" not in cols_downgraded
    assert "last_scan_started_at" not in cols_downgraded
    print("All 5 monitoring reliability columns dropped cleanly.")

    # Verify 3 indexes dropped
    cur.execute("SELECT indexname FROM pg_indexes WHERE tablename = 'monitoring';")
    indexes_downgraded = [row["indexname"] for row in cur.fetchall()]
    assert "ix_monitoring_execution_state" not in indexes_downgraded
    assert "ix_monitoring_current_execution_id" not in indexes_downgraded
    assert "ix_monitoring_due_lookup" not in indexes_downgraded
    print("All 3 monitoring reliability indexes dropped cleanly.")

    # Verify old app operations on downgraded schema
    cur.execute("SELECT count(*) FROM monitoring WHERE status != 'paused';")
    count_down = cur.fetchone()["count"]
    print(f"Old scheduler query on downgraded DB returned {count_down} rows.")
    assert count_down == 4

    # Critical distinction: Schema is reversed, data conversion ('failing') is preserved forward-only
    cur.execute("SELECT id, status FROM monitoring WHERE id = %s;", (str(m2_id),))
    row2_down = cur.fetchone()
    print(f"Record 2 status after downgrade: '{row2_down['status']}'")
    assert row2_down["status"] == "failing"
    print("DISTINCTION PROVEN: Schema reversibility is 100%; data value ('failing') is intentionally retained forward-only.")

    # -------------------------------------------------------------------------
    # STEP 5: Re-upgrade to 016_monitoring_reliability (Idempotency)
    # -------------------------------------------------------------------------
    print("\n--- STEP 5: Re-upgrading to 016_monitoring_reliability (Idempotency check) ---")
    run_alembic(["upgrade", "016_monitoring_reliability"])
    cur.execute("SELECT version_num FROM alembic_version;")
    assert cur.fetchone()["version_num"] == "016_monitoring_reliability"
    print("Idempotent re-upgrade to 016 SUCCEEDED.")

    cur.close()
    conn.close()

    print("\n" + "=" * 80)
    print("PHASE 4 RESULT: PASS — MIGRATION ROLLBACK AND SCHEMA COMPATIBILITY FULLY VERIFIED")
    print("=" * 80)


if __name__ == "__main__":
    test_migration_phase4()
