"use client";

import React from "react";
import { AlertOctagon, AlertTriangle, Info, ShieldAlert, ShieldCheck, X } from "lucide-react";
import type { AlertOverviewSummary } from "@/types";
import { buildSeverityDistribution, type NormalizedAlertSeverity } from "@/lib/alerts";

export interface AlertSeverityDistributionProps {
  summary?: AlertOverviewSummary | null;
  selectedSeverity: string;
  onSelectSeverity: (severityFilter: string) => void;
  loading?: boolean;
}

export function renderSeverityIcon(severityKey: NormalizedAlertSeverity, className = "w-3.5 h-3.5") {
  switch (severityKey) {
    case "critical":
      return <AlertOctagon className={className} aria-hidden="true" />;
    case "high":
      return <ShieldAlert className={className} aria-hidden="true" />;
    case "warning":
      return <AlertTriangle className={className} aria-hidden="true" />;
    case "low":
      return <ShieldCheck className={className} aria-hidden="true" />;
    case "info":
    default:
      return <Info className={className} aria-hidden="true" />;
  }
}

export function AlertSeverityDistribution({
  summary,
  selectedSeverity,
  onSelectSeverity,
  loading = false,
}: AlertSeverityDistributionProps) {
  const buckets = React.useMemo(() => buildSeverityDistribution(summary), [summary]);
  const totalActive = summary?.total_active ?? 0;
  const dismissedCount = summary?.dismissed_count ?? 0;

  return (
    <section
      aria-labelledby="severity-distribution-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 shadow-[var(--dashboard-shadow-sm)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div>
          <h2
            id="severity-distribution-title"
            className="text-sm font-semibold text-[var(--dashboard-text-primary)]"
          >
            Active Severity Distribution
          </h2>
          <p className="text-xs text-[var(--dashboard-text-secondary)] mt-0.5">
            Click a severity level to filter your active alerts queue ({totalActive} active, {dismissedCount} dismissed).
          </p>
        </div>

        {selectedSeverity && (
          <button
            type="button"
            onClick={() => onSelectSeverity("")}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors cursor-pointer"
          >
            <X className="w-3 h-3" aria-hidden="true" />
            <span>Clear severity filter</span>
          </button>
        )}
      </div>

      {loading && !summary ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {Array.from({ length: 5 }).map((_, idx) => (
            <div
              key={idx}
              className="h-20 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] animate-pulse"
            />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {buckets.map((bucket) => {
            const isSelected = selectedSeverity === bucket.filterValue;
            return (
              <button
                key={bucket.key}
                type="button"
                onClick={() =>
                  onSelectSeverity(isSelected ? "" : bucket.filterValue)
                }
                aria-pressed={isSelected}
                data-testid={`severity-bucket-${bucket.key}`}
                className={`text-left rounded-xl border p-3.5 transition-all cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] ${
                  isSelected
                    ? "bg-[var(--dashboard-card-hover)] border-[var(--dashboard-cyan)] shadow-[var(--dashboard-shadow-sm)]"
                    : "bg-[var(--dashboard-card-elevated)] border-[var(--dashboard-border)] hover:border-[var(--dashboard-border-strong)]"
                }`}
              >
                <div className="flex items-center justify-between gap-2 mb-2">
                  <span
                    className="inline-flex items-center gap-1.5 text-xs font-semibold"
                    style={{ color: bucket.colorVar }}
                  >
                    {renderSeverityIcon(bucket.key)}
                    <span>{bucket.label}</span>
                  </span>
                  <span className="text-xs font-medium text-[var(--dashboard-text-muted)] tabular-nums">
                    {bucket.percentage}%
                  </span>
                </div>

                <div className="text-lg font-bold text-[var(--dashboard-text-primary)] tabular-nums">
                  {bucket.count}
                </div>

                <div
                  className="mt-2 h-1.5 w-full rounded-full overflow-hidden"
                  style={{ backgroundColor: "var(--dashboard-ring-track)" }}
                  aria-hidden="true"
                >
                  <div
                    className="h-full rounded-full transition-all duration-300"
                    style={{
                      width: `${bucket.count > 0 ? Math.max(6, bucket.percentage) : 0}%`,
                      backgroundColor: bucket.colorVar,
                    }}
                  />
                </div>
              </button>
            );
          })}
        </div>
      )}
    </section>
  );
}
