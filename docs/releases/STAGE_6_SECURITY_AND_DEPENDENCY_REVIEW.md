# Stage 6 Security & Dependency Risk Review

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  

---

## 1. Production Dependency Audit Comparison (`npm audit --omit=dev --json`)

Re-ran `npm audit --omit=dev --json` inside `D:\Sitesecura\scanly-rc-2026-12\apps\web`:
- **Totals (Stage 5 vs Stage 6):** `16` total (`2 critical`, `7 high`, `7 moderate`, `0 low`, `0 info`) — **0 new, 0 resolved, 16 unchanged**.
- **Retained Framework Versions:** `next@14.2.35`, `firebase@10.14.1`, `react@18.3.1`.

| Package | Severity | Vulnerable Range | Available Fix / Constraint | Runtime Exposure & Stage 6 Disposition |
|---|---|---|---|---|
| `next` | **Critical** | `<=16.3.0-preview.10` (currently `14.2.35`, direct) | `next@16.5.3` (`isSemVerMajor=True`) | Direct runtime HTTP/App Router framework; **outstanding risk** deferred to dedicated Next.js 16 upgrade branch (no major upgrade or `--force` permitted in Stage 6; reverse proxies do **not** eliminate framework advisories). |
| `websocket-driver` | **Critical** | `<=0.8.2` (transitive via `firebase -> @firebase/database -> faye-websocket`) | `fixAvailable=True` via Firebase upgrade (`13.5.1`) | `apps/web` imports only `firebase/app` & `firebase/auth` (`src/lib/firebase.ts#L1-L2`); RTDB driver is unused at runtime, but transitive package remains in `node_modules`. |
| `firebase` & `@firebase/firestore`, `@firebase/firestore-compat`, `@grpc/grpc-js`, `undici` | **High** (`5` entries) | `firebase <=13.4.0`, `@grpc/grpc-js <=1.13.5`, `undici <=6.29.0` | `firebase@13.5.1` (`isSemVerMajor=True`) | `firebase/auth` + `firebase/app` only used directly; Firestore/gRPC paths unused in web bundle; major upgrade deferred. |
| `postcss`, `source-map-js` | **High** (`2` entries) | `postcss <=8.5.22`, `source-map-js 1.0.0 - 1.2.1` | `next@16.5.3` / patched `source-map-js` | CSS tooling dependency chain under `next@14.2.35`. |
| `@firebase/{auth,auth-compat,functions,functions-compat,storage,storage-compat}`, `protobufjs` | **Moderate** (`7` entries) | `protobufjs <=7.6.5`, etc. | `firebase@13.5.1` / `protobufjs` | `@firebase/auth` is active at runtime (`src/lib/firebase.ts`); tracked for the post-release Firebase 13 upgrade sprint. |

---

## 2. Backend Security Controls Verified (Post-Fix)

- **SSRF, DNS Rebinding & Safe Network:** `tests/test_ssrf.py` & `tests/test_safe_network.py` passed (`SUITE_3A`: `204 passed`).
- **Rate Limiting & Fail-Closed Redis Behavior:** Preserved `socket_connect_timeout=0.5, socket_timeout=2.0` (`app/core/rate_limit.py`); verified `429` enforcement against live Redis 7 and `503`/bounded fallback behavior (`tests/test_rate_limit_timeout.py`: `3 passed`).
- **Authentication, Ownership & RBAC:** `tests/test_auth_audit_transaction.py`, `tests/test_firebase_auth_phase2.py`, `tests/test_phase1_auth_billing_rbac.py`, and `tests/test_pay6_admin_subscriptions_and_schema.py` all passed with `0` failures.
- **PostgreSQL 16 Concurrency Deadlock Hardening:** Serialized `Monitoring` row updates (`with_for_update()` + `refresh(mon)`) in `apps/api/app/services/monitoring_incident_service.py#L291-L301` eliminating 6-process `DeadlockDetected` under PostgreSQL 16 (`test_email7_real_infra.py`: `7 passed`).
- **Log Privacy & Container Secret Hygiene:** `test_mr10` log redaction tests and container layer scans across `scanly-{api,worker,web}:stage6-rc` reported `0` leaked credentials, `.env*`, SQLite, or key files.
- **Production TLS:** **`PRODUCTION TLS TERMINATION NOT VERIFIED`** locally (Nginx TLS certificates live only on production VM).

---

## 3. Firebase Configuration — **`PENDING OWNER VERIFICATION`**

Inspected `apps/web/src/lib/firebase.ts`, `.env.example` (sanitized to `your_firebase_web_api_key`), and `.env.production.example` (`FIREBASE_PROJECT_ID=sitesecura-prod`, `GOOGLE_APPLICATION_CREDENTIALS=/app/secrets/firebase-service-account.json`, `NEXT_PUBLIC_FIREBASE_*` placeholders):
- `D:\Sitesecura\scanly-rc-2026-12` and all `:stage6-rc` Docker images contain `0` real Firebase API keys or service-account private keys.
- External Google Cloud Console settings remain **`PENDING OWNER VERIFICATION`**:
  1. HTTP referrer restrictions (`https://sitesecura.com/*`, `https://*.sitesecura.com/*`) on project `scanly-user` key (`sha256_prefix=748d157a4e63cc5f`) and production `sitesecura-prod` key.
  2. API restrictions scoped strictly to required Firebase Auth APIs (Identity Toolkit API, Token Service API).
  3. Firebase Authentication authorized domains (`sitesecura.com`, `www.sitesecura.com`, `scanly-user.firebaseapp.com` / `sitesecura-prod.firebaseapp.com`).
  4. Separate key rotation & git-history review if commit `b68fa8a:.env.example` is ever pushed to a public repository.
