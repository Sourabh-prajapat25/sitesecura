# Stage 4 Remaining Risks & Production Verification Checklist

Items listed below remain genuinely unverified or open after Stage 4 and **must not** be treated as resolved until executed in a Docker/PostgreSQL 16/Redis 7 or external console environment:

1. **Docker Production Image Builds & Layer Audit (`BLK-002`):**
   - `docker compose -f docker-compose.prod.yml build` (`api`, `worker`, `email_worker`, `beat`, `web`, `nginx`) did not run because `com.docker.service` requires administrator privileges on Windows.
   - `.dockerignore` and Dockerfile `COPY` closures were verified statically (`export_staging_release.py`), but built image layer secret inspection, healthcheck probes, and container startup ordering remain unverified.
2. **Live PostgreSQL 16 Migration Chain `001 -> 031_featured_badges` (`BLK-002`):**
   - `alembic upgrade head --sql` from `base` stops at `005_add_ai_generations.py` (`sa.inspect(bind)` cannot inspect offline `MockConnection`), and `Base.metadata.create_all` ran on SQLite (`49` tables), **not** live PostgreSQL 16.
   - Full `001 -> 031` PostgreSQL 16 execution, index/constraint parity, and concurrency suites (`MR-2.1`, `EMAIL-7`, `PAY-1`, `PAY-7`) remain unverified locally.
3. **Live Redis 7 & Celery Worker/Beat Integration (`BLK-002`):**
   - Bounded Redis connect timeout (`0.5s`) and offline fallback/recovery were verified cleanly (`tests/test_rate_limit_timeout.py`), while live Celery worker/beat dispatch, task retries, queue preservation on restart, and `test_clock_production_safety` Redis sync (`3` tests) remain blocked until Redis 7 is running.
4. **Production Dependency Vulnerabilities (`BLK-004 / C2`):**
   - `16` `npm audit --omit=dev` advisories (`2 critical`: `next@14.2.35`, `websocket-driver@0.7.5`; `7 high`: `firebase@10.14.1`, `undici`, `postcss`, `source-map-js`; `7 moderate`) remain present cleanly behind locked versions.
   - **Recommended Remediation Plan:** Separate post-release dependency upgrade branch (`next@16.x` + `firebase@13.x`) with full App Router, middleware, auth, and Playwright regression validation.
5. **External Google Cloud Firebase API Key Restrictions (`BLK-004 / C1`):**
   - Historical key (`sha256_prefix=748d157a4e63cc5f` for `scanly-user`) is absent from `D:\Sitesecura\scanly-rc-2026-12` and sanitized in working-tree `.env.example`, but active HTTP referrer and API restrictions in Google Cloud Console remain **`EXTERNAL VERIFICATION REQUIRED`**.
6. **RC-to-Source Synchronization Governance (`Workstream F`):**
   - The `9` narrow code/test remediation files modified/created during Stage 4 currently live exclusively in `D:\Sitesecura\scanly-rc-2026-12` so `D:\Sitesecura\scanly` application code remains untouched until explicit owner approval to cherry-pick/sync before commit.
7. **Live Email & Payment Runtime Checks:**
   - Resend webhook delivery, real Dodo live checkout/webhook activation (`BLK-001` excluded / production VM env), and `blog` / `featured-badges` live FastAPI <-> Next.js ISR loop against real production domains require staging/production cutover smoke tests after service startup.
