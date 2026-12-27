# Final Release Blockers & Mandatory Owner Actions Register

**Current Gate Verdict:** **`CONDITIONALLY READY — OWNER DECISION REQUIRED`**  
**Commit & Push Status:** **HELD** *(no Git commit or push performed)*  
**Out-of-Scope Preserved:** **`BLK-001` Dodo Payments** *(untouched by policy)*

---

## 1. Release Blockers & Required Owner Decisions

| ID | Category | Severity | Current Status | Evidence & Exact Impact | Required Owner Action |
|---|---|---|---|---|---|
| **BLK-S71-01** | Frontend Dependencies (`next@14.2.35`) | **CRITICAL** | **OPEN BLOCKER** | `npm audit --omit=dev` shows `13` entries (`53` direct GHSAs + `9` rollups). `next@14.2.35` is affected by `GHSA-2xp9-vwfh-vxw4` (Critical AVIF Image Optimization RCE); `apps/web/next.config.mjs` sets `images.unoptimized=false` & `formats=["image/avif","image/webp"]`. Zero `14.2.36+` patches exist on npm. | **Choose 1 before commit/deploy:** (a) Authorize dedicated **Next.js 15/16 + Firebase 13** upgrade sprint prior to production release, (b) Evaluate setting `images: { unoptimized: true }` alongside Nginx/WAF controls for remaining non-image Next advisories, OR (c) Issue explicit signed risk acceptance for temporary release. |
| **BLK-S71-02** | Firebase Prod Config & Secrets | **HIGH** | **`PENDING OWNER VERIFICATION`** | `config.py` now blocks empty/mismatched `FIREBASE_PROJECT_ID` vs `NEXT_PUBLIC_FIREBASE_PROJECT_ID` and explicit `scanly-prod` vs `scanly-user` `FIREBASE_AUTH_DOMAIN` conflicts, but live `.env.production` & `./firebase-service-account.json` are excluded from RC (`test_phase1k_firebase_auth.py`: `9/13` — `BLOCKED — REAL FIREBASE ENVIRONMENT NOT AVAILABLE`). | On VPS prior to build/up: confirm uniform `FIREBASE_PROJECT_ID` & `FIREBASE_AUTH_DOMAIN` across `.env.production`, `NEXT_PUBLIC_FIREBASE_*` build args (`docker compose build web`), Firebase Console Authorized Domains (`sitesecura.com`), and mount `./secrets/firebase-service-account.json` or supply inline SA creds. |
| **BLK-S71-03** | Production TLS & Edge Routing | **MEDIUM** | **`PRODUCTION TLS TERMINATION NOT VERIFIED`** | `infra/nginx.prod.conf` passed `nginx -t`, `301`, `403`, single `X-Frame-Options: DENY`, and `0` `X-Powered-By` using a disposable self-signed cert only. Real Certbot origin certs (`/etc/nginx/ssl/live/sitesecura.com/*`) & Cloudflare `Full (strict)` are untested offline. | On VPS deployment: provision/verify Let's Encrypt origin certificates, confirm Cloudflare SSL `Full (strict)`, verify live HTTPS headers, HSTS, and Certbot renewal timer. |
| **BLK-S71-04** | Source Integration & Git Commit | **PROCESS** | **`AWAITING OWNER APPROVAL`** | `D:\Sitesecura\scanly` (`1174` entries) remains untouched. RC holds reconciled Stage 4 (`9`), Stage 6 (`4`), Stage 7 (`8`), and Stage 7.1 (`7` code/test files + docs). | Approve integration list in `FINAL_RELEASE_CHANGED_FILES_MANIFEST.json`, resolve `BLK-S71-01`, authorize commit & push on `release/sitesecura-consolidated-2026-12` (and optional cherry-pick/sync to source). |
| **BLK-001** | Dodo Payments Configuration | **POLICY** | **`OUT OF SCOPE`** | `ENABLE_DODO=false` preserved by Stage 4/5/6/7 policy. | Supply authoritative live Dodo credentials & `ENABLE_DODO=true` directly in VPS `.env.production` at deployment time if enabling USD checkout. |

---

## 2. Post-Deploy Production Smoke Verification Checklist (After Owner Unblocks & Deploys)

1. Run `python apps/api/scripts` / `scripts/validate_email_production_config.py` against real `.env.production` on the VPS (ensure exit `0`).
2. Verify `alembic current` == `031_featured_badges (head)`.
3. Verify external HTTPS headers on `https://sitesecura.com/` and `https://sitesecura.com/api/v1/health` match single `DENY` / zero `X-Powered-By` without Cloudflare/origin duplication.
4. Verify Firebase login/register flow against the target production Firebase project ID.
