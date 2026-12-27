# Stage 6 PostgreSQL 16, Redis 7 & Celery Verification Report

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`Alembic head: 031_featured_badges`)  
**Isolated Engines Verified:** PostgreSQL `16.14` (`postgres:16-alpine` on `127.0.0.1:55432`), Redis `7.4.10` (`redis:7-alpine` on `127.0.0.1:56379` & ephemeral `56380` for `PAY7`)  

---

## 1. PostgreSQL 16 Verification Results

| Check | Command / Action | Observed Evidence | Result |
|---|---|---|---|
| Fresh DB creation & `base -> head` | `stage6_pg_verify` -> `alembic upgrade head` | `001_initial_schema -> 031_featured_badges`, `UP_EXIT=0` | **Pass** |
| Downgrade & re-upgrade safety | `alembic downgrade 030_blog_performance_indexes` -> `alembic upgrade head` | `DOWN_EXIT=0`, `REUP_EXIT=0` | **Pass** |
| Single head & zero branch splits | `alembic heads` / `alembic branches` | `031_featured_badges (head)` / empty branches | **Pass** |
| ORM vs PostgreSQL table/column parity | Live `sa.inspect` vs `Base.metadata` | `50` PG tables vs `49` ORM tables (`MISSING_IN_PG=[]`, `EXTRA_IN_PG=['alembic_version']`, `COL_DIFFS=[]`) | **Pass** |
| Constraints, FKs, indexes & JSONB | `featured_badges` inspection & column scan | `featured_badges`: `24` columns, `featured_badges_pkey`, `2` FKs, `5` indexes; `17` JSON/JSONB columns verified | **Pass** |
| Transaction rollback | Aborted `CREATE TABLE _s6_probe` + invalid SQL | `ROLLBACK_OK=True` (`_s6_probe` absent) | **Pass** |
| `pg_dump -Fc` & `pg_restore` | `stage6_pg_verify` -> `/tmp/s6.dump` -> `stage6_pg_restore` | Archive `202,730` bytes; restored `50` tables, `alembic_version = 031_featured_badges` | **Pass** |

---

## 2. Redis 7 Verification Results

- **Direct Connectivity (`127.0.0.1:56379/3`):** `REDIS_PING=True`, `SET`/`GET`/`EXPIRE` -> `REDIS_GET_TTL= ok 30`.
- **Rate Limiter Enforcement:** `await check_rate_limit('s6-ip-probe', 2, 60)` allowed first `2` calls (`True, True`) and raised HTTP `429 RATE_LIMITED` on the `3rd` call (`BLOCKED_429=True`).
- **Timeouts & Offline Handling (`app/core/rate_limit.py`):** Preserved Stage 4 `socket_connect_timeout=0.5, socket_timeout=2.0`; verified offline bounded fallback (`tests/test_rate_limit_timeout.py`, `3 passed`) with zero hangs.

---

## 3. Celery & Live Infrastructure Test Suites (Post-Fix Runs)

All post-fix runs below executed against live PostgreSQL `16.14` and live Redis `7.4.10`:

| Suite | Scope Verified | Exit | Exact Counts | Duration |
|---|---|---:|---|---:|
| **`tests/test_monitoring_mr21_integration.py`** (standalone post-fix) | `016->017` historical repair, `SKIP LOCKED`, Celery worker + Beat scan E2E, `get_admin_system_health`, broker outage & subscription lapse/renewal | `0` | **`4 passed, 0 failed, 0 skipped`** | `89.21s` |
| **Combined Live PG16 + Redis 7 Group:** `MR-2.1` (`4`), `PAY-1` (`1`), `EMAIL-7` (`7`), `Clock` (`9`), `Rate Limit` (`3`), `OG6C` (`8`, incl Docker `storage_media` volume backup/restore) | Multi-process `SKIP LOCKED`, 6-process monitoring incident concurrency (`monitoring_incident_service.py` `FOR UPDATE` fix), checkout/webhook races, clock drift, timeouts, clean export | `0` | **`32 passed, 0 failed, 0 skipped`** | `197.47s` |
| **`tests/test_pay7_postgres_redis_celery_e2e.py`** | Live PG16 constraints, Redis 7 rate-limit & broker stop/start recovery, real Celery worker renewal reminders | `0` | **`5 passed, 0 failed, 0 skipped`** | `55.51s` |
| **`tests/test_mr10_deploy_rollback_recovery.py`** | Log privacy, PG16 backup/restore (`031_featured_badges`), Redis/Celery worker queue preservation, full deploy + image rollback E2E & failure gates | `0` | **`7 passed, 0 failed, 0 skipped`** | `584.72s` |

- **Total Across Required Section 3 Suites (Latest Runs):** **`44 passed, 0 failed, 0 skipped`** (`32` combined + `5` PAY7 + `7` MR10).
- **Cleanup:** Disposable `sitesecura-stage6-pg`, `sitesecura-stage6-redis`, and `pay7-redis` containers were removed cleanly; pre-existing `scanly-postgres` and `scanly-redis` remain `(healthy)` and untouched.
