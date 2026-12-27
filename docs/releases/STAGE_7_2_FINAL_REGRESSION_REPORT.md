# Stage 7.2 — Final Regression Report

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, Alembic `031_featured_badges (head)`)  
**Source Workspace:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, `1174` dirty entries — completely untouched)

---

## 1. Frontend Build, Accessibility & Image Verification (Post-Final-Edit)

| Check | Scope / Command | Outcome | Notes |
|---|---|---|---|
| **Install & Compile** | `npm ci` ; `npx tsc --noEmit` ; `npm run lint` ; `npm run build` (`NEXT_PUBLIC_SITE_URL=https://sitesecura.com`) | **PASS (`EXIT 0` each)** | `561` packages installed; `0` TS errors; pre-existing hook/`<img>` warnings only |
| **Frontend TSX Suites** | All `12` `tests/frontend_*.test.ts` (with `NEXT_PUBLIC_SITE_URL` unset) | **80 passed, 0 failed, 0 skipped (`TSX_EXIT=0`)** | Verified clean post-edit |
| **Playwright Axe & Images** | `/`, `/pricing`, `/features`, `/tools`, `/login`, `/register` (`s72_pw_verify.mjs`) | **6/6 routes `h1=1`, `contrastViolations=0`, `brokenImages=[]`, `nextImageUrlsFound=[]`, `pageErrors=[]`** | Also verified host direct `/_next/image?...` returns `404` |
| **Responsive Viewports** | `9` widths (`320..1440`) × `6` routes = **`54` viewport checks** | **0 horizontal overflows (`overflows=[]`)** | Visible `Tab` focus ring (`rgb(8, 102, 233) 0px 0px 0px 2px`) + `prefers-reduced-motion: reduce` PASS |

---

## 2. Container Image, Mitigation & Nginx Verification (Post-Final-Edit)

- Rebuilt `scanly-web:stage7-rc` (`6b1047d85a91`, `1.12GB`, `USER nextjs`) with `COPY --from=builder /app/next.config.mjs ./` (`infra/Dockerfile.web`); preserved `scanly-api:stage7-rc` (`f47a764bb08c`), `scanly-worker:stage7-rc` (`4a01fa42c259`), and `:stage6-rc` tags (`45ec07761b63`, `e2f78b3e3c96`, `9efdfcb11c07`).
- Confirmed inside container: `nodeVersion: v22.24.0`, `nextPkgVersion: 14.2.35`, `sharpExists: false`, `required-server-files.json` `images: {"unoptimized":true,"remotePatterns":[],...}`.
- Direct `scanly-web:stage7-rc` (`127.0.0.1:13000`): all 8 `/_next/image` probes (PNG, AVIF `Accept`, WebP, SVG, disallowed host, invalid width, missing URL, bare path) returned **`404`**; container logs contained **zero** `imageOptimizer`, `sharp-missing`, `dangerouslyAllowSVG`, or `/app/.next/cache/images` errors; `/` (`200`), `/brand/sitesecura-logo.png` (`200`), `/images/home/sitesecura-dashboard-preview.webp` (`200`).
- Nginx (`infra/nginx.prod.conf`): `nginx -t` PASS, `docker compose -f docker-compose.prod.yml --env-file .env.production.example config --quiet` `EXIT=0`, HTTP `/` -> `301`, `/nginx-health` -> `200`, HTTPS `/` & `/api/v1/health` -> `200` (single authoritative `DENY`/security headers, zero `X-Powered-By`), `/.env` & `/storage/test.pdf` -> `403`, `/_next/image?...` -> **`404`** (`146` B Nginx edge block). Live edge certs remain **`PRODUCTION TLS TERMINATION NOT VERIFIED`**.

---

## 3. Backend, Database, Infrastructure & Packaging (Post-Final-Edit)

| Suite / Check | Result | Notes |
|---|---|---|
| **Packaging & Alembic** | `pip check` `EXIT=0`; `compileall` `EXIT=0`; PG16 `001 -> 031_featured_badges (head)` PASS | Zero schema drift |
| **Wave 1 (`11` fast sec/config/7.1 files)** | **177 passed, 0 failed, 0 skipped** | Clean post-edit run (`213.95s`) |
| **`test_phase1k_firebase_auth.py`** | **9 passed, 4 failed** | **`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`** |
| **Batch A (`7` sec/auth/rbac files)** | **165 passed, 0 failed** | Clean (`124.25s`) |
| **Batch B (`6` email ledger/workflow files)** | **48 passed, 0 failed** | Clean (`104.77s`) |
| **Batch C (`14` payment/billing/badge files)** | **207 passed, 0 failed** | Clean (`302.41s`) |
| **Batch D (`8` docs/cms/brand/social files)** | **56 passed, 0 failed** normal (`27.76s`) & **56 passed, 0 failed** reverse (`30.85s`) | Plus 3 consecutive isolated `test_cms_phase1_performance.py` **`6/6 PASS`** runs (`15.39s`, `15.51s`, `14.67s`) |
| **Batch E (`4` monitoring files w/ PG16 `TEST_POSTGRES_URL`)** | **25 passed, 0 failed, 1 skipped** (`57.50s`) | `test_monitoring_mr7.py:790` skipped: Windows `tools/redis/redis-server.exe` absent |
| **PG16 9-Scenario Stress Matrix** | **9/9 PASS (`MATRIX_EXIT=0`; `DEADLOCKS_BEFORE=0`, `DEADLOCKS_AFTER=0`)** | Verified `FOR UPDATE` + partial unique index |
| **Isolated Infra Suites** | `test_email7_real_infra` (**7/7**, `58.78s`), `test_monitoring_mr21_integration` (**4/4**, `97.89s`), `test_pay7_postgres_redis_celery_e2e` (**5/5**, `62.25s`), `test_pay1_postgres_concurrency` (**1/1**, `11.79s`), `test_phase1q_postgresql_concurrency` (**7/7**, `49.70s`), `test_check1_postgres_concurrency` (**10/10 CLI**, `EXIT=0`), `test_mr10_deploy_rollback_recovery` (**7/7**, `733.88s`) | All temporary PG16/Redis7 containers torn down cleanly (`scanly-postgres` & `scanly-redis` remain up) |
