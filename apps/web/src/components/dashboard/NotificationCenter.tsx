"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  Bell,
  Check,
  CheckCheck,
  ExternalLink,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import {
  formatAlertTypeLabel,
  formatRelativeAlertTime,
  isSslExpiryAlertType,
  resolveAlertDestination,
} from "@/lib/alerts";
import type { AlertItem } from "@/types";

export interface NotificationCenterProps {
  isAuthenticated: boolean;
}

const POLL_INTERVAL_MS = 60_000;
const VISIBILITY_STALE_MS = 15_000;

function getSeverityAccent(severity?: string | null): string {
  const s = (severity || "").toLowerCase();
  if (s === "critical" || s === "high") {
    return "text-[var(--dashboard-critical)] bg-[var(--dashboard-critical)]/12 border-[var(--dashboard-critical)]/25";
  }
  if (s === "medium" || s === "warning") {
    return "text-[var(--dashboard-warning)] bg-[var(--dashboard-warning)]/12 border-[var(--dashboard-warning)]/25";
  }
  return "text-[var(--dashboard-info)] bg-[var(--dashboard-info)]/12 border-[var(--dashboard-info)]/25";
}

export function NotificationCenter({ isAuthenticated }: NotificationCenterProps) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [activeCount, setActiveCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [markingAll, setMarkingAll] = useState(false);
  const [markingId, setMarkingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const containerRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);
  const lastFetchedAtRef = useRef<number>(0);

  const fetchSummary = useCallback(
    async (options?: { silent?: boolean; signal?: AbortSignal }) => {
      if (!isAuthenticated) return;
      const silent = options?.silent ?? false;
      if (!silent) setLoading(true);
      setError(null);

      try {
        const res = await api.getAlertsSummary(15, options?.signal);
        if (options?.signal?.aborted) return;
        setAlerts(res.alerts || []);
        setUnreadCount(Math.max(0, res.unread_count || 0));
        setActiveCount(Math.max(0, res.active_count || 0));
        lastFetchedAtRef.current = Date.now();
      } catch (err: unknown) {
        if (
          options?.signal?.aborted ||
          (err instanceof Error && err.name === "AbortError")
        ) {
          return;
        }
        const message =
          err instanceof Error && err.message
            ? err.message
            : "Could not load notifications.";
        setError(message);
      } finally {
        if (!options?.signal?.aborted && !silent) {
          setLoading(false);
        }
      }
    },
    [isAuthenticated]
  );

  // Initial load + active-tab polling + tab visibility sync (never runs signed out)
  useEffect(() => {
    if (!isAuthenticated) {
      setAlerts([]);
      setUnreadCount(0);
      setActiveCount(0);
      setOpen(false);
      return;
    }

    const controller = new AbortController();
    fetchSummary({ signal: controller.signal });

    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        fetchSummary({ silent: true });
      }
    }, POLL_INTERVAL_MS);

    const handleVisibilityChange = () => {
      if (
        document.visibilityState === "visible" &&
        Date.now() - lastFetchedAtRef.current >= VISIBILITY_STALE_MS
      ) {
        fetchSummary({ silent: true });
      }
    };

    const handleExternalSync = () => {
      fetchSummary({ silent: true });
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);
    window.addEventListener("sitesecura:alerts-updated", handleExternalSync);

    return () => {
      controller.abort();
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
      window.removeEventListener("sitesecura:alerts-updated", handleExternalSync);
    };
  }, [isAuthenticated, fetchSummary]);

  // Refresh on open so dropdown always shows fresh state
  useEffect(() => {
    if (open && isAuthenticated) {
      fetchSummary({ silent: alerts.length > 0 });
    }
  }, [open, isAuthenticated, fetchSummary, alerts.length]);

  // Outside click & Escape handling
  useEffect(() => {
    if (!open) return;

    const handlePointerDown = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  const handleMarkOneRead = async (alert: AlertItem, e?: React.MouseEvent) => {
    if (e) {
      e.preventDefault();
      e.stopPropagation();
    }
    if (alert.status !== "unread") return;

    const previousUnread = unreadCount;
    setMarkingId(alert.id);
    setAlerts((prev) =>
      prev.map((item) => (item.id === alert.id ? { ...item, status: "read" } : item))
    );
    setUnreadCount((prev) => Math.max(0, prev - 1));

    try {
      await api.updateAlertStatus(alert.id, "read");
    } catch {
      // Revert optimistic count cleanly if mutation failed
      setAlerts((prev) =>
        prev.map((item) => (item.id === alert.id ? { ...item, status: "unread" } : item))
      );
      setUnreadCount(previousUnread);
      setError("Failed to mark notification as read.");
    } finally {
      setMarkingId(null);
    }
  };

  const handleMarkAllRead = async () => {
    if (unreadCount === 0 || markingAll) return;

    const previousAlerts = alerts;
    const previousUnread = unreadCount;
    setMarkingAll(true);
    setError(null);
    setAlerts((prev) =>
      prev.map((item) => (item.status === "unread" ? { ...item, status: "read" } : item))
    );
    setUnreadCount(0);

    try {
      await api.markAllAlertsRead();
    } catch {
      setAlerts(previousAlerts);
      setUnreadCount(previousUnread);
      setError("Could not mark all notifications as read.");
    } finally {
      setMarkingAll(false);
    }
  };

  const handleSelectAlert = (alert: AlertItem) => {
    if (alert.status === "unread") {
      // Optimistically mark read immediately without blocking navigation
      setAlerts((prev) =>
        prev.map((item) => (item.id === alert.id ? { ...item, status: "read" } : item))
      );
      setUnreadCount((prev) => Math.max(0, prev - 1));
      api.updateAlertStatus(alert.id, "read").catch(() => {});
    }
    setOpen(false);
    router.push(resolveAlertDestination(alert));
  };

  const badgeText = unreadCount > 99 ? "99+" : String(unreadCount);

  return (
    <div ref={containerRef} className="relative">
      <button
        ref={triggerRef}
        type="button"
        data-tour="notification-bell"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={
          unreadCount > 0
            ? `Notifications, ${unreadCount} unread`
            : "Notifications, no unread alerts"
        }
        aria-expanded={open}
        aria-haspopup="dialog"
        className="relative inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] hover:border-[var(--dashboard-border-strong)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
      >
        <Bell className="w-4 h-4" aria-hidden="true" />
        {unreadCount > 0 && (
          <span
            data-testid="notification-unread-badge"
            className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[var(--dashboard-critical)] text-white text-[10px] font-bold leading-none flex items-center justify-center ring-2 ring-[var(--dashboard-bg)] tabular-nums"
          >
            {badgeText}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Security Notifications"
          className="fixed inset-x-3 top-16 sm:inset-x-auto sm:top-full sm:absolute sm:right-0 sm:mt-2 sm:w-[380px] z-50 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)] overflow-hidden"
        >
          {/* Header */}
          <div className="flex items-center justify-between gap-2 px-4 py-3 border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card)]">
            <div className="flex items-center gap-2 min-w-0">
              <span className="text-sm font-semibold text-[var(--dashboard-text-primary)] truncate">
                Notifications
              </span>
              {unreadCount > 0 && (
                <span className="px-2 py-0.5 rounded-full bg-[var(--dashboard-primary)]/15 text-[var(--dashboard-cyan)] text-[11px] font-semibold tabular-nums">
                  {unreadCount} new
                </span>
              )}
            </div>

            <div className="flex items-center gap-1 shrink-0">
              {unreadCount > 0 && (
                <button
                  type="button"
                  onClick={handleMarkAllRead}
                  disabled={markingAll}
                  className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-medium text-[var(--dashboard-cyan)] hover:bg-[var(--dashboard-card-hover)] disabled:opacity-50 transition-colors cursor-pointer"
                >
                  {markingAll ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <CheckCheck className="w-3.5 h-3.5" aria-hidden="true" />
                  )}
                  Mark all read
                </button>
              )}

              <button
                type="button"
                onClick={() => fetchSummary({ silent: false })}
                aria-label="Refresh notifications"
                className="inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
              >
                <RefreshCw
                  className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`}
                  aria-hidden="true"
                />
              </button>

              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close notifications"
                className="sm:hidden inline-flex h-7 w-7 items-center justify-center rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
              >
                <X className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Non-blocking inline error */}
          {error && (
            <div className="px-4 py-2.5 border-b border-[var(--dashboard-critical)]/25 bg-[var(--dashboard-critical)]/10 flex items-center justify-between gap-2 text-xs">
              <span className="text-[var(--dashboard-text-secondary)] truncate">{error}</span>
              <button
                type="button"
                onClick={() => fetchSummary({ silent: false })}
                className="shrink-0 font-semibold text-[var(--dashboard-cyan)] hover:underline cursor-pointer"
              >
                Retry
              </button>
            </div>
          )}

          {/* Body */}
          <div className="max-h-[min(65dvh,420px)] overflow-y-auto divide-y divide-[var(--dashboard-border-subtle)]">
            {loading && alerts.length === 0 ? (
              <div className="py-10 text-center space-y-2">
                <Loader2 className="w-5 h-5 mx-auto text-[var(--dashboard-cyan)] animate-spin" />
                <p className="text-xs text-[var(--dashboard-text-muted)]">
                  Loading security alerts...
                </p>
              </div>
            ) : alerts.length === 0 ? (
              <div className="py-10 px-4 text-center space-y-2">
                <div className="w-10 h-10 mx-auto rounded-full bg-[var(--dashboard-success)]/12 text-[var(--dashboard-success)] flex items-center justify-center">
                  <ShieldCheck className="w-5 h-5" />
                </div>
                <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                  You&apos;re all caught up
                </p>
                <p className="text-xs text-[var(--dashboard-text-muted)] max-w-[260px] mx-auto">
                  Security alerts for score changes, SSL renewals, and uptime incidents appear here.
                </p>
              </div>
            ) : (
              alerts.map((alert) => {
                const isUnread = alert.status === "unread";
                const isSsl = isSslExpiryAlertType(alert.type);
                const sevClass = getSeverityAccent(alert.severity);
                return (
                  <div
                    key={alert.id}
                    onClick={() => handleSelectAlert(alert)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        handleSelectAlert(alert);
                      }
                    }}
                    className={`w-full text-left px-4 py-3 flex items-start gap-3 transition-colors cursor-pointer outline-none focus-visible:bg-[var(--dashboard-card-hover)] ${
                      isUnread
                        ? "bg-[var(--dashboard-primary)]/[0.06] hover:bg-[var(--dashboard-card-hover)]"
                        : "hover:bg-[var(--dashboard-card-hover)] opacity-85"
                    }`}
                  >
                    <div
                      className={`mt-0.5 w-8 h-8 rounded-lg border flex items-center justify-center shrink-0 ${sevClass}`}
                    >
                      {alert.severity === "critical" || alert.severity === "high" ? (
                        <ShieldAlert className="w-4 h-4" aria-hidden="true" />
                      ) : (
                        <AlertTriangle className="w-4 h-4" aria-hidden="true" />
                      )}
                    </div>

                    <div className="flex-1 min-w-0 space-y-1">
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-xs font-semibold text-[var(--dashboard-text-primary)] leading-snug line-clamp-1">
                          {alert.title}
                        </p>
                        {isUnread && (
                          <span
                            className="mt-1 w-2 h-2 rounded-full bg-[var(--dashboard-cyan)] shrink-0"
                            aria-label="Unread alert"
                          />
                        )}
                      </div>

                      <p className="text-xs text-[var(--dashboard-text-secondary)] line-clamp-2 leading-relaxed">
                        {alert.message}
                      </p>

                      <div className="flex items-center justify-between gap-2 pt-0.5">
                        <div className="flex items-center gap-1.5 text-[11px] text-[var(--dashboard-text-muted)]">
                          <span
                            className={`px-1.5 py-0.2 rounded font-medium ${
                              isSsl
                                ? "bg-[var(--dashboard-warning)]/12 text-[var(--dashboard-warning)]"
                                : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)]"
                            }`}
                          >
                            {formatAlertTypeLabel(alert.type)}
                          </span>
                          <span>·</span>
                          <span>{formatRelativeAlertTime(alert.created_at)}</span>
                        </div>

                        {isUnread && (
                          <button
                            type="button"
                            onClick={(e) => handleMarkOneRead(alert, e)}
                            disabled={markingId === alert.id}
                            aria-label={`Mark "${alert.title}" as read`}
                            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium text-[var(--dashboard-cyan)] hover:bg-[var(--dashboard-card-elevated)] disabled:opacity-50 transition-colors cursor-pointer"
                          >
                            <Check className="w-3 h-3" aria-hidden="true" />
                            Mark read
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Footer */}
          <div className="px-4 py-2.5 border-t border-[var(--dashboard-border)] bg-[var(--dashboard-card)] flex items-center justify-between gap-2">
            <span className="text-[11px] text-[var(--dashboard-text-muted)]">
              {activeCount > 0 ? `${activeCount} active` : "No active alerts"}
            </span>
            <Link
              href="/dashboard/alerts"
              onClick={() => setOpen(false)}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--dashboard-cyan)] hover:underline"
            >
              View all alerts
              <ExternalLink className="w-3 h-3" aria-hidden="true" />
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
