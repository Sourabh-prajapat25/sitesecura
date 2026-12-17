"use client";

import React from "react";
import Link from "next/link";
import { Bell, CheckCheck, ExternalLink, RefreshCw, SlidersHorizontal } from "lucide-react";

export interface AlertsHeaderProps {
  totalActive: number;
  unreadCount: number;
  canMutate: boolean;
  refreshing: boolean;
  markingAllRead: boolean;
  onRefresh: () => void;
  onMarkAllRead: () => void;
}

export function AlertsHeader({
  totalActive,
  unreadCount,
  canMutate,
  refreshing,
  markingAllRead,
  onRefresh,
  onMarkAllRead,
}: AlertsHeaderProps) {
  return (
    <section
      aria-labelledby="alerts-page-title"
      className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
    >
      <div className="space-y-1.5 min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1
            id="alerts-page-title"
            className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
          >
            Security Alerts
          </h1>

          <span
            data-testid="alerts-unread-badge"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold tabular-nums ${
              unreadCount > 0
                ? "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]"
                : "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]"
            }`}
          >
            <Bell className="w-3.5 h-3.5" aria-hidden="true" />
            {unreadCount} unread
          </span>

          <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-secondary)] tabular-nums">
            {totalActive} active {totalActive === 1 ? "alert" : "alerts"}
          </span>
        </div>

        <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
          Review security alerts, SSL warnings, and monitoring state changes across your websites.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label="Refresh alerts"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-50 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <RefreshCw
            className={`w-3.5 h-3.5 ${refreshing ? "animate-spin text-[var(--dashboard-cyan)]" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>

        {canMutate && (
          <button
            type="button"
            onClick={onMarkAllRead}
            disabled={markingAllRead || unreadCount === 0}
            data-testid="mark-all-read-btn"
            className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
          >
            <CheckCheck className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
            <span>{markingAllRead ? "Marking Read..." : "Mark All as Read"}</span>
          </button>
        )}

        <Link
          href="/dashboard/monitoring"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <span>View Monitoring</span>
          <ExternalLink className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
        </Link>

        <Link
          href="/dashboard/settings#notifications"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white transition-colors outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <SlidersHorizontal className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Alert Preferences</span>
        </Link>
      </div>
    </section>
  );
}
