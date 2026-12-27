# SiteSecura Complete Production Release — Stage 2 Risk & Blocker Register

**Project:** SiteSecura (`https://sitesecura.com`)  
**Repository:** `D:\Sitesecura\scanly`  
**Branch / HEAD:** `restore/original-homepage-design` @ `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`  
**Audit Date:** 2026-12-25  
**Current Stage:** Stage 2 (Read-Only Classification, Dependency & Risk Audit)

> **Executive Gate Summary:** Production deployment **CANNOT** proceed straight from the dirty working tree until the **`CRITICAL`** and **`HIGH`** operational/configuration items below are resolved in Stage 3 (Git/Release Isolation & Config Verification) and pre-deployment Staging/Backup checks.

---

## Risk Matrix Summary

| ID | Severity | Category | Title | Current Status |
|---|---|---|---|---|
| **R-01** | **CRITICAL** | Payment Configuration vs UX | `ENABLE_DODO=false` vs live USD Dodo checkout claims on `/pricing` | Open Config Decision Required |
| **R-02** | **CRITICAL** | Database / Environment State | Live Production & Local PostgreSQL `alembic current` unverified (`BLOCKED`) | Blocked in Local Read-Only Audit |
| **R-03** | **HIGH** | Credentials / Git History | Legacy Firebase Web API key in `.env.example` at commit `b68fa8a` | Sanitized in Working Tree; History Note |
| **R-04** | **HIGH** | Legal / Partner Compliance | Partner Program Tax/Legal Gates (`D1`–`D9`) & Payout Wording Ambiguity | Pending Founder/Legal Sign-Off |
| **R-05** | **HIGH** | Git Release Hygiene | Dirty `1,134`-path tree mixing `205` release/dependency files with `733` non-release artifacts | Must Isolate Cleanly in Stage 3 |
| **R-06** | **HIGH** | CMS Media & Data Continuity | `MEDIA_ROOT` storage (`storage_media` volume) vs `.dockerignore` excluding `apps/api/storage/` | Requires Pre-Cutover Volume Audit |
| **R-07** | **MEDIUM** | Runtime Secrets & OG/ISR | `BLOG_REVALIDATE_SECRET`, `INTERNAL_API_URL` & `NEXT_PUBLIC_FIREBASE_*` build-args sync | Must Verify in `.env.production` Build |
| **R-08** | **MEDIUM** | Database Migrations | Non-reversible backfill (`017`) & optional `pg_trgm` extension (`030`) | Verify Pre-Dump & `pg_trgm` Index Creation |
| **R-09** | **MEDIUM** | Rollback Operational Safety | Fast image rollback (`scripts/rollback.sh`) requires `last_known_good.meta` & does not downgrade DB | Document Forward-Fix / Dump Restore |
| **R-10** | **MEDIUM** | Celery Beat & Monitoring | Persistent `celerybeat_data` volume & live schedule handoff on upgrade | Monitor Beat Dispatch Post-Deploy |
| **R-11** | **LOW** | Code / Test Hygiene | Orphaned `homepage.css`, `compose.badge-sb14.override.yml`, & skipped conditional tests | Excluded via Manifest; Clean CI Matrix |

---

## Detailed Risk & Blocker Register

### R-01 [`CRITICAL`] — `ENABLE_DODO=false` Configuration Conflict with `/pricing` USD Checkout
- **Evidence:**
  - `.env.example` (`L52`) and `.env.production.example` (`L97`) were edited to `ENABLE_DODO=false` (with comment `# Billing Gateways (STATUS: LIVE PAYMENT DEFERRED — enable providers only after configuring secrets & plan/product IDs)`).
  - `apps/api/app/services/payment_providers/dodo_provider.py` (`L294`) raises `HTTP 503 DODO_DISABLED` on checkout creation whenever `settings.ENABLE_DODO` is false.
  - Meanwhile, `apps/web/src/app/pricing/page.tsx` (`L235`), `apps/web/src/components/pricing/PricingContent.tsx` (`L408`), and JSON-LD `Offer` schemas actively market international USD billing (`$9/$49/$99`) via Dodo Payments.
- **Impact:** If deployed with `ENABLE_DODO=false` (or empty `DODO_PRODUCT_*` / `DODO_API_KEY`), any customer clicking **Get Basic / Pro / Agency** in **USD** receives a `503 DODO_DISABLED` error during checkout (existing Dodo cancellations work safely via `require_enabled=False`).
- **Mitigation / Action Before Prod Cutover:** Owner must explicitly confirm in production `.env.production`: either set `ENABLE_DODO=true` with verified `live_mode` `DODO_API_KEY`, `DODO_WEBHOOK_SECRET`, and all 6 `DODO_PRODUCT_*` IDs, OR confirm deferred USD launch messaging before release.

### R-02 [`CRITICAL`] — Unverified Production & Local Database Schema State (`BLOCKED`)
- **Evidence:**
  - Local PostgreSQL (`127.0.0.1:5432`) and Docker daemon are offline during Stage 2 read-only inspection (`alembic current` cannot run; production VPS was intentionally untouched).
  - Disk migrations span `001_initial_schema` through `030_blog_performance_indexes` (committed at `HEAD`).
- **Impact:** If production PostgreSQL currently sits below revision `030`, deploying the updated API/Worker code without running `alembic upgrade head` (and taking a verified `pg_dump` backup first) risks `UndefinedColumn` / `UndefinedTable` runtime errors on `blog_posts`, `agency_partner_*`, or subscription indexes.
- **Mitigation / Action Before Prod Cutover:** Check live production `alembic current`, take a verified compressed PostgreSQL backup prior to migration (`scripts/deploy.sh`), and run local PG 16 migration + full backend regression before staging/production cutover.

### R-03 [`HIGH`] — Historical Firebase Web API Key Exposed in Git History (`HEAD = b68fa8a`)
- **Evidence:** `git diff .env.example` shows the committed version at `b68fa8a` contains a hardcoded `NEXT_PUBLIC_FIREBASE_API_KEY=AIzaSyDD...`, project ID `scanly-user`, and app ID. The working-tree `.env.example` replaces these with `your_firebase_web_api_key` placeholders.
- **Impact:** While Firebase Web API keys identify public client configuration rather than privileged Firebase Admin private credentials, retaining historical values in public/shared Git commits fails secret hygiene scanners (`trufflehog`/`gitleaks`).
- **Mitigation / Action:** Commit the sanitized `.env.example` in the release, verify Firebase API key HTTP referrer restrictions in Google Cloud Console (`sitesecura.com`), and ensure `.env.production`, `.env.staging`, and `firebase-service-account.json` remain strictly untracked (`.gitignore`).

### R-04 [`HIGH`] — Partner Program Policy, Tax & Legal Gates (`D1`–`D9`) + Payout Wording Ambiguity
- **Evidence:**
  - `apps/api/main.py` already mounts `partners_router` and `partner_portal` endpoints (Alembic `026`–`028` at `HEAD`), and `docs/legal/` holds `6` untracked `PHASE1Q_*` and `PHASE1S_*` review drafts.
  - `docs/deployment/PHASE1S_RELEASE_READINESS.md` classifies Partner Portal readiness as **`PARTIALLY COMPLETE — FOUNDER DECISIONS PENDING`** across `D1`–`D9` (India GST model, TDS 194H/194O, W-8BEN/TRC international tax docs, contracting entity name, multi-org attribution, suspension/clawback rules, and manual payout reveal controls).
  - `SITESECURA_PHASE_6_1_RELEASE_MANIFEST_VERIFICATION_REPORT.md` flagged ambiguous wording in `docs/runbooks/PHASE1S_MANUAL_PARTNER_PAYOUT_SOP.md` and `docs/legal/AGENCY_PARTNER_PROGRAM_TERMS.md` regarding automated payouts.
- **Impact:** Publicly onboarding agency partners or disbursing commissions before CA/legal sign-off on `D1`–`D9` exposes SiteSecura to GST/TDS compliance and contract disputes.
- **Mitigation / Action:** Keep `docs/legal/PHASE1Q_*` & `PHASE1S_*` drafts clearly labeled as pending legal review (or exclude unapproved legal drafts from public routes) and obtain founder sign-off on whether Partner Portal stays gated/manual-only for this release.

### R-05 [`HIGH`] — Dirty Working Tree (`1,134` Paths) & Wrong Active Branch Name (`restore/original-homepage-design`)
- **Evidence:** `git status --short -uall` shows `1,134` paths (`198` modified + `936` untracked after Stage 2 reports), of which only **`247`** paths (`173` `RELEASE` + `32` `DEPENDENCY` + `42` `TEST`) are application/test release files (plus curated `docs/`), while **`733`** files (`472` `EXCLUDE` + `254` `RUNTIME DATA` + `4` `EXPERIMENTAL` + `3` `LOCAL ONLY`) must **not** be committed to `main`.
- **Impact:** Running `git add -A` or merging blindly would pollute Git history with `79` PNG screenshots, `388` root `.md` dumps, `254` binary blog media files, unpublished drafts, and `1,462`-line unused `homepage.css`. Additionally, releasing directly off `restore/original-homepage-design` without reconciling to `main` risks branch drift vs `origin/main`.
- **Mitigation / Action:** In Stage 3, stage strictly by explicit allowlist from `PRODUCTION_RELEASE_MANIFEST.md` (`RELEASE` + `DEPENDENCY` + `TEST` + curated `docs/releases/` & `docs/deployment/`), run `scripts/export_staging_release.py` to prove clean closure, and merge cleanly to `main` per owner approval.

### R-06 [`HIGH`] — Blog Media Volume Continuity vs `.dockerignore` Exclusions
- **Evidence:** `.dockerignore` (`L574`) excludes `apps/api/storage/`, and `docker-compose.prod.yml` mounts `storage_media:/app/storage/media`. Locally there are `319` tracked + `254` untracked files under `storage/media/blog/` and `apps/api/storage/media/blog/`.
- **Impact:** Container builds intentionally contain **zero** `/app/storage/media` files. On a **new** server or fresh Docker volume, existing `blog_posts.featured_media_id` database records would return `404` on `/api/v1/media/...` unless `storage_media` already holds those files on production VPS or is restored via `scripts/restore_media.sh`.
- **Mitigation / Action:** Verify existing production `scanly_storage_media` volume contents & take a pre-deploy media tarball backup before upgrading containers. Never run `scripts/seed_local_blog_only.py` in staging/production.

### R-07 [`MEDIUM`] — Cross-Container `BLOG_REVALIDATE_SECRET`, `INTERNAL_API_URL`, and `NEXT_PUBLIC_*` Build-Args
- **Evidence:**
  - `docker-compose.prod.yml` passes `BLOG_REVALIDATE_SECRET` to `web` (`L301`) and `INTERNAL_API_URL=http://api:8000/api/v1` to `web`.
  - `apps/api/app/api/v1/cms.py` calls `NEXT_REVALIDATE_URL` with header `x-revalidate-secret: settings.BLOG_REVALIDATE_SECRET`.
  - `infra/Dockerfile.web` bakes `NEXT_PUBLIC_*` env vars at `docker build` time (`ARG` -> `ENV`).
- **Impact:** If `BLOG_REVALIDATE_SECRET` differs between `api` and `web` (or is blank), publishing/updating CMS blog posts will not invalidate Next.js ISR cache. If `NEXT_PUBLIC_FIREBASE_*` build-args are omitted during production `docker compose build web`, client Firebase login will remain disabled (`hasFirebaseApiKey === false`).
- **Mitigation / Action:** Ensure `.env.production` defines identical `BLOG_REVALIDATE_SECRET` (>=16 chars), `NEXT_REVALIDATE_URL=http://web:3000/api/revalidate/blog`, and valid `NEXT_PUBLIC_FIREBASE_*` args before `docker compose -f docker-compose.prod.yml build`.

### R-08 [`MEDIUM`] — Conditional `pg_trgm` Extension in Migration `030` & Non-Reversible `017`
- **Evidence:** `030_blog_performance_indexes.py` attempts `CREATE EXTENSION IF NOT EXISTS pg_trgm` inside a savepoint and skips creating GIN trigram indexes (`ix_blog_posts_title_trgm`, `ix_blog_posts_excerpt_trgm`) silently if extension creation fails under a non-superuser role. `017_repair_orphaned_monitoring.py` has a no-op `downgrade()`.
- **Impact:** Non-superuser Postgres DB roles in production could silently miss blog search trigram indexes without throwing an error; downgrade below `017` does not reverse monitoring state normalization.
- **Mitigation / Action:** Verify after `alembic upgrade head` in staging/production that `ix_blog_posts_title_trgm` exists (pre-enable `pg_trgm` as superuser if needed), and rely on pre-migration `pg_dump` rather than `alembic downgrade` for schema rollback.

### R-09 [`MEDIUM`] — Fast Image Rollback Assumes Existing `last_known_good.meta` & Backward-Compatible DB Schema
- **Evidence:** `scripts/rollback.sh` explicitly refuses to guess `:latest` without `${RELEASE_STATE_DIR}/last_known_good.meta` (`/var/lib/scanly/releases`) and intentionally does **not** run `alembic downgrade`.
- **Impact:** If previous deployments were manual (without `scripts/deploy.sh`), `last_known_good.meta` will not exist yet for the first `deploy.sh` run, making automated rollback unavailable until the second `deploy.sh` cutover.
- **Mitigation / Action:** Before cutting over with `scripts/deploy.sh`, capture current running production Docker image tags + `pg_dump` backup manually as the initial recovery baseline.

### R-10 [`MEDIUM`] — Continuous Monitoring Scheduler Handoff (`celerybeat_data`)
- **Evidence:** `docker-compose.yml` adds persistent `celerybeat_data:/var/lib/celery` and `-s /var/lib/celery/beat-schedule`, while `apps/api/app/services/monitoring_service.py` and `apps/api/app/tasks/worker.py` tighten baseline scheduling and watchdog fencing (`next_run_at`, `is_overdue`, stale execution cleanup).
- **Impact:** Upon deploying updated `worker` + `beat`, previously overdue enabled websites may queue monitoring scans promptly on the first Beat tick.
- **Mitigation / Action:** Verify `beat` logs, `worker` queue depth, and `/admin/system` health immediately after cutover (and monitor rate-limit / scan concurrency).

### R-11 [`LOW`] — Stale Root Artifacts, Experimental Files & Conditional Tests
- **Evidence:** `388` root `.md` reports, `5` root `.csv/.txt` files, `79` PNGs under `docs/audits/`, `3` `PHASE_5_ARTICLE_DRAFTS/`, `1` `apps/web/src/app/homepage.css`, `1` `infra/compose.badge-sb14.override.yml`, and conditional skip guards in `tests/test_phase2_monitoring_reliability.py` / `tests/test_email7_real_infra.py`.
- **Impact:** Clutters developer search/IDE context; skips in Redis/PG-gated suites can mask regressions if executed without Docker services running.
- **Mitigation / Action:** Keep excluded per `PRODUCTION_RELEASE_MANIFEST.md` and run full PG 16 + Redis 7 test suites in Stage 3 before any Git tag or deployment.
