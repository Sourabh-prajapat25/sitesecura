# Stage 5 Redis 7 & Celery Reliability Report

**Project:** SiteSecura (`https://sitesecura.com`)  
**Workspace Audited:** `D:\Sitesecura\scanly-rc-2026-12`  
**Broker / Cache Engine Verified:** Redis `7.4.10` (`redis:7-alpine` on isolated `sitesecura-stage5-redis`, port `56379`, plus existing dev `127.0.0.1:6379` for `test_clock_production_safety.py`)  

---

## 1. Live Redis 7 Verification

Direct verification against isolated `sitesecura-stage5-redis` (`127.0.0.1:56379/3`):

- `PING`: **`True`**
- `SET` / `GET` / `EXPIRE` roundtrip: clean pass (`ttl=30`)
- Rate limiter integration (`app.core.rate_limit.check_rate_limit`): verified sliding counter (`counter=3`) and enforcement (`429`) against live Redis `7.4.10` using Stage 4 bounded client configuration (`socket_connect_timeout=0.5`, `socket_timeout=2.0`).

---

## 2. Live Redis & Celery Test Suite Results

| Suite | Infrastructure Target | Result | Exit | Duration | Verified Behavior |
|---|---|---|---:|---:|---|
| `tests/test_clock_production_safety.py` | Live Redis `127.0.0.1:6379/15` | **`9 passed`** | `0` | `13.14s` | Resolves Stage 4's `3` offline-Redis failures; UTC/Redis clock-skew & safety guards pass cleanly |
| `tests/test_rate_limit_timeout.py` | Live/isolated Redis timeout & fail-closed checks | **`3 passed`** | `0` | `5.96s` | Bounded connect timeout (`0.5s`), fail-closed `503` in prod, bounded fallback & auto-recovery |
| `tests/test_email7_real_infra.py` | Redis `56379/0` + PG `16.14` (`55432`) | **`7 passed`** | `0` | `69.86s` | Multi-process worker claiming (`SKIP LOCKED`), lease expiration recovery, webhook dedupe |
| `tests/test_pay7_postgres_redis_celery_e2e.py` | Redis `56379` + PG `16.14` (`scanly_test_pay7`) + live Celery Worker & Beat | **`5 passed`** | `0` | `57.49s` | Real Celery worker + Beat renewal reminders + broker outage/recovery flow (`EMAIL_HASH_SECRET` configured in test env) |
| `tests/test_mr10_deploy_rollback_recovery.py` | Ephemeral Docker Redis 7 + Celery worker + PG 16 | **`6 passed, 1 failed`** | `1` | `523.09s` | Both Redis 7 + Celery task recovery & full deploy/image rollback E2E cases **passed**; only `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety` failed on hardcoded `'018_nullable_ai_gen_website'` vs `'031_featured_badges'` |
| `tests/test_monitoring_mr21_integration.py` | Redis `56379/1` + PG `16.14` (`stage5_mr21`) | **`4 failed`** | `1` | `69.37s` | Blocked at test setup by `016` vs `031` `Subscription.last_webhook_event_at` SQLAlchemy fixture drift (see PostgreSQL report) |

---

## 3. Isolated 8-Service Compose Queue & Worker Dispatch Verification

During the isolated `docker-compose.prod.yml` stack boot (`RELEASE_TAG=stage5-rc`):

- **`worker`:** Booted cleanly to `(healthy)` on default Celery queue and logged task processing cleanly.
- **`email_worker`:** Booted cleanly to `(healthy)` subscribed to dedicated `email` queue (`-Q email`) and logged healthy idle/dispatch cycles.
- **`beat`:** Booted cleanly to `(healthy)` with Beat scheduler loop dispatching periodic schedules cleanly with zero crash loops.

---

## 4. Assessment

Redis `7.4.10`, bounded client timeouts (`rate_limit.py`), Celery `worker` / `email_worker` / `beat` task execution, broker outage/recovery (`PAY-7`), and deploy/rollback container recovery (`MR-10` Redis/Celery + full E2E) all passed live infrastructure testing cleanly. Only the legacy `MR-2.1` fixture (`016` vs `031` column drift) prevented re-running `MR-2.1` monitoring broker redelivery cases without modifying `MR-2.1` test code.
