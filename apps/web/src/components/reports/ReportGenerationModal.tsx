"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, FilePlus2, Globe, Loader2, X } from "lucide-react";
import type { ReportEligibleScanOption } from "@/types";
import { formatReportTimestamp } from "@/lib/reports";

export interface ReportGenerationModalProps {
  open: boolean;
  eligibleScans: ReportEligibleScanOption[];
  submitting: boolean;
  error: string | null;
  onClose: () => void;
  onGenerate: (scanId: string) => void;
}

export function ReportGenerationModal({
  open,
  eligibleScans,
  submitting,
  error,
  onClose,
  onGenerate,
}: ReportGenerationModalProps) {
  const [selectedScanId, setSelectedScanId] = useState<string>("");

  useEffect(() => {
    if (!open) return;
    const preferred = eligibleScans.find((s) => !s.has_report) || eligibleScans[0];
    setSelectedScanId(preferred ? preferred.scan_id : "");
  }, [open, eligibleScans]);

  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onClose();
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, submitting, onClose]);

  if (!open) return null;

  const selectedScan = eligibleScans.find((s) => s.scan_id === selectedScanId);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="generate-report-modal-title"
      data-testid="generate-report-modal"
    >
      <div
        className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
        onClick={() => {
          if (!submitting) onClose();
        }}
        aria-hidden="true"
      />

      <div className="relative z-10 w-full max-w-lg rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] p-6 shadow-[var(--dashboard-shadow)] space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-info-bg)] border border-[var(--dashboard-info-border)] flex items-center justify-center shrink-0">
              <FilePlus2 className="w-5 h-5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
            </div>
            <div>
              <h2
                id="generate-report-modal-title"
                className="text-base font-bold text-[var(--dashboard-text-primary)]"
              >
                Generate Security PDF Report
              </h2>
              <p className="text-xs text-[var(--dashboard-text-secondary)] mt-0.5">
                Compile a formal report from a completed website security scan
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {error && (
          <div className="rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] px-3.5 py-2.5 text-xs text-[var(--dashboard-critical)]">
            {error}
          </div>
        )}

        {eligibleScans.length === 0 ? (
          <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-4 space-y-2.5">
            <p className="text-xs font-semibold text-[var(--dashboard-text-primary)]">
              No completed scans available yet
            </p>
            <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
              Security reports require at least one completed scan. Add or select a website in your workspace and run a scan first.
            </p>
            <Link
              href="/dashboard/websites"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
            >
              <Globe className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Go to Websites</span>
            </Link>
          </div>
        ) : (
          <div className="space-y-3">
            <label
              htmlFor="eligible-scan-select"
              className="block text-xs font-semibold text-[var(--dashboard-text-primary)]"
            >
              Completed Scan
            </label>
            <select
              id="eligible-scan-select"
              value={selectedScanId}
              onChange={(e) => setSelectedScanId(e.target.value)}
              disabled={submitting}
              className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
            >
              {eligibleScans.map((scan) => (
                <option key={scan.scan_id} value={scan.scan_id}>
                  {scan.website_domain} · {scan.scan_type === "deep" ? "Deep Scan" : "Standard"} ·{" "}
                  {typeof scan.score === "number" ? `${scan.score}/100` : "No score"} ·{" "}
                  {scan.has_report ? `Refresh ${scan.report_number}` : "New Report"}
                </option>
              ))}
            </select>

            {selectedScan && (
              <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-3.5 text-xs space-y-1">
                <div className="flex items-center justify-between gap-2 text-[var(--dashboard-text-primary)] font-semibold">
                  <span>{selectedScan.website_domain}</span>
                  <span>
                    {typeof selectedScan.score === "number"
                      ? `Score: ${selectedScan.score}/100`
                      : "Score: Not available"}
                  </span>
                </div>
                <div className="text-[var(--dashboard-text-secondary)]">
                  Scanned: {formatReportTimestamp(selectedScan.created_at)}
                </div>
                {selectedScan.has_report && selectedScan.report_number && (
                  <div className="inline-flex items-center gap-1 text-[var(--dashboard-success)] font-medium pt-0.5">
                    <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>
                      Report {selectedScan.report_number} exists — submitting will verify or recompile with current branding.
                    </span>
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        <div className="flex items-center justify-end gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="h-10 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer disabled:opacity-50"
          >
            Cancel
          </button>

          {eligibleScans.length > 0 && (
            <button
              type="button"
              disabled={!selectedScanId || submitting}
              onClick={() => selectedScanId && onGenerate(selectedScanId)}
              data-testid="confirm-generate-report-btn"
              className="inline-flex items-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                  <span>Compiling Report...</span>
                </>
              ) : (
                <span>
                  {selectedScan?.has_report ? "Recompile Report" : "Generate Report"}
                </span>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
