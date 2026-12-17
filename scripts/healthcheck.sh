#!/usr/bin/env bash
# ==============================================================================
# SITESECURA - PRODUCTION HEALTHCHECK MONITORING SCRIPT
# Validates system health across all operational layers:
# - Docker container statuses
# - Nginx reverse proxy responsiveness
# - FastAPI API /health and /ready endpoints
# - Celery worker responsiveness
# - Host disk space threshold (<85%)
# ==============================================================================

set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.prod.yml}"
COMPOSE_OVERRIDE_FILE="${COMPOSE_OVERRIDE_FILE:-}"
ENV_FILE="${ENV_FILE:-.env.production}"
COMPOSE_ARGS=(-f "${COMPOSE_FILE}")
if [ -n "${COMPOSE_OVERRIDE_FILE}" ]; then
    COMPOSE_ARGS+=(-f "${COMPOSE_OVERRIDE_FILE}")
fi
if [ -f "${ENV_FILE}" ]; then
    COMPOSE_ARGS=(--env-file "${ENV_FILE}" "${COMPOSE_ARGS[@]}")
fi
if [ -n "${COMPOSE_PROJECT_NAME:-}" ]; then
    COMPOSE_ARGS=(-p "${COMPOSE_PROJECT_NAME}" "${COMPOSE_ARGS[@]}")
fi
API_URL="${API_URL:-http://localhost:8000}"
NGINX_URL="${NGINX_URL:-http://localhost:80/nginx-health}"
API_SERVICE="${API_SERVICE:-api}"
WORKER_SERVICE="${WORKER_SERVICE:-worker}"
EMAIL_WORKER_SERVICE="${EMAIL_WORKER_SERVICE:-email_worker}"
BEAT_SERVICE="${BEAT_SERVICE:-beat}"
WEB_SERVICE="${WEB_SERVICE:-web}"
NGINX_SERVICE="${NGINX_SERVICE:-nginx}"
FAILURES=0

echo "=== SITESECURA PRODUCTION HEALTHCHECK: $(date -u) ==="

# 1. Check Container Health Status
echo "Checking Docker container statuses..."
UNHEALTHY=$(docker compose "${COMPOSE_ARGS[@]}" ps --format '{{.Service}} {{.Health}}' | grep -v 'healthy' || true)
if [ -n "${UNHEALTHY}" ]; then
    echo "WARNING: One or more containers are not reporting 'healthy':"
    echo "${UNHEALTHY}"
else
    echo "All monitored Docker services report 'healthy'."
fi

# 2. Check Nginx Health
echo "Checking Nginx reverse proxy..."
if curl -sf "${NGINX_URL}" >/dev/null 2>&1 || docker compose "${COMPOSE_ARGS[@]}" exec -T "${NGINX_SERVICE}" wget --no-verbose --tries=1 --spider http://localhost:80/nginx-health >/dev/null 2>&1; then
    echo "Nginx reverse proxy: OK"
else
    echo "ERROR: Nginx reverse proxy endpoint (${NGINX_URL}) failed!" >&2
    FAILURES=$((FAILURES + 1))
fi

# 2b. Check Next.js Frontend Availability
echo "Checking Frontend Next.js (web:3000)..."
if docker compose "${COMPOSE_ARGS[@]}" exec -T "${WEB_SERVICE}" wget --no-verbose --tries=1 --spider http://localhost:3000/ >/dev/null 2>&1; then
    echo "Next.js Web: OK"
else
    echo "ERROR: Next.js Web frontend probe failed!" >&2
    FAILURES=$((FAILURES + 1))
fi

# 3. Check Backend API Liveness
echo "Checking API Liveness (/api/v1/health)..."
HEALTH_RES=$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${API_SERVICE}" curl -sf http://localhost:8000/api/v1/health 2>/dev/null || echo "FAILED")
if echo "${HEALTH_RES}" | grep -q '"status":"ok"'; then
    echo "API Liveness: OK"
else
    echo "ERROR: API Liveness probe failed! Output: ${HEALTH_RES}" >&2
    exit 1
fi

# 4. Check Backend API Readiness (Database & Redis)
echo "Checking API Readiness (/api/v1/ready)..."
READY_RES=$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${API_SERVICE}" curl -sf http://localhost:8000/api/v1/ready 2>/dev/null || echo "FAILED")
if echo "${READY_RES}" | grep -q '"status":"ready"'; then
    echo "API Readiness: OK (Database & Redis connected)"
else
    echo "ERROR: API Readiness probe reported degradation! Output: ${READY_RES}" >&2
    FAILURES=$((FAILURES + 1))
fi

# 5. Check Celery Worker Queue Responsiveness
echo "Checking Celery worker ping..."
WORKER_PING=$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${WORKER_SERVICE}" celery -A app.tasks.celery_app.celery_app inspect ping --timeout=5 2>/dev/null || echo "FAILED")
if echo "${WORKER_PING}" | grep -q 'pong'; then
    echo "Celery worker: OK (responded to ping)"
else
    echo "ERROR: Celery worker did not respond to ping!" >&2
    FAILURES=$((FAILURES + 1))
fi

# 5a-2. Check Dedicated Email Worker Ping (if configured in Compose)
if docker compose "${COMPOSE_ARGS[@]}" config --services 2>/dev/null | grep -qx "${EMAIL_WORKER_SERVICE}"; then
    echo "Checking Celery email worker ping..."
    EMAIL_WORKER_PING=$(docker compose "${COMPOSE_ARGS[@]}" exec -T "${EMAIL_WORKER_SERVICE}" celery -A app.tasks.celery_app.celery_app inspect ping --timeout=5 2>/dev/null || echo "FAILED")
    if echo "${EMAIL_WORKER_PING}" | grep -q 'pong'; then
        echo "Celery email worker: OK (responded to ping)"
    else
        echo "ERROR: Celery email worker did not respond to ping!" >&2
        FAILURES=$((FAILURES + 1))
    fi
fi

# 5b. Check Celery Beat Scheduler
echo "Checking Celery Beat scheduler status..."
BEAT_RUNNING=$( (docker compose "${COMPOSE_ARGS[@]}" ps "${BEAT_SERVICE}" --format '{{.State}}' 2>/dev/null || echo "unknown") | tr -d '[:space:]' )
if [ "${BEAT_RUNNING}" = "running" ]; then
    echo "Celery Beat Scheduler: OK (running)"
else
    echo "ERROR: Celery Beat scheduler container is not running (State: ${BEAT_RUNNING})!" >&2
    FAILURES=$((FAILURES + 1))
fi

# 6. Check Host Disk Usage Threshold
echo "Checking Host Disk Space..."
DISK_USAGE=$(df -h / | awk 'NR==2 {print $5}' | tr -d '%')
if [ "${DISK_USAGE}" -gt 85 ]; then
    echo "CRITICAL: Host disk usage is above 85% (${DISK_USAGE}%)!" >&2
    exit 1
elif [ "${DISK_USAGE}" -gt 70 ]; then
    echo "WARNING: Host disk usage is above 70% (${DISK_USAGE}%)."
else
    echo "Host disk usage: OK (${DISK_USAGE}% utilized)."
fi

if [ "${FAILURES}" -gt 0 ]; then
    echo "=== HEALTHCHECK FAILED WITH ${FAILURES} SUBSYSTEM ERROR(S) ===" >&2
    exit 1
fi

echo "=== HEALTHCHECK COMPLETED SUCCESSFULLY ==="
exit 0
