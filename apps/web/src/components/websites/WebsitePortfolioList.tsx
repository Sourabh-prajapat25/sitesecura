"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  Globe,
  PauseCircle,
  Play,
  Plus,
  Search,
} from "lucide-react";
import { formatRelativeScanTime } from "@/lib/overview";
import {
  formatWebsiteDateLabel,
  getWebsitePortfolioStatus,
  isWebsiteMonitoringActive,
} from "@/lib/websites";
import { DashboardLoadError, DashboardLoadErrorBanner } from "@/components/dashboard/DashboardLoadErrorBanner";
import { WebsiteActionMenu } from "./WebsiteActionMenu";
import type { Website } from "@/types";

export interface WebsitePortfolioListProps {
  totalRegistered: number;
  allWebsitesCount: number;
  paginatedItems: Website[];
  filteredTotal: number;
  page: number;
  totalPages: number;
  startIndex: number;
  endIndex: number;
  loading: boolean;
  error: DashboardLoadError | null;
  hasActiveFilters: boolean;
  hasAnyCompletedScan: boolean;
  monitoringEntitled: boolean;
  canCreate: boolean;
  canScan: boolean;
  canEdit: boolean;
  canDelete: boolean;
  scanningId: string | null;
  monitoringBusyId: string | null;
  onRetry: () => void;
  onPageChange: (page: number) => void;
  onClearFilters: () => void;
  onAddWebsite: () => void;
  onOpenRunScan: () => void;
  onRunScan: (site: Website) => void;
  onToggleMonitoring: (site: Website) => void;
  onEditWebsite: (site: Website) => void;
  onRemoveWebsite: (site: Website) => void;
}

const STATUS_BADGE_MAP = {
  secure:
    "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
  needs_attention:
    "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
  critical:
    "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
  not_scanned:
    "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)] border-[var(--dashboard-border)]",
};

export function WebsitePortfolioList({
  totalRegistered,
  allWebsitesCount,
  paginatedItems,
  filteredTotal,
  page,
  totalPages,
  startIndex,
  endIndex,
  loading,
  error,
  hasActiveFilters,
  hasAnyCompletedScan,
  monitoringEntitled,
  canCreate,
  canScan,
  canEdit,
  canDelete,
  scanningId,
  monitoringBusyId,
  onRetry,
  onPageChange,
  onClearFilters,
  onAddWebsite,
  onOpenRunScan,
  onRunScan,
  onToggleMonitoring,
  onEditWebsite,
  onRemoveWebsite,
}: WebsitePortfolioListProps) {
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
          title="Could not load registered websites"
          error={error}
          onRetry={onRetry}
        />
      </div>
    );
  }

  if (allWebsitesCount === 0) {
    return (
      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] px-6 py-14 text-center shadow-[var(--dashboard-shadow-sm)] space-y-3">
        <div className="w-12 h-12 mx-auto rounded-2xl bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border border-[var(--dashboard-info-border)] flex items-center justify-center">
          <Globe className="w-6 h-6" aria-hidden="true" />
        </div>
        <div className="space-y-1">
          <h2 className="text-base font-bold text-[var(--dashboard-text-primary)]">
            No websites added yet
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)] max-w-sm mx-auto">
            Add your first website to start monitoring its security posture.
          </p>
        </div>
        <div className="pt-1">
          <button
            type="button"
            disabled={!canCreate}
            onClick={onAddWebsite}
            className="inline-flex items-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold transition-colors disabled:opacity-50 cursor-pointer"
          >
            <Plus className="w-4 h-4" aria-hidden="true" />
            <span>Add Website</span>
          </button>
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
            No matching websites
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)] max-w-sm mx-auto">
            Try a different domain or clear your filters.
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
      {/* Truthful banner if registered sites exist but none have completed scans yet */}
      {totalRegistered > 0 && !hasAnyCompletedScan && (
        <div className="rounded-2xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-0.5">
            <p className="text-xs font-bold text-[var(--dashboard-text-primary)]">
              No completed scans yet
            </p>
            <p className="text-xs text-[var(--dashboard-text-secondary)]">
              Run your first security scan to see the website&apos;s security posture.
            </p>
          </div>
          <button
            type="button"
            disabled={!canScan}
            onClick={onOpenRunScan}
            className="inline-flex items-center justify-center gap-1.5 h-9 px-3.5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold shrink-0 cursor-pointer disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Run Security Scan</span>
          </button>
        </div>
      )}

      <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] overflow-visible">
        {/* Desktop Table View (lg+) */}
        <div className="hidden lg:block">
          <table className="w-full text-left text-xs">
            <thead className="bg-[var(--dashboard-card-elevated)] border-b border-[var(--dashboard-border)] text-[var(--dashboard-text-muted)] font-semibold uppercase tracking-[0.06em] text-[11px]">
              <tr>
                <th className="py-3.5 px-5">Website</th>
                <th className="py-3.5 px-4">Security Posture</th>
                <th className="py-3.5 px-4">Monitoring</th>
                <th className="py-3.5 px-4">Last Scan</th>
                <th className="py-3.5 px-5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--dashboard-border-subtle)]">
              {paginatedItems.map((site) => {
                const status = getWebsitePortfolioStatus(site);
                const monActive = isWebsiteMonitoringActive(site);
                const hasScore =
                  site.last_scan_score !== null && site.last_scan_score !== undefined;
                const nextRunAt = monActive ? site.monitoring?.next_run_at : null;

                return (
                  <tr
                    key={site.id}
                    className="hover:bg-[var(--dashboard-card-hover)] transition-colors"
                  >
                    <td className="py-4 px-5">
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-primary)] font-bold text-xs uppercase flex items-center justify-center shrink-0">
                          {site.normalized_domain.slice(0, 2).toUpperCase()}
                        </div>
                        <div className="min-w-0 space-y-0.5">
                          <div className="flex items-center gap-2 min-w-0">
                            <Link
                              href={`/dashboard/websites/${site.id}`}
                              className="text-sm font-semibold text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] truncate"
                            >
                              {site.name || site.normalized_domain}
                            </Link>
                            {site.is_verified && (
                              <span
                                title="Verified website security badge"
                                className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] text-[10px] font-semibold shrink-0"
                              >
                                <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                                Verified
                              </span>
                            )}
                          </div>
                          <div className="flex items-center gap-1.5 text-[11px] font-mono text-[var(--dashboard-text-muted)]">
                            <span className="truncate">{site.normalized_domain}</span>
                            <a
                              href={`https://${site.normalized_domain}`}
                              target="_blank"
                              rel="noreferrer"
                              aria-label={`Open ${site.normalized_domain} in new tab`}
                              className="hover:text-[var(--dashboard-text-primary)]"
                            >
                              <ExternalLink className="w-3 h-3 shrink-0" aria-hidden="true" />
                            </a>
                          </div>
                        </div>
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border text-[11px] font-semibold tabular-nums ${STATUS_BADGE_MAP[status.key]}`}
                        >
                          {status.label}
                          {hasScore ? ` · ${site.last_scan_score}/100` : ""}
                        </span>
                        {site.last_scan_risk && hasScore && (
                          <span className="text-[11px] capitalize text-[var(--dashboard-text-muted)]">
                            {site.last_scan_risk} risk
                          </span>
                        )}
                      </div>
                    </td>

                    <td className="py-4 px-4">
                      <div className="space-y-0.5">
                        <span
                          className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-[11px] font-semibold ${
                            monActive
                              ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)]"
                              : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)]"
                          }`}
                        >
                          {monActive ? (
                            <Activity className="w-3 h-3" aria-hidden="true" />
                          ) : (
                            <PauseCircle className="w-3 h-3" aria-hidden="true" />
                          )}
                          {monActive
                            ? `Active (${site.monitoring?.frequency || site.monitoring_frequency || "weekly"})`
                            : "Monitoring Paused"}
                        </span>
                        {nextRunAt && (
                          <p className="text-[10px] text-[var(--dashboard-text-muted)]">
                            Next: {formatWebsiteDateLabel(nextRunAt)}
                          </p>
                        )}
                      </div>
                    </td>

                    <td className="py-4 px-4 text-xs text-[var(--dashboard-text-secondary)]">
                      {site.last_scan_at ? formatRelativeScanTime(site.last_scan_at) : "Never scanned"}
                    </td>

                    <td className="py-4 px-5 text-right">
                      <div className="inline-flex items-center justify-end gap-2">
                        <Link
                          href={`/dashboard/websites/${site.id}`}
                          className="inline-flex items-center justify-center h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors"
                        >
                          View Details
                        </Link>
                        <WebsiteActionMenu
                          site={site}
                          monitoringEntitled={monitoringEntitled}
                          canScan={canScan}
                          canEdit={canEdit}
                          canDelete={canDelete}
                          scanningId={scanningId}
                          monitoringBusyId={monitoringBusyId}
                          onRunScan={onRunScan}
                          onToggleMonitoring={onToggleMonitoring}
                          onEditWebsite={onEditWebsite}
                          onRemoveWebsite={onRemoveWebsite}
                        />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>

        {/* Tablet & Mobile Card Stack (<lg) */}
        <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
          {paginatedItems.map((site) => {
            const status = getWebsitePortfolioStatus(site);
            const monActive = isWebsiteMonitoringActive(site);
            const hasScore =
              site.last_scan_score !== null && site.last_scan_score !== undefined;
            const nextRunAt = monActive ? site.monitoring?.next_run_at : null;

            return (
              <div key={site.id} className="p-4 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-primary)] font-bold text-xs uppercase flex items-center justify-center shrink-0">
                      {site.normalized_domain.slice(0, 2).toUpperCase()}
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <Link
                          href={`/dashboard/websites/${site.id}`}
                          className="text-sm font-semibold text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] truncate"
                        >
                          {site.name || site.normalized_domain}
                        </Link>
                        {site.is_verified && (
                          <CheckCircle2
                            className="w-3.5 h-3.5 text-[var(--dashboard-success)] shrink-0"
                            aria-label="Verified"
                          />
                        )}
                      </div>
                      <p className="text-xs font-mono text-[var(--dashboard-text-muted)] truncate">
                        {site.normalized_domain}
                      </p>
                    </div>
                  </div>

                  <WebsiteActionMenu
                    site={site}
                    monitoringEntitled={monitoringEntitled}
                    canScan={canScan}
                    canEdit={canEdit}
                    canDelete={canDelete}
                    scanningId={scanningId}
                    monitoringBusyId={monitoringBusyId}
                    onRunScan={onRunScan}
                    onToggleMonitoring={onToggleMonitoring}
                    onEditWebsite={onEditWebsite}
                    onRemoveWebsite={onRemoveWebsite}
                  />
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full border text-[11px] font-semibold tabular-nums ${STATUS_BADGE_MAP[status.key]}`}
                  >
                    {status.label}
                    {hasScore ? ` · ${site.last_scan_score}/100` : ""}
                  </span>

                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-semibold ${
                      monActive
                        ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)]"
                        : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)]"
                    }`}
                  >
                    {monActive ? (
                      <Activity className="w-3 h-3" aria-hidden="true" />
                    ) : (
                      <PauseCircle className="w-3 h-3" aria-hidden="true" />
                    )}
                    {monActive
                      ? `Active (${site.monitoring?.frequency || site.monitoring_frequency || "weekly"})`
                      : "Paused"}
                  </span>

                  <span className="text-[11px] text-[var(--dashboard-text-muted)]">
                    {site.last_scan_at ? formatRelativeScanTime(site.last_scan_at) : "Never scanned"}
                  </span>
                </div>

                {nextRunAt && (
                  <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                    Next scheduled scan: {formatWebsiteDateLabel(nextRunAt)}
                  </p>
                )}

                <div className="flex items-center gap-2 pt-0.5">
                  <Link
                    href={`/dashboard/websites/${site.id}`}
                    className="flex-1 inline-flex items-center justify-center h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)]"
                  >
                    View Details
                  </Link>
                  <button
                    type="button"
                    disabled={!canScan || scanningId === site.id}
                    onClick={() => onRunScan(site)}
                    className="inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold disabled:opacity-50 cursor-pointer"
                  >
                    <Play className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{scanningId === site.id ? "Queuing..." : "Scan"}</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>

        {/* Pagination Footer */}
        <div className="px-5 py-3.5 border-t border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs">
          <span className="text-[var(--dashboard-text-muted)] tabular-nums">
            Showing {startIndex}–{endIndex} of {filteredTotal}{" "}
            {filteredTotal === 1 ? "result" : "results"}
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
