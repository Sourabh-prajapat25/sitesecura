"use client";

import React from "react";
import { ShieldCheck } from "lucide-react";
import type { MonitoringOverviewSummary } from "@/types";

export interface MonitoringCoverageProps {
  summary: MonitoringOverviewSummary;
  monitoringAllowed: boolean;
  loading: boolean;
}

export function MonitoringCoverage({
  summary,
  monitoringAllowed,
  loading,
}: MonitoringCoverageProps) {
  const total = summary.total_registered_websites;
  const activePct = total > 0 && monitoringAllowed ? summary.coverage_percent : 0;
  const pausedPct = total > 0 ? Math.round((summary.monitoring_paused / total) * 100) : 0;

  return (
    <section
      aria-labelledby="monitoring-coverage-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] space-y-4"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-xl bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border border-[var(--dashboard-success-border)] flex items-center justify-center shrink-0">
            <ShieldCheck className="w-4 h-4" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <h2
              id="monitoring-coverage-title"
              className="text-sm sm:text-base font-bold text-[var(--dashboard-text-primary)]"
            >
              Monitoring Coverage
            </h2>
            <p className="text-xs text-[var(--dashboard-text-muted)]">
              Percentage of eligible registered websites with active continuous scheduling
            </p>
          </div>
        </div>

        <div className="text-left sm:text-right shrink-0">
          {loading ? (
            <div className="h-7 w-16 rounded bg-[var(--dashboard-card-elevated)] animate-pulse" />
          ) : (
            <p className="text-2xl font-extrabold text-[var(--dashboard-text-primary)] tabular-nums leading-none">
              {total === 0 ? "—" : `${activePct}%`}
            </p>
          )}
          <p className="text-[11px] text-[var(--dashboard-text-muted)] mt-0.5 tabular-nums">
            {total === 0
              ? "No registered websites"
              : `${summary.monitoring_active} of ${total} active`}
          </p>
        </div>
      </div>

      {/* Multi-segment Coverage Bar */}
      <div
        className="w-full h-2.5 rounded-full bg-[var(--dashboard-ring-track)] overflow-hidden flex"
        role="progressbar"
        aria-valuenow={activePct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={`Monitoring coverage: ${activePct}% active`}
      >
        {activePct > 0 && (
          <div
            className="h-full bg-[var(--dashboard-success)] transition-all duration-300"
            style={{ width: `${Math.min(100, activePct)}%` }}
          />
        )}
        {pausedPct > 0 && (
          <div
            className="h-full bg-[var(--dashboard-warning)] transition-all duration-300"
            style={{ width: `${Math.min(100 - activePct, pausedPct)}%` }}
          />
        )}
      </div>

      {/* Explicit Counts Breakdown */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] px-3.5 py-2.5">
          <span className="block text-[11px] font-medium text-[var(--dashboard-text-muted)]">
            Eligible Websites
          </span>
          <span className="text-base font-bold text-[var(--dashboard-text-primary)] tabular-nums">
            {loading ? "—" : total}
          </span>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] px-3.5 py-2.5">
          <span className="flex items-center gap-1.5 text-[11px] font-medium text-[var(--dashboard-text-muted)]">
            <span className="w-2 h-2 rounded-full bg-[var(--dashboard-success)]" aria-hidden="true" />
            Active Coverage
          </span>
          <span className="text-base font-bold text-[var(--dashboard-text-primary)] tabular-nums">
            {loading ? "—" : summary.monitoring_active}
          </span>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] px-3.5 py-2.5">
          <span className="flex items-center gap-1.5 text-[11px] font-medium text-[var(--dashboard-text-muted)]">
            <span className="w-2 h-2 rounded-full bg-[var(--dashboard-warning)]" aria-hidden="true" />
            Paused
          </span>
          <span className="text-base font-bold text-[var(--dashboard-text-primary)] tabular-nums">
            {loading ? "—" : summary.monitoring_paused}
          </span>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] px-3.5 py-2.5">
          <span className="flex items-center gap-1.5 text-[11px] font-medium text-[var(--dashboard-text-muted)]">
            <span className="w-2 h-2 rounded-full bg-[var(--dashboard-text-disabled)]" aria-hidden="true" />
            Not Enrolled
          </span>
          <span className="text-base font-bold text-[var(--dashboard-text-primary)] tabular-nums">
            {loading ? "—" : summary.not_enrolled}
          </span>
        </div>
      </div>
    </section>
  );
}
