#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Non-Destructive Backup Restore Verification Script (MR-10)
# Verifies mandatory SHA-256 checksum, gzip integrity, restores into an isolated
# ephemeral PostgreSQL 16 container, and validates tables & Alembic revision.
# ==============================================================================

set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/scanly}"
BACKUP_FILE="${1:-}"
ALLOW_MISSING_CHECKSUM="${ALLOW_MISSING_CHECKSUM:-0}"
TEST_CONTAINER="scanly-restore-test-$$"

if [[ -z "${BACKUP_FILE}" ]]; then
    BACKUP_FILE="$(ls -1t "${BACKUP_DIR}"/scanly_db_*.sql.gz 2>/dev/null | head -n 1 || true)"
fi

if [[ -z "${BACKUP_FILE}" || ! -f "${BACKUP_FILE}" ]]; then
    echo "[ERROR] No backup archive found to verify in '${BACKUP_DIR}'." >&2
    exit 1
fi

BACKUP_BASENAME="$(basename "${BACKUP_FILE}")"
BACKUP_PARENT="$(cd "$(dirname "${BACKUP_FILE}")" && pwd)"

echo "=== SiteSecura Non-Destructive Restore Drill Starting ==="
echo "Target archive: ${BACKUP_FILE}"

# 1. Verify mandatory SHA-256 checksum
CHECKSUM_FILE="${BACKUP_FILE}.sha256"
if [[ -f "${CHECKSUM_FILE}" ]]; then
    echo "Verifying SHA-256 checksum..."
    EXPECTED_HASH="$(awk '{print $1}' "${CHECKSUM_FILE}")"
    if [[ -z "${EXPECTED_HASH}" ]]; then
        echo "[ERROR] Empty or malformed checksum file '${CHECKSUM_FILE}'." >&2
        exit 1
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        ACTUAL_HASH="$(sha256sum "${BACKUP_FILE}" | awk '{print $1}')"
    elif command -v shasum >/dev/null 2>&1; then
        ACTUAL_HASH="$(shasum -a 256 "${BACKUP_FILE}" | awk '{print $1}')"
    else
        ACTUAL_HASH="$(openssl dgst -sha256 "${BACKUP_FILE}" | awk '{print $NF}')"
    fi
    if [[ "${ACTUAL_HASH}" != "${EXPECTED_HASH}" ]]; then
        echo "[ERROR] SHA-256 checksum MISMATCH! Expected '${EXPECTED_HASH}', got '${ACTUAL_HASH}'." >&2
        exit 1
    fi
    echo "SHA-256 checksum verified: ${ACTUAL_HASH}"
elif [[ "${ALLOW_MISSING_CHECKSUM}" == "1" ]]; then
    echo "[WARN] Missing '${CHECKSUM_FILE}' bypassed via ALLOW_MISSING_CHECKSUM=1."
else
    echo "[ERROR] Mandatory SHA-256 checksum sidecar '${CHECKSUM_FILE}' not found. Refusing unverified restore test." >&2
    exit 1
fi

# 2. Verify gzip integrity before spinning up disposable DB
echo "Testing gzip archive integrity..."
if ! gzip -t "${BACKUP_FILE}" 2>/dev/null; then
    echo "[ERROR] Backup archive '${BACKUP_FILE}' failed gzip integrity check!" >&2
    exit 1
fi

# Load optional backup metadata sidecar (prefixed with META_ to avoid clobbering BACKUP_FILE)
EXPECTED_ALEMBIC=""
if [[ -f "${BACKUP_FILE}.meta" ]]; then
    # shellcheck disable=SC1090
    source <(sed 's/^/META_/' "${BACKUP_FILE}.meta")
    EXPECTED_ALEMBIC="${META_ALEMBIC_REVISION:-}"
    echo "Backup metadata: DB='${META_POSTGRES_DB:-unknown}', PG='${META_POSTGRES_VERSION:-unknown}', Alembic='${EXPECTED_ALEMBIC:-unknown}'"
fi

cleanup() {
    echo "Cleaning up ephemeral restore test container (${TEST_CONTAINER})..."
    docker rm -f "${TEST_CONTAINER}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

# 3. Boot isolated ephemeral PostgreSQL 16 instance (no host port exposure)
echo "Spawning ephemeral PostgreSQL 16 verification container (${TEST_CONTAINER})..."
TEST_PG_PASS="$(head -c 24 /dev/urandom 2>/dev/null | base64 | tr -dc 'A-Za-z0-9' || echo 'ephemeral_test_pw')"
docker run -d \
    --name "${TEST_CONTAINER}" \
    -e POSTGRES_USER=postgres \
    -e POSTGRES_PASSWORD="${TEST_PG_PASS:-ephemeral_test_pw}" \
    -e POSTGRES_DB=scanly_restore_test \
    postgres:16-alpine >/dev/null

RETRIES=30
while [[ ${RETRIES} -gt 0 ]]; do
    if docker exec "${TEST_CONTAINER}" pg_isready -U postgres -d scanly_restore_test >/dev/null 2>&1; then
        break
    fi
    sleep 1
    RETRIES=$((RETRIES - 1))
done
if [[ ${RETRIES} -le 0 ]]; then
    echo "[ERROR] Ephemeral PostgreSQL container failed to become ready." >&2
    exit 1
fi

# 4. Restore dump strictly with ON_ERROR_STOP=1
echo "Restoring SQL dump into ephemeral PostgreSQL 16 instance..."
gunzip -c "${BACKUP_FILE}" | docker exec -i "${TEST_CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d scanly_restore_test >/dev/null

# 5. Validate core schema tables and Alembic state
echo "Validating core schema tables and Alembic revision..."
REQUIRED_TABLES=(
    "users"
    "organizations"
    "websites"
    "scans"
    "scan_checks"
    "reports"
    "monitoring"
    "alerts"
    "subscriptions"
    "ai_generations"
    "alembic_version"
)

for tbl in "${REQUIRED_TABLES[@]}"; do
    EXISTS="$(docker exec "${TEST_CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d scanly_restore_test -tAc \
        "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='${tbl}');" | tr -d '[:space:]')"
    if [[ "${EXISTS}" != "t" ]]; then
        echo "[ERROR] Critical table '${tbl}' missing after backup restore!" >&2
        exit 1
    fi
done

ALEMBIC_VER="$(docker exec "${TEST_CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d scanly_restore_test -tAc \
    "SELECT COALESCE((SELECT version_num FROM alembic_version LIMIT 1), 'EMPTY');" | tr -d '[:space:]')"

if [[ -z "${ALEMBIC_VER}" || "${ALEMBIC_VER}" == "EMPTY" ]]; then
    echo "[ERROR] alembic_version table is empty after restore!" >&2
    exit 1
fi

if [[ -n "${EXPECTED_ALEMBIC}" && "${EXPECTED_ALEMBIC}" != "none" && "${EXPECTED_ALEMBIC}" != "unknown" ]]; then
    if [[ "${ALEMBIC_VER}" != "${EXPECTED_ALEMBIC}" ]]; then
        echo "[ERROR] Restored Alembic revision '${ALEMBIC_VER}' does not match backup metadata '${EXPECTED_ALEMBIC}'!" >&2
        exit 1
    fi
fi

TABLE_TOTAL="$(docker exec "${TEST_CONTAINER}" psql -v ON_ERROR_STOP=1 -U postgres -d scanly_restore_test -tAc \
    "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';" | tr -d '[:space:]')"

echo "VERIFIED: ${TABLE_TOTAL} public tables restored cleanly; Alembic revision = ${ALEMBIC_VER} (${BACKUP_BASENAME})"
echo "=== SiteSecura Restore Verification Drill PASSED ==="
