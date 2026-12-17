"use client";

import React from "react";
import Link from "next/link";
import { ExternalLink, FilePlus2, FileText, Lock, RefreshCw, Sparkles } from "lucide-react";

export interface ReportsHeaderProps {
  plan: string;
  canDownloadFullPdf: boolean;
  whiteLabelEnabled: boolean;
  totalReports: number;
  canMutate: boolean;
  refreshing: boolean;
  onRefresh: () => void;
  onOpenGenerate: () => void;
  onRequestUpgrade: () => void;
}

export function ReportsHeader({
  plan,
  canDownloadFullPdf,
  whiteLabelEnabled,
  totalReports,
  canMutate,
  refreshing,
  onRefresh,
  onOpenGenerate,
  onRequestUpgrade,
}: ReportsHeaderProps) {
  return (
    <section
      aria-labelledby="reports-page-title"
      className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
    >
      <div className="space-y-1.5 min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1
            id="reports-page-title"
            className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
          >
            Security Reports
          </h1>

          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold capitalize ${
              canDownloadFullPdf
                ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]"
                : "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
            }`}
          >
            {whiteLabelEnabled ? (
              <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
            ) : canDownloadFullPdf ? (
              <FileText className="w-3.5 h-3.5" aria-hidden="true" />
            ) : (
              <Lock className="w-3.5 h-3.5" aria-hidden="true" />
            )}
            <span>
              {whiteLabelEnabled
                ? `${plan} · White-Label PDF`
                : canDownloadFullPdf
                  ? `${plan} · Full PDF Reports`
                  : `${plan} · Preview Only`}
            </span>
          </span>

          <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-secondary)] tabular-nums">
            {totalReports} {totalReports === 1 ? "report" : "reports"}
          </span>
        </div>

        <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
          Review, manage and download security reports for your protected websites.
        </p>
      </div>

      <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
        <button
          type="button"
          onClick={onRefresh}
          disabled={refreshing}
          aria-label="Refresh security reports"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-50 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <RefreshCw
            className={`w-3.5 h-3.5 ${refreshing ? "animate-spin text-[var(--dashboard-cyan)]" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>

        <Link
          href="/dashboard/websites"
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <span>View Websites</span>
          <ExternalLink className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
        </Link>

        {!canDownloadFullPdf && (
          <button
            type="button"
            onClick={onRequestUpgrade}
            className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] hover:opacity-90 text-xs font-semibold text-[var(--dashboard-warning)] transition-opacity cursor-pointer"
          >
            <Lock className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Unlock Full PDF Exports</span>
          </button>
        )}

        {canMutate && (
          <button
            type="button"
            onClick={onOpenGenerate}
            data-testid="open-generate-report-btn"
            className="inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
          >
            <FilePlus2 className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Generate Report</span>
          </button>
        )}
      </div>
    </section>
  );
}
