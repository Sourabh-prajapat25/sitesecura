# Stage 3 Release Blockers & Decisions

**Current Verdict:** **BLOCKED BY ENVIRONMENT** (and `BLK-001` Owner Decision Required)  
**Verified Worktree:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, `b68fa8a`, Alembic `031_featured_badges`)

---

## Active Blockers Summary

| Blocker ID | Severity | Status | Summary |
|---|---|---|---|
| **BLK-001** (`R-01`) | **CRITICAL** | **BLOCKED (Owner Decision)** | `ENABLE_DODO=false` rejects USD checkout (`503 DODO_DISABLED`) while `/pricing` still presents USD pricing/currency options |
| **BLK-002** | **HIGH** | **BLOCKED BY ENVIRONMENT** | Docker Engine (`com.docker.service` stopped), PostgreSQL 16 (`5432` offline), and Redis 7 (`6379` offline) prevented container builds and live infra tests |
| **BLK-003** | **MEDIUM** | **OPEN (RC Manifest Scope)** | `scripts/export_staging_release.py` inside RC raises `FileNotFoundError` for `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` (excluded from curated 12-doc RC set) |
| **BLK-004** | **HIGH** | **OPEN (Key Hygiene)** | Historical `b68fa8a:.env.example` contains a real-format `NEXT_PUBLIC_FIREBASE_API_KEY` (`scanly-user`); sanitized in working tree `.env.example` only |
| **BLK-005** | **MEDIUM** | **OPEN (Test Drift / Portability)** | `frontend_featured_badges.test.ts` hardcodes source repo path; `test_pay6` fails on hardcoded `030` head + `can_cancel_immediate`; `test_mr10` log capture test returned `""` |

---

## BLK-001 (`R-01`): Dodo Payments USD Checkout Decision Table (Owner Required)

**Verified facts:**
- `apps/api/app/core/config.py` (`L892–926`) requires non-placeholder `DODO_API_KEY`, `DODO_WEBHOOK_SECRET`, all 6 `DODO_PRODUCT_*` IDs, and `DODO_ENVIRONMENT="live_mode"` whenever `ENABLE_DODO=True` in production.
- `apps/api/app/services/payment_providers/dodo_provider.py` (`L293–298`) returns HTTP `503 DODO_DISABLED` when `ENABLE_DODO=False`.
- `apps/web/src/components/pricing/PricingContent.tsx` (`L406–409`) and `apps/web/src/app/pricing/page.tsx` (`L235`) still render USD pricing UI.

| Option | Decision | Required Pre-Release Actions |
|---|---|---|
| **Option A — USD Checkout Enabled** | Owner supplies live Dodo credentials and approves live USD launch | Set `ENABLE_DODO=true`, `DODO_ENVIRONMENT=live_mode`, live `DODO_API_KEY`, `DODO_WEBHOOK_SECRET`, and all 6 live `DODO_PRODUCT_*` IDs in production `.env`; run Dodo sandbox/webhook verification before go-live |
| **Option B — USD Checkout Deferred** | Launch consolidated release with INR (Razorpay) active and USD deferred | Keep `ENABLE_DODO=false` in production `.env` and update `/pricing` + onboarding currency UI to gate/hide USD checkout until Dodo live approval |

---

## BLK-002: Blocked Infrastructure & Database Verification

- **Unverified in Stage 3 (must pass once Docker Engine + PG 16 + Redis 7 are started):**
  - `docker compose -f docker-compose.prod.yml build` (Linux API, worker, email_worker, beat, web, nginx images)
  - Live PostgreSQL 16 Alembic migration chain `001 -> 031_featured_badges` (including `005` inspector DDL)
  - Live PostgreSQL concurrency, broker redelivery, Beat recovery, and Redis clock integration suites (`test_clock_production_safety`, `test_mr10_deploy_rollback_recovery` Docker E2E, `test_og6c_staging_release_gate` volume test, `test_monitoring_mr21_integration`, `test_email7_real_infra`, `test_pay1_postgres_concurrency`, `test_pay7_postgres_redis_celery_e2e`)

---

## BLK-003: Staging Exporter Missing Reference File (`scripts/export_staging_release.py`)

- `scripts/export_staging_release.py:34–39` lists `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` in `ALLOWLIST_ROOT_FILES`.
- Because Stage 2 kept only `12` curated canonical docs and excluded `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv`, running the exporter from `D:\Sitesecura\scanly-rc-2026-12` fails (`EXIT=1`, also failing `tests/test_og6c_staging_release_gate.py::test_clean_release_exporter_excludes_secrets_and_is_deterministic`).
- **Resolution:** Either add `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` to the RC manifest (making `13` docs) or remove/deprecate the obsolete Phase 1J exporter dependency before release packaging.

---

## BLK-004: Historical Firebase Key in `HEAD:.env.example` & `npm audit` Advisories

- Confirm Google Cloud API key HTTP referrer/API restrictions (or rotate key) for the `scanly-user` Firebase Web API key committed in `b68fa8a:.env.example`.
- Triage the `16` production `npm audit --omit=dev` advisories (`2` critical: `next`, `websocket-driver`; `7` high including `firebase` / `undici`) in a dedicated dependency maintenance pass after Stage 3 sign-off.

---

## BLK-005: Observed Automated Test Failures in Clean RC Runs

1. `tests/frontend_featured_badges.test.ts` (subtest 4): `createRequire("D:/Sitesecura/scanly/apps/web/package.json")` hardcodes the source repository path on line 5 instead of resolving `apps/web/package.json` relative to `import.meta.url`, causing a dual-React `useRef` error inside isolated worktrees.
2. `tests/test_pay6_admin_subscriptions_and_schema.py`:
   - `test_workstream_b_alembic_single_head_and_orm_parity` still asserts `heads == ["030_blog_performance_indexes"]` after migration `031_featured_badges` landed.
   - `test_overview_currency_isolation_and_directory_filters` fails (`assert det["capabilities"]["can_cancel_immediate"] is True` returned `False`).
3. `tests/test_mr10_deploy_rollback_recovery.py::test_monitoring_worker_and_scan_logs_omit_raw_customer_domain_and_urls`: failed with empty captured log string (`assert str(site.id) in ''`).
4. `tests/test_docs_phase_d3.py` & `tests/test_docs_phase_d4.py`: timed out under per-file `25s` cold-start cap and `240s` composite `CMS_DOCS_OG_GATE` run; require isolated standalone verification with generous timeout.
