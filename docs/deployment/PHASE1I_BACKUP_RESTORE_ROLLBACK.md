# SiteSecura — Phase 1I Backup, Restore & Rollback Validation Report

**Validation Date:** 2026-12-14  
**Scope:** Automated backup tooling, checksum/gzip integrity, non-destructive restore drill, Alembic migration safety, and image-based rollback readiness.

---

## 1. Script & Tooling Inspection (`PASS` — Static & Syntax Verified)

All backup, restore, and rollback shell scripts passed `bash -n` syntax validation (`BASH_SYNTAX_EXIT=0`) and script integrity assertions in `tests/test_phase5_production_infrastructure.py`:

| Script | Verified Safety & Hardening Controls |
|---|---|
| [backup_postgres.sh](file:///d:/Sitesecura/scanly/scripts/backup_postgres.sh) | Executes `pg_isready`, queries PostgreSQL version & live `alembic_version`, writes atomic `pg_dump --no-owner --no-acl -F p \| gzip -9`, validates `gzip -t` and minimum archive size (`>= 500` bytes), generates `.sha256` + `.meta` sidecars, enforces `KEEP_MIN_BACKUPS` protection before retention pruning. |
| [test_restore.sh](file:///d:/Sitesecura/scanly/scripts/test_restore.sh) | Enforces mandatory `.sha256` verification + `gzip -t`, spawns isolated ephemeral `postgres:16-alpine` container (`scanly-restore-test-$$` with no host ports), restores with `psql -v ON_ERROR_STOP=1`, validates critical tables & exact `alembic_version` parity, tears down container on `EXIT`. |
| [restore_postgres.sh](file:///d:/Sitesecura/scanly/scripts/restore_postgres.sh) | Manual-only recovery tool requiring `--backup`, `--target-container`, and `--confirm-restore <db_name>`, mandatory `.sha256` match, and explicit typed confirmation phrase (`RESTORE <db> FROM BACKUP`) unless `-y`. |
| [rollback.sh](file:///d:/Sitesecura/scanly/scripts/rollback.sh) | Restores verified immutable image IDs from `last_known_good.meta` or `history/<RELEASE_ID>.meta` using `--no-build`, preserves PostgreSQL & Redis volumes, **never runs `alembic downgrade` automatically**, verifies running image IDs across `api`, `worker`, `email_worker` *(Phase 1I addition)*, `beat`, and `web`, and supports `COMPOSE_OVERRIDE_FILE`. |

---

## 2. Live Staging Backup & Restore Execution Status: **`BLOCKED`**

- **Status:** **BLOCKED locally** because Windows Docker Desktop Service (`com.docker.service`) is stopped and cannot be started from an unprivileged shell (`Access denied`), and no standalone local PostgreSQL binary (`pg_dump`/`psql`) or authorized remote staging VM exists in this session.
- **What WAS Verified:** Isolated SQLite schema migration test confirmed additive schema forward/reverse safety for Partner Program tables (`021 -> 026 -> 021 -> 026`), creating/dropping all 11 partner tables cleanly.

---

## 3. Consolidated Rollback Procedures & Financial Ledger Constraints

1. **Application Container Rollback (Code Only — Safe for Additive Migrations):**
   - When rolling back code that added nullable columns or new tables (e.g. `022..026` before partner data exists or where new tables remain additive), run `COMPOSE_OVERRIDE_FILE=docker-compose.staging.override.yml bash scripts/rollback.sh` (staging) or `bash scripts/rollback.sh` (production).
   - **Never auto-run `alembic downgrade` during emergency rollback.** Existing database rows remain untouched.
2. **Financial Ledger & Completed Payout Limitations:**
   - Once `agency_partner_commission_ledger`, `agency_partner_payout_batches`, `agency_partner_payouts`, and `agency_partner_payout_items` contain live financial records or `paid` settlements, running `alembic downgrade` across `025`/`026` is **destructive** (`DROP TABLE` removes ledger history). Roll back only via code image rollback or full point-in-time PostgreSQL backup restore (`restore_postgres.sh`).
3. **Encryption Key (`PARTNER_PAYOUT_ENCRYPTION_KEY`) Recovery:**
   - Encrypted bank/UPI fields (`*_encrypted`) cannot be decrypted without the original Fernet key. Keep active and historical keys securely backed up in the secret manager/vault outside the repository.
4. **Worker & Frontend Rollback:**
   - `rollback.sh` gracefully stops `beat`, `worker`, and `email_worker` (`-t 30`) before re-tagging previous immutable worker & Next.js `web` images (`scanly-*-*:rollback`) and enforcing `healthcheck.sh` parity across all services.
5. **Payment Webhook Rollback Considerations:**
   - Rolling back across webhook ledger schema changes (`019_dodo_webhook_ledger`, `025`) while live gateways deliver webhooks requires either brief webhook endpoint maintenance/pause or maintaining schema compatibility via additive-only DB state until backups are restored.
