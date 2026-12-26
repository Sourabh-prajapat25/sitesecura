# SiteSecura Stage 7 — Frontend & Backend Dependency Security Audit

**Stage:** Stage 7 — Final Security, Accessibility & Production Risk Remediation  
**Release Candidate Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`)  
**Policy Constraint:** Broad breaking major upgrades (`next@16`, `firebase@13`, `react@19`) and `npm audit fix --force` are **PROHIBITED** in Stage 7; only safe non-breaking transitive lockfile remediations are permitted.

---

## 1. Executive Summary

- **Production Frontend Baseline (`npm audit --omit=dev --json`):** **16 vulnerabilities** (`2` critical, `7` high, `7` moderate).
- **Safe Non-Breaking Remediation Applied (`npm audit fix --omit=dev`):**
  - Updated **4 transitive production packages** strictly inside `apps/web/package-lock.json` with zero `dependencies` changes in `apps/web/package.json`:
    - `websocket-driver`: `0.7.5` -> `0.8.3` (**eliminated 1 CRITICAL + 7 HIGH DoS/memory advisories**)
    - `websocket-extensions`: `0.1.4` -> `0.3.0`
    - `source-map-js`: `1.2.1` -> `1.3.0` (**eliminated 1 HIGH event-loop DoS advisory `GHSA-68fv-2mgg-jv7q`**)
    - `protobufjs`: `7.6.5` -> `7.6.6` (**eliminated 1 MODERATE + 1 LOW advisory `GHSA-vr58-973w-rrxh`, `GHSA-85hq-9rm8-3w8q`**)
- **Post-Remediation Production Count (`npm audit --omit=dev`):** Reduced cleanly from **16 (2 critical, 7 high, 7 moderate)** to **13 (1 critical, 6 high, 6 moderate)** across both host `apps/web` AND inside the Linux `scanly-web:stage7-rc` Alpine Docker build (`#12 406.5: 13 vulnerabilities (6 moderate, 6 high, 1 critical)`).
- **Lockfile / Dev-Dependency Consistency Note:** During `npm run build` / lockfile alignment in `apps/web`, `devDependencies.typescript` in `apps/web/package.json` (and root lockfile metadata) changed from `"^5.5.4"` to `"5.9.3"`, which already matched the locked `node_modules/typescript@5.9.3` version in `package-lock.json` (`sha512-jl1vZzPD...`). Zero runtime `dependencies` in `apps/web/package.json` were modified, and `npm ci` succeeded cleanly both locally (`561 packages`) and inside Linux Alpine Docker (`563 packages`).

---

## 2. Before vs. After Production Advisory Matrix (`npm audit --omit=dev`)

| Package | Before Version | After Version | Severity | Resolved in Stage 7? | Fix Requirement / Status |
|---|---|---|---|---|---|
| `websocket-driver` | `0.7.5` | **`0.8.3`** | Critical (`GHSA-v36f-rjg3-3v46` + 7 High) | **YES (Resolved)** | Transitive via `@firebase/database` / `@firebase/util` |
| `source-map-js` | `1.2.1` | **`1.3.0`** | High (`GHSA-68fv-2mgg-jv7q`) | **YES (Resolved)** | Transitive via `postcss` / `next` |
| `protobufjs` | `7.6.5` | **`7.6.6`** | Moderate (`GHSA-vr58-973w-rrxh`, `GHSA-85hq-9rm8-3w8q`) | **YES (Resolved)** | Transitive via `@firebase/firestore` |
| `next` | `14.2.35` (latest 14.x) | `14.2.35` | Critical | **NO (Deferred)** | Requires semver-major upgrade to `next@16.5.3` (or `15.5.26+`); no patched `14.x` exists on npm |
| `postcss` | `8.4.31` (nested under `next`) | `8.4.31` | High | **NO (Deferred)** | Pinned inside `next@14.2.35`; requires Next.js major upgrade (`next@16.5.3`) |
| `firebase` | `10.14.1` (latest 10.x) | `10.14.1` | High (aggregates `@firebase/*`) | **NO (Deferred)** | Requires semver-major upgrade to `firebase@13.5.1` |
| `@firebase/firestore` & `-compat` | `4.7.3` / `0.3.38` | `4.7.3` / `0.3.38` | High | **NO (Deferred)** | Transitively pulls `@grpc/grpc-js@1.9.16` & `undici@6.19.7`; requires `firebase@13.5.1` |
| `@grpc/grpc-js` | `1.9.16` | `1.9.16` | High (`GHSA-m9gg-hp2v-232j`, `GHSA-f596-whhp-79r4`) | **NO (Deferred)** | Pulled by `@firebase/firestore`; requires `firebase@13.5.1` |
| `undici` | `6.19.7` | `6.19.7` | High (`21` advisories `<6.29.1`) | **NO (Deferred)** | Pulled by `@firebase/{auth,firestore,functions,storage}`; requires `firebase@13.5.1` |
| `@firebase/auth`, `-compat`, `functions`, `-compat`, `storage`, `-compat` | `10.x` subpackages | unchanged | Moderate (`6` rollup entries) | **NO (Deferred)** | Rollup of `undici@6.19.7`; requires `firebase@13.5.1` |

---

## 3. Architectural Exposure & Compensating Mitigations for the 13 Remaining Advisories

### A. Next.js `14.2.35` (`1` Critical + `postcss` High)
- **Registry Check:** Verified against the npm registry that `14.2.35` is the final `14.x` release (`15.5.26..15.5.31` and `16.5.0..16.5.3` exist, with no `14.2.36+` security backport).
- **Codebase Exposure Inspection:**
  - Inspected `apps/web/src/`: **zero `'use server'` React Server Actions** were found (`0` matches).
  - Inspected `apps/web/next.config.mjs` and `apps/web/src/components/BrandLogo.tsx`: `next/image` is used only for static local assets rather than untrusted arbitrary `remotePatterns` image proxying.
  - Self-hosted Node.js runtime runs behind Nginx (`infra/nginx.prod.conf`) on Linux (`node:22-alpine`), eliminating Windows-specific RCE vectors (`GHSA-p293-qw3h-jr36`) and bounding request body size (`client_max_body_size 10M`) and connection/rate limits (`api_general`, `addr_conn`).
- **Residual Risk & Roadmap:** **HIGH-MODERATE / PLANNED POST-RELEASE UPGRADE.** Scheduled dedicated migration sprint (`Next.js 14 -> 15/16` + full regression & RSC audit) as the top post-launch dependency priority.

### B. Firebase JS SDK `10.14.1` (`6` Moderate + `5` High via `@firebase/*`, `@grpc/grpc-js`, `undici`)
- **Codebase Exposure Inspection:**
  - Inspected all `firebase` imports across `apps/web/src/`: the frontend exclusively imports **`firebase/app`** (`initializeApp`, `getApps`, `getApp`) and **`firebase/auth`** (`getAuth`, token helpers in `apps/web/src/lib/firebase.ts` and `auth.ts`).
  - `@firebase/firestore`, `@firebase/database`, `@firebase/functions`, `@firebase/storage`, and `@grpc/grpc-js` are **NOT imported or initialized in application code**; server-side Node `undici` WebSocket/Agent SSR/Fetch vectors and gRPC server certificate checks (`GHSA-m9gg-hp2v-232j`) are unexercised in SiteSecura's client-only Firebase Auth usage.
- **Residual Risk & Roadmap:** **LOW RUNTIME EXPOSURE / PLANNED POST-RELEASE UPGRADE.** Schedule `firebase 10.14.1 -> 13.x` alongside the Next.js upgrade.

---

## 4. Python Backend Dependency Review (`apps/api/requirements.txt`)

- Inspected `apps/api/requirements.txt` (`24` minimum-pinned packages: `fastapi>=0.110.0`, `uvicorn[standard]>=0.28.0`, `pydantic>=2.6.0`, `sqlalchemy>=2.0.28`, `asyncpg>=0.29.0`, `psycopg2-binary>=2.9.9`, `alembic>=1.13.1`, `redis>=5.0.3`, `celery[redis]>=5.3.6`, `httpx>=0.27.0`, `dnspython>=2.6.1`, `razorpay>=2.0.0`, `dodopayments[webhooks]>=1.127.0`, `firebase-admin>=6.5.0`, `resend>=2.50.0`, `python-jose[cryptography]>=3.3.0`, `passlib[bcrypt]>=1.7.4`).
- Production container builds (`infra/Dockerfile.api`, `infra/Dockerfile.worker`) succeeded cleanly against `python:3.12-slim` with `BUILD_API_EXIT=0` and `BUILD_WORKER_EXIT=0`.

---

## 5. Verification Post-Lockfile Update

- `apps/web`: `npm ci` (`EXIT 0`), `npx tsc --noEmit` (`EXIT 0`), `npm run lint` (`EXIT 0`), `npm run build` (`EXIT 0`), `npm audit --omit=dev` (`13` advisories), `tests/frontend_*.test.ts` (**80/80 passed**), Playwright Axe/Responsive/Auth (`/`, `/pricing`, `/features`, `/tools`, `/login`, `/register`: **0 contrast violations, 0 overflows, 0 page errors**).
- Docker: `scanly-web:stage7-rc` built cleanly from updated lockfile (`BUILD_WEB_EXIT=0`).
