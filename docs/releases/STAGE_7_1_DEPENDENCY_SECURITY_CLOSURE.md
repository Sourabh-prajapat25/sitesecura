# Stage 7.1 — Dependency Security Closure & Advisory Reconciliation

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, base `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  
**Policy Constraints Preserved:** No `npm audit fix --force`; no unapproved major upgrades (`next@14.2.35 -> 16.5.3` / `firebase@10.14.1 -> 13.5.1`).

---

## 1. Exact `npm audit --omit=dev` Reconciliation (`16` -> `13` Entries)

Running `npm audit --omit=dev --json` inside `apps/web` confirms:
- **Stage 3/4 Baseline:** `16` production npm vulnerability entries (`2` critical, `7` high, `7` moderate).
- **Stage 7 Lockfile Remediation (`apps/web/package-lock.json`):** Updated `websocket-driver` (`0.7.5 -> 0.8.3`), `websocket-extensions` (`0.1.4 -> 0.3.0`), `source-map-js` (`1.2.1 -> 1.3.0`), and `protobufjs` (`7.6.5 -> 7.6.6`), eliminating `3` entries (`1` critical, `1` high, `1` moderate).
- **Current Stage 7.1 Production Audit Count (Verified on Host & Inside Linux Alpine Docker Build):**
  - **`13` npm package vulnerability entries:** **`1` critical, `6` high, `6` moderate** (`0` low/info metadata rollup).
  - Those `13` package entries aggregate **`53` direct GHSA advisory records across `4` root vulnerable packages + `9` Firebase rollup package entries**:

| Package (`package-lock.json` Version) | npm Entry Severity | Direct GHSAs Breakdown | Fix Status / Registry Reality |
|---|---|---|---|
| `next@14.2.35` (direct dependency) | **1 Critical** | **`26` GHSAs** (`3` Critical, `9` High, `12` Moderate, `2` Low) | No patched `14.x` exists on npm (`14.2.35` is final `14.x` release; fixes start in `15.0.8..15.5.28+` & `16.x`). |
| `postcss@8.4.31` (nested under `next`) | **1 High** | **`4` GHSAs** (`2` High, `2` Moderate) | Pinned inside `next@14.2.35`; requires Next.js upgrade. |
| `@grpc/grpc-js@1.9.16` (via `firebase@10.14.1`) | **1 High** | **`2` GHSAs** (`1` High `GHSA-m9gg-hp2v-232j`, `1` Low `GHSA-f596-whhp-79r4`) | Transitive via `@firebase/firestore@4.7.3`; requires `firebase@13.5.1`. |
| `undici@6.19.7` (via `firebase@10.14.1`) | **1 High** | **`21` GHSAs** (`7` High, `10` Moderate, `4` Low) | Exact pin `"undici": "6.19.7"` inside `@firebase/firestore@4.7.3`, `@firebase/functions@0.11.8`, `@firebase/storage@0.13.2`. |
| Firebase rollup entries (`firebase`, `@firebase/firestore`, `-compat`, `auth`, `-compat`, `functions`, `-compat`, `storage`, `-compat`) | **3 High + 6 Moderate (`9` entries)** | Rollups of `@grpc/grpc-js` & `undici` | **`11` of `13` npm entries (`2` root + `9` rollups)** originate inside `firebase@10.14.1` (`10.14.1` is latest `10.x` on npm). |

---

## 2. Critical & High Advisory Exposure Analysis

### A. Next.js `14.2.35` (`3` Critical + `9` High + `12` Moderate + `2` Low)
1. **`GHSA-p293-qw3h-jr36` (Critical, `>=13.4.0 <15.5.24` — Windows-hosted RCE):** Not applicable to production Linux container runtime (`node:22-alpine` inside `infra/Dockerfile.web`).
2. **`GHSA-2xp9-vwfh-vxw4` (Critical, `>=10.0.0 <15.5.24` — Image Optimization API AVIF RCE):** **CANNOT BE CONCLUSIVELY RULED OUT.** Verified in `apps/web/next.config.mjs` and built `.next/required-server-files.json` inside `scanly-web:stage7-rc` that `images.unoptimized` is `false`, `images.formats` is `["image/avif", "image/webp"]`, and `remotePatterns` covers `sitesecura.com` and `**.sitesecura.com`.
3. **`GHSA-2464-fhr4-w9xw` (Critical, `>=10.0.0 <=15.5.27` — Image Optimization API SVG RCE):** Partially mitigated by `dangerouslyAllowSVG: false`, though Image Optimization API remains active by default.
4. **Other Features Inspected:** Zero `'use server'` Server Actions exist in `apps/web/src/`; App Router RSC (`/_next/...`), `async rewrites()` (`/api/v1/media/:path*`), and `redirects()` are active behind `infra/nginx.prod.conf` (`client_max_body_size 10M` and rate limiting).

### B. Firebase `10.14.1` (`undici@6.19.7` & `@grpc/grpc-js@1.9.16`)
- Inspected frontend imports: only `firebase/app` and `firebase/auth` are imported client-side in `apps/web/src/lib/firebase.ts` and `auth.ts`. `@firebase/firestore`, `@firebase/functions`, `@firebase/storage`, `@firebase/database`, and `@grpc/grpc-js` are unused at runtime, limiting practical runtime exposure while keeping static lockfile risk open until upgraded to `firebase@13.5.1`.

---

## 3. Gate Determination (Section 4.4 / Section 13)

- Because **Next.js `14.2.35` carries unresolved Critical advisories (`GHSA-2xp9-vwfh-vxw4` AVIF RCE in active Image Optimization config)** with zero patched `14.x` releases and unapproved semver-major upgrade policy, this finding **remains an open Critical release blocker** requiring explicit owner action (upgrade to patched Next.js 15/16, disable Next Image Optimization `unoptimized: true` after evaluating patch coverage, or formally sign risk acceptance).
- **Verdict Impact:** Blocks unconditional `READY FOR COMMIT AND PUSH` -> classified under **`CONDITIONALLY READY — OWNER DECISION REQUIRED`**.
