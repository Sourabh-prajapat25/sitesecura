#!/usr/bin/env bash
# ==============================================================================
# SiteSecura MR-7 — Read-Only Production Monitoring Diagnostic Script
#
# SAFETY GUARANTEES:
# - Strictly READ-ONLY: zero DB writes, zero migrations, zero queue mutations/purges,
#   zero service restarts, zero manual scan triggers.
# - Masks customer domains, emails, Bearer tokens, and embedded URL credentials.
# - Never prints .env files, DB passwords, Redis URLs with auth, or ADMIN_TOKEN.
#
# EXIT CODES:
#   0 = All mandatory checks passed
#   1 = One or more critical checks failed (FAIL)
#   2 = Required checks could not be completed (UNKNOWN, e.g. container unavailable)
# ==============================================================================

set -u -o pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
API_CONTAINER="${API_CONTAINER:-scanly-prod-api}"
WORKER_CONTAINER="${WORKER_CONTAINER:-scanly-prod-worker}"
BEAT_CONTAINER="${BEAT_CONTAINER:-scanly-prod-beat}"
PG_CONTAINER="${PG_CONTAINER:-scanly-prod-postgres}"
REDIS_CONTAINER="${REDIS_CONTAINER:-scanly-prod-redis}"
WEB_CONTAINER="${WEB_CONTAINER:-scanly-prod-web}"
NGINX_CONTAINER="${NGINX_CONTAINER:-scanly-prod-nginx}"

LOG_SINCE="${LOG_SINCE:-30m}"

PASS_COUNT=0
WARN_COUNT=0
FAIL_COUNT=0
UNKNOWN_COUNT=0

report_pass() {
    PASS_COUNT=$((PASS_COUNT + 1))
    echo "[PASS] $1"
}

report_warn() {
    WARN_COUNT=$((WARN_COUNT + 1))
    echo "[WARN] $1"
}

report_fail() {
    FAIL_COUNT=$((FAIL_COUNT + 1))
    echo "[FAIL] $1" >&2
}

report_unknown() {
    UNKNOWN_COUNT=$((UNKNOWN_COUNT + 1))
    echo "[UNKNOWN] $1" >&2
}

section() {
    echo ""
    echo "========================================================================"
    echo "$1"
    echo "========================================================================"
}

sanitize_logs() {
    sed -E \
        -e 's/domain=[^ ,;)]+/domain=[REDACTED]/g' \
        -e 's/([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})/[REDACTED_EMAIL]/g' \
        -e 's#://[^:@[:space:]]+:[^@[:space:]]+@#://[REDACTED]@#g' \
        -e 's/(Bearer )[A-Za-z0-9._-]+/\1[REDACTED]/g'
}

container_running() {
    local name="$1"
    docker inspect -f '{{.State.Running}}' "${name}" 2>/dev/null | grep -qx "true"
}

run_psql_readonly_raw() {
    local sql="$1"
    docker exec -i "${PG_CONTAINER}" sh -c \
        'PGOPTIONS="-c default_transaction_read_only=on" psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}"' \
        <<< "${sql}"
}

run_psql_scalar() {
    local sql="$1"
    docker exec -i "${PG_CONTAINER}" sh -c \
        'PGOPTIONS="-c default_transaction_read_only=on" psql -v ON_ERROR_STOP=1 -t -A -U "${POSTGRES_USER:-postgres}" -d "${POSTGRES_DB:-scanly}"' \
        <<< "${sql}"
}

echo "SiteSecura Read-Only Production Monitoring Diagnostics (MR-7)"
echo "Timestamp UTC: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
echo "Working Dir  : $(pwd)"

# ------------------------------------------------------------------------------
section "1. HOST REPOSITORY GIT & DEPLOY CONTEXT"
# ------------------------------------------------------------------------------
if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    echo "Branch      : $(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo unknown)"
    echo "HEAD        : $(git rev-parse HEAD 2>/dev/null || echo unknown)"
    echo "Dirty files : $(git status --porcelain 2>/dev/null | wc -l | tr -d ' ') entries"
else
    echo "[INFO] Current directory is not a Git worktree."
fi
if [ -f "${COMPOSE_FILE}" ]; then
    report_pass "Compose file present (${COMPOSE_FILE})"
else
    report_unknown "Compose file missing (${COMPOSE_FILE})"
fi

# ------------------------------------------------------------------------------
section "2. DOCKER COMPOSE SERVICES & CONTAINER HEALTH"
# ------------------------------------------------------------------------------
if command -v docker >/dev/null 2>&1; then
    docker ps -a --filter "name=scanly-prod" --format "table {{.Names}}\t{{.Image}}\t{{.Status}}" 2>&1 || report_unknown "Unable to list Docker containers"
    for c in "${PG_CONTAINER}" "${REDIS_CONTAINER}" "${API_CONTAINER}" "${WORKER_CONTAINER}" "${BEAT_CONTAINER}"; do
        if container_running "${c}"; then
            c_health=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}running{{end}}' "${c}" 2>/dev/null || echo "unknown")
            if [ "${c_health}" = "healthy" ] || [ "${c_health}" = "running" ]; then
                report_pass "Mandatory container '${c}' state=${c_health}"
            else
                report_fail "Mandatory container '${c}' unhealthy (state=${c_health})"
            fi
        else
            report_unknown "Mandatory container '${c}' is not running or unreachable"
        fi
    done
    for c in "${WEB_CONTAINER}" "${NGINX_CONTAINER}"; do
        if container_running "${c}"; then
            c_health=$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}running{{end}}' "${c}" 2>/dev/null || echo "unknown")
            echo "[INFO] Edge/Frontend container '${c}' state=${c_health}"
        else
            report_warn "Optional edge container '${c}' not running"
        fi
    done
else
    report_unknown "docker CLI not found on host"
fi

# ------------------------------------------------------------------------------
section "3. DEPLOYED CODE & CONTAINER PATH INTEGRITY (/app/apps/api)"
# ------------------------------------------------------------------------------
for c in "${API_CONTAINER}" "${WORKER_CONTAINER}" "${BEAT_CONTAINER}"; do
    echo "--- ${c} ---"
    if container_running "${c}"; then
        if docker exec "${c}" sh -c '
            test -f /app/apps/api/alembic.ini &&
            test -f /app/apps/api/app/tasks/worker.py &&
            test -f /app/apps/api/app/tasks/celery_app.py &&
            test -f /app/apps/api/app/services/monitoring_service.py &&
            test -f /app/apps/api/app/api/v1/websites.py &&
            test -f /app/apps/api/app/services/admin_service.py &&
            sha256sum /app/apps/api/app/tasks/worker.py /app/apps/api/app/tasks/celery_app.py /app/apps/api/app/services/monitoring_service.py /app/apps/api/app/api/v1/websites.py /app/apps/api/app/services/admin_service.py &&
            ls -1 /app/apps/api/alembic/versions/ | sort | tail -n 5
        ' 2>&1; then
            report_pass "Backend code & Alembic files verified in '${c}' (/app/apps/api)"
        else
            report_fail "Expected backend files missing under /app/apps/api in '${c}'"
        fi
        if docker exec "${c}" python -c '
import app.tasks.worker as w
import app.services.monitoring_service as ms
import app.services.admin_service as ads
print("symbols:", {
    "mr1_sync_helper": hasattr(ms, "sync_website_monitoring_state"),
    "mr2_lapse_helper": hasattr(ms, "pause_organization_monitoring_for_lapse_sync"),
    "mr2_orphan_repair": hasattr(ms, "repair_orphaned_monitoring_records_sync"),
    "worker_stale_watchdog": hasattr(w, "recover_stale_scans_task"),
    "worker_heartbeat": hasattr(w, "_record_monitoring_heartbeat"),
})
' 2>&1; then
            report_pass "Python monitoring modules import cleanly in '${c}'"
        else
            report_fail "Python monitoring symbol check failed in '${c}'"
        fi
    else
        report_unknown "Cannot verify code paths in '${c}' (container not running)"
    fi
done

# ------------------------------------------------------------------------------
section "4. ALEMBIC MIGRATION STATE (READ-ONLY)"
# ------------------------------------------------------------------------------
if container_running "${API_CONTAINER}"; then
    ALEMBIC_HEADS=""
    ALEMBIC_CUR=""
    if ALEMBIC_HEADS=$(docker exec "${API_CONTAINER}" sh -c 'cd /app/apps/api && alembic heads' 2>&1) &&
       ALEMBIC_CUR=$(docker exec "${API_CONTAINER}" sh -c 'cd /app/apps/api && alembic current' 2>&1); then
        echo "alembic heads  : ${ALEMBIC_HEADS}"
        echo "alembic current: ${ALEMBIC_CUR}"
        HEAD_COUNT=$(echo "${ALEMBIC_HEADS}" | grep -c "(head)" || true)
        HEAD_REV=$(echo "${ALEMBIC_HEADS}" | awk '{print $1}' | head -n 1)
        if [ "${HEAD_COUNT}" -eq 1 ] && echo "${ALEMBIC_CUR}" | grep -q "${HEAD_REV}"; then
            report_pass "Alembic at single head (${HEAD_REV})"
        else
            report_fail "Alembic current revision does not match single head (heads=${ALEMBIC_HEADS}, current=${ALEMBIC_CUR})"
        fi
    else
        report_fail "Alembic CLI check failed in '${API_CONTAINER}': ${ALEMBIC_HEADS} ${ALEMBIC_CUR}"
    fi
else
    report_unknown "Alembic CLI check skipped ('${API_CONTAINER}' not running)"
fi

if container_running "${PG_CONTAINER}"; then
    if REV_ROW=$(run_psql_scalar "SELECT version_num || '|' || length(version_num) FROM alembic_version LIMIT 1;" 2>&1); then
        echo "alembic_version row: ${REV_ROW}"
        VER_COL_LEN=$(run_psql_scalar "SELECT coalesce(character_maximum_length, 0) FROM information_schema.columns WHERE table_schema = current_schema() AND table_name = 'alembic_version' AND column_name = 'version_num';" 2>&1 || echo "0")
        echo "alembic_version.version_num max_len: ${VER_COL_LEN}"
        if [ "${VER_COL_LEN:-0}" -ge 128 ] 2>/dev/null; then
            report_pass "alembic_version.version_num column width >= 128 (${VER_COL_LEN})"
        else
            report_warn "alembic_version.version_num max length is ${VER_COL_LEN} (< 128)"
        fi
    else
        report_fail "Failed to query alembic_version table: ${REV_ROW}"
    fi
else
    report_unknown "PostgreSQL alembic_version check skipped ('${PG_CONTAINER}' not running)"
fi

# ------------------------------------------------------------------------------
section "5. REDIS, CELERY WORKER, BEAT & QUEUE HEALTH (READ-ONLY)"
# ------------------------------------------------------------------------------
if container_running "${REDIS_CONTAINER}"; then
    if REDIS_PING=$(docker exec "${REDIS_CONTAINER}" redis-cli PING 2>&1) && [ "${REDIS_PING}" = "PONG" ]; then
        report_pass "Redis PING -> PONG"
        QUEUE_LEN=$(docker exec "${REDIS_CONTAINER}" redis-cli LLEN celery 2>/dev/null || echo "unknown")
        DISP_RAW=$(docker exec "${REDIS_CONTAINER}" redis-cli GET sitesecura:monitoring:dispatcher_heartbeat 2>/dev/null || echo "")
        WD_RAW=$(docker exec "${REDIS_CONTAINER}" redis-cli GET sitesecura:monitoring:watchdog_heartbeat 2>/dev/null || echo "")
        echo "queue_len_celery=${QUEUE_LEN}"
        echo "dispatcher_heartbeat=${DISP_RAW:-NONE}"
        echo "watchdog_heartbeat=${WD_RAW:-NONE}"

        if [ -n "${DISP_RAW}" ]; then
            HB_AGE=$(docker exec -i "${API_CONTAINER}" python -c '
import json, sys
from datetime import datetime, timezone
try:
    payload = json.loads(sys.argv[1])
    dt = datetime.fromisoformat(str(payload["last_run_at"]))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    print(int(max(0, (datetime.now(timezone.utc) - dt).total_seconds())))
except Exception:
    print("INVALID")
' "${DISP_RAW}" 2>/dev/null || echo "UNKNOWN")
            echo "dispatcher_heartbeat_age_seconds=${HB_AGE}"
            if [ "${HB_AGE}" = "INVALID" ] || [ "${HB_AGE}" = "UNKNOWN" ]; then
                report_unknown "Unable to compute dispatcher heartbeat age"
            elif [ "${HB_AGE}" -le 180 ] 2>/dev/null; then
                report_pass "Dispatcher heartbeat fresh (${HB_AGE}s <= 180s)"
            else
                report_fail "Dispatcher heartbeat stale (${HB_AGE}s > 180s)"
            fi
        else
            report_fail "Missing sitesecura:monitoring:dispatcher_heartbeat in Redis"
        fi
    else
        report_fail "Redis PING failed (${REDIS_PING})"
    fi
else
    report_unknown "Redis check skipped ('${REDIS_CONTAINER}' not running)"
fi

if container_running "${WORKER_CONTAINER}"; then
    if WORKER_PING=$(docker exec "${WORKER_CONTAINER}" celery -A app.tasks.celery_app.celery_app inspect ping --timeout=5 2>&1) && echo "${WORKER_PING}" | grep -q "pong"; then
        report_pass "Celery worker responded to ping"
    else
        report_fail "Celery worker failed inspect ping"
    fi

    if ACTIVE_QUEUES=$(docker exec "${WORKER_CONTAINER}" celery -A app.tasks.celery_app.celery_app inspect active_queues --timeout=5 2>&1) && echo "${ACTIVE_QUEUES}" | grep -q "'name': 'celery'\|\"name\": \"celery\"\|'celery'"; then
        report_pass "Celery worker consumes expected 'celery' queue"
    else
        report_fail "Celery worker is NOT consuming expected 'celery' queue"
    fi

    REG_TASKS=$(docker exec "${WORKER_CONTAINER}" celery -A app.tasks.celery_app.celery_app inspect registered --timeout=5 2>&1 || echo "")
    if echo "${REG_TASKS}" | grep -q "schedule_monitored_scans_task" &&
       echo "${REG_TASKS}" | grep -q "run_monitoring_scan_task" &&
       echo "${REG_TASKS}" | grep -q "recover_stale_scans_task"; then
        report_pass "Monitoring scheduler, worker & watchdog tasks registered"
    else
        report_fail "Missing registered monitoring Celery task(s) (schedule/run/recover)"
    fi
else
    report_unknown "Celery worker inspection skipped ('${WORKER_CONTAINER}' not running)"
fi

if container_running "${BEAT_CONTAINER}"; then
    BEAT_PROC=$(docker exec "${BEAT_CONTAINER}" python -c 'import pathlib; cmds=["pid=" + p.name + " " + (p / "cmdline").read_bytes().decode("utf-8", "ignore").replace("\x00", " ").strip() for p in pathlib.Path("/proc").glob("[0-9]*") if (p / "cmdline").exists()]; hits=[c for c in cmds if "celery" in c and "beat" in c]; print("\n".join(hits))' 2>/dev/null || true)
    if [ -n "${BEAT_PROC}" ]; then
        report_pass "Celery Beat scheduler process active"
    else
        report_fail "Celery Beat scheduler process not active inside '${BEAT_CONTAINER}'"
    fi
else
    report_unknown "Celery Beat process check skipped ('${BEAT_CONTAINER}' not running)"
fi

# ------------------------------------------------------------------------------
section "6. AGGREGATE MONITORING DB DIAGNOSTICS (READ-ONLY, ZERO PII)"
# ------------------------------------------------------------------------------
if container_running "${PG_CONTAINER}"; then
    DB_METRICS=""
    if DB_METRICS=$(run_psql_scalar "
    WITH mon_agg AS (
      SELECT
        count(*) AS total_websites,
        count(*) FILTER (WHERE w.monitoring_enabled) AS websites_monitoring_enabled,
        count(*) FILTER (WHERE w.monitoring_enabled AND m.id IS NULL) AS enabled_sites_missing_mon,
        count(m.id) AS total_mon_rows,
        count(m.id) FILTER (WHERE m.organization_id IS NULL) AS missing_org_id,
        count(m.id) FILTER (WHERE m.organization_id IS NOT NULL AND m.organization_id != w.organization_id) AS org_mismatch,
        count(m.id) FILTER (WHERE m.enabled = true AND w.monitoring_enabled = false) AS mon_enabled_site_disabled,
        count(m.id) FILTER (WHERE m.enabled = false AND w.monitoring_enabled = true) AS mon_disabled_site_enabled,
        count(m.id) FILTER (WHERE m.enabled AND m.status != 'paused') AS enabled_active_mon,
        count(m.id) FILTER (WHERE m.enabled AND m.status = 'error') AS legacy_error_status,
        count(m.id) FILTER (WHERE m.enabled AND m.status != 'paused' AND m.next_run_at IS NULL) AS null_next_run_at,
        count(m.id) FILTER (WHERE m.enabled AND m.status != 'paused' AND m.next_run_at <= now()) AS overdue_next_run_at,
        count(m.id) FILTER (WHERE m.execution_state IN ('queued', 'running') AND m.current_execution_id IS NULL) AS missing_exec_id_in_flight,
        coalesce(to_char(max(m.last_success_at), 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'), 'NONE') AS last_success_at,
        coalesce(to_char(min(m.next_run_at) FILTER (WHERE m.enabled AND m.status != 'paused'), 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'), 'NONE') AS earliest_next_run_at
      FROM websites w
      LEFT JOIN monitoring m ON m.website_id = w.id
    ),
    scan_agg AS (
      SELECT
        count(*) FILTER (WHERE status IN ('pending', 'queued') AND created_at <= now() - interval '10 minutes') AS stale_queued_scans,
        count(*) FILTER (WHERE status = 'running' AND (started_at <= now() - interval '15 minutes' OR (started_at IS NULL AND created_at <= now() - interval '15 minutes'))) AS stale_running_scans,
        coalesce(to_char(max(completed_at) FILTER (WHERE scan_type = 'monitoring' AND status = 'completed'), 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'), 'NONE') AS last_mon_scan_completed_at
      FROM scans
    )
    SELECT
      total_websites || '|' || websites_monitoring_enabled || '|' || enabled_sites_missing_mon || '|' ||
      total_mon_rows || '|' || missing_org_id || '|' || org_mismatch || '|' ||
      mon_enabled_site_disabled || '|' || mon_disabled_site_enabled || '|' || enabled_active_mon || '|' ||
      legacy_error_status || '|' || null_next_run_at || '|' || overdue_next_run_at || '|' ||
      missing_exec_id_in_flight || '|' || last_success_at || '|' || earliest_next_run_at || '|' ||
      stale_queued_scans || '|' || stale_running_scans || '|' || last_mon_scan_completed_at
    FROM mon_agg, scan_agg;
    " 2>&1); then
        IFS='|' read -r TOTAL_SITES WEB_MON_EN MISS_MON TOTAL_MON MISS_ORG ORG_MISMATCH MON_EN_DIS MON_DIS_EN EN_ACT LEG_ERR NULL_NEXT OVERDUE MISS_EXEC LAST_SUCC NEXT_RUN STALE_Q STALE_R LAST_SCAN_DONE <<< "${DB_METRICS}"
        echo "total_websites=${TOTAL_SITES} websites_monitoring_enabled=${WEB_MON_EN} total_monitoring_rows=${TOTAL_MON} enabled_active_mon=${EN_ACT}"
        echo "last_success_at=${LAST_SUCC} last_mon_scan_completed_at=${LAST_SCAN_DONE} earliest_next_run_at=${NEXT_RUN}"
        echo "missing_org_id=${MISS_ORG} org_mismatch=${ORG_MISMATCH} enabled_sites_missing_mon=${MISS_MON} legacy_error=${LEG_ERR}"
        echo "missing_exec_id_in_flight=${MISS_EXEC} stale_queued_scans=${STALE_Q} stale_running_scans=${STALE_R} overdue_next_run_at=${OVERDUE} null_next_run_at=${NULL_NEXT}"

        check_zero_metric() {
            local val="$1"
            local pass_msg="$2"
            local fail_msg="$3"
            local mode="${4:-fail}"
            if [[ "${val}" =~ ^[0-9]+$ ]]; then
                if [ "${val}" -eq 0 ]; then
                    report_pass "${pass_msg}"
                elif [ "${mode}" = "warn" ]; then
                    report_warn "${fail_msg} (${val})"
                else
                    report_fail "${fail_msg} (${val})"
                fi
            else
                report_fail "Unexpected non-numeric DB metric for '${fail_msg}': '${val}'"
            fi
        }

        check_zero_metric "${MISS_ORG}" "Zero monitoring rows with missing organization_id" "Monitoring rows with NULL organization_id"
        check_zero_metric "${ORG_MISMATCH}" "Zero monitoring/website organization mismatches" "Monitoring/website organization mismatches"
        check_zero_metric "${MISS_MON}" "Zero enabled websites missing monitoring rows" "Enabled websites missing monitoring rows"
        check_zero_metric "${LEG_ERR}" "Zero monitoring rows with legacy 'error' status" "Monitoring rows with legacy 'error' status"
        if [[ "${MON_EN_DIS}" =~ ^[0-9]+$ ]] && [[ "${MON_DIS_EN}" =~ ^[0-9]+$ ]]; then
            if [ "${MON_EN_DIS}" -eq 0 ] && [ "${MON_DIS_EN}" -eq 0 ]; then
                report_pass "Website and Monitoring enabled flags synchronized"
            else
                report_fail "Website/Monitoring enabled mismatch (mon_en_site_dis=${MON_EN_DIS}, mon_dis_site_en=${MON_DIS_EN})"
            fi
        else
            report_fail "Unexpected non-numeric website/monitoring sync flags (mon_en_site_dis='${MON_EN_DIS}', mon_dis_site_en='${MON_DIS_EN}')"
        fi
        check_zero_metric "${MISS_EXEC}" "Zero in-flight monitoring records missing current_execution_id" "In-flight records missing current_execution_id"
        check_zero_metric "${STALE_Q}" "Zero stale queued scans (>10m)" "Stale queued scans (>10m)"
        check_zero_metric "${STALE_R}" "Zero stale running scans (>15m)" "Stale running scans (>15m)"
        check_zero_metric "${NULL_NEXT}" "Zero enabled monitoring records with NULL next_run_at" "Enabled monitoring records with NULL next_run_at" "warn"
        check_zero_metric "${OVERDUE}" "Zero overdue monitoring records" "Overdue monitoring records waiting for dispatch" "warn"
    else
        report_fail "Read-only monitoring DB aggregate query failed: ${DB_METRICS}"
    fi
else
    report_unknown "Monitoring DB diagnostics skipped ('${PG_CONTAINER}' not running)"
fi

# ------------------------------------------------------------------------------
section "7. RECENT SANITIZED LOGS & API HEALTH"
# ------------------------------------------------------------------------------
if container_running "${API_CONTAINER}"; then
    if API_READY=$(docker exec "${API_CONTAINER}" curl -sf http://localhost:8000/api/v1/ready 2>&1); then
        echo "/api/v1/ready: ${API_READY}"
        report_pass "API readiness probe succeeded"
    else
        report_fail "API readiness probe failed: ${API_READY}"
    fi
    if [ -n "${ADMIN_TOKEN:-}" ]; then
        printf 'header = "Authorization: Bearer %s"\n' "${ADMIN_TOKEN}" | \
            docker exec -i "${API_CONTAINER}" curl -sf -K - http://localhost:8000/api/v1/admin/system/health 2>&1 | sanitize_logs || \
            report_warn "Optional /api/v1/admin/system/health query failed"
    else
        echo "[INFO] ADMIN_TOKEN not provided; skipping optional authenticated admin health call."
    fi
else
    report_unknown "API health checks skipped ('${API_CONTAINER}' not running)"
fi

if docker inspect "${WORKER_CONTAINER}" >/dev/null 2>&1; then
    echo "--- Worker Monitoring Log Excerpt (last ${LOG_SINCE}) ---"
    docker logs --since "${LOG_SINCE}" --tail 200 "${WORKER_CONTAINER}" 2>&1 \
        | grep -E "schedule_monitored_scans_task|run_monitoring_scan_task|recover_stale_scans_task|MONITORING_|FENCING_|ERROR|CRITICAL" \
        | tail -n 50 \
        | sanitize_logs || true
fi

echo ""
echo "========================================================================"
echo "SUMMARY: PASS=${PASS_COUNT} WARN=${WARN_COUNT} FAIL=${FAIL_COUNT} UNKNOWN=${UNKNOWN_COUNT}"
echo "========================================================================"

if [ "${FAIL_COUNT}" -gt 0 ]; then
    exit 1
fi
if [ "${UNKNOWN_COUNT}" -gt 0 ]; then
    exit 2
fi
exit 0
