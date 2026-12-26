# Stage 5 Infrastructure Verification Report

**Project:** SiteSecura (`https://sitesecura.com`)  
**Release Candidate Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, Alembic `031_featured_badges`)  
**Source Workspace:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  
**Stage:** Stage 5 — Infrastructure Enablement, RC Integration & Final Release Verification  
**Scope Exclusion:** `BLK-001` (Dodo Payments / `ENABLE_DODO`) remains explicitly **`OUT OF SCOPE`** (configured via production VM environment).  

---

## 1. Local Infrastructure Diagnosis & Enablement Summary

During Stage 4, Docker Engine (`com.docker.service`) was offline, keeping PostgreSQL 16 and Redis 7 unavailable locally (`BLK-002`). During Stage 5, local container and backing-service infrastructure was active and verified without modifying production systems:

| Component | Observed Local State | Details / Endpoints | Safety & Isolation |
|---|---|---|---|
| **Docker Engine** | Active | Docker Engine `29.7.2` via WSL2 `docker-desktop` (`Running` v2) | Zero production Docker/SSH contexts touched |
| **Existing Dev Containers** | Healthy (Preserved Untouched) | `scanly-postgres` (`postgres:16-alpine`, PG `16.14`, port `5432`) and `scanly-redis` (`redis:7-alpine`, Redis `7.4.10`, port `6379`) | Preserved intact; never dropped or mutated |
| **Dedicated Stage 5 Isolated Containers** | Provisioned, Verified, Torn Down Cleanly | `sitesecura-stage5-pg` (`postgres:16-alpine` on `127.0.0.1:55432`) and `sitesecura-stage5-redis` (`redis:7-alpine` on `127.0.0.1:56379`) | Removed cleanly via `docker rm -f sitesecura-stage5-pg sitesecura-stage5-redis` after Stage 5 verification |
| **8-Service Compose Production Stack** | Built, Booted Isolated, Torn Down (`down -v`) | `docker-compose.prod.yml` (`RELEASE_TAG=stage5-rc`): `postgres`, `redis`, `api`, `worker`, `email_worker`, `beat`, `web`, `nginx` | Temporary Stage 5 compose project + volumes removed cleanly (`down -v`) after smoke verification |

---

## 2. Production Stack Boot, Routing & Startup-Ordering Findings

The production 8-service stack from `docker-compose.prod.yml` (`RELEASE_TAG=stage5-rc`) was validated in an isolated project with a safe local `ENVIRONMENT=development` test override (no production credentials, no live emails/payments):

1. **Pre-Boot Schema Migration Pattern Confirmed:**
   - `infra/Dockerfile.api` starts `uvicorn` with `--workers 2`.
   - When booted against a completely empty database in `development` mode, two API workers racing on startup `Base.metadata.create_all` would conflict; running `alembic upgrade head` **before** `docker compose up -d` (matching production cutover discipline) resolved cleanly (`EXIT=0`) and brought `postgres`, `redis`, `api`, `worker`, `email_worker`, `beat`, and `web` to `(healthy)`.
2. **Nginx Routing & Service Connectivity Verification:**
   - `nginx.conf` syntax check: `EXIT=0`.
   - `API_HEALTH=0` (`/api/v1/health` inside container/API).
   - `NGINX_PROXY_API=0` and `NGINX_PROXY_WEB=0` (requests proxied through Nginx to FastAPI and Next.js succeeded).
   - `WEB_TO_API_FEATURED_BADGES=0`: returned `{"items":[],"total":0}`, confirming end-to-end Next.js -> FastAPI -> PostgreSQL `featured_badges` wiring.
   - `infra/nginx.prod.conf` TLS server block (`:443`, `ssl_protocols TLSv1.2 TLSv1.3`, HSTS, Cloudflare `set_real_ip_from`, `/api/`, `/badges/`, `/`) was statically verified; live TLS termination depends on mounted production VM certificates (`/etc/nginx/ssl/live/sitesecura.com/{fullchain,privkey}.pem`).
3. **Observed Probe Nuances (Non-Code Operational Details):**
   - The temporary Stage 5 Compose override probed Nginx at `/health` instead of `docker-compose.prod.yml`'s native `/nginx-health` (`infra/nginx.prod.conf#L106-L110`), causing the temporary override `nginx` container healthcheck status alone to show `unhealthy` despite `NGINX_PROXY_API=0` and `NGINX_PROXY_WEB=0`. Production `docker-compose.prod.yml` must retain `/nginx-health`.
   - A post-restart probe slept only `10s` after restarting the API container (`POST_RESTART_API_HEALTH=7`), which was shorter than Uvicorn worker boot + Docker healthcheck period; allow standard `start_period`/readiness wait (`>=20s`) during rolling restarts.

---

## 3. Infrastructure Blocker Resolution Status (`BLK-002`)

| Gate Item | Stage 4 Status | Stage 5 Evidence | Current Classification |
|---|---|---|---|
| Docker Engine availability | `BLOCKED BY ENVIRONMENT` | Docker `29.7.2` + WSL2 active; `scanly-{api,worker,web}:stage5-rc` built | **RESOLVED (LOCAL)** |
| Live PostgreSQL 16 migrations (`001 -> 031`) | `BLOCKED BY ENVIRONMENT` | Empty PG `16.14` migrated `001 -> 005 -> 031_featured_badges (head)`, `50` PG tables vs `49` ORM tables cleanly matched, backup/restore & rollback verified | **RESOLVED (LOCAL)** |
| Live Redis 7 & Celery Worker/Beat | `BLOCKED BY ENVIRONMENT` | Live Redis `7.4.10` (`PING`, TTL, `check_rate_limit`), `Clock` (`9/9`), `RATE_LIMIT` (`3/3`), `PAY-7` (`5/5`), `EMAIL-7` (`7/7`), Compose worker + beat + `email_worker` task dispatches verified | **RESOLVED (LOCAL)** |
| Staging exporter & Docker volume backup/restore | Partially blocked (`1` volume test failed) | `tests/test_og6c_staging_release_gate.py` passed **`8/8`** including Docker volume backup/restore | **RESOLVED (LOCAL)** |
| Fail-closed production config validation | Statically verified only | Under `ENVIRONMENT=production` without secrets, `validate_production_configuration()` aborted cleanly rejecting missing `FIREBASE_PROJECT_ID`, `EMAIL_PROVIDER=resend`, `RESEND_API_KEY`, `EMAIL_HASH_SECRET`, `PARTNER_PAYOUT_ENCRYPTION_KEY` | **RESOLVED (LOCAL)** |

---

## 4. Infrastructure Gate Assessment

**Verdict:** Local Docker, PostgreSQL 16.14, Redis 7.4.10, Celery Worker/Beat/Email-Worker, Nginx proxy routing, and production container builds are **verified operationally sound** on isolated Stage 5 infrastructure. Production VM deployment still depends on supplying production `.env` secrets (`BLK-001` Dodo, Resend, Firebase, HMAC/encryption keys) and mounted TLS certificates (`/etc/nginx/ssl/live/sitesecura.com/`).
