"use client";

import React, { useState, useEffect, useMemo } from "react";
import Link from "next/link";
import { Shield, AlertCircle, ArrowLeft, Lock, Globe, Server, Layers, Lightbulb } from "lucide-react";
import { Scan } from "@/types";

interface ScanningViewProps {
  scan: Scan | null;
  scanId: string;
  onCancel?: () => void;
}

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

export function ScanningView({ scan, scanId, onCancel }: ScanningViewProps) {
  const [insightIndex, setInsightIndex] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [isPaused, setIsPaused] = useState(false);

  // Compute start time: prefer scan.started_at or created_at if available, else local mount time
  const startTime = useMemo(() => {
    if (scan?.started_at) {
      return new Date(scan.started_at).getTime();
    }
    if (scan?.created_at) {
      return new Date(scan.created_at).getTime();
    }
    return Date.now();
  }, [scan?.started_at, scan?.created_at]);

  // Internal elapsed timer tick (retained for long-scan detection, never displayed visibly)
  useEffect(() => {
    const updateElapsed = () => {
      const now = Date.now();
      const diffSec = Math.max(0, Math.floor((now - startTime) / 1000));
      setElapsedSeconds(diffSec);
    };

    updateElapsed();
    const timer = setInterval(updateElapsed, 1000);
    return () => clearInterval(timer);
  }, [startTime]);

  // Rotate educational insights every 4.5 seconds with pause support on hover/focus
  useEffect(() => {
    if (isPaused) return;
    const insightTimer = setInterval(() => {
      setInsightIndex((prev) => (prev + 1) % EDUCATIONAL_INSIGHTS.length);
    }, 4500);
    return () => clearInterval(insightTimer);
  }, [isPaused]);

  const currentInsight = EDUCATIONAL_INSIGHTS[insightIndex];
  const InsightIcon = currentInsight.icon;

  const targetDomain = scan?.domain || "Resolving target...";
  const statusRaw = (scan?.status || "queued").toLowerCase();

  const statusLabel = useMemo(() => {
    if (statusRaw === "queued") {
      return "Queued in Task Dispatcher";
    }
    if (statusRaw === "running") {
      return "Executing Defensive Security Scan";
    }
    return "Initializing Assessment";
  }, [statusRaw]);

  // Truthful concise progress titles and supporting text (Part 4)
  const activityTitle = useMemo(() => {
    if (statusRaw === "queued") {
      return "Your security assessment is queued";
    }
    if (statusRaw === "running") {
      return "Your website security assessment is in progress";
    }
    return "Preparing security assessment";
  }, [statusRaw]);

  const activitySupportingText = useMemo(() => {
    if (statusRaw === "queued") {
      return "Your scan is waiting for an available worker slot. The assessment will start automatically.";
    }
    if (statusRaw === "running") {
      return "We are evaluating the website's defensive security configuration. Your report will appear automatically.";
    }
    return "Connecting to passive scanning services. Your report will appear automatically.";
  }, [statusRaw]);

  // Internal long-scan detection (> 25s) based on real start timestamp
  const isLongScan = elapsedSeconds > 25;

  return (
    <div className="w-full max-w-2xl mx-auto px-3 sm:px-6 py-6 sm:py-12 animate-in fade-in duration-300">
      <div className="bg-white rounded-3xl p-4 sm:p-7 md:p-9 border border-slate-200/90 shadow-xl shadow-slate-200/50 space-y-6 sm:space-y-8 relative overflow-hidden">
        {/* Subtle decorative background glow */}
        <div className="absolute top-0 right-0 -translate-y-12 translate-x-12 w-64 h-64 bg-sky-500/5 rounded-full blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 left-0 translate-y-12 -translate-x-12 w-64 h-64 bg-blue-500/5 rounded-full blur-3xl pointer-events-none" />

        {/* Header Area */}
        <div className="text-center space-y-2.5 sm:space-y-3 relative z-10">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-50 text-sky-700 text-xs font-bold border border-sky-200 shadow-2xs">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-sky-400 opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-sky-500" />
            </span>
            <span>{statusLabel}</span>
          </div>

          <h1 className="text-xl sm:text-2xl md:text-3xl font-extrabold text-slate-900 tracking-tight leading-snug">
            Website Security Assessment
          </h1>

          <div className="inline-flex items-center gap-2 px-3 py-1.5 bg-slate-100 rounded-xl max-w-full border border-slate-200/70">
            <Globe className="w-3.5 h-3.5 text-slate-500 shrink-0" />
            <span className="font-mono text-xs sm:text-sm text-slate-800 font-semibold truncate break-all max-w-[260px] sm:max-w-md">
              {targetDomain}
            </span>
          </div>
        </div>

        {/* Central Animated Security Radar Visualization */}
        <div className="relative py-1 sm:py-2 flex flex-col items-center justify-center">
          <div className="relative w-28 h-28 sm:w-36 sm:h-36 md:w-40 md:h-40 flex items-center justify-center">
            {/* Outer pulsating perimeter wave */}
            <div className="absolute inset-0 rounded-full border border-sky-200 motion-safe:animate-ping opacity-25" />
            
            {/* Spinning decorative radar ring */}
            <div className="absolute inset-1.5 sm:inset-2 rounded-full border-2 border-dashed border-sky-300 motion-safe:animate-spin [animation-duration:12s]" />

            {/* Middle glowing track */}
            <div className="absolute inset-3.5 sm:inset-5 rounded-full border-2 border-sky-100 bg-gradient-to-br from-sky-50/60 to-blue-50/40 shadow-inner" />

            {/* Primary active scanning spinner */}
            <div className="absolute inset-3 sm:inset-4 rounded-full border-3 sm:border-4 border-transparent border-t-sky-600 border-r-sky-500 motion-safe:animate-spin [animation-duration:1.6s]" />

            {/* Central shield badge */}
            <div className="relative z-10 w-12 h-12 sm:w-16 sm:h-16 md:w-18 md:h-18 rounded-2xl bg-white shadow-lg border border-slate-200/80 flex items-center justify-center text-sky-600 transition-transform">
              <Shield className="w-6 h-6 sm:w-8 sm:h-8 md:w-9 md:h-9 text-sky-600 drop-shadow-xs" />
            </div>
          </div>

          {/* Indeterminate Scanning Progress Bar (Honest — no fake percentages) */}
          <div className="w-full max-w-md mt-5 sm:mt-6 space-y-3">
            <div
              role="progressbar"
              aria-label="Security assessment progress"
              aria-valuetext={statusLabel}
              className="h-2 sm:h-2.5 w-full bg-slate-100 rounded-full overflow-hidden relative"
            >
              <div
                className={`h-full rounded-full w-2/5 ${
                  statusRaw === "queued"
                    ? "bg-gradient-to-r from-amber-400 via-amber-500 to-amber-300"
                    : "bg-gradient-to-r from-sky-500 via-blue-600 to-cyan-400"
                } motion-safe:animate-[indeterminate_1.8s_infinite_ease-in-out]`}
                style={{
                  animation: "indeterminate 1.8s infinite ease-in-out",
                }}
              />
            </div>
            
            <style jsx>{`
              @keyframes indeterminate {
                0% {
                  transform: translateX(-100%);
                }
                50% {
                  transform: translateX(120%);
                }
                100% {
                  transform: translateX(300%);
                }
              }
            `}</style>

            {/* Two-part Progress Information Area with Live Status Badge (Parts 3 & 4) */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 text-left bg-slate-50/90 p-3.5 sm:p-4 rounded-2xl border border-slate-200/80">
              <div className="space-y-0.5 min-w-0 flex-1">
                <p className="text-xs sm:text-sm font-bold text-slate-900 leading-snug">
                  {activityTitle}
                </p>
                <p className="text-[11px] sm:text-xs text-slate-500 leading-relaxed">
                  {activitySupportingText}
                </p>
              </div>

              {/* Live Assessment Indicator (Replaces visible seconds timer) */}
              <div className="flex flex-row sm:flex-col items-center sm:items-end justify-between sm:justify-center gap-1 shrink-0 pt-1.5 sm:pt-0 border-t sm:border-t-0 border-slate-200/60">
                {statusRaw === "queued" ? (
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-amber-800 text-[11px] font-bold shadow-2xs">
                    <span className="relative flex h-2 w-2">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-amber-400 opacity-75" />
                      <span className="relative inline-flex rounded-full h-2 w-2 bg-amber-500" />
                    </span>
                    <span>IN QUEUE</span>
                  </div>
                ) : (
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-bold shadow-2xs">
                    <span className="relative flex h-2 w-2">
                      <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75" />
                      <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" />
                    </span>
                    <span>ASSESSMENT ACTIVE</span>
                  </div>
                )}
                <span className="text-[10px] text-slate-400 font-medium whitespace-nowrap">
                  Updates automatically
                </span>
              </div>
            </div>
          </div>
        </div>

        {/* Refined Educational Security Insight Card (Part 6) */}
        <div 
          className="p-4 sm:p-5 bg-gradient-to-br from-slate-50 to-sky-50/30 rounded-2xl border border-slate-200/90 space-y-3 relative transition-all focus:outline-hidden focus:ring-2 focus:ring-sky-500/20"
          onMouseEnter={() => setIsPaused(true)}
          onMouseLeave={() => setIsPaused(false)}
          onFocus={() => setIsPaused(true)}
          onBlur={() => setIsPaused(false)}
          tabIndex={0}
          aria-label="Educational security insight"
        >
          {/* Top Row: Category Tag & Tip Counter */}
          <div className="flex items-center justify-between gap-2">
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-lg bg-sky-100/70 text-sky-800 text-[11px] font-bold">
              <Lightbulb className="w-3.5 h-3.5 text-sky-600 shrink-0" />
              <span>{currentInsight.category}</span>
            </div>
            <span className="text-[11px] font-bold font-mono text-slate-400">
              Tip {insightIndex + 1} of {EDUCATIONAL_INSIGHTS.length}
            </span>
          </div>

          {/* Middle Row: Heading & Explanation */}
          <div className="space-y-1" aria-live="polite" aria-atomic="true">
            <h3 className="text-xs sm:text-sm font-bold text-slate-900 leading-snug flex items-center gap-2">
              <InsightIcon className="w-4 h-4 text-sky-600 shrink-0" />
              <span>{currentInsight.title}</span>
            </h3>
            <p className="text-xs text-slate-600 leading-relaxed min-h-[38px] sm:min-h-[32px] animate-in fade-in duration-300">
              {currentInsight.text}
            </p>
          </div>

          {/* Bottom Row: Subtle Progress Dots & Educational Note */}
          <div className="pt-2.5 flex items-center justify-between text-[11px] text-slate-400 border-t border-slate-200/70">
            {/* 5 Subtle Tip Progress Dots */}
            <div className="flex items-center gap-1.5" aria-hidden="true">
              {EDUCATIONAL_INSIGHTS.map((_, idx) => (
                <span
                  key={idx}
                  className={`transition-all duration-300 rounded-full ${
                    idx === insightIndex
                      ? "w-4 h-1.5 bg-sky-500"
                      : "w-1.5 h-1.5 bg-slate-300"
                  }`}
                />
              ))}
            </div>

            <span className="text-slate-500 font-medium text-[11px] hidden xs:inline">
              Security insights rotate while checks complete.
            </span>
          </div>
        </div>

        {/* Long Scan Advisory Notice if taking > 25 seconds */}
        {isLongScan && (
          <div className="p-3.5 bg-amber-50/80 rounded-xl border border-amber-200 text-xs text-amber-900 flex items-start gap-2.5 animate-in fade-in">
            <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <div className="space-y-0.5 leading-relaxed">
              <p className="font-semibold">Assessment taking longer than usual?</p>
              <p className="text-amber-800/90 text-[11px]">
                Defensive scans typically conclude in 5–15 seconds. High-latency target servers or extensive DNS lookups can take up to 45 seconds. The worker is actively assessing your domain.
              </p>
            </div>
          </div>
        )}

        {/* Actions & Navigation Controls */}
        <div className="pt-2 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500 border-t border-slate-100">
          <Link
            href="/#scan-hero"
            className="inline-flex items-center gap-1.5 text-slate-600 hover:text-slate-900 font-semibold transition-colors min-h-[44px] px-2 -ml-2 rounded-lg"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Return to scanner</span>
          </Link>

          <span className="font-mono text-slate-400 text-[11px]">
            Scan ID: {scanId ? scanId.slice(0, 8) : "Pending"}
          </span>
        </div>
      </div>
    </div>
  );
}
