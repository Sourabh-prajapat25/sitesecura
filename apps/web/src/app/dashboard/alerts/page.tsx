"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertOctagon, AlertTriangle, BellRing, ShieldAlert } from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import { AlertsHeader } from "@/components/alerts/AlertsHeader";
import { AlertSeverityDistribution } from "@/components/alerts/AlertSeverityDistribution";
import { AlertsToolbar } from "@/components/alerts/AlertsToolbar";
import { AlertsPortfolio } from "@/components/alerts/AlertsPortfolio";
import { AlertDetailDrawer } from "@/components/alerts/AlertDetailDrawer";
import { DismissAlertModal } from "@/components/alerts/DismissAlertModal";
import { useAuth } from "@/components/auth/AuthProvider";
import { api } from "@/lib/api";
import { notifyAlertsChanged } from "@/lib/alerts";
import { canMutateWorkspaceResources, isWorkspaceViewer } from "@/lib/permissions";
import type {
  AlertDetailResponse,
  AlertOverviewResponse,
  AlertPortfolioItem,
} from "@/types";

const PAGE_SIZE = 20;

export default function AlertsPage() {
  const { user, profile, membershipRole, loading: authLoading } = useAuth();
  const isViewer = isWorkspaceViewer(profile, membershipRole);
  const canMutate = canMutateWorkspaceResources(profile, membershipRole);

  // Query state
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("active");
  const [severityFilter, setSeverityFilter] = useState<string>("");
  const [websiteFilter, setWebsiteFilter] = useState<string>("");
  const [sortBy, setSortBy] = useState<string>("newest");
  const [page, setPage] = useState<number>(1);

  // Data state
  const [overview, setOverview] = useState<AlertOverviewResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [actionBanner, setActionBanner] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);

  // Selection & mutations
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [mutatingIds, setMutatingIds] = useState<Record<string, boolean>>({});
  const [markingAllRead, setMarkingAllRead] = useState<boolean>(false);
  const [bulkMutating, setBulkMutating] = useState<boolean>(false);

  // Investigation drawer state
  const [drawerAlertId, setDrawerAlertId] = useState<string | null>(null);
  const [drawerDetail, setDrawerDetail] = useState<AlertDetailResponse | null>(null);
  const [drawerLoading, setDrawerLoading] = useState<boolean>(false);
  const [drawerError, setDrawerError] = useState<string | null>(null);

  // Dismiss confirmation modal state
  const [dismissTarget, setDismissTarget] = useState<{
    ids: string[];
    title?: string | null;
  } | null>(null);
  const [dismissSubmitting, setDismissSubmitting] = useState<boolean>(false);

  const overviewAbortRef = useRef<AbortController | null>(null);
  const detailAbortRef = useRef<AbortController | null>(null);

  // Debounce search query (300ms)
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchOverview = useCallback(
    async (isBackgroundRefresh = false) => {
      if (!user) return;

      overviewAbortRef.current?.abort();
      const controller = new AbortController();
      overviewAbortRef.current = controller;

      if (isBackgroundRefresh) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setError(null);

      try {
        const res = await api.getAlertsOverview(
          {
            search: debouncedSearch || undefined,
            status: statusFilter,
            severity: severityFilter || undefined,
            website_id: websiteFilter || undefined,
            sort: sortBy,
            page,
            page_size: PAGE_SIZE,
          },
          controller.signal
        );
        if (controller.signal.aborted) return;

        setOverview(res);
        // Prune selected IDs that are no longer on the current page
        const visibleSet = new Set(res.items.map((item) => item.id));
        setSelectedIds((prev) => prev.filter((id) => visibleSet.has(id)));
      } catch (err: unknown) {
        if ((err as { name?: string })?.name === "AbortError") return;
        const message =
          err instanceof Error && err.message
            ? err.message
            : "Failed to load security alerts.";
        setError(message);
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [user, debouncedSearch, statusFilter, severityFilter, websiteFilter, sortBy, page]
  );

  useEffect(() => {
    if (!authLoading && user) {
      void fetchOverview(false);
    }
    return () => {
      overviewAbortRef.current?.abort();
    };
  }, [authLoading, user, fetchOverview]);

  const fetchAlertDetail = useCallback(async (alertId: string) => {
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;

    setDrawerLoading(true);
    setDrawerError(null);

    try {
      const detail = await api.getAlertDetail(alertId, controller.signal);
      if (!controller.signal.aborted) {
        setDrawerDetail(detail);
      }
    } catch (err: unknown) {
      if ((err as { name?: string })?.name === "AbortError") return;
      setDrawerError(
        err instanceof Error && err.message
          ? err.message
          : "Failed to load alert details."
      );
    } finally {
      if (!controller.signal.aborted) {
        setDrawerLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    return () => {
      detailAbortRef.current?.abort();
    };
  }, []);

  const handleOpenInvestigate = (alert: AlertPortfolioItem) => {
    setDrawerAlertId(alert.id);
    setDrawerDetail(null);
    void fetchAlertDetail(alert.id);
  };

  const handleCloseDrawer = () => {
    detailAbortRef.current?.abort();
    setDrawerAlertId(null);
    setDrawerDetail(null);
    setDrawerError(null);
  };

  const handleUpdateStatus = async (alertId: string, nextStatus: "unread" | "read") => {
    if (!canMutate) return;
    setMutatingIds((prev) => ({ ...prev, [alertId]: true }));
    setActionBanner(null);

    try {
      await api.updateAlertStatus(alertId, nextStatus);
      notifyAlertsChanged();
      if (drawerAlertId === alertId) {
        setDrawerDetail((prev) => (prev ? { ...prev, status: nextStatus } : prev));
      }
      await fetchOverview(true);
    } catch (err: unknown) {
      setActionBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not update alert status.",
      });
    } finally {
      setMutatingIds((prev) => {
        const next = { ...prev };
        delete next[alertId];
        return next;
      });
    }
  };

  const handleMarkAllRead = async () => {
    if (!canMutate) return;
    setMarkingAllRead(true);
    setActionBanner(null);

    try {
      const res = await api.markAllAlertsRead();
      notifyAlertsChanged();
      if (drawerDetail && drawerDetail.status === "unread") {
        setDrawerDetail({ ...drawerDetail, status: "read" });
      }
      setActionBanner({
        type: "success",
        text: `Marked ${res.updated_count} unread ${res.updated_count === 1 ? "alert" : "alerts"} as read.`,
      });
      await fetchOverview(true);
    } catch (err: unknown) {
      setActionBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to mark all alerts as read.",
      });
    } finally {
      setMarkingAllRead(false);
    }
  };

  const handleBulkMarkRead = async () => {
    if (!canMutate || selectedIds.length === 0) return;
    setBulkMutating(true);
    setActionBanner(null);

    try {
      const res = await api.bulkUpdateAlertStatus(selectedIds, "read");
      notifyAlertsChanged();
      setSelectedIds([]);
      setActionBanner({
        type: "success",
        text: `Marked ${res.updated_count} selected ${res.updated_count === 1 ? "alert" : "alerts"} as read.`,
      });
      await fetchOverview(true);
    } catch (err: unknown) {
      setActionBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to update selected alerts.",
      });
    } finally {
      setBulkMutating(false);
    }
  };

  const handleConfirmDismiss = async () => {
    if (!canMutate || !dismissTarget || dismissTarget.ids.length === 0) return;
    setDismissSubmitting(true);
    setActionBanner(null);

    try {
      if (dismissTarget.ids.length === 1) {
        const targetId = dismissTarget.ids[0];
        await api.updateAlertStatus(targetId, "dismissed");
        if (drawerAlertId === targetId) {
          setDrawerDetail((prev) => (prev ? { ...prev, status: "dismissed" } : prev));
        }
        setActionBanner({ type: "success", text: "Alert dismissed from active queue." });
      } else {
        const res = await api.bulkUpdateAlertStatus(dismissTarget.ids, "dismissed");
        setSelectedIds([]);
        setActionBanner({
          type: "success",
          text: `Dismissed ${res.updated_count} ${res.updated_count === 1 ? "alert" : "alerts"} from active queue.`,
        });
      }
      notifyAlertsChanged();
      setDismissTarget(null);
      await fetchOverview(true);
    } catch (err: unknown) {
      setActionBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to dismiss alert.",
      });
    } finally {
      setDismissSubmitting(false);
    }
  };

  const summary = overview?.summary;
  const items = useMemo(() => overview?.items ?? [], [overview?.items]);
  const websites = useMemo(() => overview?.websites ?? [], [overview?.websites]);

  const hasActiveFilters = Boolean(
    searchInput.trim() ||
      statusFilter !== "active" ||
      severityFilter ||
      websiteFilter ||
      sortBy !== "newest"
  );

  const handleResetFilters = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("active");
    setSeverityFilter("");
    setWebsiteFilter("");
    setSortBy("newest");
    setPage(1);
  };

  const handleToggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleToggleSelectAllVisible = () => {
    const visibleIds = items.map((item) => item.id);
    if (visibleIds.length === 0) return;
    const allSelected = visibleIds.every((id) => selectedIds.includes(id));
    if (allSelected) {
      setSelectedIds([]);
    } else {
      setSelectedIds(visibleIds.slice(0, 50));
    }
  };

  const highAndWarningCount =
    (summary?.high_active_count ?? 0) + (summary?.medium_warning_active_count ?? 0);

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        <AlertsHeader
          totalActive={summary?.total_active ?? 0}
          unreadCount={summary?.unread_count ?? 0}
          canMutate={canMutate}
          refreshing={refreshing}
          markingAllRead={markingAllRead}
          onRefresh={() => void fetchOverview(true)}
          onMarkAllRead={() => void handleMarkAllRead()}
        />

        {isViewer && (
          <div className="rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] px-4 py-3 text-xs text-[var(--dashboard-text-secondary)]">
            You have read-only <span className="font-semibold text-[var(--dashboard-text-primary)]">Viewer</span> permissions in this workspace. You can inspect alerts and findings, while Owners, Admins, and Members can mark alerts read or dismiss them.
          </div>
        )}

        {actionBanner && (
          <div
            role="status"
            className={`rounded-xl border px-4 py-3 text-xs font-medium flex items-center justify-between gap-3 ${
              actionBanner.type === "error"
                ? "border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)]"
                : "border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)]"
            }`}
          >
            <span>{actionBanner.text}</span>
            <button
              type="button"
              onClick={() => setActionBanner(null)}
              className="underline text-[11px] shrink-0 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* 4 Summary Metric Cards */}
        <section
          aria-label="Alerts overview metrics"
          className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
        >
          <DashboardMetricCard
            title="Active Alerts"
            value={summary?.total_active ?? 0}
            statusLabel={
              (summary?.total_active ?? 0) > 0 ? "Needs review" : "Queue clear"
            }
            statusTone={(summary?.total_active ?? 0) > 0 ? "warning" : "success"}
            subtitle={`${summary?.dismissed_count ?? 0} dismissed archived`}
            icon={ShieldAlert}
            iconTone={(summary?.total_active ?? 0) > 0 ? "warning" : "success"}
            onClick={() => {
              setStatusFilter("active");
              setSeverityFilter("");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-active-alerts"
          />

          <DashboardMetricCard
            title="Critical Alerts"
            value={summary?.critical_active_count ?? 0}
            statusLabel={
              (summary?.critical_active_count ?? 0) > 0 ? "Urgent" : "None active"
            }
            statusTone={
              (summary?.critical_active_count ?? 0) > 0 ? "critical" : "success"
            }
            subtitle="Active critical-severity notifications"
            icon={AlertOctagon}
            iconTone={
              (summary?.critical_active_count ?? 0) > 0 ? "critical" : "success"
            }
            onClick={() => {
              setStatusFilter("active");
              setSeverityFilter("critical");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-critical-alerts"
          />

          <DashboardMetricCard
            title="Unread Alerts"
            value={summary?.unread_count ?? 0}
            statusLabel={
              (summary?.unread_count ?? 0) > 0 ? "Unacknowledged" : "Caught up"
            }
            statusTone={(summary?.unread_count ?? 0) > 0 ? "info" : "success"}
            subtitle={`${summary?.read_count ?? 0} read active alerts`}
            icon={BellRing}
            iconTone={(summary?.unread_count ?? 0) > 0 ? "primary" : "success"}
            onClick={() => {
              setStatusFilter("unread");
              setSeverityFilter("");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-unread-alerts"
          />

          <DashboardMetricCard
            title="High & Warning"
            value={highAndWarningCount}
            statusLabel={highAndWarningCount > 0 ? "Monitor closely" : "Clear"}
            statusTone={highAndWarningCount > 0 ? "warning" : "success"}
            subtitle={`${summary?.high_active_count ?? 0} high · ${summary?.medium_warning_active_count ?? 0} medium/warning`}
            icon={AlertTriangle}
            iconTone={highAndWarningCount > 0 ? "warning" : "success"}
            onClick={() => {
              setStatusFilter("active");
              setSeverityFilter("high");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-high-warning-alerts"
          />
        </section>

        <AlertSeverityDistribution
          summary={summary}
          selectedSeverity={severityFilter}
          onSelectSeverity={(nextSev) => {
            setStatusFilter("active");
            setSeverityFilter(nextSev);
            setPage(1);
          }}
          loading={loading && !summary}
        />

        <AlertsToolbar
          search={searchInput}
          onSearchChange={setSearchInput}
          statusFilter={statusFilter}
          onStatusChange={(nextStatus) => {
            setStatusFilter(nextStatus);
            setPage(1);
          }}
          severityFilter={severityFilter}
          onSeverityChange={(nextSeverity) => {
            setSeverityFilter(nextSeverity);
            setPage(1);
          }}
          websiteFilter={websiteFilter}
          onWebsiteChange={(nextWebsite) => {
            setWebsiteFilter(nextWebsite);
            setPage(1);
          }}
          sortBy={sortBy}
          onSortChange={(nextSort) => {
            setSortBy(nextSort);
            setPage(1);
          }}
          websites={websites}
          summary={summary}
          hasActiveFilters={hasActiveFilters}
          onResetFilters={handleResetFilters}
        />

        <AlertsPortfolio
          items={items}
          totalMatching={overview?.total_matching ?? 0}
          page={overview?.page ?? page}
          pageSize={overview?.page_size ?? PAGE_SIZE}
          totalPages={overview?.total_pages ?? 1}
          loading={loading}
          error={error}
          canMutate={canMutate}
          hasActiveFilters={hasActiveFilters}
          selectedIds={selectedIds}
          mutatingIds={mutatingIds}
          bulkMutating={bulkMutating}
          onToggleSelect={handleToggleSelect}
          onToggleSelectAllVisible={handleToggleSelectAllVisible}
          onClearSelection={() => setSelectedIds([])}
          onInvestigate={handleOpenInvestigate}
          onUpdateStatus={(id, nextStatus) => void handleUpdateStatus(id, nextStatus)}
          onRequestDismiss={(alert) =>
            setDismissTarget({ ids: [alert.id], title: alert.title })
          }
          onBulkMarkRead={() => void handleBulkMarkRead()}
          onBulkDismiss={() =>
            setDismissTarget({ ids: selectedIds.slice(0, 50), title: null })
          }
          onPageChange={(nextPage) => setPage(nextPage)}
          onRetry={() => void fetchOverview(false)}
          onResetFilters={handleResetFilters}
        />

        <AlertDetailDrawer
          open={drawerAlertId !== null}
          detail={drawerDetail}
          loading={drawerLoading}
          error={drawerError}
          canMutate={canMutate}
          mutating={drawerAlertId ? Boolean(mutatingIds[drawerAlertId]) : false}
          onClose={handleCloseDrawer}
          onRetry={() => {
            if (drawerAlertId) void fetchAlertDetail(drawerAlertId);
          }}
          onUpdateStatus={(id, nextStatus) => void handleUpdateStatus(id, nextStatus)}
          onRequestDismiss={() => {
            if (drawerDetail) {
              setDismissTarget({ ids: [drawerDetail.id], title: drawerDetail.title });
            }
          }}
        />

        <DismissAlertModal
          open={dismissTarget !== null}
          count={dismissTarget?.ids.length ?? 0}
          alertTitle={dismissTarget?.title}
          submitting={dismissSubmitting}
          onClose={() => {
            if (!dismissSubmitting) setDismissTarget(null);
          }}
          onConfirm={() => void handleConfirmDismiss()}
        />
      </div>
    </DashboardLayout>
  );
}
