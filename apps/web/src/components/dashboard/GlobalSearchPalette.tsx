"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bell,
  FileText,
  Globe,
  LayoutDashboard,
  Loader2,
  Search,
  Settings,
  ShieldAlert,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  resolveSearchIssueDestination,
  resolveSearchReportDestination,
} from "@/lib/alerts";
import type { GlobalSearchResponse } from "@/types";

export interface GlobalSearchPaletteProps {
  open: boolean;
  onClose: () => void;
}

interface FlattenedPaletteItem {
  id: string;
  href: string;
  group: "quick" | "websites" | "reports" | "issues";
  label: string;
}

const QUICK_DESTINATIONS: FlattenedPaletteItem[] = [
  { id: "quick-overview", href: "/dashboard", group: "quick", label: "Security Overview" },
  { id: "quick-websites", href: "/dashboard/websites", group: "quick", label: "Monitored Websites" },
  { id: "quick-reports", href: "/dashboard/reports", group: "quick", label: "Security Reports" },
  { id: "quick-alerts", href: "/dashboard/alerts", group: "quick", label: "Notifications & Alerts" },
  { id: "quick-monitoring", href: "/dashboard/monitoring", group: "quick", label: "Continuous Monitoring" },
  { id: "quick-settings", href: "/dashboard/settings", group: "quick", label: "Workspace Settings" },
];

const QUICK_ICON_MAP: Record<string, React.ComponentType<{ className?: string }>> = {
  "quick-overview": LayoutDashboard,
  "quick-websites": Globe,
  "quick-reports": FileText,
  "quick-alerts": Bell,
  "quick-monitoring": Activity,
  "quick-settings": Settings,
};

function getRiskPillStyle(risk?: string | null): string {
  const r = (risk || "").toLowerCase();
  if (r === "critical" || r === "high" || r === "fail" || r === "failed") {
    return "bg-[var(--dashboard-critical)]/15 text-[var(--dashboard-critical)] border-[var(--dashboard-critical)]/30";
  }
  if (r === "medium" || r === "warning") {
    return "bg-[var(--dashboard-warning)]/15 text-[var(--dashboard-warning)] border-[var(--dashboard-warning)]/30";
  }
  if (r === "low" || r === "pass" || r === "safe") {
    return "bg-[var(--dashboard-success)]/15 text-[var(--dashboard-success)] border-[var(--dashboard-success)]/30";
  }
  return "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]";
}

export function GlobalSearchPalette({ open, onClose }: GlobalSearchPaletteProps) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GlobalSearchResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activeIndex, setActiveIndex] = useState(0);
  const [retryCounter, setRetryCounter] = useState(0);

  const dialogRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);
  const requestSeqRef = useRef(0);

  // Restore focus cleanly and lock background scroll while open
  useEffect(() => {
    if (!open) {
      return;
    }

    previousFocusRef.current =
      document.activeElement instanceof HTMLElement ? document.activeElement : null;

    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const focusTimer = window.setTimeout(() => {
      inputRef.current?.focus();
    }, 10);

    return () => {
      window.clearTimeout(focusTimer);
      document.body.style.overflow = prevOverflow;
      previousFocusRef.current?.focus?.();
    };
  }, [open]);

  // Reset transient query/results smoothly on close
  useEffect(() => {
    if (!open) {
      requestSeqRef.current += 1;
      setQuery("");
      setResults(null);
      setLoading(false);
      setError(null);
      setActiveIndex(0);
    }
  }, [open]);

  // Debounced search with AbortController + stale response rejection
  useEffect(() => {
    if (!open) return;

    const trimmed = query.trim();
    if (!trimmed) {
      requestSeqRef.current += 1;
      setResults(null);
      setLoading(false);
      setError(null);
      setActiveIndex(0);
      return;
    }

    const controller = new AbortController();
    const currentSeq = ++requestSeqRef.current;
    setLoading(true);
    setError(null);

    const debounceTimer = window.setTimeout(async () => {
      try {
        const data = await api.searchDashboard(trimmed, 5, controller.signal);
        if (controller.signal.aborted || requestSeqRef.current !== currentSeq) {
          return;
        }
        setResults(data);
        setActiveIndex(0);
      } catch (err: unknown) {
        if (
          controller.signal.aborted ||
          requestSeqRef.current !== currentSeq ||
          (err instanceof Error && err.name === "AbortError")
        ) {
          return;
        }
        const message =
          err instanceof Error && err.message
            ? err.message
            : "Search is temporarily unavailable. Please try again.";
        setError(message);
        setResults(null);
      } finally {
        if (!controller.signal.aborted && requestSeqRef.current === currentSeq) {
          setLoading(false);
        }
      }
    }, 280);

    return () => {
      window.clearTimeout(debounceTimer);
      controller.abort();
    };
  }, [open, query, retryCounter]);

  const trimmedQuery = query.trim();

  const flattenedItems = useMemo<FlattenedPaletteItem[]>(() => {
    if (!trimmedQuery) {
      return QUICK_DESTINATIONS;
    }
    if (!results) return [];

    const items: FlattenedPaletteItem[] = [];
    for (const site of results.websites) {
      items.push({
        id: `website-${site.id}`,
        href: `/dashboard/websites/${site.id}`,
        group: "websites",
        label: site.domain || site.name,
      });
    }
    for (const report of results.reports) {
      items.push({
        id: `report-${report.scan_id}`,
        href: resolveSearchReportDestination(report),
        group: "reports",
        label: `${report.domain} ${report.report_number || ""}`.trim(),
      });
    }
    for (const issue of results.issues) {
      items.push({
        id: `issue-${issue.check_id}`,
        href: resolveSearchIssueDestination(issue),
        group: "issues",
        label: issue.title,
      });
    }
    return items;
  }, [trimmedQuery, results]);

  const navigateTo = (href: string) => {
    onClose();
    router.push(href);
  };

  // Dialog keyboard navigation + Tab focus trap
  const handleDialogKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      onClose();
      return;
    }

    if (e.key === "ArrowDown" && flattenedItems.length > 0) {
      e.preventDefault();
      setActiveIndex((prev) => (prev + 1) % flattenedItems.length);
      return;
    }

    if (e.key === "ArrowUp" && flattenedItems.length > 0) {
      e.preventDefault();
      setActiveIndex((prev) => (prev - 1 + flattenedItems.length) % flattenedItems.length);
      return;
    }

    if (e.key === "Enter" && flattenedItems.length > 0) {
      const targetEl = e.target as HTMLElement | null;
      // Let explicit links/buttons handle their own Enter click cleanly unless input is focused
      if (targetEl === inputRef.current) {
        const selected = flattenedItems[activeIndex];
        if (selected) {
          e.preventDefault();
          navigateTo(selected.href);
        }
      }
      return;
    }

    if (e.key === "Tab" && dialogRef.current) {
      const focusable = Array.from(
        dialogRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), [tabindex]:not([tabindex="-1"])'
        )
      ).filter((el) => el.offsetParent !== null);

      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];

      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };

  if (!open) return null;

  const hasAnyResults =
    Boolean(results) &&
    ((results?.websites.length ?? 0) > 0 ||
      (results?.reports.length ?? 0) > 0 ||
      (results?.issues.length ?? 0) > 0);

  const indexMap = new Map<string, number>();
  flattenedItems.forEach((item, idx) => indexMap.set(item.id, idx));

  const activeItem = flattenedItems[activeIndex];

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center p-2 sm:p-4 sm:pt-[10vh]"
      role="presentation"
      onClick={onClose}
    >
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
        aria-hidden="true"
      />

      {/* Dialog container */}
      <div
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-label="Search websites, scan reports, and security issues"
        onClick={(e) => e.stopPropagation()}
        onKeyDown={handleDialogKeyDown}
        className="relative z-10 w-full max-w-2xl max-h-[85dvh] flex flex-col overflow-hidden rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)]"
      >
        {/* Search Input Header */}
        <div className="flex items-center gap-3 px-4 py-3 border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card)]">
          {loading ? (
            <Loader2
              className="w-4 h-4 shrink-0 text-[var(--dashboard-cyan)] animate-spin"
              aria-hidden="true"
            />
          ) : (
            <Search
              className="w-4 h-4 shrink-0 text-[var(--dashboard-text-muted)]"
              aria-hidden="true"
            />
          )}

          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search websites, scan reports, or security issues..."
            aria-label="Search dashboard"
            aria-controls="dashboard-search-results"
            aria-activedescendant={activeItem ? `palette-item-${activeItem.id}` : undefined}
            className="flex-1 min-w-0 bg-transparent text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] outline-none"
          />

          {query && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                inputRef.current?.focus();
              }}
              aria-label="Clear search query"
              className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
            >
              <X className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
          )}

          <button
            type="button"
            onClick={onClose}
            aria-label="Close search dialog"
            className="inline-flex items-center rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] px-2 py-1 text-[11px] font-medium text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] transition-colors cursor-pointer"
          >
            ESC
          </button>
        </div>

        {/* Results / Quick Destinations Body */}
        <div
          id="dashboard-search-results"
          role="listbox"
          className="flex-1 overflow-y-auto overscroll-contain p-2.5 sm:p-3 space-y-4"
        >
          {!trimmedQuery ? (
            <div>
              <p className="px-2.5 pb-2 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--dashboard-text-muted)]">
                Quick Navigation
              </p>
              <div className="space-y-1">
                {QUICK_DESTINATIONS.map((item) => {
                  const idx = indexMap.get(item.id) ?? -1;
                  const isActive = idx === activeIndex;
                  const Icon = QUICK_ICON_MAP[item.id] || ArrowRight;
                  return (
                    <button
                      key={item.id}
                      id={`palette-item-${item.id}`}
                      type="button"
                      role="option"
                      aria-selected={isActive}
                      onMouseEnter={() => setActiveIndex(idx)}
                      onClick={() => navigateTo(item.href)}
                      className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-left text-sm transition-colors cursor-pointer ${
                        isActive
                          ? "bg-[var(--dashboard-card-hover)] text-[var(--dashboard-text-primary)] ring-1 ring-[var(--dashboard-border-strong)]"
                          : "text-[var(--dashboard-text-secondary)] hover:bg-[var(--dashboard-card-hover)] hover:text-[var(--dashboard-text-primary)]"
                      }`}
                    >
                      <span className="flex items-center gap-3 min-w-0">
                        <Icon className="w-4 h-4 shrink-0 text-[var(--dashboard-cyan)]" />
                        <span className="font-medium truncate">{item.label}</span>
                      </span>
                      <ArrowRight
                        className="w-3.5 h-3.5 shrink-0 text-[var(--dashboard-text-muted)]"
                        aria-hidden="true"
                      />
                    </button>
                  );
                })}
              </div>
            </div>
          ) : error ? (
            <div className="rounded-xl border border-[var(--dashboard-critical)]/30 bg-[var(--dashboard-critical)]/10 p-4 text-center space-y-2.5">
              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                Could not complete search
              </p>
              <p className="text-xs text-[var(--dashboard-text-secondary)] break-words">{error}</p>
              <button
                type="button"
                onClick={() => setRetryCounter((c) => c + 1)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--dashboard-primary)] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[var(--dashboard-primary-hover)] transition-colors cursor-pointer"
              >
                Retry search
              </button>
            </div>
          ) : loading && !results ? (
            <div className="py-10 text-center space-y-2">
              <Loader2 className="w-5 h-5 mx-auto text-[var(--dashboard-cyan)] animate-spin" />
              <p className="text-xs text-[var(--dashboard-text-muted)]">
                Searching workspace websites, reports, and issues...
              </p>
            </div>
          ) : !hasAnyResults ? (
            <div className="py-10 px-4 text-center space-y-2">
              <Search className="w-6 h-6 mx-auto text-[var(--dashboard-text-muted)]" />
              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                No matches for &ldquo;{trimmedQuery}&rdquo;
              </p>
              <p className="text-xs text-[var(--dashboard-text-muted)]">
                Try a domain name, website label, report number, or security check like SSL or CSP.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              {results && results.websites.length > 0 && (
                <div>
                  <p className="px-2.5 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--dashboard-text-muted)]">
                    Websites
                  </p>
                  <div className="space-y-1">
                    {results.websites.map((site) => {
                      const itemId = `website-${site.id}`;
                      const idx = indexMap.get(itemId) ?? -1;
                      const isActive = idx === activeIndex;
                      return (
                        <button
                          key={site.id}
                          id={`palette-item-${itemId}`}
                          type="button"
                          role="option"
                          aria-selected={isActive}
                          onMouseEnter={() => setActiveIndex(idx)}
                          onClick={() => navigateTo(`/dashboard/websites/${site.id}`)}
                          className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-left transition-colors cursor-pointer ${
                            isActive
                              ? "bg-[var(--dashboard-card-hover)] ring-1 ring-[var(--dashboard-border-strong)]"
                              : "hover:bg-[var(--dashboard-card-hover)]"
                          }`}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-primary)]/12 text-[var(--dashboard-cyan)] flex items-center justify-center shrink-0">
                              <Globe className="w-4 h-4" />
                            </div>
                            <div className="min-w-0">
                              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                                {site.name || site.normalized_domain}
                              </p>
                              <p className="text-xs text-[var(--dashboard-text-muted)] truncate">
                                {site.normalized_domain}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            {typeof site.last_scan_score === "number" && (
                              <span
                                className={`px-2 py-0.5 rounded-md border text-[11px] font-semibold tabular-nums ${getRiskPillStyle(
                                  site.last_scan_risk
                                )}`}
                              >
                                {site.last_scan_score}/100
                              </span>
                            )}
                            <ArrowRight className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {results && results.reports.length > 0 && (
                <div>
                  <p className="px-2.5 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--dashboard-text-muted)]">
                    Scan Reports
                  </p>
                  <div className="space-y-1">
                    {results.reports.map((report) => {
                      const itemId = `report-${report.scan_id}`;
                      const idx = indexMap.get(itemId) ?? -1;
                      const isActive = idx === activeIndex;
                      const href = resolveSearchReportDestination(report);
                      return (
                        <button
                          key={report.scan_id}
                          id={`palette-item-${itemId}`}
                          type="button"
                          role="option"
                          aria-selected={isActive}
                          onMouseEnter={() => setActiveIndex(idx)}
                          onClick={() => navigateTo(href)}
                          className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-left transition-colors cursor-pointer ${
                            isActive
                              ? "bg-[var(--dashboard-card-hover)] ring-1 ring-[var(--dashboard-border-strong)]"
                              : "hover:bg-[var(--dashboard-card-hover)]"
                          }`}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-info)]/12 text-[var(--dashboard-info)] flex items-center justify-center shrink-0">
                              <FileText className="w-4 h-4" />
                            </div>
                            <div className="min-w-0">
                              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                                {report.domain}
                              </p>
                              <p className="text-xs text-[var(--dashboard-text-muted)] truncate">
                                {report.report_number ? `${report.report_number} · ` : ""}
                                {report.scan_type === "deep" ? "Deep Scan" : "Security Scan"} ·{" "}
                                {new Date(report.created_at).toLocaleDateString()}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            {typeof report.score === "number" && (
                              <span
                                className={`px-2 py-0.5 rounded-md border text-[11px] font-semibold tabular-nums ${getRiskPillStyle(
                                  report.risk_level
                                )}`}
                              >
                                {report.score} pts
                              </span>
                            )}
                            <ArrowRight className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              {results && results.issues.length > 0 && (
                <div>
                  <p className="px-2.5 pb-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-[var(--dashboard-text-muted)]">
                    Security Issues
                  </p>
                  <div className="space-y-1">
                    {results.issues.map((issue) => {
                      const itemId = `issue-${issue.check_id}`;
                      const idx = indexMap.get(itemId) ?? -1;
                      const isActive = idx === activeIndex;
                      const href = resolveSearchIssueDestination(issue);
                      return (
                        <button
                          key={issue.check_id}
                          id={`palette-item-${itemId}`}
                          type="button"
                          role="option"
                          aria-selected={isActive}
                          onMouseEnter={() => setActiveIndex(idx)}
                          onClick={() => navigateTo(href)}
                          className={`w-full flex items-center justify-between gap-3 px-3 py-2.5 rounded-xl text-left transition-colors cursor-pointer ${
                            isActive
                              ? "bg-[var(--dashboard-card-hover)] ring-1 ring-[var(--dashboard-border-strong)]"
                              : "hover:bg-[var(--dashboard-card-hover)]"
                          }`}
                        >
                          <div className="flex items-center gap-3 min-w-0">
                            <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-warning)]/12 text-[var(--dashboard-warning)] flex items-center justify-center shrink-0">
                              {issue.severity === "critical" || issue.severity === "high" ? (
                                <ShieldAlert className="w-4 h-4 text-[var(--dashboard-critical)]" />
                              ) : (
                                <AlertTriangle className="w-4 h-4 text-[var(--dashboard-warning)]" />
                              )}
                            </div>
                            <div className="min-w-0">
                              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                                {issue.title}
                              </p>
                              <p className="text-xs text-[var(--dashboard-text-muted)] truncate">
                                {issue.domain} · {issue.check_type.toUpperCase()}
                              </p>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <span
                              className={`px-2 py-0.5 rounded-md border text-[11px] font-semibold capitalize ${getRiskPillStyle(
                                issue.severity
                              )}`}
                            >
                              {issue.severity}
                            </span>
                            <ArrowRight className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" />
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Keyboard Footer Hint */}
        <div className="hidden sm:flex items-center justify-between gap-4 px-4 py-2 border-t border-[var(--dashboard-border)] bg-[var(--dashboard-card)] text-[11px] text-[var(--dashboard-text-muted)]">
          <div className="flex items-center gap-3">
            <span>
              <kbd className="px-1.5 py-0.5 rounded border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] font-mono">
                ↑↓
              </kbd>{" "}
              Navigate
            </span>
            <span>
              <kbd className="px-1.5 py-0.5 rounded border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] font-mono">
                ↵
              </kbd>{" "}
              Open
            </span>
            <span>
              <kbd className="px-1.5 py-0.5 rounded border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] font-mono">
                Esc
              </kbd>{" "}
              Close
            </span>
          </div>
          <span>Tenant-scoped workspace search</span>
        </div>
      </div>
    </div>
  );
}
