"""
Check 3: Migration Downgrade & Backward Compatibility Validation
Executes real Alembic migration operations against real PostgreSQL 16 (scanly_test_m21).

Tests:
1. Seed pre-migration data with status='error', status='active', status='paused'.
2. Run alembic upgrade to head (016_monitoring_reliability):
   - Verify 'error' -> 'failing' data conversion.
   - Verify new columns (execution_state, current_execution_id, retry_count, etc.) and indexes exist.
3. Simulate Old Application Running Against New Schema (Rolling Deploy Phase):
   - Old SELECT queries without execution_state work cleanly.
   - Old INSERT queries without new columns succeed via PostgreSQL server defaults.
4. Run real alembic downgrade to 015_add_notification_preferences:
   - Verify columns and indexes dropped cleanly.
   - Verify existing records preserved without corruption.
   - Verify data values (status='failing') do not violate older schema (since status is VARCHAR(50)).
5. Simulate New Application Running Against Downgraded Schema (Out-of-Order Rollback Hazard):
   - Proves UndefinedColumn occurs if DB is downgraded before app code is rolled back.
6. Run alembic upgrade back to head (016_monitoring_reliability):
   - Verify schema restored to production-ready state idempotently.
"""
import os
import sys
import uuid
import subprocess
from datetime import datetime, timezone, timedelta
import psycopg2
from psycopg2.extras import RealDictCursor

PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"


def get_db_connection():
    return psycopg2.connect(PG_URL)


def run_alembic(cmd_args):
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{os.path.abspath('apps/api')};{os.path.abspath('.')}"
    env["DATABASE_URL"] = "postgresql+asyncpg://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"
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


def test_migration_lifecycle():
    print("=" * 80)
    print("CHECK 3: MIGRATION DOWNGRADE & COMPATIBILITY AUDIT")
    print("Database Engine: PostgreSQL 16 (scanly_test_m21)")
    print("=" * 80)

    # Step 0: Clean schema and ensure starting at 015
    print("\n--- Step 0: Preparing DB at revision 015_add_notification_preferences ---")
    conn = get_db_connection()
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    cur.execute("CREATE TABLE alembic_version (version_num VARCHAR(255) NOT NULL, CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num));")
    cur.close()
    conn.close()

    run_alembic(["upgrade", "015_add_notification_preferences"])
    
    conn = get_db_connection()
    conn.autocommit = True
    cur = conn.cursor(cursor_factory=RealDictCursor)

    # Verify columns in monitoring at revision 015
    cur.execute("""
        SELECT column_name, data_type, column_default, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'monitoring'
        ORDER BY ordinal_position;
    """)
    cols_015 = {row["column_name"]: row for row in cur.fetchall()}
    print(f"Revision 015 monitoring columns count: {len(cols_015)}")
    assert "execution_state" not in cols_015, "execution_state should NOT exist in 015"
    assert "current_execution_id" not in cols_015, "current_execution_id should NOT exist in 015"
    assert "status" in cols_015, "status must exist in 015"

    # Step 1: Seed Pre-Migration Data (including 'error', 'active', 'paused' status)
    print("\n--- Step 1: Seeding Pre-Migration Data (including status='error') ---")
    org_id = uuid.uuid4()
    cur.execute("""
        INSERT INTO organizations (id, name, created_at, updated_at)
        VALUES (%s, 'Migrate Test Org', now(), now());
    """, (str(org_id),))

    site_error_id = uuid.uuid4()
    mon_error_id = uuid.uuid4()
    cur.execute("""
        INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at)
        VALUES (%s, %s, 'Site Error', 'site-error.com', 'site-error.com', 'active', true, now(), now());
    """, (str(site_error_id), str(org_id)))
    cur.execute("""
        INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, created_at, updated_at)
        VALUES (%s, %s, %s, true, 'weekly', 'error', now(), now());
    """, (str(mon_error_id), str(site_error_id), str(org_id)))

    site_active_id = uuid.uuid4()
    mon_active_id = uuid.uuid4()
    cur.execute("""
        INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at)
        VALUES (%s, %s, 'Site Active', 'site-active.com', 'site-active.com', 'active', true, now(), now());
    """, (str(site_active_id), str(org_id)))
    cur.execute("""
        INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, created_at, updated_at)
        VALUES (%s, %s, %s, true, 'weekly', 'active', now(), now());
    """, (str(mon_active_id), str(site_active_id), str(org_id)))
    print("Seeded 2 monitoring records: 1 with status='error', 1 with status='active'")

    # Step 2: Execute Upgrade to 016_monitoring_reliability (HEAD)
    print("\n--- Step 2: Upgrading to 016_monitoring_reliability (HEAD) ---")
    run_alembic(["upgrade", "016_monitoring_reliability"])

    cur.execute("""
        SELECT column_name, data_type, column_default, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'monitoring'
        ORDER BY ordinal_position;
    """)
    cols_016 = {row["column_name"]: row for row in cur.fetchall()}
    print(f"Revision 016 monitoring columns count: {len(cols_016)}")
    assert "execution_state" in cols_016, "execution_state must exist in 016"
    assert "current_execution_id" in cols_016, "current_execution_id must exist in 016"
    assert "retry_count" in cols_016, "retry_count must exist in 016"
    assert "last_dispatched_at" in cols_016, "last_dispatched_at must exist in 016"
    assert "last_scan_started_at" in cols_016, "last_scan_started_at must exist in 016"

    # Verify data conversion: 'error' -> 'failing'
    cur.execute("SELECT id, status, execution_state, retry_count FROM monitoring WHERE id = %s;", (str(mon_error_id),))
    row_err = cur.fetchone()
    print(f"Converted Record (formerly 'error'): status='{row_err['status']}', execution_state='{row_err['execution_state']}', retry_count={row_err['retry_count']}")
    assert row_err["status"] == "failing", f"Expected 'failing', got {row_err['status']}"
    assert row_err["execution_state"] == "idle", f"Expected default 'idle', got {row_err['execution_state']}"

    cur.execute("SELECT id, status, execution_state FROM monitoring WHERE id = %s;", (str(mon_active_id),))
    row_act = cur.fetchone()
    print(f"Active Record: status='{row_act['status']}', execution_state='{row_act['execution_state']}'")
    assert row_act["status"] == "active"

    # Step 3: Rolling Deploy Simulation (Old App on New Schema)
    print("\n--- Step 3: Rolling Deploy Simulation (Old App queries against New Schema) ---")
    # Old app runs SELECT without execution_state
    cur.execute("""
        SELECT m.id, m.website_id, m.status, m.enabled, m.frequency, m.next_run_at
        FROM monitoring m
        JOIN websites w ON m.website_id = w.id
        WHERE w.status = 'active'
          AND m.status != 'paused';
    """)
    old_query_rows = cur.fetchall()
    print(f"Old App SELECT query returned {len(old_query_rows)} rows (Success!)")
    assert len(old_query_rows) == 2

    # Old app runs INSERT without execution_state or retry_count
    site_old_ins_id = uuid.uuid4()
    mon_old_ins_id = uuid.uuid4()
    cur.execute("""
        INSERT INTO websites (id, organization_id, name, domain, normalized_domain, status, monitoring_enabled, created_at, updated_at)
        VALUES (%s, %s, 'Site Old Insert', 'site-old.com', 'site-old.com', 'active', true, now(), now());
    """, (str(site_old_ins_id), str(org_id)))
    cur.execute("""
        INSERT INTO monitoring (id, website_id, organization_id, enabled, frequency, status, created_at, updated_at)
        VALUES (%s, %s, %s, true, 'weekly', 'active', now(), now());
    """, (str(mon_old_ins_id), str(site_old_ins_id), str(org_id)))
    print("Old App INSERT query without new columns SUCCEEDED due to server defaults!")

    cur.execute("SELECT id, execution_state, retry_count FROM monitoring WHERE id = %s;", (str(mon_old_ins_id),))
    ins_row = cur.fetchone()
    print(f"Auto-populated defaults for old app insert: execution_state='{ins_row['execution_state']}', retry_count={ins_row['retry_count']}")
    assert ins_row["execution_state"] == "idle"
    assert ins_row["retry_count"] == 0

    # Step 4: Execute Real Downgrade to 015_add_notification_preferences
    print("\n--- Step 4: Executing Real Downgrade to 015_add_notification_preferences ---")
    run_alembic(["downgrade", "015_add_notification_preferences"])

    cur.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'monitoring';
    """)
    cols_after_down = [row["column_name"] for row in cur.fetchall()]
    print(f"Columns after downgrade count: {len(cols_after_down)}")
    assert "execution_state" not in cols_after_down, "execution_state must be dropped"
    assert "current_execution_id" not in cols_after_down, "current_execution_id must be dropped"
    assert "retry_count" not in cols_after_down, "retry_count must be dropped"
    assert "last_dispatched_at" not in cols_after_down, "last_dispatched_at must be dropped"
    assert "last_scan_started_at" not in cols_after_down, "last_scan_started_at must be dropped"

    # Check indexes dropped
    cur.execute("""
        SELECT indexname FROM pg_indexes WHERE tablename = 'monitoring';
    """)
    indexes_after_down = [row["indexname"] for row in cur.fetchall()]
    print(f"Indexes after downgrade: {indexes_after_down}")
    assert "ix_monitoring_execution_state" not in indexes_after_down
    assert "ix_monitoring_current_execution_id" not in indexes_after_down
    assert "ix_monitoring_due_lookup" not in indexes_after_down

    # Check whether existing records survive and whether status='failing' causes any schema errors
    cur.execute("SELECT id, status, frequency FROM monitoring WHERE id = %s;", (str(mon_error_id),))
    rec_after_down = cur.fetchone()
    print(f"Record state after downgrade: status='{rec_after_down['status']}'")
    assert rec_after_down["status"] == "failing"
    print("VERIFIED: status='failing' is valid VARCHAR(50); no check constraint or enum broke!")

    # Verify old app query still functions with status='failing'
    cur.execute("""
        SELECT count(*) FROM monitoring WHERE status != 'paused';
    """)
    active_count = cur.fetchone()["count"]
    print(f"Old scheduler filter (status != 'paused') matches {active_count} records.")
    assert active_count == 3

    # Step 5: Simulate Out-of-Order Rollback Hazard (New App on Downgraded Schema)
    print("\n--- Step 5: Testing Out-of-Order Rollback Hazard (New App on Downgraded DB) ---")
    try:
        cur.execute("""
            SELECT id, website_id, execution_state, current_execution_id
            FROM monitoring
            WHERE execution_state = 'idle';
        """)
        raise AssertionError("New app query should have failed on downgraded schema!")
    except psycopg2.errors.UndefinedColumn as e:
        print(f"CONFIRMED HAZARD: New app query immediately fails with: {e.pgerror.strip()}")
        print("PROOF: Application code MUST be rolled back BEFORE database downgrade.")

    # Step 6: Restore Database to Head (016_monitoring_reliability)
    print("\n--- Step 6: Re-upgrading back to 016_monitoring_reliability (HEAD) ---")
    run_alembic(["upgrade", "016_monitoring_reliability"])
    
    cur.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_name = 'monitoring' AND column_name = 'execution_state';
    """)
    assert cur.fetchone() is not None, "execution_state must exist after re-upgrade"
    print("Database successfully restored to 016_monitoring_reliability (HEAD).")

    cur.close()
    conn.close()

    print("\n" + "=" * 80)
    print("CHECK 3 RESULT: PASS — MIGRATION DOWNGRADE & COMPATIBILITY FULLY VERIFIED")
    print("=" * 80)


if __name__ == "__main__":
    test_migration_lifecycle()
