# Stage 7.1 — Firebase & Production Configuration Closure

**Modified Code:** `apps/api/app/core/config.py`  
**New Contract Tests:** `tests/test_stage7_1_firebase_and_transaction_contract.py`  
**Owner Status:** `PENDING OWNER VERIFICATION` (live production project secrets and build args reside outside the secret-free RC worktree)

---

## 1. Stage 7.1 Code Hardening (`apps/api/app/core/config.py`)

Added frontend-mirror fields (`NEXT_PUBLIC_FIREBASE_PROJECT_ID`, `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN`) to `Settings` and hardened both `validate_staging_configuration()` and `validate_production_configuration()` under **Section 4 — Firebase Configuration**:

1. **Fail-Closed Empty Project Check:** Rejects blank/whitespace `FIREBASE_PROJECT_ID`.
2. **Frontend/Backend Alignment Enforcement:** Rejects mismatches when `NEXT_PUBLIC_FIREBASE_PROJECT_ID` is present and differs from `FIREBASE_PROJECT_ID` in either staging or production.
3. **Explicit Conflict Rejection:** Rejects production configs that explicitly set (`"FIREBASE_AUTH_DOMAIN" in self.model_fields_set`) a conflicting legacy `scanly-user` auth domain alongside `FIREBASE_PROJECT_ID="sitesecura-prod"`.
4. **Non-Breaking Production Warnings:**
   - Warns if `FIREBASE_PROJECT_ID == "scanly-user"` in production (verify intended project vs `sitesecura-prod`).
   - Warns if `FIREBASE_PROJECT_ID == "sitesecura-prod"` while `FIREBASE_AUTH_DOMAIN` was omitted from explicit env (`model_fields_set` check).
   - Warns when neither inline `FIREBASE_CLIENT_EMAIL`/`FIREBASE_PRIVATE_KEY` nor a credential file path (`FIREBASE_SERVICE_ACCOUNT_PATH` / `FIREBASE_CREDENTIALS_PATH` / `GOOGLE_APPLICATION_CREDENTIALS`) is configured.

---

## 2. Verification Results

| Test Suite | Command / Condition | Outcome | Classification |
|---|---|---|---|
| `tests/test_stage7_1_firebase_and_transaction_contract.py` | Ephemeral synthetic RSA service account in `tmp_path` + mocked `DefaultCredentialsError` + API `TestClient` | **5/5 PASSED** (`test_firebase_prod_config_rejects_empty_and_mismatched_project_id`, `test_firebase_staging_config_rejects_frontend_backend_mismatch`, `test_firebase_prod_config_warns_on_legacy_default_and_missing_creds`, `test_firebase_admin_ephemeral_test_sa_init_mismatch_and_503_fail_closed`, + PG tx contract) | **PASS** |
| `tests/test_phase4_production_configuration.py` + `tests/test_phase1i_staging_config.py` + `tests/test_email17_prod_readiness.py` + `tests/test_firebase_auth_phase2.py` | Combined clean Wave 1 fast suite (`ENVIRONMENT` unset) | Included in **177 passed, 0 failed** (`WAVE1_FAST_SEC_EXIT=0`) | **PASS** |
| `tests/test_phase1k_firebase_auth.py` | Isolated run in secret-free RC worktree (without untracked `./firebase-service-account.json` or `.env`, with `tests/conftest.py` network isolation guard blocking GCE metadata `169.254.169.254`) | **9 passed, 4 failed** (`test_configured_local_service_account_initializes_cleanly`, `test_relative_credential_path_resolves_against_repo_root`, `test_default_credentials_error_during_verify_maps_to_config_error`, `test_valid_real_sdk_init_has_service_account_credential_and_verifies_payload`) | **`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`** |

---

## 3. Mandatory Owner Production Checklist (`PENDING OWNER VERIFICATION`)

1. Confirm authoritative Firebase project ID (`sitesecura-prod` vs `scanly-user`) across `.env.production` (`FIREBASE_PROJECT_ID`, `FIREBASE_AUTH_DOMAIN`) and `NEXT_PUBLIC_FIREBASE_*` build args passed to `docker compose -f docker-compose.prod.yml build web`.
2. Mount `/app/secrets/firebase-service-account.json` (uncommenting `./secrets:/app/secrets:ro` in `docker-compose.prod.yml`) OR configure inline `FIREBASE_CLIENT_EMAIL` + `FIREBASE_PRIVATE_KEY` in `.env.production`.
3. Confirm Firebase Console Authorized Domains include `sitesecura.com`.
