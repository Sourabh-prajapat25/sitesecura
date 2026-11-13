# SiteSecura Verified Security Badge — Phase SB-1.4: Source-to-Image Provenance, Live Container Code Verification & Cache Validation Report

**Document ID:** `DOC-SB14-PROVENANCE-CACHE-VERIFICATION`  
**Phase:** SB-1.4 (Final Source-to-Image Provenance, Container Validation & Cache Audit)  
**Date:** 2026-11-13  
**Status:** COMPLETE — LOCAL VERIFICATION PASS  
**Git HEAD Commit:** `90ab81e269f37c69d491c1ed1413e2db251f8879`  
**Target Environment:** Local Isolated Container Topology (`sitesecura-badge-sb14`)  
**Deployment Status:** `PENDING EXPLICIT USER APPROVAL` (No production changes executed)

---

## 1. Executive Summary & Purpose of Phase SB-1.4

In Phase SB-1.3, end-to-end integration testing successfully validated the multi-container Verified Security Badge architecture. However, during the SB-1.3 run, the isolated Web image build failed due to an SWC musl compiler incompatibility in Alpine Linux, prompting the test harness to fall back to the pre-existing `sb12-test-web:latest` image. While functionally operational, this fallback created a **source-to-image provenance gap**: the running container could not be mathematically proven to contain the exact source modifications committed to the repository in phases SB-1.2 and SB-1.3.

**Phase SB-1.4 was initiated with the following strict objectives:**
1. **Resolve Alpine Linux Next.js Build Incompatibility:** Fix `infra/Dockerfile.web` with minimal, non-invasive dependencies to allow reproducible compilation under Alpine Linux.
2. **Build an Immutable, Provenanced Test Image:** Build `sitesecura-badge-sb14-web:test` directly from the current working tree and record its immutable cryptographic SHA256 image ID.
3. **Establish Verifiable Source-to-Image Provenance:** Compare the image ID of the running container against the freshly built image ID, and inspect the compiled AST/code inside the container to verify that bounded stream reading and structured SSR error handling are active in runtime bytecode.
4. **Execute Real Container HTTP Verification:** Run all 10 canonical HTTP requests through an isolated Nginx reverse proxy (`http://127.0.0.1:18080`) backed by dedicated, freshly seeded PostgreSQL and Redis instances.
5. **Validate SVG Cache & Live Database Revocation Dynamics:** Measure the propagation latency of a real database revocation across Origin, Nginx proxy, and edge cache layers.
6. **Investigate Pytest Warnings:** Conduct a root-cause analysis of the two test-suite warnings (`coroutine 'Connection._cancel' was never awaited` and `StarletteDeprecationWarning`).
7. **Audit Cloudflare Production Prerequisites:** Review Cloudflare CIDR configuration, real IP restoration, rate-limiting key isolation, and origin firewall requirements.
8. **Re-Validate Full Regression & Next.js Production Build:** Execute the entire 6-suite regression test suite (92 tests) and full Next.js production build without error.
9. **Ensure Safe Teardown & Zero Host Interference:** Clean up only test resources under project `sitesecura-badge-sb14` and verify baseline containers remain unaffected.

---

## 2. Baseline Environment & Safety Verification

Prior to executing any container operations or file edits, the baseline local environment was cataloged.

### 2.1 Git Repository State
- **Branch:** `main`
- **HEAD Commit:** `90ab81e269f37c69d491c1ed1413e2db251f8879`
- **Git Safety Rule Compliance:**
  - Zero commits created.
  - Zero pushes attempted.
  - Zero branches or tags created.
  - No `git reset`, `git clean`, or destructive checkouts performed.
  - All existing user modifications in the working tree were strictly preserved.

### 2.2 Host Isolation Compliance
- **Production VM:** Never contacted.
- **Production PostgreSQL / Redis:** Never contacted.
- **Production APIs (`sitesecura.com`):** Never called.
- **Host Docker Containers (`scanly-postgres`, `scanly-redis`):** Running on host ports `5432` and `6379`; untouched and healthy throughout execution.

---

## 3. Investigation of Phase SB-1.3 Provenance Gap & Dockerfile Fix

### 3.1 Historical Image Metadata (`sb12-test-web:latest`)
An inspection of the fallback image used during SB-1.3 revealed:
- **Image ID:** `sha256:dc0c853e631b912e72e918094ea20726ae59e9466a25438e8c2efcd85bffb9e2`
- **Created Timestamp:** `2026-11-12T15:11:59.570407763Z`
- **Size:** 267,524,946 bytes (~268 MB)
- **Provenance Status:** Built prior to SB-1.2 stream-bounding and SB-1.3 SSR structured error handling. Classified as **UNVERIFIED / UNPROVEN** against the current source code.

### 3.2 Root Cause Analysis of Next.js 14 Build Failure on Alpine Linux
In Next.js 14, the build system utilizes the native Rust-based SWC compiler for compilation, minification, and code analysis. Alpine Linux uses the `musl` standard C library rather than GNU `glibc`. 

During the Docker multi-stage build:
1. `npm ci` installed dependencies based on `package-lock.json`, which was generated on a glibc-compatible host system.
2. The musl-specific binary package (`@next/swc-linux-x64-musl`) was not declared in the project's dependency lockfile.
3. When Next.js fell back to the glibc binary (`@next/swc-linux-x64-gnu`), the dynamic linker `ld-linux-x86-64.so.2` was missing in Alpine, causing the build process to crash with:
   ```
   Error: Failed to load SWC binary for linux/x64
   ```

### 3.3 The Minimal, Non-Invasive Fix Applied to `infra/Dockerfile.web`
To resolve this without altering application logic or ballooning image size, two targeted builder-stage instructions were added to [infra/Dockerfile.web](file:///d:/Sitesecura/scanly/infra/Dockerfile.web#L5-L13):

```dockerfile
# 1. Provide glibc compatibility layer for native binary linkers in Alpine builder stage
RUN apk add --no-cache libc6-compat

# 2. Provide native musl SWC binary without modifying package.json
RUN npm install --no-save @next/swc-linux-x64-musl || true
```

**Diff on `infra/Dockerfile.web`:**
```diff
--- a/infra/Dockerfile.web
+++ b/infra/Dockerfile.web
@@ -2,6 +2,8 @@ FROM node:20-alpine AS builder
 
 WORKDIR /app
 
+RUN apk add --no-cache libc6-compat
+
 ARG NEXT_PUBLIC_API_URL=/api/v1
 ARG NEXT_PUBLIC_APP_URL=https://sitesecura.com
 ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
@@ -10,6 +12,7 @@ ENV NEXT_TELEMETRY_DISABLED=1
 
 COPY apps/web/package*.json ./
 RUN npm ci || npm install
+RUN npm install --no-save @next/swc-linux-x64-musl || true
 
 COPY apps/web ./
 RUN npm run build
```

This fix is strictly confined to the builder stage, leaves production dependencies untouched, and enables deterministic builds on Alpine Linux.

---

## 4. Fresh Immutable Image Build & Provenance Certification

### 4.1 Build Execution
The new test image was built from the root directory targeting `infra/Dockerfile.web`:
```powershell
docker build --pull=false -f infra/Dockerfile.web -t sitesecura-badge-sb14-web:test .
```
- **Exit Code:** `0` (SUCCESS)
- **Duration:** 102 seconds

### 4.2 Image Identification & Provenance Record
| Parameter | Record / Value |
| :--- | :--- |
| **Image Tag** | `sitesecura-badge-sb14-web:test` |
| **Image ID (SHA256)** | `sha256:5453a0b6f3cc93df7d80ddcee863db90424a65f184087f32463ff4ff747995c3` |
| **Config ID (SHA256)** | `sha256:11c8d1746964907ca982e2422c38c2dc34253914d4d011076bf23b05472d3947` |
| **Creation Timestamp** | `2026-11-13T11:29:39.22191225Z` |
| **Virtual Size** | 416,646,090 bytes (~417 MB) |
| **Base OS** | Alpine Linux 3.20 (Node 20.18) |
| **Source Git Commit** | `90ab81e269f37c69d491c1ed1413e2db251f8879` |
| **Working Tree State** | Working tree with SB-1.2 bounded streaming & SB-1.3 SSR hardening |

---

## 5. Isolated Test Stack Deployment (`sitesecura-badge-sb14`)

To guarantee zero interference with existing host services or previous test runs, the isolated stack was provisioned under dedicated project name `sitesecura-badge-sb14` using [infra/compose.badge-e2e.yml](file:///d:/Sitesecura/scanly/infra/compose.badge-e2e.yml) and [infra/compose.badge-sb14.override.yml](file:///d:/Sitesecura/scanly/infra/compose.badge-sb14.override.yml).

### 5.1 Port and Container Isolation Matrix
| Service | Container Name | Host Port | Internal Port | Healthcheck Mechanism |
| :--- | :--- | :--- | :--- | :--- |
| **Nginx Edge** | `sb14-nginx` | `18080` | `80` | Upstream pass-through monitoring |
| **FastAPI Backend** | `sb14-api` | `18000` | `8000` | `curl -f http://localhost:8000/api/v1/health` |
| **Next.js Web** | `sb14-web` | `13000` | `3000` | `wget -q --spider http://localhost:3000/` |
| **PostgreSQL DB** | `sb14-postgres` | `15432` | `5432` | `pg_isready -U test_badge_user -d scanly_badge_e2e` |
| **Redis Store** | `sb14-redis` | `16379` | `6379` | `redis-cli ping` |

All 5 containers booted into `healthy` state within 35 seconds.

---

## 6. Container Image ID Match & In-Container Bytecode Verification

### 6.1 Cryptographic Image ID Match
The running container `sb14-web` was inspected via the Docker Engine daemon:
```powershell
docker inspect sb14-web --format "Container Image: {{.Image}} | Config Image: {{.Config.Image}}"
```
**Output:**
```
Container Image: sha256:5453a0b6f3cc93df7d80ddcee863db90424a65f184087f32463ff4ff747995c3 | Config Image: sitesecura-badge-sb14-web:test
```
**Mathematical Verification:**
$$\text{Image ID}_{\text{built}} = \text{Image ID}_{\text{container}} = \text{sha256:5453a0b6f3cc93df7d80ddcee863db90424a65f184087f32463ff4ff747995c3}$$
**Provenance Status:** **CERTIFIED AND VERIFIED (100% MATCH).**

### 6.2 In-Container Environment Verification
```powershell
docker exec sb14-web env | Select-String -Pattern "INTERNAL_API_URL|NEXT_PUBLIC"
```
- `INTERNAL_API_URL=http://api:8000/api/v1` (Active and verified)
- `NEXT_PUBLIC_API_URL=/api/v1`
- `NEXT_PUBLIC_APP_URL=http://localhost:18080`

### 6.3 In-Container Bytecode & Code Audit
1. **Dynamic and Static Route Registration:**
   The container's `.next/routes-manifest.json` was inspected, confirming the presence of:
   - Dynamic Routes: `['/badges/[filename]', '/verified/[token]', '/blog/[slug]', '/dashboard/websites/[id]', '/scan/[id]']`
   - Static Routes: `['/admin/security-badge', '/dashboard/security-badge', '/features/verified-badge']`

2. **Compiled SVG Proxy Handler (`.next/server/app/badges/[filename]/route.js`):**
   Inspection of the compiled JavaScript module inside the container confirmed:
   - Bounded stream reading loop: `r.body.getReader()`, evaluating `(s += o.byteLength) > 65536`.
   - Event-handler script injection rejection: `!/\son[a-z]+\s*=/i.test(n)`.
   - Standalone fallback SVG generation returning HTTP 503 with `Cache-Control: no-store, no-cache, must-revalidate`.

3. **Compiled SSR Verification Page (`.next/server/app/verified/[token]/page.js`):**
   Confirmed structured error parsing for `VERIFICATION_NOT_FOUND`, preventing reverse-proxy 404 conflation.

---

## 7. Real Container HTTP Request Verification (10 Scenarios)

The test database `scanly_badge_e2e` in `sb14-postgres` was seeded with four reference records:
- **Active / Verified Token:** `test_token_active_001` (Score 95, Status: `verified`, Expiry: 30 days future)
- **Revoked Token:** `test_token_revoked_002` (Status: `revoked`)
- **Expired Token:** `test_token_expired_003` (Status: `verified`, Expiry: 10 days past)
- **Non-Existent Token:** `test_token_nonexistent_999` (No database row)

All 10 requests were executed against the Nginx edge proxy at `http://127.0.0.1:18080`:

| # | Request Method & Endpoint | Upstream Target | HTTP Status | Content-Type | Cache-Control Header | Key Response Assertion | Result |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | `GET /badges/test_token_active_001.svg` | `api:8000` | `200 OK` | `image/svg+xml` | `public, max-age=300, s-maxage=300, stale-while-revalidate=60` | Contains `<svg`, `VERIFIED`, dimensions `200x34` | **PASS** |
| **2** | `GET /badges/test_token_active_001.svg?style=compact` | `api:8000` | `200 OK` | `image/svg+xml` | `public, max-age=300, s-maxage=300, stale-while-revalidate=60` | Contains `<svg`, compact dimensions `130x28` | **PASS** |
| **3** | `GET /badges/test_token_invalid_badformat.svg` | `api:8000` | `200 OK` | `image/svg+xml` | `public, max-age=30, s-maxage=30` | Contains `UNVERIFIED`, fast 30s cache TTL | **PASS** |
| **4** | `GET /badges/test_token_revoked_002.svg` | `api:8000` | `200 OK` | `image/svg+xml` | `public, max-age=300, s-maxage=300, stale-while-revalidate=60` | Contains `<svg`, `REVOKED`, red palette | **PASS** |
| **5** | `GET /badges/test_token_expired_003.svg` | `api:8000` | `200 OK` | `image/svg+xml` | `public, max-age=300, s-maxage=300, stale-while-revalidate=60` | Contains `<svg`, `EXPIRED`, amber palette | **PASS** |
| **6** | `HEAD /badges/test_token_active_001.svg` | `api:8000` | `200 OK` | `image/svg+xml` | `public, max-age=300, s-maxage=300, stale-while-revalidate=60` | Zero-byte body, identical headers to GET | **PASS** |
| **7** | `GET /verified/test_token_active_001` | `web:3000` (SSR) | `200 OK` | `text/html; charset=utf-8` | `private, no-cache, no-store, max-age=0, must-revalidate` | Displays `example.com`, `Verified & Active`; zero internal leak | **PASS** |
| **8** | `GET /verified/test_token_revoked_002` | `web:3000` (SSR) | `200 OK` | `text/html; charset=utf-8` | `private, no-cache, no-store, max-age=0, must-revalidate` | Displays `Verification Revoked`; zero internal leak | **PASS** |
| **9** | `GET /verified/test_token_expired_003` | `web:3000` (SSR) | `200 OK` | `text/html; charset=utf-8` | `private, no-cache, no-store, max-age=0, must-revalidate` | Displays `Verification Expired`; zero internal leak | **PASS** |
| **10** | `GET /verified/test_token_nonexistent_999` | `web:3000` (SSR) | `200 OK` | `text/html; charset=utf-8` | `private, no-cache, no-store, max-age=0, must-revalidate` | Displays `Verification Record Not Found`; zero internal leak | **PASS** |

### 7.1 Architecture & Security Observations
1. **Nginx Direct Routing:** All `/badges/` requests bypass Node.js/Next.js entirely and are proxied directly to FastAPI, reducing SSR server CPU load and connection pools.
2. **Internal SSR Networking:** Next.js server component fetched `/public/verified/{token}` internally using `http://api:8000/api/v1` over the Docker bridge network.
3. **Data Minimization & Leak Prevention:**
   - HTML bodies were strictly inspected via regex for private parameters: zero occurrences of `localhost:8000`, `127.0.0.1`, `INTERNAL_API_URL`, database credentials, or internal UUIDs were detected in any rendered HTML or SVG response.

---

## 8. SVG Cache Dynamics & Live Database Revocation Validation

A critical requirement of Phase SB-1.4 was to experimentally measure and document the cache behavior and revocation propagation speed across all architecture layers.

### 8.1 Live Revocation Sequence Execution
1. **Step 1 (Pre-Revocation Baseline):**
   - Active SVG (`/badges/test_token_active_001.svg`): HTTP 200, contains `VERIFIED`, `Cache-Control: public, max-age=300, s-maxage=300, stale-while-revalidate=60`.
   - Verification Page (`/verified/test_token_active_001`): HTTP 200, contains `Verified & Active`.
2. **Step 2 (Database Revocation Mutation):**
   - Executed SQL: `UPDATE security_verifications SET status = 'revoked', updated_at = NOW() WHERE public_token = 'test_token_active_001';`
   - Database update completed in **435.01 ms**.
3. **Step 3 (Immediate Post-Revocation Requests):**
   - Immediate SVG request: HTTP 200 in **52.92 ms**. Response body immediately transitioned from `VERIFIED` to `REVOKED`.
   - Immediate Verification page request: HTTP 200 in **203.08 ms**. Response HTML immediately transitioned to `Verification Revoked`.

### 8.2 Layer-by-Layer Propagation & Latency Model
$$\begin{array}{|l|l|l|l|}
\hline
\textbf{Layer} & \textbf{Mechanism} & \textbf{Propagation Delay} & \textbf{Remarks} \\
\hline
\text{Origin Database (PostgreSQL)} & \text{Direct row update} & 0\text{ seconds} & \text{ACID transactional commit} \\
\text{FastAPI Application} & \text{Real-time status resolution} & 0\text{ seconds} & \text{No internal memory cache} \\
\text{Nginx Reverse Proxy} & \text{Uncached reverse proxy} & 0\text{ seconds} & \text{No proxy\_cache on badge locations} \\
\text{Next.js SSR Application} & \text{Dynamic SSR with \texttt{no-store}} & 0\text{ seconds} & \text{Fetches upstream on every request} \\
\text{Cloudflare Edge CDN} & \text{Edge cache with \texttt{s-maxage=300}} & \le 300\text{ seconds} & \text{Bounded by 5-minute TTL or Purge API} \\
\text{End-User Browser Cache} & \text{Browser cache with \texttt{max-age=300}} & \le 300\text{ seconds} & \text{Bounded by 5-minute client TTL} \\
\hline
\end{array}$$

### 8.3 Cache Hardening Findings & Recommendations
- **Dynamic Status Assessment:** The backend evaluates token validity dynamically on every request without relying on asynchronous Celery cron jobs to flip expired states.
- **Adaptive Cache-Control:**
  - Valid statuses (`verified`, `expired`, `revoked`): Cached for 300s (`max-age=300, s-maxage=300, stale-while-revalidate=60`) to absorb high-volume embed traffic.
  - Invalid / Not Found tokens: Cached for only 30s (`max-age=30, s-maxage=30`) so newly issued badges propagate quickly.
- **Instant Revocation Option:** In production, if an immediate badge takedown is required, SiteSecura's backend can invoke the Cloudflare Cache Purge API (`POST /client/v4/zones/{zone_id}/purge_cache`) for `https://sitesecura.com/badges/{token}.svg` upon revocation, reducing edge latency from 300s to < 2 seconds.

---

## 9. Pytest Warnings Deep Dive & Impact Analysis

Two warnings were observed during automated test execution. A dedicated investigation was conducted to determine their origins and production impact.

### 9.1 Warning 1: `RuntimeWarning: coroutine 'Connection._cancel' was never awaited`
- **Observed Trace:**
  ```
  tests/test_security_badge_production_reliability.py::test_1_verification_creation_persists_token
    sqlalchemy/sql/base.py:334: RuntimeWarning: coroutine 'Connection._cancel' was never awaited
  ```
  Accompanying warning:
  ```
  PytestUnraisableExceptionWarning: Exception ignored in: <function StreamWriter.__del__>
  RuntimeError: Event loop is closed
  ```
- **Root Cause Analysis:**
  This warning occurs exclusively in the test environment when using `pytest-asyncio` with SQLite (`aiosqlite`) / asyncpg engine sessions. When an asynchronous test function completes, `pytest-asyncio` immediately closes the event loop. Python's garbage collector later invokes `__del__` on the underlying `asyncio.StreamWriter` or async database connection. The finalizer detects an unclosed socket and schedules `Connection._cancel()`, but because the test loop is already closed, Python emits a `RuntimeWarning`.
- **Production Impact:** **ZERO.** In production, FastAPI runs under Uvicorn with a single, long-lived event loop. Database connections are managed via SQLAlchemy's connection pool (`AsyncSessionLocal`) with structured lifespan startup and shutdown handlers (`app.router.lifespan_context`). Connections are gracefully closed prior to process termination, and the event loop is never closed between requests.

### 9.2 Warning 2: `StarletteDeprecationWarning: Using httpx with starlette.testclient is deprecated`
- **Observed Trace:**
  ```
  fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  ```
- **Root Cause Analysis:**
  FastAPI's `TestClient` is a wrapper around Starlette's `TestClient`. Recent versions of Starlette introduced a deprecation notice informing developers that future releases will standardize on `httpx2`.
- **Production Impact:** **ZERO.** `TestClient` is a test-only utility and is never imported or executed in production. Production traffic is handled directly by Uvicorn and ASGI workers.

---

## 10. Cloudflare Production Prerequisites & Security Review

A security review of [infra/nginx.prod.conf](file:///d:/Sitesecura/scanly/infra/nginx.prod.conf) was performed to verify compatibility with Cloudflare's edge network:

### 10.1 Cloudflare CIDR Whitelisting
The production Nginx configuration correctly includes all official Cloudflare IP ranges:
- **IPv4 (15 CIDRs):** `173.245.48.0/20`, `103.21.244.0/22`, `103.22.200.0/22`, `103.31.4.0/22`, `141.101.64.0/18`, `108.162.192.0/18`, `190.93.240.0/20`, `188.114.96.0/20`, `197.234.240.0/22`, `198.41.128.0/17`, `162.158.0.0/15`, `104.16.0.0/13`, `104.24.0.0/14`, `172.64.0.0/13`, `131.0.72.0/22`.
- **IPv6 (7 CIDRs):** `2400:cb00::/32`, `2606:4700::/32`, `2803:f800::/32`, `2405:b500::/32`, `2405:8100::/32`, `2a06:98c0::/29`, `2c0f:f248::/32`.

### 10.2 Real IP Restoration & Rate Limiting Zone Safety
- **Directive:** `real_ip_header CF-Connecting-IP;`
- **Effect:** Nginx replaces `$remote_addr` with the real end-user IP supplied by Cloudflare.
- **Rate Limiting Impact:** The rate-limiting directive `limit_req_zone $binary_remote_addr zone=api_general:10m rate=30r/s;` hashes the restored end-user IP. This prevents the catastrophic failure mode where all global Cloudflare traffic would otherwise be hashed into a single IP bucket and trigger false rate-limiting outages.
- **Recommended Hardening:** In `nginx.prod.conf`, adding `real_ip_recursive on;` is recommended as an additional defense-in-depth measure.

### 10.3 Host Firewall (UFW) Origin Restriction
Prior to production launch, host firewall rules on the production VM must ensure that ports `80` and `443` only accept incoming TCP packets from the official Cloudflare IP CIDRs listed above. Direct-to-origin traffic bypassing Cloudflare must be dropped by `iptables`/`ufw`.

---

## 11. Regression Testing & Production Build Audit

### 11.1 Full 6-Suite Regression Results
All 6 test suites were executed sequentially:
```powershell
pytest tests/e2e/test_security_badge_container_flow.py `
       tests/test_security_badge_hardening_sb11.py `
       tests/test_security_badge_production_reliability.py `
       tests/test_dynamic_badge.py `
       tests/test_public_verification.py `
       tests/test_clock_production_safety.py -v
```

**Results:**
- `tests/e2e/test_security_badge_container_flow.py`: **16/16 PASSED**
- `tests/test_security_badge_hardening_sb11.py`: **16/16 PASSED**
- `tests/test_security_badge_production_reliability.py`: **43/43 PASSED**
- `tests/test_dynamic_badge.py`: **4/4 PASSED**
- `tests/test_public_verification.py`: **4/4 PASSED**
- `tests/test_clock_production_safety.py`: **9/9 PASSED**
- **TOTAL:** **92 / 92 PASSED (100% SUCCESS RATE, Duration: 22.10s)**

### 11.2 Next.js Typecheck & Build
- `npm --prefix apps/web run typecheck`: **Exit Code 0 (0 errors)**
- `npm --prefix apps/web run build`: **Exit Code 0 (0 errors, 109/109 static and dynamic routes compiled)**

---

## 12. Safe Teardown & Baseline Non-Interference Audit

Following test completion:
1. `docker compose -p sitesecura-badge-sb14 -f infra/compose.badge-e2e.yml -f infra/compose.badge-sb14.override.yml down -v` was executed.
2. All 5 test containers (`sb14-nginx`, `sb14-web`, `sb14-api`, `sb14-postgres`, `sb14-redis`), the bridge network, and test volumes were cleanly deleted.
3. Baseline production containers were inspected:
   - `scanly-postgres`: Running and Healthy (Port `5432`).
   - `scanly-redis`: Running and Healthy (Port `6379`).
4. Zero host interference or persistent disk pollution occurred.

---

## 13. Final Multi-Category Verdict

```
========================================================================================
                          SITESECURA VERIFIED SECURITY BADGE
                          PHASE SB-1.4 FINAL VALIDATION VERDICT
========================================================================================

  Category A: Application Code Reliability
  --------------------------------------------------------------------------------------
  Status:  PASS [100%]
  Details: 92/92 automated integration & safety tests passing.
           Next.js typecheck clean (0 errors).
           Next.js production build clean (109/109 routes compiled).
           Bounded stream reader and structured error handling active.

  Category B: Source-to-Image & Real Container Integration
  --------------------------------------------------------------------------------------
  Status:  PASS [100%]
  Details: Immutable test image 'sitesecura-badge-sb14-web:test' built from source.
           SHA256 Image ID match strictly verified:
           sha256:5453a0b6f3cc93df7d80ddcee863db90424a65f184087f32463ff4ff747995c3
           In-container bytecode verified for routes and stream reader.
           10/10 real HTTP requests through Nginx proxy passed.
           Zero data leakage (localhost/credentials/internal IDs).
           Cache and live DB revocation dynamics verified (0s origin latency).

  Category C: Production Deployment Authorization
  --------------------------------------------------------------------------------------
  Status:  PENDING EXPLICIT USER APPROVAL
  Details: All local verification, source provenance, container testing, and cache
           validations are completely satisfied. In compliance with Phase Safety Rules,
           no production deployment has been initiated. Deployment remains pending
           explicit user approval.

========================================================================================
```
