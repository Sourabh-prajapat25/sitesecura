# SiteSecura Stage 7 — Nginx, TLS & Container Security Assessment

**Stage:** Stage 7 — Final Security, Accessibility & Production Risk Remediation  
**TLS Verification Label:** **`PRODUCTION TLS TERMINATION NOT VERIFIED`** *(no live domain certificates, Cloudflare edge rules, or production VPS were accessed)*

---

## 1. `:stage7-rc` Docker Image Build & Security Audit

All three production container images were freshly built in Stage 7 using explicit `-t ...:stage7-rc` tags while preserving all `:stage6-rc` rollback images intact:

| Image | Tag | Image ID | Size | Non-Root `User` | Exposed Ports | Baked Secrets | Build Exit |
|---|---|---|---|---|---|---|---|
| `scanly-web` | `stage7-rc` | `5837d66876ec` | **`1.12GB`** | `nextjs` (uid `1001`) | `3000/tcp` | `0` | `EXIT 0` |
| `scanly-api` | `stage7-rc` | `3658a32b809e` | `1.03GB` | `scanly` (nologin) | `8000/tcp` | `0` | `EXIT 0` |
| `scanly-worker` | `stage7-rc` | `fba6c1f44999` | `1.03GB` | `scanly` (nologin) | none (`null`) | `0` | `EXIT 0` |

*Preserved Stage 6 rollback tags verified simultaneously present:* `scanly-web:stage6-rc` (`45ec07761b63`, `1.12GB`), `scanly-api:stage6-rc` (`e2f78b3e3c96`, `1.03GB`), `scanly-worker:stage6-rc` (`9efdfcb11c07`, `1.03GB`).

### Dockerfile & `.dockerignore` Hygiene Checks
- `infra/Dockerfile.web`: Verified multi-stage `node:22-alpine` build removes `.next/cache/webpack`, `.next/cache/swc`, `.next/cache/eslint`, `.next/cache/.tsbuildinfo`, runs `npm prune --omit=dev` (reducing final image to `1.12GB`), confirms `13` production advisories inside container, copies only `package.json`, `node_modules`, `.next`, `public`, and runs as `USER nextjs`.
- `.dockerignore`: Verified exclusion of `.git`, `.env`, `.env.*` (except templates), `*.pem`, `*.key`, `secrets/`, `*firebase-service-account*.json`, `*.sqlite*`, `node_modules/`, `.next/`.
- `docker compose -f docker-compose.prod.yml --env-file .env.production.example config --quiet` (with `ENV_FILE=.env.production.example`): **`COMPOSE_PROD_CONFIG_EXIT=0`** (note: `docker-compose.prod.yml` `version: '3.8'` produces a benign Compose v2 deprecation warning; `env_file` defaults to `.env.production` at runtime).

---

## 2. Nginx Configuration Audit & Ephemeral Proxy Smoke Test

Inspected `infra/nginx.prod.conf` (`211` lines) and `docker-compose.prod.yml` (`331` lines):

- **Network Exposure (`docker-compose.prod.yml`):** Only `nginx` (`nginx:1.27-alpine`) binds host ports `80:80` and `443:443`; `postgres`, `redis`, `api`, `worker`, `email_worker`, `beat`, and `web` stay strictly private on `scanly_prod_net`.
- **Nginx Hardening (`infra/nginx.prod.conf`):**
  - `server_tokens off;`, `client_max_body_size 10M;`, request timeouts (`15s` body/header/send), `limit_req_zone` (`api_general 30r/s`, `scan_trigger 5r/s`), `limit_conn_zone`.
  - Trusted Cloudflare proxy CIDRs (`set_real_ip_from` + `real_ip_header CF-Connecting-IP`).
  - HTTP port `80`: allows `/.well-known/acme-challenge/` & `= /nginx-health`, enforces `301 https://$host$request_uri` on all other requests.
  - HTTPS port `443`: `TLSv1.2 TLSv1.3`, AEAD GCM ciphers, `ssl_session_tickets off`, security headers (`Strict-Transport-Security`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`).
  - Blocks `^/storage/` (`return 403`) and hidden dotfiles `~ /\.` (`deny all`).

### Local Ephemeral Container Smoke Test (Self-Signed Test Cert Only)
Launched disposable `sitesecura-stage7-nginx` (`nginx:1.27-alpine`), `web` (`scanly-web:stage7-rc`), and `api` (`scanly-api:stage7-rc`) on `sitesecura-stage7-net` using `infra/nginx.prod.conf` and an ephemeral self-signed test cert inside a temporary Docker volume (destroyed after check):
- `nginx -t`: **syntax ok / test is successful**.
- `GET http://127.0.0.1:18080/nginx-health`: **`200 OK` (`healthy`)**.
- `GET http://127.0.0.1:18080/`: **`301 Moved Permanently`** -> `Location: https://127.0.0.1/`.
- `HEAD https://127.0.0.1:18443/`: **`200 OK`** proxied from `scanly-web:stage7-rc` (`X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `X-Frame-Options: SAMEORIGIN`). *(Minor hardening note: Next.js omits `poweredByHeader: false`, returning `X-Powered-By: Next.js` and `X-Frame-Options: SAMEORIGIN` before Nginx headers on proxied `/` responses.)*
- `GET https://127.0.0.1:18443/api/v1/health`: **`200 OK`** proxied from `scanly-api:stage7-rc` (`x-request-id`, `x-content-type-options: nosniff`, `x-frame-options: DENY`, `referrer-policy: strict-origin-when-cross-origin`).
- `GET https://127.0.0.1:18443/.env` and `/storage/test.pdf`: **`403 Forbidden`** (`HIDDEN_DOTFILE_CODE=403`, `STORAGE_BLOCK_CODE=403`).

---

## 3. Explicit TLS Verification Boundary

**`PRODUCTION TLS TERMINATION NOT VERIFIED`**: Real Let's Encrypt / origin TLS certificates at `/etc/nginx/ssl/live/sitesecura.com/{fullchain.pem,privkey.pem}`, domain certificate renewal timers/Certbot, live Cloudflare SSL mode (`Full (strict)`), and external public HTTPS reachability were NOT tested locally and must be verified on the production host during deployment.
