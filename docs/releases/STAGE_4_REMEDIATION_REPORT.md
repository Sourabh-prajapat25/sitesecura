# Stage 4 Release Blocker Remediation & Revalidation Report

**Release Candidate ID:** `sitesecura-rc-2026-12`  
**Isolated RC Worktree:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, base `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, Alembic `031_featured_badges`)  
**Protected Source Worktree:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, base `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`, `1,158` pre-existing dirty entries untouched)  
**Stage 4 Final Verdict:** **BLOCKED BY ENVIRONMENT** *(all in-scope software, exporter, rate-limiter, logger, and test portability/drift defects resolved in RC; live Docker/PostgreSQL 16/Redis 7 validation could not execute locally due to non-elevated Windows service constraints)*

---

## 1. Stage 3 Baseline & Stage 4 Scope

- **Stage 3 Baseline (`D:\Sitesecura\scanly-rc-2026-12`):** `283` paths (`277` base RC files + `4` Stage 3 reports + `2` Stage 3 allowlists), `alembic heads` = `031_featured_badges (head)`.
- **Excluded Scope (`BLK-001` — Dodo Payments):** Marked **`OUT OF SCOPE — OWNER-CONFIRMED ENVIRONMENT CONFIGURATION`** per Stage 4 Section 2. Zero changes were made to `ENABLE_DODO`, Dodo keys/webhook secrets/product IDs/environment config, `DodoPaymentProvider`, Razorpay logic, pricing UI, USD visibility, or payment routing.

---

## 2. Workstream Outcomes

### Workstream A — `BLK-002` Infrastructure Diagnosis & Blocked Execution
- **Diagnosis (Read-Only Host Audit):**
  - `Docker Desktop.exe` exists at `C:\Program Files\Docker\Docker\Docker Desktop.exe` (`docker` CLI `29.7.2`), and WSL2 distro `docker-desktop` exists in state `Stopped` (`Version 2`).
  - Windows service `com.docker.service` is `Stopped` (`StartType: Manual`). Attempting `Start-Service com.docker.service` in a non-elevated shell failed with `Cannot open com.docker.service service on computer '.'`. Attempting headless `Docker Desktop.exe` startup did not start `//./pipe/dockerDesktopLinuxEngine`.
  - Native `psql` and `redis-cli` binaries are absent; ports `5432` and `6379` had zero listening processes.
- **Outcome:** Container builds (`docker-compose.prod.yml`), live PostgreSQL 16 `001 -> 031` migrations (including `005_add_ai_generations.py` inspector DDL), and live Redis 7 / Celery Worker & Beat runs remain **BLOCKED BY ENVIRONMENT**.

### Workstream B — `BLK-003` Staging Exporter & Canonical Manifest
- **Evidence Inspected:** Inspected [scripts/export_staging_release.py](file:///D:/Sitesecura/scanly-rc-2026-12/scripts/export_staging_release.py) (`L1-500`), [tests/test_og6c_staging_release_gate.py](file:///D:/Sitesecura/scanly-rc-2026-12/tests/test_og6c_staging_release_gate.py), `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv`, and `docs/releases/PRODUCTION_RELEASE_MANIFEST.md` (`L437`, `L469`). `export_staging_release.py` never parsed rows from `PHASE1J_RELEASE_MANIFEST.csv`; it only copied it via `ALLOWLIST_ROOT_FILES`. `PRODUCTION_RELEASE_MANIFEST.md` formally superseded the historical Phase 1I–1S CSV manifest in Stages 2–3.
- **Remediation (Option B):** Updated `ALLOWLIST_ROOT_FILES` in `scripts/export_staging_release.py` from `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` to `docs/releases/PRODUCTION_RELEASE_MANIFEST.md`, and strengthened `test_clean_release_exporter_excludes_secrets_and_is_deterministic` in `tests/test_og6c_staging_release_gate.py` to assert presence of `PRODUCTION_RELEASE_MANIFEST.md` and absence of `PHASE1J_RELEASE_MANIFEST.csv`.
- **Verification:** Dual consecutive runs of `scripts/export_staging_release.py --release-id stage4det-001` exited `0` (`21.20s` and `21.09s`) with identical deterministic tarball SHA-256 (`d8212856ede16f3878aa5894fd95117a91eee9fc9980b803e3deb8f574157acc`). All `7` non-Docker tests in `tests/test_og6c_staging_release_gate.py` pass.

### Workstream C — `BLK-004` Security Review, Dependency Audit & Redis Connection Timeout
- **C1 Historical Firebase API Key (`b68fa8a:.env.example` L41):** Confirmed key is a 39-character browser Web API key (`sha256_prefix=748d157a4e63cc5f`) for project `scanly-user` (NOT a Firebase Admin service-account private key; `# FIREBASE_PRIVATE_KEY` in commit history is empty `""`). Working-tree `.env.example` is sanitized (`your_firebase_web_api_key`), and **`0` occurrences exist in `D:\Sitesecura\scanly-rc-2026-12`**. Google Cloud referrer/API restrictions could not be verified offline (`EXTERNAL VERIFICATION REQUIRED`).
- **C2 `npm audit --omit=dev` Triage:** Fresh RC audit reports `16` advisories (`2 critical`, `7 high`, `7 moderate`) across `next@14.2.35`, `firebase@10.14.1`, `websocket-driver@0.7.5`, `undici@6.19.7`, `postcss@8.5.26`, `source-map-js@1.2.1`, and `protobufjs@7.6.5`. Critical/high fixes require semver-major upgrades (`next@16.5.3`, `firebase@13.5.1`). Runtime code imports only `firebase/app` and `firebase/auth` (not RTDB/`faye-websocket`/`websocket-driver` or `@firebase/firestore`). Per Stage 4 constraints, no forced/major lockfile upgrades were applied (`DEPENDENCY RISK` retained with upgrade roadmap in [STAGE_4_REMAINING_RISKS.md](file:///D:/Sitesecura/scanly/docs/releases/STAGE_4_REMAINING_RISKS.md)).
- **C3 Redis Rate-Limiter Connection Timeout:** Updated `get_redis_client()` in [rate_limit.py](file:///D:/Sitesecura/scanly-rc-2026-12/apps/api/app/core/rate_limit.py#L21-L32) to configure `socket_connect_timeout=0.5, socket_timeout=2.0`, preserving existing fail-open/fail-closed policy. Added [test_rate_limit_timeout.py](file:///D:/Sitesecura/scanly-rc-2026-12/tests/test_rate_limit_timeout.py) (`3 passed` in `6.83s`).

### Workstream D — `BLK-005` Test Portability & Drift Remediation
- **D1 (`tests/frontend_featured_badges.test.ts`):** Replaced hardcoded `D:/Sitesecura/scanly/apps/web/package.json` on line 5 with `new URL("../apps/web/package.json", import.meta.url)`. Passed `7/7` from RC root, `apps/web`, and `C:\Users\soura`.
- **D2 (`tests/test_pay6_admin_subscriptions_and_schema.py`):** Updated `test_workstream_b_alembic_single_head_and_orm_parity` to assert single head `031_featured_badges` (`len(chain) == 31`) and `031 -> 030 -> 029 -> 028` ancestry without dropping any ORM/index checks.
- **D3 (`can_cancel_immediate`):** Verified [admin_service.py](file:///D:/Sitesecura/scanly-rc-2026-12/apps/api/app/services/admin_service.py#L771-L789) is intentionally fail-closed (`can_cancel_immediate=False` when `DODO_API_KEY` is unconfigured/placeholder in RC). Left production billing logic untouched; updated `test_overview_currency_isolation_and_directory_filters` to assert `False` when `DODO_API_KEY=None` and `True` under safe monkeypatched test key `"dodo_test_key_pay6_unit"`. `test_pay6_admin_subscriptions_and_schema.py`: `5 passed`.
- **D4 (`test_mr10_deploy_rollback_recovery.py` empty `caplog`):** Identified root cause in [alembic/env.py](file:///D:/Sitesecura/scanly-rc-2026-12/apps/api/alembic/env.py#L29): `fileConfig(config.config_file_name)` defaulted to `disable_existing_loggers=True`, silently disabling pre-imported `app.*` loggers whenever an earlier test in the same pytest process ran programmatic Alembic upgrades. Fixed via `fileConfig(config.config_file_name, disable_existing_loggers=False)`. Verified cross-test `caplog` capture in full combined `SUITE_3A` (`174 passed, 0 failed`).
- **D5 (`test_docs_phase_d3.py` & `test_docs_phase_d4.py`):** Root cause was missing Redis connection timeouts across `60+` requests and per-test `clear_rate_limits` / `prepare_d4_test_environment` Redis fixtures against offline Redis. Fixed `rate_limit.py` (`socket_connect_timeout=0.5, socket_timeout=2.0`) and both Redis test fixtures (`socket_connect_timeout=0.25, socket_timeout=0.5`). Cold timing: D3 `54.95s` (`13 passed`), D4 `49.78s` (`10 passed`), combined `90.50s` (`23 passed`).

### Workstream E — Featured On Regression & Visual/A11y Validation
- **Backend & API (`test_featured_badges_api.py`):** `20 passed` (admin CRUD, RBAC, upload/external/custom-emblem/text-pill/parsed-snippet, SVG/URL sanitization, SSRF, audit logs, public active filtering).
- **Frontend Unit (`tests/frontend_featured_badges.test.ts`):** `7 passed`.
- **Live `next start` E3 Revalidation & E4 Playwright + Axe:** Unauthorized `POST /api/revalidate/featured-badges` returned `401`; authorized revalidation returned `200`; badge state transitions (`4` active -> `1` active static -> `0` hidden) updated homepage SSR output cleanly; all `9` responsive viewports (`320x640` to `1920x1080`) passed with `overflowX=false`; `prefers-reduced-motion: reduce` confirmed `animationName=none`; `@axe-core/playwright` reported **`0` violations** (`0` critical/serious).

---

## 3. Changed File Inventory (`D:\Sitesecura\scanly-rc-2026-12` Only)

Application and test files in `D:\Sitesecura\scanly` were **not** modified (`1,158` original working-tree entries preserved; only Stage 4 deliverables under `docs/releases/` were written to both worktrees).

| File (in `D:\Sitesecura\scanly-rc-2026-12`) | Before SHA-256 | After SHA-256 | Scope / Reason |
|---|---|---|---|
| `scripts/export_staging_release.py` | `858084f8e558ca6a4be8ca3a6db825f11962e53d169e7b3bc0ebefe363638c3c` | `0fb075d76cde7e16a16bcddc0baea66574208424408b65391b63eb3d0f4af784` | `BLK-003`: Point `ALLOWLIST_ROOT_FILES` to `docs/releases/PRODUCTION_RELEASE_MANIFEST.md` |
| `tests/test_og6c_staging_release_gate.py` | `d5f4b87a9f3cae10b0f9627f1f3e532ecf7ed895475b519b481c8ca39fd41883` | `c0d98c814defc6b5db07e0580f753cf817cd4d637f908f84c6c583c656384b7c` | `BLK-003`: Verify canonical manifest inclusion & CSV exclusion in export test |
| `apps/api/app/core/rate_limit.py` | `c6c6b287a7fcd7336e19b68da884bc80e4f2e0d703979e7c1366a959ec259527` | `fcb0f7bb572c34e39f561959d3a6fc6d820bf92fd1d45f52f391a6b9417e2103` | `C3`/`D5`: Add `socket_connect_timeout=0.5, socket_timeout=2.0` |
| `tests/test_rate_limit_timeout.py` | *(new)* | `4ff64d00cdc4d29c3e2c34569d3351c43d69df85663a2db7c50b445a35cf2bf7` | `C3`: New regression suite for Redis connect timeout, policy & recovery |
| `apps/api/alembic/env.py` | `95654ab60a58420da73d893e6e1d4a58bbb8048ce00256785d3c1c7b50e737b` | `c3ab47624494284ca75fc8759c3b31f3909e5b9e871e0f0c11608a237e7793ab` | `D4`: Pass `disable_existing_loggers=False` to `fileConfig` |
| `tests/frontend_featured_badges.test.ts` | `360aa2fb4f5ea56a0ddcebfdc9796092ab1909dffaa599c1543bae5153e2c0a9` | `4ba2ae9dd523e80726c9ca0d31e58b5182bad8ae1d6ea089fd5461f0b078805b` | `D1`: Use `new URL("../apps/web/package.json", import.meta.url)` |
| `tests/test_pay6_admin_subscriptions_and_schema.py` | `89fe6b98ca3da0898203d71579cc25d9ef269c5a58fe716b0f568867f0136f1b` | `b4b73715a6155b5d8805946f74af8dbbd7d4cbd0a4998618ca8347a0ca962b2d` | `D2`/`D3`: Update head check (`031`), assert fail-closed `False` + test-key `True` |
| `tests/test_docs_phase_d3.py` | `7704724fe473edd6c4c313aec896c18e6da9224f3660e298ca837859a3e7e704` | `19d9589b3d7e85d9c231ef9edfef8a2fe4dfbc228f407c5fc9a19f10a8bf04c` | `D5`: Add bounded `socket_connect_timeout`/`socket_timeout` to Redis fixture |
| `tests/test_docs_phase_d4.py` | `7e49f664b585fbfbbc258f0f2c7cd9f94ae43836f1a134c54a8ee024aa80e27c` | `36b9d324a5695211aeb245b95f2b651a50faf55a7ad33d82318b8fda745fb687` | `D5`: Add bounded `socket_connect_timeout`/`socket_timeout` to Redis fixture |
