"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Clock,
  Cpu,
  Info,
  Lock,
  RefreshCw,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import type { AiNormalizedError, AiStackApplicability } from "@/types";
import { getApplicabilityMeta } from "@/lib/aiAdvisor";

export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export function useModalDialogFocus(params: {
  isOpen: boolean;
  onClose: () => void;
  dialogRef: React.RefObject<HTMLElement | null>;
  initialFocusRef?: React.RefObject<HTMLElement | null>;
}): void {
  const { isOpen, onClose, dialogRef, initialFocusRef } = params;
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  useEffect(() => {
    if (!isOpen) return;
    const previousFocus = document.activeElement as HTMLElement | null;
    const focusTimer = window.setTimeout(() => {
      if (initialFocusRef?.current) {
        initialFocusRef.current.focus();
      } else {
        dialogRef.current?.focus();
      }
    }, 10);

    const getFocusable = (): HTMLElement[] => {
      const root = dialogRef.current;
      if (!root) return [];
      const selector = [
        "a[href]",
        "button:not([disabled])",
        "select:not([disabled])",
        "textarea:not([disabled])",
        "input:not([disabled])",
        "[tabindex]:not([tabindex='-1'])",
      ].join(",");
      return Array.from(root.querySelectorAll<HTMLElement>(selector)).filter(
        (el) => el.offsetParent !== null || el === document.activeElement
      );
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onCloseRef.current();
        return;
      }
      if (e.key === "Tab") {
        const focusables = getFocusable();
        if (focusables.length === 0) {
          e.preventDefault();
          return;
        }
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        const active = document.activeElement as HTMLElement | null;
        if (e.shiftKey) {
          if (!active || !dialogRef.current?.contains(active) || active === first) {
            e.preventDefault();
            last.focus();
          }
        } else if (!active || !dialogRef.current?.contains(active) || active === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", handleKeyDown);
      previousFocus?.focus?.();
    };
  }, [isOpen, dialogRef, initialFocusRef]);
}

export function useRetryCountdown(error: AiNormalizedError | null): number {
  const [secondsLeft, setSecondsLeft] = useState<number>(0);

  useEffect(() => {
    const initial =
      error?.retryAfterSeconds && error.retryAfterSeconds > 0
        ? Math.min(60, Math.ceil(error.retryAfterSeconds))
        : 0;
    setSecondsLeft(initial);
    if (initial <= 0) return;

    const timer = window.setInterval(() => {
      setSecondsLeft((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [error]);

  return secondsLeft;
}

interface AiErrorAlertProps {
  error: AiNormalizedError;
  onRetry?: () => void;
  onUpgrade?: () => void;
  cooldownRemaining?: number;
  compact?: boolean;
}

export function AiErrorAlert({
  error,
  onRetry,
  onUpgrade,
  cooldownRemaining = 0,
  compact = false,
}: AiErrorAlertProps) {
  const isWaiting = error.code === "AI_GENERATION_IN_PROGRESS";
  const isQuotaOrPlan =
    error.code === "AI_QUOTA_EXCEEDED" || error.code === "AI_FEATURE_REQUIRED";
  const isIncomplete = error.code === "SCAN_NOT_COMPLETED";

  const toneClass = isWaiting
    ? "bg-amber-50 dark:bg-amber-950/40 border-amber-200 dark:border-amber-900/60 text-amber-900 dark:text-amber-200"
    : "bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-900/60 text-rose-900 dark:text-rose-200";

  const heading = isWaiting
    ? "Analysis Already Running"
    : error.code === "AI_QUOTA_EXCEEDED"
    ? "Monthly AI Quota Reached"
    : error.code === "AI_FEATURE_REQUIRED"
    ? "Pro or Agency Plan Required"
    : isIncomplete
    ? "Scan Not Completed"
    : error.code === "AI_FEATURE_DISABLED"
    ? "Security Advisor Disabled"
    : "Security Advisor Notice";

  return (
    <div
      role="alert"
      aria-live="assertive"
      className={`rounded-xl border ${compact ? "p-3" : "p-4"} text-xs space-y-2 ${toneClass}`}
    >
      <div className="flex items-start gap-2.5">
        {isWaiting ? (
          <Clock className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
        ) : isQuotaOrPlan ? (
          <Lock className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
        ) : isIncomplete ? (
          <Info className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
        ) : (
          <AlertTriangle className="w-4 h-4 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" aria-hidden="true" />
        )}
        <div className="min-w-0 flex-1 space-y-1">
          <p className="font-bold">{heading}</p>
          <p className="leading-relaxed opacity-95 break-words">{error.message}</p>
          {typeof error.quotaUsed === "number" && typeof error.quotaLimit === "number" && (
            <p className="text-[11px] font-medium opacity-85">
              Usage: {error.quotaUsed} of {error.quotaLimit} monthly requests used.
            </p>
          )}
        </div>
      </div>

      {(error.retryable && onRetry) || (isQuotaOrPlan && onUpgrade) ? (
        <div className="flex flex-wrap items-center gap-2 pl-6">
          {error.retryable && onRetry && (
            <button
              type="button"
              onClick={onRetry}
              disabled={cooldownRemaining > 0}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white dark:bg-slate-900 border border-slate-300 dark:border-slate-700 text-slate-800 dark:text-slate-100 font-bold text-[11px] hover:bg-slate-50 dark:hover:bg-slate-800 transition-colors disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <RefreshCw className="w-3 h-3" aria-hidden="true" />
              <span>
                {cooldownRemaining > 0 ? `Retry in ${cooldownRemaining}s` : "Retry Analysis"}
              </span>
            </button>
          )}

          {isQuotaOrPlan && onUpgrade && (
            <button
              type="button"
              onClick={onUpgrade}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-700 hover:bg-sky-800 text-white font-bold text-[11px] transition-colors focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <span>View Upgrade Options</span>
            </button>
          )}
        </div>
      ) : null}
    </div>
  );
}

interface AiStackMetadataBadgesProps {
  implementationOwner?: string | null;
  stackApplicability?: AiStackApplicability | null;
  detectedStackContext?: string[] | null;
}

export function AiStackMetadataBadges({
  implementationOwner,
  stackApplicability,
  detectedStackContext,
}: AiStackMetadataBadgesProps) {
  const applicability = getApplicabilityMeta(stackApplicability);
  const stackList = Array.isArray(detectedStackContext) ? detectedStackContext : [];

  if (!implementationOwner && !applicability && stackList.length === 0) {
    return null;
  }

  return (
    <div className="p-3.5 bg-slate-50/90 dark:bg-slate-800/40 rounded-xl border border-slate-200/80 dark:border-slate-700/80 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        {implementationOwner && (
          <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-slate-800 dark:text-slate-200 font-semibold text-[11px]">
            <UserCheck className="w-3.5 h-3.5 text-sky-600 dark:text-sky-400 shrink-0" aria-hidden="true" />
            <span>Owner: {implementationOwner}</span>
          </span>
        )}

        {applicability && (
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border font-semibold text-[11px] ${applicability.toneClass}`}
            title={applicability.description}
          >
            <ShieldCheck className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>{applicability.label}</span>
          </span>
        )}
      </div>

      {applicability && (
        <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">
          {applicability.description}
        </p>
      )}

      {stackList.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-200/70 dark:border-slate-700/70">
          <span className="inline-flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mr-1">
            <Cpu className="w-3 h-3" aria-hidden="true" />
            <span>Detected Stack:</span>
          </span>
          {stackList.map((tech) => (
            <span
              key={tech}
              className="px-2 py-0.5 rounded-md bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-700 text-[11px] font-semibold text-slate-700 dark:text-slate-200"
            >
              {tech}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
