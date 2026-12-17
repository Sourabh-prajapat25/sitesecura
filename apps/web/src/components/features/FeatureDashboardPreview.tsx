"use client";

import React from "react";
import {
  Shield,
  Activity,
  Bell,
  Clock,
  GitCompare,
  FileText,
  BadgeCheck,
  Palette,
  Sparkles,
  MailCheck,
  UploadCloud,
  DownloadCloud,
  FolderKanban,
  Headphones,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  Lock,
  Zap,
  Check,
  FileCode2,
  Calendar,
  Globe,
} from "lucide-react";

interface FeatureDashboardPreviewProps {
  featureId: string;
}

export function FeatureDashboardPreview({ featureId }: FeatureDashboardPreviewProps) {
  switch (featureId) {
    case "automated-monitoring":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-5">
          <div className="flex items-center justify-between border-b border-slate-800 pb-4">
            <div className="flex items-center gap-3">
              <div className="w-3 h-3 rounded-full bg-emerald-500 animate-pulse" />
              <div>
                <div className="text-xs text-slate-400 font-mono">AUTOMATED MONITORING ACTIVE</div>
                <div className="text-sm font-bold text-white">app.example.com</div>
              </div>
            </div>
            <span className="px-3 py-1 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 text-xs font-semibold rounded-full">
              Daily Cadence
            </span>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
            <div className="bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <div className="text-[11px] text-slate-400 uppercase font-mono">Current Score</div>
              <div className="text-xl font-extrabold text-emerald-400 mt-0.5">94 / 100</div>
              <div className="text-[10px] text-slate-500">Grade: Excellent</div>
            </div>
            <div className="bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <div className="text-[11px] text-slate-400 uppercase font-mono">SSL Expiration</div>
              <div className="text-xl font-extrabold text-sky-400 mt-0.5">78 Days</div>
              <div className="text-[10px] text-slate-500">Valid & Active</div>
            </div>
            <div className="bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <div className="text-[11px] text-slate-400 uppercase font-mono">Last Scanned</div>
              <div className="text-sm font-bold text-slate-200 mt-1">Today 04:15 UTC</div>
              <div className="text-[10px] text-slate-500">Automated run</div>
            </div>
            <div className="bg-slate-950/60 p-3 rounded-xl border border-slate-800">
              <div className="text-[11px] text-slate-400 uppercase font-mono">Next Scan</div>
              <div className="text-sm font-bold text-slate-200 mt-1">In 19h 45m</div>
              <div className="text-[10px] text-slate-500">Celery queue</div>
            </div>
          </div>

          <div className="space-y-2 bg-slate-950/80 p-3 rounded-xl border border-slate-800/80">
            <div className="text-xs font-semibold text-slate-300 flex items-center justify-between">
              <span>Recent Automated Checks</span>
              <span className="text-[10px] text-slate-500 font-mono">5 of 5 Passed</span>
            </div>
            <div className="text-xs space-y-1.5 pt-1">
              <div className="flex items-center justify-between text-slate-400">
                <span className="flex items-center gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  SSL/TLS Protocol (TLS 1.3 enforced)
                </span>
                <span className="text-emerald-400 text-[11px] font-mono">+30 pts</span>
              </div>
              <div className="flex items-center justify-between text-slate-400">
                <span className="flex items-center gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  Security Headers (HSTS, CSP, XFO verified)
                </span>
                <span className="text-emerald-400 text-[11px] font-mono">+25 pts</span>
              </div>
              <div className="flex items-center justify-between text-slate-400">
                <span className="flex items-center gap-2">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                  DNS Hygiene (SPF & DMARC reject policy)
                </span>
                <span className="text-emerald-400 text-[11px] font-mono">+20 pts</span>
              </div>
            </div>
          </div>
        </div>
      );

    case "email-alerts":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="bg-slate-950 border border-amber-500/30 rounded-xl p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-amber-500/10 text-amber-400 flex items-center justify-center border border-amber-500/20">
                  <AlertTriangle className="w-4 h-4" />
                </div>
                <div>
                  <div className="text-xs font-bold text-amber-400 uppercase tracking-wide">
                    SiteSecura Alert: SSL Certificate Warning
                  </div>
                  <div className="text-sm font-semibold text-white">Target: checkout.clientdomain.com</div>
                </div>
              </div>
              <span className="text-[10px] text-slate-500 font-mono">Just Now</span>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              Automated monitoring detected that the SSL/TLS certificate for{" "}
              <span className="text-white font-mono font-medium">checkout.clientdomain.com</span> will expire in{" "}
              <span className="text-amber-300 font-bold">14 days</span> (November 21, 2026).
            </p>
            <div className="bg-slate-900/90 rounded-lg p-2.5 border border-slate-800 flex items-center justify-between text-xs">
              <span className="text-slate-400">Issuer: Let&apos;s Encrypt R3</span>
              <span className="text-amber-400 font-medium">Renewal Required</span>
            </div>
            <div className="flex items-center gap-2 pt-1">
              <span className="px-3 py-1.5 bg-sky-500 text-white rounded-lg text-xs font-semibold">
                Inspect Remediation Guide
              </span>
              <span className="px-3 py-1.5 bg-slate-800 text-slate-300 rounded-lg text-xs font-medium">
                Snooze 7 Days
              </span>
            </div>
          </div>
        </div>
      );

    case "change-notifications":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <span className="text-xs font-mono text-slate-400 uppercase">Configuration Delta Detected</span>
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-rose-500/10 text-rose-400 border border-rose-500/20">
              -8 Score Points
            </span>
          </div>
          <div className="space-y-3">
            <div className="bg-slate-950 p-3.5 rounded-xl border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-white flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-rose-500" />
                  Removed Directive: Strict-Transport-Security
                </span>
                <span className="text-rose-400 font-mono text-[11px]">Finding Added</span>
              </div>
              <div className="font-mono text-[11px] bg-slate-900 p-2 rounded text-slate-400 border border-slate-800">
                <div className="text-rose-400">- Strict-Transport-Security: max-age=31536000; includeSubDomains</div>
                <div className="text-slate-500">+ (Header missing in recent scan response)</div>
              </div>
            </div>

            <div className="bg-slate-950 p-3.5 rounded-xl border border-slate-800 space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-white flex items-center gap-2">
                  <span className="w-2 h-2 rounded-full bg-emerald-500" />
                  Remediated Check: DMARC Policy Updated
                </span>
                <span className="text-emerald-400 font-mono text-[11px]">Score +5</span>
              </div>
              <div className="font-mono text-[11px] bg-slate-900 p-2 rounded text-slate-400 border border-slate-800">
                <div className="text-slate-500">- v=DMARC1; p=none;</div>
                <div className="text-emerald-400">+ v=DMARC1; p=reject; rua=mailto:dmarc@example.com</div>
              </div>
            </div>
          </div>
        </div>
      );

    case "security-health-timeline":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-5">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <div>
              <div className="text-xs text-slate-400 font-mono uppercase">Historical Posture Trajectory</div>
              <div className="text-sm font-bold text-white">90-Day Progression: api.acmecorp.com</div>
            </div>
            <span className="text-xs text-emerald-400 font-bold bg-emerald-500/10 px-2.5 py-1 rounded-full border border-emerald-500/20">
              Net Gain: +34 pts
            </span>
          </div>

          <div className="h-32 flex items-end justify-between gap-2 px-2 pt-4 bg-slate-950/60 rounded-xl border border-slate-800/80">
            {[
              { day: "Aug 10", score: 58, label: "Initial Baseline" },
              { day: "Aug 24", score: 62, label: "SSL Renewed" },
              { day: "Sep 07", score: 72, label: "HSTS Added" },
              { day: "Sep 21", score: 80, label: "CSP Configured" },
              { day: "Oct 05", score: 86, label: "DMARC Enforced" },
              { day: "Oct 19", score: 92, label: "Cookies Hardened" },
            ].map((pt, i) => (
              <div key={i} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end group">
                <div className="text-[10px] font-mono text-slate-400 group-hover:text-sky-300 transition-colors">
                  {pt.score}
                </div>
                <div
                  className="w-full bg-gradient-to-t from-sky-600 to-cyan-400 rounded-t-sm transition-all group-hover:from-sky-500 group-hover:to-cyan-300"
                  style={{ height: `${(pt.score / 100) * 85}%` }}
                />
                <div className="text-[9px] text-slate-500 font-mono truncate w-full text-center">
                  {pt.day}
                </div>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between text-xs text-slate-400 pt-1">
            <span>Retained Scans: 14 recorded</span>
            <span className="text-sky-400 font-medium">Click any point to view snapshot</span>
          </div>
        </div>
      );

    case "scan-comparison":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="grid grid-cols-2 gap-3 text-xs border-b border-slate-800 pb-3">
            <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800">
              <span className="text-slate-400 block text-[10px] uppercase font-mono">Scan A (Oct 12)</span>
              <span className="text-base font-extrabold text-amber-400">68 / 100</span>
              <span className="text-slate-500 block text-[10px]">Medium Risk</span>
            </div>
            <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800">
              <span className="text-slate-400 block text-[10px] uppercase font-mono">Scan B (Today)</span>
              <span className="text-base font-extrabold text-emerald-400">92 / 100</span>
              <span className="text-emerald-400 block text-[10px] font-bold">+24 pts gained</span>
            </div>
          </div>

          <div className="space-y-2 text-xs">
            <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 flex items-center justify-between">
              <span className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-400" />
                Resolved: Content-Security-Policy header configured
              </span>
              <span className="font-mono font-bold text-[11px]">+15 pts</span>
            </div>
            <div className="p-2.5 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 flex items-center justify-between">
              <span className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-400" />
                Resolved: Strict-Transport-Security max-age extended
              </span>
              <span className="font-mono font-bold text-[11px]">+10 pts</span>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-slate-400 flex items-center justify-between">
              <span className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-slate-500" />
                Unchanged: SPF email spoofing defense verified
              </span>
              <span className="font-mono text-[11px] text-slate-500">Stable</span>
            </div>
          </div>
        </div>
      );

    case "pdf-security-reports":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="bg-slate-950 p-5 rounded-xl border border-slate-800 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2.5">
                <Shield className="w-5 h-5 text-sky-400" />
                <div>
                  <div className="text-xs font-bold text-white uppercase tracking-wider">
                    Executive Security Audit
                  </div>
                  <div className="text-[10px] text-slate-400 font-mono">Report #SR-2026-9041</div>
                </div>
              </div>
              <span className="text-xs bg-sky-500/10 text-sky-400 border border-sky-500/20 px-2 py-0.5 rounded font-mono">
                Verified PDF
              </span>
            </div>

            <div className="flex items-center justify-between bg-slate-900 p-3 rounded-lg border border-slate-800">
              <div>
                <span className="text-[10px] uppercase font-mono text-slate-400 block">Overall Posture</span>
                <span className="text-xl font-extrabold text-white">Grade A (94/100)</span>
              </div>
              <div className="text-right">
                <span className="text-[10px] uppercase font-mono text-slate-400 block">Target URL</span>
                <span className="text-xs font-mono text-sky-300">https://clientstore.com</span>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="bg-slate-900 p-2 rounded border border-slate-800">
                <span className="text-[10px] text-slate-400 block">SSL/TLS</span>
                <span className="text-emerald-400 font-bold">100%</span>
              </div>
              <div className="bg-slate-900 p-2 rounded border border-slate-800">
                <span className="text-[10px] text-slate-400 block">Headers</span>
                <span className="text-emerald-400 font-bold">95%</span>
              </div>
              <div className="bg-slate-900 p-2 rounded border border-slate-800">
                <span className="text-[10px] text-slate-400 block">DNS & Email</span>
                <span className="text-emerald-400 font-bold">100%</span>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-slate-800/80 text-[11px] text-slate-400">
              <span>Prepared for: Acme Holdings Corp</span>
              <span className="text-sky-400 font-medium flex items-center gap-1">
                Download Full PDF <ArrowRight className="w-3 h-3" />
              </span>
            </div>
          </div>
        </div>
      );

    case "verified-badge":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="text-center space-y-2">
            <span className="text-xs uppercase font-mono text-slate-400">Embeddable Live Trust Badge</span>
            <div className="py-4 flex justify-center">
              <div className="inline-flex items-center gap-3 bg-slate-950 border border-emerald-500/30 rounded-xl px-4 py-2.5 shadow-lg">
                <div className="w-7 h-7 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center border border-emerald-500/20">
                  <BadgeCheck className="w-4 h-4" />
                </div>
                <div className="text-left">
                  <div className="text-[10px] uppercase font-mono text-slate-400">SiteSecura Verified</div>
                  <div className="text-xs font-bold text-white flex items-center gap-1.5">
                    Security Score: <span className="text-emerald-400 font-extrabold">95/100 (A+)</span>
                  </div>
                </div>
                <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse ml-2" />
              </div>
            </div>
          </div>
          <div className="bg-slate-950 p-3 rounded-lg border border-slate-800 font-mono text-[11px] text-slate-400 break-all">
            &lt;a href=&quot;https://sitesecura.com/verify/example.com&quot;&gt;<br />
            &nbsp;&nbsp;&lt;img src=&quot;https://sitesecura.com/badges/example.com.svg&quot; alt=&quot;SiteSecura Verified&quot; /&gt;<br />
            &lt;/a&gt;
          </div>
        </div>
      );

    case "white-label-branding":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="border border-indigo-500/30 rounded-xl p-4 bg-slate-950 space-y-3">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded bg-indigo-600 text-white flex items-center justify-center font-bold text-xs">
                  AP
                </div>
                <div>
                  <div className="text-xs font-bold text-white">Apex Digital Agency</div>
                  <div className="text-[10px] text-slate-400">Custom Brand Identity</div>
                </div>
              </div>
              <span className="text-[10px] bg-indigo-500/20 text-indigo-300 border border-indigo-500/30 px-2 py-0.5 rounded font-mono">
                White-Label Active
              </span>
            </div>
            <div className="text-xs space-y-2 text-slate-300">
              <div className="flex items-center justify-between bg-slate-900 p-2 rounded">
                <span className="text-slate-400">Primary Brand Color</span>
                <span className="font-mono text-indigo-400 font-semibold">#4F46E5 (Indigo)</span>
              </div>
              <div className="flex items-center justify-between bg-slate-900 p-2 rounded">
                <span className="text-slate-400">Custom Footer Disclaimer</span>
                <span className="text-slate-300 text-[11px]">&quot;Audited by Apex Digital Security&quot;</span>
              </div>
              <div className="flex items-center justify-between bg-slate-900 p-2 rounded">
                <span className="text-slate-400">SiteSecura Watermark</span>
                <span className="text-emerald-400 font-semibold">Completely Removed</span>
              </div>
            </div>
          </div>
        </div>
      );

    case "ai-security-advisor":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-300 border-b border-slate-800 pb-3">
            <Sparkles className="w-4 h-4 text-sky-400" />
            <span>AI Advisor Remediation Snippet (Nginx)</span>
          </div>
          <div className="bg-slate-950 p-3.5 rounded-xl border border-slate-800 font-mono text-[11px] text-sky-300 leading-relaxed overflow-x-auto">
            <span className="text-slate-500"># Add strict CSP & Permissions-Policy in Nginx</span><br />
            <span className="text-indigo-400">add_header</span> Content-Security-Policy <span className="text-emerald-400">&quot;default-src &apos;self&apos;; script-src &apos;self&apos; https://trusted.cdn.com; object-src &apos;none&apos;;&quot;</span> always;<br />
            <span className="text-indigo-400">add_header</span> Permissions-Policy <span className="text-emerald-400">&quot;geolocation=(), camera=(), microphone=()&quot;</span> always;<br />
            <span className="text-indigo-400">add_header</span> X-Frame-Options <span className="text-emerald-400">&quot;DENY&quot;</span> always;
          </div>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Multi-Provider AI Advisor (Groq &amp; Gemini)</span>
            <span className="text-emerald-400 font-mono text-[11px]">100 Requests/mo</span>
          </div>
        </div>
      );

    case "monthly-security-digest":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 space-y-3">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span className="text-xs font-bold text-white flex items-center gap-2">
                <MailCheck className="w-4 h-4 text-sky-400" />
                Monthly Executive Security Digest
              </span>
              <span className="text-[10px] text-slate-400 font-mono">November 2026</span>
            </div>
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <div className="bg-slate-900 p-2 rounded border border-slate-800">
                <div className="text-[10px] text-slate-400">Domains Monitored</div>
                <div className="text-sm font-extrabold text-white mt-0.5">18 Active</div>
              </div>
              <div className="bg-slate-900 p-2 rounded border border-slate-800">
                <div className="text-[10px] text-slate-400">Avg Security Score</div>
                <div className="text-sm font-extrabold text-emerald-400 mt-0.5">91.4 (+3.2)</div>
              </div>
              <div className="bg-slate-900 p-2 rounded border border-slate-800">
                <div className="text-[10px] text-slate-400">SSL Expirations</div>
                <div className="text-sm font-extrabold text-sky-400 mt-0.5">0 in 30 Days</div>
              </div>
            </div>
            <div className="text-[11px] text-slate-400 pt-1">
              Top Remediations this month: 6 Content Security Policies deployed, 3 DMARC policies tightened to reject.
            </div>
          </div>
        </div>
      );

    case "bulk-website-import":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="border-2 border-dashed border-slate-700 rounded-xl p-5 text-center space-y-2 bg-slate-950/60">
            <UploadCloud className="w-8 h-8 text-sky-400 mx-auto" />
            <div className="text-xs font-semibold text-white">client_domains_batch_q4.csv</div>
            <div className="text-[11px] text-emerald-400 font-mono">
              ✓ 48 Domains Validated • 0 Errors Detected
            </div>
          </div>
          <div className="space-y-1 text-xs text-slate-400">
            <div className="flex items-center justify-between bg-slate-950 p-2 rounded border border-slate-800 font-mono text-[11px]">
              <span>portal.clientone.com</span>
              <span className="text-emerald-400">Ready to Queue</span>
            </div>
            <div className="flex items-center justify-between bg-slate-950 p-2 rounded border border-slate-800 font-mono text-[11px]">
              <span>shop.stellarbrand.com</span>
              <span className="text-emerald-400">Ready to Queue</span>
            </div>
          </div>
        </div>
      );

    case "bulk-csv-export":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <span className="text-xs font-mono text-slate-400 uppercase">Spreadsheet Data Export</span>
            <span className="text-xs text-sky-400 font-medium flex items-center gap-1">
              <DownloadCloud className="w-3.5 h-3.5" /> CSV Ready
            </span>
          </div>
          <div className="bg-slate-950 rounded-xl border border-slate-800 p-3 overflow-x-auto text-[11px] font-mono">
            <table className="w-full text-left text-slate-300">
              <thead className="text-[10px] uppercase text-slate-500 border-b border-slate-800">
                <tr>
                  <th className="pb-1.5">Domain</th>
                  <th className="pb-1.5">Score</th>
                  <th className="pb-1.5">Grade</th>
                  <th className="pb-1.5">SSL Expiry</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                <tr>
                  <td className="py-1 text-sky-300">acme.org</td>
                  <td className="py-1 text-emerald-400">96</td>
                  <td className="py-1">A+</td>
                  <td className="py-1 text-slate-400">74 days</td>
                </tr>
                <tr>
                  <td className="py-1 text-sky-300">starlight.co</td>
                  <td className="py-1 text-emerald-400">90</td>
                  <td className="py-1">A</td>
                  <td className="py-1 text-slate-400">112 days</td>
                </tr>
                <tr>
                  <td className="py-1 text-sky-300">retailhub.io</td>
                  <td className="py-1 text-amber-400">74</td>
                  <td className="py-1">B</td>
                  <td className="py-1 text-amber-400">18 days</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      );

    case "client-portfolio-management":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="flex items-center justify-between border-b border-slate-800 pb-3">
            <span className="text-xs font-mono text-slate-400 uppercase">Client Workspaces & Folders</span>
            <span className="text-xs text-emerald-400 font-semibold">100 Domains Allocated</span>
          </div>
          <div className="space-y-2 text-xs">
            <div className="bg-slate-950 p-3 rounded-xl border border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <FolderKanban className="w-4 h-4 text-sky-400" />
                <div>
                  <div className="font-semibold text-white">Acme Holdings (14 Sites)</div>
                  <div className="text-[10px] text-slate-400">Tag: Enterprise Retainer</div>
                </div>
              </div>
              <span className="text-xs font-bold text-emerald-400 font-mono">Avg 92.4</span>
            </div>
            <div className="bg-slate-950 p-3 rounded-xl border border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <FolderKanban className="w-4 h-4 text-indigo-400" />
                <div>
                  <div className="font-semibold text-white">BlueWave SaaS (6 Sites)</div>
                  <div className="text-[10px] text-slate-400">Tag: Cloudflare / Vercel</div>
                </div>
              </div>
              <span className="text-xs font-bold text-emerald-400 font-mono">Avg 95.0</span>
            </div>
          </div>
        </div>
      );

    case "agency-support":
      return (
        <div className="bg-slate-900 border border-slate-800 rounded-2xl p-6 shadow-2xl text-slate-100 space-y-4">
          <div className="bg-slate-950 p-4 rounded-xl border border-slate-800 space-y-3">
            <div className="flex items-center justify-between border-b border-slate-800 pb-2">
              <span className="text-xs font-bold text-white flex items-center gap-2">
                <Headphones className="w-4 h-4 text-emerald-400" />
                Agency Priority Support Ticket
              </span>
              <span className="text-[10px] font-mono bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded">
                Priority SLA
              </span>
            </div>
            <div className="text-xs space-y-1.5 text-slate-300">
              <div className="text-slate-400 text-[11px]">Subject: CSP directive evaluation for multi-tenant SaaS</div>
              <div className="bg-slate-900 p-2 rounded border border-slate-800 text-[11px]">
                <span className="text-emerald-400 font-semibold">Senior Engineer Assigned:</span> &quot;We reviewed your domain report and prepared custom frame-ancestors syntax...&quot;
              </div>
            </div>
            <div className="text-[10px] text-slate-500 font-mono">
              Dedicated technical routing • Unlimited inquiries for Agency plan accounts
            </div>
          </div>
        </div>
      );

    default:
      return null;
  }
}
