"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Globe, ShieldCheck, AlertTriangle, ArrowUpRight, RefreshCw, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { SubscriptionInfo } from "@/types";

interface ResourceUsageCardProps {
  onUpgradeClick?: () => void;
  className?: string;
}

export function ResourceUsageCard({ onUpgradeClick, className = "" }: ResourceUsageCardProps) {
  const [billing, setBilling] = useState<SubscriptionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchUsage = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getBilling();
      setBilling(data);
    } catch (err: any) {
      setError(err.message || "Failed to load resource utilization data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsage();
  }, []);

  if (loading) {
    return (
      <div className={`bg-white dark:bg-[#111C2E] p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm animate-pulse ${className}`}>
        <div className="flex items-center justify-between mb-4">
          <div className="h-4 bg-slate-200 dark:bg-slate-800 rounded w-40" />
          <div className="h-6 bg-slate-200 dark:bg-slate-800 rounded w-20" />
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div className="space-y-2">
            <div className="h-3 bg-slate-200 dark:bg-slate-800 rounded w-28" />
            <div className="h-6 bg-slate-200 dark:bg-slate-800 rounded w-24" />
            <div className="h-2 bg-slate-200 dark:bg-slate-800 rounded-full w-full" />
          </div>
          <div className="space-y-2">
            <div className="h-3 bg-slate-200 dark:bg-slate-800 rounded w-28" />
            <div className="h-6 bg-slate-200 dark:bg-slate-800 rounded w-24" />
            <div className="h-2 bg-slate-200 dark:bg-slate-800 rounded-full w-full" />
          </div>
        </div>
      </div>
    );
  }

  if (error || !billing) {
    return (
      <div className={`bg-white dark:bg-[#111C2E] p-5 rounded-2xl border border-rose-200 dark:border-rose-900/50 shadow-sm ${className}`}>
        <div className="flex items-center justify-between text-xs">
          <div className="flex items-center gap-2 text-rose-600 dark:text-rose-400">
            <AlertTriangle className="w-4 h-4" />
            <span className="font-semibold">Unable to load plan resource utilization.</span>
          </div>
          <button
            type="button"
            onClick={fetchUsage}
            className="inline-flex items-center gap-1 px-2.5 py-1 text-slate-700 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white bg-slate-100 dark:bg-slate-800 rounded-lg transition-colors cursor-pointer"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Retry</span>
          </button>
        </div>
      </div>
    );
  }

  // Authoritative limits and current usage from backend SubscriptionInfo
  const { max_websites, used_websites, max_scans_per_month, used_scans, plan, current_period_end } = billing;

  const websitesPct = max_websites > 0 ? Math.min(Math.round((used_websites / max_websites) * 100), 100) : 0;
  const scansPct = max_scans_per_month > 0 ? Math.min(Math.round((used_scans / max_scans_per_month) * 100), 100) : 0;

  const websitesRemaining = Math.max(0, max_websites - used_websites);
  const scansRemaining = Math.max(0, max_scans_per_month - used_scans);

  const isWebsitesAtLimit = used_websites >= max_websites;
  const isScansAtLimit = used_scans >= max_scans_per_month;
  const isNearLimit = websitesPct >= 80 || scansPct >= 80;

  const getBarColor = (pct: number) => {
    if (pct >= 100) return "bg-rose-500";
    if (pct >= 90) return "bg-orange-500";
    if (pct >= 75) return "bg-amber-500";
    return "bg-sky-500";
  };

  const formattedResetDate = current_period_end
    ? new Date(current_period_end).toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
        year: "numeric",
      })
    : null;

  return (
    <div className={`bg-white dark:bg-[#111C2E] p-5 sm:p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm ${className}`}>
      {/* Header with Plan Badge & Quota summary */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-5 pb-4 border-b border-slate-100 dark:border-slate-800/80">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white uppercase tracking-wider">
              Plan Resource Quotas
            </h2>
            <span className="text-[11px] font-extrabold uppercase px-2 py-0.5 rounded-full bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-sky-300 border border-sky-200 dark:border-sky-800">
              {plan} Tier
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
            Real-time domain slots and monthly scanner capacity provisioned for your organization.
          </p>
        </div>

        {isNearLimit && (
          <div className="flex items-center gap-2">
            {onUpgradeClick ? (
              <button
                type="button"
                onClick={onUpgradeClick}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-gradient-to-r from-sky-600 to-cyan-600 hover:from-sky-500 hover:to-cyan-500 text-white font-semibold text-xs rounded-xl shadow-xs transition-colors cursor-pointer"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>Upgrade Plan</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            ) : (
              <Link
                href="/pricing"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-sky-600 hover:bg-sky-500 text-white font-semibold text-xs rounded-xl shadow-xs transition-colors"
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>Upgrade Plan</span>
                <ArrowUpRight className="w-3.5 h-3.5" />
              </Link>
            )}
          </div>
        )}
      </div>

      {/* Two Resource Columns: Websites and Scans */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Resource 1: Monitored Websites */}
        <div className="space-y-2 p-3.5 rounded-xl bg-slate-50/60 dark:bg-slate-900/40 border border-slate-100 dark:border-slate-800">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-1.5 font-bold text-slate-800 dark:text-slate-200">
              <Globe className="w-3.5 h-3.5 text-sky-500" />
              <span>Registered Domains</span>
            </div>
            <span className="font-extrabold text-slate-900 dark:text-white tabular-nums">
              {used_websites} / {max_websites}
            </span>
          </div>

          {/* Progress Bar */}
          <div className="w-full h-2 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 rounded-full ${getBarColor(websitesPct)}`}
              style={{ width: `${websitesPct}%` }}
              role="progressbar"
              aria-valuenow={used_websites}
              aria-valuemin={0}
              aria-valuemax={max_websites}
            />
          </div>

          <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
            <span>
              {isWebsitesAtLimit ? (
                <strong className="text-rose-500 dark:text-rose-400 font-semibold">
                  Domain quota reached. Upgrade to add more.
                </strong>
              ) : (
                `${websitesRemaining} available slot${websitesRemaining === 1 ? "" : "s"}`
              )}
            </span>
            <span className="font-medium tabular-nums">{websitesPct}% used</span>
          </div>
        </div>

        {/* Resource 2: Monthly Scans */}
        <div className="space-y-2 p-3.5 rounded-xl bg-slate-50/60 dark:bg-slate-900/40 border border-slate-100 dark:border-slate-800">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-1.5 font-bold text-slate-800 dark:text-slate-200">
              <ShieldCheck className="w-3.5 h-3.5 text-emerald-500" />
              <span>Monthly Scans</span>
            </div>
            <span className="font-extrabold text-slate-900 dark:text-white tabular-nums">
              {used_scans} / {max_scans_per_month}
            </span>
          </div>

          {/* Progress Bar */}
          <div className="w-full h-2 bg-slate-200 dark:bg-slate-800 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all duration-300 rounded-full ${getBarColor(scansPct)}`}
              style={{ width: `${scansPct}%` }}
              role="progressbar"
              aria-valuenow={used_scans}
              aria-valuemin={0}
              aria-valuemax={max_scans_per_month}
            />
          </div>

          <div className="flex items-center justify-between text-[11px] text-slate-500 dark:text-slate-400">
            <span>
              {isScansAtLimit ? (
                <strong className="text-rose-500 dark:text-rose-400 font-semibold">
                  Monthly scan quota reached.
                </strong>
              ) : (
                `${scansRemaining} scan${scansRemaining === 1 ? "" : "s"} left`
              )}
              {formattedResetDate && ` • Resets ${formattedResetDate}`}
            </span>
            <span className="font-medium tabular-nums">{scansPct}% used</span>
          </div>
        </div>
      </div>
    </div>
  );
}
