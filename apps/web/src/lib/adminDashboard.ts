import type { AdminDashboardStats, AdminSystemHealth } from "@/types";

export type HealthTone = "success" | "warning" | "critical" | "neutral";

export interface HealthBadgeState {
  label: "Healthy" | "Degraded" | "Unavailable" | "Unknown" | "Loading";
  tone: HealthTone;
  detail?: string;
}

export interface PostgresHealthView extends HealthBadgeState {
  migrationHead: string;
}

export interface RedisHealthView extends HealthBadgeState {
  queueDepthLabel: string;
}

export interface CeleryHealthView extends HealthBadgeState {
  workersLabel: string;
  beatLabel: string;
}

export function derivePostgresHealthSummary(
  health: AdminSystemHealth | null,
  healthError: string | null,
  loading: boolean
): PostgresHealthView {
  if (loading && !health && !healthError) {
    return { label: "Loading", tone: "neutral", migrationHead: "Loading..." };
  }
  if (healthError || !health || !health.database) {
    return { label: "Unavailable", tone: "critical", migrationHead: "Unavailable" };
  }

  const rawStatus = (health.database.status || "").trim().toLowerCase();
  const rawHead = (health.database.migration_head || "").trim();
  const migrationHead =
    !rawHead || rawHead.toLowerCase() === "unknown" ? "Unavailable" : rawHead;

  if (rawStatus === "healthy") {
    return { label: "Healthy", tone: "success", migrationHead };
  }
  if (rawStatus.startsWith("unhealthy")) {
    return { label: "Unavailable", tone: "critical", migrationHead };
  }
  return { label: "Unknown", tone: "neutral", migrationHead };
}

export function deriveRedisHealthSummary(
  health: AdminSystemHealth | null,
  healthError: string | null,
  loading: boolean
): RedisHealthView {
  if (loading && !health && !healthError) {
    return { label: "Loading", tone: "neutral", queueDepthLabel: "—" };
  }
  if (healthError || !health || !health.redis) {
    return { label: "Unavailable", tone: "critical", queueDepthLabel: "Unavailable" };
  }

  const status = (health.redis.status || "").trim().toLowerCase();
  const reachable = health.redis.broker_reachable;
  const rawDepth = health.redis.queue_depth_celery;
  const queueDepthLabel =
    typeof rawDepth === "number"
      ? String(rawDepth)
      : rawDepth === "unknown"
      ? "Unknown"
      : status === "disconnected" || reachable === false
      ? "Unavailable"
      : "Unknown";

  if (status === "connected" && reachable !== false) {
    return { label: "Healthy", tone: "success", queueDepthLabel };
  }
  if (status === "disconnected" || status === "unconfigured" || reachable === false) {
    return { label: "Unavailable", tone: "critical", queueDepthLabel };
  }
  return { label: "Unknown", tone: "neutral", queueDepthLabel };
}

function formatBeatStatusLabel(beatStatus?: string): string {
  const s = (beatStatus || "").trim().toLowerCase();
  if (s === "operational") return "Healthy";
  if (s === "stale") return "Degraded (stale)";
  if (s === "no_heartbeat_recorded") return "Unavailable (no heartbeat)";
  return "Unknown";
}

export function deriveCeleryHealthSummary(
  health: AdminSystemHealth | null,
  healthError: string | null,
  loading: boolean
): CeleryHealthView {
  if (loading && !health && !healthError) {
    return {
      label: "Loading",
      tone: "neutral",
      workersLabel: "Loading...",
      beatLabel: "Loading...",
    };
  }
  if (healthError || !health || !health.celery) {
    return {
      label: "Unavailable",
      tone: "critical",
      workersLabel: "Unavailable",
      beatLabel: "Unavailable",
    };
  }

  const redisView = deriveRedisHealthSummary(health, healthError, false);
  const c = health.celery;
  const cStatus = (c.status || "").trim().toLowerCase();
  const monStatus = (c.monitoring_status || "").trim().toLowerCase();
  const beatStatus = (c.beat_status || "").trim().toLowerCase();
  const workers = typeof c.active_workers === "number" ? c.active_workers : null;

  const workersLabel =
    workers === null
      ? "Unknown"
      : workers === 1
      ? "1 active worker"
      : `${workers} active workers`;
  const beatLabel = formatBeatStatusLabel(c.beat_status);

  if (
    redisView.label === "Unavailable" ||
    cStatus === "unreachable" ||
    cStatus === "no_active_workers" ||
    workers === 0
  ) {
    return {
      label: "Unavailable",
      tone: "critical",
      workersLabel,
      beatLabel,
      detail: `${workersLabel} · Beat: ${beatLabel}`,
    };
  }

  if (!cStatus && workers === null) {
    return {
      label: "Unknown",
      tone: "neutral",
      workersLabel,
      beatLabel,
      detail: `${workersLabel} · Beat: ${beatLabel}`,
    };
  }

  if (
    cStatus === "operational" &&
    (workers === null || workers > 0) &&
    beatStatus === "operational" &&
    monStatus !== "degraded" &&
    monStatus !== "unavailable"
  ) {
    return {
      label: "Healthy",
      tone: "success",
      workersLabel,
      beatLabel,
      detail: `${workersLabel} · Beat: ${beatLabel}`,
    };
  }

  return {
    label: "Degraded",
    tone: "warning",
    workersLabel,
    beatLabel,
    detail: `${workersLabel} · Beat: ${beatLabel}`,
  };
}

export interface QueueTelemetryView {
  dbQueuedValue: string;
  dbQueuedError: boolean;
  redisQueuedValue: string;
  redisQueuedError: boolean;
}

export interface ApiHealthView {
  label: "Online" | "Degraded" | "Unavailable" | "Unknown" | "Loading";
  tone: HealthTone;
  detail: string;
}

export function deriveApiHealthSummary(
  health: AdminSystemHealth | null,
  healthError: string | null,
  loading: boolean
): ApiHealthView {
  if (loading && !health && !healthError) {
    return { label: "Loading", tone: "neutral", detail: "Loading..." };
  }
  if (healthError || !health || !health.api) {
    return { label: "Unavailable", tone: "critical", detail: "Environment: Unavailable" };
  }

  const rawStatus = (health.api.status || "").trim().toLowerCase();
  const envName = (health.api.environment || "").trim() || "Unknown";
  const ver = (health.api.version || "").trim();
  const detail = ver ? `Env: ${envName} (v${ver})` : `Env: ${envName}`;

  if (rawStatus === "online" || rawStatus === "healthy") {
    return { label: "Online", tone: "success", detail };
  }
  if (rawStatus === "degraded") {
    return { label: "Degraded", tone: "warning", detail };
  }
  if (rawStatus === "offline" || rawStatus === "unavailable") {
    return { label: "Unavailable", tone: "critical", detail };
  }
  return { label: "Unknown", tone: "neutral", detail };
}

export function deriveQueueTelemetry(
  stats: AdminDashboardStats | null,
  statsError: string | null,
  health: AdminSystemHealth | null,
  healthError: string | null,
  loading: boolean
): QueueTelemetryView {
  const redisHealth = deriveRedisHealthSummary(health, healthError, loading);

  let dbQueuedValue = "—";
  let dbQueuedError = false;
  if (statsError) {
    dbQueuedValue = "Unavailable";
    dbQueuedError = true;
  } else if (stats) {
    const q = stats.scans_by_status?.queued;
    dbQueuedValue = typeof q === "number" ? String(q) : "Unknown";
  }

  return {
    dbQueuedValue,
    dbQueuedError,
    redisQueuedValue: redisHealth.queueDepthLabel,
    redisQueuedError: redisHealth.label === "Unavailable",
  };
}

export interface AiPipelineView {
  label: string;
  tone: HealthTone;
}

export function deriveAiPipelineSummary(
  health: AdminSystemHealth | null,
  healthError: string | null,
  loading: boolean
): AiPipelineView {
  if (loading && !health && !healthError) {
    return { label: "Loading...", tone: "neutral" };
  }
  if (healthError || !health || !health.ai_providers) {
    return { label: "Unavailable", tone: "critical" };
  }

  const ai = health.ai_providers as Record<string, unknown>;
  const providerList = Array.isArray(ai.providers)
    ? (ai.providers as Array<{ name?: string; status?: string }>)
    : [];

  const configuredNames =
    providerList.length > 0
      ? providerList
          .filter((p) => p && p.status === "configured" && p.name)
          .map((p) => String(p.name))
      : (["groq1", "groq2", "gemini"] as const).filter((k) => ai[k] === "configured");

  if (configuredNames.length === 0) {
    return { label: "No providers configured", tone: "warning" };
  }
  const formatted = configuredNames.map((n) =>
    n.toLowerCase() === "groq1"
      ? "Groq1"
      : n.toLowerCase() === "groq2"
      ? "Groq2"
      : n.toLowerCase() === "gemini"
      ? "Gemini"
      : n
  );
  const fallbackOn = ai.fallback_enabled !== false && formatted.length > 1;
  return {
    label: fallbackOn ? formatted.join(" -> ") : `${formatted[0]} (single)`,
    tone: "success",
  };
}
