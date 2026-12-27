"use client";

import React from "react";
import { ArrowUpDown, Search, X } from "lucide-react";
import type { MonitoringFilterKey, MonitoringSortKey } from "@/lib/monitoring";

export interface MonitoringToolbarProps {
  query: string;
  onQueryChange: (val: string) => void;
  activeFilter: MonitoringFilterKey;
  onFilterChange: (filter: MonitoringFilterKey) => void;
  filterCounts: Record<MonitoringFilterKey, number>;
  sortBy: MonitoringSortKey;
  onSortChange: (sort: MonitoringSortKey) => void;
  visibleCount: number;
  totalCount: number;
}

const FILTER_OPTIONS: Array<{ key: MonitoringFilterKey; label: string }> = [
  { key: "all", label: "All" },
  { key: "active", label: "Active" },
  { key: "paused", label: "Paused" },
  { key: "failing", label: "Failing" },
  { key: "not_enrolled", label: "Not Enrolled" },
  { key: "needs_attention", label: "Needs Attention" },
];

const SORT_OPTIONS: Array<{ key: MonitoringSortKey; label: string }> = [
  { key: "name", label: "Website Name" },
  { key: "next_run", label: "Next Scheduled Scan" },
  { key: "last_scan", label: "Last Scan" },
  { key: "score", label: "Security Score" },
];

export function MonitoringToolbar({
  query,
  onQueryChange,
  activeFilter,
  onFilterChange,
  filterCounts,
  sortBy,
  onSortChange,
  visibleCount,
  totalCount,
}: MonitoringToolbarProps) {
  return (
    <section
      aria-label="Search, filter, and sort monitored websites"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 shadow-[var(--dashboard-shadow-sm)] space-y-3.5"
    >
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="relative flex-1 max-w-lg">
          <Search
            className="w-4 h-4 text-[var(--dashboard-text-muted)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="text"
            value={query}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Search website name or domain..."
            aria-label="Search monitored websites"
            className="w-full h-10 pl-10 pr-9 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] outline-none focus:border-[var(--dashboard-primary)] focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] transition-colors"
          />
          {query && (
            <button
              type="button"
              onClick={() => onQueryChange("")}
              aria-label="Clear search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 w-6 h-6 rounded-md inline-flex items-center justify-center text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between md:justify-end gap-3">
          <span className="text-xs font-medium text-[var(--dashboard-text-muted)] tabular-nums">
            Showing {visibleCount} of {totalCount}{" "}
            {totalCount === 1 ? "website" : "websites"}
          </span>

          <div className="inline-flex items-center gap-2 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] px-3 h-10">
            <ArrowUpDown
              className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)] shrink-0"
              aria-hidden="true"
            />
            <label htmlFor="monitoring-sort-select" className="sr-only">
              Sort monitored websites
            </label>
            <select
              id="monitoring-sort-select"
              value={sortBy}
              onChange={(e) => onSortChange(e.target.value as MonitoringSortKey)}
              className="bg-transparent text-xs font-semibold text-[var(--dashboard-text-primary)] outline-none cursor-pointer pr-1"
            >
              {SORT_OPTIONS.map((opt) => (
                <option
                  key={opt.key}
                  value={opt.key}
                  className="bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)]"
                >
                  Sort: {opt.label}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {/* Filter Tabs */}
      <div
        role="tablist"
        aria-label="Monitoring status filters"
        className="flex items-center gap-2 overflow-x-auto pb-1 sm:flex-wrap sm:overflow-visible sm:pb-0"
      >
        {FILTER_OPTIONS.map((opt) => {
          const count = filterCounts[opt.key] ?? 0;
          const isActive = activeFilter === opt.key;
          return (
            <button
              key={opt.key}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => onFilterChange(opt.key)}
              className={`inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-xl border text-xs font-semibold whitespace-nowrap shrink-0 transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] ${
                isActive
                  ? "bg-[var(--dashboard-primary)] text-white border-[var(--dashboard-primary)]"
                  : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border-subtle)] hover:border-[var(--dashboard-border-strong)] hover:text-[var(--dashboard-text-primary)]"
              }`}
            >
              <span>{opt.label}</span>
              <span
                className={`px-1.5 py-0.2 rounded-md text-[10px] tabular-nums ${
                  isActive
                    ? "bg-white/20 text-white"
                    : "bg-[var(--dashboard-card)] text-[var(--dashboard-text-muted)]"
                }`}
              >
                {count}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
