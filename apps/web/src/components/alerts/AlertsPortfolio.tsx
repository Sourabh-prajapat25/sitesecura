"use client";

import React from "react";
import Link from "next/link";
import {
  Archive,
  Bell,
  Check,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  Eye,
  Globe,
  MailCheck,
  RotateCcw,
  SlidersHorizontal,
} from "lucide-react";
import type { AlertPortfolioItem } from "@/types";
import {
  formatAlertTimestamp,
  formatAlertTypeLabel,
  formatRelativeAlertTime,
  getAlertSeverityMeta,
} from "@/lib/alerts";
import { renderSeverityIcon } from "./AlertSeverityDistribution";

export interface AlertsPortfolioProps {
  items: AlertPortfolioItem[];
  totalMatching: number;
  page: number;
  pageSize: number;
  totalPages: number;
  loading: boolean;
  error: string | null;
  canMutate: boolean;
  hasActiveFilters: boolean;
  selectedIds: string[];
  mutatingIds: Record<string, boolean>;
  bulkMutating: boolean;
  onToggleSelect: (id: string) => void;
  onToggleSelectAllVisible: () => void;
  onClearSelection: () => void;
  onInvestigate: (alert: AlertPortfolioItem) => void;
  onUpdateStatus: (id: string, status: "unread" | "read") => void;
  onRequestDismiss: (alert: AlertPortfolioItem) => void;
  onBulkMarkRead: () => void;
  onBulkDismiss: () => void;
  onPageChange: (nextPage: number) => void;
  onRetry: () => void;
  onResetFilters: () => void;
}

function StatusLifecyclePill({
  status,
  sentAt,
}: {
  status: AlertPortfolioItem["status"];
  sentAt?: string | null;
}) {
  const pillStyle =
    status === "unread"
      ? "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]"
      : status === "read"
        ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]"
        : "bg-[var(--dashboard-card)] text-[var(--dashboard-text-muted)] border-[var(--dashboard-border)]";

  const label =
    status === "unread" ? "Unread" : status === "read" ? "Read" : "Dismissed";

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span
        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[11px] font-semibold ${pillStyle}`}
      >
        {status === "unread" && (
          <span
            className="w-1.5 h-1.5 rounded-full bg-[var(--dashboard-critical)]"
            aria-hidden="true"
          />
        )}
        <span>{label}</span>
      </span>

      {sentAt && (
        <span
          title={`Email alert dispatched at ${formatAlertTimestamp(sentAt)}`}
          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-medium text-[var(--dashboard-text-secondary)]"
        >
          <MailCheck className="w-3 h-3 text-[var(--dashboard-success)]" aria-hidden="true" />
          <span>Emailed</span>
        </span>
      )}
    </div>
  );
}

export function AlertsPortfolio({
  items,
  totalMatching,
  page,
  pageSize,
  totalPages,
  loading,
  error,
  canMutate,
  hasActiveFilters,
  selectedIds,
  mutatingIds,
  bulkMutating,
  onToggleSelect,
  onToggleSelectAllVisible,
  onClearSelection,
  onInvestigate,
  onUpdateStatus,
  onRequestDismiss,
  onBulkMarkRead,
  onBulkDismiss,
  onPageChange,
  onRetry,
  onResetFilters,
}: AlertsPortfolioProps) {
  const selectedSet = React.useMemo(() => new Set(selectedIds), [selectedIds]);
  const allVisibleSelected =
    items.length > 0 && items.every((item) => selectedSet.has(item.id));

  const startIndex = totalMatching === 0 ? 0 : (page - 1) * pageSize + 1;
  const endIndex = Math.min(totalMatching, page * pageSize);

  if (error) {
    return (
      <section className="rounded-2xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] p-6 text-center space-y-3">
        <p className="text-sm font-semibold text-[var(--dashboard-critical)]">{error}</p>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center justify-center h-9 px-4 rounded-xl bg-[var(--dashboard-card)] border border-[var(--dashboard-border)] text-xs font-semibold text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] cursor-pointer"
        >
          Retry Loading Alerts
        </button>
      </section>
    );
  }

  return (
    <section
      aria-labelledby="alerts-queue-heading"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] overflow-hidden"
    >
      {/* Queue Header + Bulk Selection Bar */}
      <div className="px-4 sm:px-5 py-3.5 border-b border-[var(--dashboard-border)] flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2
            id="alerts-queue-heading"
            className="text-sm font-semibold text-[var(--dashboard-text-primary)]"
          >
            Alerts Queue
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)] mt-0.5 tabular-nums">
            {totalMatching === 0
              ? "0 matching alerts"
              : `Showing ${startIndex}–${endIndex} of ${totalMatching} matching ${totalMatching === 1 ? "alert" : "alerts"}`}
          </p>
        </div>

        {canMutate && selectedIds.length > 0 && (
          <div
            data-testid="bulk-actions-bar"
            className="flex flex-wrap items-center gap-2 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] px-3 py-1.5"
          >
            <span className="text-xs font-semibold text-[var(--dashboard-text-primary)] tabular-nums">
              {selectedIds.length} selected
            </span>

            <button
              type="button"
              onClick={onBulkMarkRead}
              disabled={bulkMutating}
              data-testid="bulk-mark-read-btn"
              className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg bg-[var(--dashboard-card)] border border-[var(--dashboard-border)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
            >
              <CheckCheck className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
              <span>Mark Selected Read</span>
            </button>

            <button
              type="button"
              onClick={onBulkDismiss}
              disabled={bulkMutating}
              data-testid="bulk-dismiss-btn"
              className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg bg-[var(--dashboard-card)] border border-[var(--dashboard-warning-border)] hover:bg-[var(--dashboard-warning-bg)] text-xs font-semibold text-[var(--dashboard-warning)] disabled:opacity-50 cursor-pointer"
            >
              <Archive className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Dismiss Selected</span>
            </button>

            <button
              type="button"
              onClick={onClearSelection}
              disabled={bulkMutating}
              className="text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] px-1.5 cursor-pointer"
            >
              Clear
            </button>
          </div>
        )}
      </div>

      {loading && items.length === 0 ? (
        <div className="p-4 sm:p-5 space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <div
              key={i}
              className="h-16 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] animate-pulse"
            />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="p-10 text-center space-y-3" data-testid="alerts-empty-state">
          <div className="w-12 h-12 rounded-2xl bg-[var(--dashboard-card-elevated)] border border-[var(--dashboard-border)] flex items-center justify-center mx-auto">
            <Bell className="w-5 h-5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
          </div>
          <h3 className="text-base font-semibold text-[var(--dashboard-text-primary)]">
            {hasActiveFilters ? "No alerts match these filters" : "No alerts in your queue"}
          </h3>
          <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-md mx-auto">
            {hasActiveFilters
              ? "Try adjusting or clearing your search, severity, website, or status filters."
              : "When continuous monitoring detects SSL expiration, score drops, downtime, or new issues, alerts will appear here."}
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
            {hasActiveFilters ? (
              <button
                type="button"
                onClick={onResetFilters}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Clear All Filters</span>
              </button>
            ) : (
              <Link
                href="/dashboard/monitoring"
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)]"
              >
                <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Configure Monitoring</span>
              </Link>
            )}
          </div>
        </div>
      ) : (
        <>
          {/* Desktop Table */}
          <div className="hidden lg:block overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                  {canMutate && (
                    <th className="py-3 pl-5 pr-2 w-10">
                      <input
                        type="checkbox"
                        checked={allVisibleSelected}
                        onChange={onToggleSelectAllVisible}
                        aria-label="Select all alerts on this page"
                        className="w-4 h-4 rounded border-[var(--dashboard-border)] accent-[var(--dashboard-primary)] cursor-pointer"
                      />
                    </th>
                  )}
                  <th className="py-3 px-4">Severity</th>
                  <th className="py-3 px-4">Alert</th>
                  <th className="py-3 px-4">Website</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Time</th>
                  <th className="py-3 pr-5 pl-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--dashboard-border-subtle)]">
                {items.map((alert) => {
                  const sev = getAlertSeverityMeta(alert.severity);
                  const isSelected = selectedSet.has(alert.id);
                  const isMutating = Boolean(mutatingIds[alert.id]);
                  const isUnread = alert.status === "unread";
                  const isDismissed = alert.status === "dismissed";

                  return (
                    <tr
                      key={alert.id}
                      data-testid={`alert-row-${alert.id}`}
                      className={`transition-colors ${
                        isSelected
                          ? "bg-[var(--dashboard-info-bg)]"
                          : isUnread
                            ? "bg-[var(--dashboard-card-elevated)]/45 hover:bg-[var(--dashboard-card-hover)]"
                            : "hover:bg-[var(--dashboard-card-hover)]"
                      }`}
                    >
                      {canMutate && (
                        <td className="py-3.5 pl-5 pr-2 align-top">
                          <input
                            type="checkbox"
                            checked={isSelected}
                            onChange={() => onToggleSelect(alert.id)}
                            aria-label={`Select alert ${alert.title}`}
                            className="mt-1 w-4 h-4 rounded border-[var(--dashboard-border)] accent-[var(--dashboard-primary)] cursor-pointer"
                          />
                        </td>
                      )}

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        <span
                          className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold"
                          style={{
                            color: sev.colorVar,
                            backgroundColor: sev.bgVar,
                            borderColor: sev.borderVar,
                          }}
                        >
                          {renderSeverityIcon(sev.key)}
                          <span>{sev.label}</span>
                        </span>
                      </td>

                      <td className="py-3.5 px-4 align-top max-w-md">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              onClick={() => onInvestigate(alert)}
                              className={`text-left text-sm leading-snug hover:text-[var(--dashboard-cyan)] transition-colors cursor-pointer ${
                                isUnread
                                  ? "font-bold text-[var(--dashboard-text-primary)]"
                                  : "font-medium text-[var(--dashboard-text-primary)]"
                              }`}
                            >
                              {alert.title}
                            </button>
                            <span className="inline-flex items-center px-2 py-0.5 rounded-md border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-medium text-[var(--dashboard-text-secondary)]">
                              {formatAlertTypeLabel(alert.type)}
                            </span>
                          </div>
                          <p className="text-xs text-[var(--dashboard-text-secondary)] line-clamp-2 leading-relaxed">
                            {alert.message}
                          </p>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        {alert.website_id ? (
                          <Link
                            href={`/dashboard/websites/${alert.website_id}`}
                            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] transition-colors"
                          >
                            <Globe className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)] shrink-0" aria-hidden="true" />
                            <span>{alert.website_domain || alert.website_name || "Website"}</span>
                          </Link>
                        ) : (
                          <span className="text-xs text-[var(--dashboard-text-muted)]">
                            Workspace
                          </span>
                        )}
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        <StatusLifecyclePill status={alert.status} sentAt={alert.sent_at} />
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        <span
                          title={formatAlertTimestamp(alert.created_at)}
                          className="text-xs text-[var(--dashboard-text-secondary)] tabular-nums"
                        >
                          {formatRelativeAlertTime(alert.created_at)}
                        </span>
                      </td>

                      <td className="py-3.5 pr-5 pl-4 align-top whitespace-nowrap text-right">
                        <div className="inline-flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => onInvestigate(alert)}
                            className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                          >
                            <Eye className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                            <span>Investigate</span>
                          </button>

                          {canMutate && !isDismissed && (
                            <button
                              type="button"
                              disabled={isMutating}
                              onClick={() =>
                                onUpdateStatus(alert.id, isUnread ? "read" : "unread")
                              }
                              title={isUnread ? "Mark as Read" : "Mark as Unread"}
                              className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
                            >
                              <Check className="w-3.5 h-3.5" aria-hidden="true" />
                              <span>{isUnread ? "Mark Read" : "Unread"}</span>
                            </button>
                          )}

                          {canMutate && (
                            isDismissed ? (
                              <button
                                type="button"
                                disabled={isMutating}
                                onClick={() => onUpdateStatus(alert.id, "unread")}
                                className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
                              >
                                <RotateCcw className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                                <span>Restore</span>
                              </button>
                            ) : (
                              <button
                                type="button"
                                disabled={isMutating}
                                onClick={() => onRequestDismiss(alert)}
                                title="Dismiss alert"
                                className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-warning-bg)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-warning)] disabled:opacity-50 cursor-pointer"
                              >
                                <Archive className="w-3.5 h-3.5" aria-hidden="true" />
                                <span>Dismiss</span>
                              </button>
                            )
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile & Tablet Cards */}
          <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
            {items.map((alert) => {
              const sev = getAlertSeverityMeta(alert.severity);
              const isSelected = selectedSet.has(alert.id);
              const isMutating = Boolean(mutatingIds[alert.id]);
              const isUnread = alert.status === "unread";
              const isDismissed = alert.status === "dismissed";

              return (
                <article
                  key={alert.id}
                  data-testid={`alert-card-${alert.id}`}
                  className={`p-4 space-y-3 ${
                    isSelected
                      ? "bg-[var(--dashboard-info-bg)]"
                      : isUnread
                        ? "bg-[var(--dashboard-card-elevated)]/40"
                        : ""
                  }`}
                >
                  <div className="flex items-start justify-between gap-2.5">
                    <div className="flex items-center gap-2 flex-wrap min-w-0">
                      {canMutate && (
                        <input
                          type="checkbox"
                          checked={isSelected}
                          onChange={() => onToggleSelect(alert.id)}
                          aria-label={`Select alert ${alert.title}`}
                          className="w-4 h-4 rounded border-[var(--dashboard-border)] accent-[var(--dashboard-primary)] cursor-pointer shrink-0"
                        />
                      )}
                      <span
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-xs font-semibold"
                        style={{
                          color: sev.colorVar,
                          backgroundColor: sev.bgVar,
                          borderColor: sev.borderVar,
                        }}
                      >
                        {renderSeverityIcon(sev.key)}
                        <span>{sev.label}</span>
                      </span>

                      <span className="inline-flex items-center px-2 py-0.5 rounded-md border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-medium text-[var(--dashboard-text-secondary)]">
                        {formatAlertTypeLabel(alert.type)}
                      </span>
                    </div>

                    <span className="text-[11px] text-[var(--dashboard-text-muted)] shrink-0 tabular-nums">
                      {formatRelativeAlertTime(alert.created_at)}
                    </span>
                  </div>

                  <div className="space-y-1">
                    <button
                      type="button"
                      onClick={() => onInvestigate(alert)}
                      className={`text-left text-sm leading-snug hover:text-[var(--dashboard-cyan)] cursor-pointer ${
                        isUnread
                          ? "font-bold text-[var(--dashboard-text-primary)]"
                          : "font-semibold text-[var(--dashboard-text-primary)]"
                      }`}
                    >
                      {alert.title}
                    </button>
                    <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
                      {alert.message}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    {alert.website_id ? (
                      <Link
                        href={`/dashboard/websites/${alert.website_id}`}
                        className="inline-flex items-center gap-1 font-medium text-[var(--dashboard-cyan)] hover:underline"
                      >
                        <Globe className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>{alert.website_domain || alert.website_name || "Website"}</span>
                      </Link>
                    ) : (
                      <span className="text-[var(--dashboard-text-muted)]">Workspace</span>
                    )}

                    <StatusLifecyclePill status={alert.status} sentAt={alert.sent_at} />
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => onInvestigate(alert)}
                      className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                    >
                      <Eye className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                      <span>Investigate</span>
                    </button>

                    {canMutate && !isDismissed && (
                      <button
                        type="button"
                        disabled={isMutating}
                        onClick={() =>
                          onUpdateStatus(alert.id, isUnread ? "read" : "unread")
                        }
                        className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-secondary)] disabled:opacity-50 cursor-pointer"
                      >
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>{isUnread ? "Mark Read" : "Mark Unread"}</span>
                      </button>
                    )}

                    {canMutate && (
                      isDismissed ? (
                        <button
                          type="button"
                          disabled={isMutating}
                          onClick={() => onUpdateStatus(alert.id, "unread")}
                          className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
                        >
                          <RotateCcw className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                          <span>Restore</span>
                        </button>
                      ) : (
                        <button
                          type="button"
                          disabled={isMutating}
                          onClick={() => onRequestDismiss(alert)}
                          className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-warning-bg)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-warning)] disabled:opacity-50 cursor-pointer"
                        >
                          <Archive className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Dismiss</span>
                        </button>
                      )
                    )}
                  </div>
                </article>
              );
            })}
          </div>

          {/* Pagination Footer */}
          {totalPages > 1 && (
            <div className="px-4 sm:px-5 py-3.5 border-t border-[var(--dashboard-border)] flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-[var(--dashboard-text-secondary)] tabular-nums">
                Page {page} of {totalPages}
              </span>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => onPageChange(page - 1)}
                  className="inline-flex items-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
                >
                  <ChevronLeft className="w-4 h-4" aria-hidden="true" />
                  <span>Previous</span>
                </button>

                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => onPageChange(page + 1)}
                  className="inline-flex items-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
                >
                  <span>Next</span>
                  <ChevronRight className="w-4 h-4" aria-hidden="true" />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
