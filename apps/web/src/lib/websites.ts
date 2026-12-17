import type { Website } from "@/types";

export type WebsitePortfolioStatus = "secure" | "needs_attention" | "critical" | "not_scanned";

export type WebsiteFilterKey =
  | "all"
  | "secure"
  | "needs_attention"
  | "critical"
  | "monitoring_active"
  | "monitoring_paused"
  | "not_scanned";

export type WebsiteSortKey =
  | "recent"
  | "last_scanned"
  | "highest_score"
  | "lowest_score"
  | "domain";

export interface WebsitePortfolioStats {
  total: number;
  monitoringActive: number;
  needsAttention: number;
  notScanned: number;
}

export function isWebsiteMonitoringActive(
  site: Pick<Website, "monitoring_enabled" | "monitoring">
): boolean {
  if (!site.monitoring_enabled) return false;
  if (site.monitoring) {
    return site.monitoring.is_active !== false;
  }
  return true;
}

export function getWebsitePortfolioStatus(
  site: Pick<
    Website,
    "last_scan_id" | "last_scan_score" | "critical_issues_count" | "warning_issues_count"
  >
): { key: WebsitePortfolioStatus; label: "Secure" | "Needs Attention" | "Critical" | "Not Scanned" } {
  if (
    !site.last_scan_id ||
    site.last_scan_score === null ||
    site.last_scan_score === undefined
  ) {
    return { key: "not_scanned", label: "Not Scanned" };
  }
  if ((site.critical_issues_count ?? 0) > 0 || site.last_scan_score < 60) {
    return { key: "critical", label: "Critical" };
  }
  if ((site.warning_issues_count ?? 0) > 0 || site.last_scan_score < 80) {
    return { key: "needs_attention", label: "Needs Attention" };
  }
  return { key: "secure", label: "Secure" };
}

export function computeWebsitePortfolioStats(websites: Website[]): WebsitePortfolioStats {
  let monitoringActive = 0;
  let needsAttention = 0;
  let notScanned = 0;

  for (const site of websites) {
    if (isWebsiteMonitoringActive(site)) {
      monitoringActive += 1;
    }
    const status = getWebsitePortfolioStatus(site).key;
    if (status === "not_scanned") {
      notScanned += 1;
    } else if (status === "needs_attention" || status === "critical") {
      needsAttention += 1;
    }
  }

  return {
    total: websites.length,
    monitoringActive,
    needsAttention,
    notScanned,
  };
}

export function getWebsiteFilterCounts(websites: Website[]): Record<WebsiteFilterKey, number> {
  const counts: Record<WebsiteFilterKey, number> = {
    all: websites.length,
    secure: 0,
    needs_attention: 0,
    critical: 0,
    monitoring_active: 0,
    monitoring_paused: 0,
    not_scanned: 0,
  };

  for (const site of websites) {
    const status = getWebsitePortfolioStatus(site).key;
    if (status === "secure") counts.secure += 1;
    else if (status === "needs_attention") counts.needs_attention += 1;
    else if (status === "critical") counts.critical += 1;
    else if (status === "not_scanned") counts.not_scanned += 1;

    if (isWebsiteMonitoringActive(site)) counts.monitoring_active += 1;
    else counts.monitoring_paused += 1;
  }

  return counts;
}

export function matchesWebsiteFilter(site: Website, filter: WebsiteFilterKey): boolean {
  if (filter === "all") return true;
  if (filter === "monitoring_active") return isWebsiteMonitoringActive(site);
  if (filter === "monitoring_paused") return !isWebsiteMonitoringActive(site);
  return getWebsitePortfolioStatus(site).key === filter;
}

export function filterAndSortWebsites(
  websites: Website[],
  options: {
    query: string;
    filter: WebsiteFilterKey;
    sort: WebsiteSortKey;
  }
): Website[] {
  const normalizedQuery = options.query.trim().toLowerCase();

  const filtered = websites.filter((site) => {
    if (!matchesWebsiteFilter(site, options.filter)) {
      return false;
    }
    if (!normalizedQuery) return true;
    const domain = (site.domain || "").toLowerCase();
    const normDomain = (site.normalized_domain || "").toLowerCase();
    const name = (site.name || "").toLowerCase();
    return (
      domain.includes(normalizedQuery) ||
      normDomain.includes(normalizedQuery) ||
      name.includes(normalizedQuery)
    );
  });

  const indexed = filtered.map((item, idx) => ({ item, idx }));

  const safeTime = (iso?: string | null): number => {
    if (!iso) return -1;
    const ms = new Date(iso).getTime();
    return Number.isNaN(ms) ? -1 : ms;
  };

  indexed.sort((a, b) => {
    const sa = a.item;
    const sb = b.item;

    let cmp = 0;
    switch (options.sort) {
      case "last_scanned": {
        const ta = safeTime(sa.last_scan_at || sa.monitoring?.last_run_at);
        const tb = safeTime(sb.last_scan_at || sb.monitoring?.last_run_at);
        cmp = tb - ta;
        break;
      }
      case "highest_score": {
        const va =
          sa.last_scan_score !== null && sa.last_scan_score !== undefined
            ? sa.last_scan_score
            : -1;
        const vb =
          sb.last_scan_score !== null && sb.last_scan_score !== undefined
            ? sb.last_scan_score
            : -1;
        cmp = vb - va;
        break;
      }
      case "lowest_score": {
        const va =
          sa.last_scan_score !== null && sa.last_scan_score !== undefined
            ? sa.last_scan_score
            : Number.POSITIVE_INFINITY;
        const vb =
          sb.last_scan_score !== null && sb.last_scan_score !== undefined
            ? sb.last_scan_score
            : Number.POSITIVE_INFINITY;
        cmp = va - vb;
        break;
      }
      case "domain": {
        const da = (sa.normalized_domain || sa.domain || "").toLowerCase();
        const db = (sb.normalized_domain || sb.domain || "").toLowerCase();
        cmp = da.localeCompare(db);
        break;
      }
      case "recent":
      default: {
        cmp = safeTime(sb.created_at) - safeTime(sa.created_at);
        break;
      }
    }

    if (cmp !== 0) return cmp;
    return a.idx - b.idx;
  });

  return indexed.map((entry) => entry.item);
}

export function paginateWebsites<T>(
  items: T[],
  requestedPage: number,
  pageSize: number = 10
): {
  items: T[];
  page: number;
  totalPages: number;
  startIndex: number;
  endIndex: number;
} {
  const safeSize = Math.max(1, pageSize);
  const totalPages = Math.max(1, Math.ceil(items.length / safeSize));
  const page = Math.min(Math.max(1, requestedPage), totalPages);
  const start = (page - 1) * safeSize;
  const sliced = items.slice(start, start + safeSize);

  return {
    items: sliced,
    page,
    totalPages,
    startIndex: items.length === 0 ? 0 : start + 1,
    endIndex: start + sliced.length,
  };
}

export function formatWebsiteDateLabel(isoDate?: string | null): string {
  if (!isoDate) return "—";
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return "—";
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}
