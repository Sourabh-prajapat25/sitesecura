#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Automated PostgreSQL Backup Script (MR-10 Hardened)
# Produces gzipped plain SQL pg_dump + SHA-256 checksum + safe .meta sidecar
# with integrity verification and min-backup retention protection.
# ==============================================================================

set -euo pipefail

ENV_FILE="${ENV_FILE:-.env.production}"
if [[ -f "${ENV_FILE}" ]]; then
    set -a
    # shellcheck disable=SC1090
    source "${ENV_FILE}"
    set +a
fi

BACKUP_DIR="${BACKUP_DIR:-/var/backups/scanly}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
KEEP_MIN_BACKUPS="${KEEP_MIN_BACKUPS:-1}"
PG_CONTAINER="${PG_CONTAINER:-scanly-prod-postgres}"
PG_USER="${POSTGRES_USER:-postgres}"
PG_DB="${POSTGRES_DB:-scanly}"

TIMESTAMP="$(date -u '+%Y%m%d_%H%M%S')"
TIMESTAMP_UTC="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
BACKUP_BASENAME="scanly_db_${TIMESTAMP}.sql.gz"
BACKUP_FILE="${BACKUP_DIR}/${BACKUP_BASENAME}"
BACKUP_TMP="${BACKUP_FILE}.tmp.$$"

cleanup_tmp() {
    rm -f "${BACKUP_TMP}"
}
trap cleanup_tmp EXIT

mkdir -p "${BACKUP_DIR}"
if [[ ! -w "${BACKUP_DIR}" ]]; then
    echo "[ERROR] Backup directory '${BACKUP_DIR}' is not writable." >&2
    exit 1
fi

echo "=== SiteSecura PostgreSQL Backup Starting: ${TIMESTAMP_UTC} ==="

RUNNING_STATE="$( (docker inspect -f '{{.State.Running}}' "${PG_CONTAINER}" 2>/dev/null || echo 'false') | tr -d '[:space:]' )"
if [[ "${RUNNING_STATE}" != "true" ]]; then
    echo "[ERROR] PostgreSQL container '${PG_CONTAINER}' is not running." >&2
    exit 1
fi

if ! docker exec "${PG_CONTAINER}" pg_isready -U "${PG_USER}" -d "${PG_DB}" >/dev/null 2>&1; then
    echo "[ERROR] PostgreSQL in '${PG_CONTAINER}' failed pg_isready check." >&2
    exit 1
fi

PG_VERSION="$(docker exec -i "${PG_CONTAINER}" psql -v ON_ERROR_STOP=1 -tAc "SHOW server_version;" -U "${PG_USER}" -d "${PG_DB}" 2>/dev/null | tr -d '[:space:]' || echo 'unknown')"

ALEMBIC_REV="${ALEMBIC_REVISION:-}"
if [[ -z "${ALEMBIC_REV}" ]]; then
    HAS_ALEMBIC="$(docker exec -i "${PG_CONTAINER}" psql -v ON_ERROR_STOP=1 -tAc \
        "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='alembic_version');" \
        -U "${PG_USER}" -d "${PG_DB}" 2>/dev/null | tr -d '[:space:]' || echo 'f')"
    if [[ "${HAS_ALEMBIC}" == "t" ]]; then
        ALEMBIC_REV="$(docker exec -i "${PG_CONTAINER}" psql -v ON_ERROR_STOP=1 -tAc \
            "SELECT COALESCE((SELECT version_num FROM alembic_version LIMIT 1), 'none');" \
            -U "${PG_USER}" -d "${PG_DB}" 2>/dev/null | tr -d '[:space:]' || echo 'unknown')"
    else
        ALEMBIC_REV="none"
    fi
fi

echo "Dumping database '${PG_DB}' (PG ${PG_VERSION}, Alembic '${ALEMBIC_REV}') from '${PG_CONTAINER}'..."
set +e
docker exec -i "${PG_CONTAINER}" pg_dump -U "${PG_USER}" --no-owner --no-acl -F p "${PG_DB}" | gzip -9 > "${BACKUP_TMP}"
PIPE_STATUS=("${PIPESTATUS[@]}")
set -e

if [[ "${PIPE_STATUS[0]}" -ne 0 || "${PIPE_STATUS[1]}" -ne 0 ]]; then
    echo "[ERROR] pg_dump | gzip failed (pg_dump=${PIPE_STATUS[0]}, gzip=${PIPE_STATUS[1]})." >&2
    exit 1
fi

if ! gzip -t "${BACKUP_TMP}" 2>/dev/null; then
    echo "[ERROR] Backup gzip integrity test (gzip -t) failed!" >&2
    exit 1
fi

FILE_SIZE="$(wc -c < "${BACKUP_TMP}" | tr -d '[:space:]')"
if [[ "${FILE_SIZE}" -lt 500 ]]; then
    echo "[ERROR] Backup archive suspiciously small (${FILE_SIZE} bytes); aborting." >&2
    exit 1
fi

mv "${BACKUP_TMP}" "${BACKUP_FILE}"

# Compute SHA-256 checksum on the finalized compressed archive (filename = basename for portability)
if command -v sha256sum >/dev/null 2>&1; then
    CHECKSUM_VALUE="$(sha256sum "${BACKUP_FILE}" | awk '{print $1}')"
elif command -v shasum >/dev/null 2>&1; then
    CHECKSUM_VALUE="$(shasum -a 256 "${BACKUP_FILE}" | awk '{print $1}')"
else
    CHECKSUM_VALUE="$(openssl dgst -sha256 "${BACKUP_FILE}" | awk '{print $NF}')"
fi

printf '%s  %s\n' "${CHECKSUM_VALUE}" "${BACKUP_BASENAME}" > "${BACKUP_FILE}.sha256"

cat > "${BACKUP_FILE}.meta" <<EOF
BACKUP_FILE='${BACKUP_BASENAME}'
TIMESTAMP_UTC='${TIMESTAMP_UTC}'
POSTGRES_DB='${PG_DB}'
POSTGRES_USER='${PG_USER}'
POSTGRES_VERSION='${PG_VERSION}'
ALEMBIC_REVISION='${ALEMBIC_REV}'
DUMP_FORMAT='plain_sql_gzip'
SIZE_BYTES='${FILE_SIZE}'
SHA256='${CHECKSUM_VALUE}'
EOF

echo "Backup verified: ${BACKUP_FILE} (${FILE_SIZE} bytes, sha256=${CHECKSUM_VALUE})"
echo "Metadata saved : ${BACKUP_FILE}.meta"

# Safe retention pruning: ALWAYS preserve at least KEEP_MIN_BACKUPS newest archives
if [[ "${RETENTION_DAYS}" =~ ^[0-9]+$ && "${KEEP_MIN_BACKUPS}" =~ ^[0-9]+$ ]]; then
    mapfile -t ALL_BACKUPS < <(ls -1t "${BACKUP_DIR}"/scanly_db_*.sql.gz 2>/dev/null || true)
    TOTAL_COUNT="${#ALL_BACKUPS[@]}"
    if [[ "${TOTAL_COUNT}" -gt "${KEEP_MIN_BACKUPS}" ]]; then
        for ((idx=KEEP_MIN_BACKUPS; idx<TOTAL_COUNT; idx++)); do
            candidate="${ALL_BACKUPS[$idx]}"
            if find "${candidate}" -maxdepth 0 -type f -mtime +"${RETENTION_DAYS}" | grep -q .; then
                echo "Pruning expired backup beyond retention (${RETENTION_DAYS}d, keeping >=${KEEP_MIN_BACKUPS}): $(basename "${candidate}")"
                rm -f "${candidate}" "${candidate}.sha256" "${candidate}.meta"
            fi
        done
    fi
fi

echo "=== SiteSecura PostgreSQL Backup Completed ==="
