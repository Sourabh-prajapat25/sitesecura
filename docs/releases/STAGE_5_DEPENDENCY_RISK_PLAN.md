# Stage 5 Production Dependency Risk & Upgrade Plan

**Project:** SiteSecura (`https://sitesecura.com`)  
**Scope Audited:** `D:\Sitesecura\scanly-rc-2026-12\apps\web` (`package.json`, `package-lock.json`) and Python runtime (`apps/api`)  
**Stage 5 Mandate Respected:** Zero major upgrades executed (`Next.js 16` / `Firebase 13`), no `npm audit fix --force`, lockfiles preserved intact.  

---

## 1. Python Backend Dependencies (`apps/api`)

- **`pip check`:** Exited `0` (`No broken requirements found.`).
- **`python -m compileall -q apps/api/app`:** Exited `0`.
- Built `scanly-api:stage5-rc` & `scanly-worker:stage5-rc` runtime images passed container boot, Alembic `001 -> 031`, and Celery worker/beat execution cleanly.

---

## 2. Node / Next.js Production Advisory Register (`npm audit --omit=dev`)

Observed baseline remains locked at **`16` production advisories** (`2 critical`, `7 high`, `7 moderate`):

| Severity | Count | Primary Package(s) | Locked Version | Minimum Semver-Major Clean Target | Runtime Exposure & Stage 5 Risk Notes |
|---|---:|---|---|---|---|
| **Critical** | `2` | `next` (`Image Optimizer / RSC / Server Actions / SSRF / request smuggling`), `websocket-driver@0.7.5` (via `firebase@10.14.1 -> @firebase/database -> faye-websocket`) | `next@14.2.35`, `firebase@10.14.1` | `next@16.5.3` / `firebase@13.5.1` | Nginx (`infra/nginx.prod.conf`) fronts Next.js with timeouts & Cloudflare proxy. Web codebase imports only `firebase/app` & `firebase/auth` (RTDB `websocket-driver` path is unused at runtime). |
| **High** | `7` | `firebase@10.14.1` (`@firebase/firestore*`, `@grpc/grpc-js@<=1.13.5`, `undici@6.19.7`), `postcss`, `source-map-js@1.2.1` | Locked via `package-lock.json` | `firebase@13.5.1` / `next@16.5.3` | Mitigated behind Edge/Nginx perimeter during this release; full clean remediation requires major framework bump. |
| **Moderate** | `7` | Transitive `@firebase/{auth,auth-compat,functions,storage}*` (`undici`), `protobufjs@<=7.6.5` (via `@firebase/firestore -> @grpc/proto-loader`) | Locked | `firebase@13.5.1` | Firestore client SDK is unused in `apps/web` (`firebase/auth` only). |

---

## 3. Container Runtime Observation (`scanly-web:stage5-rc`)

Runtime image inspection confirmed `typescript` and `eslint` are absent from `/app/node_modules`, while `/app/node_modules/@playwright/test` and transitive `@protobufjs/*/tests` folders exist under `/app/node_modules` (`166` entries). Zero secrets, `.env` files, or SQLite artifacts exist in the image.

---

## 4. Recommended Post-Release Upgrade Sprint Plan (Out of Scope for Current Cutover)

1. Create a dedicated post-release branch after consolidated `b68fa8a` + RC release stabilizes in production.
2. Execute `next@14 -> next@16.x` migration (`async` route/searchParams/headers codemods, App Router OG Route Handlers, middleware, and `next/image` config checks).
3. Upgrade `firebase@10.14.1 -> firebase@13.x` alongside Auth login/register/SSR token verification checks.
4. Run full `tsc`, `eslint`, `npm run build`, all `12` `tests/frontend_*.test.ts`, Playwright + Axe across `9` viewports, and Docker production image build verification before promoting the dependency upgrade release.
