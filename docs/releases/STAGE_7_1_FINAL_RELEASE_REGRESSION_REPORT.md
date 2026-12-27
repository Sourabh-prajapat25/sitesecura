# Final Release Regression Report (Stage 7.1 Closure)

**Release Candidate Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, Alembic `031_featured_badges (head)`)  
**Protected Source Workspace:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, `SRC_DIRTY_COUNT=1174` — untouched)

---

## 1. Frontend Build, Accessibility & Responsive Verification (Post-Final-Edit)

Expanding automated Playwright + `@axe-core/playwright` (`color-contrast`) verification beyond `/`, `/pricing`, `/features`, and `/tools` surfaced **7 violation nodes on `/login`** and **8 violation nodes on `/register`** (`text-slate-400` `#94a3b8` on white and `bg-sky-600` / `text-sky-600` `#0284c7`). All 15 nodes were remediated in `apps/web/src/components/auth/AuthPageFooter.tsx`, `apps/web/src/app/login/page.tsx`, and `apps/web/src/app/register/page.tsx` and rebuilt cleanly:

| Check | Scope / Command | Outcome | Notes |
|---|---|---|---|
| **Dependency Install** | `npm ci` (`apps/web`) | **PASS (`EXIT 0`)** | `561 packages` |
| **TypeScript** | `npx tsc --noEmit` (`apps/web`) | **PASS (`EXIT 0`)** | `0` type errors |
| **ESLint** | `npm run lint` (`apps/web`) | **PASS (`EXIT 0`)** | Pre-existing hook/`<img>` warnings only; `0` errors |
| **Production Build** | `npm run build` (`NEXT_PUBLIC_SITE_URL=https://sitesecura.com`) | **PASS (`EXIT 0`)** | All routes & sitemaps compiled |
| **Frontend TSX Suites** | All 12 `tests/frontend_*.test.ts` (with `NEXT_PUBLIC_SITE_URL` unset) | **80 passed, 0 failed, 0 skipped (`TSX_EXIT=0`)** | Initial run with leftover `NEXT_PUBLIC_SITE_URL=https://sitesecura.com` failed `frontend_seo_phase1.test.ts:270` (`localhost:3000` expectation); clean env run passed `80/80` |
| **Playwright Axe Contrast + H1** | `/`, `/pricing`, `/features`, `/tools`, `/login`, `/register` | **6/6 routes `h1=1`, `contrastViolations=0`, `violationNodes=0`** | Remediated `/login` (`7 -> 0`) and `/register` (`8 -> 0`) |
| **Responsive Viewport Matrix** | `9` widths (`320`..`1440`) × `6` routes = **`54` viewport checks** | **0 horizontal overflows (`overflows=[]`)** | `scrollWidth <= clientWidth` across all 54 checks |
| **Keyboard Focus & Reduced Motion** | `Tab` focus indicator + `(prefers-reduced-motion: reduce)` | **PASS** | Visible focus ring `rgb(8, 102, 233) 0px 0px 0px 2px`; `reducedMotionMatches=true`; `0` uncaught `pageerror`s *(homepage had 1 expected `ERR_CONNECTION_REFUSED` console error with API stopped)* |

---

## 2. Backend, Infrastructure, Database & Packaging Verification

| Area | Check / Suites | Exact Result |
|---|---|---|
| **Python Packaging & Bytecode** | `python -m pip check` ; `python -m compileall -q apps/api scanner` | **PASS (`0` broken requirements; `COMPILEALL_EXIT=0`)** |
| **Alembic Head & Full Migration** | `alembic heads` + fresh PG16 `001 -> 031_featured_badges` | **PASS (`031_featured_badges (head)`)** |
| **Wave 1 (Fast Sec, Config, Stage 7.1)** | `11` files (`177` tests) | **177 passed, 0 failed, 0 skipped (`EXIT 0`)** |
| **Wave 4B Batches A, B, C** | Security/Auth/RBAC (`165`) + Email (`48`) + Payments/Billing/Badges (`207`) | **420 passed, 0 failed, 0 skipped** (`165 + 48 + 207`) |
| **Wave 4B Batch D (`docs/cms/brand/social`)** | Combined `8` files (`55 passed, 1 failed`) + isolated `test_cms_phase1_performance.py` (`6 passed`) | **6 passed, 0 failed** isolated (`CMS_PERF_EXIT=0`); combined shared-session leak explained |
| **Wave 4B Batch E (`monitoring mr1/2/4/7`)** | With live `TEST_POSTGRES_URL` | **25 passed, 0 failed, 1 skipped** (`test_monitoring_mr7.py:790` skipped cleanly: `tools/redis/redis-server.exe` absent) |
| **PG16 9-Scenario Stress Matrix** | `s71_pg_concurrency_matrix.py` (`sitesecura-stage71-pg`) | **9/9 scenarios PASS (`MATRIX_EXIT=0`; `pg_stat_database.deadlocks`: `0 -> 0`)** |
| **PG16 / Redis 7 / Celery Infra Suites** | `test_email7_real_infra` (`7/7`), `test_monitoring_mr21_integration` (`4/4`), `test_pay7_postgres_redis_celery_e2e` (`5/5` w/ `pay7-redis`), `test_pay1_postgres_concurrency` (`1/1`), `test_phase1q_postgresql_concurrency` (`7/7`), `test_check1_postgres_concurrency` (`10/10` CLI), `test_mr10_deploy_rollback_recovery` (`7/7`) | **31 pytest passed + 10/10 CLI iterations passed (`0` failures)** |
| **Firebase Local Credential Suite** | `tests/test_phase1k_firebase_auth.py` | **9 passed, 4 failed (`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`)** |
| **Docker Images & Nginx Smoke** | Rebuilt `:stage7-rc` (`api`, `worker`, `web`), preserved `:stage6-rc`, `docker compose config --quiet`, `nginx -t`, `curl.exe -sk -D -` | **PASS Locally** (single unified `X-Frame-Options: DENY`, `0` `X-Powered-By`, `301`/`200`/`403` verified; **`PRODUCTION TLS TERMINATION NOT VERIFIED`**) |

All temporary verification containers (`sitesecura-stage71-pg`, `sitesecura-stage71-redis`, `pay7-redis`, `sitesecura-stage71-nginx`, `sitesecura-stage71-api`, `sitesecura-stage71-web`, SSL volume, and network) were torn down cleanly after verification (`scanly-postgres` & `scanly-redis` remain healthy).
