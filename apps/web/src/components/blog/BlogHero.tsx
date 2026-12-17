import React from "react";
import Link from "next/link";
import {
  ShieldCheck,
  CheckCircle2,
  ChevronRight,
  Home,
  Lock,
  FileCode,
  Mail,
  ArrowRight,
  Globe,
} from "lucide-react";

export function BlogHero() {
  return (
    <section className="relative overflow-hidden pt-6 pb-10 sm:pt-9 sm:pb-14 border-b border-[#DCE7F5] bg-gradient-to-b from-[#EFF5FF] via-[#F5F9FF] to-[#EFF5FF]">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
        {/* Breadcrumb */}
        <nav
          aria-label="Breadcrumb"
          className="flex items-center gap-1.5 text-xs text-[#475467]"
        >
          <Link
            href="/"
            className="inline-flex items-center gap-1 hover:text-[#101828] transition-colors font-medium"
          >
            <Home className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Home</span>
          </Link>
          <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />
          <span aria-current="page" className="text-[#101828] font-semibold">
            Blog
          </span>
        </nav>

        {/* Two-Column Publication Hero */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 lg:gap-10 items-center">
          {/* Left Editorial Column */}
          <div className="lg:col-span-7 space-y-5">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider bg-white text-[#155EEF] border border-[#DCE7F5] shadow-2xs">
              <ShieldCheck className="w-3.5 h-3.5 text-[#155EEF]" aria-hidden="true" />
              <span>SITESECURA SECURITY JOURNAL</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-[44px] font-extrabold text-[#101828] tracking-tight leading-[1.14]">
              Website Security Blog &amp;{" "}
              <span className="text-[#155EEF]">Practical Guides</span>
            </h1>

            <p className="text-[#475467] text-base sm:text-lg leading-relaxed max-w-2xl">
              Explore practical website security guides, technical explanations and actionable
              tutorials to protect websites, strengthen infrastructure and understand modern
              security standards.
            </p>

            {/* Compact Trust Statements */}
            <ul className="space-y-2 text-xs sm:text-sm text-[#475467]">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                <span>Practical guides for website owners and developers.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                <span>Clear explanations of HTTPS, security headers and DNS security.</span>
              </li>
            </ul>

            {/* Dual CTA Actions */}
            <div className="pt-1 flex flex-col sm:flex-row sm:items-center gap-3">
              <a
                href="#guides"
                className="inline-flex items-center justify-center gap-2 min-h-[44px] px-5 py-2.5 rounded-xl bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-sm font-semibold shadow-sm transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
              >
                <span>Explore Security Guides</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </a>
              <Link
                href="/tools/website-security-checker"
                className="inline-flex items-center justify-center gap-2 min-h-[44px] px-5 py-2.5 rounded-xl bg-white hover:bg-[#F8FAFC] text-[#101828] border border-[#DCE7F5] text-sm font-semibold shadow-2xs transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
              >
                <span>Check Your Website Security</span>
              </Link>
            </div>
          </div>

          {/* Right Lightweight CSS/SVG Security Knowledge Illustration */}
          <div className="lg:col-span-5">
            <div
              aria-hidden="true"
              className="rounded-3xl bg-white border border-[#DCE7F5] shadow-[0_18px_45px_-18px_rgba(21,94,239,0.16)] p-4 sm:p-5 space-y-4"
            >
              {/* Browser Header Bar */}
              <div className="flex items-center justify-between gap-2 pb-3 border-b border-[#DCE7F5]">
                <div className="flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-200" />
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-200" />
                  <span className="w-2.5 h-2.5 rounded-full bg-slate-200" />
                </div>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#F8FAFC] border border-[#DCE7F5] text-[11px] font-mono text-[#475467]">
                  <Globe className="w-3 h-3 text-[#155EEF]" />
                  <span>sitesecura.com/blog</span>
                </div>
                <span className="hidden sm:inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 text-[10px] font-semibold">
                  <Lock className="w-2.5 h-2.5" />
                  HTTPS
                </span>
              </div>

              {/* Central Verified Secure Connection Pill */}
              <div className="flex items-center justify-between gap-3 rounded-2xl bg-[#EFF5FF] border border-[#DCE7F5] px-4 py-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-white border border-[#DCE7F5] text-[#155EEF] flex items-center justify-center shadow-2xs shrink-0">
                    <ShieldCheck className="w-5 h-5" />
                  </div>
                  <div>
                    <p className="text-xs font-bold text-[#101828]">
                      Verified Secure Connection
                    </p>
                    <p className="text-[11px] text-[#475467]">
                      TLS, headers &amp; DNS defense playbooks
                    </p>
                  </div>
                </div>
                <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-800 border border-emerald-200 text-[10px] font-bold">
                  Active
                </span>
              </div>

              {/* Four Domain Coverage Tiles */}
              <div className="grid grid-cols-2 gap-2.5">
                <div className="rounded-xl bg-[#F8FAFC] border border-[#DCE7F5] p-3 space-y-1">
                  <div className="flex items-center gap-1.5 text-[#16A34A]">
                    <Lock className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-bold text-[#101828]">SSL &amp; HTTPS</span>
                  </div>
                  <p className="hidden sm:block text-[11px] text-[#475467]">
                    Certificates &amp; TLS 1.3
                  </p>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#DCE7F5] p-3 space-y-1">
                  <div className="flex items-center gap-1.5 text-[#155EEF]">
                    <FileCode className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-bold text-[#101828]">Security Headers</span>
                  </div>
                  <p className="hidden sm:block text-[11px] text-[#475467]">
                    CSP, HSTS &amp; cookies
                  </p>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#DCE7F5] p-3 space-y-1">
                  <div className="flex items-center gap-1.5 text-[#2563EB]">
                    <Mail className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-bold text-[#101828]">DNS &amp; Email Security</span>
                  </div>
                  <p className="hidden sm:block text-[11px] text-[#475467]">
                    SPF, DMARC &amp; DNSSEC
                  </p>
                </div>

                <div className="rounded-xl bg-[#F8FAFC] border border-[#DCE7F5] p-3 space-y-1">
                  <div className="flex items-center gap-1.5 text-[#155EEF]">
                    <ShieldCheck className="w-3.5 h-3.5 shrink-0" />
                    <span className="text-xs font-bold text-[#101828]">Website Protection</span>
                  </div>
                  <p className="hidden sm:block text-[11px] text-[#475467]">
                    Audits &amp; hardening guides
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
