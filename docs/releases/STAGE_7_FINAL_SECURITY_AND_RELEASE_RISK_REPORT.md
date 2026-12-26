# SiteSecura Stage 7 — Final Security & Release Risk Report

**Stage:** Stage 7 — Final Security, Accessibility & Production Risk Remediation  
**Release Candidate Workspace:** `D:\Sitesecura\scanly-rc-2026-12`  
**Branch / Base HEAD / Alembic Head:** `release/sitesecura-consolidated-2026-12` / `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d` / `031_featured_badges`  
**Protected Source Workspace:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, `SRC_UALL=1174`) — Strictly Read-Only (`0` source modifications)

---

## 1. Release Gate Decision

**DECISION: `CONDITIONALLY READY`** (matching technical local RC readiness while strictly gated on external/owner pre-deploy steps below)

- **`BLK-001` (Dodo Payments):** **`OUT OF SCOPE`** — excluded by policy (`ENABLE_DODO=false` preserved; zero billing-provider or pricing edits made).
- **Stage 4 + Stage 6 + Stage 7 Source Integration:** **`AWAITING OWNER APPROVAL`** — `D:\Sitesecura\scanly` remains completely untouched.
- **Firebase & Live Environment Config:** **`PENDING OWNER VERIFICATION`** — secrets and Firebase project IDs must be verified on the target host prior to build/launch.
- **Production TLS Termination & Edge Domain Routing:** **`PRODUCTION TLS TERMINATION NOT VERIFIED`** — verified locally only via ephemeral self-signed cert in an isolated smoke test (`nginx -t` + proxy headers OK).

---

## 2. Workstream Outcomes Summary

| Workstream | Outcome | Key Evidence |
|---|---|---|
| **A. Accessibility & Responsive UI** | **PASS (Remediated)** | Fixed 21 initial failing nodes on `/features` (10) & `/tools` (11) plus `4.46:1` pill in `DashboardShowcase.tsx`; post-fix Axe `color-contrast` = **0 + 0 + 0 + 0**, 27 viewport checks = **0 overflows**, keyboard focus + reduced motion PASS |
| **B. Dependency Security Audit** | **PASS (Within Policy Constraints)** | Safe non-breaking `npm audit fix --omit=dev` updated `websocket-driver` (`0.7.5 -> 0.8.3`), `websocket-extensions` (`0.1.4 -> 0.3.0`), `source-map-js` (`1.2.1 -> 1.3.0`), `protobufjs` (`7.6.5 -> 7.6.6`), reducing prod advisories from **16 (2C/7H/7M)** to **13 (1C/6H/6M)** across both host & Docker; remaining `next@14.2.35` & `firebase@10.14.1` require semver-major upgrades (`next@16` / `firebase@13`) intentionally deferred post-launch |
| **C. PostgreSQL 16 Concurrency Review** | **PASS (Verified)** | Reviewed `monitoring_incident_service.py` + `monitoring_service.py`; passed 9/9 PG16 concurrency stress matrix scenarios (`multiprocessing.Barrier(6)`, **0 deadlocks**), `CHECK1` (10/10), `EMAIL7` (7/7), `PAY7` (5/5), `MR21` (4/4), `PAY1` (1/1), `Phase1Q` (7/7) |
| **D. Firebase & Production Configuration** | **`PENDING OWNER VERIFICATION`** | Flagged default `scanly-user` in `config.py` vs `sitesecura-prod` in `.env.production.example`, build-time `NEXT_PUBLIC_FIREBASE_*` requirement in `Dockerfile.web`, and fail-closed `./secrets` mount note; 4 tests in `test_phase1k_firebase_auth.py` fail by design in secret-free RC worktree |
| **E / G. Nginx, TLS & Container Security** | **PASS Locally / `PRODUCTION TLS TERMINATION NOT VERIFIED`** | Built `scanly-web:stage7-rc` (`1.12GB`, `nextjs`), `scanly-api:stage7-rc` (`1.03GB`, `scanly`), `scanly-worker:stage7-rc` (`1.03GB`, `scanly`); `:stage6-rc` tags intact; `0` baked secrets; `nginx -t`, `301` redirect, proxy & `403` blocks verified ephemerally |
| **F. Application Security & Regressions** | **PASS** | Fast security gate (`87/87` passed), `email17` (`5/5`), `mr10` (`7/7`), Batch 1 (`466` passed / `8` explained by `email17`/`mr10`/`test_phase1k` / `2` skipped), frontend `tsc` + `lint` + `build` + **80/80** TSX tests + Playwright auth smoke PASS |

---

## 3. Consolidated Risk Register

| Risk ID | Severity | Description & Evidence | Mitigation / Owner Action |
|---|---|---|---|
| **RSK-001** | High (Deferred) | `next@14.2.35` remains exposed to `next <=16.3.0-preview.10` & nested `postcss@8.4.31` advisories (1 critical + 1 high) because no `14.2.36+` exists; mitigated partially by 0 `'use server'` actions, Linux containers, static `next/image`, and Nginx proxy bounds | Schedule dedicated **Next.js 14 -> 15/16 + Firebase 10 -> 13** upgrade sprint immediately post-launch |
| **RSK-002** | High (Operational) | `config.py` defaults (`scanly-user`) differ from `.env.production.example` (`sitesecura-prod`), and `validate_production_configuration()` only checks non-empty `FIREBASE_PROJECT_ID` | Owner verifies uniform Firebase project ID across `.env.production`, `.env` build args for `web`, and service account JSON (`PENDING OWNER VERIFICATION`) |
| **RSK-003** | Medium | Live production TLS certs (`/etc/nginx/ssl/live/sitesecura.com/*`) and Cloudflare `Full (strict)` termination are not verifiable offline | Verify live HTTPS/HSTS/Certbot renewal and Cloudflare edge behavior on deployment (`PRODUCTION TLS TERMINATION NOT VERIFIED`) |
| **RSK-004** | Low | `firebase@10.14.1` carries 11 transitive npm advisories (`undici`, `@grpc/grpc-js`), though app imports only `firebase/app` & `firebase/auth` | Upgrade cleanly to `firebase@13.x` alongside Next.js major upgrade |
| **RSK-005** | Low | Proxied Next.js `/` response emits `X-Powered-By: Next.js` and `X-Frame-Options: SAMEORIGIN` before Nginx headers | Consider setting `poweredByHeader: false` in `apps/web/next.config.mjs` in a future maintenance release |
| **RSK-006** | Info / Process | Stage 4 (`9` files), Stage 6 (`4` files), and Stage 7 (`8` code/lockfile files) changes reside exclusively in `D:\Sitesecura\scanly-rc-2026-12` | Review and integrate into `D:\Sitesecura\scanly` only after owner sign-off (`AWAITING OWNER APPROVAL`) |
