"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  XCircle,
  FileCode,
  Check,
  Copy,
  Terminal,
  ShieldAlert,
  ArrowRight,
  Info,
} from "lucide-react";

interface SampleFinding {
  id: string;
  title: string;
  category: string;
  severity: "Critical" | "High" | "Warning";
  severityColor: string;
  scoreImpact: string;
  summary: string;
  whyItMatters: string;
  remediationSnippet: {
    server: string;
    code: string;
  };
}

export function FindingsShowcase() {
  const sampleFindings: SampleFinding[] = [
    {
      id: "hsts",
      title: "Missing Strict-Transport-Security (HSTS) Header",
      category: "HTTP Security Headers",
      severity: "Warning",
      severityColor: "text-amber-700 bg-amber-50 border-amber-200",
      scoreImpact: "-8 pts",
      summary:
        "Strict-Transport-Security was not observed on the apex HTTPS response header set.",
      whyItMatters:
        "Without HSTS, browsers may attempt initial insecure HTTP connections before redirecting to HTTPS, exposing visitors to SSL-stripping and man-in-the-middle downgrade attacks on public networks.",
      remediationSnippet: {
        server: "Nginx Configuration",
        code: `add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;`,
      },
    },
    {
      id: "csp",
      title: "Missing Content-Security-Policy (CSP) Header",
      category: "HTTP Security Headers",
      severity: "High",
      severityColor: "text-rose-700 bg-rose-50 border-rose-200",
      scoreImpact: "-10 pts",
      summary:
        "No Content-Security-Policy header was observed restricting source origins for scripts, styles, or iframes.",
      whyItMatters:
        "A Content-Security-Policy is the single most effective defense against Cross-Site Scripting (XSS). Without it, injected inline scripts or unauthorized third-party scripts execute with full visitor permissions.",
      remediationSnippet: {
        server: "Nginx / Reverse Proxy",
        code: `add_header Content-Security-Policy "default-src 'self'; script-src 'self' https://trusted-cdn.com; object-src 'none';" always;`,
      },
    },
    {
      id: "dmarc",
      title: "Weak DMARC Policy (p=none)",
      category: "DNS & Email Authentication",
      severity: "Warning",
      severityColor: "text-amber-700 bg-amber-50 border-amber-200",
      scoreImpact: "-6 pts",
      summary:
        "DMARC record exists at _dmarc.sample-app.com, but its policy tag is set to p=none (monitoring mode).",
      whyItMatters:
        "A policy of p=none instructs receiving mail servers to collect telemetry without blocking spoofed emails. Attackers can still send forged emails pretending to be your company.",
      remediationSnippet: {
        server: "DNS TXT Record",
        code: `_dmarc.sample-app.com. IN TXT "v=DMARC1; p=reject; rua=mailto:dmarc-reports@sample-app.com; pct=100;"`,
      },
    },
    {
      id: "cookies",
      title: "Missing Secure & HttpOnly Flags on Session Cookies",
      category: "Cookie Security",
      severity: "High",
      severityColor: "text-rose-700 bg-rose-50 border-rose-200",
      scoreImpact: "-5 pts",
      summary:
        "The session cookie was issued without the HttpOnly and Secure attributes in Set-Cookie header.",
      whyItMatters:
        "Cookies missing HttpOnly can be accessed by client-side JavaScript, allowing malicious scripts to steal user sessions. Missing Secure allows cookies to be transmitted over unencrypted HTTP.",
      remediationSnippet: {
        server: "Express / Node.js Middleware",
        code: `res.cookie('session_id', token, {
  httpOnly: true,
  secure: true,
  sameSite: 'lax',
  maxAge: 86400000
});`,
      },
    },
    {
      id: "ssl-expiry",
      title: "SSL/TLS Certificate Approaching Expiration (<30 Days)",
      category: "SSL / TLS Encryption",
      severity: "Warning",
      severityColor: "text-amber-700 bg-amber-50 border-amber-200",
      scoreImpact: "-10 pts",
      summary:
        "The active Let's Encrypt certificate will expire in 18 days, with no recent renewal detected.",
      whyItMatters:
        "If certificate renewal fails, browsers will display a full-screen security interstitial (NET::ERR_CERT_DATE_INVALID) warning users away from your site.",
      remediationSnippet: {
        server: "Certbot / Linux CLI",
        code: `certbot renew --dry-run
# Ensure systemd timer or cron job is active:
systemctl status certbot.timer`,
      },
    },
  ];

  const [selectedId, setSelectedId] = useState(sampleFindings[0].id);
  const [copied, setCopied] = useState(false);

  const currentFinding = sampleFindings.find((f) => f.id === selectedId) || sampleFindings[0];

  const handleCopy = () => {
    navigator.clipboard.writeText(currentFinding.remediationSnippet.code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <section
      id="findings-remediation"
      aria-labelledby="findings-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-white border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-16">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-amber-100/80 text-amber-800 text-xs font-bold border border-amber-200">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
            <span>Actionable Remediation</span>
          </div>
          <h2
            id="findings-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Don&apos;t Just Find Problems. Understand How to Fix Them.
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            Every identified issue pairs clear technical impact rationale with copy-paste server configuration snippets for your engineering team.
          </p>
        </div>

        {/* Interactive Sample Findings Card */}
        <div className="bg-[#F5F8FC] rounded-3xl border border-slate-200 overflow-hidden shadow-sm">
          {/* Finding Selector Tabs Header */}
          <div className="p-4 sm:p-5 bg-white border-b border-slate-200 flex items-center gap-2 overflow-x-auto scrollbar-none">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400 mr-2 shrink-0">
              Sample Findings:
            </span>
            {sampleFindings.map((finding) => (
              <button
                key={finding.id}
                type="button"
                onClick={() => setSelectedId(finding.id)}
                className={`px-3 py-2 rounded-xl text-xs font-bold whitespace-nowrap transition-all ${
                  selectedId === finding.id
                    ? "bg-[#071426] text-white shadow-sm"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {finding.title.split(" ")[0]} {finding.title.split(" ")[1]}
              </button>
            ))}
          </div>

          {/* Finding Detail Panel */}
          <div className="p-6 sm:p-10 space-y-8">
            {/* Top Bar: Finding Title & Severity */}
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-6 border-b border-slate-200">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold border ${currentFinding.severityColor}`}>
                    {currentFinding.severity}
                  </span>
                  <span className="text-xs font-bold text-rose-600 bg-rose-50 px-2 py-0.5 rounded border border-rose-200">
                    Impact: {currentFinding.scoreImpact}
                  </span>
                  <span className="text-xs text-slate-500 font-medium">
                    Category: {currentFinding.category}
                  </span>
                </div>
                <h3 className="text-xl sm:text-2xl font-bold text-[#071426] tracking-tight">
                  {currentFinding.title}
                </h3>
              </div>

              <div className="shrink-0">
                <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500 bg-white px-3 py-1.5 rounded-lg border border-slate-200">
                  DEMONSTRATION SAMPLE
                </span>
              </div>
            </div>

            {/* Middle Grid: Summary & Why It Matters */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="p-5 rounded-2xl bg-white border border-slate-200 space-y-2">
                <span className="text-xs font-extrabold uppercase tracking-wider text-slate-400 block">
                  Observed Finding Summary
                </span>
                <p className="text-sm text-slate-700 leading-relaxed font-medium">
                  {currentFinding.summary}
                </p>
              </div>

              <div className="p-5 rounded-2xl bg-blue-50/70 border border-blue-200 space-y-2">
                <span className="text-xs font-extrabold uppercase tracking-wider text-blue-900 block">
                  Why This Matters
                </span>
                <p className="text-sm text-slate-700 leading-relaxed">
                  {currentFinding.whyItMatters}
                </p>
              </div>
            </div>

            {/* Code Remediation Snippet Block */}
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <Terminal className="w-3.5 h-3.5 text-blue-600" />
                  <span>Recommended Configuration Directive ({currentFinding.remediationSnippet.server})</span>
                </span>
                <button
                  type="button"
                  onClick={handleCopy}
                  className="inline-flex items-center gap-1 text-xs font-bold text-blue-600 hover:text-blue-800 bg-white px-2.5 py-1 rounded-md border border-slate-200 transition-colors shadow-2xs"
                >
                  {copied ? (
                    <>
                      <Check className="w-3.5 h-3.5 text-emerald-600" />
                      <span>Copied!</span>
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5" />
                      <span>Copy Snippet</span>
                    </>
                  )}
                </button>
              </div>

              <div className="p-4 sm:p-5 rounded-2xl bg-[#071426] text-slate-100 font-mono text-xs sm:text-sm border border-slate-800 overflow-x-auto shadow-inner">
                <pre className="whitespace-pre-wrap leading-relaxed text-emerald-400">
                  {currentFinding.remediationSnippet.code}
                </pre>
              </div>
            </div>

            <div className="p-4 rounded-xl bg-white border border-slate-200 flex items-center justify-between text-xs text-slate-500">
              <span>
                Demonstration sample illustrating SiteSecura finding structure. Real scans evaluate your actual domain headers and DNS records.
              </span>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
