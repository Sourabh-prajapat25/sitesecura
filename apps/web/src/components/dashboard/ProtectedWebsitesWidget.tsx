"use client";

import React from "react";
import Link from "next/link";
import { Activity, ArrowRight, CheckCircle2, Globe, PauseCircle, Plus } from "lucide-react";
import { formatRelativeScanTime, getWebsiteOverviewStatus } from "@/lib/overview";
import { DashboardLoadError, DashboardLoadErrorBanner } from "./DashboardLoadErrorBanner";
import type { DashboardWebsiteSummaryItem } from "@/types";

export interface ProtectedWebsitesWidgetProps {
  websites: DashboardWebsiteSummaryItem[];
  loading: boolean;
  error: DashboardLoadError | null;
  onRetry: () => void;
  onFocusAddDomain: () => void;
}

const STATUS_STYLE_MAP: Record<
  "success" | "warning" | "critical" | "neutral",
  string
> = {
  success:
    "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
  warning:
    "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
  critical:
    "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
  neutral:
    "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)] border-[var(--dashboard-border)]",
};

export function ProtectedWebsitesWidget({
  websites,
  loading,
  error,
  onRetry,
  onFocusAddDomain,
}: ProtectedWebsitesWidgetProps) {
  return (
    <section
      aria-labelledby="protected-websites-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] flex flex-col justify-between overflow-hidden min-w-0 h-full"
    >
      <div>
        {/* Header */}
        <div className="px-5 py-4 sm:px-6 border-b border-[var(--dashboard-border-subtle)] flex flex-wrap items-center justify-between gap-2">
          <div className="space-y-0.5 min-w-0">
            <h2
              id="protected-websites-title"
              className="text-base font-bold text-[var(--dashboard-text-primary)] truncate"
            >
              Protected Websites
            </h2>
            <p className="text-xs text-[var(--dashboard-text-muted)]">
              Registered properties, posture scores, and monitoring status
            </p>
          </div>
          <Link
            href="/dashboard/websites"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline shrink-0"
          >
            <span>View all ({websites.length})</span>
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </div>

        {/* Body */}
        {loading ? (
          <div className="p-4 sm:p-5 space-y-3 animate-pulse">
            {[0, 1, 2, 3].map((idx) => (
              <div
                key={idx}
                className="h-16 rounded-xl bg-[var(--dashboard-card-elevated)]"
              />
            ))}
          </div>
        ) : error ? (
          <div className="p-5">
            <DashboardLoadErrorBanner
              title="Could not load registered websites"
              error={error}
              onRetry={onRetry}
              compact
            />
          </div>
        ) : websites.length === 0 ? (
          <div className="py-12 px-5 text-center space-y-3">
            <div className="w-12 h-12 mx-auto rounded-2xl bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border border-[var(--dashboard-info-border)] flex items-center justify-center">
              <Globe className="w-6 h-6" aria-hidden="true" />
            </div>
            <div className="space-y-1">
              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                Your security overview starts here.
              </p>
              <p className="text-xs text-[var(--dashboard-text-muted)] max-w-sm mx-auto">
                Add your first website to run a security scan.
              </p>
            </div>
            <div className="pt-1 flex flex-wrap items-center justify-center gap-2">
              <button
                type="button"
                onClick={onFocusAddDomain}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold transition-colors cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                Add Website
              </button>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-[var(--dashboard-border-subtle)]">
            {websites.slice(0, 6).map((site) => {
              const status = getWebsiteOverviewStatus(site);
              const hasScore =
                site.last_scan_score !== null && site.last_scan_score !== undefined;

              return (
                <Link
                  key={site.id}
                  href={`/dashboard/websites/${site.id}`}
                  className="block px-5 py-3.5 sm:px-6 hover:bg-[var(--dashboard-card-hover)] transition-colors outline-none focus-visible:bg-[var(--dashboard-card-hover)]"
                >
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <div className="flex items-center gap-3 min-w-0">
                      <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-primary)] font-bold text-xs uppercase flex items-center justify-center shrink-0">
                        {site.normalized_domain.slice(0, 2).toUpperCase()}
                      </div>

                      <div className="min-w-0 space-y-0.5">
                        <div className="flex items-center gap-2 min-w-0">
                          <span className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                            {site.name || site.normalized_domain}
                          </span>
                          {site.is_verified && (
                            <span
                              title="SiteSecura security verified"
                              className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] text-[10px] font-semibold shrink-0"
                            >
                              <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                              Verified
                            </span>
                          )}
                        </div>
                        <p className="text-xs font-mono text-[var(--dashboard-text-muted)] truncate">
                          {site.normalized_domain}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between sm:justify-end gap-2.5 sm:gap-4 shrink-0">
                      {/* Score + Status + Monitoring */}
                      <div className="flex flex-wrap items-center gap-2">
                        <span
                          className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${STATUS_STYLE_MAP[status.tone]}`}
                        >
                          {status.label}
                          {hasScore ? ` · ${site.last_scan_score}/100` : ""}
                        </span>

                        <span
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium ${
                            site.monitoring_enabled
                              ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)]"
                              : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)]"
                          }`}
                        >
                          {site.monitoring_enabled ? (
                            <Activity className="w-3 h-3" aria-hidden="true" />
                          ) : (
                            <PauseCircle className="w-3 h-3" aria-hidden="true" />
                          )}
                          {site.monitoring_enabled
                            ? `Monitored (${site.monitoring_frequency || "weekly"})`
                            : "Monitoring Paused"}
                        </span>
                      </div>

                      <div className="flex items-center gap-2.5 text-right">
                        <span className="text-[11px] text-[var(--dashboard-text-muted)] hidden md:inline">
                          {formatRelativeScanTime(site.last_scan_at)}
                        </span>
                        <span className="px-2.5 py-1 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)]">
                          Inspect
                        </span>
                      </div>
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="px-5 py-3 border-t border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] flex items-center justify-between gap-2 text-xs">
        <span className="text-[var(--dashboard-text-muted)]">
          {websites.length > 6
            ? `Showing 6 of ${websites.length} websites`
            : `${websites.length} ${websites.length === 1 ? "property" : "properties"} registered`}
        </span>
        <Link
          href="/dashboard/websites"
          className="font-semibold text-[var(--dashboard-cyan)] hover:underline"
        >
          Manage all websites &rarr;
        </Link>
      </div>
    </section>
  );
}
