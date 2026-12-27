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
  const [showAllMobile, setShowAllMobile] = useState(false);

  const filteredChecks = useMemo(() => {
    if (activeCategory === "all") return SAMPLE_CHECKS;
    return SAMPLE_CHECKS.filter((check) => check.category === activeCategory);
  }, [activeCategory]);

  return (
    <section
      id="dashboard-preview"
      aria-labelledby="dashboard-preview-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-white text-[#0B1733] overflow-hidden scroll-mt-24 border-b border-[#DCE7F5]"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Light Section Heading */}
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-14">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0652BD] text-xs font-bold border border-[#DCE7F5]">
            <Activity className="w-3.5 h-3.5 text-[#0652BD]" aria-hidden="true" />
            <span>Product Showcase</span>
          </div>
          <h2
            id="dashboard-preview-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            See Your Website Security Clearly
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            From your first assessment to continuous monitoring, SiteSecura turns technical security signals into clear findings and actionable engineering decisions.
          </p>
        </div>

        {/* Restored Deep-Navy Dark Cybersecurity Dashboard Illustration with Subtle Ambient Illumination */}
        <div className="relative">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -inset-4 sm:-inset-6 rounded-[36px] bg-gradient-to-b from-[#0866E9]/[0.08] via-[#38BDF8]/[0.05] to-transparent blur-2xl"
          />
          <div className="relative dashboard-showcase-dark rounded-3xl border shadow-[0_30px_70px_-20px_rgba(8,20,38,0.48)] ring-1 ring-[#38BDF8]/15 overflow-hidden text-[#CBD5E1]">
          <div
            aria-hidden="true"
            className="h-[2px] w-full bg-gradient-to-r from-transparent via-[#38BDF8]/45 to-transparent"
          />
          {/* Top Dark Toolbar: Window Dots, Sample Domain, Demo Disclosure & Monitoring Status */}
          <div className="flex flex-wrap items-center justify-between gap-2.5 sm:gap-3 px-4 sm:px-6 py-3.5 bg-[#0D1B30] border-b border-[#263B56]">
            <div className="flex items-center gap-3 min-w-0">
              <div className="hidden sm:flex items-center gap-1.5 shrink-0" aria-hidden="true">
                <span className="w-2.5 h-2.5 rounded-full bg-rose-400/75" />
                <span className="w-2.5 h-2.5 rounded-full bg-amber-400/75" />
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/75" />
              </div>
              <div className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-[#12243B] border border-[#263B56] text-[11px] sm:text-xs font-mono text-[#F8FAFC] min-w-0 truncate">
                <Lock className="w-3.5 h-3.5 text-[#22C55E] shrink-0" aria-hidden="true" />
                <span className="truncate">https://sample-app.com</span>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="px-2.5 py-0.5 rounded-full bg-[#1E40AF]/65 text-[#DBEAFE] border border-[#3B82F6]/50 font-bold uppercase tracking-wider text-[10px]">
                DEMO / SAMPLE DATA
              </span>
              <span className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#22C55E]/15 text-[#86EFAC] border border-[#22C55E]/40 font-semibold text-[11px]">
                <Activity className="w-3 h-3 text-[#22C55E]" aria-hidden="true" />
                <span>Monitoring Active (Daily)</span>
              </span>
            </div>
          </div>

          <div className="flex flex-col xl:flex-row">
            {/* Desktop Dark Sidebar: Sample Vector Health Bars & Engine Metadata */}
            <aside
              aria-label="Sample vector posture summary"
              className="hidden xl:flex flex-col justify-between w-60 shrink-0 bg-[#0D1B30] border-r border-[#263B56] p-5 space-y-6"
            >
              <div className="space-y-5">
                <div className="space-y-1">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#94A3B8] block">
                    Sample Posture
                  </span>
                  <p className="text-sm font-bold text-[#F8FAFC]">Perimeter Overview</p>
                  <p className="text-xs text-[#94A3B8] leading-relaxed">
                    Deterministic breakdown across 24 sample checks.
                  </p>
                </div>

                {/* Deterministic Category Progress Bars derived strictly from SAMPLE_CHECKS */}
                <div className="pt-4 border-t border-[#263B56] space-y-3.5">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-[#94A3B8] block">
                    Vector Health (Sample)
                  </span>
                  {[
                    { id: "ssl" as const, label: "SSL / TLS" },
                    { id: "headers" as const, label: "Headers" },
                    { id: "dns" as const, label: "DNS & Email" },
                    { id: "cookies" as const, label: "Cookies" },
                  ].map((vec) => {
                    const total = SAMPLE_CHECKS.filter((c) => c.category === vec.id).length;
                    const passing = SAMPLE_CHECKS.filter(
                      (c) => c.category === vec.id && c.status === "passing"
                    ).length;
                    const pct = Math.round((passing / total) * 100);
                    return (
                      <div key={vec.id} className="space-y-1.5">
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-[#CBD5E1] font-medium">{vec.label}</span>
                          <span className="text-[#F8FAFC] font-mono text-[11px] font-semibold">
                            {passing}/{total}
                          </span>
                        </div>
                        <div className="h-2 w-full rounded-full bg-[#12243B] overflow-hidden border border-[#263B56]">
                          <div
                            className={`h-full rounded-full ${
                              pct === 100 ? "bg-[#22C55E]" : pct >= 70 ? "bg-[#3B82F6]" : "bg-[#F59E0B]"
                            }`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="p-3.5 rounded-xl bg-[#12243B] border border-[#263B56] space-y-1 text-[11px] text-[#94A3B8] leading-relaxed">
                <span className="font-bold text-[#F8FAFC] block">Sample Model</span>
                <span>Static demonstration dataset illustrating SiteSecura check structure.</span>
              </div>
            </aside>

            {/* Right Workspace Area */}
            <div className="flex-1 min-w-0">
              {/* Dashboard Summary Header */}
              <div className="p-5 sm:p-6 border-b border-[#263B56] bg-[#0D1B30]/75">
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 sm:gap-6 items-center">
                  {/* Numerical Security Score Ring */}
                  <div className="lg:col-span-5 flex flex-col sm:flex-row items-center gap-5 p-4 rounded-2xl bg-[#12243B] border border-[#263B56]">
                    <div className="relative flex items-center justify-center shrink-0">
                      <svg width="104" height="104" className="transform -rotate-90" aria-hidden="true">
                        <circle
                          cx="52"
                          cy="52"
                          r="42"
                          stroke="#263B56"
                          strokeWidth="7"
                          fill="transparent"
                        />
                        <circle
                          cx="52"
                          cy="52"
                          r="42"
                          stroke="#22C55E"
                          strokeWidth="7"
                          strokeDasharray={2 * Math.PI * 42}
                          strokeDashoffset={2 * Math.PI * 42 * (1 - 82 / 100)}
                          strokeLinecap="round"
                          fill="transparent"
                          className="transition-all duration-1000"
                        />
                      </svg>
                      <div className="absolute inset-0 flex flex-col items-center justify-center">
                        <span className="text-3xl font-black text-[#F8FAFC] tracking-tight">82</span>
                        <span className="text-[10px] font-bold text-[#94A3B8] uppercase tracking-wider">/ 100</span>
                      </div>
                    </div>

                    <div className="space-y-1.5 text-center sm:text-left">
                      <span className="text-xs font-bold uppercase tracking-wider text-[#94A3B8] block">
                        Website Security Score
                      </span>
                      <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-[#22C55E]/15 text-[#86EFAC] border border-[#22C55E]/40 text-xs font-bold">
                        <CheckCircle2 className="w-3 h-3 text-[#22C55E]" aria-hidden="true" />
                        <span>Good Posture</span>
                      </div>
                      <p className="text-xs text-[#CBD5E1] leading-relaxed">
                        Based on verified defensive configuration checks.
                      </p>
                    </div>
                  </div>

                  {/* 4 Summary Stat Metric Tiles */}
                  <div className="lg:col-span-7 grid grid-cols-2 sm:grid-cols-4 gap-3">
                    <div className="p-3.5 sm:p-4 rounded-xl bg-[#12243B] border border-[#263B56] border-t-2 border-t-[#3B82F6]/70 space-y-1">
                      <span className="text-xs text-[#94A3B8] font-medium block">Total Checks</span>
                      <span className="text-2xl font-black text-[#F8FAFC] block">24</span>
                      <span className="text-[11px] text-[#CBD5E1] block">Full web perimeter</span>
                    </div>

                    <div className="p-3.5 sm:p-4 rounded-xl bg-[#12243B] border border-[#263B56] border-t-2 border-t-[#22C55E]/70 space-y-1">
                      <span className="text-xs text-[#94A3B8] font-medium block">Passing</span>
                      <span className="text-2xl font-black text-[#4ADE80] block">19</span>
                      <span className="text-[11px] text-[#86EFAC] block">Verified compliant</span>
                    </div>

                    <div className="p-3.5 sm:p-4 rounded-xl bg-[#12243B] border border-[#263B56] border-t-2 border-t-[#F59E0B]/70 space-y-1">
                      <span className="text-xs text-[#94A3B8] font-medium block">Warnings</span>
                      <span className="text-2xl font-black text-[#F59E0B] block">3</span>
                      <span className="text-[11px] text-[#FCD34D] block">Configuration gaps</span>
                    </div>

                    <div className="p-3.5 sm:p-4 rounded-xl bg-[#12243B] border border-[#263B56] border-t-2 border-t-[#EF4444]/70 space-y-1">
                      <span className="text-xs text-[#94A3B8] font-medium block">Critical Findings</span>
                      <span className="text-2xl font-black text-[#F87171] block">2</span>
                      <span className="text-[11px] text-[#FCA5A5] block">Priority fixes</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* Interactive Filter Pills */}
              <div className="px-4 sm:px-6 py-3.5 bg-[#0D1B30] border-b border-[#263B56] flex flex-wrap items-center gap-2">
                <span className="text-xs text-[#94A3B8] font-bold uppercase tracking-wider shrink-0 mr-1 hidden sm:inline">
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
                      aria-pressed={isActive}
                      className={`min-h-[40px] sm:min-h-[38px] px-3 sm:px-3.5 py-1.5 rounded-xl text-xs font-semibold whitespace-nowrap transition-all duration-150 flex items-center gap-1.5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#3B82F6] ${
                        isActive
                          ? "bg-[#2563EB] text-white shadow-sm shadow-[#2563EB]/30 border border-[#3B82F6]"
                          : "bg-[#12243B] text-[#CBD5E1] hover:text-[#F8FAFC] hover:bg-[#182D48] border border-[#263B56]"
                      }`}
                    >
                      <span>{cat.name}</span>
                      <span
                        className={`px-1.5 py-0.5 rounded-full text-[10px] font-mono leading-none ${
                          isActive
                            ? "bg-[#1E3A8A] text-[#EFF6FF] font-bold"
                            : "bg-[#081426] text-[#94A3B8] border border-[#263B56]"
                        }`}
                      >
                        {count}
                      </span>
                    </button>
                  );
                })}
              </div>

              {/* Main Dark Cards Grid */}
              <div className="p-5 sm:p-6 space-y-4 bg-[#081426]">
                {/* Filtered Count Header */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#94A3B8] pb-1">
                  <span>
                    Showing <strong className="text-[#F8FAFC]">{filteredChecks.length}</strong>{" "}
                    {activeCategory === "all"
                      ? "total sample checks"
                      : `${CATEGORIES.find((c) => c.id === activeCategory)?.name} sample checks`}
                  </span>
                  <span className="text-[11px] text-[#94A3B8]">
                    Interactive preview of verified checks
                  </span>
                </div>

                {/* Responsive Cards Grid */}
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3.5 sm:gap-4">
                  {filteredChecks.map((check, idx) => {
                    const Icon = check.icon;
                    const hiddenOnMobile = !showAllMobile && idx >= 3;
                    return (
                      <div
                        key={check.id}
                        className={`p-4 rounded-2xl bg-[#12243B] border border-[#263B56] hover:bg-[#182D48] hover:border-[#3B82F6]/60 transition-colors flex-col justify-between space-y-3 ${
                          hiddenOnMobile ? "hidden sm:flex" : "flex"
                        }`}
                      >
                        <div className="space-y-2.5">
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-2 min-w-0">
                              <Icon className="w-4 h-4 text-[#60A5FA] shrink-0" aria-hidden="true" />
                              <span className="text-xs font-bold text-[#F8FAFC] truncate">
                                {check.name}
                              </span>
                            </div>
                            {check.status === "passing" && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#22C55E]/15 text-[#86EFAC] border border-[#22C55E]/40 shrink-0">
                                <CheckCircle2 className="w-3 h-3 text-[#22C55E]" aria-hidden="true" />
                                <span>Pass</span>
                              </span>
                            )}
                            {check.status === "warning" && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#F59E0B]/15 text-[#FCD34D] border border-[#F59E0B]/40 shrink-0">
                                <AlertTriangle className="w-3 h-3 text-[#F59E0B]" aria-hidden="true" />
                                <span>Warning</span>
                              </span>
                            )}
                            {check.status === "critical" && (
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#EF4444]/15 text-[#FCA5A5] border border-[#EF4444]/40 shrink-0">
                                <XCircle className="w-3 h-3 text-[#F87171]" aria-hidden="true" />
                                <span>Critical</span>
                              </span>
                            )}
                          </div>

                          <div className="text-xs font-mono text-[#CBD5E1] bg-[#081426] px-2.5 py-1.5 rounded-lg border border-[#263B56] truncate">
                            {check.value}
                          </div>

                          <p className="text-xs text-[#94A3B8] leading-relaxed">
                            {check.detail}
                          </p>
                        </div>

                        <div className="pt-2.5 border-t border-[#263B56] flex items-center justify-between text-[11px]">
                          <span className="font-semibold text-[#94A3B8]">{check.categoryLabel}</span>
                          <span
                            className={
                              check.status === "passing"
                                ? "text-[#86EFAC] font-semibold"
                                : check.status === "warning"
                                ? "text-[#FCD34D] font-semibold"
                                : "text-[#FCA5A5] font-semibold"
                            }
                          >
                            {check.points}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>

                {filteredChecks.length > 3 && (
                  <div className="sm:hidden pt-1 flex justify-center">
                    <button
                      type="button"
                      onClick={() => setShowAllMobile((prev) => !prev)}
                      className="min-h-[44px] px-4 py-2.5 rounded-xl text-xs font-bold text-[#93C5FD] bg-[#12243B] hover:bg-[#182D48] border border-[#263B56] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#3B82F6]"
                    >
                      {showAllMobile
                        ? "Show fewer checks"
                        : `Show all ${filteredChecks.length} checks`}
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>

            {/* Bottom Disclaimer Bar */}
            <div className="px-6 py-3 bg-[#0D1B30] border-t border-[#263B56] text-center">
              <p className="text-xs text-[#94A3B8]">
                Demonstration model simulating SiteSecura customer dashboard. No external network requests are executed.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
