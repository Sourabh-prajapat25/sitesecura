# Stage 3 Test and Build Report

**Release Candidate Worktree:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, base `b68fa8a`, Alembic `031_featured_badges`)  
**Execution Scope:** Local isolated RC worktree only (source repo `D:\Sitesecura\scanly` unmodified). Live Docker/PostgreSQL 16/Redis 7 services were offline during verification.

---

## 1. Environment & Tooling Baseline

| Dependency / Service | Observed State | Impact |
|---|---|---|
| Python environment (`pip check`) | `EXIT=0` (`No broken requirements found.`) | Ready |
| Python bytecode compile (`compileall -q apps/api scanner`) | `EXIT=0` | Ready |
| `com.docker.service` / `dockerDesktopLinuxEngine` | **Stopped / Unreachable** | Docker image build, backup volume tests, PG/Redis container tests **BLOCKED BY ENVIRONMENT** |
| PostgreSQL 16 (`127.0.0.1:5432`) | **Offline** (`TcpTestSucceeded: False`) | Live PG migration (`001 -> 031`) & concurrency suites **BLOCKED BY ENVIRONMENT** |
| Redis 7 (`127.0.0.1:6379`) | **Offline** (`TcpTestSucceeded: False`) | Live Celery/Redis suites & `test_clock_production_safety` **BLOCKED BY ENVIRONMENT** |

---

## 2. Frontend Verification (`D:\Sitesecura\scanly-rc-2026-12\apps\web`)

| Check | Result | Timing / Details |
|---|---:|---|
| `npx tsc --noEmit` | **PASS** (`EXIT=0`) | `64.25s`, 0 TypeScript errors |
| `npm run lint` | **PASS** (`EXIT=0`) | `22.02s`, pre-existing warnings only (`admin/audit-logs/page.tsx`, `admin/blog/page.tsx`) |
| `npm run build` | **PASS** (`EXIT=0`) | `167.37s`; SSR/static routes built cleanly (`[featured-badges] Falling back to empty list (Error).` when API offline) |
| `tests/frontend_admin_dashboard_metrics.test.ts` | **PASS** (`6/6`) | `6.20s` |
| `tests/frontend_ai_advisor_a6.test.ts` | **PASS** (`11/11`) | `9.96s` |
| `tests/frontend_notification_preferences.test.ts` | **PASS** (`4/4`) | `4.37s` |
| `tests/frontend_phase1_auth_rbac.test.ts` | **PASS** (`4/4`) | `4.31s` |
| `tests/frontend_phase2_monitoring.test.ts` | **PASS** (`6/6`) | `4.77s` |
| `tests/frontend_phase3_dashboard_ux.test.ts` | **PASS** (`5/5`) | `4.60s` |
| `tests/frontend_phase4_responsive_and_tour.test.ts` | **PASS** (`7/7`) | `4.89s` |
| `tests/frontend_seo_phase1.test.ts` | **PASS** (`11/11`) | `6.45s` |
| `tests/frontend_seo_phase2.test.ts` | **PASS** (`8/8`) | `4.58s` |
| `tests/frontend_seo_phase3.test.ts` | **PASS** (`6/6`) | `6.18s` |
| `tests/frontend_seo_phase4.test.ts` | **PASS** (`5/5`) | `5.21s` |
| `tests/frontend_featured_badges.test.ts` | **FAIL** (`6 pass / 1 fail`) | `5.65s`; subtest 4 (`3+ active badges ... duplicate track`) failed with `TypeError: Cannot read properties of null (reading 'useRef')` because line 5 hardcodes `createRequire("D:/Sitesecura/scanly/apps/web/package.json")`, mixing source `react-dom` with RC `react` (`BLK-005`) |

**Frontend `tsx` Totals:** `11/12` files fully green (`73/73`); `1/12` file partial (`6/7`, worktree path hardcode). Overall `79 pass / 1 fail`.

---

## 3. Backend, Infrastructure & Security Verification (`D:\Sitesecura\scanly-rc-2026-12`)

| Batch / Check | Result | Exact Counts / Notes |
|---|---|---|
| FastAPI App + OpenAPI Routes (`apps.api.main:app`) | **PASS** | `230` OpenAPI routes registered; all `9` `/api/v1/.../featured-badges` routes present |
| Alembic `heads` & `030 -> 031` offline SQL | **PASS** | Head = `031_featured_badges`; `030:031 --sql` (`8,764` bytes) creates `featured_badges` (Note: `base -> head --sql` stops at `005` `sa.inspect(bind)`) |
| SQLite ORM Schema (`Base.metadata.create_all`) | **PASS** | `49` tables created; `featured_badges` verified with `24` columns |
| `DODO_PROBE` (`Settings.validate_payment_configuration`) | **PASS** | `ENABLE_DODO=False` accepted in production; `ENABLE_DODO=True` without prod creds/live mode raises `ValueError` |
| `tests/test_featured_badges_api.py` | **PASS** (`EXIT=0`) | `20 passed, 1 warning` (`31.64s`) |
| **Batch A (`task-17115`):** `test_cms_phase1_performance.py`, `test_cms_media_storage_isolation.py`, `test_docs_phase_d1.py`, `test_docs_phase_d2.py`, `test_brand_assets_and_favicon.py`, `test_social_metadata_a1.py`, `test_dodo_provider.py`, `test_payment_currency_validation.py`, `test_payment_provider_routing.py`, `test_razorpay_billing.py`, `test_billing_cancellation_and_history.py` | **PASS** (`EXIT=0`) | `97 passed, 1 warning` (`114.60s`) |
| **Batch B (`task-17142`, clean env):** `test_email17_prod_readiness.py`, `test_dodo_webhook_lifecycle.py`, `test_pay2`–`test_pay6`, `test_pdf_and_entitlements.py` | **PARTIAL** (`EXIT=1`) | **`102 passed, 2 failed`** (`334.66s`). `email17`, `dodo_webhook_lifecycle`, `pay2`–`pay5`, `pdf_and_entitlements` all passed; `test_pay6_admin_subscriptions_and_schema.py` failed on: (1) `assert heads == ["030_blog_performance_indexes"]` vs current `['031_featured_badges']`, and (2) `test_overview_currency_isolation_and_directory_filters` (`can_cancel_immediate` returned `False`) |
| **Batch C (`task-17155`, clean env):** `test_monitoring_mr1_state_integrity.py`, `test_monitoring_mr2_scheduler_reliability.py`, `test_monitoring_mr4_recurring_cycles.py`, `test_phase1_auth_billing_rbac.py`, `test_firebase_auth_phase2.py`, `test_security_badge_production_reliability.py` | **PASS** (`EXIT=0`) | **`82 passed, 1 skipped`** (`374.99s`) |
| **Batch D (`task-17118`, with `ENVIRONMENT=test` / SQLite env):** `test_email_service.py`, `test_email_ledger.py`, `test_email_async_delivery.py`, `test_email_webhooks.py`, `test_email_workflows.py`, `test_email6_workflows.py`, `test_email12_branding_and_routing.py`, `test_email17_prod_readiness.py`, `test_security_badge_hardening_sb11.py`, `test_clock_production_safety.py`, `test_ssrf.py`, `test_safe_network.py`, `test_mr10_deploy_rollback_recovery.py` | **PARTIAL** (`EXIT=1`) | **`178 passed, 8 failed`** (`405.14s`). Breakdown of the 8 failures: `3` Redis-offline (`127.0.0.1:6379`) in `test_clock_production_safety.py`; `3` Docker-offline (`dockerDesktopLinuxEngine`) in `test_mr10_deploy_rollback_recovery.py`; `1` env-override artifact in `test_email17_prod_readiness.py` (subsequently **passed** in Batch B without env override); `1` empty log capture in `test_mr10_deploy_rollback_recovery.py::test_monitoring_worker_and_scan_logs_omit_raw_customer_domain_and_urls` (`assert str(site.id) in ''`) |
| **Batch E (`task-17168`):** `tests/test_og6c_staging_release_gate.py` | **PARTIAL** (`EXIT=1`) | **`6 passed, 2 failed`** (`22.90s`): `1` Docker-offline (`docker volume create`), `1` missing `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` (`BLK-003`) |
| `scripts/export_staging_release.py --output-dir <tmp>` | **FAIL** (`EXIT=1`) | `FileNotFoundError: Required allowlisted file missing in repository: docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` (`BLK-003`) |
| Tracked `storage/` Media `tar.gz` Backup/Restore (`315` files) | **PASS** | `315/315` verified byte-identical after restore (`28,269` bytes compressed) |
| Live PostgreSQL 16 / Redis 7 / Celery / Docker Container Suites | **BLOCKED BY ENVIRONMENT** | Requires starting Docker Engine, PostgreSQL 16, and Redis 7 |

*Note on composite timeout:* Running all 9 files in `CMS_DOCS_OG_GATE` together timed out at `240s` (`task-17087`), while 6 of its component suites passed inside Batch A (`task-17115`) and `test_og6c_staging_release_gate.py` ran in `22.90s` (`task-17168`); `test_docs_phase_d3.py` and `test_docs_phase_d4.py` exceeded per-file `25s` cold-start timeouts and remain individually unverified in RC.
