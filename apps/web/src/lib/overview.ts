import type {
  DashboardAlertItem,
  DashboardHealthSummary,
  DashboardOverviewKpis,
  DashboardWebsiteSummaryItem,
} from "@/types";
import { resolveAlertDestination } from "@/lib/alerts";

export interface WebsiteStatusBadge {
  label: "Secure" | "Needs Attention" | "Critical" | "Not Scanned";
  tone: "success" | "warning" | "critical" | "neutral";
}

export function getWebsiteOverviewStatus(
  site: Pick<
    DashboardWebsiteSummaryItem,
    "last_scan_id" | "last_scan_score" | "critical_issues_count" | "warning_issues_count"
  >
): WebsiteStatusBadge {
  if (
    !site.last_scan_id ||
    site.last_scan_score === null ||
    site.last_scan_score === undefined
  ) {
    return { label: "Not Scanned", tone: "neutral" };
  }

  if (site.critical_issues_count > 0 || site.last_scan_score < 60) {
    return { label: "Critical", tone: "critical" };
  }

  if (site.warning_issues_count > 0 || site.last_scan_score < 80) {
    return { label: "Needs Attention", tone: "warning" };
  }

  return { label: "Secure", tone: "success" };
}

export function getCriticalCardDestination(kpis: DashboardOverviewKpis): string {
  if (kpis.critical_destination_website_id) {
    return `/dashboard/websites/${kpis.critical_destination_website_id}`;
  }
  return "/dashboard/reports";
}

export function getSslCardDestination(
  kpis: DashboardOverviewKpis,
  recentAlerts: DashboardAlertItem[]
): string {
  const sslAlerts = recentAlerts.filter((a) => {
    const t = (a.type || "").toLowerCase();
    return t === "ssl_expiring" || t === "ssl_expiry";
  });
  if (kpis.ssl_expiring_alerts_count === 1 && sslAlerts.length === 1) {
    return resolveAlertDestination(sslAlerts[0]);
  }
  return "/dashboard/alerts";
}

export function formatRelativeScanTime(isoDate?: string | null): string {
  if (!isoDate) return "Not scanned yet";
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return "Unknown";

  const diffSec = Math.max(0, Math.floor((Date.now() - parsed.getTime()) / 1000));
  if (diffSec < 60) return "Scanned just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `Scanned ${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `Scanned ${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  if (diffDay < 14) return `Scanned ${diffDay}d ago`;
  return `Scanned ${parsed.toLocaleDateString()}`;
}

export interface HealthDonutSegment {
  key: "secure" | "warnings" | "critical";
  label: string;
  count: number;
  percent: number;
  dashArray: string;
  dashOffset: number;
  colorToken: string;
}

export function buildHealthDonutSegments(
  health: DashboardHealthSummary,
  circumference: number
): HealthDonutSegment[] {
  const total = health.total_evaluated;
  if (total <= 0) return [];

  const raw: Array<{
    key: "secure" | "warnings" | "critical";
    label: string;
    count: number;
    colorToken: string;
  }> = [
    { key: "secure", label: "Secure", count: health.secure, colorToken: "var(--dashboard-success)" },
    { key: "warnings", label: "Warnings", count: health.warnings, colorToken: "var(--dashboard-warning)" },
    { key: "critical", label: "Critical", count: health.critical, colorToken: "var(--dashboard-critical)" },
  ];

  let offset = 0;
  return raw
    .filter((seg) => seg.count > 0)
    .map((seg) => {
      const length = (seg.count / total) * circumference;
      const percent = Math.round((seg.count / total) * 100);
      const item: HealthDonutSegment = {
        ...seg,
        percent,
        dashArray: `${length.toFixed(2)} ${Math.max(0, circumference - length).toFixed(2)}`,
        dashOffset: -offset,
      };
      offset += length;
      return item;
    });
}
