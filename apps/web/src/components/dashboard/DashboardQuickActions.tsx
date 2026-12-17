"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  ArrowRight,
  Download,
  FileText,
  Loader2,
  Lock,
  Play,
  Plus,
} from "lucide-react";
import { api } from "@/lib/api";
import { canAccessMonitoring, canDownloadPdf } from "@/lib/entitlements";
import { useToast } from "@/components/ui/Toast";
import type { DashboardWebsiteSummaryItem } from "@/types";
import type { UpgradeContextType } from "@/components/UpgradeModal";

export interface DashboardQuickActionsProps {
  websites: DashboardWebsiteSummaryItem[];
  plan?: string | null;
  onScanTriggered: () => void;
  onFocusAddDomain: () => void;
  onRequestUpgrade: (context: UpgradeContextType) => void;
}

export function DashboardQuickActions({
  websites,
  plan,
  onScanTriggered,
  onFocusAddDomain,
  onRequestUpgrade,
}: DashboardQuickActionsProps) {
  const router = useRouter();
  const { toast } = useToast();
  const [selectedScanSiteId, setSelectedScanSiteId] = useState<string>("");
  const [triggeringScan, setTriggeringScan] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const monitoringEntitled = canAccessMonitoring(plan);
  const pdfEntitled = canDownloadPdf(plan);
  const scoredWebsites = websites.filter((w) => Boolean(w.last_scan_id));

  useEffect(() => {
    if (websites.length === 0) {
      setSelectedScanSiteId("");
      return;
    }
    if (!websites.some((w) => w.id === selectedScanSiteId)) {
      setSelectedScanSiteId(websites[0].id);
    }
  }, [websites, selectedScanSiteId]);

  const handleRunScan = async () => {
    if (!selectedScanSiteId) {
      onFocusAddDomain();
      return;
    }
    const target = websites.find((w) => w.id === selectedScanSiteId);
    setTriggeringScan(true);
    try {
      await api.triggerWebsiteScan(selectedScanSiteId);
      toast.success(
        "Security Scan Queued",
        `Started passive scan for ${target?.normalized_domain || "selected website"}.`
      );
      onScanTriggered();
    } catch (err: unknown) {
      const msg = err instanceof Error && err.message ? err.message : "Failed to queue scan.";
      toast.error("Scan Not Started", msg);
    } finally {
      setTriggeringScan(false);
    }
  };

  const handleDownloadLatestReport = async () => {
    const firstScored = scoredWebsites[0];
    if (!firstScored || !firstScored.last_scan_id) {
      router.push("/dashboard/reports");
      return;
    }
    if (!pdfEntitled) {
      onRequestUpgrade("pdf");
      return;
    }

    setDownloadingPdf(true);
    try {
      await api.downloadScanPdf(firstScored.last_scan_id, firstScored.normalized_domain);
      toast.success(
        "Report Downloaded",
        `Generated PDF assessment for ${firstScored.normalized_domain}.`
      );
    } catch (err: unknown) {
      const msg =
        err instanceof Error && err.message ? err.message : "Unable to download PDF report.";
      toast.error("Report Failed", msg);
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <section
      aria-labelledby="quick-actions-title"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="quick-actions-title"
            className="text-base font-bold text-[var(--dashboard-text-primary)]"
          >
            Quick Actions
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)]">
            Trigger real scans, adjust continuous monitoring, or export formal audit reports
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* 1. Run a Security Scan */}
        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] p-4 flex flex-col justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border border-[var(--dashboard-info-border)] flex items-center justify-center shrink-0">
                <Play className="w-4 h-4" aria-hidden="true" />
              </div>
              <h3 className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                Run a Security Scan
              </h3>
            </div>
            <p className="text-xs text-[var(--dashboard-text-muted)] leading-relaxed">
              On-demand TLS, header, DNS, and cookie checks using your plan&apos;s scan quota.
            </p>
          </div>

          {websites.length > 0 ? (
            <div className="flex flex-col sm:flex-row gap-2">
              <select
                value={selectedScanSiteId}
                onChange={(e) => setSelectedScanSiteId(e.target.value)}
                aria-label="Select website to scan"
                disabled={triggeringScan}
                className="flex-1 min-w-0 h-9 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-xs text-[var(--dashboard-text-primary)] outline-none focus:border-[var(--dashboard-primary)]"
              >
                {websites.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.normalized_domain}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={handleRunScan}
                disabled={triggeringScan}
                className="inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-lg bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold transition-colors disabled:opacity-60 cursor-pointer shrink-0"
              >
                {triggeringScan ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Play className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                <span>{triggeringScan ? "Queuing..." : "Scan Now"}</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onFocusAddDomain}
              className="inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-lg bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold transition-colors cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              Add First Website
            </button>
          )}
        </div>

        {/* 2. Configure Monitoring */}
        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] p-4 flex flex-col justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border border-[var(--dashboard-success-border)] flex items-center justify-center shrink-0">
                  <Activity className="w-4 h-4" aria-hidden="true" />
                </div>
                <h3 className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                  Configure Monitoring
                </h3>
              </div>
              {!monitoringEntitled && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] text-[10px] font-semibold shrink-0">
                  <Lock className="w-2.5 h-2.5" aria-hidden="true" />
                  Upgrade
                </span>
              )}
            </div>
            <p className="text-xs text-[var(--dashboard-text-muted)] leading-relaxed">
              {monitoringEntitled
                ? "Configure weekly or daily automated scans, uptime alerts, and SSL expiry thresholds."
                : "Continuous automated monitoring unlocks on Basic, Pro, and Agency plans."}
            </p>
          </div>

          {monitoringEntitled ? (
            <Link
              href="/dashboard/monitoring"
              className="inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors"
            >
              <span>Open Monitoring</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          ) : (
            <button
              type="button"
              onClick={() => onRequestUpgrade("monitoring")}
              className="inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-lg border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] hover:opacity-90 text-xs font-semibold text-[var(--dashboard-warning)] transition-opacity cursor-pointer"
            >
              <Lock className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Unlock Monitoring</span>
            </button>
          )}
        </div>

        {/* 3. Generate Report */}
        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] p-4 flex flex-col justify-between gap-3">
          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-purple)]/12 text-[var(--dashboard-purple)] border border-[var(--dashboard-purple)]/30 flex items-center justify-center shrink-0">
                  <FileText className="w-4 h-4" aria-hidden="true" />
                </div>
                <h3 className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                  Generate Report
                </h3>
              </div>
              {!pdfEntitled && (
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] text-[10px] font-semibold shrink-0">
                  <Lock className="w-2.5 h-2.5" aria-hidden="true" />
                  Paid PDF
                </span>
              )}
            </div>
            <p className="text-xs text-[var(--dashboard-text-muted)] leading-relaxed">
              Export executive PDF audit assessments from completed security scans.
            </p>
          </div>

          <div className="flex items-center gap-2">
            {scoredWebsites.length > 0 && (
              <button
                type="button"
                onClick={handleDownloadLatestReport}
                disabled={downloadingPdf}
                className="flex-1 inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-60 cursor-pointer"
              >
                {downloadingPdf ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <Download className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                <span>{pdfEntitled ? "Download PDF" : "Upgrade PDF"}</span>
              </button>
            )}
            <Link
              href="/dashboard/reports"
              className={`inline-flex items-center justify-center gap-1.5 h-9 px-3 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors ${
                scoredWebsites.length === 0 ? "w-full" : ""
              }`}
            >
              <span>Reports</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
