# SiteSecura Stage 7 — PostgreSQL 16 Concurrency Review & Stress Verification

**Stage:** Stage 7 — Final Security, Accessibility & Production Risk Remediation  
**Target Code Reviewed:** `apps/api/app/services/monitoring_incident_service.py` (lines `1–493`) & `apps/api/app/services/monitoring_service.py` (lines `1215–1315`)  
**Verification Engine:** Isolated `sitesecura-stage7-pg` (`postgres:16-alpine`, `127.0.0.1:55432/scanly_stage7`, migrated cleanly to `031_featured_badges (head)`)

---

## 1. Independent Code Review Findings (`monitoring_incident_service.py`)

1. **Row-Lock Serialization & Deadlock Elimination (Stage 6 Fix Verified):**
   - `record_availability_probe_result()` acquires an explicit `FOR UPDATE` row lock on `Monitoring` and refreshes `mon` (`sync_db.refresh`) prior to inspecting or mutating `consecutive_down_count` / `availability_status` or querying/opening `MonitoringIncident`.
   - Under PostgreSQL 16 multi-process contention, locking `Monitoring` first provides a strict single-resource lock order across both outage (`DOWN`) and recovery (`UP`) paths, eliminating the Stage 5 `DeadlockDetected` race between concurrent `Monitoring` update and `monitoring_incidents` partial unique index insertion.
2. **Production Caller Integration (`monitoring_service.py`):**
   - Verified via workspace search that `apps/api/app/services/monitoring_service.py` (`L1281`) is the sole production caller of `record_availability_probe_result`.
   - Caller commits the monitoring scan completion (`sync_db.commit()` at `L1256`), refreshes `mon` (`sync_db.refresh(mon)` at `L1280`), and immediately invokes `record_availability_probe_result(sync_db, ...)` inside its own locked transaction unit.
3. **Commit Ownership Semantics (Important Contract Note):**
   - `record_availability_probe_result()` commits its locked `Monitoring` + `MonitoringIncident` transition directly inside the helper (`db.in_transaction()` is `False` immediately after return), whereas uncommitted errors/exceptions before commit roll back atomically leaving zero partial writes.
4. **PostgreSQL 16 Partial Unique Index Enforcement:**
   - Verified live index in `pg_indexes`:
     `CREATE UNIQUE INDEX uq_monitoring_incidents_one_open_per_website ON public.monitoring_incidents USING btree (website_id) WHERE ((status)::text = 'open'::text)`
   - Guarantees at most one `open` incident per `website_id` while permitting arbitrarily many historical `recovered` incidents.

---

## 2. Deterministic 9-Scenario PG16 Stress Matrix Results

Executed `scratch/s7_pg_concurrency_matrix.py` using `multiprocessing.Barrier(6)` across independent OS worker processes against `sitesecura-stage7-pg`:

| Scenario | Test Setup | Observed Result | Deadlocks | Status |
|---|---|---|---|---|
| **1. Concurrent Failure Counters (No Lost Updates)** | Wave 1 (`6` processes, `threshold=10`) + Wave 2 (`6` processes, `threshold=10`) | `wave1_count=6` (`degraded`, `0` open), `wave2_count=12` (`down`, `1` open, `failure_count=12`) | `0` | **PASS** |
| **2. Single Incident Under Concurrent Race** | `5` independent rounds × `6` processes (`30` barrier races, `threshold=1`) | Every round (`5/5`) yielded `open_cnt=1`, `down_count=6`, `0` uncaught exceptions | `0` | **PASS** |
| **3. Concurrent Recovery Closing Incident** | `6` processes simultaneously delivering `UP` scan on open incident | `worker_recovered_returns=1`, `open_after=0`, `recovered_after=1`, `status="up"`, `consecutive_down_count=0` | `0` | **PASS** |
| **4. Duplicate / Rapid-Fire Post-Recovery Probes** | `6` processes simultaneously delivering duplicate `UP` scan on healthy site | `6/6` returned `None`, `0` incidents opened, zero duplicate emails | `0` | **PASS** |
| **5. Mixed Failure + Recovery Waves** | `3` DOWN + `3` UP processes racing (`from_clean` and `from_open_incident`) | Consistent invariants (`from_clean`: `down_count=3, open=1`; `from_open_incident`: `recovered=1, open=1, down_count=2`) | `0` | **PASS** |
| **6. Outer Rollback vs Internal Commit Check** | Explicit `db.rollback()` after `record_availability_probe_result()` returns | Confirmed internal commit contract (`in_transaction_after_call=false`; `1` incident persisted) | `0` | **PASS** |
| **7. Simulated Transient Failure & Retry** | Injected `OperationalError` on `before_commit` followed by rollback & clean retry | `transient_rolled_back=true` (`0` partial rows/counts), retry cleanly opened `1` incident at `threshold=2` | `0` | **PASS** |
| **8. Direct SQL Partial Unique Index Violation** | Direct ORM insert of 2 `'open'` rows then `'recovered'` row for same `website_id` | 2nd `'open'` raised `psycopg2.errors.UniqueViolation`; `'recovered'` row committed cleanly | `0` | **PASS** |
| **9. SQLite Parity Check** | `sqlite:///:memory:` `threshold=2` degradation -> open -> recovery cycle | Exact state & counter parity (`degraded` -> `open` -> `recovered` -> `up`) | N/A | **PASS** |

- **`pg_stat_database.deadlocks` delta (`scanly_stage7`):** `before = 0` -> `after = 0` (`0` deadlocks across all 9 scenarios).

---

## 3. Additional Real PostgreSQL 16 Suites Verified

- `tests/test_check1_postgres_concurrency.py` (10 consecutive 2-thread `SKIP LOCKED` scheduler iterations on `127.0.0.1:55432`): **10/10 PASSED (`0` duplicates, `0` stranded records)**.
- `tests/test_email7_real_infra.py` (`EMAIL7_INFRA_TESTS=1` with pre-migrated `scanly_email7_fresh`, 8-process `SKIP LOCKED`, PG16 concurrency & migration downgrade audit): **7/7 PASSED**.
- `tests/test_pay1_postgres_concurrency.py` (`scanly_test_pay1` on PG16 `55432`): **1/1 PASSED**.
- `tests/test_phase1q_postgresql_concurrency.py` (`scanly_test_phase1q` on PG16 `55432`): **7/7 PASSED**.
- `tests/test_monitoring_mr21_integration.py` (isolated process against PG16 `55432` + Redis 7 `56379/1`): **4/4 PASSED**.
