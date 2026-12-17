"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import type {
  AiAdvisoryRole,
  AiNormalizedError,
  AiStatusResponse,
  Scan,
  SecuritySummaryOutput,
  SubscriptionPlan,
} from "@/types";
import { api } from "@/lib/api";
import { canAccessAiAdvisor } from "@/lib/entitlements";
import {
  ADVISORY_ROLE_OPTIONS,
  buildAiClientCacheKey,
  isScanEligibleForAi,
  parseAiApiError,
} from "@/lib/aiAdvisor";
import { MarkdownRenderer } from "@/components/MarkdownRenderer";
import { AiErrorAlert, useRetryCountdown } from "@/components/security-checks/AiAdvisorCommon";
import { SeverityBadge } from "../SeverityBadge";
import {
  Sparkles,
  Bot,
  Lock,
  ArrowRight,
  ShieldCheck,
  CheckCircle2,
  Lightbulb,
  Loader2,
  ChevronRight,
  Wrench,
  Clock,
  RefreshCw,
} from "lucide-react";

interface AiSecurityAdvisorCardProps {
  latestScan: Scan | null;
  plan?: SubscriptionPlan | string;
  onOpenAdvisor: (tab?: "explain" | "fix" | "plan" | "chat") => void;
  onUpgrade: () => void;
}

interface BriefEntry {
  data: SecuritySummaryOutput;
  cached: boolean;
}

export function AiSecurityAdvisorCard({
  latestScan,
  plan = "free",
  onOpenAdvisor,
  onUpgrade,
}: AiSecurityAdvisorCardProps) {
  const roleSelectId = useId();
  const [selectedRole, setSelectedRole] = useState<AiAdvisoryRole>("standard");
  const [loading, setLoading] = useState(false);
  const [briefMap, setBriefMap] = useState<Record<string, BriefEntry>>({});
  const [error, setError] = useState<AiNormalizedError | null>(null);
  const [aiStatus, setAiStatus] = useState<AiStatusResponse | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const reqSeqRef = useRef(0);
  const isMountedRef = useRef(true);

  const cooldownRemaining = useRetryCountdown(error);
  const isEntitled = canAccessAiAdvisor(plan);
  const scanEligibility = isScanEligibleForAi(latestScan);

  const currentCacheKey = latestScan
    ? buildAiClientCacheKey({
        scanId: latestScan.id,
        feature: "security_summary",
        role: selectedRole,
      })
    : "";
  const activeBrief = currentCacheKey ? briefMap[currentCacheKey] || null : null;

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      abortRef.current?.abort();
    };
  }, []);

  // Cancel stale in-flight request & clear error when scan or role changes
  useEffect(() => {
    abortRef.current?.abort();
    reqSeqRef.current += 1;
    setLoading(false);
    setError(null);
  }, [latestScan?.id, selectedRole]);

  // Check backend AI availability safely when entitled
  useEffect(() => {
    if (!isEntitled) {
      setAiStatus(null);
      return;
    }
    const ctrl = new AbortController();
    api
      .getAiStatus(ctrl.signal)
      .then((res) => {
        if (isMountedRef.current) setAiStatus(res);
      })
      .catch(() => {
        // Defer safely; interactive actions handle live errors explicitly
      });
    return () => ctrl.abort();
  }, [isEntitled, latestScan?.id]);

  const serviceUnavailableNotice =
    aiStatus && (!aiStatus.enabled || !aiStatus.available)
      ? !aiStatus.enabled
        ? "AI Security Advisor is currently disabled for this environment."
        : "AI Security Advisor is temporarily unavailable. Deterministic scan results remain accessible."
      : null;

  const handleGenerateBrief = async () => {
    if (!latestScan || !scanEligibility.eligible || loading || cooldownRemaining > 0) return;
    if (serviceUnavailableNotice) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const mySeq = ++reqSeqRef.current;
    const targetScanId = latestScan.id;
    const targetKey = buildAiClientCacheKey({
      scanId: targetScanId,
      feature: "security_summary",
      role: selectedRole,
    });

    setLoading(true);
    setError(null);

    try {
      const res = await api.getSecuritySummary(
        targetScanId,
        selectedRole === "standard" ? undefined : selectedRole,
        controller.signal
      );
      if (!isMountedRef.current || reqSeqRef.current !== mySeq || !res.structured_data) {
        return;
      }
      setBriefMap((prev) => ({
        ...prev,
        [targetKey]: {
          data: res.structured_data!,
          cached: res.cached,
        },
      }));
    } catch (err: unknown) {
      const normalized = parseAiApiError({ networkError: err });
      if (normalized.code === "ABORTED" || !isMountedRef.current || reqSeqRef.current !== mySeq) {
        return;
      }
      setError(normalized);
    } finally {
      if (isMountedRef.current && reqSeqRef.current === mySeq) {
        setLoading(false);
      }
    }
  };

  if (!latestScan) {
    return (
      <section
        aria-label="Security Advisor Summary"
        className="bg-white dark:bg-[#111C2E] rounded-2xl border border-slate-200/80 dark:border-slate-800 p-6 shadow-xs flex flex-col justify-between h-full"
      >
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-sky-600 dark:text-sky-400" aria-hidden="true" />
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-900 dark:text-white">
              Security Advisor
            </span>
          </div>
          <span className="text-[10px] font-extrabold uppercase px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
            Defensive AI
          </span>
        </div>
        <div className="py-8 text-center text-xs text-slate-500 dark:text-slate-400">
          Run a completed scan to generate defensive security insights.
        </div>
      </section>
    );
  }

  if (!isEntitled) {
    return (
      <section
        aria-label="Security Advisor Pro Feature"
        className="bg-gradient-to-br from-slate-900 via-slate-900 to-sky-950 text-white rounded-2xl border border-slate-800 p-6 shadow-xs flex flex-col justify-between relative overflow-hidden h-full"
      >
        <div>
          <div className="flex items-center justify-between pb-3 border-b border-slate-800/80">
            <div className="flex items-center gap-2">
              <div className="w-7 h-7 rounded-lg bg-sky-500/10 text-sky-400 flex items-center justify-center border border-sky-500/20">
                <Sparkles className="w-4 h-4" aria-hidden="true" />
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider text-slate-200">
                Security Advisor
              </span>
            </div>
            <span className="text-[10px] font-extrabold uppercase px-2.5 py-0.5 rounded-full bg-sky-500/10 text-sky-300 border border-sky-400/20 flex items-center gap-1.5">
              <Lock className="w-2.5 h-2.5 text-sky-400" aria-hidden="true" />
              <span>Pro &amp; Agency</span>
            </span>
          </div>

          <div className="pt-4 pb-2 space-y-1.5">
            <h3 className="text-sm font-bold text-white tracking-tight">
              AI Remediation &amp; Guided Fixes
            </h3>
            <p className="text-xs text-slate-300 leading-relaxed">
              Transform verified scan findings into role-scoped explanations, prioritized roadmaps, and configuration guidance for human review.
            </p>
          </div>

          <div className="py-3 space-y-2.5">
            <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60 flex items-start gap-2.5">
              <div className="w-6 h-6 rounded-lg bg-sky-500/20 text-sky-300 flex items-center justify-center shrink-0 mt-0.5">
                <Lightbulb className="w-3.5 h-3.5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-slate-100">
                  Instant Vulnerability Context
                </div>
                  <div className="text-[11px] text-slate-300 leading-tight">
                    Plain-English explanations of why SSL, header, and DNS findings matter.
                  </div>
                </div>
              </div>

              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60 flex items-start gap-2.5">
                <div className="w-6 h-6 rounded-lg bg-emerald-500/20 text-emerald-300 flex items-center justify-center shrink-0 mt-0.5">
                  <Wrench className="w-3.5 h-3.5" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-slate-100">
                    Stack-Aware Remediation Steps
                  </div>
                  <div className="text-[11px] text-slate-300 leading-tight">
                    Configuration guidance tailored to detected stack or selected server platform.
                  </div>
                </div>
              </div>

              <div className="p-2.5 rounded-xl bg-slate-800/60 border border-slate-700/60 flex items-start gap-2.5">
                <div className="w-6 h-6 rounded-lg bg-indigo-500/20 text-indigo-300 flex items-center justify-center shrink-0 mt-0.5">
                  <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <div className="text-xs font-semibold text-slate-100">
                    Prioritized Action Plan
                  </div>
                  <div className="text-[11px] text-slate-300 leading-tight">
                    Sequenced fixes ordered by risk priority and implementation effort.
                  </div>
              </div>
            </div>
          </div>
        </div>

        <div className="pt-3 border-t border-slate-800/80 space-y-2">
          <button
            type="button"
            onClick={onUpgrade}
            className="w-full py-2.5 px-3 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs shadow-xs transition-colors flex items-center justify-center gap-1.5 cursor-pointer focus:outline-none focus:ring-2 focus:ring-sky-300"
          >
            <span>Upgrade to Unlock Advisor</span>
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </button>
          <div className="text-[10px] text-slate-400 text-center flex items-center justify-center gap-1">
            <ShieldCheck className="w-3 h-3 text-sky-400 shrink-0" aria-hidden="true" />
            <span>Available on Pro and Agency plans</span>
          </div>
        </div>
      </section>
    );
  }

  const checks = latestScan.checks || [];
  const topIssue =
    checks.find((c) => (c.severity || "").toLowerCase() === "critical") ||
    checks.find((c) => (c.severity || "").toLowerCase() === "high") ||
    checks.find((c) => (c.status || "").toLowerCase() === "fail") ||
    checks.find((c) => (c.status || "").toLowerCase() === "warning");

  return (
    <section
      aria-label="Security Advisor Summary"
      className="bg-white dark:bg-[#111C2E] rounded-2xl border border-slate-200/80 dark:border-slate-800 p-5 sm:p-6 shadow-xs flex flex-col justify-between relative overflow-hidden h-full"
    >
      <div>
        {/* Card Header */}
        <div className="flex flex-wrap items-center justify-between gap-2 pb-3 border-b border-slate-100 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <div className="w-7 h-7 rounded-lg bg-sky-50 dark:bg-sky-950/50 text-sky-600 dark:text-sky-400 flex items-center justify-center border border-sky-100 dark:border-sky-900/60">
              <Sparkles className="w-4 h-4" aria-hidden="true" />
            </div>
            <span className="text-[11px] font-bold uppercase tracking-wider text-slate-900 dark:text-white">
              Security Advisor
            </span>
          </div>

          <button
            type="button"
            onClick={() => onOpenAdvisor("chat")}
            disabled={!scanEligibility.eligible}
            title={!scanEligibility.eligible ? scanEligibility.reason : "Open interactive Security Advisor"}
            className="text-xs font-bold text-sky-700 dark:text-sky-400 hover:text-sky-800 dark:hover:text-sky-300 flex items-center gap-1 hover:underline disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-sky-500 rounded px-1"
          >
            <Bot className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Ask Advisor</span>
          </button>
        </div>

        {/* Role Selector */}
        {scanEligibility.eligible && (
          <div className="pt-3 flex items-center justify-between gap-2 text-xs">
            <label
              htmlFor={roleSelectId}
              className="text-[11px] font-semibold text-slate-500 dark:text-slate-400 shrink-0"
            >
              Audience Role:
            </label>
            <select
              id={roleSelectId}
              value={selectedRole}
              onChange={(e) => setSelectedRole(e.target.value as AiAdvisoryRole)}
              disabled={loading}
              className="min-w-0 max-w-[200px] px-2.5 py-1 text-xs font-semibold rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-[#0B1220] text-slate-800 dark:text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500 disabled:opacity-60"
            >
              {ADVISORY_ROLE_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Card Content */}
        <div className="py-4 space-y-3 text-xs">
          {!scanEligibility.eligible ? (
            <div
              role="status"
              className="p-3.5 bg-amber-50/70 dark:bg-amber-950/30 rounded-xl border border-amber-200 dark:border-amber-900/60 flex items-start gap-2.5 text-amber-900 dark:text-amber-200"
            >
              <Clock className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-1">
                <p className="font-bold">Scan Status: {(latestScan.status || "pending").toUpperCase()}</p>
                <p className="leading-relaxed">
                  {scanEligibility.reason || "Complete the security scan before generating AI recommendations."}
                </p>
              </div>
            </div>
          ) : serviceUnavailableNotice ? (
            <div
              role="status"
              className="p-3.5 bg-slate-50 dark:bg-slate-800/50 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300 space-y-1"
            >
              <p className="font-bold">Advisor Unavailable</p>
              <p className="leading-relaxed">{serviceUnavailableNotice}</p>
            </div>
          ) : loading ? (
            <div className="py-8 text-center space-y-2" role="status" aria-live="polite">
              <Loader2 className="w-6 h-6 text-sky-600 dark:text-sky-400 animate-spin motion-reduce:animate-none mx-auto" aria-hidden="true" />
              <p className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                Generating AI recommendations for this scan...
              </p>
            </div>
          ) : activeBrief ? (
            <div className="space-y-3" aria-live="polite">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[10px]">
                <span className="font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700">
                  {activeBrief.cached ? "Previously Generated (Cached)" : "AI Analysis Ready"}
                </span>
                <span className="font-semibold text-slate-500 dark:text-slate-400">
                  Scanner Score: {activeBrief.data.score ?? latestScan.score ?? 0}/100
                </span>
              </div>

              <MarkdownRenderer
                content={activeBrief.data.posture_headline}
                variant="compact"
              />

              {activeBrief.data.score_assessment && (
                <p className="text-[11px] text-slate-600 dark:text-slate-300 leading-relaxed">
                  {activeBrief.data.score_assessment}
                </p>
              )}

              {activeBrief.data.top_3_priorities.length > 0 && (
                <div className="p-3 bg-slate-50 dark:bg-slate-800/40 rounded-xl border border-slate-200/70 dark:border-slate-700/80 space-y-1">
                  <span className="text-[10px] uppercase font-bold text-slate-500 dark:text-slate-400 tracking-wider block">
                    Recommendation Priority #{activeBrief.data.top_3_priorities[0].rank}:
                  </span>
                  <p className="font-bold text-slate-900 dark:text-white line-clamp-1">
                    {activeBrief.data.top_3_priorities[0].title}
                  </p>
                  {(activeBrief.data.top_3_priorities[0].action ||
                    activeBrief.data.top_3_priorities[0].reason ||
                    activeBrief.data.top_3_priorities[0].why_it_matters) && (
                    <p className="text-[11px] text-slate-600 dark:text-slate-300 line-clamp-2">
                      {activeBrief.data.top_3_priorities[0].action ||
                        activeBrief.data.top_3_priorities[0].reason ||
                        activeBrief.data.top_3_priorities[0].why_it_matters}
                    </p>
                  )}
                </div>
              )}

              {activeBrief.data.primary_concerns.length > 0 && (
                <div className="space-y-1">
                  <span className="text-[10px] uppercase font-bold text-slate-500 dark:text-slate-400 tracking-wider block">
                    Key Concerns:
                  </span>
                  <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-slate-600 dark:text-slate-300">
                    {activeBrief.data.primary_concerns.slice(0, 2).map((c, idx) => (
                      <li key={idx}>{c}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                SiteSecura scanner score:{" "}
                <strong className="text-slate-900 dark:text-white">
                  {latestScan.score ?? 0}/100
                </strong>
                . Generate a role-scoped summary and remediation guide grounded in your scan results.
              </p>

              {topIssue ? (
                <div className="p-3 bg-slate-50/80 dark:bg-slate-800/40 rounded-xl border border-slate-200/80 dark:border-slate-700 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] uppercase font-bold text-slate-500 dark:text-slate-400 tracking-wider">
                      Top Detected Issue
                    </span>
                    <SeverityBadge status={topIssue.status} severity={topIssue.severity} />
                  </div>
                  <div className="text-xs font-semibold text-slate-900 dark:text-slate-100 line-clamp-1">
                    {topIssue.title}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-200/60 dark:border-slate-700/60 text-[11px]">
                    <span className="text-slate-500 dark:text-slate-400 font-medium">
                      Est. fix time: ~{topIssue.estimated_fix_minutes || 15} min
                    </span>
                    <button
                      type="button"
                      onClick={() => onOpenAdvisor("fix")}
                      className="font-bold text-sky-700 dark:text-sky-400 hover:text-sky-800 dark:hover:text-sky-300 hover:underline focus:outline-none focus:ring-2 focus:ring-sky-500 rounded"
                    >
                      View recommendation &rarr;
                    </button>
                  </div>
                </div>
              ) : (
                <div className="p-3 bg-emerald-50/40 dark:bg-emerald-950/30 rounded-xl border border-emerald-100 dark:border-emerald-800/60 flex items-center gap-2 text-emerald-800 dark:text-emerald-200">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0" aria-hidden="true" />
                  <span>No high-severity vulnerabilities detected on this target.</span>
                </div>
              )}
            </div>
          )}

          {error && (
            <AiErrorAlert
              error={error}
              onRetry={handleGenerateBrief}
              onUpgrade={onUpgrade}
              cooldownRemaining={cooldownRemaining}
              compact
            />
          )}
        </div>
      </div>

      {/* Card Actions & Authoritative Disclaimer */}
      <div className="pt-3 border-t border-slate-100 dark:border-slate-800 space-y-2">
        {!activeBrief ? (
          <button
            type="button"
            onClick={handleGenerateBrief}
            disabled={loading || !scanEligibility.eligible || Boolean(serviceUnavailableNotice) || cooldownRemaining > 0}
            className="w-full py-2.5 px-3 rounded-xl bg-sky-700 hover:bg-sky-800 text-white font-bold text-xs shadow-xs transition-colors flex items-center justify-center gap-1.5 disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus:ring-2 focus:ring-sky-500"
          >
            <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
            <span>
              {loading
                ? "Generating Security Brief..."
                : cooldownRemaining > 0
                ? `Retry in ${cooldownRemaining}s`
                : "Generate Security Brief"}
            </span>
          </button>
        ) : (
          <div className="flex flex-col sm:flex-row gap-2">
            <button
              type="button"
              onClick={() => onOpenAdvisor("plan")}
              className="flex-1 py-2.5 px-3 rounded-xl bg-sky-50 dark:bg-sky-950/60 hover:bg-sky-100 dark:hover:bg-sky-900/60 text-sky-800 dark:text-sky-300 border border-sky-200 dark:border-sky-800 font-bold text-xs transition-colors flex items-center justify-center gap-1.5 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <span>View Security Plan</span>
              <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={handleGenerateBrief}
              disabled={loading || cooldownRemaining > 0}
              aria-label="Refresh AI Security Brief"
              className="py-2.5 px-3 rounded-xl border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200 hover:bg-slate-50 dark:hover:bg-slate-800 font-semibold text-xs transition-colors flex items-center justify-center gap-1.5 disabled:opacity-50 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Refresh</span>
            </button>
          </div>
        )}

        <div className="text-[10px] text-slate-500 dark:text-slate-400 text-center flex items-center justify-center gap-1">
          <ShieldCheck className="w-3 h-3 shrink-0" aria-hidden="true" />
          <span>Scanner score &amp; severity are authoritative and never altered by AI.</span>
        </div>
      </div>
    </section>
  );
}
