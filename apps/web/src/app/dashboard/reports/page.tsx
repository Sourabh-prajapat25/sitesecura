"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Calendar, FileCheck2, FileText, Globe } from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import { UpgradeModal } from "@/components/UpgradeModal";
import { ReportsHeader } from "@/components/reports/ReportsHeader";
import { ReportsToolbar } from "@/components/reports/ReportsToolbar";
import { ReportsPortfolio } from "@/components/reports/ReportsPortfolio";
import { ReportDetailDrawer } from "@/components/reports/ReportDetailDrawer";
import { ReportGenerationModal } from "@/components/reports/ReportGenerationModal";
import { useAuth } from "@/components/auth/AuthProvider";
import { api } from "@/lib/api";
import { canDownloadPdf } from "@/lib/entitlements";
import { canMutateWorkspaceResources, isWorkspaceViewer } from "@/lib/permissions";
import type {
  ReportDetailResponse,
  ReportPortfolioItem,
  ReportsOverviewResponse,
} from "@/types";

const PAGE_SIZE = 15;

export default function ReportsPage() {
  const { user, profile, plan, membershipRole, loading: authLoading } = useAuth();
  const isViewer = isWorkspaceViewer(profile, membershipRole);
  const canMutate = canMutateWorkspaceResources(profile, membershipRole);

  // Query state
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [dateRange, setDateRange] = useState("all");
  const [websiteFilter, setWebsiteFilter] = useState("");
  const [sortBy, setSortBy] = useState("newest");
  const [page, setPage] = useState(1);

  // Data state
  const [overview, setOverview] = useState<ReportsOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [banner, setBanner] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Downloading & generation
  const [downloadingIds, setDownloadingIds] = useState<Record<string, boolean>>({});
  const [generateOpen, setGenerateOpen] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [generateError, setGenerateError] = useState<string | null>(null);
  const [upgradeOpen, setUpgradeOpen] = useState(false);

  // Detail drawer state
  const [drawerReportId, setDrawerReportId] = useState<string | null>(null);
  const [drawerDetail, setDrawerDetail] = useState<ReportDetailResponse | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [drawerError, setDrawerError] = useState<string | null>(null);

  const overviewAbortRef = useRef<AbortController | null>(null);
  const detailAbortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      const next = searchInput.trim();
      setDebouncedSearch((prev) => {
        if (prev !== next) setPage(1);
        return next;
      });
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchOverview = useCallback(
    async (isBackgroundRefresh = false) => {
      if (!user) return;

      overviewAbortRef.current?.abort();
      const controller = new AbortController();
      overviewAbortRef.current = controller;

      if (isBackgroundRefresh) setRefreshing(true);
      else setLoading(true);
      setError(null);

      try {
        const res = await api.getReportsOverview(
          {
            search: debouncedSearch || undefined,
            status: statusFilter,
            date_range: dateRange,
            website_id: websiteFilter || undefined,
            sort: sortBy,
            page,
            page_size: PAGE_SIZE,
          },
          controller.signal
        );
        if (!controller.signal.aborted) {
          setOverview(res);
        }
      } catch (err: unknown) {
        if ((err as { name?: string })?.name === "AbortError") return;
        setError(
          err instanceof Error && err.message ? err.message : "Failed to load security reports."
        );
      } finally {
        if (!controller.signal.aborted) {
          setLoading(false);
          setRefreshing(false);
        }
      }
    },
    [user, debouncedSearch, statusFilter, dateRange, websiteFilter, sortBy, page]
  );

  useEffect(() => {
    if (!authLoading && user) {
      void fetchOverview(false);
    }
    return () => {
      overviewAbortRef.current?.abort();
    };
  }, [authLoading, user, fetchOverview]);

  const fetchReportDetail = useCallback(async (reportId: string) => {
    detailAbortRef.current?.abort();
    const controller = new AbortController();
    detailAbortRef.current = controller;

    setDrawerLoading(true);
    setDrawerError(null);

    try {
      const detail = await api.getReportDetail(reportId, controller.signal);
      if (!controller.signal.aborted) {
        setDrawerDetail(detail);
      }
    } catch (err: unknown) {
      if ((err as { name?: string })?.name === "AbortError") return;
      setDrawerError(
        err instanceof Error && err.message ? err.message : "Failed to load report details."
      );
    } finally {
      if (!controller.signal.aborted) {
        setDrawerLoading(false);
      }
    }
  }, []);

  // Support deep link ?reportId=... from Alert Investigation Drawer (Part 4.1)
  useEffect(() => {
    if (typeof window === "undefined" || authLoading || !user) return;
    const params = new URLSearchParams(window.location.search);
    const deepReportId = params.get("reportId");
    if (deepReportId) {
      setDrawerReportId(deepReportId);
      void fetchReportDetail(deepReportId);
    }
  }, [authLoading, user, fetchReportDetail]);

  useEffect(() => {
    return () => {
      detailAbortRef.current?.abort();
    };
  }, []);

  const canDownloadFullPdf = overview?.can_download_full_pdf ?? canDownloadPdf(plan);
  const effectivePlan = overview?.plan || plan || "free";

  const handleDownloadPdf = async (report: {
    id: string;
    website_domain?: string | null;
    report_number: string;
  }) => {
    if (!canDownloadFullPdf) {
      setUpgradeOpen(true);
      return;
    }
    if (downloadingIds[report.id]) return;

    setDownloadingIds((prev) => ({ ...prev, [report.id]: true }));
    setBanner(null);
    try {
      await api.downloadReportPdf(report.id, report.website_domain || undefined);
      setBanner({
        type: "success",
        text: `Downloaded PDF for ${report.report_number}.`,
      });
      await fetchOverview(true);
      if (drawerReportId === report.id) {
        void fetchReportDetail(report.id);
      }
    } catch (err: unknown) {
      setBanner({
        type: "error",
        text: err instanceof Error && err.message ? err.message : "Failed to download PDF report.",
      });
    } finally {
      setDownloadingIds((prev) => {
        const next = { ...prev };
        delete next[report.id];
        return next;
      });
    }
  };

  const handleGenerateReport = async (scanId: string) => {
    if (!canMutate) return;
    setGenerating(true);
    setGenerateError(null);
    setBanner(null);

    try {
      const created = await api.generateReport(scanId);
      setGenerateOpen(false);
      setBanner({
        type: "success",
        text: `Compiled PDF report ${created.report_number} successfully.`,
      });
      await fetchOverview(true);
    } catch (err: unknown) {
      setGenerateError(
        err instanceof Error && err.message ? err.message : "Could not generate report."
      );
    } finally {
      setGenerating(false);
    }
  };

  const summary = overview?.summary;
  const items = useMemo(() => overview?.items ?? [], [overview?.items]);
  const websites = useMemo(() => overview?.websites ?? [], [overview?.websites]);
  const eligibleScans = useMemo(
    () => overview?.eligible_scans ?? [],
    [overview?.eligible_scans]
  );

  const hasActiveFilters = Boolean(
    searchInput.trim() ||
      statusFilter !== "all" ||
      dateRange !== "all" ||
      websiteFilter ||
      sortBy !== "newest"
  );

  const handleResetFilters = () => {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("all");
    setDateRange("all");
    setWebsiteFilter("");
    setSortBy("newest");
    setPage(1);
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        <ReportsHeader
          plan={effectivePlan}
          canDownloadFullPdf={canDownloadFullPdf}
          whiteLabelEnabled={overview?.white_label_enabled ?? false}
          totalReports={summary?.total_reports ?? 0}
          canMutate={canMutate}
          refreshing={refreshing}
          onRefresh={() => void fetchOverview(true)}
          onOpenGenerate={() => {
            setGenerateError(null);
            setGenerateOpen(true);
          }}
          onRequestUpgrade={() => setUpgradeOpen(true)}
        />

        {isViewer && (
          <div className="rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] px-4 py-3 text-xs text-[var(--dashboard-text-secondary)]">
            You have read-only <span className="font-semibold text-[var(--dashboard-text-primary)]">Viewer</span> permissions. You can browse reports and export authorized PDFs, while Owners, Admins, and Members can compile new reports from scans.
          </div>
        )}

        {banner && (
          <div
            role="status"
            className={`rounded-xl border px-4 py-3 text-xs font-medium flex items-center justify-between gap-3 ${
              banner.type === "error"
                ? "border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)]"
                : "border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)]"
            }`}
          >
            <span>{banner.text}</span>
            <button
              type="button"
              onClick={() => setBanner(null)}
              className="underline text-[11px] shrink-0 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* 4 Truthful Summary Metrics */}
        <section
          aria-label="Reports overview metrics"
          className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4"
        >
          <DashboardMetricCard
            title="Total Reports"
            value={summary?.total_reports ?? 0}
            statusLabel={(summary?.total_reports ?? 0) > 0 ? "Tracked" : "None yet"}
            statusTone={(summary?.total_reports ?? 0) > 0 ? "info" : "neutral"}
            subtitle="Report records in this workspace"
            icon={FileText}
            iconTone="primary"
            onClick={() => {
              setStatusFilter("all");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-total-reports"
          />

          <DashboardMetricCard
            title="Generated This Month"
            value={summary?.reports_this_month ?? 0}
            statusLabel="UTC Calendar Month"
            statusTone="info"
            subtitle="Compiled during current month"
            icon={Calendar}
            iconTone="primary"
            onClick={() => {
              setDateRange("30d");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-reports-month"
          />

          <DashboardMetricCard
            title="Available Downloads"
            value={summary?.available_downloads ?? 0}
            statusLabel={
              (summary?.available_downloads ?? 0) > 0 ? "Verified PDF" : "None ready"
            }
            statusTone={(summary?.available_downloads ?? 0) > 0 ? "success" : "warning"}
            subtitle="Validated PDF files ready for export"
            icon={FileCheck2}
            iconTone={(summary?.available_downloads ?? 0) > 0 ? "success" : "warning"}
            onClick={() => {
              setStatusFilter("available");
              setPage(1);
            }}
            loading={loading && !summary}
            testId="metric-available-downloads"
          />

          <DashboardMetricCard
            title="Websites With Reports"
            value={summary?.websites_with_reports ?? 0}
            statusLabel="Coverage"
            statusTone="info"
            subtitle="Distinct domains with report history"
            icon={Globe}
            iconTone="primary"
            loading={loading && !summary}
            testId="metric-websites-with-reports"
          />
        </section>

        <ReportsToolbar
          search={searchInput}
          onSearchChange={setSearchInput}
          statusFilter={statusFilter}
          onStatusChange={(next) => {
            setStatusFilter(next);
            setPage(1);
          }}
          dateRange={dateRange}
          onDateRangeChange={(next) => {
            setDateRange(next);
            setPage(1);
          }}
          websiteFilter={websiteFilter}
          onWebsiteChange={(next) => {
            setWebsiteFilter(next);
            setPage(1);
          }}
          sortBy={sortBy}
          onSortChange={(next) => {
            setSortBy(next);
            setPage(1);
          }}
          websites={websites}
          summary={summary}
          hasActiveFilters={hasActiveFilters}
          onResetFilters={handleResetFilters}
        />

        <ReportsPortfolio
          items={items}
          totalMatching={overview?.total_matching ?? 0}
          page={overview?.page ?? page}
          pageSize={overview?.page_size ?? PAGE_SIZE}
          totalPages={overview?.total_pages ?? 1}
          loading={loading}
          error={error}
          canDownloadFullPdf={canDownloadFullPdf}
          canMutate={canMutate}
          hasActiveFilters={hasActiveFilters}
          downloadingIds={downloadingIds}
          onInspect={(rep: ReportPortfolioItem) => {
            setDrawerReportId(rep.id);
            setDrawerDetail(null);
            void fetchReportDetail(rep.id);
          }}
          onDownloadPdf={(rep) => void handleDownloadPdf(rep)}
          onRequestUpgrade={() => setUpgradeOpen(true)}
          onOpenGenerate={() => {
            setGenerateError(null);
            setGenerateOpen(true);
          }}
          onPageChange={(nextPage) => setPage(nextPage)}
          onRetry={() => void fetchOverview(false)}
          onResetFilters={handleResetFilters}
        />

        <ReportDetailDrawer
          open={drawerReportId !== null}
          detail={drawerDetail}
          loading={drawerLoading}
          error={drawerError}
          canDownloadFullPdf={canDownloadFullPdf}
          downloading={drawerReportId ? Boolean(downloadingIds[drawerReportId]) : false}
          onClose={() => {
            detailAbortRef.current?.abort();
            setDrawerReportId(null);
            setDrawerDetail(null);
            setDrawerError(null);
          }}
          onRetry={() => {
            if (drawerReportId) void fetchReportDetail(drawerReportId);
          }}
          onDownloadPdf={(detail) => void handleDownloadPdf(detail)}
          onRequestUpgrade={() => setUpgradeOpen(true)}
        />

        <ReportGenerationModal
          open={generateOpen}
          eligibleScans={eligibleScans}
          submitting={generating}
          error={generateError}
          onClose={() => {
            if (!generating) setGenerateOpen(false);
          }}
          onGenerate={(scanId) => void handleGenerateReport(scanId)}
        />

        <UpgradeModal
          isOpen={upgradeOpen}
          onClose={() => setUpgradeOpen(false)}
          contextType="pdf"
          currentPlan={effectivePlan}
        />
      </div>
    </DashboardLayout>
  );
}
