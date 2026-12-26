# Final Release Regression Report (Stage 7.2 Closure)

**Historical Snapshot Preserved:** `docs/releases/STAGE_7_1_FINAL_RELEASE_REGRESSION_REPORT.md`  
**Authoritative Stage 7.2 Details:** See [STAGE_7_2_FINAL_REGRESSION_REPORT.md](file:///D:/Sitesecura/scanly-rc-2026-12/docs/releases/STAGE_7_2_FINAL_REGRESSION_REPORT.md)

| Verification Stream | Final Stage 7.2 Outcome |
|---|---|
| **Frontend Build (`npm ci`, `tsc`, `eslint`, `next build`)** | **PASS (`EXIT 0`)** |
| **Frontend TSX Suites (`12` files)** | **80 passed, 0 failed, 0 skipped (`TSX_EXIT=0`)** |
| **Playwright Axe Contrast, Images & 54 Responsive Checks** | **0 contrast violations (`6/6` routes, `h1=1`), 0 broken images, 0 `/_next/image` URLs, 0 overflows (`54/54`), visible Tab focus, reduced-motion PASS, 0 `pageerror`s** |
| **Direct Container (`:13000`) & Nginx Proxy (`:18445`) `/_next/image`** | **ALL `/_next/image` probes return `404`**; zero `imageOptimizer`/`cache/images`/SVG logs; static assets `200`; `301` redirect; `403` `/.env` & `/storage/`; single `DENY` headers; `0` `X-Powered-By` |
| **Packaging & Migrations** | `pip check` `0`; `compileall` `0`; Alembic PG16 `001 -> 031_featured_badges (head)` PASS |
| **Backend Wave 1 + Batches A, B, C, D (Normal & Reverse), E** | **Wave 1 (`177/177`), Batch A (`165/165`), Batch B (`48/48`), Batch C (`207/207`), Batch D Normal (`56/56`), Batch D Reverse (`56/56`), 3x CMS (`6/6`), Batch E (`25 passed, 1 skipped` — `MR7:790` Windows Redis binary absent)** |
| **PG16 Concurrency & Isolated Infra** | **PG16 Matrix (`9/9`, `0` deadlocks), `EMAIL7` (`7/7`), `MR21` (`4/4`), `PAY7` (`5/5`), `PAY1` (`1/1`), `PHASE1Q` (`7/7`), `CHECK1` (`10/10` CLI), `MR10` (`7/7`)** |
| **Firebase Local Credential Suite** | `test_phase1k_firebase_auth.py`: **9 passed, 4 failed** (`BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`) |
