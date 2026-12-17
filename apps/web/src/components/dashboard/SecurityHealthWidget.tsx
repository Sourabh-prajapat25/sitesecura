"use client";

import React, { useState } from "react";
import Link from "next/link";
import { HelpCircle, ShieldCheck } from "lucide-react";
import { buildHealthDonutSegments } from "@/lib/overview";
import { DashboardLoadError, DashboardLoadErrorBanner } from "./DashboardLoadErrorBanner";
import type { DashboardHealthSummary } from "@/types";

export interface SecurityHealthWidgetProps {
  health: DashboardHealthSummary;
  destinationHref: string;
  loading: boolean;
  error: DashboardLoadError | null;
  onRetry: () => void;
}

export function SecurityHealthWidget({
  health,
  destinationHref,
  loading,
  error,
  onRetry,
}: SecurityHealthWidgetProps) {
  const [showMethodInfo, setShowMethodInfo] = useState(false);

  const radius = 46;
  const strokeWidth = 12;
  const circumference = 2 * Math.PI * radius;
  const segments = buildHealthDonutSegments(health, circumference);
  const securePercent =
    health.total_evaluated > 0
      ? Math.round((health.secure / health.total_evaluated) * 100)
      : null;

  const breakdownRows: Array<{
    key: "secure" | "warnings" | "critical";
    label: string;
    count: number;
    dotColor: string;
    barColor: string;
    href?: string;
  }> = [
    {
      key: "secure",
      label: "Secure",
      count: health.secure,
      dotColor: "bg-[var(--dashboard-success)]",
      barColor: "bg-[var(--dashboard-success)]",
      href: health.secure > 0 ? "/dashboard/reports" : undefined,
    },
    {
      key: "warnings",
      label: "Warnings",
      count: health.warnings,
      dotColor: "bg-[var(--dashboard-warning)]",
      barColor: "bg-[var(--dashboard-warning)]",
      href: health.warnings > 0 ? destinationHref : undefined,
    },
    {
      key: "critical",
      label: "Critical",
      count: health.critical,
      dotColor: "bg-[var(--dashboard-critical)]",
      barColor: "bg-[var(--dashboard-critical)]",
      href: health.critical > 0 ? destinationHref : undefined,
    },
  ];

  return (
    <section
      aria-labelledby="security-health-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] flex flex-col justify-between h-full min-w-0"
    >
      <div>
        <div className="flex items-start justify-between gap-2 mb-4">
          <div className="space-y-0.5 min-w-0">
            <div className="flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[var(--dashboard-success)] shrink-0" aria-hidden="true" />
              <h2
                id="security-health-title"
                className="text-base font-bold text-[var(--dashboard-text-primary)]"
              >
                Security Health
              </h2>
            </div>
            <p className="text-xs text-[var(--dashboard-text-muted)]">
              Latest check posture across {health.evaluated_websites_count}{" "}
              {health.evaluated_websites_count === 1 ? "site" : "sites"}
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowMethodInfo((prev) => !prev)}
            aria-expanded={showMethodInfo}
            aria-label="How security health is calculated"
            title="How security health is calculated"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] shrink-0"
          >
            <HelpCircle className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {showMethodInfo && (
          <div className="mb-4 p-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] text-[var(--dashboard-text-secondary)] leading-relaxed">
            Totals sum unlocked checks from each website&apos;s latest completed scan only: passing checks
            (<strong>Secure</strong>), non-critical actionable findings (<strong>Warnings</strong>), and
            critical-severity findings (<strong>Critical</strong>). Historical scans, alerts, and plan-locked
            findings are excluded.
          </div>
        )}

        {loading ? (
          <div className="py-8 flex flex-col items-center gap-4 animate-pulse">
            <div className="w-28 h-28 rounded-full border-8 border-[var(--dashboard-card-elevated)]" />
            <div className="w-full space-y-2">
              <div className="h-8 rounded-xl bg-[var(--dashboard-card-elevated)]" />
              <div className="h-8 rounded-xl bg-[var(--dashboard-card-elevated)]" />
              <div className="h-8 rounded-xl bg-[var(--dashboard-card-elevated)]" />
            </div>
          </div>
        ) : error ? (
          <DashboardLoadErrorBanner
            title="Could not load health breakdown"
            error={error}
            onRetry={onRetry}
            compact
          />
        ) : health.total_evaluated === 0 ? (
          <div className="py-6 flex flex-col items-center text-center space-y-3">
            <svg width="116" height="116" viewBox="0 0 116 116" aria-hidden="true">
              <circle
                cx="58"
                cy="58"
                r={radius}
                fill="none"
                stroke="var(--dashboard-ring-track)"
                strokeWidth={strokeWidth}
              />
              <text
                x="58"
                y="62"
                textAnchor="middle"
                fontSize="16"
                fontWeight="700"
                fill="var(--dashboard-text-muted)"
              >
                —
              </text>
            </svg>
            <div className="space-y-1">
              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                No security health data yet
              </p>
              <p className="text-xs text-[var(--dashboard-text-muted)] max-w-[230px]">
                Complete a website scan to view your Secure, Warning, and Critical finding breakdown.
              </p>
            </div>
          </div>
        ) : (
          <div className="space-y-5">
            {/* Donut Visual */}
            <div className="flex items-center justify-center">
              <div className="relative inline-flex items-center justify-center">
                <svg
                  width="124"
                  height="124"
                  viewBox="0 0 124 124"
                  role="img"
                  aria-label={`Security health: ${health.secure} secure, ${health.warnings} warnings, ${health.critical} critical`}
                  className="-rotate-90"
                >
                  <circle
                    cx="62"
                    cy="62"
                    r={radius}
                    fill="none"
                    stroke="var(--dashboard-ring-track)"
                    strokeWidth={strokeWidth}
                  />
                  {segments.map((seg) => (
                    <circle
                      key={seg.key}
                      cx="62"
                      cy="62"
                      r={radius}
                      fill="none"
                      stroke={seg.colorToken}
                      strokeWidth={strokeWidth}
                      strokeDasharray={seg.dashArray}
                      strokeDashoffset={seg.dashOffset}
                      strokeLinecap="butt"
                    />
                  ))}
                </svg>

                <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
                  <span className="text-xl font-extrabold text-[var(--dashboard-text-primary)] tabular-nums leading-none">
                    {securePercent}%
                  </span>
                  <span className="text-[10px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)] mt-1">
                    Healthy
                  </span>
                </div>
              </div>
            </div>

            {/* Breakdown Legend Rows */}
            <div className="space-y-2">
              {breakdownRows.map((row) => {
                const pct =
                  health.total_evaluated > 0
                    ? Math.round((row.count / health.total_evaluated) * 100)
                    : 0;
                const inner = (
                  <div className="p-2.5 rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] hover:border-[var(--dashboard-border-strong)] transition-colors space-y-1.5">
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="flex items-center gap-2 font-semibold text-[var(--dashboard-text-primary)]">
                        <span className={`w-2 h-2 rounded-full ${row.dotColor}`} aria-hidden="true" />
                        {row.label}
                      </span>
                      <span className="font-bold text-[var(--dashboard-text-primary)] tabular-nums">
                        {row.count}{" "}
                        <span className="font-normal text-[var(--dashboard-text-muted)]">
                          ({pct}%)
                        </span>
                      </span>
                    </div>
                    <div className="w-full h-1.5 rounded-full bg-[var(--dashboard-ring-track)] overflow-hidden">
                      <div
                        className={`h-full rounded-full ${row.barColor}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );

                return row.href ? (
                  <Link
                    key={row.key}
                    href={row.href}
                    className="block rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
                  >
                    {inner}
                  </Link>
                ) : (
                  <div key={row.key}>{inner}</div>
                );
              })}
            </div>
          </div>
        )}
      </div>

      {health.locked_findings_excluded > 0 && !loading && !error && (
        <p className="mt-4 pt-3 border-t border-[var(--dashboard-border-subtle)] text-[11px] text-[var(--dashboard-text-muted)]">
          +{health.locked_findings_excluded} additional{" "}
          {health.locked_findings_excluded === 1 ? "finding" : "findings"} gated by Free plan limits.
        </p>
      )}
    </section>
  );
}
