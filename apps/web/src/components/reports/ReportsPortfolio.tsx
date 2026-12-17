"use client";

import React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileCheck2,
  FilePlus2,
  FileText,
  FileWarning,
  Globe,
  Loader2,
  Lock,
  RotateCcw,
} from "lucide-react";
import type { ReportPortfolioItem } from "@/types";
import {
  formatFileSizeBytes,
  formatReportTimestamp,
  getReportScoreMeta,
  getReportStatusMeta,
} from "@/lib/reports";

export interface ReportsPortfolioProps {
  items: ReportPortfolioItem[];
  totalMatching: number;
  page: number;
  pageSize: number;
  totalPages: number;
  loading: boolean;
  error: string | null;
  canDownloadFullPdf: boolean;
  canMutate: boolean;
  hasActiveFilters: boolean;
  downloadingIds: Record<string, boolean>;
  onInspect: (report: ReportPortfolioItem) => void;
  onDownloadPdf: (report: ReportPortfolioItem) => void;
  onRequestUpgrade: () => void;
  onOpenGenerate: () => void;
  onPageChange: (nextPage: number) => void;
  onRetry: () => void;
  onResetFilters: () => void;
}

function ReportStatusBadge({
  status,
  pdfAvailable,
}: {
  status: ReportPortfolioItem["report_status"];
  pdfAvailable: boolean;
}) {
  const meta = getReportStatusMeta(status, pdfAvailable);
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold whitespace-nowrap"
      style={{
        color: meta.colorVar,
        backgroundColor: meta.bgVar,
        borderColor: meta.borderVar,
      }}
    >
      {meta.key === "available" ? (
        <FileCheck2 className="w-3.5 h-3.5" aria-hidden="true" />
      ) : (
        <FileWarning className="w-3.5 h-3.5" aria-hidden="true" />
      )}
      <span>{meta.label}</span>
    </span>
  );
}

export function ReportsPortfolio({
  items,
  totalMatching,
  page,
  pageSize,
  totalPages,
  loading,
  error,
  canDownloadFullPdf,
  canMutate,
  hasActiveFilters,
  downloadingIds,
  onInspect,
  onDownloadPdf,
  onRequestUpgrade,
  onOpenGenerate,
  onPageChange,
  onRetry,
  onResetFilters,
}: ReportsPortfolioProps) {
  const startIndex = totalMatching === 0 ? 0 : (page - 1) * pageSize + 1;
  const endIndex = Math.min(totalMatching, page * pageSize);

  if (error) {
    return (
      <section className="rounded-2xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] p-6 text-center space-y-3">
        <p className="text-sm font-semibold text-[var(--dashboard-critical)]">{error}</p>
        <button
          type="button"
          onClick={onRetry}
          className="inline-flex items-center justify-center h-9 px-4 rounded-xl bg-[var(--dashboard-card)] border border-[var(--dashboard-border)] text-xs font-semibold text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] cursor-pointer"
        >
          Retry Loading Reports
        </button>
      </section>
    );
  }

  return (
    <section
      aria-labelledby="reports-portfolio-heading"
      className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] overflow-hidden"
    >
      <div className="px-4 sm:px-5 py-3.5 border-b border-[var(--dashboard-border)] flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2
            id="reports-portfolio-heading"
            className="text-sm font-semibold text-[var(--dashboard-text-primary)]"
          >
            Reports History
          </h2>
          <p className="text-xs text-[var(--dashboard-text-muted)] mt-0.5 tabular-nums">
            {totalMatching === 0
              ? "0 matching reports"
              : `Showing ${startIndex}–${endIndex} of ${totalMatching} ${totalMatching === 1 ? "report" : "reports"}`}
          </p>
        </div>
      </div>

      {loading && items.length === 0 ? (
        <div className="p-4 sm:p-5 space-y-3">
          {Array.from({ length: 5 }).map((_, idx) => (
            <div
              key={idx}
              className="h-16 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] animate-pulse"
            />
          ))}
        </div>
      ) : items.length === 0 ? (
        <div className="p-10 text-center space-y-3" data-testid="reports-empty-state">
          <div className="w-12 h-12 rounded-2xl bg-[var(--dashboard-card-elevated)] border border-[var(--dashboard-border)] flex items-center justify-center mx-auto">
            <FileText className="w-5 h-5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
          </div>
          <h3 className="text-base font-semibold text-[var(--dashboard-text-primary)]">
            {hasActiveFilters ? "No reports match these filters" : "No security reports generated yet"}
          </h3>
          <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-md mx-auto">
            {hasActiveFilters
              ? "Try clearing or adjusting your search query, status filter, website, or date range."
              : "Security reports are generated from completed website security scans. Run a scan or compile a report from an existing scan."}
          </p>
          <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
            {hasActiveFilters ? (
              <button
                type="button"
                onClick={onResetFilters}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Clear All Filters</span>
              </button>
            ) : canMutate ? (
              <button
                type="button"
                onClick={onOpenGenerate}
                className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white cursor-pointer"
              >
                <FilePlus2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Generate Report</span>
              </button>
            ) : null}
          </div>
        </div>
      ) : (
        <>
          {/* Desktop Table */}
          <div className="hidden lg:block overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                  <th className="py-3 pl-5 pr-4">Report</th>
                  <th className="py-3 px-4">Website</th>
                  <th className="py-3 px-4">Score &amp; Risk</th>
                  <th className="py-3 px-4">Scan / Created</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 pr-5 pl-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--dashboard-border-subtle)]">
                {items.map((rep) => {
                  const scoreMeta = getReportScoreMeta(rep.score);
                  const isDownloading = Boolean(downloadingIds[rep.id]);
                  return (
                    <tr
                      key={rep.id}
                      data-testid={`report-row-${rep.id}`}
                      className="hover:bg-[var(--dashboard-card-hover)] transition-colors"
                    >
                      <td className="py-3.5 pl-5 pr-4 align-top max-w-xs">
                        <button
                          type="button"
                          onClick={() => onInspect(rep)}
                          className="text-left text-sm font-semibold text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] transition-colors cursor-pointer"
                        >
                          {rep.title}
                        </button>
                        <div className="flex flex-wrap items-center gap-2 mt-0.5 text-[11px] text-[var(--dashboard-text-muted)]">
                          <span className="font-mono">{rep.report_number}</span>
                          <span>·</span>
                          <span>{formatFileSizeBytes(rep.file_size_bytes)}</span>
                          {rep.active_alert_count > 0 && (
                            <Link
                              href={
                                rep.website_id
                                  ? `/dashboard/alerts?websiteId=${encodeURIComponent(rep.website_id)}`
                                  : "/dashboard/alerts"
                              }
                              className="inline-flex items-center gap-1 text-[var(--dashboard-warning)] font-semibold hover:underline"
                            >
                              <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                              <span>{rep.active_alert_count} active alert</span>
                            </Link>
                          )}
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        {rep.website_id ? (
                          <Link
                            href={`/dashboard/websites/${rep.website_id}`}
                            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)]"
                          >
                            <Globe className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                            <span>{rep.website_domain || rep.website_name || "Website"}</span>
                          </Link>
                        ) : (
                          <span className="text-xs text-[var(--dashboard-text-secondary)]">
                            {rep.website_domain || "Not recorded"}
                          </span>
                        )}
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        <div className="flex items-center gap-2">
                          <span
                            className="inline-flex items-center px-2.5 py-0.5 rounded-full border text-xs font-bold tabular-nums"
                            style={{
                              color: scoreMeta.colorVar,
                              backgroundColor: scoreMeta.bgVar,
                              borderColor: scoreMeta.borderVar,
                            }}
                          >
                            {scoreMeta.displayText}
                          </span>
                          <span className="text-xs text-[var(--dashboard-text-secondary)]">
                            {rep.risk_level || "Not available"}
                          </span>
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap text-xs text-[var(--dashboard-text-secondary)]">
                        <div>Created: {formatReportTimestamp(rep.created_at)}</div>
                        <div className="text-[11px] text-[var(--dashboard-text-muted)]">
                          Scan: {formatReportTimestamp(rep.scan_created_at)}
                        </div>
                      </td>

                      <td className="py-3.5 px-4 align-top whitespace-nowrap">
                        <ReportStatusBadge
                          status={rep.report_status}
                          pdfAvailable={rep.pdf_available}
                        />
                      </td>

                      <td className="py-3.5 pr-5 pl-4 align-top whitespace-nowrap text-right">
                        <div className="inline-flex items-center justify-end gap-1.5">
                          <button
                            type="button"
                            onClick={() => onInspect(rep)}
                            className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                          >
                            <Eye className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                            <span>Details</span>
                          </button>

                          {canDownloadFullPdf ? (
                            <button
                              type="button"
                              disabled={isDownloading}
                              onClick={() => onDownloadPdf(rep)}
                              data-testid={`download-pdf-btn-${rep.id}`}
                              className="inline-flex items-center gap-1 h-8 px-3 rounded-lg bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
                            >
                              {isDownloading ? (
                                <>
                                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                                  <span>Downloading...</span>
                                </>
                              ) : (
                                <>
                                  <Download className="w-3.5 h-3.5" aria-hidden="true" />
                                  <span>{rep.pdf_available ? "Download PDF" : "Compile PDF"}</span>
                                </>
                              )}
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={onRequestUpgrade}
                              className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-xs font-semibold text-[var(--dashboard-warning)] cursor-pointer"
                            >
                              <Lock className="w-3.5 h-3.5" aria-hidden="true" />
                              <span>Upgrade PDF</span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile & Tablet Cards */}
          <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
            {items.map((rep) => {
              const scoreMeta = getReportScoreMeta(rep.score);
              const isDownloading = Boolean(downloadingIds[rep.id]);
              return (
                <article key={rep.id} className="p-4 space-y-3" data-testid={`report-card-${rep.id}`}>
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <button
                        type="button"
                        onClick={() => onInspect(rep)}
                        className="text-left text-sm font-bold text-[var(--dashboard-text-primary)] hover:text-[var(--dashboard-cyan)] break-words cursor-pointer"
                      >
                        {rep.title}
                      </button>
                      <div className="text-[11px] font-mono text-[var(--dashboard-text-muted)] mt-0.5">
                        {rep.report_number} · {formatFileSizeBytes(rep.file_size_bytes)}
                      </div>
                    </div>

                    <ReportStatusBadge
                      status={rep.report_status}
                      pdfAvailable={rep.pdf_available}
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span
                      className="inline-flex items-center px-2 py-0.5 rounded-full border font-bold tabular-nums"
                      style={{
                        color: scoreMeta.colorVar,
                        backgroundColor: scoreMeta.bgVar,
                        borderColor: scoreMeta.borderVar,
                      }}
                    >
                      {scoreMeta.displayText}
                    </span>
                    <span className="text-[var(--dashboard-text-secondary)]">
                      {rep.risk_level || "Not available"}
                    </span>
                    {rep.website_id && (
                      <Link
                        href={`/dashboard/websites/${rep.website_id}`}
                        className="inline-flex items-center gap-1 font-medium text-[var(--dashboard-cyan)] hover:underline"
                      >
                        <Globe className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>{rep.website_domain || rep.website_name}</span>
                      </Link>
                    )}
                  </div>

                  <div className="text-[11px] text-[var(--dashboard-text-muted)]">
                    Created: {formatReportTimestamp(rep.created_at)}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <button
                      type="button"
                      onClick={() => onInspect(rep)}
                      className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                    >
                      <Eye className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                      <span>Details</span>
                    </button>

                    {canDownloadFullPdf ? (
                      <button
                        type="button"
                        disabled={isDownloading}
                        onClick={() => onDownloadPdf(rep)}
                        className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl bg-[var(--dashboard-primary)] text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
                      >
                        {isDownloading ? (
                          <>
                            <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                            <span>Downloading...</span>
                          </>
                        ) : (
                          <>
                            <Download className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>{rep.pdf_available ? "Download PDF" : "Compile PDF"}</span>
                          </>
                        )}
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={onRequestUpgrade}
                        className="inline-flex items-center justify-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-xs font-semibold text-[var(--dashboard-warning)] cursor-pointer"
                      >
                        <Lock className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Upgrade PDF</span>
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>

          {totalPages > 1 && (
            <div className="px-4 sm:px-5 py-3.5 border-t border-[var(--dashboard-border)] flex flex-wrap items-center justify-between gap-3">
              <span className="text-xs text-[var(--dashboard-text-secondary)] tabular-nums">
                Page {page} of {totalPages}
              </span>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => onPageChange(page - 1)}
                  className="inline-flex items-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-45 cursor-pointer"
                >
                  <ChevronLeft className="w-4 h-4" aria-hidden="true" />
                  <span>Previous</span>
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => onPageChange(page + 1)}
                  className="inline-flex items-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-45 cursor-pointer"
                >
                  <span>Next</span>
                  <ChevronRight className="w-4 h-4" aria-hidden="true" />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </section>
  );
}
