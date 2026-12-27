"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  PauseCircle,
  Play,
  Plus,
  Search,
} from "lucide-react";
import {
  formatMonitoringLastScan,
  formatMonitoringScoreText,
  formatMonitoringTimestamp,
  formatScheduledTimestamp,
  getExecutionStateLabel,
  getWebsiteExecutionState,
  getWebsiteMonitoringState,
  isMonitoringSiteOverdue,
  type MonitoringStateKey,
} from "@/lib/monitoring";
import { DashboardLoadError, DashboardLoadErrorBanner } from "@/components/dashboard/DashboardLoadErrorBanner";
import { MonitoringActionMenu } from "./MonitoringActionMenu";
import type { Website } from "@/types";

export interface MonitoringPortfolioProps {
  totalWebsitesCount: number;
  paginatedItems: Website[];
  filteredTotal: number;
  page: number;
  totalPages: number;
  startIndex: number;
  endIndex: number;
  loading: boolean;
  error: DashboardLoadError | null;
  hasActiveFilters: boolean;
  hasAnyMonitoringConfig: boolean;
  monitoringAllowed: boolean;
  canMutate: boolean;
  busyWebsiteId: string | null;
  onRetry: () => void;
  onPageChange: (page: number) => void;
  onClearFilters: () => void;
  onEnable: (site: Website) => void;
  onPause: (site: Website) => void;
  onResume: (site: Website) => void;
  onConfigureFrequency: (site: Website) => void;
  onOpenConfigureHeader: () => void;
}

const STATE_BADGE_MAP: Record<
  MonitoringStateKey,
  { label: string; badgeClass: string; Icon: React.ComponentType<{ className?: string }> }
> = {
  active: {
    label: "Active",
    badgeClass:
      "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
    Icon: CheckCircle2,
  },
  failing: {
    label: "Failing",
    badgeClass:
      "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
    Icon: AlertTriangle,
  },
  paused: {
    label: "Paused",
    badgeClass:
      "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
    Icon: PauseCircle,
  },
  not_enrolled: {
    label: "Not Enrolled",
    badgeClass:
      "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)] border-[var(--dashboard-border)]",
    Icon: Clock,
  },
};

const EXEC_TONE_CLASS_MAP: Record<
  "neutral" | "info" | "success" | "warning" | "critical",
  string
> = {
  neutral:
    "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)] border-[var(--dashboard-border)]",
  info:
    "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]",
  success:
    "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
  warning:
    "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
  critical:
    "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
};

export function MonitoringPortfolio({
  totalWebsitesCount,
  paginatedItems,
  filteredTotal,
  page,
  totalPages,
  startIndex,
  endIndex,
  loading,
  error,
  hasActiveFilters,
  hasAnyMonitoringConfig,
  monitoringAllowed,
  canMutate,
  busyWebsiteId,
  onRetry,
  onPageChange,
  onClearFilters,
  onEnable,
  onPause,
  onResume,
  onConfigureFrequency,
  onOpenConfigureHeader,
}: MonitoringPortfolioProps) {
  if (loading) {
    return (
      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-6 space-y-3 shadow-[var(--dashboard-shadow-sm)]">
        {[0, 1, 2, 3].map((idx) => (
          <div
            key={idx}
            className="h-16 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse"
          />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-6 shadow-[var(--dashboard-shadow-sm)]">
        <DashboardLoadErrorBanner
          title="Could not load monitored websites"
          error={error}
          onRetry={onRetry}
        />
      </div>
    );
  }

  if (totalWebsitesCount === 0) {
    return (
      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] px-6 py-14 text-center shadow-[var(--dashboard-shadow-sm)] space-y-3">
        <div className="w-12 h-12 mx-auto rounded-2xl bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border border-[var(--dashboard-info-border)] flex items-center justify-center">
          <Activity className="w-6 h-6" aria-hidden="true" />
        </div>
        <div className="space-y-1">
          <h2 className="text-base font-bold text-[var(--dashboard-text-primary)]">
            No websites registered yet
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)] max-w-sm mx-auto">
            Register your first website to begin scheduling automated continuous security scans.
          </p>
        </div>
        <div className="pt-1">
          <Link
            href="/dashboard/websites"
            className="inline-flex items-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold transition-colors"
          >
            <Plus className="w-4 h-4" aria-hidden="true" />
            <span>Add Website</span>
          </Link>
        </div>
      </div>
    );
  }

  if (paginatedItems.length === 0) {
    return (
      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] px-6 py-14 text-center shadow-[var(--dashboard-shadow-sm)] space-y-3">
        <div className="w-11 h-11 mx-auto rounded-2xl bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)] border border-[var(--dashboard-border)] flex items-center justify-center">
          <Search className="w-5 h-5" aria-hidden="true" />
        </div>
        <div className="space-y-1">
          <h2 className="text-base font-bold text-[var(--dashboard-text-primary)]">
            No matching monitoring targets
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)] max-w-sm mx-auto">
            Try a different domain query or clear your monitoring filters.
          </p>
        </div>
        {hasActiveFilters && (
          <div className="pt-1">
            <button
              type="button"
              onClick={onClearFilters}
              className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
            >
              Clear Filters
            </button>
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {!hasAnyMonitoringConfig && monitoringAllowed && (
        <div className="rounded-2xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-0.5">
            <p className="text-xs font-bold text-[var(--dashboard-text-primary)]">
              No websites enrolled in continuous monitoring yet
            </p>
            <p className="text-xs text-[var(--dashboard-text-secondary)]">
              Enable automated schedules on any registered website below to monitor TLS renewals and security drift.
            </p>
          </div>
          {canMutate && (
            <button
              type="button"
              onClick={onOpenConfigureHeader}
              className="inline-flex items-center justify-center gap-1.5 h-9 px-3.5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold shrink-0 cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Enable Monitoring</span>
            </button>
          )}
        </div>
      )}

      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] overflow-visible">
        {/* Desktop Table (lg+) */}
        <div className="hidden lg:block">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--dashboard-card-elevated)] border-b border-[var(--dashboard-border)] text-[var(--dashboard-text-muted)] font-semibold uppercase tracking-[0.06em] text-[11px]">
              <tr>
                <th className="py-3.5 px-5">Website / Domain</th>
                <th className="py-3.5 px-4">Monitoring Status</th>
                <th className="py-3.5 px-4">Scan Frequency</th>
                <th className="py-3.5 px-4">Last Scan</th>
                <th className="py-3.5 px-4">Next Scheduled</th>
                <th className="py-3.5 px-4">Last Score</th>
                <th className="py-3.5 px-5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--dashboard-border-subtle)]">
              {paginatedItems.map((site) => {
                const state = getWebsiteMonitoringState(site);
                const meta = STATE_BADGE_MAP[state];
                const StateIcon = meta.Icon;
                const freq = site.monitoring?.frequency || site.monitoring_frequency;
                const execState = getWebsiteExecutionState(site);
                const execMeta = getExecutionStateLabel(site);
                const overdue = isMonitoringSiteOverdue(site);
                const isBusy = busyWebsiteId === site.id;

                return (
                  <tr
                    key={site.id}
                    className="hover:bg-[var(--dashboard-card-hover)] transition-colors"
                  >
                    <td className="py-4 px-5 max-w-[260px]">
                      <div className="min-w-0 space-y-0.5">
                        <Link
                          href={`/dashboard/websites/${site.id}`}
                          className="text-sm font-semibold text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] truncate block"
                        >
                          {site.name || site.normalized_domain}
                        </Link>
                        <p className="text-[11px] font-mono text-[var(--dashboard-text-muted)] truncate">
                          {site.normalized_domain}
                        </p>
                        {site.monitoring?.last_error && (state === "failing" || state === "paused") && (
                          <p
                            title={site.monitoring.last_error}
                            className={`text-[11px] line-clamp-1 ${
                              state === "failing"
                                ? "text-[var(--dashboard-critical)]"
                                : "text-[var(--dashboard-warning)]"
                            }`}
                          >
                            {site.monitoring.last_error}
                          </p>
                        )}
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      <div className="flex flex-col items-start gap-1.5">
                        <span
                          className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${meta.badgeClass}`}
                        >
                          <StateIcon className="w-3 h-3" aria-hidden="true" />
                          <span>{meta.label}</span>
                        </span>
                        {state !== "not_enrolled" && state !== "paused" && (
                          <span
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10px] font-semibold ${EXEC_TONE_CLASS_MAP[execMeta.tone]}`}
                          >
                            {(execState === "queued" || execState === "running") && (
                              <span
                                className="w-1.5 h-1.5 rounded-full bg-current animate-pulse"
                                aria-hidden="true"
                              />
                            )}
                            <span>{execMeta.label}</span>
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="py-4 px-4 capitalize text-[var(--dashboard-text-secondary)] font-medium">
                      {state === "not_enrolled" || !freq ? "—" : freq}
                    </td>

                    <td className="py-4 px-4 text-[var(--dashboard-text-secondary)]">
                      <div className="space-y-0.5">
                        <div>{formatMonitoringLastScan(site)}</div>
                        {site.monitoring?.last_failure_at &&
                          (!site.monitoring?.last_success_at ||
                            new Date(site.monitoring.last_failure_at).getTime() >=
                              new Date(site.monitoring.last_success_at).getTime()) && (
                            <div className="text-[10px] text-[var(--dashboard-critical)]">
                              Failed attempt:{" "}
                              {formatMonitoringTimestamp(site.monitoring.last_failure_at, "Unknown")}
                            </div>
                          )}
                      </div>
                    </td>

                    <td className="py-4 px-4 text-[var(--dashboard-text-secondary)]">
                      <div className="space-y-0.5">
                        <div className={overdue ? "text-[var(--dashboard-warning)] font-semibold" : ""}>
                          {formatScheduledTimestamp(site)}
                        </div>
                        {(execState === "queued" || execState === "running") &&
                          site.monitoring?.last_dispatched_at && (
                            <div className="text-[10px] text-[var(--dashboard-text-muted)]">
                              Dispatched{" "}
                              {formatMonitoringTimestamp(site.monitoring.last_dispatched_at, "")}
                            </div>
                          )}
                      </div>
                    </td>

                    <td className="py-4 px-4 tabular-nums">
                      {site.last_scan_score !== null && site.last_scan_score !== undefined ? (
                        <span className="font-semibold text-[var(--dashboard-text-primary)]">
                          {formatMonitoringScoreText(site)}{" "}
                          {site.last_scan_risk ? (
                            <span className="font-normal text-[var(--dashboard-text-muted)] capitalize">
                              ({site.last_scan_risk})
                            </span>
                          ) : null}
                        </span>
                      ) : (
                        <span className="text-[var(--dashboard-text-muted)]">Not available</span>
                      )}
                    </td>

                    <td className="py-4 px-5 text-right">
                      <div className="inline-flex items-center justify-end gap-2">
                        {monitoringAllowed && canMutate && (
                          <>
                            {state === "not_enrolled" && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => onEnable(site)}
                                className="inline-flex items-center justify-center h-9 px-3 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
                              >
                                Enable
                              </button>
                            )}
                            {state === "paused" && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => onResume(site)}
                                className="inline-flex items-center justify-center h-9 px-3 rounded-xl bg-[var(--dashboard-success)] hover:opacity-90 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
                              >
                                Resume
                              </button>
                            )}
                            {(state === "active" || state === "failing") && (
                              <button
                                type="button"
                                disabled={isBusy}
                                onClick={() => onPause(site)}
                                className="inline-flex items-center justify-center h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
                              >
                                Pause
                              </button>
                            )}
                          </>
                        )}

                        <MonitoringActionMenu
                          site={site}
                          monitoringAllowed={monitoringAllowed}
                          canMutate={canMutate}
                          busy={isBusy}
                          onEnable={onEnable}
                          onPause={onPause}
                          onResume={onResume}
                          onConfigureFrequency={onConfigureFrequency}
                        />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Mobile / Tablet Compact Cards (<lg) */}
        <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
          {paginatedItems.map((site) => {
            const state = getWebsiteMonitoringState(site);
            const meta = STATE_BADGE_MAP[state];
            const StateIcon = meta.Icon;
            const freq = site.monitoring?.frequency || site.monitoring_frequency;
            const execState = getWebsiteExecutionState(site);
            const execMeta = getExecutionStateLabel(site);
            const overdue = isMonitoringSiteOverdue(site);
            const isBusy = busyWebsiteId === site.id;

            return (
              <div key={site.id} className="p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <Link
                      href={`/dashboard/websites/${site.id}`}
                      className="text-sm font-semibold text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] truncate block"
                    >
                      {site.name || site.normalized_domain}
                    </Link>
                    <p className="text-xs font-mono text-[var(--dashboard-text-muted)] truncate">
                      {site.normalized_domain}
                    </p>
                  </div>

                  <MonitoringActionMenu
                    site={site}
                    monitoringAllowed={monitoringAllowed}
                    canMutate={canMutate}
                    busy={isBusy}
                    onEnable={onEnable}
                    onPause={onPause}
                    onResume={onResume}
                    onConfigureFrequency={onConfigureFrequency}
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${meta.badgeClass}`}
                  >
                    <StateIcon className="w-3 h-3" aria-hidden="true" />
                    <span>{meta.label}</span>
                  </span>

                  {state !== "not_enrolled" && state !== "paused" && (
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-[10px] font-semibold ${EXEC_TONE_CLASS_MAP[execMeta.tone]}`}
                    >
                      {(execState === "queued" || execState === "running") && (
                        <span
                          className="w-1.5 h-1.5 rounded-full bg-current animate-pulse"
                          aria-hidden="true"
                        />
                      )}
                      <span>{execMeta.label}</span>
                    </span>
                  )}

                  {state !== "not_enrolled" && freq && (
                    <span className="px-2 py-0.5 rounded-md bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] text-[11px] font-medium capitalize">
                      {freq}
                    </span>
                  )}

                  <span className="text-[11px] font-semibold text-[var(--dashboard-text-primary)] tabular-nums">
                    Score: {formatMonitoringScoreText(site)}
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-2 text-[11px] text-[var(--dashboard-text-muted)]">
                  <div>
                    <span className="block text-[10px] uppercase tracking-wider">Last Scan</span>
                    <span className="text-[var(--dashboard-text-secondary)] font-medium">
                      {formatMonitoringLastScan(site)}
                    </span>
                  </div>
                  <div>
                    <span className="block text-[10px] uppercase tracking-wider">Next Scheduled</span>
                    <span
                      className={`font-medium ${
                        overdue
                          ? "text-[var(--dashboard-warning)]"
                          : "text-[var(--dashboard-text-secondary)]"
                      }`}
                    >
                      {formatScheduledTimestamp(site)}
                    </span>
                  </div>
                </div>

                {site.monitoring?.last_error && (state === "failing" || state === "paused") && (
                  <p
                    className={`text-xs rounded-lg px-2.5 py-1.5 border ${
                      state === "failing"
                        ? "text-[var(--dashboard-critical)] bg-[var(--dashboard-critical-bg)] border-[var(--dashboard-critical-border)]"
                        : "text-[var(--dashboard-warning)] bg-[var(--dashboard-warning-bg)] border-[var(--dashboard-warning-border)]"
                    }`}
                  >
                    {site.monitoring.last_error}
                  </p>
                )}

                {monitoringAllowed && canMutate && (
                  <div className="flex items-center gap-2 pt-0.5">
                    {state === "not_enrolled" && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => onEnable(site)}
                        className="flex-1 h-9 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
                      >
                        Enable Monitoring
                      </button>
                    )}
                    {state === "paused" && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => onResume(site)}
                        className="flex-1 h-9 rounded-xl bg-[var(--dashboard-success)] hover:opacity-90 text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
                      >
                        Resume Monitoring
                      </button>
                    )}
                    {(state === "active" || state === "failing") && (
                      <>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onConfigureFrequency(site)}
                          className="flex-1 h-9 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                        >
                          Frequency
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => onPause(site)}
                          className="flex-1 h-9 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-xs font-semibold text-[var(--dashboard-warning)] cursor-pointer"
                        >
                          Pause
                        </button>
                      </>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Pagination Footer */}
        <div className="px-5 py-3.5 border-t border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <span className="text-[var(--dashboard-text-muted)] tabular-nums">
            Showing {startIndex}–{endIndex} of {filteredTotal}{" "}
            {filteredTotal === 1 ? "target" : "targets"}
          </span>

          {totalPages > 1 && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onPageChange(page - 1)}
                disabled={page <= 1}
                aria-label="Previous page"
                className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-card-hover)] text-[var(--dashboard-text-primary)] font-semibold disabled:opacity-40 cursor-pointer"
              >
                <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Prev</span>
              </button>
              <span className="font-semibold text-[var(--dashboard-text-secondary)] tabular-nums px-1">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                onClick={() => onPageChange(page + 1)}
                disabled={page >= totalPages}
                aria-label="Next page"
                className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-card-hover)] text-[var(--dashboard-text-primary)] font-semibold disabled:opacity-40 cursor-pointer"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
