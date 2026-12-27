"use client";

import React from "react";
import { ArrowUpDown, Search, X } from "lucide-react";
import type { WebsiteFilterKey, WebsiteSortKey } from "@/lib/websites";

export interface WebsitesToolbarProps {
  query: string;
  onQueryChange: (val: string) => void;
  activeFilter: WebsiteFilterKey;
  onFilterChange: (filter: WebsiteFilterKey) => void;
  filterCounts: Record<WebsiteFilterKey, number>;
  sortBy: WebsiteSortKey;
  onSortChange: (sort: WebsiteSortKey) => void;
  visibleCount: number;
  totalCount: number;
}

const FILTER_OPTIONS: Array<{ key: WebsiteFilterKey; label: string }> = [
  { key: "all", label: "All Websites" },
  { key: "secure", label: "Secure" },
  { key: "needs_attention", label: "Needs Attention" },
  { key: "critical", label: "Critical" },
  { key: "monitoring_active", label: "Monitoring Active" },
  { key: "monitoring_paused", label: "Monitoring Paused" },
  { key: "not_scanned", label: "Not Scanned" },
];

const SORT_OPTIONS: Array<{ key: WebsiteSortKey; label: string }> = [
  { key: "recent", label: "Recently Added" },
  { key: "last_scanned", label: "Last Scanned" },
  { key: "highest_score", label: "Highest Score" },
  { key: "lowest_score", label: "Lowest Score" },
  { key: "domain", label: "Domain Name" },
];

export function WebsitesToolbar({
  query,
  onQueryChange,
  activeFilter,
  onFilterChange,
  filterCounts,
  sortBy,
  onSortChange,
  visibleCount,
  totalCount,
}: WebsitesToolbarProps) {
  return (
    <section
      aria-label="Search, filter, and sort websites"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 shadow-[var(--dashboard-shadow-sm)] space-y-3.5"
    >
      {/* Top Row: Search + Sort + Result Count */}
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
            placeholder="Search websites or domains..."
            aria-label="Search websites or domains"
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
            <label htmlFor="website-sort-select" className="sr-only">
              Sort websites
            </label>
            <select
              id="website-sort-select"
              value={sortBy}
              onChange={(e) => onSortChange(e.target.value as WebsiteSortKey)}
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

      {/* Filter Pills Row (horizontally scrollable on narrow mobile, wrapped on desktop) */}
      <div
        role="tablist"
        aria-label="Website status filters"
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
