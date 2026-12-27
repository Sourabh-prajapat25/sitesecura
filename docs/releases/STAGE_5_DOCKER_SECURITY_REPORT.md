# Stage 5 Docker Production Builds & Container Security Report

**Project:** SiteSecura (`https://sitesecura.com`)  
**Workspace Audited:** `D:\Sitesecura\scanly-rc-2026-12` (`docker-compose.prod.yml`, `infra/Dockerfile.{api,worker,web}`, `infra/nginx*.conf`)  
**Release Candidate Tag Verified:** `RELEASE_TAG=stage5-rc`  

---

## 1. Production Docker Image Builds (`docker-compose.prod.yml`)

All application images declared in `docker-compose.prod.yml` (`api`, `worker` / `email_worker` / `beat`, and `web`) built cleanly from `D:\Sitesecura\scanly-rc-2026-12`:

| Image (`Repository:Tag`) | Image ID | Raw Tar/Image Size (`docker inspect` / `docker images`) | Base / Service Role |
|---|---|---|---|
| `scanly-api:stage5-rc` | `25cdc0de486b` | `238,941,592` B (`1.03GB` unpacked) | FastAPI backend (`uvicorn --workers 2`, `/api/v1/health`) |
| `scanly-worker:stage5-rc` | `e88c87769d93` | `238,941,060` B (`1.03GB` unpacked) | Celery `worker`, `email_worker`, and `beat` |
| `scanly-web:stage5-rc` | `5ca728dd76ca` | `292,122,552` B (`1.72GB` unpacked) | Next.js `14.2.35` Web (`next start -p 3000`) |

---

## 2. Filesystem & Layer Secret / Artifact Hygiene Scans

Every built RC image underwent filesystem traversal and `docker history` / layer content marker checks:

| Image | Forbidden Secrets / Env / SQLite / Key Scan | Layer History Secret Markers | Notes Observed |
|---|---|---|---|
| `scanly-api:stage5-rc` | **`FORBIDDEN_HITS=[]`** (`0` violations) | **`[]`** (`0` markers) | Zero `.env*`, `*service-account*.json`, `.sqlite3`, `.db`, `.pytest_cache` |
| `scanly-worker:stage5-rc` | **`FORBIDDEN_HITS=[]`** (`0` violations) | **`[]`** (`0` markers) | Zero `.env*`, `*service-account*.json`, `.sqlite3`, `.db`, `.pytest_cache` |
| `scanly-web:stage5-rc` | **`0` secret / `.env` / `.sqlite3` / key files** | **`0` secret markers** | Observed upstream `@protobufjs/*/tests` folders inside transitive `node_modules`; runtime `/app/node_modules/@playwright/test` dir is present while `typescript` and `eslint` are absent (`ZERO_DEV_DEPS_IN_WEB_RUNTIME` for `typescript`/`eslint`; `166` package dirs under `/app/node_modules`). |

*(Note: `test_*.sqlite3` files generated during local pytest runs under `D:\Sitesecura\scanly-rc-2026-12\tests\` are untracked, `.gitignore`d, excluded by `.dockerignore`, and confirmed absent inside all built container images and `export_staging_release.py` archives.)*

---

## 3. Fail-Closed Production Configuration Enforcement Test

Verified directly inside container runtime with `ENVIRONMENT=production` and intentionally omitted secrets:

- **`validate_production_configuration()`** aborted startup cleanly and fail-closed, rejecting missing:
  - `FIREBASE_PROJECT_ID`
  - `EMAIL_PROVIDER=resend`
  - `RESEND_API_KEY`
  - `EMAIL_HASH_SECRET`
  - `PARTNER_PAYOUT_ENCRYPTION_KEY`

This proves the production container image will not silently boot with permissive development defaults or missing security/email/payout keys.

---

## 4. Nginx, Volume Backup/Restore & Clean Export Gate (`OG6C`)

- **`tests/test_og6c_staging_release_gate.py`:** **`8 passed`** (`84.88s`, `EXIT=0`), now including Docker named-volume `storage_media` backup (`scripts/backup_media.sh`) and restore (`scripts/restore_media.sh`) alongside clean allowlist export with `exclusion_violations: 0`.
- **`infra/nginx.conf`:** Syntax verified inside running Nginx container (`nginx -t` `EXIT=0`), API/Web proxying verified (`NGINX_PROXY_API=0`, `NGINX_PROXY_WEB=0`).
- **`infra/nginx.prod.conf`:** Verified statically (`#L118-L210`) for TLSv1.2/1.3, HSTS, security headers (`nosniff`, `DENY`, `strict-origin-when-cross-origin`), Cloudflare trusted IP restoration (`CF-Connecting-IP`), `/storage/` block (`403`), `/badges/` proxy, and `/nginx-health`. Runtime `:443` termination requires production VM SSL certs at deploy time.
