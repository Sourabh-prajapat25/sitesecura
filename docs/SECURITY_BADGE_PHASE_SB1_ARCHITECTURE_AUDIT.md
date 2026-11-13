# SITESECURA — PHASE SB-1 ARCHITECTURE & VERIFIED BADGE AUDIT
# Architecture Map, Verification Lifecycle & Production Failure Analysis

**Project:** SiteSecura SaaS Platform  
**Feature:** Verified Security Badge (Public SVG Badge & Public Verification Page)  
**Date:** November 12, 2026  
**Auditor:** Senior Full-Stack Engineer, FastAPI Architect, Next.js Architect & Production Debugging Specialist  
**Target Environment:** Local Repository & Production Diagnostics (`https://sitesecura.com`)  
**Safety Status:** Read-only inspection; zero destructive operations, zero production writes.

---

## 1. ACTUAL FRONTEND FILES

The SiteSecura Verified Security Badge frontend is composed of the following components and pages:

| File Path | Role & Architecture Responsibility |
| :--- | :--- |
| `apps/web/src/app/dashboard/security-badge/page.tsx` | Authenticated customer dashboard page. Fetches customer websites, queries badge eligibility (`api.getBadgeEligibility`), retrieves current verification status (`api.getBadgeStatus`), initiates verification (`api.verifyBadge`), and coordinates revocation modals. |
| `apps/web/src/components/security-badge/BadgePreviewCard.tsx` | Customer dashboard preview component. Displays the dynamic SVG badge preview (`/badges/{token}.svg?style=standard|compact`), generates HTML & Markdown embed code, handles copy-to-clipboard actions, and provides links to the public verification page. |
| `apps/web/src/components/security-badge/BadgeStatusHero.tsx` | Top status hero card in dashboard. Displays current badge state (Verified, Eligible, Ineligible, Expired, Revoked), score comparison, expiration date, and CTA buttons (Verify Now, Re-check Eligibility, Revoke Badge). |
| `apps/web/src/components/security-badge/WebsiteBadgeSelector.tsx` | Domain switcher dropdown for tenants managing multiple websites. |
| `apps/web/src/components/security-badge/BadgeExplanationCard.tsx` | Explains policy criteria, minimum security scores (default: 70), and required defensive checks. |
| `apps/web/src/components/security-badge/RevokeBadgeModal.tsx` | Confirmation dialog for revoking an active verification badge. |
| `apps/web/src/app/verified/[token]/page.tsx` | **Public verification landing page** (Server Component). Displays point-in-time assessment status, domain name, assessment timestamp, validity period, verification tier, and responsible security notice for external visitors. |
| `apps/web/src/lib/api.ts` | Central API client providing `getBadgeEligibility()`, `getBadgeStatus()`, `verifyBadge()`, `revokeBadge()`, and admin policy endpoints via `fetchWithAuth`. |
| `apps/web/src/types/index.ts` | TypeScript interface definitions for `WebsiteBadgeStatus`, `BadgeEligibilityResult`, `SecurityVerificationResponse`, and `PublicVerificationResponse`. |

---

## 2. ACTUAL BACKEND FILES

The backend security badge subsystem is implemented within the FastAPI application:

| File Path | Role & Architecture Responsibility |
| :--- | :--- |
| `apps/api/main.py` | FastAPI application entrypoint. Mounts `badges_router` under `/api/v1` and registers the root dynamic SVG endpoint `@app.get("/badges/{public_token}.svg")`. |
| `apps/api/app/api/v1/badges.py` | FastAPI router for customer lifecycle operations (`/websites/{id}/badge/eligibility`, `/websites/{id}/badge/verify`, `/websites/{id}/badge`) and public endpoints (`/api/v1/public/verified/{public_token}`, `/api/v1/public/badges/{public_token}.svg`). |
| `apps/api/app/models/verification.py` | SQLAlchemy database models: `SecurityBadgePolicy`, `SecurityVerification`, `VerificationStatus` enum, and `generate_public_token()` function. |
| `apps/api/app/schemas/verification.py` | Pydantic validation schemas: `BadgeEligibilityResult`, `SecurityVerificationResponse`, `WebsiteBadgeStatusResponse`, `BadgeRevocationResponse`, and `PublicVerificationResponse`. |
| `apps/api/app/services/badge_verification_service.py` | Coordinates verification snapshot issuance, idempotency checks against candidate scans, URL formatting via `build_badge_urls()`, and revocation status persistence. |
| `apps/api/app/services/badge_eligibility_service.py` | Evaluates deterministic policy requirements against candidate scan findings (score >= 70, no critical findings, authorized domain). |
| `apps/api/app/services/badge_policy_service.py` | Manages `SecurityBadgePolicy` governance, multi-policy safety, and auto-seeding of the default active policy. |
| `apps/api/app/services/public_verification_service.py` | Handles data-minimized verification lookups (`get_public_verification`) and live effective status calculation (`resolve_effective_status`) without background cron dependency. |
| `apps/api/app/services/badge_renderer_service.py` | Dynamic vector SVG generation engine (`render_badge_svg`) supporting `standard` (200x34) and `compact` (130x28) styles with high-contrast, accessible status palettes. |
| `apps/api/alembic/versions/012_verified_badge_foundation.py` | Database migration establishing `security_badge_policies` and `security_verifications` tables and default indexes. |

---

## 3. ACTUAL API ROUTES

| Method | Endpoint Path | Auth Required | Handler Function | Purpose |
| :---: | :--- | :---: | :--- | :--- |
| **GET** | `/api/v1/websites/{id}/badge/eligibility` | Yes (Tenant) | `get_badge_eligibility` | Evaluates website criteria for badge eligibility. |
| **POST** | `/api/v1/websites/{id}/badge/verify` | Yes (Tenant) | `verify_website_badge` | Issues or refreshes active verification badge snapshot. |
| **GET** | `/api/v1/websites/{id}/badge` | Yes (Tenant) | `get_website_badge_status` | Retrieves current verification status, URLs, and snippets. |
| **DELETE**| `/api/v1/websites/{id}/badge` | Yes (Tenant) | `revoke_website_badge` | Revokes the active verification badge. |
| **GET** | `/api/v1/public/verified/{public_token}` | **No (Public)**| `get_public_verification_data` | Public JSON endpoint providing minimized verification metadata. |
| **GET** | `/api/v1/public/badges/{public_token}.svg` | **No (Public)**| `get_public_badge_svg` | Public dynamic SVG endpoint (nested under `/api/v1/public`). |
| **GET** | `/badges/{public_token}.svg` | **No (Public)**| `get_root_badge_svg` | Public dynamic SVG root endpoint in `main.py` for embed codes. |
| **GET** | `/admin/badges/policy` | Yes (Admin) | `get_badge_policy` | Administrative endpoint to view active policy governance. |
| **PATCH**| `/admin/badges/policy` | Yes (Admin) | `update_badge_policy` | Administrative endpoint to update policy thresholds. |

---

## 4. DATABASE MODELS AND RELEVANT FIELDS

### 4.1 Table: `security_badge_policies`
- `id` (UUID, Primary Key)
- `name` (VARCHAR(100), default 'default')
- `is_active` (BOOLEAN, default True, indexed)
- `minimum_score` (INTEGER, default 70)
- `maximum_scan_age_days` (INTEGER, default 30)
- `verification_validity_days` (INTEGER, default 30)
- `disallow_critical_findings` (BOOLEAN, default True)
- `disallow_high_findings` (BOOLEAN, default False)
- `require_successful_scan` (BOOLEAN, default True)
- `require_authorized_website` (BOOLEAN, default True)
- `require_monitoring` (BOOLEAN, default False)
- `created_at` / `updated_at` (TIMESTAMPTZ)

### 4.2 Table: `security_verifications`
- `id` (UUID, Primary Key)
- `website_id` (UUID, ForeignKey `websites.id` ON DELETE CASCADE, indexed)
- `scan_id` (UUID, ForeignKey `scans.id` ON DELETE CASCADE, indexed)
- `policy_id` (UUID, ForeignKey `security_badge_policies.id` ON DELETE SET NULL, nullable, indexed)
- `status` (VARCHAR(50), default 'eligible', indexed: 'eligible', 'verified', 'ineligible', 'expired', 'revoked')
- `public_token` (VARCHAR(64), unique, indexed, default `generate_public_token`)
- `score` (INTEGER, snapshot score at verification time)
- `risk_level` (VARCHAR(50), snapshot risk level)
- `verified_at` (TIMESTAMPTZ, timestamp of issuance)
- `expires_at` (TIMESTAMPTZ, indexed, timestamp when validity lapses)
- `eligibility_reason` (JSON, snapshot of evaluation reasons and criteria checks)
- `monitoring_enabled` (BOOLEAN, snapshot of continuous monitoring state)
- `badge_settings` (JSON, styling configuration e.g. style/theme)
- `created_at` / `updated_at` (TIMESTAMPTZ)
- Composite Index: `ix_verifications_website_status` on `(website_id, status)`

---

## 5. TOKEN LIFECYCLE

```
[Candidate Scan Completed] (score >= 70, no criticals)
         │
         ▼
[Owner clicks "Verify Now"]
         │
         ▼
[POST /api/v1/websites/{id}/badge/verify]
         │
         ├──> Validate tenant ownership & eligibility
         ├──> Check idempotency for existing active verification
         ├──> Generate token via secrets.token_urlsafe(32) [256-bit entropy]
         ├──> Collision check loop (up to 5 attempts against DB)
         ├──> Insert SecurityVerification record (status='verified', expires_at = now + 30d)
         ├──> Record audit event 'BADGE_VERIFIED'
         └──> Commit transaction to PostgreSQL
         │
         ▼
[Token is Immutable & Publicly Accessible]
         │
         ├───> Public SVG: /badges/{public_token}.svg?style=standard
         └───> Public Page: /verified/{public_token}
```

---

## 6. PUBLIC ENDPOINT ARCHITECTURE

Public verification endpoints are designed for high throughput, data minimization, and third-party embedding:
1. **Public Verification JSON API:** `/api/v1/public/verified/{public_token}`
   - Rate limited to 60 requests/minute per client IP.
   - CORS header: `Access-Control-Allow-Origin: *`.
   - Never exposes tenant user IDs, scan IDs, raw vulnerability findings, or server architecture details.
   - Returns domain, status (`verified`, `expired`, `revoked`), timestamps, and responsible security notice.
2. **Dynamic SVG Badge Endpoint:** `/badges/{public_token}.svg` and `/api/v1/public/badges/{public_token}.svg`
   - Content-Type: `image/svg+xml`.
   - Rate limited to 300 requests/minute per client IP.
   - Cache-Control: `public, max-age=300, s-maxage=300, stale-while-revalidate=60` for active badges; `max-age=30` for not_found/unverified.
   - Content-Security-Policy: `default-src 'none'; style-src 'unsafe-inline'`.

---

## 7. PRODUCTION ROUTING ARCHITECTURE (ROOT CAUSE OF FAILURES)

In the production deployment (`docker-compose.prod.yml` and `infra/nginx.prod.conf`), traffic arrives at Nginx on port 443:

```
                                [Internet Visitor]
                                         │
                                         ▼
                            [Nginx on Port 443 (Reverse Proxy)]
                                         │
               ┌─────────────────────────┴─────────────────────────┐
               │                                                   │
     location /api/                                        location /
               │                                                   │
               ▼                                                   ▼
     [api:8000 (FastAPI)]                                [web:3000 (Next.js)]
```

### The Architecture Flaw:
1. **Nginx Rule:** In `infra/nginx.prod.conf`:
   - `location /api/` forwards to `api:8000`.
   - `location /` forwards to `web:3000`.
   - **There is NO rule for `location /badges/` in Nginx!**
   - Therefore, any request to `https://sitesecura.com/badges/{token}.svg` is forwarded by Nginx to **Next.js (`web:3000`)**, NOT FastAPI!
   - Next.js has no route or rewrite for `/badges/...`, so Next.js returns an HTML 404 page!
   - Result: `<img src="/badges/..." />` receives an HTML 404, fails image decoding, and displays a **broken image**!

2. **Next.js Server-Side Data Fetching Flaw:** In `apps/web/src/app/verified/[token]/page.tsx`:
   - `PublicVerificationPage` is a Next.js Server Component running in Node.js inside container `web:3000`.
   - In production, `NEXT_PUBLIC_API_URL` is set to `/api/v1` (a relative path).
   - In Node.js, `fetch('/api/v1/public/verified/' + token)` **throws `TypeError: Failed to parse URL from /api/v1/...`** because Node.js requires an absolute URL with protocol and host!
   - The code catches this error silently (`catch { return null; }`) and falls back to `data = null`.
   - The page interprets `data = null` as `status = "not_found"`.
   - Result: The page displays **"Verification Record Not Found"** even when the token is 100% valid in PostgreSQL!

3. **Embed Code Relative URL Flaw:** In `BadgePreviewCard.tsx`:
   - `rawApiBase.replace(/\/api\/v1\/?$/, "")` evaluates to `""` when `rawApiBase` is `"/api/v1"`.
   - The generated embed snippet uses `<img src="/badges/TOKEN.svg?style=standard" />` instead of an absolute canonical HTTPS URL.
   - When a third-party website embeds this code, the visitor's browser attempts to load the image from the third-party's own domain, breaking the badge completely.

---

## 8. LOCAL VERSUS PRODUCTION DIFFERENCES DISCOVERED

| Dimension | Local Development Environment | Live Production Environment (`sitesecura.com`) | Failure Impact |
| :--- | :--- | :--- | :--- |
| **API Base URL** | `http://localhost:8000/api/v1` (Absolute) | `/api/v1` (Relative) | Next.js Node.js SSR `fetch` throws `TypeError` on relative URL, causing "Record Not Found". |
| **Backend Origin** | `http://localhost:8000` | `""` (Empty string) | Resolves badge image src to relative `/badges/...`, breaking third-party embeds. |
| **Nginx Routing** | Not present; browser connects directly to `localhost:8000` | Nginx proxies only `/api/` to FastAPI; `/badges/` goes to Next.js | Requests to `https://sitesecura.com/badges/...` hit Next.js and return 404 HTML, causing broken badge image. |
| **Server-to-API Network** | Both processes share localhost loopback | Containers communicate over Docker bridge `scanly_prod_net` | Server component needs either `http://api:8000/api/v1` (internal) or canonical `https://sitesecura.com/api/v1`. |
