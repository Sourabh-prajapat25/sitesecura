"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import {
  Users,
  Globe,
  Radio,
  CreditCard,
  ShieldCheck,
  Server,
  Cpu,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  HelpCircle,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { api } from "@/lib/api";
import {
  deriveAiPipelineSummary,
  deriveApiHealthSummary,
  deriveCeleryHealthSummary,
  derivePostgresHealthSummary,
  deriveQueueTelemetry,
  deriveRedisHealthSummary,
  type HealthTone,
} from "@/lib/adminDashboard";
import type { AdminDashboardStats, AdminSystemHealth } from "@/types";

function HealthStatusPill({ label, tone }: { label: string; tone: HealthTone }) {
  const colorClass =
    tone === "success"
      ? "text-emerald-400"
      : tone === "warning"
      ? "text-amber-400"
      : tone === "critical"
      ? "text-red-400"
      : "text-slate-400";

  return (
    <span className={`inline-flex items-center gap-1 font-semibold ${colorClass}`}>
      {tone === "success" && <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />}
      {tone === "warning" && <AlertTriangle className="w-3.5 h-3.5 shrink-0" />}
      {tone === "critical" && <XCircle className="w-3.5 h-3.5 shrink-0" />}
      {tone === "neutral" && <HelpCircle className="w-3.5 h-3.5 shrink-0" />}
      <span>{label}</span>
    </span>
  );
}

export default function AdminDashboardPage() {
  const [stats, setStats] = useState<AdminDashboardStats | null>(null);
  const [health, setHealth] = useState<AdminSystemHealth | null>(null);
  const [statsError, setStatsError] = useState<string | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    setStatsError(null);
    setHealthError(null);

    const [statsRes, healthRes] = await Promise.allSettled([
      api.getAdminDashboard(),
      api.getAdminSystemHealth(),
    ]);

    if (statsRes.status === "fulfilled") {
      setStats(statsRes.value);
    } else {
      console.error("Failed to load admin dashboard:", statsRes.reason);
      setStats(null);
      setStatsError(
        statsRes.reason instanceof Error && statsRes.reason.message
          ? statsRes.reason.message
          : "Failed to load admin dashboard metrics."
      );
    }

    if (healthRes.status === "fulfilled") {
      setHealth(healthRes.value);
    } else {
      console.error("Failed to load system health:", healthRes.reason);
      setHealth(null);
      setHealthError(
        healthRes.reason instanceof Error && healthRes.reason.message
          ? healthRes.reason.message
          : "System health probe unavailable."
      );
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const pgHealth = derivePostgresHealthSummary(health, healthError, loading);
  const redisHealth = deriveRedisHealthSummary(health, healthError, loading);
  const celeryHealth = deriveCeleryHealthSummary(health, healthError, loading);
  const apiHealth = deriveApiHealthSummary(health, healthError, loading);
  const aiPipeline = deriveAiPipelineSummary(health, healthError, loading);
  const queueTelemetry = deriveQueueTelemetry(stats, statsError, health, healthError, loading);

  const formatStatCount = (val?: number | null) => {
    if (statsError) return "Unavailable";
    if (typeof val === "number") return String(val);
    return loading ? "—" : "Unknown";
  };

  return (
    <AdminLayout>
      <div className="space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-white tracking-tight flex items-center gap-2.5">
              <span>Admin Control Center</span>
              <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-sky-950 text-sky-400 border border-sky-800">
                Live Operations
              </span>
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Operational dashboard &amp; real-time telemetry queried from PostgreSQL &amp; Redis.
            </p>
          </div>
          <button
            onClick={() => void loadData()}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold rounded-xl transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>

        {(statsError || healthError) && (
          <div
            role="alert"
            className="rounded-2xl border border-amber-800/80 bg-amber-950/30 px-4 py-3 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-3"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
              <span>
                {statsError && healthError
                  ? `Admin telemetry unavailable (${statsError}; ${healthError}).`
                  : statsError
                  ? `Admin metrics unavailable: ${statsError}`
                  : `System health probe unavailable: ${healthError}`}
              </span>
            </div>
            <button
              type="button"
              onClick={() => void loadData()}
              className="px-2.5 py-1 rounded-lg border border-amber-700/70 bg-amber-900/40 hover:bg-amber-900/60 text-xs font-semibold text-amber-100 cursor-pointer"
            >
              Retry
            </button>
          </div>
        )}

        {/* Primary Operational Metric Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase tracking-wider">User Accounts</span>
              <Users className="w-4 h-4 text-sky-400" />
            </div>
            <p className={`text-3xl font-extrabold ${statsError ? "text-amber-400 text-xl" : "text-white"}`}>
              {formatStatCount(stats?.total_users)}
            </p>
            <div className="flex items-center justify-between text-[11px] pt-1 border-t border-slate-900">
              <span className="text-emerald-400">{formatStatCount(stats?.active_users)} active</span>
              <span className="text-slate-400">+{formatStatCount(stats?.new_users_30d)} last 30d</span>
            </div>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase tracking-wider">Paid Subscriptions</span>
              <CreditCard className="w-4 h-4 text-purple-400" />
            </div>
            <p className={`text-3xl font-extrabold ${statsError ? "text-amber-400 text-xl" : "text-purple-400"}`}>
              {formatStatCount(stats?.active_subscriptions)}
            </p>
            <div className="flex items-center gap-2 text-[11px] text-slate-400 pt-1 border-t border-slate-900">
              <span>Pro: {formatStatCount(stats?.users_by_plan?.pro)}</span>
              <span>•</span>
              <span>Agency: {formatStatCount(stats?.users_by_plan?.agency)}</span>
              <span>•</span>
              <span>Basic: {formatStatCount(stats?.users_by_plan?.basic)}</span>
            </div>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase tracking-wider">Registered Websites</span>
              <Globe className="w-4 h-4 text-emerald-400" />
            </div>
            <p className={`text-3xl font-extrabold ${statsError ? "text-amber-400 text-xl" : "text-white"}`}>
              {formatStatCount(stats?.total_websites)}
            </p>
            <div className="flex items-center justify-between text-[11px] pt-1 border-t border-slate-900">
              <span className={statsError ? "text-amber-400" : "text-emerald-400"}>
                {statsError
                  ? "Monitoring unavailable"
                  : `${formatStatCount(stats?.monitored_websites)} continuous monitoring`}
              </span>
              <span className="text-slate-400">{formatStatCount(stats?.total_organizations)} orgs</span>
            </div>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between text-slate-400">
              <span className="text-xs font-semibold uppercase tracking-wider">Scans Throughput</span>
              <Radio className="w-4 h-4 text-sky-400" />
            </div>
            <p className={`text-3xl font-extrabold ${statsError ? "text-amber-400 text-xl" : "text-sky-400"}`}>
              {statsError ? "Unavailable" : stats ? `${stats.scan_success_rate}%` : "—"}
            </p>
            <div className="flex items-center justify-between text-[11px] pt-1 border-t border-slate-900">
              <span className="text-slate-400">{formatStatCount(stats?.scans_today)} today</span>
              <span className="text-slate-400">{formatStatCount(stats?.scans_this_month)} this month</span>
            </div>
          </div>
        </div>

        {/* Security Operations & AI Subsystem */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-white text-sm">Scan Queue Breakdown</h3>
              <Radio className="w-4 h-4 text-slate-500" />
            </div>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Completed Scans</span>
                <span className="font-mono font-bold text-emerald-400">
                  {formatStatCount(stats?.scans_by_status?.completed)}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Failed Scans</span>
                <span className="font-mono font-bold text-red-400">
                  {formatStatCount(stats?.scans_by_status?.failed)}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Currently Running</span>
                <span className="font-mono font-bold text-sky-400">
                  {formatStatCount(stats?.scans_by_status?.running)}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Queued Scans (DB)</span>
                <span
                  className={`font-mono font-bold ${
                    queueTelemetry.dbQueuedError ? "text-amber-400" : "text-amber-300"
                  }`}
                >
                  {queueTelemetry.dbQueuedValue}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Queued in Redis</span>
                <span
                  className={`font-mono font-bold ${
                    queueTelemetry.redisQueuedError ? "text-red-400" : "text-sky-300"
                  }`}
                >
                  {queueTelemetry.redisQueuedValue}
                </span>
              </div>
            </div>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-white text-sm">AI Subsystem &amp; Inquiries</h3>
              <Cpu className="w-4 h-4 text-purple-400" />
            </div>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Total AI Generations</span>
                <span className="font-mono font-bold text-purple-400">
                  {formatStatCount(stats?.total_ai_generations)}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Open Support Tickets</span>
                <span className="font-mono font-bold text-amber-400">
                  {formatStatCount(stats?.open_support_tickets)}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">New Contact Messages</span>
                <span className="font-mono font-bold text-sky-400">
                  {formatStatCount(stats?.new_contact_messages)}
                </span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">AI Provider Pipeline</span>
                <HealthStatusPill label={aiPipeline.label} tone={aiPipeline.tone} />
              </div>
            </div>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="font-bold text-white text-sm">System Operations</h3>
              <Server className="w-4 h-4 text-emerald-400" />
            </div>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">PostgreSQL</span>
                <HealthStatusPill label={pgHealth.label} tone={pgHealth.tone} />
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60 gap-2">
                <span className="text-slate-300 shrink-0">Alembic Revision</span>
                <span className="font-mono text-slate-300 truncate">{pgHealth.migrationHead}</span>
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">Redis Broker</span>
                <HealthStatusPill label={redisHealth.label} tone={redisHealth.tone} />
              </div>
              <div className="p-2 rounded-xl bg-slate-900/60 space-y-1">
                <div className="flex justify-between items-center">
                  <span className="text-slate-300">Celery &amp; Beat</span>
                  <HealthStatusPill label={celeryHealth.label} tone={celeryHealth.tone} />
                </div>
                {celeryHealth.detail && (
                  <p className="text-[11px] text-slate-400">{celeryHealth.detail}</p>
                )}
              </div>
              <div className="flex justify-between items-center p-2 rounded-xl bg-slate-900/60">
                <span className="text-slate-300">API Gateway &amp; SSRF Guard</span>
                <HealthStatusPill
                  label={apiHealth.label === "Online" ? "Enforced" : apiHealth.label}
                  tone={apiHealth.tone}
                />
              </div>
            </div>
          </div>
        </div>

        {/* Quick Operations Directory */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
          <Link
            href="/admin/users"
            className="p-4 rounded-2xl bg-slate-950 border border-slate-800 hover:border-slate-700 transition-colors space-y-1.5"
          >
            <Users className="w-5 h-5 text-sky-400" />
            <h4 className="font-bold text-white text-xs">Users Management</h4>
            <p className="text-[11px] text-slate-400">Suspend, inspect profiles, and manage account roles.</p>
          </Link>

          <Link
            href="/admin/websites"
            className="p-4 rounded-2xl bg-slate-950 border border-slate-800 hover:border-slate-700 transition-colors space-y-1.5"
          >
            <Globe className="w-5 h-5 text-emerald-400" />
            <h4 className="font-bold text-white text-xs">Websites Registry</h4>
            <p className="text-[11px] text-slate-400">Inspect cross-tenant domains and trigger force scans.</p>
          </Link>

          <Link
            href="/admin/subscriptions"
            className="p-4 rounded-2xl bg-slate-950 border border-slate-800 hover:border-slate-700 transition-colors space-y-1.5"
          >
            <CreditCard className="w-5 h-5 text-purple-400" />
            <h4 className="font-bold text-white text-xs">Plans & Overrides</h4>
            <p className="text-[11px] text-slate-400">Manage subscription tiers with audited manual overrides.</p>
          </Link>

          <Link
            href="/admin/audit-logs"
            className="p-4 rounded-2xl bg-slate-950 border border-slate-800 hover:border-slate-700 transition-colors space-y-1.5"
          >
            <ShieldCheck className="w-5 h-5 text-amber-400" />
            <h4 className="font-bold text-white text-xs">Audit Logs</h4>
            <p className="text-[11px] text-slate-400">Review security modifications and administrative actions.</p>
          </Link>
        </div>
      </div>
    </AdminLayout>
  );
}
