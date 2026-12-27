# Stage 6 Docker Runtime Hardening, Compose & Nginx Verification Report

**Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`docker-compose.prod.yml`, `infra/Dockerfile.{api,worker,web}`, `infra/nginx*.conf`)  
**Release Candidate Tag:** `RELEASE_TAG=stage6-rc`  

---

## 1. Investigation of Stage 5 Web Image Runtime Directories

Inspected `apps/web/package.json`, `apps/web/package-lock.json`, `infra/Dockerfile.web`, and live `scanly-web:stage5-rc` containers:

1. **Why `@playwright/test` (`68.0K`), `playwright` (`5.0M`), and `playwright-core` (`13.7M`) are in `/app/node_modules` despite `npm ci --omit=dev`:**
   - `apps/web/package.json` lists `@playwright/test` and `@axe-core/playwright` strictly in `devDependencies`.
   - However, `apps/web/package-lock.json` (`packages["node_modules/next"]`) declares `"@playwright/test"` under optional `peerDependenciesMeta` (`{'optional': True}`), causing npm lockfile resolution to store `node_modules/@playwright/test`, `playwright`, and `playwright-core` without `"dev": true` (`dev=None`), whereas `@axe-core/playwright` retains `dev=True`.
   - Consequently, `npm ci --omit=dev` installs these `~18.8M` JS packages (zero Chromium browser binaries, `typescript`, or `eslint` are present). Leaving `package-lock.json` untouched avoids destabilizing `next@14.2.35` lockfile integrity.
2. **Why `/app/.next/cache/webpack` (`512.9M`) was bloated & Why `@protobufjs/*/tests` (`400.0K`) exist:**
   - `@protobufjs/*/tests` (`400.0K` total) are standard published tarball files from upstream npm packages under `firebase -> @firebase/firestore -> @grpc/proto-loader -> protobufjs`.
   - `/app/.next/cache` contained `513.3M` of pure build-time incremental artifacts (`webpack` `512.9M`, `eslint` `168.0K`, `swc` `12.0K`, `.tsbuildinfo` `218KB`) copied into the runtime container.
3. **API & Worker Packages (`scanly-api` / `scanly-worker`):**
   - `python -m pip list` confirmed `ZERO_DEV_TEST_PKGS_IN_API` (no `pytest`, `black`, `flake8`, `mypy`, `ruff`).

---

## 2. Hardening Change & Before/After Image Size Comparison (`infra/Dockerfile.web`)

Updated builder step in `infra/Dockerfile.web#L33` to prune build-only caches while leaving `/app/.next/cache` writable for runtime without modifying `package-lock.json`:
```dockerfile
RUN npm run build && rm -rf .next/cache/webpack .next/cache/swc .next/cache/eslint .next/cache/.tsbuildinfo
```

| Image (`Repository:Tag`) | Stage 5 Unpacked / Compressed | Stage 6 (`:stage6-rc`) Unpacked / Compressed | Non-Root User & Ports | Secrets / DB / Env Hits |
|---|---|---|---|---|
| `scanly-web` | `1.72GB` (`292,122,552` B) / `.next=561.6M` | **`1.12GB`** (`226,414,559` B) / `.next=48.3M` (**`-0.60GB`**) | `nextjs` (`uid 1001`), `3000/tcp`, `docker-entrypoint.sh`, `npm start` | `0` hits; `LAYER_SECRET_HITS=NONE` |
| `scanly-api` | `1.03GB` | **`1.03GB`** (`238,941,933` B) | `scanly` (`uid 999`), `8000/tcp`, `uvicorn ... --workers 2` | `0` hits; `LAYER_SECRET_HITS=NONE` |
| `scanly-worker` | `1.03GB` | **`1.03GB`** (`238,941,396` B) | `scanly` (`uid 999`), `celery ... worker` | `0` hits; `LAYER_SECRET_HITS=NONE` |

---

## 3. Isolated 8-Service Compose Boot, `/nginx-health` & Restart Recovery Verification

Verified inside isolated Compose project `sitesecura_stage6_stack` using `docker-compose.prod.yml` base structure with an ephemeral local override (`ENVIRONMENT=development`, UTF-8 no-BOM Nginx test config listening on IPv4+IPv6 `80` with `location = /nginx-health`, mapped to `127.0.0.1:18080`):

1. **Production Fail-Closed Proof:** Running `scanly-api:stage6-rc` without the dev override (`docker-compose.prod.yml` defaults `ENVIRONMENT: production`) caused `validate_production_configuration()` to fail-closed immediately, rejecting `NEXT_PUBLIC_APP_URL=http://127.0.0.1:18080` and missing `RESEND_API_KEY`.
2. **Strict Startup Order Executed Cleanly:**
   - Steps 1–2: `scanly-prod-postgres=healthy`, `scanly-prod-redis=healthy`.
   - Step 3: One-off `alembic upgrade head` completed (`001 -> 031_featured_badges`, `EXIT=0`) BEFORE API workers started (preventing `--workers 2` startup `create_all` race).
   - Step 4: `scanly-prod-api=healthy`.
   - Steps 5–7: `scanly-prod-worker=healthy`, `scanly-prod-email-worker=healthy`, `scanly-prod-beat=healthy`.
   - Steps 8–9: `scanly-prod-web=healthy`, `scanly-prod-nginx=healthy`.
3. **Health, Proxy & Internal Connectivity:**
   - `nginx -t`: `EXIT=0` (note standalone `nginx -t` outside Compose network failed on DNS `web:3000` as expected without upstream network).
   - `GET http://127.0.0.1:18080/nginx-health` -> `200:healthy`.
   - `GET http://127.0.0.1:18080/api/v1/health` -> `200`.
   - `GET http://127.0.0.1:18080/` -> `200`.
   - `web -> api:8000` (`fetch('http://api:8000/api/v1/featured-badges')`) -> `200:{"items":[],"total":0}`.
4. **Restart Recovery (>=20s Observation Window):**
   - Executed `docker compose ... restart api`: polled every `5s`: `5s=starting`, `10s=starting`, `15s=healthy`, `20s=healthy` -> `POST_RESTART_API_HEALTH=200 RECOVERED=True`.
   - Operational finding confirmed: IPv6 `listen [::]:80` in `infra/nginx.prod.conf` is required so Alpine `wget http://localhost/nginx-health` works across both IPv6 `::1` and IPv4 `127.0.0.1`.
   - **TLS Caveat:** Production VM TLS certs (`/etc/nginx/ssl/live/sitesecura.com/{fullchain,privkey}.pem`) are absent locally; **`PRODUCTION TLS TERMINATION NOT VERIFIED`**.
5. **Cleanup:** Torn down isolated `sitesecura_stage6_stack` project cleanly (`down -v --remove-orphans`), preserving pre-existing `scanly-postgres` and `scanly-redis`.
