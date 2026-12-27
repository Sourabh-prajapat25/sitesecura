"use client";

import React, { useMemo, useState } from "react";
import { LineChart, Lock, Play, TrendingDown, TrendingUp, Minus } from "lucide-react";
import { DashboardLoadError, DashboardLoadErrorBanner } from "./DashboardLoadErrorBanner";
import type { DashboardTrendPoint } from "@/types";

export interface SecurityPostureTrendProps {
  points: DashboardTrendPoint[];
  selectedDays: 7 | 30 | 90;
  retentionDays: number;
  loading: boolean;
  error: DashboardLoadError | null;
  onSelectRange: (days: 7 | 30 | 90) => void;
  onRetry: () => void;
  onRunFirstScan: () => void;
  onUpgradeHistory: () => void;
}

const RANGE_OPTIONS: Array<{ days: 7 | 30 | 90; label: string }> = [
  { days: 7, label: "7D" },
  { days: 30, label: "30D" },
  { days: 90, label: "90D" },
];

function formatShortDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

function formatLongDate(isoDate: string): string {
  const parsed = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
}

export function SecurityPostureTrend({
  points,
  selectedDays,
  retentionDays,
  loading,
  error,
  onSelectRange,
  onRetry,
  onRunFirstScan,
  onUpgradeHistory,
}: SecurityPostureTrendProps) {
  const [hoveredIdx, setHoveredIdx] = useState<number | null>(null);

  const sortedPoints = useMemo(
    () => [...points].sort((a, b) => a.date.localeCompare(b.date)),
    [points]
  );

  const latestPoint = sortedPoints.length > 0 ? sortedPoints[sortedPoints.length - 1] : null;
  const previousPoint = sortedPoints.length >= 2 ? sortedPoints[sortedPoints.length - 2] : null;
  const delta =
    latestPoint && previousPoint
      ? latestPoint.average_score - previousPoint.average_score
      : null;

  // SVG Chart coordinate calculations (fixed viewBox with fluid responsiveness)
  const width = 640;
  const height = 220;
  const padLeft = 38;
  const padRight = 18;
  const padTop = 18;
  const padBottom = 30;
  const innerW = width - padLeft - padRight;
  const innerH = height - padTop - padBottom;

  const plotted = useMemo(() => {
    return sortedPoints.map((pt, idx) => {
      const x =
        sortedPoints.length === 1
          ? padLeft + innerW / 2
          : padLeft + (idx / (sortedPoints.length - 1)) * innerW;
      const clamped = Math.max(0, Math.min(100, pt.average_score));
      const y = padTop + innerH - (clamped / 100) * innerH;
      return {
        ...pt,
        x,
        y,
        shortDate: formatShortDate(pt.date),
        longDate: formatLongDate(pt.date),
      };
    });
  }, [sortedPoints, innerW, innerH]);

  const linePath =
    plotted.length >= 2
      ? plotted.reduce(
          (acc, p, idx) => (idx === 0 ? `M ${p.x.toFixed(1)} ${p.y.toFixed(1)}` : `${acc} L ${p.x.toFixed(1)} ${p.y.toFixed(1)}`),
          ""
        )
      : "";

  const areaPath =
    plotted.length >= 2
      ? `${linePath} L ${plotted[plotted.length - 1].x.toFixed(1)} ${(padTop + innerH).toFixed(1)} L ${plotted[0].x.toFixed(1)} ${(padTop + innerH).toFixed(1)} Z`
      : "";

  const activeHover = hoveredIdx !== null && plotted[hoveredIdx] ? plotted[hoveredIdx] : null;

  // Pick a balanced set of X-axis date ticks (avoid crowded labels)
  const xTickIndices = useMemo(() => {
    if (plotted.length <= 5) return plotted.map((_, idx) => idx);
    const step = Math.ceil((plotted.length - 1) / 4);
    const indices: number[] = [];
    for (let i = 0; i < plotted.length; i += step) {
      indices.push(i);
    }
    if (indices[indices.length - 1] !== plotted.length - 1) {
      indices.push(plotted.length - 1);
    }
    return indices;
  }, [plotted]);

  return (
    <section
      aria-labelledby="posture-trend-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] flex flex-col h-full min-w-0"
    >
      {/* Header & Range Selector */}
      <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 mb-4">
        <div className="space-y-1 min-w-0">
          <div className="flex items-center gap-2">
            <LineChart className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
            <h2
              id="posture-trend-title"
              className="text-base font-bold text-[var(--dashboard-text-primary)]"
            >
              Security Posture Trend
            </h2>
          </div>
          <p className="text-xs text-[var(--dashboard-text-muted)]">
            Daily organization average using latest completed scan per website ({retentionDays}d plan retention)
          </p>
        </div>

        {/* Date Range Buttons */}
        <div
          role="group"
          aria-label="Trend date range"
          className="inline-flex items-center gap-1 p-1 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] self-start shrink-0"
        >
          {RANGE_OPTIONS.map((opt) => {
            const locked = opt.days > retentionDays;
            const active = !locked && selectedDays === opt.days;
            return (
              <button
                key={opt.days}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  if (locked) {
                    onUpgradeHistory();
                  } else {
                    onSelectRange(opt.days);
                  }
                }}
                title={
                  locked
                    ? `${opt.days}-day scan history requires an upgraded plan`
                    : `Show last ${opt.days} days`
                }
                className={`inline-flex items-center justify-center gap-1 min-h-[36px] sm:min-h-[32px] px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] ${
                  active
                    ? "bg-[var(--dashboard-primary)] text-white shadow-xs"
                    : locked
                    ? "text-[var(--dashboard-text-disabled)] hover:text-[var(--dashboard-text-muted)]"
                    : "text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)]"
                }`}
              >
                <span>{opt.label}</span>
                {locked && <Lock className="w-3 h-3" aria-hidden="true" />}
              </button>
            );
          })}
        </div>
      </div>

      {/* Body States */}
      {loading ? (
        <div className="flex-1 min-h-[240px] rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse flex items-center justify-center">
          <span className="text-xs text-[var(--dashboard-text-muted)]">
            Loading security posture history...
          </span>
        </div>
      ) : error ? (
        <div className="flex-1 flex items-center py-4">
          <div className="w-full">
            <DashboardLoadErrorBanner
              title="Could not load posture trend"
              error={error}
              onRetry={onRetry}
              compact
            />
          </div>
        </div>
      ) : plotted.length === 0 ? (
        <div className="flex-1 min-h-[240px] px-4 py-8 rounded-xl border border-dashed border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)]/50 flex flex-col items-center justify-center text-center">
          <div className="max-w-sm mx-auto space-y-2.5 flex flex-col items-center">
            <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
              No security history yet
            </p>
            <p className="text-xs text-[var(--dashboard-text-muted)] leading-relaxed">
              Run your first scan to begin tracking your website&apos;s security posture.
            </p>
            <div className="pt-1.5">
              <button
                type="button"
                onClick={onRunFirstScan}
                className="inline-flex items-center gap-1.5 min-h-[40px] px-4 py-2 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
              >
                <Play className="w-3.5 h-3.5" aria-hidden="true" />
                Run your first scan
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-3 my-auto">
          {/* Summary Strip */}
          <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 rounded-xl bg-[var(--dashboard-card-elevated)] border border-[var(--dashboard-border-subtle)] text-xs">
            <span className="text-[var(--dashboard-text-secondary)]">
              Latest recorded daily average:{" "}
              <strong className="text-[var(--dashboard-text-primary)] font-bold tabular-nums">
                {latestPoint?.average_score}/100
              </strong>{" "}
              <span className="text-[var(--dashboard-text-muted)]">
                on {formatLongDate(latestPoint!.date)}
              </span>
            </span>

            {delta !== null && (
              <span
                className={`inline-flex items-center gap-1 font-semibold tabular-nums ${
                  delta > 0
                    ? "text-[var(--dashboard-success)]"
                    : delta < 0
                    ? "text-[var(--dashboard-critical)]"
                    : "text-[var(--dashboard-text-muted)]"
                }`}
              >
                {delta > 0 ? (
                  <TrendingUp className="w-3.5 h-3.5" aria-hidden="true" />
                ) : delta < 0 ? (
                  <TrendingDown className="w-3.5 h-3.5" aria-hidden="true" />
                ) : (
                  <Minus className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                {delta > 0 ? `+${delta} pts` : `${delta} pts`} vs prior active date
              </span>
            )}
          </div>

          {/* Interactive SVG Chart */}
          <div className="relative w-full">
            <svg
              viewBox={`0 0 ${width} ${height}`}
              role="img"
              aria-label={`Security posture trend chart across ${plotted.length} recorded days`}
              className="w-full h-auto overflow-visible select-none"
            >
              <defs>
                <linearGradient id="phase3a-trend-area" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="var(--dashboard-cyan)" stopOpacity="0.32" />
                  <stop offset="100%" stopColor="var(--dashboard-cyan)" stopOpacity="0.02" />
                </linearGradient>
              </defs>

              {/* Horizontal Grid Lines (0, 25, 50, 75, 100) */}
              {[0, 25, 50, 75, 100].map((val) => {
                const y = padTop + innerH - (val / 100) * innerH;
                return (
                  <g key={val}>
                    <line
                      x1={padLeft}
                      x2={width - padRight}
                      y1={y}
                      y2={y}
                      stroke="var(--dashboard-border-subtle)"
                      strokeDasharray={val === 0 ? undefined : "4 4"}
                      strokeWidth="1"
                    />
                    <text
                      x={padLeft - 8}
                      y={y + 3.5}
                      textAnchor="end"
                      fontSize="10"
                      fill="var(--dashboard-text-muted)"
                    >
                      {val}
                    </text>
                  </g>
                );
              })}

              {/* Area + Line */}
              {areaPath && <path d={areaPath} fill="url(#phase3a-trend-area)" />}
              {linePath && (
                <path
                  d={linePath}
                  fill="none"
                  stroke="var(--dashboard-cyan)"
                  strokeWidth="2.5"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              )}

              {/* X-Axis Labels */}
              {xTickIndices.map((idx) => {
                const pt = plotted[idx];
                return (
                  <text
                    key={`xtick-${pt.date}`}
                    x={pt.x}
                    y={height - 6}
                    textAnchor="middle"
                    fontSize="10"
                    fill="var(--dashboard-text-muted)"
                  >
                    {pt.shortDate}
                  </text>
                );
              })}

              {/* Vertical Hover Guide */}
              {activeHover && (
                <line
                  x1={activeHover.x}
                  x2={activeHover.x}
                  y1={padTop}
                  y2={padTop + innerH}
                  stroke="var(--dashboard-border-strong)"
                  strokeDasharray="3 3"
                  strokeWidth="1"
                />
              )}

              {/* Data Points */}
              {plotted.map((pt, idx) => {
                const isActive = hoveredIdx === idx;
                return (
                  <g key={pt.date}>
                    <circle
                      cx={pt.x}
                      cy={pt.y}
                      r={isActive ? 6 : 4}
                      fill={isActive ? "var(--dashboard-primary)" : "var(--dashboard-card)"}
                      stroke="var(--dashboard-cyan)"
                      strokeWidth="2.5"
                      tabIndex={0}
                      role="button"
                      aria-label={`${pt.longDate}: average score ${pt.average_score}/100 across ${pt.website_count} ${
                        pt.website_count === 1 ? "domain" : "domains"
                      }`}
                      onMouseEnter={() => setHoveredIdx(idx)}
                      onMouseLeave={() => setHoveredIdx(null)}
                      onFocus={() => setHoveredIdx(idx)}
                      onBlur={() => setHoveredIdx(null)}
                      className="cursor-pointer outline-none"
                    />
                  </g>
                );
              })}
            </svg>

            {/* Accessible Tooltip Readout */}
            {activeHover && (
              <div
                role="status"
                aria-live="polite"
                className="mt-2 px-3 py-2 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] shadow-[var(--dashboard-shadow-sm)] flex flex-wrap items-center justify-between gap-2 text-xs"
              >
                <div className="space-y-0.5">
                  <p className="font-semibold text-[var(--dashboard-text-primary)]">
                    {activeHover.longDate} · Score {activeHover.average_score}/100
                  </p>
                  <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                    {activeHover.website_count}{" "}
                    {activeHover.website_count === 1 ? "website" : "websites"} assessed
                    {activeHover.website_count > 1
                      ? ` (range ${activeHover.min_score}–${activeHover.max_score})`
                      : ""}
                    {activeHover.domains.length > 0 ? ` · ${activeHover.domains.join(", ")}` : ""}
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
