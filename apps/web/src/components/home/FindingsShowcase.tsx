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
  shortLabel: string;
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
      shortLabel: "Missing HSTS",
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
      shortLabel: "Missing CSP",
      title: "Missing Content-Security-Policy (CSP) Header",
      category: "HTTP Security Headers",
      severity: "Warning",
      severityColor: "text-amber-700 bg-amber-50 border-amber-200",
      scoreImpact: "-8 pts",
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
      shortLabel: "Missing DMARC",
      title: "Missing DMARC Record (_dmarc)",
      category: "DNS & Email Authentication",
      severity: "Warning",
      severityColor: "text-amber-700 bg-amber-50 border-amber-200",
      scoreImpact: "-8 pts",
      summary:
        "No valid DMARC TXT policy was found at _dmarc.sample-app.com to authenticate domain mail flows.",
      whyItMatters:
        "Without a DMARC policy, receiving mail servers cannot verify alignment or reject spoofed emails. Attackers can send forged messages pretending to be your company.",
      remediationSnippet: {
        server: "DNS TXT Record",
        code: `_dmarc.sample-app.com. IN TXT "v=DMARC1; p=reject; rua=mailto:dmarc-reports@sample-app.com; pct=100;"`,
      },
    },
    {
      id: "cookies",
      shortLabel: "Insecure Cookies",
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
      shortLabel: "Expiring SSL",
      title: "SSL/TLS Certificate Expiring Soon (<= 14 Days)",
      category: "SSL / TLS Encryption",
      severity: "High",
      severityColor: "text-rose-700 bg-rose-50 border-rose-200",
      scoreImpact: "-10 pts",
      summary:
        "The active Let's Encrypt certificate will expire in 12 days, with no recent renewal detected.",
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
  const [copyFailed, setCopyFailed] = useState(false);

  const currentFinding = sampleFindings.find((f) => f.id === selectedId) || sampleFindings[0];

  const handleCopy = async () => {
    setCopyFailed(false);
    try {
      await navigator.clipboard.writeText(currentFinding.remediationSnippet.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopyFailed(true);
    }
  };

  return (
    <section
      id="findings-remediation"
      aria-labelledby="findings-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-amber-50 text-[#B45309] text-xs font-bold border border-amber-200">
            <AlertTriangle className="w-3.5 h-3.5 text-[#F59E0B]" aria-hidden="true" />
            <span>Actionable Remediation</span>
          </div>
          <h2
            id="findings-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Don&apos;t Just Find Problems. Understand How to Fix Them.
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            Every identified issue pairs clear technical impact rationale with copy-paste server configuration snippets for your engineering team.
          </p>
        </div>

        {/* Interactive Sample Findings Report Card */}
        <div className="relative">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -inset-3 rounded-[32px] bg-gradient-to-tr from-[#0866E9]/[0.06] via-transparent to-amber-500/[0.04] blur-2xl"
          />
          <div
            className={`relative bg-white rounded-3xl border border-[#DCE7F5] border-t-4 ${
              currentFinding.severity === "High" ? "border-t-rose-500" : "border-t-amber-500"
            } overflow-hidden shadow-[0_18px_48px_-18px_rgba(11,23,51,0.12)]`}
          >
            {/* Finding Selector Tabs Header */}
            <div
              role="tablist"
              aria-label="Sample security findings"
              className="p-3.5 sm:p-5 bg-[#F5F8FF] border-b border-[#DCE7F5] flex flex-wrap items-center gap-2"
            >
              <span className="text-xs font-bold uppercase tracking-wider text-[#475569] mr-1.5 shrink-0 hidden sm:inline">
                Sample Findings:
              </span>
              {sampleFindings.map((finding) => (
                <button
                  key={finding.id}
                  type="button"
                  role="tab"
                  aria-selected={selectedId === finding.id}
                  onClick={() => {
                    setSelectedId(finding.id);
                    setCopyFailed(false);
                  }}
                  className={`min-h-[40px] sm:min-h-[38px] px-3 sm:px-3.5 py-1.5 rounded-xl text-xs font-bold whitespace-nowrap transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                    selectedId === finding.id
                      ? "bg-[#0866E9] text-white shadow-sm shadow-[#0866E9]/25"
                      : "bg-white text-[#475569] border border-[#DCE7F5] hover:bg-[#EAF2FF] hover:text-[#0B1733] hover:border-[#93BDF8]"
                  }`}
                >
                  {finding.shortLabel}
                </button>
              ))}
            </div>

            {/* Finding Detail Panel */}
            <div className="p-5 sm:p-8 lg:p-10 space-y-6 sm:space-y-8 bg-white">
              {/* Top Bar: Finding Title & Severity */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 sm:pb-6 border-b border-[#DCE7F5]">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold border ${currentFinding.severityColor}`}>
                      {currentFinding.severity}
                    </span>
                    <span className="text-xs font-bold text-rose-700 bg-rose-50 px-2.5 py-0.5 rounded-full border border-rose-200">
                      Impact: {currentFinding.scoreImpact}
                    </span>
                    <span className="text-xs text-[#475569] font-medium">
                      Category: {currentFinding.category}
                    </span>
                  </div>
                  <h3 className="text-lg sm:text-2xl font-bold text-[#0B1733] tracking-tight">
                    {currentFinding.title}
                  </h3>
                </div>

                <div className="shrink-0">
                  <span className="inline-block text-[10px] font-bold uppercase tracking-wider text-[#0866E9] bg-[#EAF2FF] px-3 py-1.5 rounded-lg border border-[#DCE7F5]">
                    DEMONSTRATION SAMPLE
                  </span>
                </div>
              </div>

              {/* Middle Grid: Step 01 Observed & Step 02 Why It Matters */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-6">
                <div className="p-4 sm:p-5 rounded-2xl bg-[#F8FBFF] border border-[#DCE7F5] space-y-2.5">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-md bg-white border border-[#DCE7F5] text-[10px] font-mono font-bold text-[#0B1733]">
                      01
                    </span>
                    <span className="text-xs font-extrabold uppercase tracking-wider text-[#0B1733] flex items-center gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-600" aria-hidden="true" />
                      <span>Observed Finding Summary</span>
                    </span>
                  </div>
                  <p className="text-sm text-[#475569] leading-relaxed font-medium">
                    {currentFinding.summary}
                  </p>
                </div>

                <div className="p-4 sm:p-5 rounded-2xl bg-[#EAF2FF]/70 border border-[#CBDDF4] space-y-2.5">
                  <div className="flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-md bg-[#0866E9] text-[10px] font-mono font-bold text-white">
                      02
                    </span>
                    <span className="text-xs font-extrabold uppercase tracking-wider text-[#0866E9] flex items-center gap-1.5">
                      <Info className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
                      <span>Why This Matters</span>
                    </span>
                  </div>
                  <p className="text-sm text-[#0B1733]/90 leading-relaxed">
                    {currentFinding.whyItMatters}
                  </p>
                </div>
              </div>

              {/* Code Remediation Snippet Block with Terminal Chrome */}
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-[#475569] flex items-center gap-2">
                    <span className="inline-flex items-center justify-center w-6 h-6 rounded-md bg-[#0B1733] text-[10px] font-mono font-bold text-white">
                      03
                    </span>
                    <Terminal className="w-3.5 h-3.5 text-[#0866E9] shrink-0" aria-hidden="true" />
                    <span>Recommended Configuration Directive ({currentFinding.remediationSnippet.server})</span>
                  </span>
                  <button
                    type="button"
                    onClick={handleCopy}
                    className="min-h-[36px] inline-flex items-center gap-1.5 text-xs font-bold text-[#0866E9] hover:text-[#0652BD] bg-[#F5F8FF] hover:bg-[#EAF2FF] px-3 py-1.5 rounded-lg border border-[#DCE7F5] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
                  >
                    {copied ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
                        <span>Copied!</span>
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Copy Snippet</span>
                      </>
                    )}
                  </button>
                </div>
                {copyFailed && (
                  <p className="text-xs text-[#475569]" role="alert">
                    Couldn&apos;t copy automatically. Select the directive below and copy it manually.
                  </p>
                )}

                <div className="rounded-2xl bg-[#0B1733] text-slate-100 border border-slate-800 ring-1 ring-white/5 overflow-hidden shadow-lg">
                  <div className="px-4 py-2 bg-[#071124] border-b border-slate-800/90 flex items-center justify-between text-[11px] font-mono text-slate-400">
                    <div className="flex items-center gap-1.5" aria-hidden="true">
                      <span className="w-2.5 h-2.5 rounded-full bg-rose-400/75" />
                      <span className="w-2.5 h-2.5 rounded-full bg-amber-400/75" />
                      <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/75" />
                    </div>
                    <span>{currentFinding.remediationSnippet.server}</span>
                  </div>
                  <div className="p-4 sm:p-5 font-mono text-xs sm:text-sm overflow-x-auto">
                    <pre className="whitespace-pre-wrap break-words leading-relaxed text-emerald-300">
                      {currentFinding.remediationSnippet.code}
                    </pre>
                  </div>
                </div>
              </div>

              <div className="p-3.5 sm:p-4 rounded-xl bg-[#F5F8FF] border border-[#DCE7F5] flex items-center justify-between text-xs text-[#475569]">
                <span>
                  Demonstration sample illustrating SiteSecura finding structure. Real scans evaluate your actual domain headers and DNS records.
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
