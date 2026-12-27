# Stage 5 Final Production Release Readiness Decision

**Project:** SiteSecura (`https://sitesecura.com`)  
**Release Baseline:** `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d` + Consolidated Release Working Set + `9` Stage 4 Remediations (`D:\Sitesecura\scanly-rc-2026-12`)  
**Database Schema Target:** Alembic `031_featured_badges (head)` (`50` PostgreSQL tables / `49` ORM models)  
**Final Stage 5 Gate Verdict:** **`CONDITIONALLY READY`**

---

## 1. Gate Verdict Justification (`CONDITIONALLY READY`)

Local software, container packaging, live PostgreSQL `16.14` (`001 -> 031`) migrations, live Redis `7.4.10`, Celery `worker`/`email_worker`/`beat`, fail-closed production configuration validation, `storage_media` backup/restore, Docker image hygiene (`0` secret leaks), TypeScript/ESLint, and all `80/80` frontend tests **passed**.

The release is rated **`CONDITIONALLY READY`** (rather than unconditional green) strictly because four concrete preconditions remain outside local verified code execution:

1. **Owner Approval to Integrate the 9 Stage 4 RC Files (`AWAITING OWNER APPROVAL`):**
   - The `9` Stage 4 code/test fixes currently live in `D:\Sitesecura\scanly-rc-2026-12` (`0` merge conflicts against `D:\Sitesecura\scanly`, see [STAGE_5_RC_INTEGRATION_REVIEW.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_RC_INTEGRATION_REVIEW.md)). They must be synced into `D:\Sitesecura\scanly` before creating the final release commit.
2. **External Google Cloud / Firebase Key Restrictions (`EXTERNAL VERIFICATION REQUIRED`):**
   - Confirm in Google Cloud Console (`scanly-user`) that the historical Web API key (SHA-256 prefix `748d157a4e63cc5f`) enforces HTTP referrer + API restrictions (see [STAGE_5_FIREBASE_VERIFICATION.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_FIREBASE_VERIFICATION.md)).
3. **Production VM Runtime Environment (`BLK-001` & Production Secrets + TLS):**
   - **`BLK-001` (`OUT OF SCOPE`):** Supply production Dodo credentials (`ENABLE_DODO=true`, `DODO_API_KEY`, webhook secret, product IDs) alongside Razorpay, Resend (`EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, `RESEND_WEBHOOK_SECRET`), `EMAIL_HASH_SECRET`, `PARTNER_PAYOUT_ENCRYPTION_KEY`, Firebase Admin credentials, and valid `/etc/nginx/ssl/live/sitesecura.com/{fullchain,privkey}.pem` certificates.
4. **Acknowledged Test-Drift & Dependency Risks:**
   - Two historical integration tests remain stale against `031` schema (`MR-2.1` `4/4` pinned to `016`, `MR-10` `1/7` asserting hardcoded `018_nullable_ai_gen_website`); neither reflects a live schema defect.
   - `16` `npm audit --omit=dev` advisories (`next@14.2.35`, `firebase@10.14.1`) remain tracked for the post-release Next.js 16 / Firebase 13 upgrade sprint ([STAGE_5_DEPENDENCY_RISK_PLAN.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_DEPENDENCY_RISK_PLAN.md)).

---

## 2. Production Cutover Sequence (When Owner Approves Release)

1. Sync the approved `9` Stage 4 files from `D:\Sitesecura\scanly-rc-2026-12` into `D:\Sitesecura\scanly` and verify clean git status/staging of the audited release manifest only (excluding runtime `storage/media`, `.env*`, SQLite, and local scripts).
2. Complete GCP Console referrer/API check for `scanly-user` Web API key (`748d157a4e63cc5f`).
3. On the production VM:
   - Take a pre-deploy PostgreSQL `pg_dump -Fc` backup and `storage_media` backup (`scripts/backup_media.sh`).
   - Build / pull release images and run `alembic upgrade head` **before** restarting API workers (avoiding multi-worker startup races).
   - Start `postgres`, `redis`, `api`, `worker`, `email_worker`, `beat`, `web`, and `nginx` via `docker-compose.prod.yml` (verifying `/nginx-health` and `/api/v1/health` with >=20s startup wait).
4. Execute post-cutover smoke checks (`https://sitesecura.com`, `/pricing`, `/blog`, `/featured-badges`, Razorpay + Dodo health, Resend delivery/webhook path).

---

## 3. Deliverable Index (All 9 Stage 5 Reports)

- [STAGE_5_INFRASTRUCTURE_VERIFICATION.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_INFRASTRUCTURE_VERIFICATION.md)
- [STAGE_5_POSTGRESQL_MIGRATION_REPORT.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_POSTGRESQL_MIGRATION_REPORT.md)
- [STAGE_5_REDIS_CELERY_REPORT.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_REDIS_CELERY_REPORT.md)
- [STAGE_5_DOCKER_SECURITY_REPORT.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_DOCKER_SECURITY_REPORT.md)
- [STAGE_5_RC_INTEGRATION_REVIEW.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_RC_INTEGRATION_REVIEW.md)
- [STAGE_5_FIREBASE_VERIFICATION.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_FIREBASE_VERIFICATION.md)
- [STAGE_5_DEPENDENCY_RISK_PLAN.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_DEPENDENCY_RISK_PLAN.md)
- [STAGE_5_TEST_AND_BUILD_REPORT.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_TEST_AND_BUILD_REPORT.md)
- [STAGE_5_RELEASE_READINESS.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_5_RELEASE_READINESS.md)
