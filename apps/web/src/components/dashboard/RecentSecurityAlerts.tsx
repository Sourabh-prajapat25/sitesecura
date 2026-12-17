"use client";

import React from "react";
import Link from "next/link";
import { AlertTriangle, ArrowRight, CheckCircle2, ShieldAlert } from "lucide-react";
import { SeverityBadge } from "@/components/SeverityBadge";
import {
  formatAlertTypeLabel,
  formatRelativeAlertTime,
  resolveAlertDestination,
} from "@/lib/alerts";
import { DashboardLoadError, DashboardLoadErrorBanner } from "./DashboardLoadErrorBanner";
import type { DashboardAlertItem } from "@/types";

export interface RecentSecurityAlertsProps {
  alerts: DashboardAlertItem[];
  loading: boolean;
  error: DashboardLoadError | null;
  onRetry: () => void;
}

export function RecentSecurityAlerts({
  alerts,
  loading,
  error,
  onRetry,
}: RecentSecurityAlertsProps) {
  return (
    <section
      aria-labelledby="recent-alerts-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] flex flex-col justify-between overflow-hidden min-w-0 h-full"
    >
      <div>
        {/* Header */}
        <div className="px-5 py-4 sm:px-6 border-b border-[var(--dashboard-border-subtle)] flex items-center justify-between gap-2">
          <div className="space-y-0.5 min-w-0">
            <h2
              id="recent-alerts-title"
              className="text-base font-bold text-[var(--dashboard-text-primary)] truncate"
            >
              Recent Security Alerts
            </h2>
            <p className="text-xs text-[var(--dashboard-text-muted)] truncate">
              Active change &amp; SSL expiration notifications
            </p>
          </div>
          <Link
            href="/dashboard/alerts"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline shrink-0"
          >
            <span>View all</span>
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </div>

        {/* Body */}
        {loading ? (
          <div className="p-4 sm:p-5 space-y-3 animate-pulse">
            {[0, 1, 2].map((idx) => (
              <div
                key={idx}
                className="h-16 rounded-xl bg-[var(--dashboard-card-elevated)]"
              />
            ))}
          </div>
        ) : error ? (
          <div className="p-5">
            <DashboardLoadErrorBanner
              title="Could not load recent alerts"
              error={error}
              onRetry={onRetry}
              compact
            />
          </div>
        ) : alerts.length === 0 ? (
          <div className="py-12 px-5 text-center space-y-2.5">
            <div className="w-11 h-11 mx-auto rounded-full bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border border-[var(--dashboard-success-border)] flex items-center justify-center">
              <CheckCircle2 className="w-5 h-5" aria-hidden="true" />
            </div>
            <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
              You&apos;re all caught up.
            </p>
            <p className="text-xs text-[var(--dashboard-text-muted)]">
              No active security alerts.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-[var(--dashboard-border-subtle)]">
            {alerts.slice(0, 5).map((alert) => {
              const isUnread = alert.status === "unread";
              const href = resolveAlertDestination(alert);
              const isHighOrCritical =
                alert.severity === "critical" || alert.severity === "high";

              return (
                <Link
                  key={alert.id}
                  href={href}
                  className={`block px-5 py-3.5 hover:bg-[var(--dashboard-card-hover)] transition-colors outline-none focus-visible:bg-[var(--dashboard-card-hover)] ${
                    isUnread ? "bg-[var(--dashboard-primary)]/[0.04]" : ""
                  }`}
                >
                  <div className="flex items-start gap-3">
                    <div
                      className={`mt-0.5 w-8 h-8 rounded-lg border flex items-center justify-center shrink-0 ${
                        isHighOrCritical
                          ? "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]"
                          : "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
                      }`}
                    >
                      {isHighOrCritical ? (
                        <ShieldAlert className="w-4 h-4" aria-hidden="true" />
                      ) : (
                        <AlertTriangle className="w-4 h-4" aria-hidden="true" />
                      )}
                    </div>

                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-1.5 min-w-0">
                          {isUnread && (
                            <span
                              className="w-2 h-2 rounded-full bg-[var(--dashboard-cyan)] shrink-0"
                              aria-label="Unread alert"
                            />
                          )}
                          <p className="text-xs font-semibold text-[var(--dashboard-text-primary)] truncate">
                            {alert.title}
                          </p>
                        </div>
                        <SeverityBadge severity={alert.severity} />
                      </div>

                      <p className="text-xs text-[var(--dashboard-text-secondary)] line-clamp-2 leading-relaxed">
                        {alert.message}
                      </p>

                      <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[11px] text-[var(--dashboard-text-muted)]">
                        {alert.website_domain && (
                          <span className="font-mono text-[var(--dashboard-text-secondary)] truncate max-w-[160px]">
                            {alert.website_domain}
                          </span>
                        )}
                        <span>·</span>
                        <span>{formatAlertTypeLabel(alert.type)}</span>
                        <span>·</span>
                        <span>{formatRelativeAlertTime(alert.created_at)}</span>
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
      <div className="px-5 py-3 border-t border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] text-center">
        <Link
          href="/dashboard/alerts"
          className="text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors"
        >
          Manage notification alerts &rarr;
        </Link>
      </div>
    </section>
  );
}
