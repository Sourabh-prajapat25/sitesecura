# Stage 3 Security Review

**Release Candidate:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, Alembic `031_featured_badges`)

---

## 1. Secret & Credential Hygiene Scan

- **RC Worktree Content Scan (all non-binary modified/untracked files):** **0 real production secrets detected.** Regex scans for `sk_live_`, `re_`, `whsec_`, `rzp_live_`, private keys, and `AIza...` Firebase API keys flagged only documented template/test placeholder strings (`AIzaSy_YOUR_PRODUCTION...`, `AIzaSyDummyKeyFor...`, `-----BEGIN PRIVATE KEY-----...`) inside `.env.production.example`, `tests/frontend_ai_advisor_a6.test.ts`, and `docs/releases/`.
- **RC Exclusion Boundary Verified:** Zero `.env`, `.env.local`, `.env.staging`, `.env.production`, `*service-account*.json`, `.sqlite3` runtime DBs, or untracked `storage/` files entered `D:\Sitesecura\scanly-rc-2026-12`.
- **Docker Build Context Hygiene (`.dockerignore` lines `1–60`):** Verified exclusion of `.env*`, `*service-account*.json`, `*.sqlite3*`, `node_modules`, `.next`, caches, and dumps from image build contexts.

### Historical Secret Exposure (`HEAD:.env.example`) — Action Required (`BLK-004`)
- Git commit `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d:.env.example` contains a real-format `NEXT_PUBLIC_FIREBASE_API_KEY` (`scanly-user`). The working tree `.env.example` sanitizes this value to `your_firebase_web_api_key`.
- Because Git history in `b68fa8a` retains the historical value, verify Google Cloud HTTP referrer/API restrictions on that Firebase Web API key (or rotate it) prior to any public/remote push or release archival.

---

## 2. Payment Routing, Fail-Closed Guards & Pricing Consistency (`R-01` / `BLK-001`)

- **Backend Config Guard (`apps/api/app/core/config.py:892–926`):** Tested live via `Settings.validate_payment_configuration()`:
  - When `ENABLE_DODO=False`: Production startup validation passes without Dodo keys.
  - When `ENABLE_DODO=True` without non-placeholder `DODO_API_KEY`, `DODO_WEBHOOK_SECRET`, all 6 `DODO_PRODUCT_{BASIC,PRO,AGENCY}_{MONTHLY,YEARLY}`, or `DODO_ENVIRONMENT == "live_mode"` in production: raises `ValueError("CRITICAL PAYMENT CONFIGURATION ERROR:...")` fail-fast.
- **Checkout Fail-Closed Behavior (`apps/api/app/services/payment_providers/dodo_provider.py:293–298`):** When `ENABLE_DODO=False`, `_get_client(require_enabled=True)` raises HTTP `503` with `error.code == "DODO_DISABLED"`.
- **Verified Frontend Mismatch (`BLK-001`):** `apps/web/src/components/pricing/PricingContent.tsx` (`L406–409`) and `apps/web/src/app/pricing/page.tsx` (`L235`) continue to display USD checkout/currency options when `ENABLE_DODO=False` by default, which causes live USD checkout attempts to fail with HTTP `503 DODO_DISABLED` unless the owner supplies live Dodo credentials + enables `ENABLE_DODO=true` or explicitly defers USD checkout in UI.

---

## 3. Dependency Vulnerability Audit (`apps/web`)

Executed `npm audit --omit=dev --json` inside `D:\Sitesecura\scanly-rc-2026-12\apps\web`:

- **Total production dependency advisories:** **16** (`0` info, `0` low, `7` moderate, `7` high, `2` critical)
- **Critical (`2`):** `next` (fix requires semver-major upgrade to `16.5.3`), `websocket-driver` (fix available)
- **High (`7`):** `firebase`, `@firebase/firestore`, `@firebase/firestore-compat`, `@grpc/grpc-js`, `undici` (fix requires semver-major upgrade to `firebase@13.5.1`), `postcss` (via `next@16.5.3`), `source-map-js`

*Guidance:* Do **not** blindly run `npm audit fix --force` inside the Stage 3 RC without an explicit Next.js 14 -> 16 / Firebase SDK major upgrade phase and full browser E2E regression validation.

---

## 4. Infrastructure & Runtime Defensive Posture

- **Rate Limiter Resilience (`apps/api/app/core/rate_limit.py:21–27`):** `get_redis_client()` initializes `aioredis.from_url(...)` with `socket_timeout=2.0`, `retry_on_timeout=False`, and `decode_responses=True`, but omits `socket_connect_timeout`. If Redis is unreachable via blackhole TCP drop rather than immediate reset, initial connection establishment falls back on OS TCP handshake timeout before tripping the in-memory limiter fallback.
- **Public SVG / HTML Badge Sanitization (`apps/api/app/services/svg_sanitizer.py`, `featured_badge_service.py`):** Verified via `tests/test_featured_badges_api.py` (`20 passed`) and `tests/frontend_featured_badges.test.ts` URL sanitization subtests (rejects `javascript:` / unsafe URLs, enforces strict allowlisted HTML/SVG badge parsing).
- **Nginx & Headers (`infra/nginx.prod.conf`):** Verified Cloudflare trusted proxy CIDR list, `real_ip_header CF-Connecting-IP`, `server_tokens off`, gzip types, rate-limit zones (`api_general`, `scan_trigger`), and `client_max_body_size 10M`.
