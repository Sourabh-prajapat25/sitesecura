# SiteSecura Stage 7 — Firebase & Production Configuration Review

**Stage:** Stage 7 — Final Security, Accessibility & Production Risk Remediation  
**Owner Verification Status:** **`PENDING OWNER VERIFICATION`**  
**Scope:** Static configuration, credential-loading code, environment templates, and isolated RC test verification. Zero live credentials printed; zero production environments accessed.

---

## 1. Environment & Secret Presence Matrix (RC Worktree Only)

Because `D:\Sitesecura\scanly-rc-2026-12` is a clean, isolated release-candidate Git worktree, no live secret files or `.env` / `.env.production` runtime files are stored inside it (`.dockerignore` explicitly excludes `.env`, `.env.*`, `secrets/`, and `*service-account*.json`).

| Artifact / Secret Scope | RC Worktree Status | Production Requirement & Notes |
|---|---|---|
| `.env.production.example`, `.env.staging.example`, `.env.example` | **PRESENT** (templates) | Defines required keys for deployment |
| `.env` / `.env.production` / `./secrets/` / `firebase-service-account.json` | **MISSING** (by design in RC) | Must be supplied on the production host at deploy time (`PENDING OWNER VERIFICATION`) |
| `RESEND_API_KEY`, `RESEND_WEBHOOK_SECRET`, `EMAIL_HASH_SECRET` | **NOT SET** in RC | Enforced fail-closed by `Settings.validate_production_configuration()` (`apps/api/app/core/config.py`) |
| `SECRET_KEY`, `POSTGRES_PASSWORD`, `PARTNER_PAYOUT_ENCRYPTION_KEY` | **NOT SET** in RC | Enforced fail-closed (`SECRET_KEY` >= 32 chars, no default `scanly_dev_password`) |
| `ENABLE_DODO` / `DODO_*` (`BLK-001`) | **`OUT OF SCOPE`** | `ENABLE_DODO=false` default preserved (`BLK-001` excluded by policy) |

---

## 2. Firebase Configuration & Code Alignment Audit

Inspected `apps/api/app/core/config.py`, `apps/api/app/services/firebase_admin.py`, `apps/api/app/core/security.py`, `apps/web/src/lib/firebase.ts`, `.env.production.example`, and `docker-compose.prod.yml`:

1. **Critical Project-ID Default vs. Template Split (`scanly-user` vs. `sitesecura-prod`):**
   - `apps/api/app/core/config.py` (`L289-290`) hardcodes fallback defaults:
     - `FIREBASE_PROJECT_ID = "scanly-user"`
     - `FIREBASE_AUTH_DOMAIN = "scanly-user.firebaseapp.com"`
   - `.env.production.example` (`L46-60`) configures:
     - `FIREBASE_PROJECT_ID=sitesecura-prod`
     - `NEXT_PUBLIC_FIREBASE_PROJECT_ID=sitesecura-prod`
     - `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=sitesecura-prod.firebaseapp.com`
   - **Risk Finding:** `Settings.validate_production_configuration()` (`L751-752`) checks `if not self.FIREBASE_PROJECT_ID:`, which silently passes if `FIREBASE_PROJECT_ID` is omitted from `.env.production` because `"scanly-user"` is truthy. If the frontend builds with `NEXT_PUBLIC_FIREBASE_PROJECT_ID=sitesecura-prod` while the API inherits `scanly-user` (or vice versa), `security.py` (`L57-62`) and `firebase_admin.py` (`L80-85`) will reject valid user tokens / service accounts on `aud` / `project_id` mismatch.
   - **Mitigation:** Owner MUST explicitly verify and keep `FIREBASE_PROJECT_ID`, service account JSON `"project_id"`, and all six `NEXT_PUBLIC_FIREBASE_*` build arguments targeting the **exact same production Firebase project** before running `docker compose build web` and `up` (`PENDING OWNER VERIFICATION`).

2. **Server-Side Fail-Closed Credential Initialization (`firebase_admin.py` & `security.py`):**
   - `get_firebase_app()` (`L103-190`) checks: (1) inline `FIREBASE_CLIENT_EMAIL` + `FIREBASE_PRIVATE_KEY`, then (2) file path (`FIREBASE_SERVICE_ACCOUNT_PATH` / `FIREBASE_CREDENTIALS_PATH` / `GOOGLE_APPLICATION_CREDENTIALS`) validating JSON `"type": "service_account"` and matching `project_id`, then (3) ADC (`google.auth.default()`).
   - Missing or misconfigured Firebase credentials raise `FirebaseConfigurationError` -> FastAPI maps to **HTTP `503 FIREBASE_NOT_CONFIGURED`** (`security.py` `L77-89`) rather than masking server errors as `401`.
   - `docker-compose.prod.yml` (`L110-111`, `L157-158`) documents optional `# - ./secrets:/app/secrets:ro` volume mount for `api` and `worker` — **owner must uncomment or supply inline `FIREBASE_CLIENT_EMAIL` / `FIREBASE_PRIVATE_KEY` in `.env.production`**.

3. **Frontend Singleton & Container Build Safety (`apps/web/src/lib/firebase.ts`):**
   - `hasFirebaseApiKey` guards `initializeApp(firebaseConfig)` so container builds and non-Firebase test renders without public env keys do not crash (`app: null`).
   - Verified `/login` and `/register` render with `0` uncaught `pageerror` exceptions.
   - **Important Build-Time Requirement:** In `infra/Dockerfile.web`, `NEXT_PUBLIC_FIREBASE_*` values are baked at **Docker image build time (`ARG`/`ENV`)** (`docker-compose.prod.yml` `L272-277`). Rebuilding `scanly-web` without passing `.env.production` `--build-arg` / `COMPOSE` env vars produces a frontend with empty Firebase keys (`auth = null`).

4. **Test Verification Note (`tests/test_phase1k_firebase_auth.py`):**
   - All failure-handling & SDK-mock tests in `test_firebase_auth_phase2.py` and `test_phase1k_firebase_auth.py` passed (`0` failures in error-mapping/missing-file checks).
   - 4 tests in `test_phase1k_firebase_auth.py` explicitly assert an untracked local `./firebase-service-account.json` (`scanly-user`) and failed as expected in this secret-free RC worktree (`FirebaseConfigurationError` / `conftest.py` blocking fallback GCE metadata lookup `169.254.169.254`).

---

## 3. Production Owner Checklist (`PENDING OWNER VERIFICATION`)

Before production rollout, the owner must confirm all items below:
1. [ ] Confirm authoritative production Firebase project ID (`sitesecura-prod` vs `scanly-user`) matches across `.env.production`, Firebase Console OAuth authorized domains (`sitesecura.com`), `NEXT_PUBLIC_FIREBASE_*` build args, and service account JSON `"project_id"`.
2. [ ] Provision Firebase Admin credentials on VPS via either mounted `/app/secrets/firebase-service-account.json` (uncommenting `./secrets:/app/secrets:ro` in `docker-compose.prod.yml`) OR `FIREBASE_CLIENT_EMAIL` + `FIREBASE_PRIVATE_KEY` in `.env.production`.
3. [ ] Populate strong `SECRET_KEY` (>= 32 chars), non-default `POSTGRES_PASSWORD`, `RESEND_API_KEY`, `RESEND_WEBHOOK_SECRET`, `EMAIL_HASH_SECRET`, `BLOG_REVALIDATE_SECRET`, and (if using Partner Payouts) Fernet `PARTNER_PAYOUT_ENCRYPTION_KEY`.
4. [ ] Run `apps/api` production config validator against `.env.production` cleanly on the host before starting services (`test_email17_prod_readiness.py` passed `5/5` on synthetic valid `.env.production`).
5. [ ] Rebuild `web` image with `.env.production` exported so `NEXT_PUBLIC_FIREBASE_*`, `NEXT_PUBLIC_APP_URL`, and `NEXT_PUBLIC_SITE_URL` are embedded cleanly.
