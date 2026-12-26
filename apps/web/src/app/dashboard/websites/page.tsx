"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Activity, AlertTriangle, Clock, Globe } from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { useAuth } from "@/components/auth/AuthProvider";
import { useToast } from "@/components/ui/Toast";
import { UpgradeModal, UpgradeContextType } from "@/components/UpgradeModal";
import { BulkImportModal } from "@/components/dashboard/BulkImportModal";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import {
  DashboardLoadError,
  extractDashboardLoadError,
} from "@/components/dashboard/DashboardLoadErrorBanner";
import { WebsitesHeader } from "@/components/websites/WebsitesHeader";
import { WebsitesToolbar } from "@/components/websites/WebsitesToolbar";
import { WebsitePortfolioList } from "@/components/websites/WebsitePortfolioList";
import {
  AddWebsiteModal,
  EditWebsiteModal,
  RemoveWebsiteModal,
  RunScanModal,
} from "@/components/websites/WebsiteModals";
import { api } from "@/lib/api";
import { canAccessMonitoring } from "@/lib/entitlements";
import { canManageWorkspace, canMutateWorkspaceResources } from "@/lib/permissions";
import {
  computeWebsitePortfolioStats,
  filterAndSortWebsites,
  getWebsiteFilterCounts,
  isWebsiteMonitoringActive,
  paginateWebsites,
  type WebsiteFilterKey,
  type WebsiteSortKey,
} from "@/lib/websites";
import type { SubscriptionInfo, Website } from "@/types";

const PAGE_SIZE = 10;

export default function WebsitesPage() {
  const { isAuthenticated, loading: authLoading, plan, profile, membershipRole } = useAuth();
  const { toast } = useToast();

  const [websites, setWebsites] = useState<Website[]>([]);
  const [billingInfo, setBillingInfo] = useState<SubscriptionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<DashboardLoadError | null>(null);

  // Filter / Search / Sort / Pagination states
  const [searchQuery, setSearchQuery] = useState("");
  const [activeFilter, setActiveFilter] = useState<WebsiteFilterKey>("all");
  const [sortBy, setSortBy] = useState<WebsiteSortKey>("recent");
  const [page, setPage] = useState(1);

  // Action & Modal states
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [isRunScanModalOpen, setIsRunScanModalOpen] = useState(false);
  const [isImportModalOpen, setIsImportModalOpen] = useState(false);
  const [editingSite, setEditingSite] = useState<Website | null>(null);
  const [removingSite, setRemovingSite] = useState<Website | null>(null);
  const [upgradeContext, setUpgradeContext] = useState<UpgradeContextType>("bulk_import");
  const [isUpgradeModalOpen, setIsUpgradeModalOpen] = useState(false);
  const [exportingCsv, setExportingCsv] = useState(false);
  const [scanningId, setScanningId] = useState<string | null>(null);
  const [monitoringBusyId, setMonitoringBusyId] = useState<string | null>(null);

  const effectivePlan = billingInfo?.plan || plan;
  const isBulkAllowed =
    effectivePlan === "pro" || effectivePlan === "agency" || effectivePlan === "admin";
  const monitoringEntitled = canAccessMonitoring(effectivePlan);

  const canCreate = canMutateWorkspaceResources(profile, membershipRole);
  const canScan = canMutateWorkspaceResources(profile, membershipRole);
  const canEdit = canMutateWorkspaceResources(profile, membershipRole);
  const canDelete = canManageWorkspace(profile, membershipRole);

  const loadPortfolio = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const [sitesRes, billingRes] = await Promise.allSettled([
        api.getWebsites(),
        api.getBilling(),
      ]);

      if (sitesRes.status === "fulfilled") {
        setWebsites(sitesRes.value);
      } else {
        setWebsites([]);
        setLoadError(
          extractDashboardLoadError(sitesRes.reason, "Failed to load registered websites.")
        );
      }

      if (billingRes.status === "fulfilled") {
        setBillingInfo(billingRes.value);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      loadPortfolio();
    }
  }, [authLoading, isAuthenticated, loadPortfolio]);

  // Derived stats, filter counts, sorted list, and page slice
  const stats = useMemo(() => computeWebsitePortfolioStats(websites), [websites]);
  const filterCounts = useMemo(() => getWebsiteFilterCounts(websites), [websites]);

  const filteredAndSorted = useMemo(
    () =>
      filterAndSortWebsites(websites, {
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

  const hasAnyCompletedScan = useMemo(
    () =>
      websites.some(
        (w) =>
          Boolean(w.last_scan_id) &&
          w.last_scan_score !== null &&
          w.last_scan_score !== undefined
      ),
    [websites]
  );

  const openUpgrade = (ctx: UpgradeContextType) => {
    setUpgradeContext(ctx);
    setIsUpgradeModalOpen(true);
  };

  // Real Operations
  const handleAddWebsiteSubmit = async (payload: {
    domain: string;
    name?: string;
    monitoring_enabled: boolean;
  }) => {
    const site = await api.createWebsite(payload);
    try {
      await api.triggerWebsiteScan(site.id);
      toast.success(
        "Website Registered & Scan Queued",
        `${site.normalized_domain} added and initial security scan queued.`
      );
    } catch {
      toast.warning(
        "Website Added (Scan Deferred)",
        `${site.normalized_domain} was saved, but initial scan could not be queued.`
      );
    }
    setIsAddModalOpen(false);
    await loadPortfolio();
  };

  const handleRunScan = async (site: Website) => {
    if (scanningId === site.id) return;
    setScanningId(site.id);
    toast.info("Queueing Scan", `Submitting ${site.normalized_domain} to scanner queue...`);
    try {
      await api.triggerWebsiteScan(site.id);
      toast.success(
        "Scan Queued",
        `Security assessment queued for ${site.normalized_domain}. Results appear once completed.`
      );
      await loadPortfolio();
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to queue security scan.";
      toast.error("Scan Not Started", msg);
    } finally {
      setScanningId(null);
    }
  };

  const handleToggleMonitoring = async (site: Website) => {
    if (!monitoringEntitled) {
      openUpgrade("monitoring");
      return;
    }
    if (monitoringBusyId === site.id) return;
    setMonitoringBusyId(site.id);
    const active = isWebsiteMonitoringActive(site);
    try {
      if (active) {
        await api.disableWebsiteMonitoring(site.id);
        toast.info(
          "Monitoring Paused",
          `Automated continuous scans paused for ${site.normalized_domain}.`
        );
      } else {
        await api.enableWebsiteMonitoring(site.id, "weekly");
        toast.success(
          "Monitoring Activated",
          `Continuous weekly monitoring enabled for ${site.normalized_domain}.`
        );
      }
      await loadPortfolio();
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to update monitoring.";
      toast.error("Monitoring Update Failed", msg);
    } finally {
      setMonitoringBusyId(null);
    }
  };

  const handleEditSave = async (siteId: string, name: string) => {
    await api.updateWebsite(siteId, { name });
    toast.success("Website Updated", "Website label saved.");
    await loadPortfolio();
  };

  const handleConfirmRemove = async (site: Website) => {
    try {
      await api.deleteWebsite(site.id);
      toast.success("Website Removed", `${site.normalized_domain} deleted from organization.`);
      await loadPortfolio();
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to delete website.";
      toast.error("Removal Failed", msg);
      throw err;
    }
  };

  const handleOpenImport = () => {
    if (!isBulkAllowed) {
      openUpgrade("bulk_import");
      toast.warning(
        "Pro & Agency Feature",
        "Bulk CSV website import requires a Pro or Agency plan."
      );
      return;
    }
    setIsImportModalOpen(true);
  };

  const handleExportCsv = async () => {
    if (!isBulkAllowed) {
      openUpgrade("bulk_import");
      toast.warning(
        "Pro & Agency Feature",
        "Portfolio CSV export requires a Pro or Agency plan."
      );
      return;
    }
    setExportingCsv(true);
    try {
      const blob = await api.exportWebsitesCsv();
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `sitesecura-websites-${new Date().toISOString().slice(0, 10)}.csv`;
      document.body.appendChild(link);
      link.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(link);
      toast.success("Portfolio Exported", "CSV downloaded to your device.");
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Failed to export CSV.";
      toast.error("Export Failed", msg);
    } finally {
      setExportingCsv(false);
    }
  };

  const isErrorState = Boolean(loadError) && !loading;

  return (
    <DashboardLayout>
      <div className="space-y-6">
        {/* Header + Real Quota + Actions */}
        <WebsitesHeader
          totalWebsites={websites.length}
          maxWebsites={billingInfo?.max_websites ?? null}
          usedWebsites={billingInfo?.used_websites ?? null}
          planName={effectivePlan}
          isBulkAllowed={isBulkAllowed}
          canCreate={canCreate}
          canScan={canScan}
          exportingCsv={exportingCsv}
          onAddWebsite={() => setIsAddModalOpen(true)}
          onOpenRunScan={() => setIsRunScanModalOpen(true)}
          onOpenImport={handleOpenImport}
          onExportCsv={handleExportCsv}
          onOpenUpgrade={() => openUpgrade("general")}
        />

        {/* Summary Metrics Row (4 explicit cards matching Phase 3A visual tokens) */}
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 sm:gap-5">
          <DashboardMetricCard
            testId="websites-metric-total"
            title="Total Websites"
            value={stats.total}
            subtitle={
              billingInfo && billingInfo.max_websites < 9999
                ? `${billingInfo.used_websites} of ${billingInfo.max_websites} plan limit`
                : "Registered organization targets"
            }
            icon={Globe}
            iconTone="primary"
            onClick={() => {
              setActiveFilter("all");
              setPage(1);
            }}
            loading={loading}
            error={isErrorState}
          />

          <DashboardMetricCard
            testId="websites-metric-monitoring"
            title="Monitoring Active"
            value={stats.monitoringActive}
            statusLabel={stats.monitoringActive > 0 ? "Active" : "Paused"}
            statusTone={stats.monitoringActive > 0 ? "success" : "neutral"}
            subtitle={
              monitoringEntitled
                ? `${stats.total - stats.monitoringActive} paused or manual`
                : "Upgrade to Basic+ to enable"
            }
            icon={Activity}
            iconTone="success"
            onClick={() => {
              setActiveFilter("monitoring_active");
              setPage(1);
            }}
            loading={loading}
            error={isErrorState}
          />

          <DashboardMetricCard
            testId="websites-metric-attention"
            title="Needs Attention"
            value={stats.needsAttention}
            statusLabel={stats.needsAttention > 0 ? "Review" : "Healthy"}
            statusTone={stats.needsAttention > 0 ? "warning" : "success"}
            subtitle="Sites with warnings or critical findings"
            icon={AlertTriangle}
            iconTone={stats.needsAttention > 0 ? "critical" : "primary"}
            onClick={() => {
              if (filterCounts.needs_attention > 0) setActiveFilter("needs_attention");
              else if (filterCounts.critical > 0) setActiveFilter("critical");
              else setActiveFilter("all");
              setPage(1);
            }}
            loading={loading}
            error={isErrorState}
          />

          <DashboardMetricCard
            testId="websites-metric-unscanned"
            title="Not Scanned"
            value={stats.notScanned}
            statusLabel={stats.notScanned > 0 ? "Pending Scan" : "Complete"}
            statusTone={stats.notScanned > 0 ? "info" : "success"}
            subtitle="Awaiting baseline completed scan"
            icon={Clock}
            iconTone="purple"
            onClick={() => {
              setActiveFilter("not_scanned");
              setPage(1);
            }}
            loading={loading}
            error={isErrorState}
          />
        </div>

        {/* Search + Filters + Sorting Toolbar */}
        <WebsitesToolbar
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

        {/* Website List (Responsive Table + Mobile Card Stack + Pagination) */}
        <WebsitePortfolioList
          totalRegistered={websites.length}
          allWebsitesCount={websites.length}
          paginatedItems={pagination.items}
          filteredTotal={filteredAndSorted.length}
          page={pagination.page}
          totalPages={pagination.totalPages}
          startIndex={pagination.startIndex}
          endIndex={pagination.endIndex}
          loading={loading}
          error={isErrorState ? loadError : null}
          hasActiveFilters={Boolean(searchQuery.trim()) || activeFilter !== "all"}
          hasAnyCompletedScan={hasAnyCompletedScan}
          monitoringEntitled={monitoringEntitled}
          canCreate={canCreate}
          canScan={canScan}
          canEdit={canEdit}
          canDelete={canDelete}
          scanningId={scanningId}
          monitoringBusyId={monitoringBusyId}
          onRetry={loadPortfolio}
          onPageChange={setPage}
          onClearFilters={() => {
            setSearchQuery("");
            setActiveFilter("all");
            setSortBy("recent");
            setPage(1);
          }}
          onAddWebsite={() => setIsAddModalOpen(true)}
          onOpenRunScan={() => setIsRunScanModalOpen(true)}
          onRunScan={handleRunScan}
          onToggleMonitoring={handleToggleMonitoring}
          onEditWebsite={setEditingSite}
          onRemoveWebsite={setRemovingSite}
        />
      </div>

      {/* Modals */}
      <AddWebsiteModal
        isOpen={isAddModalOpen}
        plan={effectivePlan}
        onClose={() => setIsAddModalOpen(false)}
        onSubmit={handleAddWebsiteSubmit}
        onOpenUpgradeMonitoring={() => {
          setIsAddModalOpen(false);
          openUpgrade("monitoring");
        }}
      />

      <EditWebsiteModal
        site={editingSite}
        onClose={() => setEditingSite(null)}
        onSave={handleEditSave}
      />

      <RemoveWebsiteModal
        site={removingSite}
        onClose={() => setRemovingSite(null)}
        onConfirmRemove={handleConfirmRemove}
      />

      <RunScanModal
        isOpen={isRunScanModalOpen}
        websites={websites}
        onClose={() => setIsRunScanModalOpen(false)}
        onTriggerScan={handleRunScan}
      />

      <BulkImportModal
        isOpen={isImportModalOpen}
        onClose={() => setIsImportModalOpen(false)}
        onSuccess={() => {
          loadPortfolio();
          toast.success(
            "Websites Imported",
            "Portfolio refreshed with newly registered domains."
          );
        }}
      />

      <UpgradeModal
        isOpen={isUpgradeModalOpen}
        onClose={() => setIsUpgradeModalOpen(false)}
        contextType={upgradeContext}
        currentPlan={effectivePlan}
      />
    </DashboardLayout>
  );
}
