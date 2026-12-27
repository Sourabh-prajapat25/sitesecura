# Stage 7.2 — Image Optimization Exposure & Mitigation Validation

**Target Advisories:** `GHSA-2xp9-vwfh-vxw4` (Critical AVIF RCE), `GHSA-2464-fhr4-w9xw` (Critical SVG RCE), plus Image Optimizer High/Moderate DoS advisories  
**Modified Files:** `apps/web/next.config.mjs`, `infra/Dockerfile.web`, `infra/nginx.prod.conf`  
**Mitigation Verdict:** **`MITIGATED`** *(proven at build config, Next.js runtime code path, direct container socket, and Nginx proxy)*

---

## 1. Critical Pre-Fix Finding Inside Production Container (`scanly-web:stage7-rc`)

Testing the **pre-fix** `scanly-web:stage7-rc` container directly (`127.0.0.1:13000/_next/image?...`) uncovered two decisive facts:
1. Even after setting `images: { unoptimized: true }` in `apps/web/next.config.mjs` (verified inside `.next/required-server-files.json`), **`infra/Dockerfile.web` lines 43–46 omitted `COPY --from=builder /app/next.config.mjs ./` in the `runner` stage**. Consequently, `next start` loaded default Next.js config (`images.unoptimized: false`, `poweredByHeader: true`) and **still executed `imageOptimizer()`**, returning `200 image/webp` (`5044` bytes) and logging `EACCES: mkdir '/app/.next/cache/images'` + `dangerouslyAllowSVG is disabled`.
2. Installing `sharp` is absent in `scanly-web:stage7-rc` (`sharpExists: false`), and `/og/*` endpoints run cleanly with `export const runtime = "edge"` using `satori` + `resvg.wasm` on Alpine `musl` (`node:22-alpine`).

---

## 2. Implemented Three-Layer Mitigation

1. **`apps/web/next.config.mjs`:** Replaced `images` optimization options (`formats`, `deviceSizes`, `imageSizes`, `remotePatterns`) with explicit `images: { unoptimized: true }`. Verified inside installed `next/dist/server/next-server.js` (`L167–170`): `if (imagesConfig.loader !== "default" || imagesConfig.unoptimized) { await this.render404(req, res); return true; }` aborts `/_next/image` BEFORE parameter validation, fetching, or calling `imageOptimizer()`.
2. **`infra/Dockerfile.web`:** Added `COPY --from=builder /app/next.config.mjs ./` to the `runner` stage so production `next start` loads `next.config.mjs` cleanly (`images.unoptimized: true`, `poweredByHeader: false`, `headers()`, `redirects()`, `rewrites()`).
3. **`infra/nginx.prod.conf`:** Added narrow location block `location ^~ /_next/image { return 404; }` inside the HTTPS server block so Nginx terminates `/_next/image` before reaching `web:3000`, while preserving `/_next/static/*`, `/brand/*`, `/images/*`, `/og/*`, `/api/*`, and `/badges/*`. (`docker-compose.prod.yml` exposes zero host ports on `web`; it is reachable only via internal `scanly_prod_net`).

---

## 3. Before vs. After Live Container & Nginx Endpoint Proof

| Probe Target | Before (`unoptimized: false` / no `next.config.mjs`) | After (`unoptimized: true` + `Dockerfile.web` copy + Nginx rule) | Logs / Behavior Verified |
|---|---|---|---|
| `GET http://127.0.0.1:13000/_next/image?url=%2Fbrand%2Fsitesecura-logo.png&w=256&q=75` (`Accept: image/webp`) | **`200 image/webp` (`5044` B)** | **`404 text/html`** | No `imageOptimizer()`, no `sharp` warning, no `cache/images` mkdir |
| `GET .../_next/image?...` (`Accept: image/avif,image/webp`) | **`200 image/webp` (`5044` B)** | **`404 text/html`** | Bypassed at `next-server.js:167` |
| `GET .../_next/image?url=%2Fimages%2Fhome%2Fsitesecura-dashboard-preview.webp&w=1080&q=75` | **`200 image/webp` (`40332` B)** | **`404 text/html`** | Blocked directly on container |
| `GET .../_next/image?url=%2Fbrand%2Fsitesecura-logo.svg&w=256&q=75` | `400` (`dangerouslyAllowSVG` error logged) | **`404 text/html`** | Zero SVG optimizer execution |
| `GET .../_next/image?url=https%3A%2F%2Fevil.invalid%2Fx.png&w=256&q=75` | `400` | **`404 text/html`** | Early `404` prior to host checks |
| `GET .../_next/image` (invalid `w=999`, missing `url`, bare `/_next/image`) | `400` | **`404 text/html`** | Early `404` prior to param validation |
| `GET https://127.0.0.1:18445/_next/image?...` (via `infra/nginx.prod.conf`) | Not reachable cleanly without API upstream | **`404 text/html` (`146` B Nginx)** | Blocked by Nginx edge `location ^~ /_next/image` |
| `GET https://127.0.0.1:18445/brand/sitesecura-logo.png` & `/images/home/sitesecura-dashboard-preview.webp` | `200` | **`200` (`image/png` `17898` B / `image/webp` `167932` B)** | Application images render cleanly (`brokenImages=[]`, `nextImageUrlsFound=[]` in Playwright across all 6 routes) |

**Limitations Documented:**
- Full-image files (PNG/WebP/avatars) are served directly without server-side resizing/transcoding (`unoptimized: true`); two large hero screenshots (`HeroSection.tsx`, `FeaturesDashboardShowcase.tsx`) already used `unoptimized`.
- High/Moderate non-image Next.js `14.2.35` advisories (RSC DoS `GHSA-h25m-26qc-wcjf`, `GHSA-q4gf-8mx6-v5v3`, `GHSA-8h8q-6873-q5fj`, rewrites smuggling `GHSA-ggv3-7p47-pfv8`) are architectural to `14.x` and remain Open High/Moderate until the post-release upgrade sprint (`STAGE_7_2_NEXTJS_UPGRADE_FEASIBILITY.md`).
