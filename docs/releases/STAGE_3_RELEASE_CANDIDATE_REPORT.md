# Stage 3 Release Candidate Report

**Release Candidate ID:** `sitesecura-rc-2026-12`  
**Isolated Worktree:** `D:\Sitesecura\scanly-rc-2026-12`  
**Release Branch:** `release/sitesecura-consolidated-2026-12`  
**Base Git Commit (`HEAD`):** `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`  
**Source Working Tree (`D:\Sitesecura\scanly`):** Branch `restore/original-homepage-design`, `1,158` dirty entries (`202` modified, `956` untracked)  
**Current Alembic Single Head:** `031_featured_badges (head)`  
**Stage 3 Verdict:** **BLOCKED BY ENVIRONMENT** (and `BLK-001` owner decision required before live deployment)

---

## 1. Executive Summary & Dirty-Tree Reconciliation

The source repository `D:\Sitesecura\scanly` accumulated `18` additional modified/untracked files from **Featured On Phases 2–3** (`031_featured_badges`) after Stage 2 (`1,134` entries, Alembic `030_blog_performance_indexes`) and the prior Stage 3 baseline (`1,140` entries):

- **4 newly modified `RELEASE` files:** `apps/api/app/core/config.py`, `apps/api/app/models/__init__.py`, `apps/api/main.py`, `apps/web/src/components/AdminLayout.tsx` (plus 3 modified files already in Stage 2 updated for Featured On: `apps/web/src/app/globals.css`, `apps/web/src/app/page.tsx`, `apps/web/src/lib/api.ts`).
- **12 new `DEPENDENCY` files (application/migration):**
  - `apps/api/alembic/versions/031_featured_badges.py`
  - `apps/api/app/api/v1/featured_badges.py`
  - `apps/api/app/models/featured_badge.py`
  - `apps/api/app/schemas/featured_badge.py`
  - `apps/api/app/services/featured_badge_seed.py`
  - `apps/api/app/services/featured_badge_service.py`
  - `apps/api/app/services/svg_sanitizer.py`
  - `apps/web/src/app/admin/featured-badges/page.tsx`
  - `apps/web/src/app/api/revalidate/featured-badges/route.ts`
  - `apps/web/src/components/FeaturedBadgeGraphic.tsx`
  - `apps/web/src/components/FeaturedOnSection.tsx`
  - `apps/web/src/lib/featured-badges.ts`
- **2 new `TEST` files:** `tests/frontend_featured_badges.test.ts`, `tests/test_featured_badges_api.py`.

All updated and new allowlisted files were copied into the isolated worktree `D:\Sitesecura\scanly-rc-2026-12` and verified **byte-for-byte SHA-256 identical** against `D:\Sitesecura\scanly`.

### Dirty-Tree Arithmetic (`1,158` Total Source Paths)

| Bucket | Count | Notes |
|---|---:|---|
| Copied Base RC Files (`RELEASE`: 177, `DEPENDENCY`: 44, `TEST`: 44, `DOCUMENTATION`: 12) | **277** | Byte-exact SHA-256 match with `D:\Sitesecura\scanly` |
| `STAGE3_DELIVERABLE` reports | **4** | `STAGE_3_{RELEASE_CANDIDATE_REPORT,TEST_AND_BUILD_REPORT,SECURITY_REVIEW,RELEASE_BLOCKERS}.md` |
| Total inventoried entries in `STAGE_3_RELEASE_ALLOWLIST.{json,csv}` `files` | **281** | Complete checksummed manifest |
| Self-referenced allowlist artifacts | **2** | `STAGE_3_RELEASE_ALLOWLIST.json`, `STAGE_3_RELEASE_ALLOWLIST.csv` |
| **Total paths in isolated RC worktree** | **283** | Zero `.env` secrets, `service-account`, `.sqlite3`, or untracked `storage/` |
| Excluded from RC (`AUDIT_SCREENSHOTS_PNG`, `ROOT_AUDIT_ARTIFACTS`, `RUNTIME_MEDIA_OR_REPORTS`, `NON_CANONICAL_DOCUMENTATION`, etc.) | **875** | Left untouched in `D:\Sitesecura\scanly` |
| **Source Working Tree Total** | **1,158** | Exact match (`283 + 875 = 1,158`) |

---

## 2. Dependency Closure & Structural Checks (`D:\Sitesecura\scanly-rc-2026-12`)

- **TypeScript / Asset Closure:** Audited `28` `@/` and relative imports across Featured On components/routes (`page.tsx`, `AdminLayout.tsx`, `admin/featured-badges/page.tsx`, `api/revalidate/featured-badges/route.ts`, `FeaturedBadgeGraphic.tsx`, `FeaturedOnSection.tsx`, `lib/featured-badges.ts`): `UNRESOLVED: []`. All `15` `apps/web/public/og/*-v2.png` assets exist in RC.
- **FastAPI Application & OpenAPI Surface:** `apps.api.main:app` imported cleanly inside RC with `230` OpenAPI paths registered, including all `9` `/api/v1/.../featured-badges` routes (`/api/v1/featured-badges`, `/api/v1/media/featured-badges/{asset_path}`, and `/api/v1/admin/featured-badges*`).
- **Alembic Migration Graph & ORM Schema:** `alembic heads` reports single head `031_featured_badges (head)`. Offline SQL generation `alembic upgrade 030_blog_performance_indexes:031_featured_badges --sql` exited `0` (`8,764` bytes, creates `featured_badges`). SQLAlchemy `Base.metadata.create_all` on SQLite created `49` tables including `featured_badges` (`24` columns). Note: `alembic upgrade head --sql` from `base` stops at `005_add_ai_generations.py` because `005` uses `sa.inspect(bind)` which is unsupported on offline `MockConnection`.
- **Tracked CMS/Seed Media Integrity:** All `315/315` `git ls-files storage` objects are present in `D:\Sitesecura\scanly-rc-2026-12`. A synthetic `tar.gz` backup (`28,269` bytes) extracted cleanly with `315/315` byte-exact matches.
- **Compose & Nginx Configuration:** `docker-compose.prod.yml` and `docker-compose.yml` parse as valid YAML with services `['api', 'beat', 'email_worker', 'nginx', 'postgres', 'redis', 'web', 'worker']`. `infra/nginx.prod.conf` configures Cloudflare `CF-Connecting-IP` CIDR restoration, `server_tokens off`, and `client_max_body_size 10M`.
- **Staging Exporter Gap:** Running `python scripts/export_staging_release.py --output-dir <tmp>` inside `D:\Sitesecura\scanly-rc-2026-12` fails with `FileNotFoundError: Required allowlisted file missing in repository: docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` (`BLK-003`).

---

## 3. Release Verdict & Next Gates

- **Verdict:** **BLOCKED BY ENVIRONMENT** (local Docker Engine `com.docker.service` is stopped and local PostgreSQL 16 `127.0.0.1:5432` and Redis 7 `127.0.0.1:6379` are offline), plus mandatory owner decision on **`BLK-001` (`R-01` Dodo Payments `ENABLE_DODO=false` vs `/pricing` USD)** and **`BLK-004` (historical `HEAD:.env.example` Firebase key hygiene)**.
- **Immediate Gate Before Any Commit/Deploy:**
  1. Owner decision on `BLK-001` (`R-01`).
  2. Start Docker Desktop/Engine, PostgreSQL 16, and Redis 7 and execute full container builds (`docker compose -f docker-compose.prod.yml build`), live PostgreSQL `001 -> 031` migration validation, Celery worker/beat E2E checks, and live Redis/PostgreSQL pytest suites.
  3. Remediate or formally accept `BLK-002`, `BLK-003`, `BLK-004`, and `BLK-005` documented in [STAGE_3_RELEASE_BLOCKERS.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_3_RELEASE_BLOCKERS.md).
