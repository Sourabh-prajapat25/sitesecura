# Stage 7.2 — CMS Shared-State Test Isolation Remediation

**Affected Suites:** `tests/test_cms_phase1_performance.py`, `tests/test_docs_phase_d3.py`, `tests/test_docs_phase_d4.py`  
**Modified Files:** `tests/test_docs_phase_d3.py`, `tests/test_docs_phase_d4.py`

---

## 1. Root Cause Established (Exact Mechanism)

Bisecting Batch D (`d1..d4` paired individually before `test_cms_phase1_performance.py`) proved `test_docs_phase_d1` and `test_docs_phase_d2` passed cleanly (`10/10`, `15/15`), while `test_docs_phase_d3.py` and `test_docs_phase_d4.py` deterministically broke `test_cms_phase1_performance.py:260` (`assert 'long-guide-...' in {}`):

1. At **module import time** (`tests/test_docs_phase_d3.py:98-103`), `d3` overwrote `session_module.get_db = d3.override_get_db` and `session_module.get_sync_db = d3.override_get_sync_db` directly on `app.db.session` without restoration. (`test_docs_phase_d4.py:107-108` repeated the un-restored mutation inside `prepare_d4_test_environment()`.)
2. When pytest subsequently imported `test_cms_phase1_performance.py` (`from app.db.session import get_db, get_sync_db`), `test_cms_phase1_performance.get_db` bound to **`d3.override_get_db`** instead of the canonical `app.db.session.get_db` function object referenced by `cms.list_blog_posts` (`Depends(get_db)`).
3. Consequently, `test_cms_phase1_performance`'s `app.dependency_overrides[get_db]` registered under the wrong key (`d3.override_get_db`), leaving `GET /api/v1/blog/posts` reading `test_docs_d3.sqlite3` (`items: []`) instead of `test_cms_phase1_perf.sqlite3`.

---

## 2. Minimal Root-Cause Fix

- **`tests/test_docs_phase_d3.py`:** Removed module-level `app.dependency_overrides` and `session_module.get_db`/`get_sync_db` mutations; moved `app.dependency_overrides[get_db]` / `get_sync_db` and `monkeypatch.setattr(session_module, "AsyncSessionLocal" / "SyncSessionLocal", ...)` inside function-scoped `autouse=True` fixture `prepare_d3_test_environment(monkeypatch)` with `yield` + `app.dependency_overrides.clear()` teardown (never mutating `session_module.get_db` or `get_sync_db`).
- **`tests/test_docs_phase_d4.py`:** Removed `session_module.get_db` / `get_sync_db` mutations from `prepare_d4_test_environment(monkeypatch)`, used `monkeypatch.setattr` for `AsyncSessionLocal` / `SyncSessionLocal`, and added `yield` + `app.dependency_overrides.clear()`.

---

## 3. Validation Results

| Verification Run | Result |
|---|---|
| `BATCH D` Normal Order (`8` files, clean CPU) | **`56 passed, 0 failed` (`BATCH_D_NORMAL_CLEAN_EXIT=0`, `27.76s`)** *(Note: during an earlier run overlapped with heavy Docker BuildKit image layer export, `test_feedback_rate_limiting` & `test_d4_feedback_flood_rate_limit` hit transient localhost Redis timeout fallbacks while `test_cms_phase1_performance` still passed; isolated clean run passed `56/56`)* |
| `BATCH D` Reverse Order (`8` files) | **`56 passed, 0 failed` (`BATCH_D_REVERSE_EXIT=0`, `19.64s` / `30.85s`)** |
| Isolated `test_cms_phase1_performance.py` (3 consecutive repeatability runs) | **`6/6 PASS` × 3 (`CMS_REPEAT_1=0`, `CMS_REPEAT_2=0`, `CMS_REPEAT_3=0`)** |
