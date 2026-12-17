export interface ReportStatusMeta {
  key: "available" | "missing_artifact";
  label: string;
  colorVar: string;
  bgVar: string;
  borderVar: string;
}

export interface ReportScoreMeta {
  hasScore: boolean;
  displayText: string;
  colorVar: string;
  bgVar: string;
  borderVar: string;
}

export function formatReportTimestamp(isoDate?: string | null): string {
  if (!isoDate) return "Not recorded";
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) return "Not recorded";
  return parsed.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatFileSizeBytes(bytes?: number | null): string {
  if (bytes === null || bytes === undefined || !Number.isFinite(bytes) || bytes <= 0) {
    return "Not available";
  }
  if (bytes < 1024) return `${Math.round(bytes)} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(2)} MB`;
}

export function getReportStatusMeta(
  status?: string | null,
  pdfAvailable?: boolean
): ReportStatusMeta {
  const isAvailable = Boolean(pdfAvailable) || status === "available";
  if (isAvailable) {
    return {
      key: "available",
      label: "PDF Ready",
      colorVar: "var(--dashboard-success)",
      bgVar: "var(--dashboard-success-bg)",
      borderVar: "var(--dashboard-success-border)",
    };
  }
  return {
    key: "missing_artifact",
    label: "PDF Pending / Recompile",
    colorVar: "var(--dashboard-warning)",
    bgVar: "var(--dashboard-warning-bg)",
    borderVar: "var(--dashboard-warning-border)",
  };
}

export function getReportScoreMeta(score?: number | null): ReportScoreMeta {
  if (score === null || score === undefined || !Number.isFinite(score)) {
    return {
      hasScore: false,
      displayText: "Not available",
      colorVar: "var(--dashboard-text-muted)",
      bgVar: "var(--dashboard-card-elevated)",
      borderVar: "var(--dashboard-border)",
    };
  }
  if (score >= 80) {
    return {
      hasScore: true,
      displayText: `${score}/100`,
      colorVar: "var(--dashboard-success)",
      bgVar: "var(--dashboard-success-bg)",
      borderVar: "var(--dashboard-success-border)",
    };
  }
  if (score >= 60) {
    return {
      hasScore: true,
      displayText: `${score}/100`,
      colorVar: "var(--dashboard-warning)",
      bgVar: "var(--dashboard-warning-bg)",
      borderVar: "var(--dashboard-warning-border)",
    };
  }
  return {
    hasScore: true,
    displayText: `${score}/100`,
    colorVar: "var(--dashboard-critical)",
    bgVar: "var(--dashboard-critical-bg)",
    borderVar: "var(--dashboard-critical-border)",
  };
}
