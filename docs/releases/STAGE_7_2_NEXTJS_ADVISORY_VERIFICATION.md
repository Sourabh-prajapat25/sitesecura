# Stage 7.2 — Independent Next.js Advisory Verification

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`apps/web`)  
**Installed Runtime:** `next@14.2.35` (`node:22-alpine` Node `v22.24.0` in Docker / `v22.20.0` on host)  
**Sources Used:** Fresh `npm audit --omit=dev --json`, npm registry (`npm view`), official Next.js advisories & GitHub Security Advisories, and installed `node_modules/next/dist/server/next-server.js` / `image-optimizer.js`.

---

## 1. Fresh Dependency Audit Summary

Fresh `npm audit --omit=dev --json` reports **`13` npm package vulnerability entries** (`1` critical, `6` high, `6` moderate):
- Direct vulnerable packages (`4` root entries, aggregating **`53` distinct GHSA records**):
  - `next@14.2.35` (direct dep): `1` Critical npm entry -> **`26` GHSAs** (`3` Critical, `9` High, `12` Moderate, `2` Low)
  - `postcss@8.4.31` (nested under `next@14.2.35`): `1` High npm entry -> **`4` GHSAs** (`2` High, `2` Moderate)
  - `undici@6.19.7` (nested under `@firebase/*`): `1` High npm entry -> **`21` GHSAs** (`7` High, `10` Moderate, `4` Low)
  - `@grpc/grpc-js@1.9.16` (nested under `@firebase/firestore@4.7.3`): `1` High npm entry -> **`2` GHSAs** (`1` High, `1` Low)
- Rollup entries (`9` entries — **not independent GHSAs**): `firebase`, `@firebase/firestore`, `@firebase/firestore-compat`, `@firebase/auth`, `@firebase/auth-compat`, `@firebase/functions`, `@firebase/functions-compat`, `@firebase/storage`, `@firebase/storage-compat`.
- Dev-only difference (`npm audit` full `562` packages vs `--omit=dev`): `21` total entries (`8` dev-only from ESLint 8 / glob toolchain not included in production container `node_modules` after `npm prune --omit=dev`).

---

## 2. npm Registry Patch Availability Verification

Verified via `npm view next dist-tags --json` and `npm view next versions --json`:
- Latest `14.x` stable release: **`14.2.35`** (followed only by `14.3.0-canary.83..87`). **Zero patched `14.x` releases exist on npm.**
- Earliest fixed `15.x` / `16.x` releases: **`15.5.24` / `16.3.3`** (AVIF `GHSA-2xp9-vwfh-vxw4` & Windows `GHSA-p293-qw3h-jr36`), **`15.5.28` / `16.4.1`** (SVG `GHSA-2464-fhr4-w9xw` & remaining App Router patches); current registry heads are **`15.5.31`** (`backport` tag) and **`16.5.3`** (`latest` tag).

---

## 3. Critical & High Next.js `14.2.35` Advisory Inventory

| Advisory ID | Severity | Vulnerable Range | Fixed Range | Feature / Mechanism | SiteSecura Production Exposure & Status |
|---|---|---|---|---|---|
| **`GHSA-2xp9-vwfh-vxw4`** | **Critical** (CVSS 9.5) | `>=10.0.0 <15.5.24` | `>=15.5.24` / `>=16.3.3` | `/_next/image` AVIF decoding via `sharp`/`libheif` | **`MITIGATED`** (`images: { unoptimized: true }` in `next.config.mjs` copied to container `/app/next.config.mjs` returns `404` at `next-server.js:167` before `imageOptimizer()`, plus `location ^~ /_next/image { return 404; }` in `nginx.prod.conf`, plus `sharpExists: false`) |
| **`GHSA-2464-fhr4-w9xw`** (`CVE-2026-96889`) | **Critical** (CVSS 9.5) | `>=10.0.0 <=15.5.27` | `>=15.5.28` / `>=16.4.1` | `/_next/image` SVG optimization (`dangerouslyAllowSVG: true`) or `next/og` on **glibc** Linux | **`MITIGATED / NOT EXPOSED`** (`/_next/image` returns `404` at both Nginx and Next; `dangerouslyAllowSVG: false`; `/og/*` routes use `export const runtime = "edge"` with `satori` + `resvg.wasm`, not Node `sharp`/`librsvg`; container uses Alpine `musl`, not glibc) |
| **`GHSA-p293-qw3h-jr36`** (`CVE-2026-75604`) | **Critical** | `>=13.4.0 <15.5.24` | `>=15.5.24` / `>=16.3.3` | Windows-hosted server path traversal / RCE | **`NOT APPLICABLE`** (official advisory confirms Windows-only; production container runs Linux `node:22-alpine`) |
| `GHSA-9g9p-9gw9-jx7f`, `GHSA-3x4c-7xq6-9pq8`, `GHSA-h64f-5h5j-jqjh` | High / Moderate | `>=10.0.0 <15.5.10..16` | `>=15.5.16` | `/_next/image` `remotePatterns` DoS & disk exhaustion | **`MITIGATED`** (`/_next/image` disabled & blocked with `404`) |
| `GHSA-m99w-x7hq-7vfj`, `GHSA-89xv-2m56-2m9x`, `GHSA-p3m5-59mp-jv5r`, `GHSA-4c39-4ccg-62r3`, `GHSA-955p-x3mx-jcvp` | High / Moderate | `>=13.0.0 <=15.5.27` | `>=15.5.28` | Server Actions DoS / SSRF / function disclosure | **`NOT APPLICABLE`** (`0` `'use server'` Server Actions in `apps/web/src/`) |
| `GHSA-36qx-fr4f-26g5` | High | `>=12.2.0 <15.5.16` | `>=15.5.16` | Pages Router i18n Middleware bypass | **`NOT APPLICABLE`** (App Router only; `middlewareKeys: []`; no `i18n` config) |
| `GHSA-h25m-26qc-wcjf`, `GHSA-q4gf-8mx6-v5v3`, `GHSA-8h8q-6873-q5fj` | **High** | `>=13.0.0 <15.5.8..16` | `>=15.5.16` | React Server Components (RSC) request deserialization DoS | **OPEN (High)** — App Router RSC active; bounded partially by Nginx `client_max_body_size 10M`, request timeouts (`15s`), and rate limits; full fix requires Next 15/16 upgrade |
| `GHSA-c4j6-fc7j-m34r`, `GHSA-p9j2-gv94-2wf4` | **High** | `>=12.0.0 <15.5.21` | `>=15.5.21` | WebSocket SSRF / Rewrites SSRF with attacker-controlled destination host | **Mitigated by Config (`Low/Open High`)** — rewrite `/api/v1/media/:path*` uses static server env origin (`localhost:8000`/`api:8000`), never user-controlled hostnames |
| Remaining Next.js Moderate/Low (`GHSA-ggv3-7p47-pfv8`, `GHSA-pc58-hwjq-p385`, `GHSA-3g8h-86w9-wvmq`, `GHSA-ffhc-5mcf-pf4q`, `GHSA-vfv6-92ff-j949`, `GHSA-gx5p-jg67-6x7h`, `GHSA-wfc6-r584-vfw7`, `GHSA-68g3-v927-f742`, `GHSA-4633-3j49-mh5q`) | Moderate / Low | `<=15.5.28` | `>=15.5.29` | Rewrites smuggling, forwarded response confusion, cache poisoning, CSP nonce XSS | **OPEN (Moderate/Low)** — App Router & `rewrites()` active without CSP nonce scripts (`beforeInteractive` unused); full fix requires Next 15/16 upgrade |
| `postcss@8.4.31` (`4` GHSAs: `GHSA-6g55-p6wh-862q`, `GHSA-r28c-9q8g-f849`, `GHSA-qx2v-qp2m-jg93`, `GHSA-fxqj-rqcc-2cmp`) | **High / Moderate** | `<=8.5.22` | `>=8.5.23` (bundled inside Next `15/16`) | Build-time CSS `sourceMappingURL` traversal / stringify XSS | **Build-Time Only (`Low runtime risk`)** — runs only during trusted `next build` in container builder, not on runtime user CSS input |
