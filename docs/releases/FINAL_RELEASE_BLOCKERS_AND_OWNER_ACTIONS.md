# Final Release Blockers & Deployment Prerequisites (Stage 7.2)

**Historical Snapshot Preserved:** `docs/releases/STAGE_7_1_FINAL_RELEASE_BLOCKERS_AND_OWNER_ACTIONS.md`  
**Final Release-Candidate Gate Verdict:** **`READY FOR COMMIT AND PUSH`**  
**Critical Code/Security Blockers Remaining:** **`0`** *(Stage 7.2 mitigated critical `/_next/image` advisories in `next.config.mjs`, `infra/Dockerfile.web`, and `infra/nginx.prod.conf`, and resolved Batch D CMS shared state)*  
**Out-of-Scope Preserved:** `BLK-001` Dodo Payments (`ENABLE_DODO=false` preserved).

---

## Remaining Post-Commit / Deployment Owner Prerequisites

1. **Firebase Production Credentials & Project ID Verification (`PENDING OWNER VERIFICATION`):**
   - Confirm uniform `FIREBASE_PROJECT_ID` (`sitesecura-prod` vs `scanly-user`) and `FIREBASE_AUTH_DOMAIN` across `.env.production`, `NEXT_PUBLIC_FIREBASE_*` build arguments passed during `docker compose build web`, Firebase Console Authorized Domains (`sitesecura.com`), and mounted `/app/secrets/firebase-service-account.json` (or inline `FIREBASE_CLIENT_EMAIL` / `FIREBASE_PRIVATE_KEY`).
2. **Production Secrets & `BLK-001` Runtime Env (`.env.production`):**
   - Provide authoritative `SECRET_KEY`, `POSTGRES_PASSWORD`, `RESEND_API_KEY`, `RESEND_WEBHOOK_SECRET`, `EMAIL_HASH_SECRET`, `BLOG_REVALIDATE_SECRET`, optional `PARTNER_PAYOUT_ENCRYPTION_KEY`, and live `DODO_*` / `ENABLE_DODO` settings on the VPS prior to deployment; run config validation against real `.env.production`.
3. **Production Edge TLS & Cloudflare (`PRODUCTION TLS TERMINATION NOT VERIFIED`):**
   - Provision/verify Let's Encrypt origin certificates (`/etc/nginx/ssl/live/sitesecura.com/*`), Certbot renewal, and Cloudflare `Full (strict)` HTTPS headers on deployment.
4. **Post-Release Scheduled Maintenance Sprint (Non-Blocking High/Moderate Dependencies):**
   - Plan dedicated Next.js `14.2.35 -> 15.5.31` sprint (resolves residual High/Moderate RSC/rewrite advisories without React 19 churn) and separate Firebase `10.14.1 -> 13.5.1` sprint (updates `undici` & `@grpc/grpc-js`).
5. **Protected Source Workspace Integration (`AWAITING OWNER APPROVAL`):**
   - Review/sync committed deltas from `release/sitesecura-consolidated-2026-12` into `D:\Sitesecura\scanly` only under explicit owner approval (`D:\Sitesecura\scanly` remains completely untouched).
