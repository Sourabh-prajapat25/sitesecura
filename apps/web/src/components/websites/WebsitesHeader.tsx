"use client";

import React from "react";
import { Download, Loader2, Lock, Play, Plus, ShieldCheck, Upload } from "lucide-react";

export interface WebsitesHeaderProps {
  totalWebsites: number;
  maxWebsites: number | null;
  usedWebsites: number | null;
  planName?: string | null;
  isBulkAllowed: boolean;
  canCreate: boolean;
  canScan: boolean;
  exportingCsv: boolean;
  onAddWebsite: () => void;
  onOpenRunScan: () => void;
  onOpenImport: () => void;
  onExportCsv: () => void;
  onOpenUpgrade: () => void;
}

export function WebsitesHeader({
  totalWebsites,
  maxWebsites,
  usedWebsites,
  planName,
  isBulkAllowed,
  canCreate,
  canScan,
  exportingCsv,
  onAddWebsite,
  onOpenRunScan,
  onOpenImport,
  onExportCsv,
  onOpenUpgrade,
}: WebsitesHeaderProps) {
  const effectiveUsed = usedWebsites ?? totalWebsites;
  const hasFiniteQuota = typeof maxWebsites === "number" && maxWebsites > 0 && maxWebsites < 9999;
  const quotaReached = hasFiniteQuota && effectiveUsed >= maxWebsites;

  return (
    <section
      aria-labelledby="websites-page-title"
      className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
    >
      <div className="space-y-1.5 min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1
            id="websites-page-title"
            className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
          >
            Websites
          </h1>

          {hasFiniteQuota ? (
            <span
              data-testid="website-quota-badge"
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold tabular-nums ${
                quotaReached
                  ? "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
                  : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]"
              }`}
            >
              <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
              <span>
                {effectiveUsed} of {maxWebsites} websites used
              </span>
              {planName ? (
                <span className="text-[var(--dashboard-text-muted)] font-normal capitalize">
                  ({planName})
                </span>
              ) : null}
            </span>
          ) : totalWebsites > 0 ? (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-secondary)] tabular-nums">
              {totalWebsites} {totalWebsites === 1 ? "website" : "websites"} registered
            </span>
          ) : null}
        </div>

        <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
          Manage your registered websites, security posture and continuous monitoring.
        </p>

        {quotaReached && (
          <p className="text-xs text-[var(--dashboard-warning)] flex flex-wrap items-center gap-1.5">
            <span>You have reached your plan&apos;s website limit ({effectiveUsed}/{maxWebsites}).</span>
            <button
              type="button"
              onClick={onOpenUpgrade}
              className="font-semibold underline hover:opacity-90 cursor-pointer"
            >
              Upgrade plan for more websites
            </button>
          </p>
        )}
      </div>

      {/* Action Group */}
      <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
        {totalWebsites > 0 && (
          <button
            type="button"
            onClick={onOpenRunScan}
            disabled={!canScan}
            title={!canScan ? "Viewer role cannot trigger scans" : "Run an on-demand security scan"}
            className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] hover:border-[var(--dashboard-border-strong)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-50 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
          >
            <Play className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
            <span>Run Security Scan</span>
          </button>
        )}

        <button
          type="button"
          onClick={onExportCsv}
          disabled={exportingCsv}
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-50 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          {exportingCsv ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <Download className="w-3.5 h-3.5" aria-hidden="true" />
          )}
          <span>Export CSV</span>
          {!isBulkAllowed && (
            <Lock className="w-3 h-3 text-[var(--dashboard-warning)]" aria-hidden="true" />
          )}
        </button>

        <button
          type="button"
          onClick={onOpenImport}
          className="inline-flex items-center justify-center gap-1.5 h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
        >
          <Upload className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Import CSV</span>
          {!isBulkAllowed && (
            <Lock className="w-3 h-3 text-[var(--dashboard-warning)]" aria-hidden="true" />
          )}
        </button>

        <button
          type="button"
          onClick={quotaReached ? onOpenUpgrade : onAddWebsite}
          disabled={!canCreate}
          title={
            !canCreate
              ? "Viewer role cannot register websites"
              : quotaReached
              ? "Website quota reached — click to upgrade"
              : "Add a new website target"
          }
          className={`inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-xl text-xs font-semibold shadow-xs transition-colors cursor-pointer disabled:opacity-50 outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] ${
            quotaReached
              ? "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border border-[var(--dashboard-warning-border)]"
              : "bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white"
          }`}
        >
          {quotaReached ? (
            <Lock className="w-3.5 h-3.5" aria-hidden="true" />
          ) : (
            <Plus className="w-4 h-4" aria-hidden="true" />
          )}
          <span>{quotaReached ? "Upgrade to Add" : "Add Website"}</span>
        </button>
      </div>
    </section>
  );
}
