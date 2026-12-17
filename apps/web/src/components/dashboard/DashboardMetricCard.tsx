"use client";

import React from "react";
import Link from "next/link";
import type { LucideIcon } from "lucide-react";

export interface DashboardMetricCardProps {
  title: string;
  value: string | number | null;
  denominator?: string;
  statusLabel?: string | null;
  statusTone?: "success" | "warning" | "critical" | "info" | "neutral";
  subtitle: string;
  icon: LucideIcon;
  iconTone?: "primary" | "success" | "critical" | "warning" | "purple";
  href?: string;
  onClick?: () => void;
  loading?: boolean;
  error?: boolean;
  testId?: string;
}

const STATUS_BADGE_MAP: Record<NonNullable<DashboardMetricCardProps["statusTone"]>, string> = {
  success:
    "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
  warning:
    "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
  critical:
    "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
  info:
    "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-info)] border-[var(--dashboard-info-border)]",
  neutral:
    "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]",
};

const ICON_TONE_MAP: Record<NonNullable<DashboardMetricCardProps["iconTone"]>, string> = {
  primary:
    "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]",
  success:
    "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
  critical:
    "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]",
  warning:
    "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
  purple:
    "bg-[var(--dashboard-purple)]/12 text-[var(--dashboard-purple)] border-[var(--dashboard-purple)]/30",
};

export function DashboardMetricCard({
  title,
  value,
  denominator,
  statusLabel,
  statusTone = "neutral",
  subtitle,
  icon: Icon,
  iconTone = "primary",
  href,
  onClick,
  loading = false,
  error = false,
  testId,
}: DashboardMetricCardProps) {
  if (loading) {
    return (
      <div
        data-testid={testId ? `${testId}-skeleton` : undefined}
        className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 shadow-[var(--dashboard-shadow-sm)] min-h-[132px] flex items-center justify-between gap-4 animate-pulse"
      >
        <div className="space-y-2.5 flex-1">
          <div className="h-3 w-28 rounded bg-[var(--dashboard-card-elevated)]" />
          <div className="h-8 w-20 rounded bg-[var(--dashboard-card-elevated)]" />
          <div className="h-3 w-36 rounded bg-[var(--dashboard-card-elevated)]" />
        </div>
        <div className="w-12 h-12 rounded-2xl bg-[var(--dashboard-card-elevated)] shrink-0" />
      </div>
    );
  }

  const content = (
    <div className="flex items-start justify-between gap-3 h-full">
      <div className="space-y-1.5 min-w-0 flex-1">
        <span className="block text-[11px] font-bold uppercase tracking-[0.08em] text-[var(--dashboard-text-muted)] truncate">
          {title}
        </span>

        <div className="flex flex-wrap items-baseline gap-2">
          <p className="text-3xl font-extrabold tracking-tight text-[var(--dashboard-text-primary)] tabular-nums leading-none">
            {error ? "—" : value !== null && value !== undefined ? value : "—"}
          </p>
          {!error && value !== null && denominator && (
            <span className="text-sm font-semibold text-[var(--dashboard-text-muted)] tabular-nums">
              {denominator}
            </span>
          )}
          {!error && statusLabel && (
            <span
              className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold leading-tight ${STATUS_BADGE_MAP[statusTone]}`}
            >
              {statusLabel}
            </span>
          )}
        </div>

        <p className="text-xs text-[var(--dashboard-text-secondary)] leading-snug pt-0.5">
          {error ? "Data temporarily unavailable" : subtitle}
        </p>
      </div>

      <div
        className={`w-11 h-11 rounded-2xl border flex items-center justify-center shrink-0 ${ICON_TONE_MAP[iconTone]}`}
      >
        <Icon className="w-5 h-5" aria-hidden="true" />
      </div>
    </div>
  );

  const cardClasses =
    "block w-full text-left rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 shadow-[var(--dashboard-shadow-sm)] min-h-[132px] transition-all duration-150 motion-reduce:transition-none";

  if (href) {
    return (
      <Link
        href={href}
        data-testid={testId}
        className={`${cardClasses} hover:border-[var(--dashboard-border-strong)] hover:bg-[var(--dashboard-card-hover)] outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]`}
      >
        {content}
      </Link>
    );
  }

  if (onClick) {
    return (
      <button
        type="button"
        onClick={onClick}
        data-testid={testId}
        className={`${cardClasses} hover:border-[var(--dashboard-border-strong)] hover:bg-[var(--dashboard-card-hover)] cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]`}
      >
        {content}
      </button>
    );
  }

  return (
    <div data-testid={testId} className={cardClasses}>
      {content}
    </div>
  );
}
