# SiteSecura Complete Production Release — Stage 2 Dependency Audit

**Project:** SiteSecura (`https://sitesecura.com`)  
**Repository:** `D:\Sitesecura\scanly`  
**Branch / HEAD:** `restore/original-homepage-design` @ `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`  
**Audit Scope:** Full-stack cross-layer dependency closure across Frontend (`apps/web`), Backend (`apps/api`), Database & Migrations (`Alembic 001`–`030`), Workers (`Celery` + `Redis`), Static/Dynamic Media & OG Assets, and Docker/Nginx/Environment infrastructure.

---

## 1. Cross-Layer Feature Dependency Graph

```text
  [Next.js Web (apps/web)]
     ├── Auth & RBAC -------> lib/permissions.ts (untracked DEPENDENCY)
     │                    + lib/auth.ts + lib/firebase.ts (SSR null-safe)
     │                    + components/auth/AuthProvider.tsx (membershipRole)
     │                    --> FastAPI /api/v1/auth/{me,sync,profile} (shared.UserResponse)
     │
     ├── Billing & Pricing -> app/pricing/page.tsx + PricingHeroSection.tsx (DEPENDENCY)
     │                    + PricingContent.tsx + lib/constants.ts
     │                    + lib/billingCancel.ts (DEPENDENCY) + app/billing/cancel/page.tsx
     │                    --> FastAPI /api/v1/billing/* -> pricing.py + billing_service.py
     │                    --> payment_providers/{__init__,dodo,razorpay,stripe}_provider.py
     │
     ├── Dashboard UX ------> dashboard/{monitoring,security-badge,team,white-label}/page.tsx
     │                    + components/dashboard/FeatureUpgradePage.tsx (DEPENDENCY)
     │                    + components/dashboard/previews/LockedFeaturePreviews.tsx (DEPENDENCY)
     │                    + app/accept-invite/layout.tsx (DEPENDENCY)
     │                    --> FastAPI monitoring.py / monitoring_service.py / worker.py
     │
     ├── Admin Telemetry ---> app/admin/{page,system/page}.tsx
     │                    + lib/adminDashboard.ts (DEPENDENCY)
     │                    --> FastAPI admin.py + admin_service.py (SQL + Redis/Celery live stats)
     │
     └── SEO, OG & CMS -----> lib/seo.ts
                          ├── Static: 15 public/og/sitesecura-*-v2.png (DEPENDENCY)
                          ├── Dynamic Edge: app/og/{blog,docs,resources}/route.tsx (DEPENDENCY)
                          │   + lib/og/{dynamicOgHelpers,dynamicOgRenderer,logoAsset,publicContentFetch} (DEPENDENCY)
                          │   <-- INTERNAL_API_URL=http://api:8000/api/v1
                          ├── Dynamic Sitemap: app/sitemap-resources.xml/route.ts (force-dynamic)
                          └── CMS Media: cms.py -> MEDIA_ROOT (/app/storage/media volume)
```

---

## 2. Critical Untracked File Dependency Closure (`32` Mandatory `DEPENDENCY` Paths)

Omitting any of the following untracked files during Stage 3 Git staging will break `next build`, break Next.js metadata/OG routes at runtime, or break deployment verification:

### 2.1 Required Untracked `apps/web/src/` Modules (`14` files — Verified via Static Cross-File Graph)

| Untracked Path | Direct Dependents / Consumers (`MODIFIED` Release Files) | Impact if Omitted |
|---|---|---|
| `apps/web/src/lib/permissions.ts` | `AuthProvider.tsx`, `billingCancel.ts`, `dashboard/{alerts,billing,monitoring,reports,settings,team,websites}/page.tsx` (`11` refs) | **TypeScript + Next.js Build Failure** |
| `apps/web/src/lib/billingCancel.ts` | `apps/web/src/app/billing/cancel/page.tsx` | **Build Failure on `/billing/cancel`** |
| `apps/web/src/lib/adminDashboard.ts` | `apps/web/src/app/admin/page.tsx`, `apps/web/src/app/admin/system/page.tsx` | **Build Failure on `/admin` & `/admin/system`** |
| `apps/web/src/components/pricing/PricingHeroSection.tsx` | `apps/web/src/app/pricing/page.tsx` | **Build Failure on `/pricing`** |
| `apps/web/src/components/dashboard/FeatureUpgradePage.tsx` | `LockedFeaturePreview.tsx`, `dashboard/{monitoring,security-badge,team,white-label}/page.tsx` | **Build Failure across 4 dashboard routes** |
| `apps/web/src/components/dashboard/previews/LockedFeaturePreviews.tsx` | `dashboard/{monitoring,security-badge,team,white-label}/page.tsx` | **Build Failure across 4 dashboard routes** |
| `apps/web/src/app/accept-invite/layout.tsx` | Next.js App Router `/accept-invite` metadata (`noindex`); `tests/frontend_seo_phase1.test.ts` | **SEO `noindex` missing + SEO Phase 1 test fails** |
| `apps/web/src/app/og/blog/[slug]/route.tsx` | `apps/web/src/lib/seo.ts` (`buildArticleMetadata`), `tests/browser_social_metadata.spec.ts` | **HTTP 404 on `/og/blog/*` social cards** |
| `apps/web/src/app/og/docs/[category]/[slug]/route.tsx` | `apps/web/src/lib/seo.ts`, `apps/web/src/app/docs/[category]/[slug]/page.tsx` | **HTTP 404 on `/og/docs/*` social cards** |
| `apps/web/src/app/og/resources/[slug]/route.tsx` | `apps/web/src/lib/seo.ts`, `apps/web/src/app/resources/[slug]/page.tsx` | **HTTP 404 on `/og/resources/*` social cards** |
| `apps/web/src/lib/og/dynamicOgHelpers.ts` | All 3 `/og/*/route.tsx`, `docs/[category]/[slug]/page.tsx`, `resources/[slug]/page.tsx`, `dynamicOgRenderer.tsx`, `publicContentFetch.ts` | **Build Failure on `/docs`, `/resources`, `/og/*`** |
| `apps/web/src/lib/og/dynamicOgRenderer.tsx` | All 3 `/og/*/route.tsx` Edge route handlers | **Build Failure on `/og/*`** |
| `apps/web/src/lib/og/logoAsset.ts` | `apps/web/src/lib/og/dynamicOgRenderer.tsx` (embedded base64 logo for Edge runtime) | **Build Failure on `/og/*`** |
| `apps/web/src/lib/og/publicContentFetch.ts` | `og/blog/[slug]/route.tsx`, `og/resources/[slug]/route.tsx` (`INTERNAL_API_URL` resolver) | **Build Failure on blog/resource OG handlers** |

### 2.2 Required Untracked Static OG Images (`15` files under `apps/web/public/og/`)

- Modified `apps/web/src/lib/seo.ts` updates `SOCIAL_OG_IMAGES` across all `15` presets (`default`/`home`, `features`, `tools`, `scanner`, `monitoring`, `aiAdvisor`, `reports`, `pricing`, `partners`, `agency`, `status`, `blog`, `docs`, `company`, `trust`) to point to `/og/sitesecura-*-v2.png`.
- **Verification:** All `15` files exist on disk, share zero corrupt images, and decode cleanly via Pillow as valid **`1200×630` PNG** assets (`stage2_media_og.json`). Legacy `*-og.png` tracked files also remain present for fallback safety.

### 2.3 Required Operational & Packaging Tooling (`3` files under `scripts/`)

- `scripts/backup_media.sh`, `scripts/restore_media.sh`, and `scripts/export_staging_release.py` are imported/validated directly by `tests/test_og6c_staging_release_gate.py` and govern `storage_media` volume backup/restore and allowlisted staging artifact builds.

---

## 3. Confirmed Non-Dependencies (Orphaned / Runtime / Local-Only Verification)

| Path / Set | Reference Audit Result | Safe Disposition |
|---|---|---|
| `apps/web/src/app/homepage.css` (`1,462` lines) | **`0` imports** across `apps/web/src/app/page.tsx`, `globals.css`, and all `apps/web` & `tests/` files (uses abandoned `.ss-home` selectors) | **EXPERIMENTAL / EXCLUDE** — Safe to leave out of release commit |
| `PHASE_5_ARTICLE_DRAFTS/*.md` (`3` files) | **`0` code references**; explicitly excluded in `scripts/export_staging_release.py` (`FORBIDDEN_SUBSTRINGS`) | **EXPERIMENTAL** — Publish via Admin CMS UI/API, not repo |
| `storage/media/blog/2026/{11,12}/*` (`246` files) & `apps/api/storage/media/blog/2026/{09,10}/*.webp` (`8` files) | `apps/api/storage/` is explicitly ignored by `.dockerignore`; containers persist media in Docker named volume `storage_media:/app/storage/media`. `171/246` root media files duplicate tracked hashes across `30` unique hashes; the `8` API WebPs are local derivatives for `seed_local_blog_only.py` | **RUNTIME DATA** — Never commit; sync/backup volumes operationally |
| `scripts/seed_local_blog_only.py` | Explicitly raises `RuntimeError` if DB host is not `localhost`/`127.0.0.1` | **LOCAL ONLY** |
| `apps/web/scripts/generate_og3_images.mjs` | Reads `C:\Windows\Fonts\segoeui.ttf` / `consola.ttf` to regenerate `-v2.png` assets offline | **LOCAL ONLY** |
| `infra/compose.badge-sb14.override.yml` | Historical SB-14 badge local Compose override; blocked in staging export (`compose.badge-`) | **LOCAL ONLY** |

---

## 4. Backend API <-> Database Schema <-> Alembic Lineage Audit

1. **Alembic Lineage (`apps/api/alembic/versions/`):**
   - `30` migration files (`001_initial_schema.py` through `030_blog_performance_indexes.py`), single linear chain, **single head**: `030_blog_performance_indexes`.
   - All `30` Alembic files and all files under `apps/api/app/models/` are **clean/unmodified** relative to `HEAD` (`b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`).
2. **Database Operations & Reversibility Notes (`stage2_alembic_audit.json`):**
   - `017_repair_orphaned_monitoring.py`: Data repair/backfill migration (`downgrade` is a intentional no-op).
   - `027_nullable_partner_business_description.py` & `028_nullable_referral_relationship_description.py`: Nullable `ALTER COLUMN` updates on Partner Portal tables (at `HEAD`).
   - `029_align_subscriptions_billing_indexes.py`: Idempotently adds 3 lookup indexes on `subscriptions` (`provider_customer_id`, `provider_subscription_id`, `razorpay_customer_id`).
   - `030_blog_performance_indexes.py`: Creates `ix_blog_posts_category_id` plus conditional savepoint-guarded PostgreSQL `pg_trgm` GIN indexes on `blog_posts.title` and `blog_posts.excerpt`.
3. **Runtime DB Verification Status:**
   - **Local & Production DB Live Revision:** **`BLOCKED`** during read-only Stage 2 (local PostgreSQL `127.0.0.1:5432` stopped; production VPS untouched). Must check `alembic current` on both environments before Stage 4 cutover.

---

## 5. Pricing & Payment Gateway Dependency Closure

| Domain | Verified Contract Alignment | Configuration Dependency / Nuance |
|---|---|---|
| **Pricing Catalog** | **100% Parity** between `apps/api/app/core/pricing.py` and `apps/web/src/lib/constants.ts`: Free (`$0`/`₹0`), Basic (`$9`/`$90/yr`, `₹799`/`₹7,990/yr`), Pro (`$49`/`$490/yr`, `₹3,999`/`₹39,990/yr`), Agency (`$99`/`$990/yr`, `₹7,999`/`₹79,990/yr`). | INR prices are server-configurable via `PRICE_INR_*` env vars; USD amounts are hardcoded in `pricing.py`. |
| **Entitlements / Quotas** | **100% Parity** between `apps/api/app/core/permissions.py` and `apps/web/src/lib/constants.ts` (`max_websites`: `1/2/10/100`; `max_scans_per_month`: `10/100/500/3,000`; `history_retention_days`: `7/30/90/365`; Deep Scan pages `50/100`; seats `0/0/3/15`). | Enforced server-side via `require_feature` and `monitoring_service.py`. |
| **Provider Routing & Cancellation** | `billing.py`, `billing_service.py`, `dodo_webhook_service.py`, `payment_providers/__init__.py` use `get_cancellation_provider` & `DodoPaymentProvider._get_client(require_enabled=False)` so **existing subscriptions can cancel safely even when `ENABLE_DODO=false`**. | **CONFLICT:** `.env.production.example` & `.env.example` set `ENABLE_DODO=false` while `/pricing` (`pricing/page.tsx`, `PricingContent.tsx`, JSON-LD) advertises active USD checkout via Dodo Payments. |
| **Legacy Stripe Gate** | `billing.py` (`stripe_webhook`), `billing_service.py`, and `stripe_provider.py` fail closed (`503 STRIPE_DISABLED` or `ValueError` in `staging`/`production` if unconfigured). | Matches `ENABLE_STRIPE=false` in `.env.production.example` and `.env.staging.example`. |

---

## 6. Infrastructure, Container Build & Reverse-Proxy Dependencies

1. **Next.js Container (`infra/Dockerfile.web` + `docker-compose.yml` + `docker-compose.prod.yml`):**
   - Upgraded base image to `node:22-alpine` with retry-hardened `npm ci` and `npm prune --omit=dev`.
   - Requires build-time `NEXT_PUBLIC_*` args (`NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_APP_URL`, `NEXT_PUBLIC_SITE_URL`, Firebase web keys). `lib/firebase.ts` and `lib/auth.ts` safely tolerate blank keys during SSR/container CI builds, and `sitemap-resources.xml` uses `force-dynamic` so builds without an active API never bake an empty sitemap.
   - Runtime container needs `INTERNAL_API_URL=http://api:8000/api/v1` (for SSR CMS/blog/resource fetches & `/og/blog/[slug]`, `/og/resources/[slug]`) and matching `BLOG_REVALIDATE_SECRET` with the `api` container (`/api/revalidate/blog`).
2. **Backend / Celery Containers (`docker-compose.yml` + `docker-compose.prod.yml` + `docker-compose.staging.override.yml`):**
   - Requires shared persistent volumes: `storage_reports:/storage/reports`, `storage_media:/app/storage/media`, `redis_data:/data`, `postgres_data:/var/lib/postgresql/data`, and `celerybeat_data:/var/lib/celery`.
   - Staging override uses `!override` on `env_file:` so `.env.production` never bleeds ahead of `.env.staging`, plus `validate_staging_config.py` hash-isolation checks.
3. **Nginx Reverse Proxy (`infra/nginx.conf`, `infra/nginx.prod.conf`, `infra/nginx.staging.conf`):**
   - `infra/nginx.conf` (dev) was updated with `location /badges/ -> api_upstream` (matching `nginx.prod.conf` and `nginx.staging.conf`, which already had `/badges/`).
   - Direct requests to `/storage/` are blocked (`403`); public CMS images must be served through `/api/v1/media/{path:path}` in `cms.py`.
