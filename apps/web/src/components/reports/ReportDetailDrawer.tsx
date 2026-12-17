"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Clock,
  Download,
  ExternalLink,
  FileCheck2,
  FileSearch,
  FileWarning,
  Globe,
  Loader2,
  Lock,
  Shield,
  X,
} from "lucide-react";
import type { ReportDetailResponse } from "@/types";
import {
  formatFileSizeBytes,
  formatReportTimestamp,
  getReportScoreMeta,
  getReportStatusMeta,
} from "@/lib/reports";
import { SeverityBadge } from "@/components/SeverityBadge";

export interface ReportDetailDrawerProps {
  open: boolean;
  detail: ReportDetailResponse | null;
  loading: boolean;
  error: string | null;
  canDownloadFullPdf: boolean;
  downloading: boolean;
  onClose: () => void;
  onRetry: () => void;
  onDownloadPdf: (report: ReportDetailResponse) => void;
  onRequestUpgrade: () => void;
}

export function ReportDetailDrawer({
  open,
  detail,
  loading,
  error,
  canDownloadFullPdf,
  downloading,
  onClose,
  onRetry,
  onDownloadPdf,
  onRequestUpgrade,
}: ReportDetailDrawerProps) {
  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  if (!open) return null;

  const statusMeta = getReportStatusMeta(detail?.report_status, detail?.pdf_available);
  const scoreMeta = getReportScoreMeta(detail?.score);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="report-detail-drawer-title"
      data-testid="report-detail-drawer"
    >
      <div
        className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
        onClick={onClose}
        aria-hidden="true"
      />

      <aside className="relative z-10 w-full max-w-2xl h-full bg-[var(--dashboard-modal)] border-l border-[var(--dashboard-border)] shadow-[var(--dashboard-shadow)] flex flex-col">
        <div className="px-5 py-4 border-b border-[var(--dashboard-border)] flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <Shield className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
            <h2
              id="report-detail-drawer-title"
              className="text-sm font-bold text-[var(--dashboard-text-primary)] truncate"
            >
              Security Report Details
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close report details"
            className="p-2 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading ? (
            <div className="space-y-3">
              <div className="h-8 w-3/4 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
              <div className="h-24 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
              <div className="h-44 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
            </div>
          ) : error ? (
            <div className="rounded-2xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] p-5 text-center space-y-3">
              <p className="text-sm font-semibold text-[var(--dashboard-critical)]">{error}</p>
              <button
                type="button"
                onClick={onRetry}
                className="h-9 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] text-xs font-semibold text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] cursor-pointer"
              >
                Retry
              </button>
            </div>
          ) : detail ? (
            <>
              {/* Overview Card */}
              <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold"
                    style={{
                      color: statusMeta.colorVar,
                      backgroundColor: statusMeta.bgVar,
                      borderColor: statusMeta.borderVar,
                    }}
                  >
                    {statusMeta.key === "available" ? (
                      <FileCheck2 className="w-3.5 h-3.5" aria-hidden="true" />
                    ) : (
                      <FileWarning className="w-3.5 h-3.5" aria-hidden="true" />
                    )}
                    <span>{statusMeta.label}</span>
                  </span>

                  <span
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full border text-xs font-semibold tabular-nums"
                    style={{
                      color: scoreMeta.colorVar,
                      backgroundColor: scoreMeta.bgVar,
                      borderColor: scoreMeta.borderVar,
                    }}
                  >
                    Score: {scoreMeta.displayText}
                  </span>

                  {detail.risk_level && (
                    <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-secondary)]">
                      Risk: {detail.risk_level}
                    </span>
                  )}
                </div>

                <div>
                  <h3 className="text-lg font-bold text-[var(--dashboard-text-primary)] leading-snug">
                    {detail.title}
                  </h3>
                  <p className="text-xs font-mono text-[var(--dashboard-text-muted)] mt-0.5">
                    {detail.report_number}
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2 border-t border-[var(--dashboard-border-subtle)] text-xs text-[var(--dashboard-text-secondary)]">
                  <div className="flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                    <span>Report created: {formatReportTimestamp(detail.created_at)}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                    <span>Scan date: {formatReportTimestamp(detail.scan_created_at)}</span>
                  </div>
                  <div>
                    <span className="text-[var(--dashboard-text-muted)]">Artifact size: </span>
                    <span className="font-semibold text-[var(--dashboard-text-primary)] tabular-nums">
                      {formatFileSizeBytes(detail.file_size_bytes)}
                    </span>
                  </div>
                  <div>
                    <span className="text-[var(--dashboard-text-muted)]">Mode: </span>
                    <span className="font-semibold text-[var(--dashboard-text-primary)] capitalize">
                      {detail.scan_type || "Standard"}
                    </span>
                  </div>
                </div>
              </div>

              {/* Website & Scan Links */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                    Protected Website
                  </div>
                  <div className="flex items-center gap-2 text-sm font-semibold text-[var(--dashboard-text-primary)]">
                    <Globe className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
                    <span className="truncate">
                      {detail.website_domain || detail.website_name || "Domain unavailable"}
                    </span>
                  </div>
                  {detail.website_id && (
                    <Link
                      href={`/dashboard/websites/${detail.website_id}`}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                    >
                      <span>Open Website Workspace</span>
                      <ExternalLink className="w-3 h-3" aria-hidden="true" />
                    </Link>
                  )}
                </div>

                <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 space-y-1.5">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                    Underlying Scan Record
                  </div>
                  <div className="flex items-center gap-2 text-sm font-semibold text-[var(--dashboard-text-primary)]">
                    <FileSearch className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
                    <span className="truncate capitalize">{detail.scan_status || "unknown"}</span>
                  </div>
                  <Link
                    href={`/scan/${detail.scan_id}`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                  >
                    <span>Open Interactive Scan View</span>
                    <ExternalLink className="w-3 h-3" aria-hidden="true" />
                  </Link>
                </div>
              </div>

              {/* Linked Security Alerts (Part 4.2) */}
              {detail.related_alerts.length > 0 && (
                <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 text-[var(--dashboard-warning)]" aria-hidden="true" />
                      <h4 className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                        Linked Monitoring Alerts ({detail.related_alerts.length})
                      </h4>
                    </div>
                    <Link
                      href={
                        detail.website_id
                          ? `/dashboard/alerts?websiteId=${encodeURIComponent(detail.website_id)}`
                          : "/dashboard/alerts"
                      }
                      className="text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                    >
                      Open Alerts Workspace
                    </Link>
                  </div>
                  <div className="divide-y divide-[var(--dashboard-border-subtle)]">
                    {detail.related_alerts.slice(0, 5).map((al) => (
                      <div key={al.id} className="py-2 flex items-center justify-between gap-2 text-xs">
                        <span className="font-medium text-[var(--dashboard-text-primary)] truncate">
                          {al.title}
                        </span>
                        <span className="shrink-0 uppercase font-semibold text-[11px] text-[var(--dashboard-text-secondary)]">
                          {al.severity} · {al.status}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Findings & Plan Gating */}
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                    Included Report Findings ({detail.findings.length})
                  </h4>
                  {detail.plan_findings_redacted && (
                    <span className="text-xs font-medium text-[var(--dashboard-warning)]">
                      {detail.locked_findings_count} findings redacted on Free tier
                    </span>
                  )}
                </div>

                {detail.plan_findings_redacted && (
                  <div className="rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] p-4 flex items-start gap-3">
                    <Lock className="w-4 h-4 text-[var(--dashboard-warning)] mt-0.5 shrink-0" aria-hidden="true" />
                    <div className="space-y-1.5">
                      <p className="text-xs font-semibold text-[var(--dashboard-text-primary)]">
                        Additional technical evidence & PDF remediation guides require a paid plan
                      </p>
                      <button
                        type="button"
                        onClick={onRequestUpgrade}
                        className="text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline cursor-pointer"
                      >
                        Upgrade to Basic, Pro, or Agency
                      </button>
                    </div>
                  </div>
                )}

                {detail.findings.length === 0 ? (
                  <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 text-xs text-[var(--dashboard-text-secondary)]">
                    No itemized check records found on this linked scan.
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    {detail.findings.slice(0, 25).map((finding) => (
                      <div
                        key={finding.id}
                        className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-3.5 space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-semibold text-[var(--dashboard-text-primary)]">
                            {finding.title}
                          </span>
                          <SeverityBadge severity={finding.severity} status={finding.status} />
                        </div>
                        {finding.summary && (
                          <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
                            {finding.summary}
                          </p>
                        )}
                        {!finding.is_locked && finding.how_to_fix && (
                          <p className="text-[11px] text-[var(--dashboard-text-muted)] leading-relaxed">
                            <span className="font-semibold text-[var(--dashboard-text-secondary)]">Fix: </span>
                            {finding.how_to_fix}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>

        {detail && (
          <div className="px-5 py-4 border-t border-[var(--dashboard-border)] bg-[var(--dashboard-card)] flex flex-wrap items-center justify-between gap-3 shrink-0">
            <span className="text-[11px] text-[var(--dashboard-text-muted)]">
              {canDownloadFullPdf
                ? "Verified PDF export compiled server-side with tenant isolation."
                : "Upgrade plan to unlock full unredacted PDF downloads."}
            </span>

            {canDownloadFullPdf ? (
              <button
                type="button"
                onClick={() => onDownloadPdf(detail)}
                disabled={downloading}
                data-testid="drawer-download-pdf-btn"
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
              >
                {downloading ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                    <span>Downloading PDF...</span>
                  </>
                ) : (
                  <>
                    <Download className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{detail.pdf_available ? "Download PDF" : "Compile & Download PDF"}</span>
                  </>
                )}
              </button>
            ) : (
              <button
                type="button"
                onClick={onRequestUpgrade}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-xs font-semibold text-[var(--dashboard-warning)] cursor-pointer"
              >
                <Lock className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Upgrade for Full PDF</span>
              </button>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
