"use client";

import React from "react";
import Link from "next/link";
import { Activity, ExternalLink, Lock, RefreshCw, Settings2 } from "lucide-react";

export interface MonitoringHeaderProps {
  plan: string;
  monitoringAllowed: boolean;
  maxFrequency?: string | null;
  usedWebsites: number;
  maxWebsites: number;
  hasWebsites: boolean;
  canMutate: boolean;
  refreshing: boolean;
  onRefresh: () => void;
  onOpenConfigure: () => void;
  onOpenUpgrade: () => void;
}

export function MonitoringHeader({
  plan,
  monitoringAllowed,
  maxFrequency,
  usedWebsites,
  maxWebsites,
  hasWebsites,
  canMutate,
  refreshing,
  onRefresh,
  onOpenConfigure,
  onOpenUpgrade,
}: MonitoringHeaderProps) {
  const hasFiniteQuota = maxWebsites > 0 && maxWebsites < 9999;

  return (
    <section
      aria-labelledby="monitoring-page-title"
      className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
    >
      <div className="space-y-1.5 min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1
            id="monitoring-page-title"
            className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
          >
            Monitoring
          </h1>

          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold capitalize ${
              monitoringAllowed
                ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]"
                : "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
            }`}
          >
            <Activity className="w-3.5 h-3.5" aria-hidden="true" />
            {monitoringAllowed
              ? `${plan} · Up to ${maxFrequency === "daily" ? "Daily" : "Weekly"} scans`
              : `${plan} · Monitoring locked`}
          </span>

          {hasFiniteQuota && (
            <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-secondary)] tabular-nums">
              {usedWebsites} of {maxWebsites} websites in workspace
            </span>
          )}
        </div>

        <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
          Manage continuous security monitoring across your websites.
        </p>
      </div>

      {/* Real Supported Actions */}
      <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label="Refresh monitoring status"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-50 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <RefreshCw
            className={`w-3.5 h-3.5 ${refreshing ? "animate-spin text-[var(--dashboard-cyan)]" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>

        <Link
          href="/dashboard/websites"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <span>View Websites</span>
          <ExternalLink className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
        </Link>

        {monitoringAllowed ? (
          hasWebsites && (
            <button
              type="button"
              onClick={onOpenConfigure}
              disabled={!canMutate}
              title={!canMutate ? "Viewer role cannot configure monitoring" : "Configure website schedule"}
              className="inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold shadow-xs transition-colors disabled:opacity-50 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
            >
              <Settings2 className="w-4 h-4" aria-hidden="true" />
              <span>Configure Monitoring</span>
            </button>
          )
        ) : (
          <button
            type="button"
            onClick={onOpenUpgrade}
            className="inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] text-xs font-semibold transition-opacity hover:opacity-90 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
          >
            <Lock className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Upgrade to Monitor</span>
          </button>
        )}
      </div>
    </section>
  );
}
