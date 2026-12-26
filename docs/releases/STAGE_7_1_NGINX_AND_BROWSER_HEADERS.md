# Stage 7.1 — Nginx & Effective Browser Security Headers Closure

**Modified Files:** `apps/web/next.config.mjs`, `infra/nginx.prod.conf`  
**TLS Verification Boundary:** **`PRODUCTION TLS TERMINATION NOT VERIFIED`** *(local smoke test used a disposable self-signed certificate inside a destroyed temporary Docker volume)*

---

## 1. Stage 7.1 Header & Framing Alignment Fixes

1. **`apps/web/next.config.mjs`:** Aligned `Content-Security-Policy-Report-Only` `frame-ancestors 'none'` and `X-Frame-Options: DENY` (replacing `SAMEORIGIN` and `frame-ancestors 'self'`; confirmed `0` `<iframe>` embeds across `apps/web/src`).
2. **`infra/nginx.prod.conf`:** Added server-level `proxy_hide_header` directives for `X-Powered-By`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, and `Strict-Transport-Security` before Nginx's authoritative `add_header ... always` directives so proxied `web` and `api` responses emit one clean header set without `X-Powered-By` or conflicting `SAMEORIGIN`/`DENY` duplicates.

---

## 2. Rebuilt `:stage7-rc` Container Images & Hygiene Check

All `:stage7-rc` images were freshly rebuilt after the Stage 7.1 edits while preserving all `:stage6-rc` rollback images:

| Image | `:stage7-rc` Image ID | Size | Non-Root `USER` | Exposed Ports | Preserved `:stage6-rc` ID |
|---|---:|---|---|---|---:|
| `scanly-web` | `d7850296e656` | `1.12GB` | `nextjs` | `3000/tcp` | `45ec07761b63` |
| `scanly-api` | `f47a764bb08c` | `1.03GB` | `scanly` | `8000/tcp` | `e2f78b3e3c96` |
| `scanly-worker` | `4a01fa42c259` | `1.03GB` | `scanly` | `null` | `9efdfcb11c07` |

- `docker compose -f docker-compose.prod.yml --env-file .env.production.example config --quiet` -> **`COMPOSE_PROD_CONFIG_EXIT=0`**.

---

## 3. Observed Effective HTTP Response Headers (`sitesecura-stage71-nginx`)

Verified against running `nginx:1.27-alpine` + `scanly-web:stage7-rc` + `scanly-api:stage7-rc` using `infra/nginx.prod.conf` mounted at `/etc/nginx/nginx.conf`:

- `nginx -t`: `configuration file /etc/nginx/nginx.conf test is successful`.
- `GET http://127.0.0.1:18080/nginx-health` -> **`HTTP/1.1 200 OK`** (`healthy`).
- `GET http://127.0.0.1:18080/` -> **`HTTP/1.1 301 Moved Permanently`** (`Location: https://127.0.0.1/`).
- `GET https://127.0.0.1:18444/` -> **`HTTP/1.1 200 OK`** (exact effective headers):
  - `Content-Security-Policy-Report-Only: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'`
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains`
  - `X-Content-Type-Options: nosniff` *(single occurrence)*
  - `X-Frame-Options: DENY` *(single occurrence; zero `SAMEORIGIN`)*
  - `Referrer-Policy: strict-origin-when-cross-origin` *(single occurrence)*
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()` *(single occurrence)*
  - `X-Powered-By`: **absent (`0` occurrences)**
- `GET https://127.0.0.1:18444/api/v1/health` -> **`HTTP/1.1 200 OK`** (`x-request-id` + single authoritative `HSTS`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`; zero duplicates).
- `GET https://127.0.0.1:18444/.env` & `/storage/test.pdf` -> **`403 Forbidden`** (`HIDDEN_DOTFILE_CODE=403 STORAGE_BLOCK_CODE=403`).
- Ephemeral smoke containers and self-signed SSL volume destroyed immediately after check. Live Certbot certificates and Cloudflare `Full (strict)` termination remain **`PRODUCTION TLS TERMINATION NOT VERIFIED`** until deployment.
