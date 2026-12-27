# Stage 7.1 — Backend Regression Reconciliation

**Execution Environment:** Clean PowerShell sessions in `D:\Sitesecura\scanly-rc-2026-12` (`ENVIRONMENT` env override cleared between runs) alongside isolated Docker PostgreSQL 16 (`sitesecura-stage71-pg`, `127.0.0.1:55432`) and Redis 7 (`sitesecura-stage71-redis` / `pay7-redis`, `127.0.0.1:56379`).

---

## 1. Reconciliation of All Prior Skips & Batch Anomalies

1. **Stage 7 Batch 1 Failures (`test_email17_prod_readiness.py` & `test_mr10_deploy_rollback_recovery.py`):**
   - Both ran cleanly in isolation and inside clean batches in Stage 7.1: `test_email17_prod_readiness.py` (`5/5` inside Wave 1 **`177/177`**), `test_mr10_deploy_rollback_recovery.py` (**`7/7`**, `520.04s`, `MR10_EXIT=0`).
2. **Stage 7 Batch 1 `2` Skips (`test_monitoring_mr2` & `test_monitoring_mr7`):**
   - Running Batch E with `TEST_POSTGRES_URL=postgresql://postgres:stage71_pg_password@127.0.0.1:55432/scanly_stage71` exercised the previously skipped PostgreSQL scheduler test in `test_monitoring_mr2_scheduler_reliability.py` (**PASSED**).
   - The remaining **`1` skip** is `tests/test_monitoring_mr7.py:790`: `Local tools/redis/redis-server.exe not present` (Windows-only executable not shipped in clean RC tree).
3. **`test_phase1k_firebase_auth.py` (`9 passed, 4 failed`):**
   - Cleanly classified **`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`** (requires untracked `./firebase-service-account.json` absent in RC and unblocked `169.254.169.254` fallback; failure/missing-file mapping covered by `test_stage7_1_firebase_and_transaction_contract.py` **`5/5`** and `test_firebase_auth_phase2.py`).
4. **Batch D Cross-Test Shared State (`test_cms_phase1_performance.py`):**
   - Inside combined Batch D (`55 passed, 1 failed`), `test_cms_phase1_performance.py:260` failed with `{}` after earlier `docs` suites ran in the same process. Re-running `tests/test_cms_phase1_performance.py` cleanly in isolation yielded **`6 passed, 0 failed`** (`15.03s`, `CMS_PERF_EXIT=0`).
5. **`tests/test_check1_postgres_concurrency.py` Invocation Form:**
   - Not a pytest function test (`pytest` exits `5` / 0 collected); it is an executable Python validation harness (`main()`). Running `python tests/test_check1_postgres_concurrency.py` against `scanly_test_check1` passed **`10/10` iterations** (`CHECK1_SCRIPT_EXIT=0`).

---

## 2. Complete Stage 7.1 Backend Suite Execution Table

| Batch / Suite | Scope | Exit | Result | Notes |
|---|---|---:|---|---|
| **Wave 1 (`fast_sec + config + stage7.1`)** | `11` files (`test_stage7_1_*`, `test_phase4_production_configuration`, `test_phase1i`, `test_og6c`, `test_email17`, `test_email_service`, `test_firebase_auth_phase2`, `test_ssrf`, `test_safe_network`, `test_clock_production_safety`, `test_rate_limit_timeout`) | `0` | **177 passed, 0 failed, 0 skipped** | Clean post-edit run (`160.30s`) |
| **`test_phase1k_firebase_auth.py`** | Real local SA integration tests | `1` | **9 passed, 4 failed** | **`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`** |
| **Wave 4B Batch A (`security/auth/rbac/badge`)** | `7` files | `0` | **165 passed, 0 failed, 0 skipped** | Clean (`86.26s`) |
| **Wave 4B Batch B (`email ledger/workflows`)** | `6` files | `0` | **48 passed, 0 failed, 0 skipped** | Clean (`57.92s`) |
| **Wave 4B Batch C (`payments/billing/badges`)** | `14` files | `0` | **207 passed, 0 failed, 0 skipped** | Clean (`140.71s`) |
| **Wave 4B Batch D (`docs/cms/brand/social`)** | `8` files combined + isolated `test_cms_phase1_performance.py` | `1` / `0` | **55 passed, 1 failed** combined; **`6/6` passed** isolated (`test_cms_phase1_performance.py`) | Shared process state in combined D only; `6/6` isolated PASS |
| **Wave 4B Batch E (`monitoring mr1/mr2/mr4/mr7`)** | `4` files with `TEST_POSTGRES_URL` set | `0` | **25 passed, 0 failed, 1 skipped** | `MR2` PG test PASSED; `MR7:790` skipped (`tools/redis/redis-server.exe` absent) |
| **`test_email7_real_infra.py`** | PG16 + Redis 7 (`EMAIL7_INFRA_TESTS=1`) | `0` | **7 passed, 0 failed** | Clean (`58.46s`) |
| **`test_monitoring_mr21_integration.py`** | PG16 + Redis 7 + Celery worker (`MR21`) | `0` | **4 passed, 0 failed** | Clean (`99.94s`) |
| **`test_pay7_postgres_redis_celery_e2e.py`** | PG16 + `pay7-redis` + Celery + `EMAIL_HASH_SECRET` | `0` | **5 passed, 0 failed** | First run failed `1/5` on container name `pay7-redis`; re-run with `pay7-redis` **`5/5` PASS** (`94.23s`) |
| **`test_pay1_postgres_concurrency.py`** | PG16 concurrent checkout & webhook races | `0` | **1 passed, 0 failed** | Clean (`12.67s`) |
| **`test_phase1q_postgresql_concurrency.py`** | PG16 multi-worker concurrency | `0` | **7 passed, 0 failed** | Clean (`52.28s`) |
| **`test_check1_postgres_concurrency.py`** | Direct CLI (`python tests/test_check1_postgres_concurrency.py`) | `0` | **10/10 iterations passed** | `0` duplicate dispatches, `0` stranded records |
| **`test_mr10_deploy_rollback_recovery.py`** | Docker PG16/Redis7 deploy, backup/restore & rollback | `0` | **7 passed, 0 failed** | Clean (`520.04s`) |
