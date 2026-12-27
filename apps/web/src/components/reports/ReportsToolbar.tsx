"use client";

import React from "react";
import { RotateCcw, Search, X } from "lucide-react";
import type { ReportWebsiteOption, ReportsOverviewSummary } from "@/types";

export interface ReportsToolbarProps {
  search: string;
  onSearchChange: (val: string) => void;
  statusFilter: string;
  onStatusChange: (val: string) => void;
  dateRange: string;
  onDateRangeChange: (val: string) => void;
  websiteFilter: string;
  onWebsiteChange: (val: string) => void;
  sortBy: string;
  onSortChange: (val: string) => void;
  websites: ReportWebsiteOption[];
  summary?: ReportsOverviewSummary | null;
  hasActiveFilters: boolean;
  onResetFilters: () => void;
}

export function ReportsToolbar({
  search,
  onSearchChange,
  statusFilter,
  onStatusChange,
  dateRange,
  onDateRangeChange,
  websiteFilter,
  onWebsiteChange,
  sortBy,
  onSortChange,
  websites,
  summary,
  hasActiveFilters,
  onResetFilters,
}: ReportsToolbarProps) {
  const missingCount = Math.max(
    0,
    (summary?.total_reports ?? 0) - (summary?.available_downloads ?? 0)
  );

  const tabs = [
    { value: "all", label: "All Reports", count: summary?.total_reports },
    { value: "available", label: "PDF Ready", count: summary?.available_downloads },
    { value: "missing_artifact", label: "Artifact Missing", count: missingCount },
  ];

  return (
    <section
      aria-label="Report filters and search"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 space-y-4 shadow-[var(--dashboard-shadow-sm)]"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="tablist" aria-label="Filter reports by status" className="flex flex-wrap items-center gap-1.5">
          {tabs.map((tab) => {
            const active = statusFilter === tab.value;
            return (
              <button
                key={tab.value}
                type="button"
                role="tab"
                aria-selected={active}
                data-testid={`report-status-tab-${tab.value}`}
                onClick={() => onStatusChange(tab.value)}
                className={`inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] ${
                  active
                    ? "bg-[var(--dashboard-primary)] text-white border-[var(--dashboard-primary)]"
                    : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)]"
                }`}
              >
                <span>{tab.label}</span>
                {typeof tab.count === "number" && (
                  <span
                    className={`px-1.5 py-0.5 rounded-md text-[11px] tabular-nums ${
                      active
                        ? "bg-white/20 text-white"
                        : "bg-[var(--dashboard-card)] text-[var(--dashboard-text-muted)]"
                    }`}
                  >
                    {tab.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>

        {hasActiveFilters && (
          <button
            type="button"
            onClick={onResetFilters}
            data-testid="reset-report-filters-btn"
            className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reset Filters</span>
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
        <div className="md:col-span-5 relative">
          <Search
            className="w-4 h-4 text-[var(--dashboard-text-muted)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search by domain, website, or report ID..."
            aria-label="Search security reports"
            data-testid="reports-search-input"
            className="w-full h-10 pl-10 pr-9 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          />
          {search && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              aria-label="Clear report search"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded-md text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        <div className="md:col-span-3">
          <select
            value={websiteFilter}
            onChange={(e) => onWebsiteChange(e.target.value)}
            aria-label="Filter reports by website"
            data-testid="reports-website-select"
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          >
            <option value="">All Websites</option>
            {websites.map((site) => (
              <option key={site.id} value={site.id}>
                {site.normalized_domain || site.name}
              </option>
            ))}
          </select>
        </div>

        <div className="md:col-span-2">
          <select
            value={dateRange}
            onChange={(e) => onDateRangeChange(e.target.value)}
            aria-label="Filter reports by date range"
            data-testid="reports-daterange-select"
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          >
            <option value="all">All Dates</option>
            <option value="7d">Last 7 Days</option>
            <option value="30d">Last 30 Days</option>
            <option value="90d">Last 90 Days</option>
          </select>
        </div>

        <div className="md:col-span-2">
          <select
            value={sortBy}
            onChange={(e) => onSortChange(e.target.value)}
            aria-label="Sort reports"
            data-testid="reports-sort-select"
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          >
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="website">Website Name</option>
            <option value="score_desc">Highest Score</option>
            <option value="score_asc">Lowest Score</option>
          </select>
        </div>
      </div>
    </section>
  );
}
