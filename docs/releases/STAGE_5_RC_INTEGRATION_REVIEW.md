# Stage 5 Release Candidate Integration Review (3-Way Diff & Approval Plan)

**Source Repository:** `D:\Sitesecura\scanly` (`restore/original-homepage-design` @ `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  
**Release Candidate Worktree:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12` @ `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  
**Governance Status:** **`AWAITING OWNER APPROVAL`** — Zero Stage 4 RC files have been written back or overwritten in `D:\Sitesecura\scanly`.  

---

## 1. Repository & Worktree Baseline Verification

| Metric | `D:\Sitesecura\scanly` (Source) | `D:\Sitesecura\scanly-rc-2026-12` (RC) |
|---|---|---|
| Git Branch | `restore/original-homepage-design` | `release/sitesecura-consolidated-2026-12` |
| Git `HEAD` | `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d` | `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d` |
| Total Working Tree Entries (Pre-Stage 5 Docs, `-uall`) | `1165` (`M=202`, `??=963`) | `294` (`M=205`, `??=89`) |
| RC Matches `STAGE_4_RELEASE_ALLOWLIST.json` SHA-256 | N/A | **`True` (all `9/9` files exact SHA match)** |
| Source Files Still Match Pre-Stage 4 Baseline (`HEAD` or `S3`) | **`True` (`0` conflicting edits in source)** | Clean rebase/sync ready (`0` 3-way merge conflicts) |

---

## 2. Three-Way Comparison of All Nine Stage 4 Remediation Files

| # | Relative Path | Source State (`HEAD` / `S3`) | Source SHA-256 | RC SHA-256 | Summary of Exact Diff & Purpose | Recommended Sync Action |
|---|---|---|---|---|---|---|
| 1 | `scripts/export_staging_release.py` | `??` (S3 match) | `858084f8e558ca6a4be8ca3a6db825f11962e53d169e7b3bc0ebefe363638c3c` | `0fb075d76cde7e16a16bcddc0baea66574208424408b65391b63eb3d0f4af784` | Replaces excluded `docs/deployment/PHASE1J_RELEASE_MANIFEST.csv` with `docs/releases/PRODUCTION_RELEASE_MANIFEST.md` in `OPTIONAL_TRACKED_RELEASE_FILES` (`9` diff lines) — **BLK-003**. | **Approve copy RC -> Source** |
| 2 | `tests/test_og6c_staging_release_gate.py` | `??` (S3 match) | `d5f4b87a9f3cae10b0f9627f1f3e532ecf7ed895475b519b481c8ca39fd41883` | `c0d98c814defc6b5db07e0580f753cf817cd4d637f908f84c6c583c656384b7c` | Asserts exported artifact contains `docs/releases/PRODUCTION_RELEASE_MANIFEST.md` and excludes `PHASE1J_RELEASE_MANIFEST.csv` (`9` diff lines) — **BLK-003**. | **Approve copy RC -> Source** |
| 3 | `apps/api/app/core/rate_limit.py` | `CLEAN_AT_HEAD` | `9ebde8c96c80825a98f687e0bc89cbc18fe69c664fc0764b123696557c798a37` | `fcb0f7bb572c34e39f561959d3a6fc6d820bf92fd1d45f52f391a6b9417e2103` | Adds `socket_connect_timeout=0.5, socket_timeout=2.0` to `redis.from_url(...)` (`14` diff lines), preventing offline-Redis multi-second TCP hangs while preserving production `503` fail-closed policy — **BLK-004 (C3)**. | **Approve copy RC -> Source** |
| 4 | `tests/test_rate_limit_timeout.py` | Absent in source | `ABSENT` | `4ff64d00cdc4d29c3e2c34569d3351c43d69df85663a2db7c50b445a35cf2bf7` | Dedicated regression suite verifying Redis connect timeout (`0.5s`), prod fail-closed `503`, dev bounded fallback, and automatic recovery — **BLK-004 (C3)**. | **Approve copy RC -> Source** |
| 5 | `apps/api/alembic/env.py` | `CLEAN_AT_HEAD` | `72f3ef93146ca9cdbc8f9d5eb4dcccbdbf7f60fa162bccde7390463b9bb66195` | `c3ab47624494284ca75fc8759c3b31f3909e5b9e871e0f0c11608a237e7793ab` | Passes `disable_existing_loggers=False` to `fileConfig(...)` so programmatic Alembic runs preserve `caplog` and upstream loggers (`test_mr10`) — **BLK-005 (D4)**. | **Approve copy RC -> Source** |
| 6 | `tests/frontend_featured_badges.test.ts` | `??` (S3 match) | `360aa2fb4f5ea56a0ddcebfdc9796092ab1909dffaa599c1543bae5153e2c0a9` | `4ba2ae9dd523e80726c9ca0d31e58b5182bad8ae1d6ea089fd5461f0b078805b` | Replaces hardcoded `D:\Sitesecura\scanly\apps\web\package.json` lookup with `new URL("../apps/web/package.json", import.meta.url)` for worktree/CI portability — **BLK-005 (D1)**. | **Approve copy RC -> Source** |
| 7 | `tests/test_pay6_admin_subscriptions_and_schema.py` | `CLEAN_AT_HEAD` | `faa3df7858860c5e9a5e492a3b51256fc5dcfa2cf72b7466b1953b7fd314e6ca` | `b4b73715a6155b5d8805946f74af8dbbd7d4cbd0a4998618ca8347a0ca962b2d` | Updates schema assertion from `030` (`30`) to `031_featured_badges` (`31`) and explicitly tests `DODO_API_KEY=None` (`False`) vs test key (`True`) (`41` diff lines) — **BLK-005 (D2–D3)**. | **Approve copy RC -> Source** |
| 8 | `tests/test_docs_phase_d3.py` | `M` (S3 match) | `7704724fe473edd6c4c313aec896c18e6da9224f3660e298ca837859a3e7e704` | `19d9589b3d7e585d9c231ef9edfef8a2fe4dfbc228f407c5fc9a19f10a8bf04c` | Adds `socket_connect_timeout=0.25, socket_timeout=0.5` to cleanup Redis client (`13` diff lines) — **BLK-005 (D5)**. | **Approve copy RC -> Source** |
| 9 | `tests/test_docs_phase_d4.py` | `M` (S3 match) | `7e49f664b585fbfbbc258f0f2c7cd9f94ae43836f1a134c54a8ee024aa80e27c` | `36b9d324a5695211aeb245b95f2b651a50faf55a7ad33d82318b8fda745fb687` | Adds `socket_connect_timeout=0.25, socket_timeout=0.5` to cleanup Redis client (`13` diff lines) — **BLK-005 (D5)**. | **Approve copy RC -> Source** |

---

## 3. Exact Controlled Sync Procedure (For Owner Execution After Approval)

Because **`0` conflicts** exist between `D:\Sitesecura\scanly` and `D:\Sitesecura\scanly-rc-2026-12` on any of the `9` files, copying the `9` files from `RC -> SOURCE` preserves all unrelated working-tree work cleanly:

```powershell
$rc = "D:\Sitesecura\scanly-rc-2026-12"
$src = "D:\Sitesecura\scanly"
$files = @(
  "scripts\export_staging_release.py",
  "tests\test_og6c_staging_release_gate.py",
  "apps\api\app\core\rate_limit.py",
  "tests\test_rate_limit_timeout.py",
  "apps\api\alembic\env.py",
  "tests\frontend_featured_badges.test.ts",
  "tests\test_pay6_admin_subscriptions_and_schema.py",
  "tests\test_docs_phase_d3.py",
  "tests\test_docs_phase_d4.py"
)
foreach ($f in $files) { Copy-Item (Join-Path $rc $f) (Join-Path $src $f) -Force }
```

**Execution Note:** Not run in Stage 5 per owner-approval gate (`AWAITING OWNER APPROVAL`).
