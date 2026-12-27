# Stage 4 Test and Build Report

**Execution Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, Alembic `031_featured_badges`)  
**Environment:** Windows host, Python 3.12.0, Node `next@14.2.35` / `firebase@10.14.1`, Docker `com.docker.service` Stopped (requires elevation), PostgreSQL 16 offline (`5432` closed), Redis 7 offline (`6379` closed). Zero live payments, emails, or external scans executed.

---

## 1. Passed Builds, Tooling & Test Suites (Post-Fix Full Revalidation)

### Frontend (`apps/web` & `tests/frontend_*.test.ts` + Playwright/Axe)
| Check | Command | Exit | Result | Duration |
|---|---|---:|---|---:|
| TypeScript | `npx tsc --noEmit` (`apps/web`) | `0` | Pass (`0` errors) | `13.42s` |
| ESLint | `npm run lint` (`apps/web`) | `0` | Pass (pre-existing warnings only) | `21.89s` |
| Production Build | `npm run build` (`apps/web`, `NEXT_PUBLIC_SITE_URL=https://sitesecura.com`) | `0` | Pass | `127.91s` |
| All 12 TSX Suites | `npx --yes tsx --tsconfig apps/web/tsconfig.json --test tests/frontend_*.test.ts` (`NODE_PATH=RC/apps/web/node_modules`) | `0` | **`80 passed, 0 failed`** (`12/12` files) | `~62s` sum |
| Portability Multi-CWD (`D1`) | `frontend_featured_badges.test.ts` from RC root, `apps/web`, and `C:\Users\soura` | `0` | **`7/7` pass in all 3 CWDs** | `3.21s` / `1.40s` / `1.54s` |
| Live E3/E4 Playwright + Axe | `next start -p 13922` + mock API (`18922`) + 9 viewports + `@axe-core/playwright` | `0` | `401` unauth / `200` reval; `9/9` viewports `overflowX=false`; `reduced-motion=none`; **`0` Axe violations** | `~25s` |

### Backend, Exporter & Unit/Integration Suites
| Batch / Check | Command / Scope | Exit | Result | Duration |
|---|---|---:|---|---:|
| Packaging & Bytecode | `python -m pip check` ; `python -m compileall -q apps/api scanner` | `0` | `No broken requirements found.` / clean | `10.42s` / `1.70s` |
| Alembic Head | `python -m alembic heads` (`apps/api`) | `0` | `031_featured_badges (head)` | `2.00s` |
| Staging Exporter (`BLK-003`) | `scripts/export_staging_release.py --release-id stage4det-001` (x2) | `0` | Deterministic `tar.gz` (`sha256: d8212856...`) | `21.20s` / `21.09s` |
| Docs D3 & D4 Cold (`D5`) | Standalone `test_docs_phase_d3.py` & `test_docs_phase_d4.py` | `0` | D3: **`13 passed`** / D4: **`10 passed`** | `54.95s` / `49.78s` |
| **Suite 1 (`FEATURED_DOCS_CMS_OG`)** | `test_featured_badges_api.py`, `test_rate_limit_timeout.py`, `test_docs_phase_d1`–`d4`, `test_cms_phase1_performance`, `test_cms_media_storage_isolation`, `test_brand_assets_and_favicon`, `test_social_metadata_a1`, `test_og6c_staging_release_gate -k "not volume and not media_backup"` (`11` files) | `0` | **`86 passed, 1 deselected`** (1 Docker volume test run separately below) | `227.59s` |
| **Suite 2 (`PAYMENTS_BILLING`)** | `test_dodo_provider`, `test_dodo_webhook_lifecycle`, `test_pay2`–`pay6`, `test_payment_currency_validation`, `test_payment_provider_routing`, `test_razorpay_billing`, `test_billing_cancellation_and_history`, `test_pdf_and_entitlements` (`12` files) | `0` | **`163 passed, 0 failed`** | `366.12s` |
| **Suite 3A (`EMAIL_SECURITY_MR10`)** | `test_email_service`, `test_email_ledger`, `test_email_async_delivery`, `test_email_webhooks`, `test_email_workflows`, `test_email6_workflows`, `test_email12_branding_and_routing`, `test_email17_prod_readiness`, `test_security_badge_hardening_sb11`, `test_ssrf`, `test_safe_network`, `test_mr10_deploy_rollback_recovery -k "not postgres16 and not redis7 and not full_deploy"` (`12` files) | `0` | **`174 passed, 3 deselected`** (3 Docker tests run separately below) | `309.69s` |
| **Suite 3B (`AUTH_MONITORING_BADGE`)** | `test_auth_audit_transaction`, `test_firebase_auth_phase2`, `test_phase1_auth_billing_rbac`, `test_monitoring_mr1`, `test_monitoring_mr2`, `test_monitoring_mr4`, `test_security_badge_production_reliability` (`7` files) | `0` | **`89 passed, 1 skipped`** (`1` PG-gated test skipped in `MR1`) | `339.80s` |

**Passing Revalidation Totals (No Code Failures Remaining):**
- **Frontend:** `80 passed, 0 failed` across all `12` TSX files + Playwright/Axe `0` violations across `9` viewports + `tsc`/`lint`/`build` `EXIT=0`.
- **Backend Isolated Suites:** `512 passed` (`86 + 163 + 174 + 89`), `0 failed` (`1 skipped` in Suite 3B; `4` Docker tests cleanly isolated & re-tested below).

---

## 2. Environment-Blocked, Skipped & Infrastructure Probes (Section 4.A6)

| Suite / Command | DB / Redis Observed | Exit | Exact Result | Duration | Classification |
|---|---|---:|---|---:|---|
| `python -m pytest tests/test_clock_production_safety.py -q --no-header --tb=line` | Redis `127.0.0.1:6379` offline | `1` | `3 failed, 6 passed` (`ConnectionError: Error 10061 connecting to 127.0.0.1:6379`) | `71.45s` | `ENVIRONMENT BLOCKED` |
| `python -m pytest tests/test_monitoring_mr21_integration.py -rs -q --no-header` | PG & Redis unset/offline | `0` | `4 skipped` | `8.25s` | `ENVIRONMENT BLOCKED` |
| `python -m pytest tests/test_email7_real_infra.py -rs -q --no-header` | `EMAIL7_INFRA_TESTS` unset (Docker stopped) | `0` | `7 skipped` | `7.91s` | `ENVIRONMENT BLOCKED` |
| `python -m pytest tests/test_pay1_postgres_concurrency.py -rs -q --no-header` | PostgreSQL offline | `0` | `1 skipped` | `17.50s` | `ENVIRONMENT BLOCKED` |
| `python -m pytest tests/test_pay7_postgres_redis_celery_e2e.py -rs -q --no-header` | PG (`55432`) & Redis (`56379`) offline | `0` | `5 skipped` | `29.22s` | `ENVIRONMENT BLOCKED` |
| `python -m pytest tests/test_mr10_deploy_rollback_recovery.py -k "postgres16 or redis7 or full_deploy" -q` | Docker daemon offline (`dockerDesktopLinuxEngine` absent) | `1` | `3 failed, 4 deselected` (`docker run` / `network create` / `deploy.sh` failed) | `32.34s` | `ENVIRONMENT BLOCKED` |
| `python -m pytest tests/test_og6c_staging_release_gate.py -k "media_backup" -q` | Docker daemon offline | `1` | `1 failed, 7 deselected` (`docker volume create` failed) | `7.94s` | `ENVIRONMENT BLOCKED` |
| Live PostgreSQL 16 full `001 -> 031` migration + `docker-compose.prod.yml` build | PG offline / Docker stopped | — | **NOT RUN** | — | `ENVIRONMENT BLOCKED` |

---

## 3. Dependency Audit Comparison (`npm audit --omit=dev`)

| Metric | Stage 3 Baseline | Stage 4 Revalidation | Delta |
|---|---:|---:|---|
| Critical | `2` | `2` | `0` (`next@14.2.35` -> `16.5.3` major; `websocket-driver@0.7.5` transitive unused RTDB path) |
| High | `7` | `7` | `0` (`firebase@10.14.1` -> `13.5.1` major, `postcss`, `source-map-js`, `undici`) |
| Moderate | `7` | `7` | `0` |
| Total Advisories | `16` | `16` | `0` (per Stage 4 major-upgrade freeze, documented as `DEPENDENCY RISK`) |
