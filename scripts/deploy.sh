#!/usr/bin/env bash
# ==============================================================================
# SiteSecura - Hardened Production Deployment Script (MR-10)
# Safe, atomic, image-tracked deployment with pre-migration PostgreSQL backup,
# strict failure gates, immutable release metadata, and fast rollback readiness.
# ==============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
COMPOSE_OVERRIDE_FILE="${COMPOSE_OVERRIDE_FILE:-}"
ENV_FILE="${ENV_FILE:-.env.production}"
_EXPLICIT_RELEASE_TAG="${RELEASE_TAG:-}"
_EXPLICIT_IMAGE_PREFIX="${IMAGE_PREFIX:-}"
RELEASE_TAG="${RELEASE_TAG:-latest}"
IMAGE_PREFIX="${IMAGE_PREFIX:-scanly}"
BACKUP_DIR="${BACKUP_DIR:-/var/backups/scanly}"
RELEASE_STATE_DIR="${RELEASE_STATE_DIR:-/var/lib/scanly/releases}"
LOCK_FILE="${LOCK_FILE:-/tmp/scanly-deploy.lock}"

DEPLOY_SKIP_GIT_PULL="${DEPLOY_SKIP_GIT_PULL:-0}"
DEPLOY_ALLOW_DIRTY="${DEPLOY_ALLOW_DIRTY:-0}"
DEPLOY_PREBUILT_RELEASE="${DEPLOY_PREBUILT_RELEASE:-0}"
RUN_DIAGNOSTICS_ON_DEPLOY="${RUN_DIAGNOSTICS_ON_DEPLOY:-0}"

HEALTHCHECK_SCRIPT="${HEALTHCHECK_SCRIPT:-${SCRIPT_DIR}/healthcheck.sh}"
HEALTHCHECK_RETRIES="${HEALTHCHECK_RETRIES:-6}"
HEALTHCHECK_INTERVAL="${HEALTHCHECK_INTERVAL:-5}"

PG_SERVICE="${PG_SERVICE:-postgres}"
REDIS_SERVICE="${REDIS_SERVICE:-redis}"
API_SERVICE="${API_SERVICE:-api}"
WORKER_SERVICE="${WORKER_SERVICE:-worker}"
EMAIL_WORKER_SERVICE="${EMAIL_WORKER_SERVICE:-email_worker}"
BEAT_SERVICE="${BEAT_SERVICE:-beat}"
WEB_SERVICE="${WEB_SERVICE:-web}"
NGINX_SERVICE="${NGINX_SERVICE:-nginx}"

# Acquire deploy/rollback mutex (flock on Linux; mkdir lock fallback on minimal shells)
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

echo "=== SiteSecura Hardened Production Deployment Starting: $(date -u '+%Y-%m-%dT%H:%M:%SZ') ==="

if [[ ! -f "${ENV_FILE}" ]]; then
    echo "[ERROR] Missing production environment file '${ENV_FILE}'." >&2
    exit 1
fi

if [[ ! -f "${COMPOSE_FILE}" ]]; then
    echo "[ERROR] Missing Docker Compose file '${COMPOSE_FILE}'." >&2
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
        echo "[ERROR] Missing Compose override file '${COMPOSE_OVERRIDE_FILE}'." >&2
        exit 1
    fi
    if [[ "${COMPOSE_OVERRIDE_FILE}" != /* ]]; then
        COMPOSE_OVERRIDE_FILE="$(cd "$(dirname "${COMPOSE_OVERRIDE_FILE}")" && pwd)/$(basename "${COMPOSE_OVERRIDE_FILE}")"
    fi
fi

# Validate release state directory is writable before mutating anything
mkdir -p "${RELEASE_STATE_DIR}/history"
if [[ ! -w "${RELEASE_STATE_DIR}" ]]; then
    echo "[ERROR] Release metadata directory '${RELEASE_STATE_DIR}' is not writable." >&2
    exit 1
fi

# Load environment configuration cleanly (exported for docker compose / sub-scripts)
set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

# Restore caller overrides or enforce staging immutable release discipline
if [[ -n "${_EXPLICIT_RELEASE_TAG}" ]]; then
    RELEASE_TAG="${_EXPLICIT_RELEASE_TAG}"
fi
if [[ -n "${_EXPLICIT_IMAGE_PREFIX}" ]]; then
    IMAGE_PREFIX="${_EXPLICIT_IMAGE_PREFIX}"
fi

ENV_MODE_LOWER="$(printf '%s' "${ENVIRONMENT:-}" | tr '[:upper:]' '[:lower:]')"
IS_STAGING_DEPLOY=0
if [[ "${ENV_MODE_LOWER}" == "staging" || "${ENV_MODE_LOWER}" == "stage" || "${COMPOSE_OVERRIDE_FILE}" == *staging* ]]; then
    IS_STAGING_DEPLOY=1
fi

if [[ "${IS_STAGING_DEPLOY}" -eq 1 ]]; then
    if [[ -z "${_EXPLICIT_RELEASE_TAG}" && ( -z "${RELEASE_TAG:-}" || "${RELEASE_TAG}" == "latest" || "${RELEASE_TAG}" == "staging" ) ]]; then
        echo "[ERROR] Explicit immutable RELEASE_TAG is required for staging deployments (e.g. RELEASE_TAG=staging-b68fa8a). Floating defaults ('staging'/'latest') are blocked." >&2
        exit 1
    fi
    if [[ "${RELEASE_TAG}" == "latest" || "${RELEASE_TAG}" == "staging" ]]; then
        echo "[ERROR] Floating RELEASE_TAG '${RELEASE_TAG}' is prohibited for staging. Provide an immutable tag such as 'staging-<release-id>'." >&2
        exit 1
    fi
    if [[ -z "${_EXPLICIT_IMAGE_PREFIX}" && "${IMAGE_PREFIX}" == "scanly" ]]; then
        IMAGE_PREFIX="scanly-staging"
    fi
fi

export IMAGE_PREFIX RELEASE_TAG

COMPOSE_ARGS=(--env-file "${ENV_FILE}" -f "${COMPOSE_FILE}")
if [[ -n "${COMPOSE_OVERRIDE_FILE}" ]]; then
    COMPOSE_ARGS+=(-f "${COMPOSE_OVERRIDE_FILE}")
fi
if [[ -n "${COMPOSE_PROJECT_NAME:-}" ]]; then
    COMPOSE_ARGS=(-p "${COMPOSE_PROJECT_NAME}" "${COMPOSE_ARGS[@]}")
fi

# Verify rendered Compose image references match IMAGE_PREFIX and RELEASE_TAG before mutating anything
COMPOSE_RENDERED_IMAGES="$(docker compose "${COMPOSE_ARGS[@]}" config --images 2>&1)" || {
    echo "[ERROR] Docker Compose configuration validation failed:" >&2
    echo "${COMPOSE_RENDERED_IMAGES}" >&2
    exit 1
}
for expected_comp in "${API_SERVICE}:api" "${WORKER_SERVICE}:worker" "${WEB_SERVICE}:web"; do
    svc_name="${expected_comp%%:*}"
    img_suffix="${expected_comp##*:}"
    expected_ref="${IMAGE_PREFIX}-${img_suffix}:${RELEASE_TAG}"
    actual_ref="$(docker compose "${COMPOSE_ARGS[@]}" config 2>/dev/null | awk -v s="${svc_name}" '
        /^services:/ { in_svc=1; next }
        in_svc && $0 ~ "^  " s ":$" { target=1; next }
        target && /^  [a-zA-Z0-9_-]+:/ { target=0 }
        target && /^    image:/ { print $2; exit }
    ')"
    if [[ -n "${actual_ref}" && "${actual_ref}" != "${expected_ref}" ]]; then
        echo "[ERROR] Image reference mismatch for service '${svc_name}': Compose expects '${actual_ref}', script IMAGE_PREFIX/RELEASE_TAG resolves to '${expected_ref}'." >&2
        exit 1
    fi
done

json_escape() {
    local val="${1:-}"
    val="${val//$'\r'/}"
    val="${val//$'\n'/ }"
    val="${val//\\/\\\\}"
    val="${val//\"/\\\"}"
    printf '%s' "${val}"
}

write_release_record() {
    local target_base="$1"
    local rel_id="$2"
    local ts_utc="$3"
    local git_commit="$4"
    local git_branch="$5"
    local rel_tag="$6"
    local alembic_before="$7"
    local alembic_after="$8"
    local api_ref="$9"
    local api_id="${10}"
    local worker_ref="${11}"
    local worker_id="${12}"
    local beat_ref="${13}"
    local beat_id="${14}"
    local web_ref="${15}"
    local web_id="${16}"
    local nginx_id="${17}"
    local status="${18}"
    local failure_reason="${19:-}"
    local deployed_via="${20:-deploy}"

    local meta_tmp="${target_base}.meta.tmp.$$"
    local json_tmp="${target_base}.json.tmp.$$"

    cat > "${meta_tmp}" <<EOF
RELEASE_ID=$(printf '%q' "${rel_id}")
TIMESTAMP_UTC=$(printf '%q' "${ts_utc}")
GIT_COMMIT=$(printf '%q' "${git_commit}")
GIT_BRANCH=$(printf '%q' "${git_branch}")
IMAGE_PREFIX=$(printf '%q' "${IMAGE_PREFIX}")
RELEASE_TAG=$(printf '%q' "${rel_tag}")
ALEMBIC_BEFORE=$(printf '%q' "${alembic_before}")
ALEMBIC_AFTER=$(printf '%q' "${alembic_after}")
API_IMAGE_REF=$(printf '%q' "${api_ref}")
API_IMAGE_ID=$(printf '%q' "${api_id}")
WORKER_IMAGE_REF=$(printf '%q' "${worker_ref}")
WORKER_IMAGE_ID=$(printf '%q' "${worker_id}")
BEAT_IMAGE_REF=$(printf '%q' "${beat_ref}")
BEAT_IMAGE_ID=$(printf '%q' "${beat_id}")
WEB_IMAGE_REF=$(printf '%q' "${web_ref}")
WEB_IMAGE_ID=$(printf '%q' "${web_id}")
NGINX_IMAGE_ID=$(printf '%q' "${nginx_id}")
STATUS=$(printf '%q' "${status}")
FAILURE_REASON=$(printf '%q' "${failure_reason}")
DEPLOYED_VIA=$(printf '%q' "${deployed_via}")
EOF
    mv "${meta_tmp}" "${target_base}.meta"

    cat > "${json_tmp}" <<EOF
{
  "release_id": "$(json_escape "${rel_id}")",
  "timestamp_utc": "$(json_escape "${ts_utc}")",
  "git_commit": "$(json_escape "${git_commit}")",
  "git_branch": "$(json_escape "${git_branch}")",
  "image_prefix": "$(json_escape "${IMAGE_PREFIX}")",
  "release_tag": "$(json_escape "${rel_tag}")",
  "alembic_before": "$(json_escape "${alembic_before}")",
  "alembic_after": "$(json_escape "${alembic_after}")",
  "api_image_ref": "$(json_escape "${api_ref}")",
  "api_image_id": "$(json_escape "${api_id}")",
  "worker_image_ref": "$(json_escape "${worker_ref}")",
  "worker_image_id": "$(json_escape "${worker_id}")",
  "beat_image_ref": "$(json_escape "${beat_ref}")",
  "beat_image_id": "$(json_escape "${beat_id}")",
  "web_image_ref": "$(json_escape "${web_ref}")",
  "web_image_id": "$(json_escape "${web_id}")",
  "nginx_image_id": "$(json_escape "${nginx_id}")",
  "status": "$(json_escape "${status}")",
  "failure_reason": "$(json_escape "${failure_reason}")",
  "deployed_via": "$(json_escape "${deployed_via}")"
}
EOF
    mv "${json_tmp}" "${target_base}.json"
}

inspect_image_id() {
    local ref="$1"
    (docker image inspect -f '{{.Id}}' "${ref}" 2>/dev/null || true) | tr -d '[:space:]'
}

get_compose_container_id() {
    local svc="$1"
    (docker compose "${COMPOSE_ARGS[@]}" ps -q "${svc}" 2>/dev/null | head -n 1 || true) | tr -d '[:space:]'
}

# 1. Validate Git synchronization & working tree cleanliness
echo "Step 1: Validating repository state..."
GIT_COMMIT="nogit"
GIT_BRANCH="unknown"
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    if [[ "${DEPLOY_ALLOW_DIRTY}" != "1" ]]; then
        DIRTY_ENTRIES="$(git status --porcelain)"
        if [[ -n "${DIRTY_ENTRIES}" ]]; then
            echo "[ERROR] Working tree has uncommitted changes. Clean/commit changes or set DEPLOY_ALLOW_DIRTY=1." >&2
            exit 1
        fi
    fi

    if [[ "${DEPLOY_SKIP_GIT_PULL}" != "1" ]]; then
        echo "Pulling fast-forward updates..."
        if ! git pull --ff-only; then
            echo "[ERROR] 'git pull --ff-only' failed. Resolve repository state before deploying." >&2
            exit 1
        fi
    else
        echo "Git pull skipped (DEPLOY_SKIP_GIT_PULL=1)."
    fi

    GIT_COMMIT="$( (git rev-parse HEAD 2>/dev/null || echo 'nogit') | tr -d '[:space:]' )"
    GIT_BRANCH="$( (git rev-parse --abbrev-ref HEAD 2>/dev/null || echo 'unknown') | tr -d '[:space:]' )"
else
    echo "Git repository metadata not present; continuing with artifact metadata."
fi

GIT_SHORT="${GIT_COMMIT:0:7}"
DEPLOY_TS_UTC="$(date -u '+%Y-%m-%dT%H:%M:%SZ' | tr -d '[:space:]')"
RELEASE_ID="$(date -u '+%Y%m%dT%H%M%SZ' | tr -d '[:space:]')_${GIT_SHORT}"
echo "Assigned Release ID: ${RELEASE_ID}"

# 2. Ensure core stateful infrastructure is running & healthy
echo "Step 2: Ensuring PostgreSQL and Redis are healthy..."
docker compose "${COMPOSE_ARGS[@]}" up -d "${PG_SERVICE}" "${REDIS_SERVICE}"

RETRIES=30
while [[ ${RETRIES} -gt 0 ]]; do
    if docker compose "${COMPOSE_ARGS[@]}" exec -T "${PG_SERVICE}" pg_isready -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}" >/dev/null 2>&1; then
        break
    fi
    sleep 2
    RETRIES=$((RETRIES - 1))
done
if [[ ${RETRIES} -le 0 ]]; then
    echo "[ERROR] PostgreSQL failed to become ready within timeout." >&2
    exit 1
fi

REDIS_RETRIES=20
while [[ ${REDIS_RETRIES} -gt 0 ]]; do
    if docker compose "${COMPOSE_ARGS[@]}" exec -T "${REDIS_SERVICE}" redis-cli ping 2>/dev/null | grep -qx "PONG"; then
        break
    fi
    sleep 1
    REDIS_RETRIES=$((REDIS_RETRIES - 1))
done
if [[ ${REDIS_RETRIES} -le 0 ]]; then
    echo "[ERROR] Redis failed to respond to PING within timeout." >&2
    exit 1
fi

PG_CONTAINER_ID="$(get_compose_container_id "${PG_SERVICE}")"
if [[ -z "${PG_CONTAINER_ID}" ]]; then
    echo "[ERROR] Could not resolve PostgreSQL container ID for service '${PG_SERVICE}'." >&2
    exit 1
fi

# 3. Strict database schema inspection & mandatory pre-migration backup
echo "Step 3: Inspecting PostgreSQL schema and running mandatory pre-migration backup..."
set +e
TABLE_COUNT_RAW=$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${PG_SERVICE}" \
    psql -v ON_ERROR_STOP=1 -tAc \
    "SELECT count(*) FROM information_schema.tables WHERE table_schema='public' AND table_type='BASE TABLE';" \
    -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}")
PSQL_RC=$?
set -e

TABLE_COUNT="$(printf '%s' "${TABLE_COUNT_RAW}" | tr -d '[:space:]')"
if [[ ${PSQL_RC} -ne 0 || ! "${TABLE_COUNT}" =~ ^[0-9]+$ ]]; then
    echo "[ERROR] PostgreSQL schema inspection failed (rc=${PSQL_RC}, output='${TABLE_COUNT_RAW}'). Aborting." >&2
    exit 1
fi

ALEMBIC_BEFORE="none"
if [[ "${TABLE_COUNT}" -gt 0 ]]; then
    set +e
    HAS_ALEMBIC_RAW=$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${PG_SERVICE}" \
        psql -v ON_ERROR_STOP=1 -tAc \
        "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_schema='public' AND table_name='alembic_version');" \
        -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}")
    HAS_ALEMBIC_RC=$?
    set -e
    HAS_ALEMBIC="$(printf '%s' "${HAS_ALEMBIC_RAW}" | tr -d '[:space:]')"
    if [[ ${HAS_ALEMBIC_RC} -ne 0 ]]; then
        echo "[ERROR] Failed checking alembic_version existence (rc=${HAS_ALEMBIC_RC})." >&2
        exit 1
    fi
    if [[ "${HAS_ALEMBIC}" == "t" ]]; then
        ALEMBIC_BEFORE="$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${PG_SERVICE}" \
            psql -v ON_ERROR_STOP=1 -tAc \
            "SELECT COALESCE((SELECT version_num FROM alembic_version LIMIT 1), 'none');" \
            -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}" | tr -d '[:space:]')"
        ALEMBIC_BEFORE="${ALEMBIC_BEFORE:-none}"
    fi

    echo "PostgreSQL has ${TABLE_COUNT} existing tables (Alembic revision: ${ALEMBIC_BEFORE}). Creating pre-migration backup..."
    ENV_FILE="${ENV_FILE}" \
    BACKUP_DIR="${BACKUP_DIR}" \
    PG_CONTAINER="${PG_CONTAINER_ID}" \
    ALEMBIC_REVISION="${ALEMBIC_BEFORE}" \
        bash "${SCRIPT_DIR}/backup_postgres.sh"
else
    echo "Fresh database detected (0 tables, Alembic revision: ${ALEMBIC_BEFORE}); skipping pre-migration backup."
fi

# 4. Snapshot previous known-good release BEFORE building or mutating containers
echo "Step 4: Capturing previous known-good release snapshot for rollback..."
PREV_CURRENT_META="${RELEASE_STATE_DIR}/current.meta"
LKG_META="${RELEASE_STATE_DIR}/last_known_good.meta"

if [[ -f "${PREV_CURRENT_META}" ]]; then
    # shellcheck disable=SC1090
    source <(sed 's/^/PREV_/' "${PREV_CURRENT_META}")
    if [[ "${PREV_STATUS:-}" == "deployed" || "${PREV_STATUS:-}" == "rolled_back" ]]; then
        if [[ -n "${PREV_API_IMAGE_ID:-}" && -n "${PREV_WORKER_IMAGE_ID:-}" && -n "${PREV_WEB_IMAGE_ID:-}" ]]; then
            if [[ -n "$(inspect_image_id "${PREV_API_IMAGE_ID}")" \
               && -n "$(inspect_image_id "${PREV_WORKER_IMAGE_ID}")" \
               && -n "$(inspect_image_id "${PREV_WEB_IMAGE_ID}")" ]]; then
                docker tag "${PREV_API_IMAGE_ID}" "${IMAGE_PREFIX}-api:rollback"
                docker tag "${PREV_WORKER_IMAGE_ID}" "${IMAGE_PREFIX}-worker:rollback"
                docker tag "${PREV_WEB_IMAGE_ID}" "${IMAGE_PREFIX}-web:rollback"
                cp "${PREV_CURRENT_META}" "${LKG_META}"
                if [[ -f "${RELEASE_STATE_DIR}/current.json" ]]; then
                    cp "${RELEASE_STATE_DIR}/current.json" "${RELEASE_STATE_DIR}/last_known_good.json"
                fi
                echo "Preserved last_known_good release '${PREV_RELEASE_ID}' and :rollback tags."
            else
                echo "[WARN] Previous current.meta release '${PREV_RELEASE_ID}' images are incomplete; retaining prior last_known_good if present."
            fi
        fi
    fi
elif [[ ! -f "${LKG_META}" ]]; then
    EXISTING_API_ID="$(inspect_image_id "${IMAGE_PREFIX}-api:${RELEASE_TAG}")"
    EXISTING_WORKER_ID="$(inspect_image_id "${IMAGE_PREFIX}-worker:${RELEASE_TAG}")"
    EXISTING_WEB_ID="$(inspect_image_id "${IMAGE_PREFIX}-web:${RELEASE_TAG}")"
    if [[ -n "${EXISTING_API_ID}" && -n "${EXISTING_WORKER_ID}" && -n "${EXISTING_WEB_ID}" ]]; then
        BOOTSTRAP_ID="pre_${RELEASE_ID}"
        docker tag "${EXISTING_API_ID}" "${IMAGE_PREFIX}-api:rollback"
        docker tag "${EXISTING_WORKER_ID}" "${IMAGE_PREFIX}-worker:rollback"
        docker tag "${EXISTING_WEB_ID}" "${IMAGE_PREFIX}-web:rollback"
        docker tag "${EXISTING_API_ID}" "${IMAGE_PREFIX}-api:release-${BOOTSTRAP_ID}"
        docker tag "${EXISTING_WORKER_ID}" "${IMAGE_PREFIX}-worker:release-${BOOTSTRAP_ID}"
        docker tag "${EXISTING_WEB_ID}" "${IMAGE_PREFIX}-web:release-${BOOTSTRAP_ID}"
        EXISTING_NGINX_ID="$(inspect_image_id "$(docker compose "${COMPOSE_ARGS[@]}" config --images 2>/dev/null | grep -E 'nginx' | head -n 1 || echo 'nginx:1.27-alpine')")"
        write_release_record "${RELEASE_STATE_DIR}/last_known_good" \
            "${BOOTSTRAP_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
            "${ALEMBIC_BEFORE}" "${ALEMBIC_BEFORE}" \
            "${IMAGE_PREFIX}-api:release-${BOOTSTRAP_ID}" "${EXISTING_API_ID}" \
            "${IMAGE_PREFIX}-worker:release-${BOOTSTRAP_ID}" "${EXISTING_WORKER_ID}" \
            "${IMAGE_PREFIX}-worker:release-${BOOTSTRAP_ID}" "${EXISTING_WORKER_ID}" \
            "${IMAGE_PREFIX}-web:release-${BOOTSTRAP_ID}" "${EXISTING_WEB_ID}" \
            "${EXISTING_NGINX_ID}" "deployed" "" "bootstrap_snapshot"
        cp "${RELEASE_STATE_DIR}/last_known_good.meta" "${RELEASE_STATE_DIR}/history/${BOOTSTRAP_ID}.meta"
        cp "${RELEASE_STATE_DIR}/last_known_good.json" "${RELEASE_STATE_DIR}/history/${BOOTSTRAP_ID}.json"
        echo "Bootstrapped initial last_known_good snapshot '${BOOTSTRAP_ID}' from running images."
    else
        echo "No prior complete image set found to snapshot as rollback target (initial deployment)."
    fi
fi

# 5. Build or verify candidate release images and assign immutable release tags
echo "Step 5: Preparing application images..."
if [[ "${DEPLOY_PREBUILT_RELEASE}" == "1" ]]; then
    echo "Using prebuilt release images for tag '${RELEASE_TAG}' (DEPLOY_PREBUILT_RELEASE=1)..."
else
    echo "Building application images (no destructive cache purge)..."
    if ! docker compose "${COMPOSE_ARGS[@]}" build; then
        echo "[ERROR] Image build failed. last_known_good metadata and rollback tags were NOT modified." >&2
        write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
            "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
            "${ALEMBIC_BEFORE}" "${ALEMBIC_BEFORE}" \
            "" "" "" "" "" "" "" "" "" \
            "failed" "image_build_failed" "deploy"
        exit 1
    fi
fi

API_IMAGE_ID="$(inspect_image_id "${IMAGE_PREFIX}-api:${RELEASE_TAG}")"
WORKER_IMAGE_ID="$(inspect_image_id "${IMAGE_PREFIX}-worker:${RELEASE_TAG}")"
WEB_IMAGE_ID="$(inspect_image_id "${IMAGE_PREFIX}-web:${RELEASE_TAG}")"

if [[ -z "${API_IMAGE_ID}" || -z "${WORKER_IMAGE_ID}" || -z "${WEB_IMAGE_ID}" ]]; then
    echo "[ERROR] Required release images missing after build/lookup (${IMAGE_PREFIX}-{api,worker,web}:${RELEASE_TAG})." >&2
    write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
        "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
        "${ALEMBIC_BEFORE}" "${ALEMBIC_BEFORE}" \
        "${IMAGE_PREFIX}-api:${RELEASE_TAG}" "${API_IMAGE_ID}" \
        "${IMAGE_PREFIX}-worker:${RELEASE_TAG}" "${WORKER_IMAGE_ID}" \
        "${IMAGE_PREFIX}-worker:${RELEASE_TAG}" "${WORKER_IMAGE_ID}" \
        "${IMAGE_PREFIX}-web:${RELEASE_TAG}" "${WEB_IMAGE_ID}" \
        "" "failed" "missing_built_image" "deploy"
    exit 1
fi

API_REL_REF="${IMAGE_PREFIX}-api:release-${RELEASE_ID}"
WORKER_REL_REF="${IMAGE_PREFIX}-worker:release-${RELEASE_ID}"
BEAT_REL_REF="${IMAGE_PREFIX}-worker:release-${RELEASE_ID}"
WEB_REL_REF="${IMAGE_PREFIX}-web:release-${RELEASE_ID}"

docker tag "${API_IMAGE_ID}" "${API_REL_REF}"
docker tag "${WORKER_IMAGE_ID}" "${WORKER_REL_REF}"
docker tag "${WEB_IMAGE_ID}" "${WEB_REL_REF}"

NGINX_IMAGE_ID="$(inspect_image_id "$(docker compose "${COMPOSE_ARGS[@]}" config 2>/dev/null | awk '/image:.*nginx/{print $2; exit}')")"
if [[ -z "${NGINX_IMAGE_ID}" ]]; then
    NGINX_IMAGE_ID="$(inspect_image_id 'nginx:1.27-alpine')"
fi

# 6. Apply database schema migrations BEFORE full container rollout
echo "Step 6: Running Alembic database migrations before rolling application containers..."
if ! docker compose "${COMPOSE_ARGS[@]}" run --rm --no-deps --workdir /app/apps/api "${API_SERVICE}" alembic upgrade head; then
    echo "[ERROR] Database migration failed! Automatic Alembic downgrade is DISABLED to protect data." >&2
    echo "[ERROR] Inspect database state and pre-migration backup before intervening or rolling back." >&2
    write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
        "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
        "${ALEMBIC_BEFORE}" "${ALEMBIC_BEFORE}" \
        "${API_REL_REF}" "${API_IMAGE_ID}" \
        "${WORKER_REL_REF}" "${WORKER_IMAGE_ID}" \
        "${BEAT_REL_REF}" "${WORKER_IMAGE_ID}" \
        "${WEB_REL_REF}" "${WEB_IMAGE_ID}" \
        "${NGINX_IMAGE_ID}" "failed" "alembic_migration_failed" "deploy"
    exit 1
fi

ALEMBIC_AFTER="$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${PG_SERVICE}" \
    psql -v ON_ERROR_STOP=1 -tAc \
    "SELECT COALESCE((SELECT version_num FROM alembic_version LIMIT 1), 'none');" \
    -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}" | tr -d '[:space:]')"
ALEMBIC_AFTER="${ALEMBIC_AFTER:-unknown}"

# 7. Start / cycle application stack without rebuilding
echo "Step 7: Starting updated services..."
if ! docker compose "${COMPOSE_ARGS[@]}" up -d --no-build --remove-orphans; then
    echo "[ERROR] Docker Compose startup failed. Roll back cleanly using ./scripts/rollback.sh." >&2
    write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
        "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
        "${ALEMBIC_BEFORE}" "${ALEMBIC_AFTER}" \
        "${API_REL_REF}" "${API_IMAGE_ID}" \
        "${WORKER_REL_REF}" "${WORKER_IMAGE_ID}" \
        "${BEAT_REL_REF}" "${WORKER_IMAGE_ID}" \
        "${WEB_REL_REF}" "${WEB_IMAGE_ID}" \
        "${NGINX_IMAGE_ID}" "failed" "compose_up_failed" "deploy"
    exit 1
fi

# 8. Post-deploy health verification gate
echo "Step 8: Running production healthcheck verification..."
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
    echo "[ERROR] Deployment healthcheck failed after ${HEALTHCHECK_RETRIES} attempts!" >&2
    echo "[ERROR] last_known_good remains intact. Run './scripts/rollback.sh' to restore verified prior images." >&2
    write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
        "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
        "${ALEMBIC_BEFORE}" "${ALEMBIC_AFTER}" \
        "${API_REL_REF}" "${API_IMAGE_ID}" \
        "${WORKER_REL_REF}" "${WORKER_IMAGE_ID}" \
        "${BEAT_REL_REF}" "${WORKER_IMAGE_ID}" \
        "${WEB_REL_REF}" "${WEB_IMAGE_ID}" \
        "${NGINX_IMAGE_ID}" "failed" "healthcheck_failed" "deploy"
    exit 1
fi

# 9. Verify running Beat, Worker & Email Worker share the exact same verified image ID
LIVE_WORKER_CID="$(get_compose_container_id "${WORKER_SERVICE}")"
LIVE_BEAT_CID="$(get_compose_container_id "${BEAT_SERVICE}")"
if [[ -n "${LIVE_WORKER_CID}" && -n "${LIVE_BEAT_CID}" ]]; then
    LIVE_WORKER_IMG="$(docker inspect -f '{{.Image}}' "${LIVE_WORKER_CID}" | tr -d '[:space:]')"
    LIVE_BEAT_IMG="$(docker inspect -f '{{.Image}}' "${LIVE_BEAT_CID}" | tr -d '[:space:]')"
    if [[ "${LIVE_WORKER_IMG}" != "${LIVE_BEAT_IMG}" ]]; then
        echo "[ERROR] Worker (${LIVE_WORKER_IMG}) and Beat (${LIVE_BEAT_IMG}) image IDs diverged!" >&2
        write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
            "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
            "${ALEMBIC_BEFORE}" "${ALEMBIC_AFTER}" \
            "${API_REL_REF}" "${API_IMAGE_ID}" \
            "${WORKER_REL_REF}" "${WORKER_IMAGE_ID}" \
            "${BEAT_REL_REF}" "${LIVE_BEAT_IMG}" \
            "${WEB_REL_REF}" "${WEB_IMAGE_ID}" \
            "${NGINX_IMAGE_ID}" "failed" "worker_beat_image_mismatch" "deploy"
        exit 1
    fi
    LIVE_EMAIL_WORKER_CID="$(get_compose_container_id "${EMAIL_WORKER_SERVICE}")"
    if [[ -n "${LIVE_EMAIL_WORKER_CID}" ]]; then
        LIVE_EMAIL_WORKER_IMG="$(docker inspect -f '{{.Image}}' "${LIVE_EMAIL_WORKER_CID}" | tr -d '[:space:]')"
        if [[ "${LIVE_EMAIL_WORKER_IMG}" != "${LIVE_WORKER_IMG}" ]]; then
            echo "[ERROR] Email Worker (${LIVE_EMAIL_WORKER_IMG}) and Worker (${LIVE_WORKER_IMG}) image IDs diverged!" >&2
            write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
                "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
                "${ALEMBIC_BEFORE}" "${ALEMBIC_AFTER}" \
                "${API_REL_REF}" "${API_IMAGE_ID}" \
                "${WORKER_REL_REF}" "${WORKER_IMAGE_ID}" \
                "${BEAT_REL_REF}" "${LIVE_BEAT_IMG}" \
                "${WEB_REL_REF}" "${WEB_IMAGE_ID}" \
                "${NGINX_IMAGE_ID}" "failed" "email_worker_image_mismatch" "deploy"
            exit 1
        fi
    fi
fi

# 10. Persist successful release metadata ONLY after all gates passed
write_release_record "${RELEASE_STATE_DIR}/history/${RELEASE_ID}" \
    "${RELEASE_ID}" "${DEPLOY_TS_UTC}" "${GIT_COMMIT}" "${GIT_BRANCH}" "${RELEASE_TAG}" \
    "${ALEMBIC_BEFORE}" "${ALEMBIC_AFTER}" \
    "${API_REL_REF}" "${API_IMAGE_ID}" \
    "${WORKER_REL_REF}" "${WORKER_IMAGE_ID}" \
    "${BEAT_REL_REF}" "${WORKER_IMAGE_ID}" \
    "${WEB_REL_REF}" "${WEB_IMAGE_ID}" \
    "${NGINX_IMAGE_ID}" "deployed" "" "deploy"

cp "${RELEASE_STATE_DIR}/history/${RELEASE_ID}.meta" "${RELEASE_STATE_DIR}/current.meta"
cp "${RELEASE_STATE_DIR}/history/${RELEASE_ID}.json" "${RELEASE_STATE_DIR}/current.json"

if [[ "${RUN_DIAGNOSTICS_ON_DEPLOY}" == "1" && -x "${SCRIPT_DIR}/diagnose_monitoring_prod.sh" ]]; then
    echo "Step 11: Running optional read-only monitoring diagnostics..."
    COMPOSE_FILE="${COMPOSE_FILE}" bash "${SCRIPT_DIR}/diagnose_monitoring_prod.sh" || true
fi

echo "=== SiteSecura Deployment Completed Successfully: ${RELEASE_ID} (Alembic: ${ALEMBIC_BEFORE} -> ${ALEMBIC_AFTER}) ==="
