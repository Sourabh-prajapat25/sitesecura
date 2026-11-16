"use client";

import React, { useState, useMemo } from "react";
import {
  Lock,
  FileCode,
  Globe,
  Cookie,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Activity,
  Server,
  Shield,
} from "lucide-react";

type CategoryId = "all" | "ssl" | "headers" | "dns" | "cookies";

interface SampleCheck {
  id: string;
  name: string;
  category: "ssl" | "headers" | "dns" | "cookies";
  categoryLabel: string;
  icon: typeof Lock;
  status: "passing" | "warning" | "critical";
  value: string;
  detail: string;
  points: string;
}

const SAMPLE_CHECKS: SampleCheck[] = [
  // --- SSL/TLS Vector (5 Checks) ---
  {
    id: "ssl-cert",
    name: "SSL Certificate Validity",
    category: "ssl",
    categoryLabel: "SSL/TLS",
    icon: Lock,
    status: "passing",
    value: "Let's Encrypt Authority X3",
    detail: "Valid trusted certificate with 48 days remaining before scheduled renewal.",
    points: "+30 pts",
  },
  {
    id: "ssl-protocols",
    name: "TLS Protocol Support",
    category: "ssl",
    categoryLabel: "SSL/TLS",
    icon: Lock,
    status: "passing",
    value: "TLS 1.3 & TLS 1.2 Enabled",
    detail: "Modern TLS supported; insecure legacy SSLv3, TLS 1.0, and 1.1 disabled.",
    points: "+0 pts",
  },
  {
    id: "ssl-redirect",
    name: "HTTPS Redirection",
    category: "ssl",
    categoryLabel: "SSL/TLS",
    icon: Lock,
    status: "passing",
    value: "301 Permanent Redirect",
    detail: "HTTP port 80 strictly upgrades to HTTPS port 443 across apex and www.",
    points: "+0 pts",
  },
  {
    id: "ssl-chain",
    name: "Certificate Chain Completeness",
    category: "ssl",
    categoryLabel: "SSL/TLS",
    icon: Lock,
    status: "passing",
    value: "Complete Trust Chain",
    detail: "Root and intermediate certificates verified against major browser trust stores.",
    points: "+0 pts",
  },
  {
    id: "ssl-ciphers",
    name: "Cipher Suite Strength",
    category: "ssl",
    categoryLabel: "SSL/TLS",
    icon: Lock,
    status: "passing",
    value: "AEAD Ciphers Negotiated",
    detail: "Zero export or deprecated CBC cipher suites accepted by the web server.",
    points: "+0 pts",
  },

  // --- Security Headers Vector (7 Checks) ---
  {
    id: "hdr-hsts",
    name: "Strict-Transport-Security (HSTS)",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "passing",
    value: "max-age=31536000",
    detail: "HSTS header present with includeSubDomains enabled for strict transport security.",
    points: "+0 pts",
  },
  {
    id: "hdr-csp",
    name: "Content-Security-Policy (CSP)",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "critical",
    value: "Header Missing",
    detail: "Missing policy increases exposure to cross-site scripting (XSS) and code injection.",
    points: "-10 pts",
  },
  {
    id: "hdr-xfo",
    name: "X-Frame-Options",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "passing",
    value: "DENY",
    detail: "Clickjacking framing protections active across all external host origins.",
    points: "+0 pts",
  },
  {
    id: "hdr-xcto",
    name: "X-Content-Type-Options",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "passing",
    value: "nosniff",
    detail: "MIME type sniffing disabled, protecting against script execution in image assets.",
    points: "+0 pts",
  },
  {
    id: "hdr-rp",
    name: "Referrer-Policy",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "passing",
    value: "strict-origin-when-cross-origin",
    detail: "Limits referral information leakage on outbound external HTTP requests.",
    points: "+0 pts",
  },
  {
    id: "hdr-perm",
    name: "Permissions-Policy",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "warning",
    value: "Partially Defined",
    detail: "Camera and microphone restricted; geolocation browser permission directive omitted.",
    points: "-4 pts",
  },
  {
    id: "hdr-coop",
    name: "Cross-Origin-Opener-Policy",
    category: "headers",
    categoryLabel: "Headers",
    icon: FileCode,
    status: "passing",
    value: "same-origin",
    detail: "Isolates browsing context against Spectre-style side-channel memory attacks.",
    points: "+0 pts",
  },

  // --- DNS & Email Security Vector (6 Checks) ---
  {
    id: "dns-spf",
    name: "SPF Record Syntax",
    category: "dns",
    categoryLabel: "DNS & Email",
    icon: Globe,
    status: "passing",
    value: "v=spf1 include:_spf.google.com ~all",
    detail: "Authorized mail hosts declared without syntax errors or redundant lookups.",
    points: "+0 pts",
  },
  {
    id: "dns-dmarc",
    name: "DMARC Policy Enforcement",
    category: "dns",
    categoryLabel: "DNS & Email",
    icon: Globe,
    status: "warning",
    value: "p=none (Monitoring Only)",
    detail: "Policy does not reject or quarantine spoofed emails claiming your domain.",
    points: "-4 pts",
  },
  {
    id: "dns-dkim",
    name: "DKIM Signature Support",
    category: "dns",
    categoryLabel: "DNS & Email",
    icon: Globe,
    status: "passing",
    value: "2048-bit RSA Selector",
    detail: "Cryptographic email authentication verified on primary mail selector.",
    points: "+0 pts",
  },
  {
    id: "dns-dnssec",
    name: "DNSSEC Zone Signing",
    category: "dns",
    categoryLabel: "DNS & Email",
    icon: Globe,
    status: "passing",
    value: "Active & Cryptographically Signed",
    detail: "RRSIG signatures present; DNS cache poisoning and redirection mitigated.",
    points: "+0 pts",
  },
  {
    id: "dns-caa",
    name: "CAA Record Restrictions",
    category: "dns",
    categoryLabel: "DNS & Email",
    icon: Globe,
    status: "warning",
    value: "No CAA Record Published",
    detail: "Any public Certificate Authority is permitted to issue certificates for this domain.",
    points: "-0 pts",
  },
  {
    id: "dns-mx",
    name: "MX Record Configuration",
    category: "dns",
    categoryLabel: "DNS & Email",
    icon: Globe,
    status: "passing",
    value: "Redundant Mail Exchangers",
    detail: "Multiple independent mail exchangers configured with prioritized failover.",
    points: "+0 pts",
  },

  // --- Cookies & Server Hygiene Vector (6 Checks) ---
  {
    id: "ck-httponly",
    name: "HttpOnly Cookie Attribute",
    category: "cookies",
    categoryLabel: "Cookies & Hygiene",
    icon: Cookie,
    status: "passing",
    value: "All Session Cookies Protected",
    detail: "Client-side JavaScript cannot read active session authentication tokens.",
    points: "+0 pts",
  },
  {
    id: "ck-secure",
    name: "Secure Cookie Directive",
    category: "cookies",
    categoryLabel: "Cookies & Hygiene",
    icon: Cookie,
    status: "critical",
    value: "1 Cookie Missing Secure Flag",
    detail: "Tracking cookie transmitted over unencrypted HTTP connections without restriction.",
    points: "-4 pts",
  },
  {
    id: "ck-samesite",
    name: "SameSite Flag",
    category: "cookies",
    categoryLabel: "Cookies & Hygiene",
    icon: Cookie,
    status: "passing",
    value: "SameSite=Lax",
    detail: "Protects against cross-site request forgery (CSRF) in third-party navigation contexts.",
    points: "+0 pts",
  },
  {
    id: "hyg-tokens",
    name: "Server Version Disclosures",
    category: "cookies",
    categoryLabel: "Cookies & Hygiene",
    icon: Server,
    status: "passing",
    value: "Server: Nginx (Version Hidden)",
    detail: "Detailed patch and distribution version strings are properly suppressed.",
    points: "+0 pts",
  },
  {
    id: "hyg-dirs",
    name: "Directory Indexing",
    category: "cookies",
    categoryLabel: "Cookies & Hygiene",
    icon: Server,
    status: "passing",
    value: "Directory Indexing Disabled",
    detail: "Directory browsing blocked; no unintended server directory structure exposed.",
    points: "+0 pts",
  },
  {
    id: "hyg-securitytxt",
    name: "security.txt RFC 9116",
    category: "cookies",
    categoryLabel: "Cookies & Hygiene",
    icon: Shield,
    status: "passing",
    value: "RFC 9116 Compliant",
    detail: "Security vulnerability disclosure policy published at /.well-known/security.txt.",
    points: "+0 pts",
  },
];

const CATEGORIES: { id: CategoryId; name: string }[] = [
  { id: "all", name: "All Checks" },
  { id: "ssl", name: "SSL/TLS" },
  { id: "headers", name: "Headers" },
  { id: "dns", name: "DNS & Email" },
  { id: "cookies", name: "Cookies & Hygiene" },
];

export function DashboardShowcase() {
  const [activeCategory, setActiveCategory] = useState<CategoryId>("dns");

  const filteredChecks = useMemo(() => {
    if (activeCategory === "all") return SAMPLE_CHECKS;
    return SAMPLE_CHECKS.filter((check) => check.category === activeCategory);
  }, [activeCategory]);

  return (
    <section
      id="dashboard-preview"
      aria-labelledby="dashboard-preview-heading"
      className="reveal-on-scroll py-14 sm:py-18 lg:py-20 bg-[#F8FAFC] text-slate-900 overflow-hidden scroll-mt-24 border-b border-slate-200/80"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Section Heading */}
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-12 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <Activity className="w-3.5 h-3.5 text-[#1677FF]" />
            <span>Product Showcase</span>
          </div>
          <h2
            id="dashboard-preview-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            See Your Website Security Clearly
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            From your first assessment to continuous monitoring, SiteSecura turns technical security signals into clear findings and actionable engineering decisions.
          </p>
        </div>

        {/* Polished Dark Navy Dashboard Window */}
        <div className="bg-[#0B1E36] rounded-3xl border border-slate-700/80 shadow-2xl shadow-slate-900/15 overflow-hidden">
          {/* Top Browser Window Controls & URL Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 bg-[#071426] border-b border-slate-800">
            <div className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-full bg-rose-500/80 inline-block" />
              <span className="w-3 h-3 rounded-full bg-amber-500/80 inline-block" />
              <span className="w-3 h-3 rounded-full bg-emerald-500/80 inline-block" />
              <div className="ml-3 flex items-center gap-2 px-3 py-1 rounded-lg bg-slate-900 border border-slate-800 text-xs font-mono text-slate-300">
                <Lock className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                <span>https://sample-app.com</span>
              </div>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="px-2.5 py-0.5 rounded-full bg-sky-500/10 text-sky-400 border border-sky-500/30 font-bold uppercase tracking-wider text-[10px]">
                DEMO / SAMPLE DATA
              </span>
              <span className="hidden sm:inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 font-semibold text-[11px]">
                <Activity className="w-3 h-3" />
                <span>Monitoring Active (Daily)</span>
              </span>
            </div>
          </div>

          {/* Dashboard Summary Header */}
          <div className="p-5 sm:p-6 border-b border-slate-800 bg-gradient-to-r from-[#0B1E36] via-[#0E2746] to-[#0B1E36]">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
              {/* Numerical Security Score Ring */}
              <div className="lg:col-span-4 flex flex-col sm:flex-row items-center gap-5 p-4 rounded-2xl bg-[#071426]/70 border border-slate-800">
                <div className="relative flex items-center justify-center shrink-0">
                  <svg width="104" height="104" className="transform -rotate-90">
                    <circle
                      cx="52"
                      cy="52"
                      r="42"
                      stroke="#1e293b"
                      strokeWidth="7"
                      fill="transparent"
                    />
                    <circle
                      cx="52"
                      cy="52"
                      r="42"
                      stroke="#10b981"
                      strokeWidth="7"
                      strokeDasharray={2 * Math.PI * 42}
                      strokeDashoffset={2 * Math.PI * 42 * (1 - 82 / 100)}
                      strokeLinecap="round"
                      fill="transparent"
                      className="transition-all duration-1000"
                    />
                  </svg>
                  <div className="absolute inset-0 flex flex-col items-center justify-center">
                    <span className="text-3xl font-black text-white tracking-tight">82</span>
                    <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">/ 100</span>
                  </div>
                </div>

                <div className="space-y-1 text-center sm:text-left">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-400 block">
                    Website Security Score
                  </span>
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30 text-xs font-bold">
                    <CheckCircle2 className="w-3 h-3" />
                    <span>Good Posture</span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed pt-0.5">
                    Based on verified defensive configuration checks.
                  </p>
                </div>
              </div>

              {/* 4 Summary Stat Metric Tiles */}
              <div className="lg:col-span-8 grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3.5 rounded-xl bg-[#071426]/60 border border-slate-800 space-y-1">
                  <span className="text-xs text-slate-400 font-medium block">Total Checks</span>
                  <span className="text-2xl font-black text-white">24</span>
                  <span className="text-[11px] text-slate-400 block">Full web perimeter</span>
                </div>

                <div className="p-3.5 rounded-xl bg-[#071426]/60 border border-slate-800 space-y-1">
                  <span className="text-xs text-slate-400 font-medium block">Passing</span>
                  <span className="text-2xl font-black text-emerald-400">19</span>
                  <span className="text-[11px] text-emerald-500/80 block">Verified compliant</span>
                </div>

                <div className="p-3.5 rounded-xl bg-[#071426]/60 border border-slate-800 space-y-1">
                  <span className="text-xs text-slate-400 font-medium block">Warnings</span>
                  <span className="text-2xl font-black text-amber-400">3</span>
                  <span className="text-[11px] text-amber-400/80 block">Configuration gaps</span>
                </div>

                <div className="p-3.5 rounded-xl bg-[#071426]/60 border border-slate-800 space-y-1">
                  <span className="text-xs text-slate-400 font-medium block">Critical Findings</span>
                  <span className="text-2xl font-black text-rose-400">2</span>
                  <span className="text-[11px] text-rose-400/80 block">Priority remediation</span>
                </div>
              </div>
            </div>
          </div>

          {/* Interactive Filter Pills */}
          <div className="px-5 sm:px-6 py-3 bg-[#071426]/90 border-b border-slate-800 flex items-center gap-2 overflow-x-auto scrollbar-none">
            <span className="text-xs text-slate-400 font-bold uppercase tracking-wider shrink-0 mr-1 hidden sm:inline">
              Filter Area:
            </span>
            {CATEGORIES.map((cat) => {
              const count =
                cat.id === "all"
                  ? SAMPLE_CHECKS.length
                  : SAMPLE_CHECKS.filter((c) => c.category === cat.id).length;
              const isActive = activeCategory === cat.id;

              return (
                <button
                  key={cat.id}
                  type="button"
                  onClick={() => setActiveCategory(cat.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap transition-all duration-150 flex items-center gap-1.5 ${
                    isActive
                      ? "bg-[#1677FF] text-white shadow-md shadow-blue-500/25 border border-blue-400/30"
                      : "bg-slate-900/80 text-slate-300 hover:bg-slate-800 hover:text-white border border-slate-800"
                  }`}
                >
                  <span>{cat.name}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono leading-none ${
                      isActive ? "bg-white/20 text-white font-bold" : "bg-slate-800 text-slate-400"
                    }`}
                  >
                    {count}
                  </span>
                </button>
              );
            })}
          </div>

          {/* Main Dashboard Workspace Content */}
          <div className="p-5 sm:p-6 space-y-4">
            {/* Filtered Count Header */}
            <div className="flex items-center justify-between text-xs text-slate-400 pb-1">
              <span>
                Showing <strong className="text-white">{filteredChecks.length}</strong>{" "}
                {activeCategory === "all"
                  ? "total sample checks"
                  : `${CATEGORIES.find((c) => c.id === activeCategory)?.name} sample checks`}
              </span>
              <span className="text-[11px] text-slate-500">
                Interactive preview of verified checks
              </span>
            </div>

            {/* Responsive Cards Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
              {filteredChecks.map((check) => {
                const Icon = check.icon;
                return (
                  <div
                    key={check.id}
                    className="p-4 rounded-xl bg-[#071426]/75 border border-slate-800 hover:border-slate-700 transition-colors flex flex-col justify-between space-y-3"
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <Icon className="w-4 h-4 text-sky-400 shrink-0" />
                          <span className="text-xs font-bold text-white truncate">
                            {check.name}
                          </span>
                        </div>
                        {check.status === "passing" && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shrink-0">
                            <CheckCircle2 className="w-3 h-3" />
                            <span>Pass</span>
                          </span>
                        )}
                        {check.status === "warning" && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-amber-500/10 text-amber-400 border border-amber-500/20 shrink-0">
                            <AlertTriangle className="w-3 h-3" />
                            <span>Warning</span>
                          </span>
                        )}
                        {check.status === "critical" && (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-bold bg-rose-500/10 text-rose-400 border border-rose-500/20 shrink-0">
                            <XCircle className="w-3 h-3" />
                            <span>Critical</span>
                          </span>
                        )}
                      </div>

                      <div className="text-xs font-mono text-slate-300 bg-slate-900/60 px-2 py-1 rounded border border-slate-800/80 truncate">
                        {check.value}
                      </div>

                      <p className="text-[11px] text-slate-400 leading-relaxed">
                        {check.detail}
                      </p>
                    </div>

                    <div className="pt-2 border-t border-slate-800/60 flex items-center justify-between text-[10px]">
                      <span className="font-semibold text-slate-400">{check.categoryLabel}</span>
                      <span
                        className={
                          check.status === "passing"
                            ? "text-emerald-400 font-semibold"
                            : check.status === "warning"
                            ? "text-amber-400 font-semibold"
                            : "text-rose-400 font-semibold"
                        }
                      >
                        {check.points}
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Bottom Disclaimer Bar */}
          <div className="px-6 py-3 bg-[#071426] border-t border-slate-800 text-center">
            <p className="text-xs text-slate-400">
              Demonstration model simulating SiteSecura customer dashboard. No external network requests are executed.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
