#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Operator-Authorized Manual PostgreSQL Restore Script (MR-10)
# NEVER invoked automatically during deployment or rollback.
# Requires explicit --backup, --target-container, --confirm-restore <db>,
# SHA-256 checksum validation, gzip integrity test, and confirmation prompt.
# ==============================================================================

set -euo pipefail

BACKUP_FILE=""
TARGET_CONTAINER=""
CONFIRM_DB=""
TARGET_USER="${POSTGRES_USER:-postgres}"
TARGET_DB="${POSTGRES_DB:-scanly}"
AUTO_YES=0

usage() {
    cat <<EOF
Usage: $0 --backup <file.sql.gz> --target-container <name> --confirm-restore <db_name> [--user <pg_user>] [--yes]

Strict safety rules:
  - Must pass --backup, --target-container, and --confirm-restore matching POSTGRES_DB.
  - Verifies mandatory <file>.sha256 and gzip integrity before touching the database.
  - Drops and recreates public schema inside target database using ON_ERROR_STOP=1.
  - Never executes automatically during deploy or rollback.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --backup)
            BACKUP_FILE="${2:-}"
            shift 2
            ;;
        --target-container)
            TARGET_CONTAINER="${2:-}"
            shift 2
            ;;
        --confirm-restore)
            CONFIRM_DB="${2:-}"
            shift 2
            ;;
        --user)
            TARGET_USER="${2:-}"
            shift 2
            ;;
        --db)
            TARGET_DB="${2:-}"
            shift 2
            ;;
        -y|--yes)
            AUTO_YES=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "[ERROR] Unknown argument: $1" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if [[ -z "${BACKUP_FILE}" || -z "${TARGET_CONTAINER}" || -z "${CONFIRM_DB}" ]]; then
    echo "[ERROR] Missing required arguments (--backup, --target-container, --confirm-restore)." >&2
    usage >&2
    exit 1
fi

if [[ "${CONFIRM_DB}" != "${TARGET_DB}" ]]; then
    echo "[ERROR] --confirm-restore '${CONFIRM_DB}' does not match target database '${TARGET_DB}'. Aborting." >&2
    exit 1
fi

if [[ ! -f "${BACKUP_FILE}" ]]; then
    echo "[ERROR] Backup archive '${BACKUP_FILE}' does not exist." >&2
    exit 1
fi

CHECKSUM_FILE="${BACKUP_FILE}.sha256"
if [[ ! -f "${CHECKSUM_FILE}" ]]; then
    echo "[ERROR] Mandatory checksum file '${CHECKSUM_FILE}' not found. Refusing unverified restore." >&2
    exit 1
fi

EXPECTED_HASH="$(awk '{print $1}' "${CHECKSUM_FILE}")"
if command -v sha256sum >/dev/null 2>&1; then
    ACTUAL_HASH="$(sha256sum "${BACKUP_FILE}" | awk '{print $1}')"
elif command -v shasum >/dev/null 2>&1; then
    ACTUAL_HASH="$(shasum -a 256 "${BACKUP_FILE}" | awk '{print $1}')"
else
    ACTUAL_HASH="$(openssl dgst -sha256 "${BACKUP_FILE}" | awk '{print $NF}')"
fi

if [[ -z "${EXPECTED_HASH}" || "${ACTUAL_HASH}" != "${EXPECTED_HASH}" ]]; then
    echo "[ERROR] SHA-256 checksum mismatch! Expected '${EXPECTED_HASH}', got '${ACTUAL_HASH}'." >&2
    exit 1
fi

if ! gzip -t "${BACKUP_FILE}" 2>/dev/null; then
    echo "[ERROR] Backup archive '${BACKUP_FILE}' failed gzip integrity check." >&2
    exit 1
fi

RUNNING_STATE="$( (docker inspect -f '{{.State.Running}}' "${TARGET_CONTAINER}" 2>/dev/null || echo 'false') | tr -d '[:space:]' )"
if [[ "${RUNNING_STATE}" != "true" ]]; then
    echo "[ERROR] Target PostgreSQL container '${TARGET_CONTAINER}' is not running." >&2
    exit 1
fi

if [[ "${AUTO_YES}" -ne 1 ]]; then
    EXPECTED_PHRASE="RESTORE ${TARGET_DB} FROM BACKUP"
    echo "CRITICAL: About to OVERWRITE database '${TARGET_DB}' in container '${TARGET_CONTAINER}' from '${BACKUP_FILE}'."
    echo "Stop api, worker, and beat containers BEFORE restoring to prevent concurrent writes."
    read -r -p "Type exact phrase '${EXPECTED_PHRASE}' to continue: " USER_PHRASE
    if [[ "${USER_PHRASE}" != "${EXPECTED_PHRASE}" ]]; then
        echo "Restore cancelled."
        exit 1
    fi
fi

echo "Recreating public schema in '${TARGET_DB}' on '${TARGET_CONTAINER}'..."
docker exec -i "${TARGET_CONTAINER}" psql -v ON_ERROR_STOP=1 -U "${TARGET_USER}" -d "${TARGET_DB}" \
    -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;" >/dev/null

echo "Restoring verified SQL dump..."
gunzip -c "${BACKUP_FILE}" | docker exec -i "${TARGET_CONTAINER}" psql -v ON_ERROR_STOP=1 -U "${TARGET_USER}" -d "${TARGET_DB}" >/dev/null

ALEMBIC_VER="$(docker exec "${TARGET_CONTAINER}" psql -v ON_ERROR_STOP=1 -U "${TARGET_USER}" -d "${TARGET_DB}" -tAc \
    "SELECT COALESCE((SELECT version_num FROM alembic_version LIMIT 1), 'none');" 2>/dev/null | tr -d '[:space:]' || echo 'unknown')"

echo "=== PostgreSQL Manual Restore Completed: database='${TARGET_DB}', alembic_version='${ALEMBIC_VER}' ==="
