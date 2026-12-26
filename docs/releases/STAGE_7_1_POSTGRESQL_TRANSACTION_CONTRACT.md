# Stage 7.1 — PostgreSQL Transaction Contract & Concurrency Verification

**Reviewed Scope:** `apps/api/app/services/monitoring_incident_service.py`, `apps/api/app/services/monitoring_service.py`  
**Contract Tests:** `tests/test_stage7_1_firebase_and_transaction_contract.py` + `s71_pg_concurrency_matrix.py` against `sitesecura-stage71-pg` (`postgres:16-alpine`, `127.0.0.1:55432/scanly_stage71`, Alembic `031_featured_badges (head)`)

---

## 1. Documented Transaction & Lock Ownership Contract

1. **Lock Order:** `record_availability_probe_result()` acquires an explicit `FOR UPDATE` row lock on `Monitoring` and refreshes `mon` (`sync_db.refresh`) before reading or mutating `consecutive_down_count` / `availability_status` or querying/opening `MonitoringIncident`.
2. **Caller Separation (`monitoring_service.py`):** Sole production caller (`L1281`) commits scan completion first (`sync_db.commit()`), refreshes `mon`, and then calls `record_availability_probe_result()`.
3. **Internal Commit Ownership:** `record_availability_probe_result()` owns and commits the locked `Monitoring` + `MonitoringIncident` transition directly (`db.in_transaction()` is `False` on normal return; an outer `db.rollback()` after return cannot undo the committed state transition).
4. **Atomicity on Failure:** Any exception before or during commit triggers rollback leaving zero partial incident inserts or counter drift.
5. **Database Constraint Enforcement:** Partial unique index `uq_monitoring_incidents_one_open_per_website` on `(website_id) WHERE (status = 'open')` guarantees at most one open incident per website under arbitrary concurrency.

---

## 2. Stage 7.1 Verification Evidence

- **`pg_stat_database.deadlocks` (`scanly_stage71`):** `DEADLOCKS_BEFORE=0` -> `DEADLOCKS_AFTER=0`.
- **9-Scenario PostgreSQL 16 Stress Matrix (`s71_pg_concurrency_matrix.py`, `MATRIX_EXIT=0`):**
  1. Concurrent failure counters (`wave1_count=6`, `wave2_count=12`, `failure_count_on_incident=12`): **PASS**
  2. Single open incident under `5` rounds × `6` processes (`multiprocessing.Barrier(6)`, `threshold=1`): **`5/5` rounds `open_cnt=1` — PASS**
  3. Concurrent `UP` recovery (`worker_recovered_returns=1`, `open_after=0`, `recovered_after=1`): **PASS**
  4. Duplicate post-recovery `UP` probes (`6/6` `None`): **PASS**
  5. Mixed `3 DOWN + 3 UP` waves (`from_clean` & `from_open_incident`): **PASS**
  6. Outer rollback vs internal commit (`in_transaction_after_call=false`, `1` incident persisted): **PASS**
  7. Simulated `OperationalError` on `before_commit` (`transient_rolled_back=true`, clean retry opened `1` incident): **PASS**
  8. Direct PG16 partial unique index violation (`duplicate_open_blocked=true`, `recovered_allowed=true`): **PASS**
  9. SQLite parity check: **PASS**
- **New Automated Unit Contract (`tests/test_stage7_1_firebase_and_transaction_contract.py::test_monitoring_probe_transaction_contract_internal_commit_and_rollback_safety`):** **PASS** (verified `OperationalError` rollback leaving `0` incidents / `consecutive_down_count=0`, plus clean internal commit with `db.in_transaction() is False`).
- **Additional Real PostgreSQL 16 Suites Passed After Edits:** `test_check1_postgres_concurrency.py` (`10/10` iterations), `test_email7_real_infra.py` (`7/7`), `test_monitoring_mr21_integration.py` (`4/4`), `test_pay7_postgres_redis_celery_e2e.py` (`5/5`), `test_pay1_postgres_concurrency.py` (`1/1`), `test_phase1q_postgresql_concurrency.py` (`7/7`).
