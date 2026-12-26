# Stage 5 PostgreSQL 16 Migration & Concurrency Report

**Project:** SiteSecura (`https://sitesecura.com`)  
**Workspace Audited:** `D:\Sitesecura\scanly-rc-2026-12` (`Alembic head: 031_featured_badges`)  
**Database Engine Verified:** PostgreSQL `16.14` (`postgres:16-alpine` on isolated `sitesecura-stage5-pg`, port `55432`)  

---

## 1. Fresh Migration Chain Execution (`001` -> `031_featured_badges`)

During Stage 4, `alembic upgrade head --sql` stopped at `005_add_ai_generations.py` because offline `MockConnection` cannot execute `sa.inspect(bind)`. During Stage 5, the full migration chain ran against a live, empty PostgreSQL `16.14` database (`stage5_mig_verify`):

| Step | Command / Action | Exit | Observed Result |
|---|---|---:|---|
| 1 | `alembic upgrade 005_add_ai_generations` on empty `stage5_mig_verify` | `0` | Clean pass (`005` runtime `sa.inspect(bind)` verified live against PG 16) |
| 2 | `alembic upgrade head` | `0` | Advanced cleanly to **`031_featured_badges (head)`** |
| 3 | `alembic heads` & `alembic branches` | `0` | Single coherent head `031_featured_badges (head)`; `0` branch splits |
| 4 | Repeat `alembic upgrade head` (idempotency check) | `0` | Clean no-op, exited `0` |

---

## 2. Live PostgreSQL 16 vs SQLAlchemy ORM Schema Parity

Live schema introspection against `stage5_mig_verify` compared `PostgreSQL 16.14` metadata with `app.models` (`Base.metadata`):

- **PostgreSQL Tables (`50`):** `49` application tables + `alembic_version`.
- **SQLAlchemy ORM Tables (`49`):** Exact 1:1 match (`MISSING_IN_PG: []`, `EXTRA_IN_PG: ['alembic_version']`, `COLUMN_SET_DIFFS: []`).
- **`featured_badges` (`031_featured_badges`) Structural Verification:**
  - Columns: **`24`** columns verified.
  - Primary Key: `featured_badges_pkey`.
  - Check Constraints: **`3`** verified.
  - Foreign Keys: **`2`** `SET NULL` foreign keys referencing `users(id)`.
  - Indexes: **`5`** indexes verified, including unique `ix_featured_badges_slug`.
- **JSON / JSONB Columns:** **`17`** JSON/JSONB columns verified across schema models.

---

## 3. Backup, Restore & Transactional DDL Recovery Verification

| Check | Target Database | Exit | Observed Output / Evidence |
|---|---|---:|---|
| Custom-format dump (`pg_dump -Fc`) | `stage5_mig_verify` | `0` | Archive size: **`202,737` bytes** |
| Full restore (`pg_restore`) | `stage5_mig_restore` | `0` | `RESTORED_TABLES_COUNT=50`, `MATCHES_SOURCE=True`, `ALEMBIC_REV=031_featured_badges` |
| Aborted DDL rollback & forward recovery | `stage5_mig_recovery` | `0` | Forced failed transaction rolled back cleanly (`probe_table_rolled_back=True`, `rev_before=030_blog_performance_indexes`); subsequent `alembic upgrade head` -> `031_featured_badges` |

---

## 4. PostgreSQL Concurrency & Legacy Migration Suite Results

| Test Suite | Infrastructure Used | Result | Duration | Notes |
|---|---|---|---:|---|
| `tests/test_pay1_postgres_concurrency.py` | Isolated PG `16.14` (`55432`) | **`1 passed`** (`EXIT=0`) | `25.52s` | Verified `SELECT ... FOR UPDATE` row-level concurrency lock behavior under PG 16 |
| `tests/test_email7_real_infra.py` | PG `16.14` (`scanly_email7_fresh` + legacy/downgrade DBs) + Redis `56379/0` | **`7 passed`** (`EXIT=0`) | `69.86s` | Verified 8-process `SKIP LOCKED` claim/lease recovery, 6-process webhook/incident concurrency, and upgrade/downgrade paths |
| `tests/test_pay7_postgres_redis_celery_e2e.py` | PG `16.14` (`scanly_test_pay7`) + Redis `56379` + Celery worker/beat | **`5 passed`** (`EXIT=0`) | `57.49s` | Verified full subscription reminder E2E under PG 16 |
| `tests/test_mr10_deploy_rollback_recovery.py` | Ephemeral PG 16 + Redis 7 Docker containers | **`6 passed, 1 failed`** (`EXIT=1`) | `523.09s` | **Test-drift failure (`L328`)**: `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety` ran `alembic upgrade head` (yielding `031_featured_badges`) then asserted hardcoded legacy `'018_nullable_ai_gen_website'`. Backup/restore mechanics itself executed cleanly. |
| `tests/test_monitoring_mr21_integration.py` | PG `16.14` (`stage5_mr21`) + Redis `56379/1` | **`4 failed`** (`EXIT=1`) | `69.37s` | **Test-fixture drift**: `_reset_schema_and_upgrade_to_016` stops DB schema at `016_monitoring_reliability`, then constructs `Subscription(...)` using current `031` ORM model referencing column `last_webhook_event_at` (`UndefinedColumn`). |

### Diagnosis of the Two Historical Test-Drift Failures (Non-Production Bugs)
Both failures are stale test assertions/fixtures left over from earlier monitoring/rollback phases (`MR-2.1` at rev `016`, `MR-10` at rev `018`), **not** defects in the `001 -> 031` migration chain or PostgreSQL schema. Updating those two historical test fixtures was outside Stage 5's verification-only scope and is logged in the release-readiness conditions and risk register.
