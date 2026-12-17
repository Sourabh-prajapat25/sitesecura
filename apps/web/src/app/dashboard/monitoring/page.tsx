"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Activity, Calendar, CheckCircle2, PauseCircle } from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { UpgradeModal } from "@/components/UpgradeModal";
import { LockedFeaturePreview } from "@/components/LockedFeaturePreview";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import { RecentSecurityAlerts } from "@/components/dashboard/RecentSecurityAlerts";
import {
  DashboardLoadError,
  DashboardLoadErrorBanner,
  extractDashboardLoadError,
} from "@/components/dashboard/DashboardLoadErrorBanner";
import { MonitoringHeader } from "@/components/monitoring/MonitoringHeader";
import { MonitoringCoverage } from "@/components/monitoring/MonitoringCoverage";
import { MonitoringToolbar } from "@/components/monitoring/MonitoringToolbar";
import { MonitoringPortfolio } from "@/components/monitoring/MonitoringPortfolio";
import { MonitoringActivity } from "@/components/monitoring/MonitoringActivity";
import {
  ConfigureMonitoringModal,
  PauseMonitoringModal,
} from "@/components/monitoring/MonitoringModals";
import { useAuth } from "@/components/auth/AuthProvider";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import { canAccessMonitoring } from "@/lib/entitlements";
import { paginateWebsites } from "@/lib/websites";
import {
  filterAndSortMonitoredWebsites,
  getMonitoringFilterCounts,
  type MonitoringFilterKey,
  type MonitoringSortKey,
} from "@/lib/monitoring";
import type { MonitoringOverviewResponse, Website } from "@/types";

const PAGE_SIZE = 10;

const EMPTY_SUMMARY = {
  total_registered_websites: 0,
  total_monitored_configured: 0,
  monitoring_active: 0,
  monitoring_paused: 0,
  monitoring_failing: 0,
  not_enrolled: 0,
  upcoming_scheduled_scans: 0,
  coverage_percent: 0,
};

export default function MonitoringPage() {
  const { isAuthenticated, loading: authLoading, plan, profile } = useAuth();
  const { toast } = useToast();

  const [overview, setOverview] = useState<MonitoringOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadError, setLoadError] = useState<DashboardLoadError | null>(null);

  // Filter / Search / Sort / Pagination states
  const [searchQuery, setSearchQuery] = useState("");
  const [activeFilter, setActiveFilter] = useState<MonitoringFilterKey>("all");
  const [sortBy, setSortBy] = useState<MonitoringSortKey>("name");
  const [page, setPage] = useState(1);

  // Action & Modal states
  const [busyWebsiteId, setBusyWebsiteId] = useState<string | null>(null);
  const [configureOpen, setConfigureOpen] = useState(false);
  const [configureSite, setConfigureSite] = useState<Website | null>(null);
  const [pauseTarget, setPauseTarget] = useState<Website | null>(null);
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);

  const abortRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef(0);

  const loadOverview = useCallback(
    async (options?: { background?: boolean }) => {
      if (!isAuthenticated) return;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      const seq = ++requestSeqRef.current;

      if (options?.background) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setLoadError(null);

      try {
        const res = await api.getMonitoringOverview(controller.signal);
        if (controller.signal.aborted || requestSeqRef.current !== seq) {
          return;
        }
        setOverview(res);
      } catch (err: unknown) {
        if (
          controller.signal.aborted ||
          requestSeqRef.current !== seq ||
          (err instanceof Error && err.name === "AbortError")
        ) {
          return;
        }
        setLoadError(
          extractDashboardLoadError(err, "Failed to load continuous monitoring workspace.")
        );
      } finally {
        if (!controller.signal.aborted && requestSeqRef.current === seq) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [isAuthenticated]
  );

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      loadOverview();
    }
    return () => {
      abortRef.current?.abort();
    };
  }, [authLoading, isAuthenticated, loadOverview]);

  const effectivePlan = overview?.plan || plan;
  const monitoringAllowed = overview ? overview.monitoring_allowed : canAccessMonitoring(plan);
  const canMutate = (profile?.role || "").toLowerCase() !== "viewer";
  const websites = useMemo(() => overview?.websites ?? [], [overview]);
  const summary = overview?.summary ?? EMPTY_SUMMARY;
  const recentActivity = overview?.recent_activity ?? [];
  const monitoringAlerts = overview?.monitoring_alerts ?? [];

  const filterCounts = useMemo(() => getMonitoringFilterCounts(websites), [websites]);

  const filteredAndSorted = useMemo(
    () =>
      filterAndSortMonitoredWebsites(websites, {
        query: searchQuery,
        filter: activeFilter,
        sort: sortBy,
      }),
    [websites, searchQuery, activeFilter, sortBy]
  );

  const pagination = useMemo(
    () => paginateWebsites(filteredAndSorted, page, PAGE_SIZE),
    [filteredAndSorted, page]
  );

  useEffect(() => {
    if (page !== pagination.page) {
      setPage(pagination.page);
    }
  }, [page, pagination.page]);

  // Real Monitoring Operations
  const handleSaveSchedule = async (
    site: Website,
    frequency: "weekly" | "daily",
    mode: "enable" | "update"
  ) => {
    if (!monitoringAllowed) {
      setUpgradeModalOpen(true);
      return;
    }
    if (busyWebsiteId === site.id) return;
    setBusyWebsiteId(site.id);

    try {
      if (mode === "enable") {
        await api.enableWebsiteMonitoring(site.id, frequency);
        toast.success(
          "Monitoring Enabled",
          `Scheduled ${frequency} security scans for ${site.normalized_domain}.`
        );
      } else {
        await api.updateWebsiteMonitoring(site.id, { frequency });
        toast.success(
          "Schedule Updated",
          `Monitoring cadence updated to ${frequency} for ${site.normalized_domain}.`
        );
      }
      await loadOverview({ background: true });
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to save monitoring settings.";
      toast.error("Update Failed", msg);
      throw err;
    } finally {
      setBusyWebsiteId(null);
    }
  };

  const handleConfirmPause = async (site: Website) => {
    if (busyWebsiteId === site.id) return;
    setBusyWebsiteId(site.id);
    try {
      await api.updateWebsiteMonitoring(site.id, { is_active: false });
      toast.info(
        "Monitoring Paused",
        `Paused scheduled scans for ${site.normalized_domain}. Configuration and history were preserved.`
      );
      await loadOverview({ background: true });
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to pause monitoring.";
      toast.error("Pause Failed", msg);
      throw err;
    } finally {
      setBusyWebsiteId(null);
    }
  };

  const handleResume = async (site: Website) => {
    if (!monitoringAllowed) {
      setUpgradeModalOpen(true);
      return;
    }
    if (busyWebsiteId === site.id) return;
    setBusyWebsiteId(site.id);
    try {
      await api.updateWebsiteMonitoring(site.id, { is_active: true });
      toast.success(
        "Monitoring Resumed",
        `Resumed continuous scans for ${site.normalized_domain}.`
      );
      await loadOverview({ background: true });
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to resume monitoring.";
      toast.error("Resume Failed", msg);
    } finally {
      setBusyWebsiteId(null);
    }
  };

  const isErrorState = Boolean(loadError) && !loading && !overview;

  return (
    <DashboardLayout>
      <div className="space-y-6">
        <MonitoringHeader
          plan={effectivePlan}
          monitoringAllowed={monitoringAllowed}
          maxFrequency={overview?.max_frequency}
          usedWebsites={overview?.used_websites ?? websites.length}
          maxWebsites={overview?.max_websites ?? 1}
          hasWebsites={websites.length > 0}
          canMutate={canMutate}
          refreshing={refreshing}
          onRefresh={() => loadOverview({ background: Boolean(overview) })}
          onOpenConfigure={() => {
            setConfigureSite(null);
            setConfigureOpen(true);
          }}
          onOpenUpgrade={() => setUpgradeModalOpen(true)}
        />

        {loadError && !loading && (
          <DashboardLoadErrorBanner
            title="Unable to load monitoring workspace"
            error={loadError}
            onRetry={() => loadOverview()}
          />
        )}

        {!monitoringAllowed && !loading ? (
          <LockedFeaturePreview
            icon={Activity}
            badgeText="Basic+ Feature"
            title="Continuous Automated Monitoring"
            description="Schedule weekly or daily automated posture scans, track SSL certificate expiration thresholds, and receive change-detection alerts."
            ctaText="Upgrade Plan"
            onUpgrade={() => setUpgradeModalOpen(true)}
          >
            <div className="p-6 space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-4">
                  <span className="text-[11px] font-semibold uppercase text-[var(--dashboard-text-muted)]">
                    Registered Websites
                  </span>
                  <p className="text-xl font-bold text-[var(--dashboard-text-primary)] mt-1">
                    {summary.total_registered_websites}
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-4">
                  <span className="text-[11px] font-semibold uppercase text-[var(--dashboard-text-muted)]">
                    Active Schedules
                  </span>
                  <p className="text-xl font-bold text-[var(--dashboard-text-primary)] mt-1">
                    Requires Basic+
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-4">
                  <span className="text-[11px] font-semibold uppercase text-[var(--dashboard-text-muted)]">
                    Cadence
                  </span>
                  <p className="text-xl font-bold text-[var(--dashboard-text-primary)] mt-1">
                    Weekly / Daily
                  </p>
                </div>
                <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-4">
                  <span className="text-[11px] font-semibold uppercase text-[var(--dashboard-text-muted)]">
                    Alerts
                  </span>
                  <p className="text-xl font-bold text-[var(--dashboard-text-primary)] mt-1">
                    SSL &amp; Score Drift
                  </p>
                </div>
              </div>
            </div>
          </LockedFeaturePreview>
        ) : (
          <>
            {/* 4 Authoritative Summary Metric Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 sm:gap-5">
              <DashboardMetricCard
                testId="monitoring-metric-configured"
                title="Total Monitored Websites"
                value={summary.total_monitored_configured}
                subtitle={`${summary.total_registered_websites} registered · ${summary.not_enrolled} not enrolled`}
                icon={Activity}
                iconTone="primary"
                onClick={() => {
                  setActiveFilter("all");
                  setPage(1);
                }}
                loading={loading && !overview}
                error={isErrorState}
              />

              <DashboardMetricCard
                testId="monitoring-metric-active"
                title="Monitoring Active"
                value={summary.monitoring_active}
                statusLabel={
                  summary.monitoring_failing > 0
                    ? `${summary.monitoring_failing} failing`
                    : summary.monitoring_active > 0
                    ? "Running"
                    : "None"
                }
                statusTone={
                  summary.monitoring_failing > 0
                    ? "critical"
                    : summary.monitoring_active > 0
                    ? "success"
                    : "neutral"
                }
                subtitle="Actively scheduled configurations"
                icon={CheckCircle2}
                iconTone="success"
                onClick={() => {
                  setActiveFilter("active");
                  setPage(1);
                }}
                loading={loading && !overview}
                error={isErrorState}
              />

              <DashboardMetricCard
                testId="monitoring-metric-paused"
                title="Monitoring Paused"
                value={summary.monitoring_paused}
                statusLabel={summary.monitoring_paused > 0 ? "Paused" : "Clear"}
                statusTone={summary.monitoring_paused > 0 ? "warning" : "neutral"}
                subtitle="Configured schedules currently paused"
                icon={PauseCircle}
                iconTone="warning"
                onClick={() => {
                  setActiveFilter("paused");
                  setPage(1);
                }}
                loading={loading && !overview}
                error={isErrorState}
              />

              <DashboardMetricCard
                testId="monitoring-metric-upcoming"
                title="Upcoming Scheduled Scans"
                value={summary.upcoming_scheduled_scans}
                statusLabel={summary.upcoming_scheduled_scans > 0 ? "Scheduled" : "None queued"}
                statusTone={summary.upcoming_scheduled_scans > 0 ? "info" : "neutral"}
                subtitle="Active sites with future run timestamp"
                icon={Calendar}
                iconTone="purple"
                onClick={() => {
                  setSortBy("next_run");
                  setActiveFilter("active");
                  setPage(1);
                }}
                loading={loading && !overview}
                error={isErrorState}
              />
            </div>

            {/* Monitoring Coverage Overview */}
            <MonitoringCoverage
              summary={summary}
              monitoringAllowed={monitoringAllowed}
              loading={loading && !overview}
            />

            {/* Search, Filter & Sort Toolbar */}
            <MonitoringToolbar
              query={searchQuery}
              onQueryChange={(val) => {
                setSearchQuery(val);
                setPage(1);
              }}
              activeFilter={activeFilter}
              onFilterChange={(f) => {
                setActiveFilter(f);
                setPage(1);
              }}
              filterCounts={filterCounts}
              sortBy={sortBy}
              onSortChange={(s) => {
                setSortBy(s);
                setPage(1);
              }}
              visibleCount={filteredAndSorted.length}
              totalCount={websites.length}
            />

            {/* Monitored Websites Portfolio */}
            <MonitoringPortfolio
              totalWebsitesCount={websites.length}
              paginatedItems={pagination.items}
              filteredTotal={filteredAndSorted.length}
              page={pagination.page}
              totalPages={pagination.totalPages}
              startIndex={pagination.startIndex}
              endIndex={pagination.endIndex}
              loading={loading && !overview}
              error={isErrorState ? loadError : null}
              hasActiveFilters={Boolean(searchQuery.trim()) || activeFilter !== "all"}
              hasAnyMonitoringConfig={summary.total_monitored_configured > 0}
              monitoringAllowed={monitoringAllowed}
              canMutate={canMutate}
              busyWebsiteId={busyWebsiteId}
              onRetry={() => loadOverview()}
              onPageChange={setPage}
              onClearFilters={() => {
                setSearchQuery("");
                setActiveFilter("all");
                setSortBy("name");
                setPage(1);
              }}
              onEnable={(site) => {
                setConfigureSite(site);
                setConfigureOpen(true);
              }}
              onPause={(site) => setPauseTarget(site)}
              onResume={handleResume}
              onConfigureFrequency={(site) => {
                setConfigureSite(site);
                setConfigureOpen(true);
              }}
              onOpenConfigureHeader={() => {
                setConfigureSite(null);
                setConfigureOpen(true);
              }}
            />

            {/* Recent Monitoring Activity & Active Security Alerts */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
              <div className="lg:col-span-7 min-w-0">
                <MonitoringActivity
                  events={recentActivity}
                  loading={loading && !overview}
                  error={isErrorState ? loadError : null}
                  onRetry={() => loadOverview()}
                />
              </div>

              <div className="lg:col-span-5 min-w-0">
                <RecentSecurityAlerts
                  alerts={monitoringAlerts}
                  loading={loading && !overview}
                  error={isErrorState ? loadError : null}
                  onRetry={() => loadOverview()}
                />
              </div>
            </div>
          </>
        )}
      </div>

      <ConfigureMonitoringModal
        isOpen={configureOpen}
        websites={websites}
        targetSite={configureSite}
        maxFrequency={overview?.max_frequency}
        onClose={() => {
          setConfigureOpen(false);
          setConfigureSite(null);
        }}
        onSave={handleSaveSchedule}
        onOpenUpgrade={() => {
          setConfigureOpen(false);
          setUpgradeModalOpen(true);
        }}
      />

      <PauseMonitoringModal
        site={pauseTarget}
        onClose={() => setPauseTarget(null)}
        onConfirmPause={handleConfirmPause}
      />

      <UpgradeModal
        isOpen={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        contextType="monitoring"
        featureName="Continuous Automated Monitoring"
        currentPlan={effectivePlan}
      />
    </DashboardLayout>
  );
}
