"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import {
  Archive,
  Check,
  Clock,
  ExternalLink,
  FileSearch,
  Globe,
  Lock,
  MailCheck,
  RotateCcw,
  ShieldAlert,
  X,
} from "lucide-react";
import type { AlertDetailResponse } from "@/types";
import {
  formatAlertTimestamp,
  formatAlertTypeLabel,
  getAlertSeverityMeta,
} from "@/lib/alerts";
import { SeverityBadge } from "@/components/SeverityBadge";
import { renderSeverityIcon } from "./AlertSeverityDistribution";

export interface AlertDetailDrawerProps {
  open: boolean;
  detail: AlertDetailResponse | null;
  loading: boolean;
  error: string | null;
  canMutate: boolean;
  mutating: boolean;
  onClose: () => void;
  onRetry: () => void;
  onUpdateStatus: (id: string, status: "unread" | "read") => void;
  onRequestDismiss: () => void;
}

export function AlertDetailDrawer({
  open,
  detail,
  loading,
  error,
  canMutate,
  mutating,
  onClose,
  onRetry,
  onUpdateStatus,
  onRequestDismiss,
}: AlertDetailDrawerProps) {
  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, onClose]);

  if (!open) return null;

  const sev = getAlertSeverityMeta(detail?.severity);
  const isUnread = detail?.status === "unread";
  const isDismissed = detail?.status === "dismissed";

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="alert-detail-drawer-title"
      data-testid="alert-detail-drawer"
    >
      <div
        className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
        onClick={onClose}
        aria-hidden="true"
      />

      <aside className="relative z-10 w-full max-w-2xl h-full bg-[var(--dashboard-modal)] border-l border-[var(--dashboard-border)] shadow-[var(--dashboard-shadow)] flex flex-col">
        {/* Top Drawer Bar */}
        <div className="px-5 py-4 border-b border-[var(--dashboard-border)] flex items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2 min-w-0">
            <ShieldAlert className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
            <h2
              id="alert-detail-drawer-title"
              className="text-sm font-bold text-[var(--dashboard-text-primary)] truncate"
            >
              Alert Investigation
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close alert investigation"
            data-testid="close-alert-drawer-btn"
            className="p-2 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">
          {loading ? (
            <div className="space-y-3">
              <div className="h-8 w-3/4 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
              <div className="h-24 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
              <div className="h-40 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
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
              {/* Alert Summary Card */}
              <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold"
                    style={{
                      color: sev.colorVar,
                      backgroundColor: sev.bgVar,
                      borderColor: sev.borderVar,
                    }}
                  >
                    {renderSeverityIcon(sev.key)}
                    <span>{sev.label}</span>
                  </span>

                  <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-secondary)]">
                    {formatAlertTypeLabel(detail.type)}
                  </span>

                  <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold capitalize text-[var(--dashboard-text-primary)]">
                    Status: {detail.status}
                  </span>
                </div>

                <h3 className="text-lg font-bold text-[var(--dashboard-text-primary)] leading-snug">
                  {detail.title}
                </h3>

                <p className="text-sm text-[var(--dashboard-text-secondary)] leading-relaxed whitespace-pre-wrap">
                  {detail.message}
                </p>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2 border-t border-[var(--dashboard-border-subtle)] text-xs text-[var(--dashboard-text-secondary)]">
                  <div className="flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                    <span>Triggered: {formatAlertTimestamp(detail.created_at)}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <MailCheck className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                    <span>
                      {detail.sent_at
                        ? `Email sent: ${formatAlertTimestamp(detail.sent_at)}`
                        : "In-app alert (no email sent)"}
                    </span>
                  </div>
                </div>
              </div>

              {/* Website & Associated Scan */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                    Affected Website
                  </div>
                  {detail.website_id ? (
                    <>
                      <div className="flex items-center gap-2 text-sm font-semibold text-[var(--dashboard-text-primary)]">
                        <Globe className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
                        <span className="truncate">
                          {detail.website_domain || detail.website_name || "Website"}
                        </span>
                      </div>
                      <Link
                        href={`/dashboard/websites/${detail.website_id}`}
                        className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                      >
                        <span>Open Website Workspace</span>
                        <ExternalLink className="w-3 h-3" aria-hidden="true" />
                      </Link>
                    </>
                  ) : (
                    <p className="text-xs text-[var(--dashboard-text-muted)]">
                      No specific website record linked.
                    </p>
                  )}
                </div>

                <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 space-y-2">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                    Associated Scan
                  </div>
                  {detail.scan_id ? (
                    <>
                      <div className="flex flex-wrap items-center gap-2 text-sm font-semibold text-[var(--dashboard-text-primary)]">
                        <FileSearch className="w-4 h-4 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
                        <span>
                          {typeof detail.scan_score === "number"
                            ? `Score ${detail.scan_score}/100`
                            : "Scan Linked"}
                        </span>
                        {detail.scan_risk_level && (
                          <span className="text-xs font-medium text-[var(--dashboard-text-secondary)]">
                            · {detail.scan_risk_level}
                          </span>
                        )}
                      </div>
                      <div className="flex flex-wrap items-center gap-3">
                        <Link
                          href={`/scan/${detail.scan_id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                        >
                          <span>View Full Scan Report</span>
                          <ExternalLink className="w-3 h-3" aria-hidden="true" />
                        </Link>
                        {detail.report_id && (
                          <Link
                            href={`/dashboard/reports?reportId=${encodeURIComponent(detail.report_id)}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-primary)] hover:underline"
                          >
                            <span>Open PDF Report{detail.report_number ? ` (${detail.report_number})` : ""}</span>
                            <ExternalLink className="w-3 h-3" aria-hidden="true" />
                          </Link>
                        )}
                      </div>
                    </>
                  ) : (
                    <p className="text-xs text-[var(--dashboard-text-muted)]">
                      Alert was generated outside an individual scan record.
                    </p>
                  )}
                </div>
              </div>

              {/* Related Findings & Remediation */}
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                    Related Scan Findings & Guidance
                  </h4>
                  {detail.related_findings.length > 0 && (
                    <span className="text-xs text-[var(--dashboard-text-muted)] tabular-nums">
                      {detail.related_findings.length} non-passing{" "}
                      {detail.related_findings.length === 1 ? "check" : "checks"}
                    </span>
                  )}
                </div>

                {detail.findings_redacted_by_plan && (
                  <div className="rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] p-4 flex items-start gap-3">
                    <Lock className="w-4 h-4 text-[var(--dashboard-warning)] mt-0.5 shrink-0" aria-hidden="true" />
                    <div className="space-y-1.5">
                      <p className="text-xs font-semibold text-[var(--dashboard-text-primary)]">
                        Detailed technical remediation is restricted on the Free plan
                      </p>
                      <p className="text-xs text-[var(--dashboard-text-secondary)]">
                        Upgrade to Pro or Business to inspect full check evidence and remediation instructions.
                      </p>
                      <Link
                        href="/dashboard/billing"
                        className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
                      >
                        <span>View Upgrade Plans</span>
                        <ExternalLink className="w-3 h-3" aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                )}

                {detail.related_findings.length === 0 ? (
                  <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 text-xs text-[var(--dashboard-text-secondary)]">
                    {detail.scan_id
                      ? "No failing or warning scan checks were flagged on this linked scan, or detailed checks are unavailable."
                      : "This notification does not carry linked scan check records."}
                  </div>
                ) : (
                  <div className="space-y-3">
                    {detail.related_findings.map((finding) => (
                      <div
                        key={finding.check_id}
                        className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 space-y-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                            {finding.title}
                          </span>
                          <SeverityBadge
                            severity={finding.severity}
                            status={finding.status}
                          />
                        </div>

                        {finding.summary && (
                          <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
                            {finding.summary}
                          </p>
                        )}

                        {finding.why_it_matters && (
                          <div className="text-xs space-y-0.5">
                            <div className="font-semibold text-[var(--dashboard-text-primary)]">
                              Why it matters
                            </div>
                            <p className="text-[var(--dashboard-text-secondary)] leading-relaxed">
                              {finding.why_it_matters}
                            </p>
                          </div>
                        )}

                        {finding.how_to_fix && (
                          <div className="text-xs space-y-0.5 rounded-lg border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] p-3">
                            <div className="font-semibold text-[var(--dashboard-text-primary)]">
                              Recommended fix
                            </div>
                            <p className="text-[var(--dashboard-text-secondary)] leading-relaxed whitespace-pre-wrap">
                              {finding.how_to_fix}
                            </p>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>

        {/* Footer Lifecycle Controls */}
        {detail && (
          <div className="px-5 py-4 border-t border-[var(--dashboard-border)] bg-[var(--dashboard-card)] flex flex-wrap items-center justify-between gap-3 shrink-0">
            <span className="text-[11px] text-[var(--dashboard-text-muted)]">
              Read/dismissed updates alert queue state only; monitoring continues scanning normally.
            </span>

            {canMutate ? (
              <div className="flex flex-wrap items-center gap-2">
                {!isDismissed ? (
                  <>
                    <button
                      type="button"
                      disabled={mutating}
                      onClick={() => onUpdateStatus(detail.id, isUnread ? "read" : "unread")}
                      className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
                    >
                      <Check className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                      <span>{isUnread ? "Mark as Read" : "Mark as Unread"}</span>
                    </button>

                    <button
                      type="button"
                      disabled={mutating}
                      onClick={onRequestDismiss}
                      className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] hover:opacity-90 text-xs font-semibold text-[var(--dashboard-warning)] disabled:opacity-50 cursor-pointer"
                    >
                      <Archive className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Dismiss Alert</span>
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    disabled={mutating}
                    onClick={() => onUpdateStatus(detail.id, "unread")}
                    className="inline-flex items-center gap-1.5 h-9 px-3.5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
                  >
                    <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Restore to Unread</span>
                  </button>
                )}
              </div>
            ) : (
              <span className="text-xs font-medium text-[var(--dashboard-text-muted)]">
                Read-only viewer role
              </span>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
