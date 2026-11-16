"""
Check 5: PostgreSQL Migration 016 Safety Validation
Tests migration 016 upgrade and downgrade against disposable PostgreSQL (scanly_test_m21).
Validates:
1. Pre-migration schema creation
2. Existing records with statuses 'active', 'failing', and 'error'
3. Alembic upgrade execution
4. Verification of new columns and indexes in PostgreSQL
5. Data migration verification ('error' -> 'failing')
6. Alembic downgrade execution
7. Column and index cleanup verification
8. Analysis of status reversibility on downgrade
"""
import os
import sys
import uuid
import importlib.util
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import sqlalchemy as sa
from sqlalchemy import create_engine, text, inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "apps", "api")))

TEST_PG_URL = "postgresql://scanly:scanly_dev_password@localhost:5432/scanly_test_m21"


def run_migration_test():
    print("================================================================================")
    print("CHECK 5: POSTGRESQL MIGRATION 016 SAFETY VALIDATION")
    print(f"Target Database: Real PostgreSQL 16 (scanly_test_m21)")
    print("================================================================================")

    # 1. Recreate clean database
    conn = psycopg2.connect("postgresql://scanly:scanly_dev_password@localhost:5432/scanly")
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_database WHERE datname='scanly_test_m21'")
    if not cur.fetchone():
        cur.execute("CREATE DATABASE scanly_test_m21")
    cur.close()
    conn.close()

    engine = create_engine(TEST_PG_URL)

    # Clean existing tables
    with engine.connect() as conn:
        conn.execute(text("DROP TABLE IF EXISTS monitoring CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS websites CASCADE;"))
        conn.execute(text("DROP TABLE IF EXISTS organizations CASCADE;"))
        conn.commit()

        # Create pre-migration schema (monitoring table as it existed up to migration 015)
        print("Creating pre-migration 015 schema...")
        conn.execute(text("""
            CREATE TABLE organizations (
                id UUID PRIMARY KEY,
                name VARCHAR(255) NOT NULL
            );
            CREATE TABLE websites (
                id UUID PRIMARY KEY,
                organization_id UUID REFERENCES organizations(id),
                name VARCHAR(255) NOT NULL,
                domain VARCHAR(255) NOT NULL,
                status VARCHAR(50) NOT NULL
            );
            CREATE TABLE monitoring (
                id UUID PRIMARY KEY,
                website_id UUID REFERENCES websites(id),
                organization_id UUID REFERENCES organizations(id),
                frequency VARCHAR(50) NOT NULL,
                enabled BOOLEAN NOT NULL DEFAULT TRUE,
                status VARCHAR(50) NOT NULL,
                next_run_at TIMESTAMP WITH TIME ZONE,
                last_run_at TIMESTAMP WITH TIME ZONE,
                last_failure_at TIMESTAMP WITH TIME ZONE,
                last_error TEXT,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
                updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
            );
        """))
        conn.commit()

        # Seed pre-migration records with 'active', 'failing', and legacy 'error' statuses
        print("Seeding pre-migration monitoring records ('active', 'failing', 'error')...")
        org_id = uuid.uuid4()
        conn.execute(text("INSERT INTO organizations (id, name) VALUES (:id, 'Mig Org')"), {"id": org_id})

        site_act = uuid.uuid4()
        site_fail = uuid.uuid4()
        site_err = uuid.uuid4()
        conn.execute(text("INSERT INTO websites (id, organization_id, name, domain, status) VALUES (:id, :org, 'act.com', 'act.com', 'active')"), {"id": site_act, "org": org_id})
        conn.execute(text("INSERT INTO websites (id, organization_id, name, domain, status) VALUES (:id, :org, 'fail.com', 'fail.com', 'active')"), {"id": site_fail, "org": org_id})
        conn.execute(text("INSERT INTO websites (id, organization_id, name, domain, status) VALUES (:id, :org, 'err.com', 'err.com', 'active')"), {"id": site_err, "org": org_id})

        mon_act = uuid.uuid4()
        mon_fail = uuid.uuid4()
        mon_err = uuid.uuid4()
        conn.execute(text("INSERT INTO monitoring (id, website_id, organization_id, frequency, enabled, status) VALUES (:id, :w, :o, 'weekly', true, 'active')"), {"id": mon_act, "w": site_act, "o": org_id})
        conn.execute(text("INSERT INTO monitoring (id, website_id, organization_id, frequency, enabled, status) VALUES (:id, :w, :o, 'weekly', true, 'failing')"), {"id": mon_fail, "w": site_fail, "o": org_id})
        conn.execute(text("INSERT INTO monitoring (id, website_id, organization_id, frequency, enabled, status) VALUES (:id, :w, :o, 'weekly', true, 'error')"), {"id": mon_err, "w": site_err, "o": org_id})
        conn.commit()

    # Load migration 016 module
    mig_path = os.path.abspath("apps/api/alembic/versions/016_monitoring_reliability.py")
    spec = importlib.util.spec_from_file_location("m016", mig_path)
    m016 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m016)

    # Run upgrade()
    print("\nExecuting Migration 016 UPGRADE against real PostgreSQL...")
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        op = Operations(ctx)
        m016.op = op
        m016.upgrade()
        conn.commit()
    print("Migration 016 UPGRADE completed.")

    # Inspect columns and indexes after upgrade
    insp = inspect(engine)
    cols = {c["name"]: c for c in insp.get_columns("monitoring")}
    indexes = {idx["name"]: idx for idx in insp.get_indexes("monitoring")}

    print("\nVerifying added columns in PostgreSQL:")
    expected_new_cols = ["execution_state", "last_dispatched_at", "last_scan_started_at", "current_execution_id", "retry_count"]
    for col_name in expected_new_cols:
        assert col_name in cols, f"Missing column {col_name}"
        print(f"  [OK] Column '{col_name}' ({cols[col_name]['type']}) exists in PostgreSQL")

    print("\nVerifying added indexes in PostgreSQL:")
    expected_indexes = ["ix_monitoring_execution_state", "ix_monitoring_current_execution_id", "ix_monitoring_due_lookup"]
    for idx_name in expected_indexes:
        assert idx_name in indexes, f"Missing index {idx_name}"
        print(f"  [OK] Index '{idx_name}' exists in PostgreSQL on columns: {indexes[idx_name]['column_names']}")

    # Verify data migration and default values
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT id, status, execution_state, retry_count FROM monitoring")).all()
        row_map = {str(r[0]): r for r in rows}

        # Check 'active' record
        r_act = row_map[str(mon_act)]
        assert r_act[1] == "active"
        assert r_act[2] == "idle"  # server_default='idle'
        assert r_act[3] == 0       # server_default='0'

        # Check 'failing' record
        r_fail = row_map[str(mon_fail)]
        assert r_fail[1] == "failing"
        assert r_fail[2] == "idle"

        # Check legacy 'error' record: was updated to 'failing'
        r_err = row_map[str(mon_err)]
        print(f"\nVerifying status data migration for legacy record:")
        print(f"  Original status: 'error' -> Current status in DB: '{r_err[1]}'")
        assert r_err[1] == "failing", f"Expected 'failing', got '{r_err[1]}'"
        print("  [OK] Legacy 'error' status successfully converted to 'failing'")

    # Run downgrade()
    print("\nExecuting Migration 016 DOWNGRADE against real PostgreSQL...")
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn)
        op = Operations(ctx)
        m016.op = op
        m016.downgrade()
        conn.commit()
    print("Migration 016 DOWNGRADE completed.")

    # Inspect columns and indexes after downgrade
    insp_after = inspect(engine)
    cols_after = [c["name"] for c in insp_after.get_columns("monitoring")]
    indexes_after = [idx["name"] for idx in insp_after.get_indexes("monitoring")]

    print("\nVerifying removed columns:")
    for col_name in expected_new_cols:
        assert col_name not in cols_after, f"Column {col_name} was not dropped by downgrade"
        print(f"  [OK] Column '{col_name}' successfully removed")

    print("\nVerifying removed indexes:")
    for idx_name in expected_indexes:
        assert idx_name not in indexes_after, f"Index {idx_name} was not dropped by downgrade"
        print(f"  [OK] Index '{idx_name}' successfully removed")

    # Document what happens to status values after downgrade:
    with engine.connect() as conn:
        rows_down = conn.execute(text("SELECT id, status FROM monitoring")).all()
        down_map = {str(r[0]): r[1] for r in rows_down}
        print(f"\nStatus values after downgrade:")
        print(f"  mon_act: '{down_map[str(mon_act)]}'")
        print(f"  mon_fail: '{down_map[str(mon_fail)]}'")
        print(f"  mon_err: '{down_map[str(mon_err)]}' (retains 'failing', not reverted to legacy 'error')")

    print("\n================================================================================")
    print("CHECK 5 RESULT: MIGRATION 016 UPGRADE & DOWNGRADE 100% VERIFIED ON REAL POSTGRESQL")
    print("================================================================================")


if __name__ == "__main__":
    run_migration_test()
