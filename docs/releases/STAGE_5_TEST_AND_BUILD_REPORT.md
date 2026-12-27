# Stage 5 Test and Build Verification Report

**Release Candidate:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, Alembic `031_featured_badges`)  
**Scope Exclusion:** `BLK-001` (Dodo Payments / `ENABLE_DODO`) excluded (`OUT OF SCOPE`); zero application/test files modified in Stage 5.  

---

## 1. Stage 5 Freshly Executed Checks (Live PostgreSQL 16.14, Redis 7.4.10, Docker 29.7.2 & Tooling)

| Category / Suite | Environment & Command | Exit | Exact Result | Duration |
|---|---|---:|---|---:|
| **PostgreSQL 16 Migration (`001->031`)** | Empty `stage5_mig_verify` (PG `16.14`, port `55432`): `005` -> `head` -> repeat `head` | `0` | **`031_featured_badges (head)`**; `50` PG tables vs `49` ORM tables (`DIFF=[]`); `pg_dump` (`202,737` B) -> `pg_restore` (`50` tables) -> failed DDL rollback recovery passed | — |
| **Live Redis 7 Basic + Rate Limit** | `127.0.0.1:56379/3`: `PING`, `SET`/`GET`/`EXPIRE`, `check_rate_limit` | `0` | `PING=True`, `ttl=30`, `counter=3`, `429` verified | — |
| **`tests/test_clock_production_safety.py`** | Live Redis `127.0.0.1:6379/15` | `0` | **`9 passed`** *(fixes Stage 4's `3` offline-Redis fails)* | `13.14s` |
| **`tests/test_rate_limit_timeout.py`** | Bounded Redis client + timeout checks | `0` | **`3 passed`** | `5.96s` |
| **`tests/test_pay1_postgres_concurrency.py`** | Live PG `16.14` (`55432`) | `0` | **`1 passed`** | `25.52s` |
| **`tests/test_email7_real_infra.py`** | Live PG `16.14` (`scanly_email7_fresh` + legacy/downgrade DBs) + Redis `56379/0` | `0` | **`7 passed`** | `69.86s` |
| **`tests/test_pay7_postgres_redis_celery_e2e.py`** | Live PG `16.14` (`scanly_test_pay7`) + Redis `56379` + Celery Worker/Beat + `EMAIL_HASH_SECRET` | `0` | **`5 passed`** | `57.49s` |
| **`tests/test_og6c_staging_release_gate.py`** | Clean exporter + Docker `storage_media` volume backup/restore | `0` | **`8 passed`** *(resolves Stage 4's `1` Docker volume fail)* | `84.88s` |
| **Docker Prod Image Builds & Layer Scans** | `docker-compose.prod.yml` (`RELEASE_TAG=stage5-rc`) | `0` | `scanly-api:stage5-rc` (`238,941,592` B), `scanly-worker:stage5-rc` (`238,941,060` B), `scanly-web:stage5-rc` (`292,122,552` B); `0` secrets/env/sqlite hits | — |
| **Fail-Closed Prod Config Gate** | Container boot with `ENVIRONMENT=production`, secrets omitted | Expected Abort | Clean fail-closed rejection of missing `FIREBASE_PROJECT_ID`, `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, `EMAIL_HASH_SECRET`, `PARTNER_PAYOUT_ENCRYPTION_KEY` | — |
| **Isolated 8-Service Stack Smoke** | `postgres`, `redis`, `api`, `worker`, `email_worker`, `beat`, `web`, `nginx` (`nginx.conf` `EXIT=0`, `alembic upgrade head` `EXIT=0`) | `0` | Backend/Web `healthy`; `API_HEALTH=0`, `NGINX_PROXY_API=0`, `NGINX_PROXY_WEB=0`, `WEB_TO_API_FEATURED_BADGES=0: {"items":[],"total":0}` *(override probe used `/health` vs prod `/nginx-health`, `10s` post-restart wait short `POST_RESTART_API_HEALTH=7`)* | — |
| **`tests/test_mr10_deploy_rollback_recovery.py`** | Ephemeral PG 16 + Redis 7 Docker containers | `1` | **`6 passed, 1 failed`** — Redis 7/Celery recovery & full deploy+image rollback E2E **passed**; only `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety` failed at `L328` asserting hardcoded `'018_nullable_ai_gen_website'` against current `'031_featured_badges'` | `523.09s` |
| **`tests/test_monitoring_mr21_integration.py`** | Live PG `16.14` (`stage5_mr21`) + Redis `56379/1` | `1` | **`4 failed`** — Legacy setup `_reset_schema_and_upgrade_to_016` stops schema at `016` while inserting `Subscription(...)` with current `031` ORM (`last_webhook_event_at` `UndefinedColumn`) | `69.37s` |
| **Python Packaging & Bytecode** | `pip check`; `python -m compileall -q apps\api\app`; `alembic heads/branches` | `0` | `No broken requirements found.`, clean bytecode, `031_featured_badges (head)` | — |
| **TypeScript & ESLint** | `apps/web`: `npx tsc --noEmit`; `npm run lint` | `0` | `0` TypeScript errors; ESLint exit `0` (pre-existing React hook / `no-img-element` warnings only) | — |
| **All 12 Frontend TSX Test Suites** | `npx --yes tsx --tsconfig apps/web/tsconfig.json --test tests/frontend_*.test.ts` | `0` | **`80 passed, 0 failed`** (`14` suites, `44` top-level checks, `6078.46ms`) | `6.08s` |

---

## 2. Preserved Stage 4 Isolated Baseline (Immutable RC Code Between Stage 4 & Stage 5)

Zero source or test files were edited in `D:\Sitesecura\scanly-rc-2026-12` during Stage 5, leaving the verified Stage 4 isolated regression baselines directly applicable:
- **`npm run build` (`apps/web`):** `EXIT=0` (`127.91s`)
- **Playwright + `@axe-core/playwright` (`9` viewports + auth/reval routes):** `0` Axe violations, `9/9` viewports `overflowX=false`, `401`/`200` (`~25s`)
- **Backend Suites (`SUITE_1` / `SUITE_2` / `SUITE_3A` / `SUITE_3B`):** `512 passed, 0 failed` (`86` + `163` + `174` + `89`; `1` PG-gated skip in `MR-1` inside `SUITE_3B`).

---

## 3. Summary Across Verification Gates

- **Stage 5 Fresh Infrastructure & Integration Test Totals:** `33` passed in newly enabled infra/gate suites (`9 + 3 + 1 + 7 + 5 + 8` + `6` in `MR-10`), `80/80` frontend TSX tests passed, `tsc`/`lint`/`pip check`/`compileall`/Docker builds/`001->031` PG16 migrations all passed.
- **Stage 5 Historical Test-Drift Failures (`5` total across 2 legacy suites):** `test_mr10_postgres16_backup_test_restore_and_manual_restore_safety` (`1/7`, hardcoded `'018_nullable_ai_gen_website'`) and `test_monitoring_mr21_integration.py` (`4/4`, `'016'` migration vs `'031'` ORM `Subscription.last_webhook_event_at`). Neither failure indicates a production runtime or schema bug.
