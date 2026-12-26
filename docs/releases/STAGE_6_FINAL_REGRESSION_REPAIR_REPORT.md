# Stage 6 Final Regression Repair Report

**Project:** SiteSecura (`https://sitesecura.com`)  
**Release Candidate Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, Alembic `031_featured_badges`)  
**Protected Source Workspace:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, read-only, `SRC_STATUS=1174` unchanged)  

---

## 1. Stage 6 Baseline State (Pre-Edit Audit)

- RC branch/HEAD verified: `release/sitesecura-consolidated-2026-12` @ `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`.
- Alembic head/branches: `031_featured_badges (head)`, single coherent chain, zero branch splits.
- All `9` Stage 4 allowlist files in RC matched `STAGE_4_RELEASE_ALLOWLIST.json` SHA-256 digests (`0` drift).
- Local `scanly-postgres` (`5432`) and `scanly-redis` (`6379`) preserved `(healthy)`; dedicated isolated Stage 6 containers `sitesecura-stage6-pg` (`postgres:16-alpine`, `55432`) and `sitesecura-stage6-redis` (`redis:7-alpine`, `56379`) provisioned for isolated testing and removed cleanly afterward.

---

## 2. Remediated Findings (`BLK-006`, `BLK-007`, and Stage 6 Discovered Concurrency & Docker Bugs)

### A. `BLK-006` — `tests/test_mr10_deploy_rollback_recovery.py` (`1/7` failed -> `7/7` passed)
- **Classification:** Test assertion drift (`TEST_ONLY`).
- **Before Result (Stage 6 baseline run):** `1 failed, 6 deselected` (`EXIT=1`, `27.04s`) on `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety`.
- **Root Cause:** `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety` creates a fresh ephemeral PostgreSQL 16 database, runs `alembic upgrade head` against the current repository (`031_featured_badges`), runs `scripts/backup_postgres.sh` (which records `SELECT version_num FROM alembic_version` into `.meta`), and then runs `scripts/test_restore.sh`. However, lines `328` and `343` asserted hardcoded historical `'018_nullable_ai_gen_website'`. Meanwhile, `test_mr10_full_deploy_and_fast_image_rollback_e2e_and_failure_gates` explicitly wraps frozen base image `scanly-api:a10-rc` (whose internal code is pinned to `018_nullable_ai_gen_website`) to test rolling across historical image metadata.
- **Technical Fix Applied:** Resolved `expected_head` dynamically inside `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety` via `ScriptDirectory.from_config(Config(str(API_DIR / "alembic.ini"))).get_current_head()`, asserted `expected_head == "031_featured_badges"`, verified both `.meta` (`ALEMBIC_REVISION='{expected_head}'`) and `test_restore.sh` output (`Alembic revision = {expected_head}`), and added an explicit post-restore PostgreSQL query verifying `SELECT version_num FROM alembic_version` equals `expected_head`. Preserved historical `scanly-api:a10-rc` (`018` vs `016`) rollback compatibility coverage in `test_mr10_full_deploy_and_fast_image_rollback_e2e_and_failure_gates` intact.
- **Re-Verification:** **`7 passed, 0 failed`** (`EXIT=0`, `584.72s`).

### B. `BLK-007` — `tests/test_monitoring_mr21_integration.py` (`4/4` failed -> `4/4` passed)
- **Classification:** Test fixture / schema version drift (`TEST_ONLY`).
- **Before Result (Stage 6 baseline run):** `4 failed` (`EXIT=1`, `55.22s`), all raising `psycopg2.errors.UndefinedColumn: column "last_webhook_event_at" of relation "subscriptions" does not exist`.
- **Root Cause:** Diffing PostgreSQL schema at `016_monitoring_reliability` against current SQLAlchemy `031` ORM models (`Base.metadata`) established exact column additions after `016`: `subscriptions.last_payment_succeeded_at` & `subscriptions.last_webhook_event_at` (migration `019`), and `monitoring.availability_status` & `monitoring.consecutive_down_count` (migration `021`). All `4` MR21 tests initialized the DB to `016`/`017` and then used `031` ORM models (`Subscription`, `Monitoring`, and expired `Website` relationship loaders).
- **Technical Fix Applied (Preserving Migration Coverage Separately from Current-Schema Integration):**
  1. **Historical Compatibility Test (`test_phase3_migration_017_all_legacy_scenarios_on_postgres`):** Kept the exact `016 -> 017 -> downgrade 016 -> upgrade 017 -> upgrade head` PostgreSQL verification intact, using schema-accurate SQLAlchemy Core `Table` definitions (`legacy_subscriptions`, `legacy_websites`, `legacy_monitoring`) prior to `upgrade head` so `031`-only columns are never referenced against `016`/`017` tables (plus capturing row UUIDs prior to `db.commit()` to avoid post-commit relationship lazy loading). After `upgrade head` reaches `031`, current `Monitoring` ORM row verification runs cleanly.
  2. **Current-Schema Integration Tests (`test_phase4`, `test_phase5_6_8`, `test_phase7`):** Added `_reset_schema_and_upgrade_to_head(...)` so `SKIP LOCKED` contention, live Celery worker + Beat end-to-end execution, `get_admin_system_health`, broker outage recovery, and subscription renewal execute against the current `031_featured_badges` schema, updating `health.database["migration_head"]` to `_current_alembic_head()`. Zero production ORM columns or migrations were weakened or altered.
- **Re-Verification:** **`4 passed, 0 failed`** (`EXIT=0`, both standalone `89.21s` and inside Combined Live Infra Group `32 passed`).

### C. Stage 6 Discovery — PostgreSQL 16 Concurrency Deadlock in `apps/api/app/services/monitoring_incident_service.py`
- **Classification:** Production Concurrency Code Defect (`PRODUCTION_CODE`).
- **Observed Reproduction (`tests/test_email7_real_infra.py::test_b3_pg16_monitoring_incident_partial_index_and_concurrency`):** Under `ProcessPoolExecutor(max_workers=6)` against live PostgreSQL `16.14`, concurrent workers executing `record_availability_probe_result(...)` hit `psycopg2.errors.DeadlockDetected` (`Process 446 waits for ShareLock on transaction 1567 ... Process 447 waits for ExclusiveLock on tuple (0,3) in relation "monitoring"`).
- **Root Cause:** `record_availability_probe_result(...)` mutated `mon` (`Monitoring`) in memory before entering `with sync_db.begin_nested():` / `INSERT INTO monitoring_incidents` without first serializing access on the parent `Monitoring` row. Concurrent transactions acquired partial unique index locks on `monitoring_incidents` and row `ExclusiveLock`s on `monitoring` in opposing orders (lock-inversion deadlock + risk of stale `consecutive_down_count` reads).
- **Technical Fix Applied (`apps/api/app/services/monitoring_incident_service.py#L291-L301`):** On PostgreSQL (`sync_db.bind.dialect.name == "postgresql"` and `getattr(mon, "id", None) is not None`), acquire `select(Monitoring.id).where(Monitoring.id == mon.id).with_for_update()` and execute `sync_db.refresh(mon)` at the start of `record_availability_probe_result(...)` before checking state or touching `MonitoringIncident`. SQLite and non-DB unit behaviors remain untouched; the existing `IntegrityError` savepoint handler remains in place as defense-in-depth.
- **Re-Verification:** `tests/test_email6_workflows.py` (`7 passed`), `tests/test_email7_real_infra.py` (`7 passed` including 6-process incident concurrency), and `SUITE_3A` (`204 passed`) all passed with `0` failures after this fix.

### D. Stage 6 Docker Image Optimization — `infra/Dockerfile.web`
- **Classification:** Infrastructure / Build Optimization (`INFRASTRUCTURE`).
- **Details:** Pruned build-only webpack/swc/eslint incremental caches (`rm -rf .next/cache/webpack .next/cache/swc .next/cache/eslint .next/cache/.tsbuildinfo`) in builder stage; reduced `scanly-web` from `1.72GB` (`292,122,552` B compressed) to `1.12GB` (`226,414,559` B compressed) without touching `package-lock.json` or runtime packages.

---

## 3. Summary of Stage 6 Changed Files (RC Workspace Only)

| File | Classification | Before SHA-256 (RC Pre-Stage 6) | After SHA-256 (RC Final) |
|---|---|---|---|
| `tests/test_mr10_deploy_rollback_recovery.py` | `TEST_ONLY` | `57b95138396d0f66b57851b2e0f598069f3112d3feb2903081baa028ef84a626` | `44d92d285bec84d67b320dde15a504c0f53aa5578e6fcfe830f274a2827317d5` |
| `tests/test_monitoring_mr21_integration.py` | `TEST_ONLY` | `3e2e486ac5af39ed51ad4eaedbcf22b6ba4aa09955fe5093530c9de383bf7811` | `c343a69e348de1afe5301a2b53fedbd651693344fbde58526ee41464027d0597` |
| `apps/api/app/services/monitoring_incident_service.py` | `PRODUCTION_CODE` | `4b44a1b4013a0f51cc626acf3b3f544347e4a6afe11a4d146383e49f28b39667` | `a9d099de200451bd547c856b532d209feacd613e9c596dbb883fca46bb8f9b91` |
| `infra/Dockerfile.web` | `INFRASTRUCTURE` | `9732613bdf6db1ac5db2a8931679b10183724d8d173d8457bed5dd8ad5f3d6c5` | `b7bdb96be25d7f05108e2823c188a3f8f3b4b71f668d234820567237dd4cbf13` |
