"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  Shield,
  Lock,
  FileCode,
  Globe,
  Cookie,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Info,
  ArrowRight,
  ExternalLink,
  Sparkles,
  Terminal,
} from "lucide-react";

export function HomeInteractiveDemo() {
  const [activeTab, setActiveTab] = useState<"overview" | "ssl" | "headers" | "dns" | "cookies">("overview");

  return (
    <div className="bg-slate-900 rounded-3xl border border-slate-800 shadow-2xl overflow-hidden text-slate-100">
      {/* Top mock browser header */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-6 py-4 bg-slate-950/80 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <span className="w-3 h-3 rounded-full bg-red-500/80 inline-block" />
          <span className="w-3 h-3 rounded-full bg-amber-500/80 inline-block" />
          <span className="w-3 h-3 rounded-full bg-emerald-500/80 inline-block" />
          <span className="ml-3 text-xs font-mono text-slate-400">
            Audit Target: <strong className="text-slate-200">sample-app.com</strong>{" "}
            <span className="ml-1 text-[10px] font-bold uppercase tracking-wider text-sky-400 bg-sky-500/10 px-1.5 py-0.5 rounded border border-sky-500/20">
              Sample Data
            </span>
          </span>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 font-semibold flex items-center gap-1">
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Sample Scan Completed</span>
          </span>
          <span className="text-slate-500">Demonstration Model</span>
        </div>
      </div>

      {/* Navigation tabs */}
      <div className="flex items-center overflow-x-auto border-b border-slate-800 bg-slate-900/90 px-4 scrollbar-none">
        <button
          onClick={() => setActiveTab("overview")}
          className={`flex items-center gap-2 px-4 py-3.5 text-xs sm:text-sm font-semibold border-b-2 whitespace-nowrap transition-colors ${
            activeTab === "overview"
              ? "border-sky-500 text-sky-400 bg-slate-800/40"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Shield className="w-4 h-4" />
          <span>Security Score & Overview</span>
        </button>

        <button
          onClick={() => setActiveTab("ssl")}
          className={`flex items-center gap-2 px-4 py-3.5 text-xs sm:text-sm font-semibold border-b-2 whitespace-nowrap transition-colors ${
            activeTab === "ssl"
              ? "border-sky-500 text-sky-400 bg-slate-800/40"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Lock className="w-4 h-4" />
          <span>SSL/TLS Certificates</span>
        </button>

        <button
          onClick={() => setActiveTab("headers")}
          className={`flex items-center gap-2 px-4 py-3.5 text-xs sm:text-sm font-semibold border-b-2 whitespace-nowrap transition-colors ${
            activeTab === "headers"
              ? "border-sky-500 text-sky-400 bg-slate-800/40"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <FileCode className="w-4 h-4" />
          <span>HTTP Headers</span>
        </button>

        <button
          onClick={() => setActiveTab("dns")}
          className={`flex items-center gap-2 px-4 py-3.5 text-xs sm:text-sm font-semibold border-b-2 whitespace-nowrap transition-colors ${
            activeTab === "dns"
              ? "border-sky-500 text-sky-400 bg-slate-800/40"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Globe className="w-4 h-4" />
          <span>DNS & Email Security</span>
        </button>

        <button
          onClick={() => setActiveTab("cookies")}
          className={`flex items-center gap-2 px-4 py-3.5 text-xs sm:text-sm font-semibold border-b-2 whitespace-nowrap transition-colors ${
            activeTab === "cookies"
              ? "border-sky-500 text-sky-400 bg-slate-800/40"
              : "border-transparent text-slate-400 hover:text-slate-200"
          }`}
        >
          <Cookie className="w-4 h-4" />
          <span>Cookie Hygiene</span>
        </button>
      </div>

      {/* Tab contents */}
      <div className="p-6 sm:p-8">
        {activeTab === "overview" && (
          <div className="space-y-6 animate-in fade-in duration-200">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-center">
              {/* Score card */}
              <div className="bg-slate-950/70 p-6 rounded-2xl border border-slate-800 text-center space-y-3">
                <span className="text-xs uppercase tracking-wider text-slate-400 font-bold block">
                  Website Security Score
                </span>
                <div className="flex items-center justify-center">
                  <div className="w-28 h-28 rounded-full border-4 border-emerald-500/80 bg-slate-900/80 flex flex-col items-center justify-center shadow-lg shadow-emerald-500/10">
                    <span className="text-3xl font-extrabold text-white">82</span>
                    <span className="text-[11px] text-slate-400 font-semibold">/ 100</span>
                  </div>
                </div>
                <p className="text-xs text-slate-400">
                  Based on verified defensive configuration checks.
                </p>
              </div>

              {/* Status summary */}
              <div className="md:col-span-2 grid grid-cols-2 sm:grid-cols-3 gap-3">
                <div className="p-4 rounded-xl bg-slate-950/50 border border-slate-800/80">
                  <span className="text-xs text-slate-400 block">Passing Checks</span>
                  <span className="text-2xl font-bold text-emerald-400">19</span>
                  <span className="text-[11px] text-slate-500 block">Verified compliant</span>
                </div>
                <div className="p-4 rounded-xl bg-slate-950/50 border border-slate-800/80">
                  <span className="text-xs text-slate-400 block">Warnings</span>
                  <span className="text-2xl font-bold text-amber-400">3</span>
                  <span className="text-[11px] text-slate-500 block">Needs improvement</span>
                </div>
                <div className="p-4 rounded-xl bg-slate-950/50 border border-slate-800/80">
                  <span className="text-xs text-slate-400 block">Critical Findings</span>
                  <span className="text-2xl font-bold text-red-400">2</span>
                  <span className="text-[11px] text-slate-500 block">Priority remediation</span>
                </div>
                <div className="p-4 rounded-xl bg-slate-950/50 border border-slate-800/80">
                  <span className="text-xs text-slate-400 block">HTTPS Enforcement</span>
                  <span className="text-sm font-semibold text-emerald-400 flex items-center gap-1 mt-1">
                    <CheckCircle2 className="w-3.5 h-3.5" /> 301 Redirect
                  </span>
                </div>
                <div className="p-4 rounded-xl bg-slate-950/50 border border-slate-800/80">
                  <span className="text-xs text-slate-400 block">Certificate Expiry</span>
                  <span className="text-sm font-semibold text-emerald-400 flex items-center gap-1 mt-1">
                    <CheckCircle2 className="w-3.5 h-3.5" /> 48 Days Left
                  </span>
                </div>
                <div className="p-4 rounded-xl bg-slate-950/50 border border-slate-800/80">
                  <span className="text-xs text-slate-400 block">Email Spoofing</span>
                  <span className="text-sm font-semibold text-amber-400 flex items-center gap-1 mt-1">
                    <AlertTriangle className="w-3.5 h-3.5" /> DMARC p=none
                  </span>
                </div>
              </div>
            </div>

            {/* Top findings list */}
            <div className="space-y-3 pt-2">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                Sample Findings & Remediation Advice
              </h4>

              <div className="p-4 rounded-xl bg-slate-950/60 border border-red-950/60 flex items-start gap-3.5">
                <div className="w-7 h-7 rounded-lg bg-red-950/80 text-red-400 flex items-center justify-center shrink-0 mt-0.5 border border-red-800/60">
                  <XCircle className="w-4 h-4" />
                </div>
                <div className="space-y-1 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold text-slate-200">
                      Missing Content-Security-Policy (CSP) Header
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-red-950 text-red-300 border border-red-800">
                      High Severity (-10 pts)
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    No Content-Security-Policy header was observed on the apex response. Browsers cannot restrict unauthorized script execution, increasing vulnerability to Cross-Site Scripting (XSS).
                  </p>
                </div>
              </div>

              <div className="p-4 rounded-xl bg-slate-950/60 border border-amber-950/60 flex items-start gap-3.5">
                <div className="w-7 h-7 rounded-lg bg-amber-950/80 text-amber-400 flex items-center justify-center shrink-0 mt-0.5 border border-amber-800/60">
                  <AlertTriangle className="w-4 h-4" />
                </div>
                <div className="space-y-1 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-bold text-slate-200">
                      DMARC Policy Set to Monitoring Only (p=none)
                    </span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-amber-950 text-amber-300 border border-amber-800">
                      Medium Severity (-5 pts)
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    DMARC TXT record exists but is set to <code className="text-sky-300">p=none</code>. Mail servers will deliver spoofed emails instead of rejecting or quarantining them.
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {activeTab === "ssl" && (
          <div className="space-y-4 animate-in fade-in duration-200">
            <h4 className="text-sm font-bold text-slate-200">SSL/TLS Inspection Details</h4>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
              <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
                <span className="text-slate-400">Negotiated Protocol</span>
                <p className="text-sm font-bold text-slate-200">TLS 1.3 (Modern)</p>
                <span className="text-emerald-400 font-semibold">Legacy TLS 1.0/1.1 Disabled</span>
              </div>
              <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
                <span className="text-slate-400">Issuing Certificate Authority</span>
                <p className="text-sm font-bold text-slate-200">Let&apos;s Encrypt Authority E6</p>
                <span className="text-emerald-400 font-semibold">Valid Root & Intermediate Chain</span>
              </div>
              <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
                <span className="text-slate-400">Subject Alternative Names (SAN)</span>
                <p className="text-sm font-mono text-slate-200">sample-app.com, www.sample-app.com</p>
                <span className="text-emerald-400 font-semibold">Apex & Subdomain Covered</span>
              </div>
              <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
                <span className="text-slate-400">Validity Period</span>
                <p className="text-sm font-bold text-slate-200">48 Days Remaining</p>
                <span className="text-emerald-400 font-semibold">Expires: Dec 23, 2026</span>
              </div>
            </div>
          </div>
        )}

        {activeTab === "headers" && (
          <div className="space-y-4 animate-in fade-in duration-200">
            <h4 className="text-sm font-bold text-slate-200">Defensive HTTP Response Headers</h4>
            <div className="space-y-2 text-xs">
              <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                <div>
                  <strong className="text-slate-200 block">Strict-Transport-Security (HSTS)</strong>
                  <span className="text-slate-400 font-mono">max-age=31536000; includeSubDomains</span>
                </div>
                <span className="px-2 py-1 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold">
                  Present
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                <div>
                  <strong className="text-slate-200 block">X-Content-Type-Options</strong>
                  <span className="text-slate-400 font-mono">nosniff</span>
                </div>
                <span className="px-2 py-1 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold">
                  Present
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                <div>
                  <strong className="text-slate-200 block">X-Frame-Options</strong>
                  <span className="text-slate-400 font-mono">DENY</span>
                </div>
                <span className="px-2 py-1 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold">
                  Present
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-950/60 border border-red-950/60 flex items-center justify-between">
                <div>
                  <strong className="text-red-300 block">Content-Security-Policy (CSP)</strong>
                  <span className="text-red-400">Header missing from server response</span>
                </div>
                <span className="px-2 py-1 rounded bg-red-950 text-red-300 border border-red-800 font-semibold">
                  Missing
                </span>
              </div>
            </div>
          </div>
        )}

        {activeTab === "dns" && (
          <div className="space-y-4 animate-in fade-in duration-200">
            <h4 className="text-sm font-bold text-slate-200">DNS & Email Protection Checks</h4>
            <div className="space-y-2 text-xs">
              <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                <div>
                  <strong className="text-slate-200 block">SPF Record (Sender Policy Framework)</strong>
                  <span className="text-slate-400 font-mono">v=spf1 include:_spf.google.com ~all</span>
                </div>
                <span className="px-2 py-1 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold">
                  Valid
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-950/60 border border-amber-950/60 flex items-center justify-between">
                <div>
                  <strong className="text-amber-300 block">DMARC Record Policy</strong>
                  <span className="text-slate-400 font-mono">v=DMARC1; p=none; rua=mailto:dmarc@sample-app.com</span>
                </div>
                <span className="px-2 py-1 rounded bg-amber-950 text-amber-300 border border-amber-800 font-semibold">
                  Soft Policy (p=none)
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                <div>
                  <strong className="text-slate-200 block">DNSSEC (DNS Security Extensions)</strong>
                  <span className="text-slate-400">Cryptographic zone signatures</span>
                </div>
                <span className="px-2 py-1 rounded bg-slate-800 text-slate-400 font-semibold">
                  Optional / Not Detected
                </span>
              </div>
            </div>
          </div>
        )}

        {activeTab === "cookies" && (
          <div className="space-y-4 animate-in fade-in duration-200">
            <h4 className="text-sm font-bold text-slate-200">Cookie Hygiene & Flag Inspection</h4>
            <div className="space-y-2 text-xs">
              <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 flex items-center justify-between">
                <div>
                  <strong className="text-slate-200 block font-mono">session_id</strong>
                  <span className="text-slate-400">Secure; HttpOnly; SameSite=Lax</span>
                </div>
                <span className="px-2 py-1 rounded bg-emerald-950 text-emerald-300 border border-emerald-800 font-semibold">
                  Hardened
                </span>
              </div>
              <div className="p-3 rounded-xl bg-slate-950/60 border border-amber-950/60 flex items-center justify-between">
                <div>
                  <strong className="text-amber-300 block font-mono">_analytics_pref</strong>
                  <span className="text-slate-400">Missing HttpOnly flag</span>
                </div>
                <span className="px-2 py-1 rounded bg-amber-950 text-amber-300 border border-amber-800 font-semibold">
                  Minor Risk
                </span>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Bottom disclaimer */}
      <div className="px-6 py-3 bg-slate-950 border-t border-slate-800/80 flex flex-col sm:flex-row items-center justify-between gap-2 text-[11px] text-slate-400">
        <span>Demonstration assessment illustrating authentic SiteSecura scan reporting. No network requests are sent to sample-app.com.</span>
        <Link href="#scan-hero" className="text-sky-400 hover:text-sky-300 font-semibold flex items-center gap-1 shrink-0">
          Scan your own domain free <ArrowRight className="w-3 h-3" />
        </Link>
      </div>
    </div>
  );
}
