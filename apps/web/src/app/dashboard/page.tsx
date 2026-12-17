"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { Clock, Globe, Shield, ShieldAlert } from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { useAuth } from "@/components/auth/AuthProvider";
import { useToast } from "@/components/ui/Toast";
import { UpgradeModal, UpgradeContextType } from "@/components/UpgradeModal";
import {
  DashboardLoadError,
  DashboardLoadErrorBanner,
  extractDashboardLoadError,
} from "@/components/dashboard/DashboardLoadErrorBanner";
import { DashboardOverviewHeader } from "@/components/dashboard/DashboardOverviewHeader";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import { SecurityPostureTrend } from "@/components/dashboard/SecurityPostureTrend";
import { SecurityHealthWidget } from "@/components/dashboard/SecurityHealthWidget";
import { RecentSecurityAlerts } from "@/components/dashboard/RecentSecurityAlerts";
import { ProtectedWebsitesWidget } from "@/components/dashboard/ProtectedWebsitesWidget";
import { DashboardQuickActions } from "@/components/dashboard/DashboardQuickActions";
import { api } from "@/lib/api";
import { getCriticalCardDestination, getSslCardDestination } from "@/lib/overview";
import type { DashboardOverviewResponse } from "@/types";

export default function DashboardOverviewPage() {
  const { isAuthenticated, loading: authLoading, plan } = useAuth();
  const { toast } = useToast();

  const [selectedDays, setSelectedDays] = useState<7 | 30 | 90>(30);
  const [overview, setOverview] = useState<DashboardOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<DashboardLoadError | null>(null);
  const [addingDomain, setAddingDomain] = useState(false);
  const [upgradeContext, setUpgradeContext] = useState<UpgradeContextType>("general");
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);

  const quickDomainInputRef = useRef<HTMLInputElement>(null);
  const requestSeqRef = useRef(0);
  const abortRef = useRef<AbortController | null>(null);

  const loadOverview = useCallback(
    async (days: 7 | 30 | 90) => {
      if (!isAuthenticated) return;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      const seq = ++requestSeqRef.current;

      setLoading(true);
      setLoadError(null);

      try {
        const res = await api.getDashboardOverview(days, controller.signal);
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
          extractDashboardLoadError(err, "Unable to load security overview metrics.")
        );
      } finally {
        if (!controller.signal.aborted && requestSeqRef.current === seq) {
          setLoading(false);
        }
      }
    },
    [isAuthenticated]
  );

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      loadOverview(selectedDays);
    }
    return () => {
      abortRef.current?.abort();
    };
  }, [authLoading, isAuthenticated, selectedDays, loadOverview]);

  const handleAddDomain = async (domain: string): Promise<boolean> => {
    setAddingDomain(true);
    try {
      const site = await api.createWebsite({ domain });
      await api.triggerWebsiteScan(site.id);
      toast.success(
        "Website Registered & Scan Queued",
        `${site.normalized_domain || domain} was added and queued for assessment.`
      );
      await loadOverview(selectedDays);
      return true;
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message
          ? err.message
          : "Unable to register domain and start scan.";
      toast.error("Domain Registration Failed", msg);
      return false;
    } finally {
      setAddingDomain(false);
    }
  };

  const focusQuickDomainInput = () => {
    quickDomainInputRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
    quickDomainInputRef.current?.focus();
  };

  const openUpgrade = (ctx: UpgradeContextType) => {
    setUpgradeContext(ctx);
    setUpgradeModalOpen(true);
  };

  const effectivePlan = overview?.plan || plan;
  const retentionDays = overview?.retention_days ?? (effectivePlan === "free" ? 7 : 30);
  const kpis = overview?.kpis;
  const health = overview?.health ?? {
    secure: 0,
    warnings: 0,
    critical: 0,
    total_evaluated: 0,
    evaluated_websites_count: 0,
    locked_findings_excluded: 0,
  };
  const websites = overview?.websites ?? [];
  const recentAlerts = overview?.recent_alerts ?? [];
  const trendPoints = overview?.trend_points ?? [];

  const isErrorState = Boolean(loadError) && !loading && !overview;

  const avgScore = kpis?.average_score ?? null;
  const avgScoreTone: "success" | "warning" | "critical" | "neutral" =
    avgScore === null
      ? "neutral"
      : avgScore >= 80
      ? "success"
      : avgScore >= 60
      ? "warning"
      : "critical";

  const criticalCount = kpis?.active_critical_issues_count ?? 0;
  const sslAlertCount = kpis?.ssl_expiring_alerts_count ?? 0;

  return (
    <DashboardLayout>
      <div className="space-y-6">
        {/* Section 1: Page Header + Add Domain / Add Website */}
        <DashboardOverviewHeader
          onAddDomain={handleAddDomain}
          addingDomain={addingDomain}
          quickInputRef={quickDomainInputRef}
        />

        {/* Workspace Error Banner */}
        {loadError && !loading && (
          <DashboardLoadErrorBanner
            title="Unable to load live security overview"
            error={loadError}
            onRetry={() => loadOverview(selectedDays)}
          />
        )}

        {/* Section 2: 4 Real KPI Metric Cards */}
        <div
          data-tour="overview-kpis"
          className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 sm:gap-5"
        >
          <DashboardMetricCard
            testId="kpi-average-score"
            title="Average Posture Score"
            value={avgScore}
            denominator="/ 100"
            statusLabel={
              avgScore !== null
                ? kpis?.score_status_label || (avgScore >= 80 ? "Good" : avgScore >= 60 ? "Moderate" : "At Risk")
                : websites.length > 0
                ? "Unscanned"
                : null
            }
            statusTone={avgScoreTone}
            subtitle={
              avgScore !== null && kpis
                ? `Across ${kpis.scored_websites_count} assessed ${
                    kpis.scored_websites_count === 1 ? "domain" : "domains"
                  }`
                : websites.length > 0
                ? "Run a scan to score registered domains"
                : "Add a website to compute posture score"
            }
            icon={Shield}
            iconTone="primary"
            href={
              avgScore !== null
                ? "/dashboard/reports"
                : websites.length > 0
                ? `/dashboard/websites/${websites[0].id}`
                : undefined
            }
            onClick={avgScore === null && websites.length === 0 ? focusQuickDomainInput : undefined}
            loading={loading && !overview}
            error={isErrorState}
          />

          <DashboardMetricCard
            testId="kpi-protected-websites"
            title="Protected Websites"
            value={kpis ? kpis.registered_websites_count : 0}
            statusLabel={
              kpis && kpis.monitored_websites_count > 0
                ? `${kpis.monitored_websites_count} monitored`
                : "Manual only"
            }
            statusTone={kpis && kpis.monitored_websites_count > 0 ? "success" : "neutral"}
            subtitle={
              kpis
                ? kpis.verified_websites_count > 0
                  ? `${kpis.monitored_websites_count} active monitoring · ${kpis.verified_websites_count} verified`
                  : `${kpis.monitored_websites_count} active monitoring`
                : "Loading monitoring state"
            }
            icon={Globe}
            iconTone="success"
            href="/dashboard/websites"
            loading={loading && !overview}
            error={isErrorState}
          />

          <DashboardMetricCard
            testId="kpi-critical-issues"
            title="Active Critical Issues"
            value={criticalCount}
            statusLabel={criticalCount > 0 ? "Action Needed" : "Clear"}
            statusTone={criticalCount > 0 ? "critical" : "success"}
            subtitle={
              criticalCount > 0 && kpis
                ? `Across ${kpis.affected_critical_websites_count} ${
                    kpis.affected_critical_websites_count === 1 ? "website" : "websites"
                  }${kpis.locked_findings_hidden ? " (unlocked tier view)" : ""}`
                : kpis?.locked_findings_hidden
                ? "Zero unlocked critical issues"
                : "Zero active critical findings"
            }
            icon={ShieldAlert}
            iconTone={criticalCount > 0 ? "critical" : "primary"}
            href={kpis ? getCriticalCardDestination(kpis) : "/dashboard/reports"}
            loading={loading && !overview}
            error={isErrorState}
          />

          <DashboardMetricCard
            testId="kpi-ssl-alerts"
            title="SSL Expiration Alerts"
            value={sslAlertCount}
            statusLabel={sslAlertCount > 0 ? "Expiring" : "Healthy"}
            statusTone={sslAlertCount > 0 ? "warning" : "success"}
            subtitle={
              kpis?.nearest_ssl_days_remaining !== null &&
              kpis?.nearest_ssl_days_remaining !== undefined
                ? `Nearest expiry: ${kpis.nearest_ssl_days_remaining}d · ${sslAlertCount} active ${
                    sslAlertCount === 1 ? "alert" : "alerts"
                  }`
                : sslAlertCount > 0
                ? `${kpis?.ssl_expiring_websites_count || sslAlertCount} certificate renewal needed`
                : "No active SSL expiry alerts"
            }
            icon={Clock}
            iconTone={sslAlertCount > 0 ? "warning" : "purple"}
            href={kpis ? getSslCardDestination(kpis, recentAlerts) : "/dashboard/alerts"}
            loading={loading && !overview}
              error={isErrorState}
            />
        </div>

        {/* Section 3: Protected Websites (full width directly below KPIs) */}
        <div data-tour="protected-websites" className="min-w-0">
          <ProtectedWebsitesWidget
            websites={websites}
            loading={loading && !overview}
            error={isErrorState ? loadError : null}
            onRetry={() => loadOverview(selectedDays)}
            onFocusAddDomain={focusQuickDomainInput}
          />
        </div>

        {/* Section 4: Security Posture Trend (8 cols) & Security Health (4 cols) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-stretch">
          <div data-tour="security-posture-trend" className="lg:col-span-8 min-w-0">
            <SecurityPostureTrend
              points={trendPoints}
              selectedDays={selectedDays}
              retentionDays={retentionDays}
              loading={loading && !overview}
              error={isErrorState ? loadError : null}
              onSelectRange={(d) => setSelectedDays(d)}
              onRetry={() => loadOverview(selectedDays)}
              onRunFirstScan={focusQuickDomainInput}
              onUpgradeHistory={() => openUpgrade("history")}
            />
          </div>

          <div data-tour="security-health" className="lg:col-span-4 min-w-0">
            <SecurityHealthWidget
              health={health}
              destinationHref={kpis ? getCriticalCardDestination(kpis) : "/dashboard/reports"}
              loading={loading && !overview}
              error={isErrorState ? loadError : null}
              onRetry={() => loadOverview(selectedDays)}
            />
          </div>
        </div>

        {/* Section 5: Recent Security Alerts */}
        <div className="min-w-0">
          <RecentSecurityAlerts
            alerts={recentAlerts}
            loading={loading && !overview}
            error={isErrorState ? loadError : null}
            onRetry={() => loadOverview(selectedDays)}
          />
        </div>

        {/* Section 6: Real Quick Actions */}
        <DashboardQuickActions
          websites={websites}
          plan={effectivePlan}
          onScanTriggered={() => loadOverview(selectedDays)}
          onFocusAddDomain={focusQuickDomainInput}
          onRequestUpgrade={openUpgrade}
        />
      </div>

      <UpgradeModal
        isOpen={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        contextType={upgradeContext}
        currentPlan={effectivePlan || "free"}
      />
    </DashboardLayout>
  );
}
