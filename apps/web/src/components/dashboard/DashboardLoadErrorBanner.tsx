"use client";

import React from "react";
import Link from "next/link";
import { AlertTriangle, RefreshCw, ShieldAlert } from "lucide-react";
import { ApiHttpError } from "@/lib/api";

export interface DashboardLoadError {
  status?: number;
  message: string;
}

export function extractDashboardLoadError(err: unknown, fallbackMessage: string): DashboardLoadError {
  if (err instanceof ApiHttpError) {
    if (err.status === 401) {
      return {
        status: 401,
        message: "Your authentication session could not be verified. Please sign in again or retry.",
      };
    }
    if (err.status === 403) {
      return {
        status: 403,
        message: err.message || "You do not have permission to view this workspace resource.",
      };
    }
    if (err.status >= 500) {
      return {
        status: err.status,
        message: err.message || "The authentication or API service is temporarily unavailable.",
      };
    }
    return {
      status: err.status,
      message: err.message || fallbackMessage,
    };
  }
  if (err instanceof Error && err.message) {
    return { message: err.message };
  }
  return { message: fallbackMessage };
}

interface DashboardLoadErrorBannerProps {
  title?: string;
  error: DashboardLoadError;
  onRetry?: () => void;
  compact?: boolean;
}

export function DashboardLoadErrorBanner({
  title,
  error,
  onRetry,
  compact = false,
}: DashboardLoadErrorBannerProps) {
  const isAuthError = error.status === 401 || error.status === 403;
  const resolvedTitle =
    title ||
    (error.status === 401
      ? "Authentication verification failed"
      : error.status === 403
      ? "Access denied"
      : "Unable to load workspace data");

  return (
    <div
      role="alert"
      className={`${
        compact ? "p-4" : "p-5"
      } rounded-2xl bg-red-50 dark:bg-red-950/35 border border-red-200 dark:border-red-900/60 text-red-900 dark:text-red-200 flex flex-col sm:flex-row sm:items-center justify-between gap-4`}
    >
      <div className="flex items-start gap-3">
        {isAuthError ? (
          <ShieldAlert className="w-5 h-5 text-red-600 dark:text-red-400 shrink-0 mt-0.5" />
        ) : (
          <AlertTriangle className="w-5 h-5 text-red-600 dark:text-red-400 shrink-0 mt-0.5" />
        )}
        <div className="space-y-0.5">
          <p className="text-sm font-bold">{resolvedTitle}</p>
          <p className="text-xs text-red-700 dark:text-red-300 leading-relaxed">{error.message}</p>
        </div>
      </div>

      <div className="flex items-center gap-2 shrink-0">
        {error.status === 401 && (
          <Link
            href="/login"
            className="inline-flex items-center px-3 py-1.5 rounded-xl bg-red-600 hover:bg-red-700 text-white text-xs font-semibold shadow-xs transition-colors"
          >
            Sign in again
          </Link>
        )}
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-red-200 dark:border-red-800 bg-white dark:bg-slate-900 hover:bg-red-50 dark:hover:bg-red-950/50 text-red-700 dark:text-red-200 text-xs font-semibold transition-colors cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Retry</span>
          </button>
        )}
      </div>
    </div>
  );
}
