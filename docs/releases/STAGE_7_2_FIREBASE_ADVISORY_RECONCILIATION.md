# Stage 7.2 — Firebase Advisory & Configuration Reconciliation

**Installed Packages:** `firebase@10.14.1` (latest `10.x` on npm), transitive `undici@6.19.7` (`21` GHSAs), `@grpc/grpc-js@1.9.16` (`2` GHSAs), and `9` rollup entries (`@firebase/{auth,auth-compat,firestore,firestore-compat,functions,functions-compat,storage,storage-compat}`, `firebase`).

---

## 1. Source & Built Bundle Reachability Analysis

Inspected `apps/web/src/` and compiled `.next/static/chunks/` + `.next/server/chunks/`:
- **Direct Application Imports:** Exclusively `firebase/app` (`apps/web/src/lib/firebase.ts`) and `firebase/auth` (`apps/web/src/lib/firebase.ts`, `apps/web/src/lib/auth.ts`). Runtime Auth execution is guarded by `hasFirebaseApiKey` (`firebase.ts:13`).
- **Client Bundle Verification (`.next/static/chunks/`):**
  - `@firebase/auth` & `@firebase/app` are bundled cleanly.
  - `@firebase/firestore`, `@firebase/functions`, `@firebase/storage`, `@firebase/database` matched only once inside `@firebase/app`'s internal string constant lookup dictionary (`9576-005793029fbadaba.js`), not as runtime SDK modules.
  - `@grpc/grpc-js` has **`0` matches in both client chunks and server bundles**.
- **Server Bundle Verification (`.next/server/chunks/`):**
  - Next.js SSR-renders `'use client'` auth routes against `@firebase/auth/package.json` (`main: dist/node/index.js`, which declares `"undici": "6.19.7"`), resulting in `undici` presence inside server chunks (`5821.js` / `9271.js`). However, `firebase.ts` evaluates `auth = null` during static build/SSR without API key calls, and live login/signup execute client-side via browser `fetch`.
- **Registry Check:** Upgrading `undici` (`@firebase/firestore@4.7.3`, `@firebase/functions@0.11.8`, `@firebase/storage@0.13.2`, `@firebase/auth@1.7.9` all pin exact `"undici": "6.19.7"`) requires **`firebase@13.5.1`** (`semver-major`), out of scope without owner authorization.

---

## 2. Advisory Reconciliation Table (`11` of `13` npm Entries Originate Here)

| Advisory / Package | Installed | Fixed Version | Bundled / Executed? | Status & Recommendation |
|---|---|---|---|---|
| `undici` (`21` GHSAs: `7` High, `10` Moderate, `4` Low; e.g., `GHSA-f269-vfmq-vjvj`, `GHSA-vrm6-8vpv-qv8q`, `GHSA-2m5v-pch6-74hx`) | `6.19.7` | `>=6.29.1` (via `firebase@13.5.1`) | Present in `.next/server/chunks/`; client auth runs in browser | **Open (High/Moderate — Low runtime reachability)**; schedule `firebase@13.5.1` upgrade separately (`firebase/auth` API migration check) |
| `@grpc/grpc-js` (`GHSA-m9gg-hp2v-232j` High, `GHSA-f596-whhp-79r4` Low) | `1.9.16` | `>=1.13.6` (via `firebase@13.5.1`) | **0 client/server bundle occurrences** (`@firebase/firestore` unused) | **Open in lockfile / Not bundled** |
| `firebase` + `8` `@firebase/*` rollup entries | `10.14.1` / `10.x` | `13.5.1` | Only `@firebase/auth` active in client auth flows | **Rollups only** — tracked via `undici` & `@grpc/grpc-js` above |

---

## 3. Configuration & Auth Test Preservation (`PENDING OWNER VERIFICATION`)

- Preserved Stage 7.1 `apps/api/app/core/config.py` hardening (`FIREBASE_PROJECT_ID`, `NEXT_PUBLIC_FIREBASE_PROJECT_ID`, explicit `FIREBASE_AUTH_DOMAIN` conflict check, warnings for `"scanly-user"` and missing Admin creds).
- `tests/test_stage7_1_firebase_and_transaction_contract.py` + `tests/test_firebase_auth_phase2.py`: PASS (`503 FIREBASE_NOT_CONFIGURED`, project mismatch, `DefaultCredentialsError`).
- `tests/test_phase1k_firebase_auth.py`: `9 passed, 4 failed` -> **`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`**. Live VPS credentials and project confirmation remain **`PENDING OWNER VERIFICATION`**.
