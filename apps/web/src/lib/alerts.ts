import type { AlertOverviewSummary, GlobalSearchIssueItem, GlobalSearchReportItem } from "@/types";

export const ALERTS_UPDATED_EVENT = "sitesecura:alerts-updated";

export type NormalizedAlertSeverity = "critical" | "high" | "warning" | "low" | "info";

export interface AlertSeverityMeta {
  key: NormalizedAlertSeverity;
  filterValue: "critical" | "high" | "medium_warning" | "low" | "info";
  label: string;
  colorVar: string;
  bgVar: string;
  borderVar: string;
}

export interface AlertSeverityBucket {
  key: NormalizedAlertSeverity;
  filterValue: "critical" | "high" | "medium_warning" | "low" | "info";
  label: string;
  count: number;
  percentage: number;
  colorVar: string;
  bgVar: string;
  borderVar: string;
}

export function isSslExpiryAlertType(type?: string | null): boolean {
  const normalized = (type || "").trim().toLowerCase();
  return normalized === "ssl_expiring" || normalized === "ssl_expiry";
}

export function formatAlertTypeLabel(type?: string | null): string {
  const normalized = (type || "").trim().toLowerCase();
  switch (normalized) {
    case "ssl_expiring":
    case "ssl_expiry":
      return "SSL Expiring";
    case "score_drop":
      return "Score Drop";
    case "monitoring_down":
      return "Site Down";
    case "monitoring_recovered":
      return "Recovered";
    case "new_issue":
      return "New Issue";
    case "critical_finding":
      return "Critical Finding";
    default:
      if (!normalized) return "Security Alert";
      return normalized
        .split("_")
        .filter(Boolean)
        .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
        .join(" ");
  }
}

export function resolveAlertDestination(alert: {
  website_id?: string | null;
  scan_id?: string | null;
}): string {
  if (alert.website_id) {
    return `/dashboard/websites/${alert.website_id}`;
  }
  if (alert.scan_id) {
    return `/scan/${alert.scan_id}`;
  }
  return "/dashboard/alerts";
}

export function resolveSearchReportDestination(
  report: Pick<GlobalSearchReportItem, "scan_id" | "website_id" | "scan_type">
): string {
  if (report.scan_type === "deep" && report.website_id) {
    return `/dashboard/websites/${report.website_id}/deep-scan?scanId=${encodeURIComponent(report.scan_id)}`;
  }
  return `/scan/${report.scan_id}`;
}

export function resolveSearchIssueDestination(
  issue: Pick<GlobalSearchIssueItem, "website_id" | "scan_id">
): string {
  if (issue.website_id) {
    return `/dashboard/websites/${issue.website_id}`;
  }
  return `/scan/${issue.scan_id}`;
}

export function formatRelativeAlertTime(isoDate?: string | null): string {
  if (!isoDate) return "";
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return "";

  const diffSeconds = Math.max(0, Math.floor((Date.now() - parsed.getTime()) / 1000));
  if (diffSeconds < 60) return "Just now";
  const diffMinutes = Math.floor(diffSeconds / 60);
  if (diffMinutes < 60) return `${diffMinutes}m ago`;
  const diffHours = Math.floor(diffMinutes / 60);
  if (diffHours < 24) return `${diffHours}h ago`;
  const diffDays = Math.floor(diffHours / 24);
  if (diffDays < 7) return `${diffDays}d ago`;
  return parsed.toLocaleDateString();
}

export function normalizeAlertSeverity(severity?: string | null): NormalizedAlertSeverity {
  const normalized = (severity || "").trim().toLowerCase();
  if (normalized === "critical") return "critical";
  if (normalized === "high") return "high";
  if (normalized === "medium" || normalized === "warning") return "warning";
  if (normalized === "low") return "low";
  return "info";
}

export function getAlertSeverityMeta(severity?: string | null): AlertSeverityMeta {
  const key = normalizeAlertSeverity(severity);
  switch (key) {
    case "critical":
      return {
        key: "critical",
        filterValue: "critical",
        label: "Critical",
        colorVar: "var(--dashboard-critical)",
        bgVar: "var(--dashboard-critical-bg)",
        borderVar: "var(--dashboard-critical-border)",
      };
    case "high":
      return {
        key: "high",
        filterValue: "high",
        label: "High",
        colorVar: "var(--dashboard-warning)",
        bgVar: "var(--dashboard-warning-bg)",
        borderVar: "var(--dashboard-warning-border)",
      };
    case "warning":
      return {
        key: "warning",
        filterValue: "medium_warning",
        label: (severity || "").trim().toLowerCase() === "medium" ? "Medium" : "Warning",
        colorVar: "var(--dashboard-warning)",
        bgVar: "var(--dashboard-warning-bg)",
        borderVar: "var(--dashboard-warning-border)",
      };
    case "low":
      return {
        key: "low",
        filterValue: "low",
        label: "Low",
        colorVar: "var(--dashboard-info)",
        bgVar: "var(--dashboard-info-bg)",
        borderVar: "var(--dashboard-info-border)",
      };
    case "info":
    default:
      return {
        key: "info",
        filterValue: "info",
        label: "Info",
        colorVar: "var(--dashboard-text-secondary)",
        bgVar: "var(--dashboard-card-elevated)",
        borderVar: "var(--dashboard-border)",
      };
  }
}

export function buildSeverityDistribution(
  summary?: AlertOverviewSummary | null
): AlertSeverityBucket[] {
  const total = Math.max(0, summary?.total_active ?? 0);
  const toPct = (count: number): number => {
    if (total <= 0) return 0;
    return Math.round((count / total) * 100);
  };

  const critical = Math.max(0, summary?.critical_active_count ?? 0);
  const high = Math.max(0, summary?.high_active_count ?? 0);
  const mediumWarning = Math.max(0, summary?.medium_warning_active_count ?? 0);
  const low = Math.max(0, summary?.low_active_count ?? 0);
  const info = Math.max(0, summary?.info_active_count ?? 0);

  return [
    {
      key: "critical",
      filterValue: "critical",
      label: "Critical",
      count: critical,
      percentage: toPct(critical),
      colorVar: "var(--dashboard-critical)",
      bgVar: "var(--dashboard-critical-bg)",
      borderVar: "var(--dashboard-critical-border)",
    },
    {
      key: "high",
      filterValue: "high",
      label: "High",
      count: high,
      percentage: toPct(high),
      colorVar: "var(--dashboard-warning)",
      bgVar: "var(--dashboard-warning-bg)",
      borderVar: "var(--dashboard-warning-border)",
    },
    {
      key: "warning",
      filterValue: "medium_warning",
      label: "Medium / Warning",
      count: mediumWarning,
      percentage: toPct(mediumWarning),
      colorVar: "var(--dashboard-warning)",
      bgVar: "var(--dashboard-warning-bg)",
      borderVar: "var(--dashboard-warning-border)",
    },
    {
      key: "low",
      filterValue: "low",
      label: "Low",
      count: low,
      percentage: toPct(low),
      colorVar: "var(--dashboard-info)",
      bgVar: "var(--dashboard-info-bg)",
      borderVar: "var(--dashboard-info-border)",
    },
    {
      key: "info",
      filterValue: "info",
      label: "Info",
      count: info,
      percentage: toPct(info),
      colorVar: "var(--dashboard-text-secondary)",
      bgVar: "var(--dashboard-card-elevated)",
      borderVar: "var(--dashboard-border)",
    },
  ];
}

export function formatAlertTimestamp(isoDate?: string | null): string {
  if (!isoDate) return "Unknown";
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return "Unknown";
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function notifyAlertsChanged(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(ALERTS_UPDATED_EVENT));
  }
}
