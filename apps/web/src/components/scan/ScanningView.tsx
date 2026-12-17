"use client";

import React, { useState, useEffect, useMemo } from "react";
import Link from "next/link";
import {
  Shield,
  AlertCircle,
  ArrowLeft,
  Lock,
  Globe,
  Server,
  Layers,
  Lightbulb,
  KeyRound,
  MailCheck,
  RefreshCw,
  CheckCircle2,
  Loader2,
} from "lucide-react";
import { Scan } from "@/types";
import { WebsiteFavicon } from "@/components/scan/WebsiteFavicon";

interface ScanningViewProps {
  scan: Scan | null;
  scanId: string;
  onCancel?: () => void;
  pollWarning?: string | null;
  onRetryPoll?: () => void;
  isRetryingPoll?: boolean;
}

const PASSIVE_SCAN_MODULES = [
  {
    id: "https",
    label: "HTTPS & Redirects",
    detail: "Port 80/443 reachability & upgrade",
    matchTypes: ["https", "redirect"],
    icon: Globe,
  },
  {
    id: "ssl",
    label: "SSL / TLS Certificate",
    detail: "Chain trust, protocol & expiration",
    matchTypes: ["ssl", "tls"],
    icon: KeyRound,
  },
  {
    id: "headers",
    label: "HTTP Security Headers",
    detail: "HSTS, CSP, frame & MIME protections",
    matchTypes: ["hsts", "csp", "frame", "content_type", "referrer", "header"],
    icon: Layers,
  },
  {
    id: "dns",
    label: "DNS & Email Auth",
    detail: "SPF, DMARC & DNSSEC records",
    matchTypes: ["spf", "dmarc", "dns", "dkim"],
    icon: MailCheck,
  },
  {
    id: "cookies",
    label: "Cookie Security",
    detail: "Secure, HttpOnly & SameSite flags",
    matchTypes: ["cookie"],
    icon: Shield,
  },
  {
    id: "hygiene",
    label: "Server & Tech Hygiene",
    detail: "Exposed version & header signals",
    matchTypes: ["tech", "server"],
    icon: Server,
  },
];

const EDUCATIONAL_INSIGHTS = [
  {
    category: "SSL / TLS",
    icon: Lock,
    title: "HTTPS & TLS Transport Security",
    text: "HTTPS encryption protects sensitive communications and session data exchanged between visitors and your web server.",
  },
  {
    category: "HTTP Headers",
    icon: Layers,
    title: "Defensive HTTP Security Headers",
    text: "Modern response headers like HSTS and Content-Security-Policy safeguard browsers against clickjacking and script injection.",
  },
  {
    category: "Email Security",
    icon: Globe,
    title: "Domain Email Authentication",
    text: "SPF, DKIM, and DMARC DNS authentication records protect your domain reputation by preventing unauthorized email spoofing.",
  },
  {
    category: "Cookie Security",
    icon: Shield,
    title: "Cookie Attribute Protection",
    text: "Enforcing Secure, HttpOnly, and SameSite attributes safeguards authentication session cookies from cross-site theft.",
  },
  {
    category: "Server Hygiene",
    icon: Server,
    title: "Server Hygiene & Software Exposure",
    text: "Suppressing verbose server version signatures reduces unnecessary perimeter intelligence available to automated reconnaissance.",
  },
];

export function ScanningView({
  scan,
  scanId,
  pollWarning,
  onRetryPoll,
  isRetryingPoll = false,
}: ScanningViewProps) {
  const [insightIndex, setInsightIndex] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [isPaused, setIsPaused] = useState(false);

  const startTime = useMemo(() => {
    if (scan?.started_at) {
      return new Date(scan.started_at).getTime();
    }
    if (scan?.created_at) {
      return new Date(scan.created_at).getTime();
    }
    return Date.now();
  }, [scan?.started_at, scan?.created_at]);

  // Internal elapsed tracker purely for genuine >25s slow-target notice (no artificial ETA or timer shown)
  useEffect(() => {
    const updateElapsed = () => {
      const diffSec = Math.max(0, Math.floor((Date.now() - startTime) / 1000));
      setElapsedSeconds(diffSec);
    };

    updateElapsed();
    const timer = setInterval(updateElapsed, 1000);
    return () => clearInterval(timer);
  }, [startTime]);

  useEffect(() => {
    if (isPaused) return;
    const insightTimer = setInterval(() => {
      setInsightIndex((prev) => (prev + 1) % EDUCATIONAL_INSIGHTS.length);
    }, 4500);
    return () => clearInterval(insightTimer);
  }, [isPaused]);

  const currentInsight = EDUCATIONAL_INSIGHTS[insightIndex];
  const InsightIcon = currentInsight.icon;

  const targetDomain = scan?.normalized_domain || scan?.domain || "Loading scan target...";
  const hasRealScan = Boolean(scan);
  const statusRaw = (scan?.status || "preparing").toLowerCase();
  const isQueued = hasRealScan && statusRaw === "queued";
  const isRunning = hasRealScan && statusRaw === "running";
  const reportedChecks = scan?.checks || [];

  const statusBadge = useMemo(() => {
    if (isQueued) {
      return {
        label: "Queued",
        pillClass: "bg-amber-50 text-amber-900 border-amber-200",
        dotClass: "bg-amber-500",
      };
    }
    if (isRunning) {
      return {
        label: "Scanning",
        pillClass: "bg-blue-50 text-[#0B5ED7] border-blue-200",
        dotClass: "bg-[#0B5ED7]",
      };
    }
    return {
      label: "Preparing scan",
      pillClass: "bg-slate-100 text-slate-700 border-slate-200",
      dotClass: "bg-slate-500",
    };
  }, [isQueued, isRunning]);

  const activityTitle = useMemo(() => {
    if (isQueued) return "Your security scan is queued";
    if (isRunning) return "Security scan in progress";
    return "Retrieving scan state";
  }, [isQueued, isRunning]);

  const activitySupportingText = useMemo(() => {
    if (isQueued) {
      return "Waiting for an available worker slot. Passive perimeter checks start automatically.";
    }
    if (isRunning) {
      return "Actively running passive HTTPS, SSL/TLS, DNS, header, and cookie evaluations. Results appear automatically.";
    }
    return "Connecting to scan status service to load real-time assessment state.";
  }, [isQueued, isRunning]);

  const isLongScan = hasRealScan && elapsedSeconds > 25;

  return (
    <div className="w-full max-w-3xl mx-auto px-3 sm:px-6 py-6 sm:py-10 animate-in fade-in duration-300 text-left">
      <div className="bg-white rounded-2xl sm:rounded-3xl p-4 sm:p-7 md:p-8 border border-slate-200 shadow-sm space-y-5 sm:space-y-7">
        {/* Scan Header: Website Identity + Authoritative Status */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-slate-200/80">
          <div className="flex items-center gap-3.5 min-w-0">
            <WebsiteFavicon
              domainInput={scan?.normalized_domain || scan?.domain}
              debounceMs={0}
              size="md"
              fallbackIcon="globe"
              className="bg-[#F5F8FC]"
            />
            <div className="min-w-0 space-y-0.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-600">
                Website Security Scan
              </p>
              <h1 className="text-lg sm:text-2xl font-extrabold text-[#071426] tracking-tight truncate">
                {targetDomain}
              </h1>
            </div>
          </div>

          <div
            role="status"
            aria-live="polite"
            className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-bold border self-start sm:self-center shrink-0 ${statusBadge.pillClass}`}
          >
            <span className="relative flex h-2 w-2" aria-hidden="true">
              {isRunning && (
                <span className="motion-safe:animate-ping absolute inline-flex h-full w-full rounded-full bg-[#0B5ED7] opacity-75" />
              )}
              <span className={`relative inline-flex rounded-full h-2 w-2 ${statusBadge.dotClass}`} />
            </span>
            <span>{statusBadge.label}</span>
          </div>
        </div>

        {/* Indeterminate Honest Progress Section (Zero fake percentages) */}
        <div className="space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5">
            <div className="min-w-0">
              <p className="text-sm sm:text-base font-bold text-[#071426]">{activityTitle}</p>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                {activitySupportingText}
              </p>
            </div>
            <span className="text-[11px] font-medium text-slate-600 whitespace-nowrap shrink-0">
              Updates automatically
            </span>
          </div>

          <div
            role="progressbar"
            aria-label="Security scan progress"
            aria-valuetext={statusBadge.label}
            className="h-2.5 w-full bg-slate-100 rounded-full overflow-hidden relative border border-slate-200/70"
          >
            <div
              className={`h-full rounded-full w-2/5 animate-indeterminate-scan ${
                isQueued
                  ? "bg-amber-500"
                  : isRunning
                  ? "bg-[#0B5ED7]"
                  : "bg-slate-400"
              }`}
            />
          </div>
        </div>

        {/* Recoverable Polling Interruption Notice */}
        {pollWarning && (
          <div
            role="alert"
            className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-amber-900"
          >
            <div className="flex items-start gap-2.5 min-w-0">
              <AlertCircle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
              <div className="space-y-0.5 min-w-0">
                <p className="font-bold">Temporary connection issue checking scan status</p>
                <p className="text-amber-800 break-words">{pollWarning}</p>
              </div>
            </div>
            {onRetryPoll && (
              <button
                type="button"
                onClick={onRetryPoll}
                disabled={isRetryingPoll}
                className="inline-flex items-center justify-center gap-1.5 min-h-[40px] px-3.5 py-2 rounded-lg bg-white hover:bg-amber-100/70 border border-amber-300 text-amber-950 font-bold text-xs shrink-0 transition-colors disabled:opacity-60 cursor-pointer"
              >
                {isRetryingPoll ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                ) : (
                  <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                )}
                <span>Retry Status Check</span>
              </button>
            )}
          </div>
        )}

        {/* Real Passive Modules Covered (Honest status synced strictly to backend scan state) */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Passive Perimeter Modules
            </h2>
            <span className="text-[11px] font-medium text-slate-600">
              {isQueued ? "Pending worker slot" : isRunning ? "Running in parallel" : "Waiting for metadata"}
            </span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {PASSIVE_SCAN_MODULES.map((mod) => {
              const ModIcon = mod.icon;
              const moduleReported =
                reportedChecks.length > 0 &&
                reportedChecks.some((c) =>
                  mod.matchTypes.some((t) => (c.check_type || "").toLowerCase().includes(t))
                );
              const moduleHasIssue =
                moduleReported &&
                reportedChecks.some(
                  (c) =>
                    mod.matchTypes.some((t) => (c.check_type || "").toLowerCase().includes(t)) &&
                    c.status !== "pass" &&
                    c.status !== "info"
                );

              return (
                <div
                  key={mod.id}
                  className="p-3 rounded-xl bg-[#F5F8FC] border border-slate-200/80 flex items-center justify-between gap-3 min-w-0"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="w-8 h-8 rounded-lg bg-white border border-slate-200 flex items-center justify-center text-[#0B5ED7] shrink-0">
                      <ModIcon className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-[#071426] truncate">{mod.label}</p>
                      <p className="text-[11px] text-slate-600 truncate">{mod.detail}</p>
                    </div>
                  </div>

                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold border shrink-0 ${
                      moduleHasIssue
                        ? "bg-amber-50 text-amber-900 border-amber-200"
                        : moduleReported
                        ? "bg-emerald-50 text-emerald-800 border-emerald-200"
                        : isRunning
                        ? "bg-blue-50 text-[#0B5ED7] border-blue-200"
                        : "bg-white text-slate-600 border-slate-200"
                    }`}
                  >
                    {moduleReported ? (
                      <>
                        {!moduleHasIssue && <CheckCircle2 className="w-3 h-3" aria-hidden="true" />}
                        <span>{moduleHasIssue ? "Issue noted" : "Checked"}</span>
                      </>
                    ) : isRunning ? (
                      <span>Scanning</span>
                    ) : (
                      <span>Pending</span>
                    )}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Educational Insight Strip */}
        <div
          className="p-4 rounded-2xl bg-[#F5F8FC] border border-slate-200/90 space-y-2.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
          onMouseEnter={() => setIsPaused(true)}
          onMouseLeave={() => setIsPaused(false)}
          onFocus={() => setIsPaused(true)}
          onBlur={() => setIsPaused(false)}
          tabIndex={0}
          aria-label="Educational security insight"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-lg bg-white text-[#0B5ED7] text-[11px] font-bold border border-blue-200">
              <Lightbulb className="w-3.5 h-3.5 text-[#0B5ED7] shrink-0" aria-hidden="true" />
              <span>{currentInsight.category}</span>
            </div>
            <span className="text-[11px] font-bold font-mono text-slate-600">
              Tip {insightIndex + 1} of {EDUCATIONAL_INSIGHTS.length}
            </span>
          </div>

          <div className="space-y-1">
            <h3 className="text-xs sm:text-sm font-bold text-[#071426] leading-snug flex items-center gap-2">
              <InsightIcon className="w-4 h-4 text-[#0B5ED7] shrink-0" aria-hidden="true" />
              <span>{currentInsight.title}</span>
            </h3>
            <p className="text-xs text-slate-600 leading-relaxed min-h-[36px]">
              {currentInsight.text}
            </p>
          </div>
        </div>

        {/* Genuine Long-Scan Notice (> 25s elapsed from real scan timestamp) */}
        {isLongScan && (
          <div className="p-3.5 bg-amber-50 rounded-xl border border-amber-200 text-xs text-amber-900 flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="space-y-0.5 leading-relaxed">
              <p className="font-semibold">Taking longer than usual</p>
              <p className="text-amber-800 text-[11px]">
                Target servers with higher response latency or multiple redirect hops can take longer to evaluate. The background scanner is still waiting for target responses.
              </p>
            </div>
          </div>
        )}

        {/* Footer Controls */}
        <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-slate-600 border-t border-slate-200/70">
          <Link
            href="/#scan-hero"
            className="inline-flex items-center gap-1.5 text-slate-700 hover:text-[#0B5ED7] font-semibold transition-colors min-h-[44px] px-2 -ml-2 rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0B5ED7]"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Return to scanner</span>
          </Link>

          <span className="font-mono text-slate-600 text-[11px]">
            Scan ID: {scanId ? scanId.slice(0, 8) : "Pending"}
          </span>
        </div>
      </div>
    </div>
  );
}
