# Stage 4 Security Review

**Release Candidate:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, Alembic `031_featured_badges`)

---

## 1. Historical Firebase API Key Investigation (Workstream C1)

- **Artifact:** Git commit `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d:.env.example` line `41` (`NEXT_PUBLIC_FIREBASE_API_KEY`).
- **Safe Fingerprint & Project Metadata:** 39-character string (`sha256` prefix: `748d157a4e63cc5f`), paired with `FIREBASE_PROJECT_ID=scanly-user` and `NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN=scanly-user.firebaseapp.com`.
- **Credential Classification:** Browser/client Firebase Web API key (publicly embedded in Firebase client auth bundles by design), **not** a Firebase Admin SDK service-account private key (`# FIREBASE_PRIVATE_KEY` in `b68fa8a:.env.example` line `38` is empty `""`).
- **Current Repository Search:** Pruned walk excluding `.git`/`node_modules`/`.next` confirms:
  - **`D:\Sitesecura\scanly-rc-2026-12` matches:** `[]` (**`0` occurrences**).
  - **`D:\Sitesecura\scanly` matches:** `apps/web/.env.local`, `sitesecura-github-cleanup/.env.example`, and local browser cache artifacts under `scratch/chrome_qa_profile/` (all excluded from RC and `.dockerignore`).
  - Working-tree `.env.example` is sanitized to `your_firebase_web_api_key`.
- **External Restrictions Verification:** Because Google Cloud / Firebase Console APIs are inaccessible from this offline environment, active key status, HTTP referrer allowlists, API scope restrictions, and authorized domains are recorded as **`EXTERNAL VERIFICATION REQUIRED`** (not claimed verified).
- **Owner Action Plan:** Verify in Google Cloud Console (`APIs & Services -> Credentials` for project `scanly-user`) that the key with SHA-256 prefix `748d157a4e63cc5f` enforces HTTP referrer restrictions (`https://sitesecura.com/*`, `https://*.sitesecura.com/*`) and API restrictions limited to Identity Toolkit / Token Service APIs (or rotate prior to any public history export).

---

## 2. Production Dependency Vulnerability Review (`npm audit --omit=dev`)

Inspected `apps/web/package.json`, `apps/web/package-lock.json`, `npm ls`, and `npm audit --omit=dev --json` inside `D:\Sitesecura\scanly-rc-2026-12\apps\web`:

- **Total Advisories:** **`16`** (`2 critical`, `7 high`, `7 moderate`, `0 low`, `0 info`) — unchanged from Stage 3.
- **Locked Direct Versions:** `next@14.2.35`, `firebase@10.14.1` (`react@18.3.1`).
- **Critical (`2`):**
  1. `next` (`14.2.35`, direct dependency; Image Optimizer / Server Actions / RSC / SSRF / request smuggling advisories `1112593`–`1248082`): Minimum clean fix requires semver-major upgrade to **`next@16.5.3`**.
  2. `websocket-driver@0.7.5` (transitive via `firebase@10.14.1 -> @firebase/database@1.0.8 -> faye-websocket@0.11.4`): Web app source search confirmed only `firebase/app` and `firebase/auth` are imported (`@firebase/database` / RTDB is unused at runtime). Fix requires `firebase` upgrade / override.
- **High (`7`):**
  - `firebase@10.14.1` + transitive `@firebase/firestore`, `@firebase/firestore-compat`, `@grpc/grpc-js@<=1.13.5`, `undici@6.19.7`: Minimum clean fix requires semver-major upgrade to **`firebase@13.5.1`** (`firebase/app` & `firebase/auth` used).
  - `postcss` (`<=8.5.22`, transitive under `next@14.2.35 -> postcss@8.4.31` alongside `postcss@8.5.26`): Clean fix tied to `next@16.5.3`.
  - `source-map-js@1.2.1` (transitive build/CSS dependency under `postcss`; `>=1.2.2` fix available).
- **Moderate (`7`):** Transitive `@firebase/{auth,auth-compat,functions,functions-compat,storage,storage-compat}` (via `undici`) and `protobufjs@<=7.6.5` (transitive via `@firebase/firestore -> @grpc/proto-loader`, unused at runtime).
- **Stage 4 Decision:** Per Stage 4 constraints forbidding `npm audit fix --force` and blind major Next.js 14 -> 16 or Firebase 10 -> 13 upgrades, lockfiles were preserved and advisories documented with a separate post-release major upgrade roadmap in [STAGE_4_REMAINING_RISKS.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_4_REMAINING_RISKS.md).

---

## 3. Redis Rate-Limiter Connection Timeout Hardening (Workstream C3)

- **Change Applied:** [apps/api/app/core/rate_limit.py](file:///D:/Sitesecura/scanly-rc-2026-12/apps/api/app/core/rate_limit.py#L21-L32) now passes `socket_connect_timeout=0.5, socket_timeout=2.0` to `redis.from_url(...)`.
- **Policy Preserved:** When Redis raises `TimeoutError` or `ConnectionError`, `fail_closed=True` or `REDIS_RATE_LIMIT_FAIL_CLOSED=True` in production still returns HTTP `503 RATE_LIMITER_UNAVAILABLE`; development/non-fail-closed still falls back cleanly to bounded in-memory limits and automatically resumes Redis tracking once Redis reconnects.
- **Verification:** `tests/test_rate_limit_timeout.py` (`3 passed`), plus end-to-end verification in Docs D3/D4 feedback rate-limiting tests (`23 passed`).

---

## 4. SSRF, Safe Network, SVG/HTML Sanitization & Container Exclusion Checks

- **SSRF, Safe Network, SVG & Featured Badges Security:** Verified via `SUITE_1` & `SUITE_3A` (`tests/test_ssrf.py`, `tests/test_safe_network.py`, `tests/test_security_badge_hardening_sb11.py`, `tests/test_featured_badges_api.py` all passed with `0` failures).
- **Secret & Artifact Exclusion (`export_staging_release.py` + RC Allowlist):**
  - Clean staging export scan reported **`exclusion_violations: 0`** across exported RC trees (zero `.env*`, `*service-account*.json`, `.sqlite3`, `.db`, `.log`, or cache directories).
  - Secret-injection negative check in `test_og6c_staging_release_gate.py` passed (`0` bypasses).
  - `.dockerignore` excludes `.env*`, `*service-account*.json`, `*.sqlite3*`, `node_modules`, `.next`, caches, and dumps *(live Docker image layer inspection blocked by Docker Engine stoppage)*.
