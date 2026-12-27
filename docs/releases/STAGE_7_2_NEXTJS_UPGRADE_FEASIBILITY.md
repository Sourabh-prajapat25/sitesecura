# Stage 7.2 — Next.js Framework Upgrade Feasibility Analysis

**Current Stack:** `next@14.2.35`, `react@18.3.1`, `react-dom@18.3.1`, `firebase@10.14.1`, `typescript@5.9.3`, `eslint@8.57.1`  
**Registry Options Checked (`npm view`):** `next@15.5.31` (`backport` tag) and `next@16.5.3` (`latest` tag).

---

## 1. Peer & Ecosystem Compatibility Evidence

- `npm view next@15.5.31 peerDependencies`: `react: "^18.2.0 || ^19.0.0"`, `react-dom: "^18.2.0 || ^19.0.0"`.
- `npm view next@16.5.3 peerDependencies`: `react: "^18.2.0 || ^19.0.0"`, `react-dom: "^18.2.0 || ^19.0.0"`.
- `firebase@13.5.1` has zero peer dependency on `next` or `react`; **Firebase upgrades (`10.14.1 -> 13.5.1`) and Next.js upgrades (`14.2.35 -> 15.x/16.x`) are independent** and should not be bundled blindly into one unvalidated commit.

---

## 2. Option Comparison Matrix

| Option | Security Impact | Breaking-Change Risk | Work Required | Recommendation |
|---|---|---|---|---|
| **Option A: Retain `next@14.2.35` with verified `/_next/image` mitigation (`unoptimized: true` + `Dockerfile.web` `next.config.mjs` copy + Nginx `404`)** | **Eliminates all 3 Critical Next.js advisories** (`GHSA-2xp9-vwfh-vxw4` Mitigated, `GHSA-2464-fhr4-w9xw` Mitigated/Unexposed, `GHSA-p293-qw3h-jr36` Linux Inapplicable) and image DoS advisories; leaves **High/Moderate RSC & rewrite advisories open** behind Nginx `10M` body/rate limits. | **Low** (zero React/App Router API changes; Playwright & `80/80` TSX pass). | Complete & verified in Stage 7.2. | **Viable controlled release baseline** if owner accepts residual High/Moderate non-critical RSC/rewrite advisories short-term; **does NOT require React 19**. |
| **Option B: Upgrade Next.js `14.2.35 -> 15.5.31` (keeping React `18.3.1` & Firebase `10.14.1`)** | Resolves **all `26` Next.js advisories + `postcss` (`30` GHSAs)** cleanly upstream without breaking `firebase@10` or `react@18`. | **Moderate** (`cookies()`/`headers()`/`params`/`searchParams` async migration, default `fetch` / `GET` caching opt-in changes, `eslint-config-next@15`, TypeScript/metadata type changes across `app/blog`, `app/og/*`, `app/dashboard/*`). | Dedicated migration branch + codemod + full Playwright/E2E & Docker validation. | **Recommended next planned sprint** immediately post-release (cleanest full Next.js patch target without React 19 churn). |
| **Option C: Upgrade Next.js `14.2.35 -> 16.5.3` (+ optional `react@19` / `eslint@10`)** | Resolves all `30` Next/PostCSS GHSAs. | **Higher** (Next 15 + Next 16 breaking changes combined, Turbopack/middleware proxy shifts, possible `eslint@8 -> 10` & third-party React 18 UI compatibility churn). | Multi-sprint migration + broad UI/auth QA. | **Defer** until after Next.js 15 baseline unless adopting React 19 explicitly. |
