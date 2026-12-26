# Stage 6 RC-to-Source Integration Review

**Release Candidate Workspace:** `D:\Sitesecura\scanly-rc-2026-12` (`release/sitesecura-consolidated-2026-12`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  
**Protected Source Workspace:** `D:\Sitesecura\scanly` (`restore/original-homepage-design`, HEAD `b68fa8ac91c4991d75ac7d1abd4aac1d19211c6d`)  
**Integration Governance Status:** **`AWAITING OWNER APPROVAL`**  
**Source Workspace Mutation Confirm:** Zero files modified, copied, merged, staged, committed, or synchronized into `D:\Sitesecura\scanly` during Stage 6 (`SRC_STATUS=1174` unchanged from Stage 5 baseline).

---

## 1. Stage 4 Nine-File Allowlist Verification (Unchanged Since Stage 5)

All `9` Stage 4 remediation files were re-hashed in Stage 6 and match `STAGE_4_RELEASE_ALLOWLIST.json` bit-for-bit (`0` drift, `0` source conflicts):

| # | Relative Path | RC SHA-256 (Stage 4 / Stage 5 / Stage 6) | Source `D:\Sitesecura\scanly` SHA-256 | Source Sync Status |
|---|---|---|---|---|
| 1 | `scripts/export_staging_release.py` | `0fb075d76cde7e16a16bcddc0baea66574208424408b65391b63eb3d0f4af784` | `858084f8e558ca6a4be8ca3a6db825f11962e53d169e7b3bc0ebefe363638c3c` | `AWAITING OWNER APPROVAL` |
| 2 | `tests/test_og6c_staging_release_gate.py` | `c0d98c814defc6b5db07e0580f753cf817cd4d637f908f84c6c583c656384b7c` | `d5f4b87a9f3cae10b0f9627f1f3e532ecf7ed895475b519b481c8ca39fd41883` | `AWAITING OWNER APPROVAL` |
| 3 | `apps/api/app/core/rate_limit.py` | `fcb0f7bb572c34e39f561959d3a6fc6d820bf92fd1d45f52f391a6b9417e2103` | `9ebde8c96c80825a98f687e0bc89cbc18fe69c664fc0764b123696557c798a37` | `AWAITING OWNER APPROVAL` |
| 4 | `tests/test_rate_limit_timeout.py` | `4ff64d00cdc4d29c3e2c34569d3351c43d69df85663a2db7c50b445a35cf2bf7` | `ABSENT` | `AWAITING OWNER APPROVAL` |
| 5 | `apps/api/alembic/env.py` | `c3ab47624494284ca75fc8759c3b31f3909e5b9e871e0f0c11608a237e7793ab` | `72f3ef93146ca9cdbc8f9d5eb4dcccbdbf7f60fa162bccde7390463b9bb66195` | `AWAITING OWNER APPROVAL` |
| 6 | `tests/frontend_featured_badges.test.ts` | `4ba2ae9dd523e80726c9ca0d31e58b5182bad8ae1d6ea089fd5461f0b078805b` | `360aa2fb4f5ea56a0ddcebfdc9796092ab1909dffaa599c1543bae5153e2c0a9` | `AWAITING OWNER APPROVAL` |
| 7 | `tests/test_pay6_admin_subscriptions_and_schema.py` | `b4b73715a6155b5d8805946f74af8dbbd7d4cbd0a4998618ca8347a0ca962b2d` | `faa3df7858860c5e9a5e492a3b51256fc5dcfa2cf72b7466b1953b7fd314e6ca` | `AWAITING OWNER APPROVAL` |
| 8 | `tests/test_docs_phase_d3.py` | `19d9589b3d7e585d9c231ef9edfef8a2fe4dfbc228f407c5fc9a19f10a8bf04c` | `7704724fe473edd6c4c313aec896c18e6da9224f3660e298ca837859a3e7e704` | `AWAITING OWNER APPROVAL` |
| 9 | `tests/test_docs_phase_d4.py` | `36b9d324a5695211aeb245b95f2b651a50faf55a7ad33d82318b8fda745fb687` | `7e49f664b585fbfbbc258f0f2c7cd9f94ae43836f1a134c54a8ee024aa80e27c` | `AWAITING OWNER APPROVAL` |

---

## 2. Stage 6 Additional Remediation Files (`AWAITING OWNER APPROVAL`)

Four additional files were repaired/hardened in `D:\Sitesecura\scanly-rc-2026-12` during Stage 6 (`0` conflicts against `D:\Sitesecura\scanly`, where all `4` remain at their pre-Stage 6 baseline):

| # | Relative Path | Classification | RC Final SHA-256 | Source `D:\Sitesecura\scanly` SHA-256 | Source Sync Status |
|---|---|---|---|---|---|
| 10 | `tests/test_mr10_deploy_rollback_recovery.py` | `TEST_ONLY` | `44d92d285bec84d67b320dde15a504c0f53aa5578e6fcfe830f274a2827317d5` | `9da94d3c87d4efd83edbcc72388bd6b5d451f87a41dfa8f9908ecfa88ddd8235` | `AWAITING OWNER APPROVAL` |
| 11 | `tests/test_monitoring_mr21_integration.py` | `TEST_ONLY` | `c343a69e348de1afe5301a2b53fedbd651693344fbde58526ee41464027d0597` | `7c8184d68659280b12b496f0354e3874e94a68204efd1e802f98328202be5fc3` | `AWAITING OWNER APPROVAL` |
| 12 | `apps/api/app/services/monitoring_incident_service.py` | `PRODUCTION_CODE` | `a9d099de200451bd547c856b532d209feacd613e9c596dbb883fca46bb8f9b91` | `32faa6255fd63553087a90b4133119ddd6d903c78f45dc9812257caea776a2cc` | `AWAITING OWNER APPROVAL` |
| 13 | `infra/Dockerfile.web` | `INFRASTRUCTURE` | `b7bdb96be25d7f05108e2823c188a3f8f3b4b71f668d234820567237dd4cbf13` | `9732613bdf6db1ac5db2a8931679b10183724d8d173d8457bed5dd8ad5f3d6c5` | `AWAITING OWNER APPROVAL` |

*(Combined Release Integration Package = `9` Stage 4 files + `4` Stage 6 files = `13` total remediation files ready for owner-approved sync into `D:\Sitesecura\scanly`.)*
