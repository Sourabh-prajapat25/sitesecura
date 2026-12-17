"use client";

import React, { useEffect } from "react";
import { Archive, X } from "lucide-react";

export interface DismissAlertModalProps {
  open: boolean;
  count: number;
  alertTitle?: string | null;
  submitting: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

export function DismissAlertModal({
  open,
  count,
  alertTitle,
  submitting,
  onClose,
  onConfirm,
}: DismissAlertModalProps) {
  useEffect(() => {
    if (!open) return;
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKey);
    return () => window.removeEventListener("keydown", handleKey);
  }, [open, submitting, onClose]);

  if (!open) return null;

  const isBulk = count > 1;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="dismiss-alert-modal-title"
      data-testid="dismiss-alert-modal"
    >
      <div
        className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
        onClick={() => {
          if (!submitting) onClose();
        }}
        aria-hidden="true"
      />

      <div className="relative z-10 w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] p-6 shadow-[var(--dashboard-shadow)] space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-warning-bg)] border border-[var(--dashboard-warning-border)] flex items-center justify-center shrink-0">
              <Archive className="w-5 h-5 text-[var(--dashboard-warning)]" aria-hidden="true" />
            </div>
            <div>
              <h2
                id="dismiss-alert-modal-title"
                className="text-base font-bold text-[var(--dashboard-text-primary)]"
              >
                {isBulk ? `Dismiss ${count} Selected Alerts?` : "Dismiss Security Alert?"}
              </h2>
              <p className="text-xs text-[var(--dashboard-text-muted)] mt-0.5">
                Archive {isBulk ? "these notifications" : "this notification"} from your active queue
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        {!isBulk && alertTitle && (
          <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] px-3.5 py-2.5 text-sm font-medium text-[var(--dashboard-text-primary)] break-words">
            {alertTitle}
          </div>
        )}

        <p className="text-xs leading-relaxed text-[var(--dashboard-text-secondary)]">
          Dismissing moves {isBulk ? "these alerts" : "this alert"} to the{" "}
          <span className="font-semibold text-[var(--dashboard-text-primary)]">Dismissed</span>{" "}
          tab so you can focus on active items. Dismissing does{" "}
          <span className="font-semibold text-[var(--dashboard-text-primary)]">not</span>{" "}
          mark the underlying website finding as resolved — future monitoring scans will still
          notify you if issues remain or recur. You can restore dismissed alerts anytime.
        </p>

        <div className="flex items-center justify-end gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="h-10 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] transition-colors cursor-pointer disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={submitting}
            data-testid="confirm-dismiss-btn"
            className="h-10 px-4 rounded-xl bg-[var(--dashboard-warning)] hover:opacity-90 text-xs font-semibold text-slate-950 transition-opacity cursor-pointer disabled:opacity-50"
          >
            {submitting
              ? "Dismissing..."
              : isBulk
                ? `Dismiss ${count} Alerts`
                : "Dismiss Alert"}
          </button>
        </div>
      </div>
    </div>
  );
}
