#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Fast Image-Based Rollback Script (MR-10)
# Restores verified previously deployed Docker images WITHOUT checking out git
# commits and WITHOUT running docker compose build. Preserves PG and Redis data.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
COMPOSE_OVERRIDE_FILE="${COMPOSE_OVERRIDE_FILE:-}"
ENV_FILE="${ENV_FILE:-.env.production}"
RELEASE_STATE_DIR="${RELEASE_STATE_DIR:-/var/lib/scanly/releases}"
LOCK_FILE="${LOCK_FILE:-/tmp/scanly-deploy.lock}"
HEALTHCHECK_SCRIPT="${HEALTHCHECK_SCRIPT:-${SCRIPT_DIR}/healthcheck.sh}"
HEALTHCHECK_RETRIES="${HEALTHCHECK_RETRIES:-6}"
HEALTHCHECK_INTERVAL="${HEALTHCHECK_INTERVAL:-5}"

PG_SERVICE="${PG_SERVICE:-postgres}"
API_SERVICE="${API_SERVICE:-api}"
WORKER_SERVICE="${WORKER_SERVICE:-worker}"
EMAIL_WORKER_SERVICE="${EMAIL_WORKER_SERVICE:-email_worker}"
BEAT_SERVICE="${BEAT_SERVICE:-beat}"
WEB_SERVICE="${WEB_SERVICE:-web}"
NGINX_SERVICE="${NGINX_SERVICE:-nginx}"

AUTO_CONFIRM=0
TARGET_RELEASE_ARG=""

usage() {
    cat <<EOF
Usage: $0 [--release <RELEASE_ID>] [-y|--yes] [-h|--help]

Performs a fast image-based rollback using verified immutable image IDs recorded
in ${RELEASE_STATE_DIR}. Does NOT check out commits or run docker build, and does NOT
automatically downgrade Alembic migrations or touch database backups.
EOF
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        -y|--yes)
            AUTO_CONFIRM=1
            shift
            ;;
        --release)
            if [[ $# -lt 2 || -z "${2:-}" ]]; then
                echo "[ERROR] --release requires a RELEASE_ID argument." >&2
                exit 1
            fi
            TARGET_RELEASE_ARG="$2"
            shift 2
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

# Acquire shared deploy/rollback mutex
LOCK_DIR_FALLBACK="${LOCK_FILE}.d"
cleanup_lock() {
    if [[ -n "${LOCK_DIR_CREATED:-}" && -d "${LOCK_DIR_FALLBACK}" ]]; then
        rmdir "${LOCK_DIR_FALLBACK}" >/dev/null 2>&1 || true
    fi
}
trap cleanup_lock EXIT

if command -v flock >/dev/null 2>&1; then
    exec 200>"${LOCK_FILE}"
    if ! flock -n 200; then
        echo "[ERROR] Another deployment or rollback is already in progress (${LOCK_FILE}). Aborting." >&2
        exit 1
    fi
else
    if ! mkdir "${LOCK_DIR_FALLBACK}" 2>/dev/null; then
        echo "[ERROR] Another deployment or rollback is already in progress (${LOCK_DIR_FALLBACK}). Aborting." >&2
        exit 1
    fi
    LOCK_DIR_CREATED=1
fi

echo "=== SiteSecura Image-Based Rollback Utility: $(date -u '+%Y-%m-%dT%H:%M:%SZ') ==="

if [[ ! -f "${ENV_FILE}" ]]; then
    echo "[ERROR] Environment file '${ENV_FILE}' not found." >&2
    exit 1
fi

if [[ ! -f "${COMPOSE_FILE}" ]]; then
    echo "[ERROR] Docker Compose file '${COMPOSE_FILE}' not found." >&2
    exit 1
fi

if [[ "${ENV_FILE}" != /* ]]; then
    ENV_FILE="$(cd "$(dirname "${ENV_FILE}")" && pwd)/$(basename "${ENV_FILE}")"
fi
if [[ "${COMPOSE_FILE}" != /* ]]; then
    COMPOSE_FILE="$(cd "$(dirname "${COMPOSE_FILE}")" && pwd)/$(basename "${COMPOSE_FILE}")"
fi
if [[ -n "${COMPOSE_OVERRIDE_FILE}" ]]; then
    if [[ ! -f "${COMPOSE_OVERRIDE_FILE}" ]]; then
        echo "[ERROR] Compose override file '${COMPOSE_OVERRIDE_FILE}' not found." >&2
        exit 1
    fi
    if [[ "${COMPOSE_OVERRIDE_FILE}" != /* ]]; then
        COMPOSE_OVERRIDE_FILE="$(cd "$(dirname "${COMPOSE_OVERRIDE_FILE}")" && pwd)/$(basename "${COMPOSE_OVERRIDE_FILE}")"
    fi
fi

_CALLER_IMAGE_PREFIX="${IMAGE_PREFIX:-}"
_CALLER_RELEASE_TAG="${RELEASE_TAG:-}"
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

COMPOSE_ARGS=(--env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
if [[ -n "${COMPOSE_OVERRIDE_FILE}" ]]; then
    COMPOSE_ARGS+=(-f "${COMPOSE_OVERRIDE_FILE}")
fi
if [[ -n "${COMPOSE_PROJECT_NAME:-}" ]]; then
    COMPOSE_ARGS=(-p "${COMPOSE_PROJECT_NAME}" "${COMPOSE_ARGS[@]}")
fi

TARGET_META="${RELEASE_STATE_DIR}/last_known_good.meta"
if [[ -n "${TARGET_RELEASE_ARG}" ]]; then
    TARGET_META="${RELEASE_STATE_DIR}/history/${TARGET_RELEASE_ARG}.meta"
fi

if [[ ! -f "${TARGET_META}" ]]; then
    echo "[ERROR] Rollback release metadata not found at '${TARGET_META}'." >&2
    echo "[ERROR] Refusing to guess ':latest' or roll back without verified release metadata." >&2
    exit 1
fi

# Capture previously active release ID before swapping
PREV_ACTIVE_ID="unknown"
if [[ -f "${RELEASE_STATE_DIR}/current.meta" ]]; then
    PREV_ACTIVE_ID="$(awk -F= '/^RELEASE_ID=/{print $2; exit}' "${RELEASE_STATE_DIR}/current.meta" | tr -d "'\"")"
fi

# Load target release metadata
# shellcheck disable=SC1090
source "${TARGET_META}"

IMAGE_PREFIX="${IMAGE_PREFIX:-scanly}"
TARGET_RELEASE_TAG="${RELEASE_TAG:-latest}"
if [[ -n "${_CALLER_IMAGE_PREFIX}" && "${_CALLER_IMAGE_PREFIX}" != "${IMAGE_PREFIX}" ]]; then
    echo "[ERROR] Provided IMAGE_PREFIX ('${_CALLER_IMAGE_PREFIX}') conflicts with release metadata IMAGE_PREFIX ('${IMAGE_PREFIX}')." >&2
    exit 1
fi
export IMAGE_PREFIX RELEASE_TAG="${TARGET_RELEASE_TAG}"

REQUIRED_VARS=(
    RELEASE_ID
    API_IMAGE_ID
    API_IMAGE_REF
    WORKER_IMAGE_ID
    WORKER_IMAGE_REF
    BEAT_IMAGE_ID
    BEAT_IMAGE_REF
    WEB_IMAGE_ID
    WEB_IMAGE_REF
)
for var_name in "${REQUIRED_VARS[@]}"; do
    if [[ -z "${!var_name:-}" ]]; then
        echo "[ERROR] Rollback metadata '${TARGET_META}' is missing required field '${var_name}'." >&2
        exit 1
    fi
done

if [[ "${WORKER_IMAGE_ID}" != "${BEAT_IMAGE_ID}" ]]; then
    echo "[ERROR] Metadata integrity violation: WORKER_IMAGE_ID (${WORKER_IMAGE_ID}) != BEAT_IMAGE_ID (${BEAT_IMAGE_ID})." >&2
    exit 1
fi

inspect_image_id() {
    local ref="$1"
    (docker image inspect -f '{{.Id}}' "${ref}" 2>/dev/null || true) | tr -d '[:space:]'
}

verify_component_image() {
    local component="$1"
    local expected_id="$2"
    local expected_ref="$3"

    local actual_by_id
    actual_by_id="$(inspect_image_id "${expected_id}")"
    if [[ -z "${actual_by_id}" ]]; then
        echo "[ERROR] Rollback image missing for '${component}': expected ID '${expected_id}' not present in Docker." >&2
        return 1
    fi
    if [[ "${actual_by_id}" != "${expected_id}" ]]; then
        echo "[ERROR] Image ID verification failed for '${component}': expected '${expected_id}', got '${actual_by_id}'." >&2
        return 1
    fi

    local actual_by_ref
    actual_by_ref="$(inspect_image_id "${expected_ref}")"
    if [[ -z "${actual_by_ref}" ]]; then
        echo "[ERROR] Release image tag '${expected_ref}' is missing for '${component}'; refusing partial/unverified rollback." >&2
        return 1
    fi
    if [[ "${actual_by_ref}" != "${expected_id}" ]]; then
        echo "[ERROR] Release tag '${expected_ref}' points to '${actual_by_ref}', expected '${expected_id}'." >&2
        return 1
    fi
    return 0
}

echo "Verifying immutable Docker image set for release '${RELEASE_ID}'..."
verify_component_image "api" "${API_IMAGE_ID}" "${API_IMAGE_REF}"
verify_component_image "worker" "${WORKER_IMAGE_ID}" "${WORKER_IMAGE_REF}"
verify_component_image "beat" "${BEAT_IMAGE_ID}" "${BEAT_IMAGE_REF}"
verify_component_image "web" "${WEB_IMAGE_ID}" "${WEB_IMAGE_REF}"

echo "Target Rollback Release : ${RELEASE_ID} (Git ${GIT_COMMIT:-unknown}, Alembic ${ALEMBIC_AFTER:-unknown})"
echo "  API Image ID          : ${API_IMAGE_ID}"
echo "  Worker & Beat Image ID: ${WORKER_IMAGE_ID}"
echo "  Web Image ID          : ${WEB_IMAGE_ID}"

if [[ "${AUTO_CONFIRM}" -ne 1 ]]; then
    echo "WARNING: This will replace running application containers with release '${RELEASE_ID}' (no rebuild, Redis/PG preserved)."
    read -r -p "Type 'CONFIRM' to proceed with image-based rollback: " USER_INPUT
    if [[ "${USER_INPUT}" != "CONFIRM" ]]; then
        echo "Rollback cancelled."
        exit 1
    fi
fi

# 1. Gracefully stop Beat & Worker first to prevent mid-task interruption or orphan scheduling
echo "Step 1: Gracefully stopping Celery Beat and Workers..."
STOP_SERVICES=("${BEAT_SERVICE}" "${WORKER_SERVICE}")
if docker compose "${COMPOSE_ARGS[@]}" config --services 2>/dev/null | grep -qx "${EMAIL_WORKER_SERVICE}"; then
    STOP_SERVICES+=("${EMAIL_WORKER_SERVICE}")
fi
docker compose "${COMPOSE_ARGS[@]}" stop -t 30 "${STOP_SERVICES[@]}" || true

# 2. Re-tag verified immutable image IDs to Compose target tag & :rollback alias
echo "Step 2: Promoting verified release images to ':${TARGET_RELEASE_TAG}' and ':rollback'..."
docker tag "${API_IMAGE_ID}" "${IMAGE_PREFIX}-api:${TARGET_RELEASE_TAG}"
docker tag "${WORKER_IMAGE_ID}" "${IMAGE_PREFIX}-worker:${TARGET_RELEASE_TAG}"
docker tag "${WEB_IMAGE_ID}" "${IMAGE_PREFIX}-web:${TARGET_RELEASE_TAG}"

docker tag "${API_IMAGE_ID}" "${IMAGE_PREFIX}-api:rollback"
docker tag "${WORKER_IMAGE_ID}" "${IMAGE_PREFIX}-worker:rollback"
docker tag "${WEB_IMAGE_ID}" "${IMAGE_PREFIX}-web:rollback"

# 3. Start application containers WITHOUT building and WITHOUT wiping DB/Redis
echo "Step 3: Starting rolled-back application containers (--no-build)..."
ROLLBACK_UP_SERVICES=("${API_SERVICE}" "${WORKER_SERVICE}")
HAS_EMAIL_WORKER=0
if docker compose "${COMPOSE_ARGS[@]}" config --services 2>/dev/null | grep -qx "${EMAIL_WORKER_SERVICE}"; then
    HAS_EMAIL_WORKER=1
    ROLLBACK_UP_SERVICES+=("${EMAIL_WORKER_SERVICE}")
fi
ROLLBACK_UP_SERVICES+=("${BEAT_SERVICE}" "${WEB_SERVICE}" "${NGINX_SERVICE}")
IMAGE_PREFIX="${IMAGE_PREFIX}" RELEASE_TAG="${TARGET_RELEASE_TAG}" docker compose "${COMPOSE_ARGS[@]}" up -d --no-build --remove-orphans "${ROLLBACK_UP_SERVICES[@]}"

# 4. Strict healthcheck gate
echo "Step 4: Verifying rolled-back services health..."
HC_PASSED=0
for ((attempt=1; attempt<=HEALTHCHECK_RETRIES; attempt++)); do
    if ENV_FILE="${ENV_FILE}" COMPOSE_FILE="${COMPOSE_FILE}" COMPOSE_OVERRIDE_FILE="${COMPOSE_OVERRIDE_FILE:-}" COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-}" \
        bash "${HEALTHCHECK_SCRIPT}"; then
        HC_PASSED=1
        break
    fi
    if [[ ${attempt} -lt ${HEALTHCHECK_RETRIES} ]]; then
        echo "Healthcheck attempt ${attempt}/${HEALTHCHECK_RETRIES} failed; retrying in ${HEALTHCHECK_INTERVAL}s..."
        sleep "${HEALTHCHECK_INTERVAL}"
    fi
done

if [[ "${HC_PASSED}" -ne 1 ]]; then
    echo "[ERROR] Rolled-back containers failed health verification!" >&2
    exit 1
fi

# 5. Verify running containers actually use the rolled-back image IDs
verify_running_image() {
    local svc="$1"
    local expected_id="$2"
    local cid
    cid="$( (docker compose "${COMPOSE_ARGS[@]}" ps -q "${svc}" 2>/dev/null | head -n 1 || true) | tr -d '[:space:]' )"
    if [[ -z "${cid}" ]]; then
        echo "[ERROR] Service '${svc}' has no running container after rollback." >&2
        return 1
    fi
    local actual_id
    actual_id="$(docker inspect -f '{{.Image}}' "${cid}" | tr -d '[:space:]')"
    if [[ "${actual_id}" != "${expected_id}" ]]; then
        echo "[ERROR] Running '${svc}' container uses '${actual_id}', expected rolled-back '${expected_id}'." >&2
        return 1
    fi
    return 0
}

verify_running_image "${API_SERVICE}" "${API_IMAGE_ID}"
verify_running_image "${WORKER_SERVICE}" "${WORKER_IMAGE_ID}"
if [[ "${HAS_EMAIL_WORKER:-0}" -eq 1 ]]; then
    verify_running_image "${EMAIL_WORKER_SERVICE}" "${WORKER_IMAGE_ID}"
fi
verify_running_image "${BEAT_SERVICE}" "${BEAT_IMAGE_ID}"
verify_running_image "${WEB_SERVICE}" "${WEB_IMAGE_ID}"

# 6. Check Alembic schema compatibility (NEVER auto-downgrade DB)
LIVE_ALEMBIC="unknown"
LIVE_ALEMBIC_RAW="$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${PG_SERVICE}" \
    psql -v ON_ERROR_STOP=1 -tAc \
    "SELECT COALESCE((SELECT version_num FROM alembic_version LIMIT 1), 'none');" \
    -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}" 2>/dev/null || true)"
LIVE_ALEMBIC="$(printf '%s' "${LIVE_ALEMBIC_RAW}" | tr -d '[:space:]')"
LIVE_ALEMBIC="${LIVE_ALEMBIC:-unknown}"

TARGET_ALEMBIC="${ALEMBIC_AFTER:-unknown}"
echo "Database Alembic revision check: live='${LIVE_ALEMBIC}', rollback_target='${TARGET_ALEMBIC}'"
if [[ "${LIVE_ALEMBIC}" != "${TARGET_ALEMBIC}" && "${TARGET_ALEMBIC}" != "unknown" ]]; then
    echo "================================================================================" >&2
    echo "[WARN] SCHEMA COMPATIBILITY NOTICE:" >&2
    echo "  Live DB Alembic revision is '${LIVE_ALEMBIC}', while rolled-back code expects '${TARGET_ALEMBIC}'." >&2
    echo "  Automatic 'alembic downgrade' and automatic DB restore were NOT executed." >&2
    echo "  If '${LIVE_ALEMBIC}' contains additive-only changes, verify compatibility." >&2
    echo "  If breaking schema drift exists, restore pre-migration backup using restore_postgres.sh." >&2
    echo "================================================================================" >&2
fi

# 7. Record rollback state metadata
ROLLBACK_TS="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
ROLLBACK_LOG_ID="rollback_${RELEASE_ID}_$(date -u '+%Y%m%dT%H%M%SZ')"
if [[ -f "${RELEASE_STATE_DIR}/history/${RELEASE_ID}.meta" ]]; then
    cp "${RELEASE_STATE_DIR}/history/${RELEASE_ID}.meta" "${RELEASE_STATE_DIR}/current.meta"
    if [[ -f "${RELEASE_STATE_DIR}/history/${RELEASE_ID}.json" ]]; then
        cp "${RELEASE_STATE_DIR}/history/${RELEASE_ID}.json" "${RELEASE_STATE_DIR}/current.json"
    fi
else
    cp "${TARGET_META}" "${RELEASE_STATE_DIR}/current.meta"
fi
cat >> "${RELEASE_STATE_DIR}/current.meta" <<EOF
LAST_ROLLBACK_AT='${ROLLBACK_TS}'
ROLLED_BACK_FROM='${PREV_ACTIVE_ID}'
EOF
cp "${RELEASE_STATE_DIR}/current.meta" "${RELEASE_STATE_DIR}/history/${ROLLBACK_LOG_ID}.meta"

echo "=== SiteSecura Image-Based Rollback Completed Successfully: ${RELEASE_ID} ==="
