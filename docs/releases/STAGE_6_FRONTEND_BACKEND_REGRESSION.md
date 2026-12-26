# Stage 6 Frontend & Backend Regression Report

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, Alembic `031_featured_badges`)  
**Scope Exclusion:** `BLK-001` Dodo Payments excluded (`OUT OF SCOPE`); homepage v1.5 light-canvas design preserved unchanged.  

---

## 1. Frontend Build, Static Checks, TSX Unit Tests & Playwright/Axe Results

| Check | Command | Exit | Observed Result |
|---|---|---:|---|
| TypeScript | `apps/web`: `npx tsc --noEmit` | `0` | **`0` errors** |
| ESLint | `apps/web`: `npm run lint` | `0` | **Exit `0`** (pre-existing `react-hooks/exhaustive-deps` & `@next/next/no-img-element` warnings only) |
| Production Build | `apps/web`: `NEXT_PUBLIC_SITE_URL=https://sitesecura.com npm run build` | `0` | **Exit `0`** (plus clean Docker `next build` inside `scanly-web:stage6-rc`) |
| **All 12 Frontend TSX Test Files** | `npx --yes tsx --tsconfig apps/web/tsconfig.json --test tests/frontend_*.test.ts` | `0` | **`80 passed, 0 failed, 0 skipped`** (`14` suites, `44` top-level tests) |
| **Playwright 9-Viewport Responsive (`next start -p 13926`)** | `[320x640, 375x812, 390x844, 640x900, 768x1024, 1024x768, 1280x800, 1440x900, 1920x1080]` on `/` | `0` | **`9/9` viewports `overflowX=false`** (`overflowFailures=0`) |
| **`@axe-core/playwright` (`1440x900`)** | `/`, `/pricing`, `/features`, `/tools` | `0` | `/` (`0` violations), `/pricing` (`0` violations), `/features` (`1` rule `color-contrast`, `impact=serious`, `10` nodes), `/tools` (`1` rule `color-contrast`, `impact=serious`, `11` nodes) *(unmasked honest report; no unrelated visual edits made)* |

---

## 2. Backend Regression & Security Validation (All Post-Final-Edit Runs)

| Group | Modules Executed | Exit | Exact Counts | Duration |
|---|---|---:|---|---:|
| **`SUITE_1` (`FEATURED_DOCS_CMS_OG`)** | `test_featured_badges_api`, `test_rate_limit_timeout`, `test_docs_phase_d1`–`d4`, `test_cms_phase1_performance`, `test_cms_media_storage_isolation`, `test_brand_assets_and_favicon`, `test_social_metadata_a1`, `test_og6c_staging_release_gate -k "not volume and not media_backup"` (`11` files) | `0` | **`86 passed`** (`1` Docker volume test executed live in Combined Infra Group) | `65.27s` |
| **`SUITE_2` (`PAYMENTS_BILLING`)** | `test_dodo_provider`, `test_dodo_webhook_lifecycle`, `test_pay2`–`pay6`, `test_payment_currency_validation`, `test_payment_provider_routing`, `test_razorpay_billing`, `test_billing_cancellation_and_history`, `test_pdf_and_entitlements` (`12` files) | `0` | **`163 passed`** | `107.80s` |
| **`SUITE_3A` (`EMAIL_SECURITY_INFRA`)** | `test_email_service`, `test_email_ledger`, `test_email_async_delivery`, `test_email_webhooks`, `test_email_workflows`, `test_email6_workflows`, `test_email12_branding_and_routing`, `test_email17_prod_readiness`, `test_security_badge_hardening_sb11`, `test_ssrf`, `test_safe_network`, `test_release_readiness_a10`, `test_phase5_production_infrastructure` (`13` files) | `0` | **`204 passed`** *(earlier run with `ENVIRONMENT=test` set externally failed 1 CLI env check; clean-env rerun `204/204`)* | `52.89s` |
| **`SUITE_3B` (`AUTH_MONITORING_BADGE`)** | `test_auth_audit_transaction`, `test_firebase_auth_phase2`, `test_phase1_auth_billing_rbac`, `test_monitoring_mr1`, `test_monitoring_mr2` (live PG `stage6_mr2_db`), `test_monitoring_mr4`, `test_security_badge_production_reliability` (`7` files) | `0` | **`90 passed, 0 skipped`** | `71.68s` |
| **Combined Live PG16/Redis7 Group** | `MR-2.1`, `PAY-1`, `EMAIL-7`, `Clock`, `Rate Limit`, `OG6C` (`6` files, incl Docker volume backup/restore) | `0` | **`32 passed, 0 skipped`** | `197.47s` |
| **`PAY-7` Live Celery E2E** | `test_pay7_postgres_redis_celery_e2e.py` | `0` | **`5 passed`** | `55.51s` |
| **`MR-10` Deploy/Rollback/PG16/Redis7** | `test_mr10_deploy_rollback_recovery.py` | `0` | **`7 passed`** | `584.72s` |

### Python Packaging & Bytecode Sanity
- `pip check`: `No broken requirements found.`
- `python -m compileall -q apps\api\app`: Exit `0`
- `alembic heads` / `branches`: `031_featured_badges (head)` / `0` branches.
