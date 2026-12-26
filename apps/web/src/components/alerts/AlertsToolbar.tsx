"use client";

import React from "react";
import { RotateCcw, Search, X } from "lucide-react";
import type { AlertFilterWebsiteOption, AlertOverviewSummary } from "@/types";

export interface AlertsToolbarProps {
  search: string;
  onSearchChange: (val: string) => void;
  statusFilter: string;
  onStatusChange: (val: string) => void;
  severityFilter: string;
  onSeverityChange: (val: string) => void;
  websiteFilter: string;
  onWebsiteChange: (val: string) => void;
  sortBy: string;
  onSortChange: (val: string) => void;
  websites: AlertFilterWebsiteOption[];
  summary?: AlertOverviewSummary | null;
  hasActiveFilters: boolean;
  onResetFilters: () => void;
}

export function AlertsToolbar({
  search,
  onSearchChange,
  statusFilter,
  onStatusChange,
  severityFilter,
  onSeverityChange,
  websiteFilter,
  onWebsiteChange,
  sortBy,
  onSortChange,
  websites,
  summary,
  hasActiveFilters,
  onResetFilters,
}: AlertsToolbarProps) {
  const statusTabs: { value: string; label: string; count?: number }[] = [
    { value: "active", label: "Active", count: summary?.total_active },
    { value: "unread", label: "Unread", count: summary?.unread_count },
    { value: "read", label: "Read", count: summary?.read_count },
    { value: "dismissed", label: "Dismissed", count: summary?.dismissed_count },
    { value: "all", label: "All", count: summary?.total_all },
  ];

  return (
    <section
      aria-label="Alert filters and search"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 space-y-4 shadow-[var(--dashboard-shadow-sm)]"
    >
      {/* Status Tabs */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div
          role="tablist"
          aria-label="Filter alerts by status"
          className="flex flex-wrap items-center gap-1.5"
        >
          {statusTabs.map((tab) => {
            const active = statusFilter === tab.value;
            return (
              <button
                key={tab.value}
                type="button"
                role="tab"
                aria-selected={active}
                data-testid={`status-tab-${tab.value}`}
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
            data-testid="reset-alert-filters-btn"
            className="inline-flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Reset Filters</span>
          </button>
        )}
      </div>

      {/* Search & Dropdown Controls */}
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
            placeholder="Search alerts by title, domain, or issue..."
            aria-label="Search security alerts"
            data-testid="alerts-search-input"
            className="w-full h-10 pl-10 pr-9 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          />
          {search && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              aria-label="Clear search query"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded-md text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}
        </div>

        <div className="md:col-span-2">
          <select
            value={severityFilter}
            onChange={(e) => onSeverityChange(e.target.value)}
            aria-label="Filter by severity"
            data-testid="alerts-severity-select"
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          >
            <option value="">All Severities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium_warning">Medium / Warning</option>
            <option value="low">Low</option>
            <option value="info">Info</option>
          </select>
        </div>

        <div className="md:col-span-3">
          <select
            value={websiteFilter}
            onChange={(e) => onWebsiteChange(e.target.value)}
            aria-label="Filter by website"
            data-testid="alerts-website-select"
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
            value={sortBy}
            onChange={(e) => onSortChange(e.target.value)}
            aria-label="Sort alerts"
            data-testid="alerts-sort-select"
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
          >
            <option value="newest">Newest First</option>
            <option value="oldest">Oldest First</option>
            <option value="severity_desc">Highest Severity</option>
            <option value="severity_asc">Lowest Severity</option>
            <option value="website">Website Name</option>
          </select>
        </div>
      </div>
    </section>
  );
}
