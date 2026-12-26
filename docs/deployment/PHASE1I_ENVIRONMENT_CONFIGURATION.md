# SiteSecura — Phase 1I Environment Separation & Configuration Matrix

**Audit Date:** 2026-12-14  
**Rule:** Zero real credentials or secret keys appear in this document. Production and staging environments must share **zero** secrets, database instances, Redis stores, Firebase projects, payment credentials, or Fernet encryption keys.

---

## 1. Environment Matrix

| Variable | Dev Default / Example | Staging Requirement (`ENVIRONMENT=staging`) | Production Requirement (`ENVIRONMENT=production`) | Mandatory? |
|---|---|---|---|---|
| `ENVIRONMENT` | `development` | **`staging`** (enforced in `docker-compose.staging.override.yml`) | `production` | Mandatory |
| `SECRET_KEY` | Dev default rejected outside dev | Unique `>=32` char hex string (`openssl rand -hex 32`) | Distinct unique `>=32` char hex string | Mandatory |
| `DATABASE_URL` / `DATABASE_URL_SYNC` | `localhost:5432/scanly` | Isolated container `postgres:5432/scanly_staging`, non-default password | Isolated prod DB `postgres:5432/scanly`, non-default password | Mandatory |
| `REDIS_URL` / `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | `redis://localhost:6379/0` | Isolated staging Compose `redis://redis:6379/0` | Isolated prod Compose `redis://redis:6379/0` | Mandatory |
| `FIREBASE_PROJECT_ID` / credentials | `scanly-user` | Dedicated staging project (e.g. `sitesecura-staging`, **!= `sitesecura-prod`**) | `sitesecura-prod` service account | Mandatory |
| `NEXT_PUBLIC_APP_URL` / `API_URL` | `http://localhost:3000` / `:8000` | Dedicated staging URL (e.g. `https://staging.sitesecura.com`), never prod host | `https://sitesecura.com` | Mandatory |
| `ALLOWED_ORIGINS` / `CORS_ORIGINS` | Includes localhost | Exact staging HTTPS origin(s); wildcard `*` prohibited | Exact prod HTTPS origins; localhost stripped | Mandatory |
| `INTERNAL_API_URL` | Optional local fallback | `http://api:8000/api/v1` (SSR container-to-container) | `http://api:8000/api/v1` | Mandatory (Docker) |
| `NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION` | Empty | Empty `""` *(never verify staging in GSC)* | Optional site verification token | Optional |
| `PARTNER_PAYOUT_ENCRYPTION_KEY` | Optional in dev (`503` if unset when creating profile) | Dedicated staging 32-byte Fernet key (**must != `SECRET_KEY`**, != prod key, never regenerated on restart) | Dedicated vaulted prod Fernet key | Mandatory for payouts |
| `PARTNER_COMMISSION_HOLD_DAYS` | `None` *(Unresolved Policy)* | **Preserve `None`** (pending commissions fail-safe excluded from auto-settlement) | Set only after Finance/Legal sign-off | Optional (`None` default) |
| `PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE` | `None` *(Unresolved Policy)* | Preserve `None` | Set only after Finance sign-off | Optional (`None` default) |
| `PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS` | `None` *(Unresolved Policy)* | Preserve `None` | Set only after Finance sign-off | Optional (`None` default) |
| `PARTNER_PAYOUT_REQUIRE_VERIFIED_PROFILE` | `True` | `True` (fail closed unless admin verifies profile) | `True` | Mandatory |
| `DEFAULT_PAYMENT_PROVIDER` / `ENABLE_DODO` / `ENABLE_RAZORPAY` / `ENABLE_STRIPE` | `razorpay` / test flags | `ENABLE_STRIPE=false`, sandbox Dodo (`test_mode`), Razorpay `rzp_test_*` | Per commerce launch decision | Mandatory |
| `DODO_ENVIRONMENT` / `DODO_API_KEY` / `DODO_WEBHOOK_SECRET` | `test_mode` | **`test_mode` strictly enforced** (live rejected in code), separate sandbox webhook secret | `live_mode` when `ENABLE_DODO=true` | Conditional |
| `RAZORPAY_KEY_ID` / `RAZORPAY_KEY_SECRET` / `RAZORPAY_WEBHOOK_SECRET` | `rzp_test_*` | **`rzp_test_*` only** (`rzp_live_` rejected in staging validator) | Live keys when active | Conditional |
| `EMAIL_PROVIDER` / `RESEND_API_KEY` / `RESEND_WEBHOOK_SECRET` | `resend` or `console` | `console` (unconnected) or dedicated sandbox/restricted Resend key & webhook secret | `resend` with verified `@sitesecura.com` sender | Mandatory |
| `EMAIL_APP_URL` / `EMAIL_FROM` / `EMAIL_HASH_SECRET` | `https://sitesecura.com` | HTTPS staging origin (subdomain of `.sitesecura.com` != bare prod host); distinct `EMAIL_HASH_SECRET`; restricted recipients | `https://sitesecura.com`, dedicated `EMAIL_HASH_SECRET` | Mandatory |
| `SCANNER_MODE` / `ENABLE_NMAP` | `real` / `false` | `real` or `fixture`, `ENABLE_NMAP=false` | `real`, `ENABLE_NMAP=false` | Mandatory |

---

## 2. Phase 1I Automated Staging Isolation Controls

1. **Runtime Guard (`Settings.validate_staging_configuration` in [config.py](file:///d:/Sitesecura/scanly/apps/api/app/core/config.py)):** Automatically invoked at FastAPI lifespan startup whenever `ENVIRONMENT` is `staging` or `stage`. Fails fast on:
   - Development `SECRET_KEY` defaults or length `< 32`
   - Development `scanly_dev_password` or SQLite DSNs
   - Production `FIREBASE_PROJECT_ID` (`sitesecura-prod`)
   - Production origins (`sitesecura.com`, `www.sitesecura.com`, `app.sitesecura.com`, `api.sitesecura.com`) in `NEXT_PUBLIC_APP_URL`, `API_URL`, or `EMAIL_APP_URL`
   - Wildcard CORS `*`
   - Live payment prefixes (`rzp_live_`, `sk_live_`, `pk_live_`) or `DODO_ENVIRONMENT=live_mode`
   - Invalid Fernet `PARTNER_PAYOUT_ENCRYPTION_KEY` or `PARTNER_PAYOUT_ENCRYPTION_KEY == SECRET_KEY`
   - Placeholder `RESEND_API_KEY` or `RESEND_WEBHOOK_SECRET` when `EMAIL_PROVIDER=resend`
2. **Pre-Deploy Cross-Env CLI Validator ([validate_staging_config.py](file:///d:/Sitesecura/scanly/scripts/validate_staging_config.py)):** Validates `.env.staging` cleanly and optionally compares SHA-256 digests (`--prod-env-file`) without printing secret values to guarantee zero secret/database/Firebase overlap between staging and production.
3. **Container Override (`docker-compose.staging.override.yml`):** Now isolates all 8 Compose services including `email_worker` (`ENVIRONMENT: staging`, `DODO_ENVIRONMENT: test_mode`, `.env.staging`).
