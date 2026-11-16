import React from "react";
import { CheckCircle2, Shield, Calculator, ArrowUpRight, TrendingUp } from "lucide-react";
import Link from "next/link";

export function SecurityScoreSection() {
  const scoringCategories = [
    {
      name: "HTTPS & SSL/TLS Encryption",
      weight: 30,
      description:
        "Validates certificate chain trust, days until expiry, cipher negotiation, and permanent HTTP to HTTPS redirection.",
      sampleDeductions: "Expired cert (-30 pts), Incomplete redirect (-15 pts), Expiry < 14d (-10 pts)",
      color: "bg-emerald-500",
      textColor: "text-emerald-700",
      borderColor: "border-emerald-200",
      bgColor: "bg-emerald-50",
    },
    {
      name: "HTTP Security Headers",
      weight: 25,
      description:
        "Evaluates browser defenses including Content-Security-Policy (CSP), Strict-Transport-Security (HSTS), and frame protection.",
      sampleDeductions: "Missing CSP (-10 pts), Missing HSTS (-8 pts), Missing X-Frame-Options (-5 pts)",
      color: "bg-blue-500",
      textColor: "text-blue-700",
      borderColor: "border-blue-200",
      bgColor: "bg-blue-50",
    },
    {
      name: "DNS & Email Authentication",
      weight: 20,
      description:
        "Assesses domain integrity through SPF record syntax, DMARC enforcement policies (p=reject vs p=none), and DNSSEC signing.",
      sampleDeductions: "No DMARC record (-8 pts), Permissive p=none policy (-6 pts), Malformed SPF (-6 pts)",
      color: "bg-sky-500",
      textColor: "text-sky-700",
      borderColor: "border-sky-200",
      bgColor: "bg-sky-50",
    },
    {
      name: "Server Hygiene & Information Exposure",
      weight: 15,
      description:
        "Checks for banner suppression, unauthenticated directory listings, redundant redirects, and software version disclosures.",
      sampleDeductions: "Exposed detailed server version (-6 pts), Directory listing enabled (-15 pts)",
      color: "bg-indigo-500",
      textColor: "text-indigo-700",
      borderColor: "border-indigo-200",
      bgColor: "bg-indigo-50",
    },
    {
      name: "Cookie Security & Isolation",
      weight: 10,
      description:
        "Verifies that session identifiers and tracking cookies carry Secure, HttpOnly, and SameSite attributes.",
      sampleDeductions: "Missing Secure flag (-5 pts), Missing HttpOnly flag (-5 pts), Missing SameSite (-3 pts)",
      color: "bg-amber-500",
      textColor: "text-amber-700",
      borderColor: "border-amber-200",
      bgColor: "bg-amber-50",
    },
  ];

  const riskLevels = [
    { range: "90 – 100", label: "Low Risk", posture: "Strong defensive posture across all vectors", color: "text-emerald-700 bg-emerald-50 border-emerald-200" },
    { range: "75 – 89", label: "Good", posture: "Solid baseline; minor configuration gaps to address", color: "text-sky-700 bg-sky-50 border-sky-200" },
    { range: "60 – 74", label: "Medium", posture: "Moderate exposure; missing primary security headers", color: "text-amber-700 bg-amber-50 border-amber-200" },
    { range: "40 – 59", label: "High Risk", posture: "Significant vulnerabilities requiring prompt action", color: "text-orange-700 bg-orange-50 border-orange-200" },
    { range: "< 40", label: "Critical", posture: "Multiple severe failures; urgent remediation needed", color: "text-rose-700 bg-rose-50 border-rose-200" },
  ];

  return (
    <section
      id="scoring-methodology"
      aria-labelledby="scoring-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#F5F8FC] border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-16">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <Calculator className="w-3.5 h-3.5 text-blue-600" />
            <span>Deterministic Scoring Engine</span>
          </div>
          <h2
            id="scoring-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            A Security Score You Can Actually Understand
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            SiteSecura rejects subjective AI estimates and black-box scoring. Our deterministic 0–100 model applies transparent, fixed point deductions for verified defensive weaknesses.
          </p>
        </div>

        {/* 100-Point Formula Summary Card */}
        <div className="bg-white rounded-3xl border border-slate-200 p-8 sm:p-10 shadow-sm mb-12">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            <div className="lg:col-span-5 space-y-4">
              <span className="text-xs font-extrabold uppercase tracking-wider text-blue-600">
                Transparent Formula
              </span>
              <h3 className="text-2xl font-bold text-[#071426]">
                100 Base Points — Fixed Deductions = Your Score
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                Every website begins with a theoretical perfect baseline of 100 points. As our scanner evaluates your domain across 24 specific checks, verified gaps subtract defined penalty points.
              </p>
              <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
                <span className="text-xs font-bold text-slate-900 block">
                  Remediation Reclaims Points Immediately
                </span>
                <p className="text-xs text-slate-600">
                  When you resolve a finding—such as adding a missing HSTS header—re-scanning your website restores the deducted points on the spot.
                </p>
              </div>
            </div>

            {/* Visual Point Distribution Stack */}
            <div className="lg:col-span-7 space-y-4">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-400 block">
                Category Weight Distribution (Sum = 100 Points)
              </span>

              <div className="space-y-3">
                {scoringCategories.map((cat, idx) => (
                  <div key={idx} className="p-4 rounded-xl bg-slate-50/70 border border-slate-200 space-y-2">
                    <div className="flex items-center justify-between text-xs sm:text-sm">
                      <span className="font-bold text-slate-900">{cat.name}</span>
                      <span className="font-mono font-bold text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                        Up to {cat.weight} pts
                      </span>
                    </div>

                    <div className="w-full h-2 rounded-full bg-slate-200 overflow-hidden">
                      <div className={`h-full ${cat.color} rounded-full`} style={{ width: `${cat.weight}%` }} />
                    </div>

                    <div className="flex flex-col sm:flex-row sm:items-center justify-between text-[11px] text-slate-500 gap-1 pt-0.5">
                      <span>{cat.description}</span>
                      <span className="font-mono text-slate-400 shrink-0">{cat.sampleDeductions}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Numerical Risk Level Reference Table */}
        <div className="bg-white rounded-3xl border border-slate-200 p-8 shadow-sm space-y-6">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h3 className="text-lg font-bold text-[#071426]">
                Numerical Score Posture Levels
              </h3>
              <p className="text-xs text-slate-500">
                Every score maps directly to an objective risk status based on verified checks.
              </p>
            </div>
            <Link
              href="/tools/website-security-checker"
              className="inline-flex items-center gap-1 text-xs font-bold text-blue-600 hover:text-blue-800"
            >
              <span>Calculate Your Website Score</span>
              <ArrowUpRight className="w-3.5 h-3.5" />
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            {riskLevels.map((lvl, idx) => (
              <div
                key={idx}
                className={`p-4 rounded-xl border flex flex-col justify-between space-y-2 ${lvl.color}`}
              >
                <div>
                  <span className="font-mono text-lg font-black block">{lvl.range}</span>
                  <span className="text-xs font-bold uppercase tracking-wider block">{lvl.label}</span>
                </div>
                <p className="text-[11px] leading-relaxed opacity-90">{lvl.posture}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
