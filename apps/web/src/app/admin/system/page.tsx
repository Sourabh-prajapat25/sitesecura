"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Server,
  Database,
  Cpu,
  Mail,
  RefreshCw,
  CheckCircle2,
  AlertTriangle,
  Layers,
  XCircle,
  HelpCircle,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { api } from "@/lib/api";
import {
  deriveApiHealthSummary,
  deriveCeleryHealthSummary,
  derivePostgresHealthSummary,
  deriveRedisHealthSummary,
  type HealthTone,
} from "@/lib/adminDashboard";
import type { AdminSystemHealth } from "@/types";

function SystemStatusBadge({ label, tone }: { label: string; tone: HealthTone }) {
  const colorClass =
    tone === "success"
      ? "text-emerald-400"
      : tone === "warning"
      ? "text-amber-400"
      : tone === "critical"
      ? "text-red-400"
      : "text-slate-400";

  return (
    <div className="flex items-center gap-2 pt-1">
      {tone === "success" && <CheckCircle2 className={`w-5 h-5 shrink-0 ${colorClass}`} />}
      {tone === "warning" && <AlertTriangle className={`w-5 h-5 shrink-0 ${colorClass}`} />}
      {tone === "critical" && <XCircle className={`w-5 h-5 shrink-0 ${colorClass}`} />}
      {tone === "neutral" && <HelpCircle className={`w-5 h-5 shrink-0 ${colorClass}`} />}
      <span className={`font-bold text-base ${tone === "success" ? "text-white" : colorClass}`}>
        {label}
      </span>
    </div>
  );
}

export default function AdminSystemPage() {
  const [health, setHealth] = useState<AdminSystemHealth | null>(null);
  const [templates, setTemplates] = useState<any[]>([]);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [templatesError, setTemplatesError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadSystemInfo = useCallback(async () => {
    setLoading(true);
    setHealthError(null);
    setTemplatesError(null);

    const [healthRes, templatesRes] = await Promise.allSettled([
      api.getAdminSystemHealth(),
      api.getAdminEmailTemplates(),
    ]);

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

    if (templatesRes.status === "fulfilled") {
      setTemplates(templatesRes.value?.templates || []);
    } else {
      console.error("Failed to load email templates:", templatesRes.reason);
      setTemplates([]);
      setTemplatesError(
        templatesRes.reason instanceof Error && templatesRes.reason.message
          ? templatesRes.reason.message
          : "Failed to load email templates."
      );
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    void loadSystemInfo();
  }, [loadSystemInfo]);

  const pgHealth = derivePostgresHealthSummary(health, healthError, loading);
  const redisHealth = deriveRedisHealthSummary(health, healthError, loading);
  const celeryHealth = deriveCeleryHealthSummary(health, healthError, loading);
  const apiHealth = deriveApiHealthSummary(health, healthError, loading);

  const queuesList =
    health?.celery?.queues && health.celery.queues.length > 0
      ? health.celery.queues.join(", ")
      : healthError
      ? "Unavailable"
      : loading
      ? "Loading..."
      : "Unknown";

  const aiProviders = Array.isArray((health?.ai_providers as any)?.providers)
    ? ((health?.ai_providers as any).providers as any[])
    : [];

  return (
    <AdminLayout>
      <div className="space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold text-white tracking-tight">System Infrastructure &amp; Health</h1>
            <p className="text-xs text-slate-400 mt-1">
              Live probes for PostgreSQL database, Alembic schema revision, Redis queues, Celery workers, and AI providers.
            </p>
          </div>
          <button
            onClick={() => void loadSystemInfo()}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-300 text-xs font-semibold rounded-xl transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Probe Health</span>
          </button>
        </div>

        {(healthError || templatesError) && (
          <div
            role="alert"
            className="rounded-2xl border border-amber-800/80 bg-amber-950/30 px-4 py-3 text-xs text-amber-200 flex flex-wrap items-center justify-between gap-3"
          >
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
              <span>
                {healthError
                  ? `System health probe unavailable: ${healthError}`
                  : `Email templates probe unavailable: ${templatesError}`}
              </span>
            </div>
            <button
              type="button"
              onClick={() => void loadSystemInfo()}
              className="px-2.5 py-1 rounded-lg border border-amber-700/70 bg-amber-900/40 hover:bg-amber-900/60 text-xs font-semibold text-amber-100 cursor-pointer"
            >
              Retry
            </button>
          </div>
        )}

        {/* Infrastructure Probes Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">PostgreSQL DB</span>
              <Database className="w-4 h-4 text-sky-400" />
            </div>
            <SystemStatusBadge label={pgHealth.label} tone={pgHealth.tone} />
            <p className="text-[11px] text-slate-400 font-mono">
              Head: {pgHealth.migrationHead}
            </p>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Redis Broker</span>
              <Layers className="w-4 h-4 text-red-400" />
            </div>
            <SystemStatusBadge label={redisHealth.label} tone={redisHealth.tone} />
            <p className="text-[11px] text-slate-400 font-mono">
              Queue depth: {redisHealth.queueDepthLabel}
            </p>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Celery &amp; Beat</span>
              <Cpu className="w-4 h-4 text-purple-400" />
            </div>
            <SystemStatusBadge label={celeryHealth.label} tone={celeryHealth.tone} />
            <p className="text-[11px] text-slate-400">
              {celeryHealth.workersLabel} &middot; Beat: {celeryHealth.beatLabel}
            </p>
            <p className="text-[11px] text-slate-500">
              Queues: {queuesList}
            </p>
          </div>

          <div className="bg-slate-950 p-5 rounded-2xl border border-slate-800 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-400 uppercase tracking-wider">FastAPI Server</span>
              <Server className="w-4 h-4 text-emerald-400" />
            </div>
            <SystemStatusBadge label={apiHealth.label} tone={apiHealth.tone} />
            <p className="text-[11px] text-slate-400 font-mono">
              {apiHealth.detail}
            </p>
          </div>
        </div>

        {/* AI Providers Fallback Chain Status */}
        <div className="bg-slate-950 p-6 rounded-2xl border border-slate-800 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-white text-sm flex items-center gap-2">
              <Cpu className="w-4 h-4 text-purple-400" /> AI Provider Orchestration &amp; Health Chain
            </h3>
            <span className="text-[11px] font-semibold text-emerald-400">Zero Secret Leakage Guaranteed</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs">
            {aiProviders.length > 0 ? (
              aiProviders.map((p: any, idx: number) => {
                const priorityLabel = idx === 0 ? "Primary" : idx === 1 ? "Secondary" : "Fallback";
                const badgeColor =
                  idx === 0
                    ? "bg-sky-950 text-sky-400 border-sky-800"
                    : idx === 1
                    ? "bg-amber-950 text-amber-400 border-amber-800"
                    : "bg-purple-950 text-purple-400 border-purple-800";
                const isConfigured = p.status === "configured";
                const isHealthy = p.health === "healthy";

                return (
                  <div key={p.name} className="p-4 rounded-xl bg-slate-900/60 border border-slate-800/80 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-white capitalize">{p.name}</span>
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${badgeColor}`}>
                        {priorityLabel}
                      </span>
                    </div>
                    <div>
                      <span className="text-[10px] text-slate-500 font-semibold uppercase tracking-wider">Model ID:</span>
                      <p className="text-slate-300 font-mono text-[11px] font-medium break-all">{p.model || "—"}</p>
                    </div>
                    <div className="flex items-center justify-between pt-1 border-t border-slate-800/60 text-[11px]">
                      <span className="text-slate-400">Configuration:</span>
                      <span className={`font-semibold capitalize ${isConfigured ? "text-emerald-400" : "text-slate-500"}`}>
                        {isConfigured ? "Configured" : p.status || "Unconfigured"}
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-slate-400">Runtime Health:</span>
                      <div className={`flex items-center gap-1 font-semibold ${isHealthy ? "text-emerald-400" : isConfigured ? "text-amber-400" : "text-slate-500"}`}>
                        {isHealthy ? <CheckCircle2 className="w-3.5 h-3.5" /> : <AlertTriangle className="w-3.5 h-3.5" />}
                        <span className="capitalize">{p.health || (isConfigured ? "available" : "Unknown")}</span>
                      </div>
                    </div>
                  </div>
                );
              })
            ) : (
              <div className="col-span-3 py-6 text-center text-slate-400">
                {healthError
                  ? "AI provider telemetry unavailable."
                  : loading
                  ? "Loading runtime AI provider topology..."
                  : "No AI provider telemetry reported."}
              </div>
            )}
          </div>
        </div>

        {/* Transactional Email Templates */}
        <div className="bg-slate-950 p-6 rounded-2xl border border-slate-800 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="font-bold text-white text-sm flex items-center gap-2">
              <Mail className="w-4 h-4 text-emerald-400" /> Transactional Email Templates
            </h3>
            <span className="text-xs text-slate-400">
              {templatesError
                ? "Templates unavailable"
                : loading && templates.length === 0
                ? "Loading..."
                : `${templates.length} templates`}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 text-xs">
            {templates.map((tpl) => (
              <div key={tpl.id} className="p-3.5 rounded-xl bg-slate-900/60 border border-slate-800/80 space-y-1">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{tpl.category}</span>
                <h4 className="font-bold text-white text-xs">{tpl.name}</h4>
                <p className="font-mono text-[11px] text-slate-400">ID: {tpl.id}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </AdminLayout>
  );
}
