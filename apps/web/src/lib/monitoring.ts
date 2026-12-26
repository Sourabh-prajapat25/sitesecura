import type { MonitoringOverviewResponse, Website } from "@/types";

export type MonitoringStateKey = "active" | "paused" | "failing" | "not_enrolled";
export type MonitoringExecutionStateKey =
  | "idle"
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "retry_pending";

export const MONITORING_OVERDUE_GRACE_MS = 120_000;
export const MONITORING_ACTIVE_POLL_INTERVAL_MS = 10_000;
export const MONITORING_IDLE_POLL_INTERVAL_MS = 25_000;

export type MonitoringFilterKey =
  | "all"
  | "active"
  | "paused"
  | "failing"
  | "not_enrolled"
  | "needs_attention";

export type MonitoringSortKey = "name" | "last_scan" | "next_run" | "score";

export function getWebsiteMonitoringState(
  site: Pick<Website, "monitoring_enabled" | "monitoring">
): MonitoringStateKey {
  const mon = site.monitoring;
  if (!mon) {
    return "not_enrolled";
  }

  const isEnabled = Boolean(site.monitoring_enabled && mon.is_active !== false && mon.status !== "paused");
  if (!isEnabled) {
    return "paused";
  }

  if (
    mon.status === "failing" ||
    mon.status === "error" ||
    mon.execution_state === "failed" ||
    mon.execution_state === "retry_pending"
  ) {
    return "failing";
  }

  return "active";
}

export function isMonitoringWebsiteNeedsAttention(site: Website): boolean {
  const state = getWebsiteMonitoringState(site);
  if (state === "failing") return true;
  if (site.active_incident?.status === "open") return true;
  if ((site.critical_issues_count ?? 0) > 0 || (site.warning_issues_count ?? 0) > 0) return true;
  if (site.last_scan_score !== null && site.last_scan_score !== undefined && site.last_scan_score < 80) {
    return true;
  }
  return false;
}

export function getMonitoringFilterCounts(
  websites: Website[]
): Record<MonitoringFilterKey, number> {
  const counts: Record<MonitoringFilterKey, number> = {
    all: websites.length,
    active: 0,
    paused: 0,
    failing: 0,
    not_enrolled: 0,
    needs_attention: 0,
  };

  for (const site of websites) {
    const state = getWebsiteMonitoringState(site);
    counts[state] += 1;
    if (isMonitoringWebsiteNeedsAttention(site)) {
      counts.needs_attention += 1;
    }
  }

  return counts;
}

export function matchesMonitoringFilter(
  site: Website,
  filter: MonitoringFilterKey
): boolean {
  if (filter === "all") return true;
  if (filter === "needs_attention") return isMonitoringWebsiteNeedsAttention(site);
  return getWebsiteMonitoringState(site) === filter;
}

export function filterAndSortMonitoredWebsites(
  websites: Website[],
  options: {
    query: string;
    filter: MonitoringFilterKey;
    sort: MonitoringSortKey;
  }
): Website[] {
  const q = options.query.trim().toLowerCase();

  const filtered = websites.filter((site) => {
    if (!matchesMonitoringFilter(site, options.filter)) {
      return false;
    }
    if (!q) return true;
    const name = (site.name || "").toLowerCase();
    const domain = (site.domain || "").toLowerCase();
    const normalized = (site.normalized_domain || "").toLowerCase();
    return name.includes(q) || domain.includes(q) || normalized.includes(q);
  });

  const indexed = filtered.map((item, idx) => ({ item, idx }));

  const safeMs = (iso?: string | null): number | null => {
    if (!iso) return null;
    const ms = new Date(iso).getTime();
    return Number.isNaN(ms) ? null : ms;
  };

  indexed.sort((a, b) => {
    const sa = a.item;
    const sb = b.item;
    let cmp = 0;

    switch (options.sort) {
      case "last_scan": {
        const ta = safeMs(sa.last_scan_at || sa.monitoring?.last_run_at);
        const tb = safeMs(sb.last_scan_at || sb.monitoring?.last_run_at);
        if (ta === null && tb === null) cmp = 0;
        else if (ta === null) cmp = 1;
        else if (tb === null) cmp = -1;
        else cmp = tb - ta;
        break;
      }
      case "next_run": {
        const stateA = getWebsiteMonitoringState(sa);
        const stateB = getWebsiteMonitoringState(sb);
        const na =
          stateA === "active" || stateA === "failing"
            ? safeMs(sa.monitoring?.next_run_at)
            : null;
        const nb =
          stateB === "active" || stateB === "failing"
            ? safeMs(sb.monitoring?.next_run_at)
            : null;
        if (na === null && nb === null) cmp = 0;
        else if (na === null) cmp = 1;
        else if (nb === null) cmp = -1;
        else cmp = na - nb;
        break;
      }
      case "score": {
        const va =
          sa.last_scan_score !== null && sa.last_scan_score !== undefined
            ? sa.last_scan_score
            : null;
        const vb =
          sb.last_scan_score !== null && sb.last_scan_score !== undefined
            ? sb.last_scan_score
            : null;
        if (va === null && vb === null) cmp = 0;
        else if (va === null) cmp = 1;
        else if (vb === null) cmp = -1;
        else cmp = vb - va;
        break;
      }
      case "name":
      default: {
        const da = (sa.name || sa.normalized_domain || sa.domain || "").toLowerCase();
        const db = (sb.name || sb.normalized_domain || sb.domain || "").toLowerCase();
        cmp = da.localeCompare(db);
        break;
      }
    }

    if (cmp !== 0) return cmp;
    return a.idx - b.idx;
  });

  return indexed.map((entry) => entry.item);
}

export function formatScheduledTimestamp(
  site: Pick<Website, "monitoring_enabled" | "monitoring">,
  nowMs: number = Date.now()
): string {
  const state = getWebsiteMonitoringState(site);
  if ((state !== "active" && state !== "failing") || !site.monitoring?.next_run_at) {
    return "Not scheduled";
  }
  const parsed = new Date(site.monitoring.next_run_at);
  if (Number.isNaN(parsed.getTime())) return "Not scheduled";
  const execState = getWebsiteExecutionState(site);
  if ((execState === "idle" || execState === "completed") && parsed.getTime() <= nowMs) {
    if (isMonitoringSiteOverdue(site, nowMs)) {
      return `Overdue (${parsed.toLocaleString("en-US", {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })})`;
    }
    return "Due now";
  }
  return parsed.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatMonitoringLastScan(
  site: Pick<Website, "last_scan_at" | "monitoring">
): string {
  const iso = site.monitoring?.last_success_at || site.last_scan_at || site.monitoring?.last_run_at;
  if (!iso) return "Never scanned";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return "Never scanned";
  return parsed.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatMonitoringTimestamp(
  iso?: string | null,
  fallback: string = "Not available"
): string {
  if (!iso) return fallback;
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return fallback;
  return parsed.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function getWebsiteExecutionState(
  site: Pick<Website, "monitoring">
): MonitoringExecutionStateKey {
  const raw = site.monitoring?.execution_state;
  if (
    raw === "idle" ||
    raw === "queued" ||
    raw === "running" ||
    raw === "completed" ||
    raw === "failed" ||
    raw === "retry_pending"
  ) {
    return raw;
  }
  return "idle";
}

export function isMonitoringSiteOverdue(
  site: Pick<Website, "monitoring_enabled" | "monitoring">,
  nowMs: number = Date.now()
): boolean {
  const state = getWebsiteMonitoringState(site);
  if (state !== "active" && state !== "failing") return false;
  const execState = getWebsiteExecutionState(site);
  if (execState === "queued" || execState === "running") return false;
  if (site.monitoring?.is_overdue === true) return true;
  const nextIso = site.monitoring?.next_run_at;
  if (!nextIso) return false;
  const nextMs = new Date(nextIso).getTime();
  if (Number.isNaN(nextMs)) return false;
  return nextMs <= nowMs - MONITORING_OVERDUE_GRACE_MS;
}

export function isMonitoringSiteDueSoon(
  site: Pick<Website, "monitoring_enabled" | "monitoring">,
  nowMs: number = Date.now()
): boolean {
  const state = getWebsiteMonitoringState(site);
  if (state !== "active" && state !== "failing") return false;
  const execState = getWebsiteExecutionState(site);
  if (execState === "queued" || execState === "running") return false;
  const nextIso = site.monitoring?.next_run_at;
  if (!nextIso) return false;
  const nextMs = new Date(nextIso).getTime();
  if (Number.isNaN(nextMs)) return false;
  return nextMs <= nowMs && nextMs > nowMs - MONITORING_OVERDUE_GRACE_MS;
}

export function getExecutionStateLabel(
  site: Pick<Website, "monitoring_enabled" | "monitoring">,
  nowMs: number = Date.now()
): { label: string; tone: "neutral" | "info" | "success" | "warning" | "critical" } {
  const state = getWebsiteMonitoringState(site);
  if (state === "not_enrolled") return { label: "Not enrolled", tone: "neutral" };
  if (state === "paused") return { label: "Paused", tone: "neutral" };

  const execState = getWebsiteExecutionState(site);
  if (execState === "running") return { label: "Running", tone: "info" };
  if (execState === "queued") return { label: "Queued", tone: "info" };
  if (execState === "retry_pending") {
    const retryCount = site.monitoring?.retry_count ?? 0;
    return {
      label: retryCount > 0 ? `Retry pending (#${retryCount})` : "Retry pending",
      tone: "warning",
    };
  }
  if (execState === "failed") return { label: "Last run failed", tone: "critical" };
  if (isMonitoringSiteOverdue(site, nowMs)) return { label: "Overdue", tone: "warning" };
  if (isMonitoringSiteDueSoon(site, nowMs)) return { label: "Due now", tone: "info" };
  if (execState === "completed") return { label: "Completed", tone: "success" };
  return { label: "Idle", tone: "neutral" };
}

export function getMonitoringPollIntervalMs(
  overview: MonitoringOverviewResponse | null,
  isVisible: boolean = true,
  nowMs: number = Date.now()
): number | null {
  if (!isVisible || !overview || !overview.monitoring_allowed) return null;
  const sites = overview.websites ?? [];
  const hasActiveConfig =
    (overview.summary?.monitoring_active ?? 0) > 0 ||
    sites.some((s) => {
      const st = getWebsiteMonitoringState(s);
      return st === "active" || st === "failing";
    });
  if (!hasActiveConfig) return null;

  const hasFastActivity = sites.some((s) => {
    const exec = getWebsiteExecutionState(s);
    return (
      exec === "queued" ||
      exec === "running" ||
      isMonitoringSiteDueSoon(s, nowMs) ||
      isMonitoringSiteOverdue(s, nowMs)
    );
  });

  return hasFastActivity ? MONITORING_ACTIVE_POLL_INTERVAL_MS : MONITORING_IDLE_POLL_INTERVAL_MS;
}

export function formatMonitoringScoreText(
  site: Pick<Website, "last_scan_score" | "last_scan_risk">
): string {
  if (site.last_scan_score === null || site.last_scan_score === undefined) {
    return "Not available";
  }
  return `${site.last_scan_score}/100`;
}
