"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  PauseCircle,
  Play,
  Settings2,
} from "lucide-react";
import { formatRelativeAlertTime } from "@/lib/alerts";
import { DashboardLoadError, DashboardLoadErrorBanner } from "@/components/dashboard/DashboardLoadErrorBanner";
import type { MonitoringActivityItem } from "@/types";

export interface MonitoringActivityProps {
  events: MonitoringActivityItem[];
  loading: boolean;
  error: DashboardLoadError | null;
  onRetry: () => void;
}

function getActivityMeta(eventType: string) {
  switch (eventType) {
    case "scheduled_scan_completed":
      return {
        Icon: CheckCircle2,
        toneClass:
          "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
      };
    case "scheduled_scan_failed":
      return {
        Icon: AlertTriangle,
        toneClass:
          "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
      };
    case "monitoring_paused":
      return {
        Icon: PauseCircle,
        toneClass:
          "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
      };
    case "monitoring_enabled":
    case "monitoring_resumed":
      return {
        Icon: Play,
        toneClass:
          "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]",
      };
    default:
      return {
        Icon: Settings2,
        toneClass:
          "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]",
      };
  }
}

export function MonitoringActivity({
  events,
  loading,
  error,
  onRetry,
}: MonitoringActivityProps) {
  return (
    <section
      aria-labelledby="monitoring-activity-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] flex flex-col justify-between overflow-hidden min-w-0 h-full"
    >
      <div>
        <div className="px-5 py-4 sm:px-6 border-b border-[var(--dashboard-border-subtle)] flex items-center justify-between gap-2">
          <div className="space-y-0.5 min-w-0">
            <h2
              id="monitoring-activity-title"
              className="text-base font-bold text-[var(--dashboard-text-primary)] truncate"
            >
              Recent Monitoring Activity
            </h2>
            <p className="text-xs text-[var(--dashboard-text-muted)] truncate">
              Scheduled scans and monitoring state audit history
            </p>
          </div>
          <Activity className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
        </div>

        {loading ? (
          <div className="p-4 sm:p-5 space-y-3 animate-pulse">
            {[0, 1, 2].map((idx) => (
              <div key={idx} className="h-14 rounded-xl bg-[var(--dashboard-card-elevated)]" />
            ))}
          </div>
        ) : error ? (
          <div className="p-5">
            <DashboardLoadErrorBanner
              title="Could not load monitoring activity"
              error={error}
              onRetry={onRetry}
              compact
            />
          </div>
        ) : events.length === 0 ? (
          <div className="py-12 px-5 text-center space-y-2">
            <div className="w-10 h-10 mx-auto rounded-full bg-[var(--dashboard-card-elevated)] border border-[var(--dashboard-border)] text-[var(--dashboard-text-muted)] flex items-center justify-center">
              <Activity className="w-5 h-5" aria-hidden="true" />
            </div>
            <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
              No monitoring activity recorded yet
            </p>
            <p className="text-xs text-[var(--dashboard-text-muted)] max-w-xs mx-auto">
              Configuration changes and completed scheduled scans appear here automatically.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-[var(--dashboard-border-subtle)] max-h-[420px] overflow-y-auto">
            {events.map((ev) => {
              const { Icon, toneClass } = getActivityMeta(ev.event_type);
              const href = ev.scan_id
                ? `/scan/${ev.scan_id}`
                : ev.website_id
                ? `/dashboard/websites/${ev.website_id}`
                : "/dashboard/websites";

              return (
                <Link
                  key={ev.id}
                  href={href}
                  className="block px-5 py-3.5 hover:bg-[var(--dashboard-card-hover)] transition-colors outline-none focus-visible:bg-[var(--dashboard-card-hover)]"
                >
                  <div className="flex items-start gap-3">
                    <div
                      className={`mt-0.5 w-8 h-8 rounded-lg border flex items-center justify-center shrink-0 ${toneClass}`}
                    >
                      <Icon className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0 flex-1 space-y-0.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[var(--dashboard-text-primary)] truncate">
                          {ev.title}
                        </span>
                        <span className="text-[11px] text-[var(--dashboard-text-muted)] shrink-0">
                          {formatRelativeAlertTime(ev.timestamp)}
                        </span>
                      </div>

                      <p className="text-xs text-[var(--dashboard-text-secondary)] truncate">
                        {ev.website_domain ? (
                          <span className="font-mono text-[var(--dashboard-text-primary)] mr-1.5">
                            {ev.website_domain}
                          </span>
                        ) : null}
                        {ev.detail ? (
                          <span className="text-[var(--dashboard-text-muted)]">· {ev.detail}</span>
                        ) : null}
                      </p>
                    </div>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>

      <div className="px-5 py-3 border-t border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] text-center">
        <span className="text-[11px] text-[var(--dashboard-text-muted)]">
          Includes scheduled monitoring scans and configuration audit events only
        </span>
      </div>
    </section>
  );
}
