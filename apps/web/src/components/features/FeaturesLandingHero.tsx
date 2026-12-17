import React from "react";
import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Code2,
  Lock,
  Mail,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";

const HERO_TRUST_ITEMS = [
  "No credit card required",
  "Non-intrusive security checks",
  "Deterministic 0–100 security scoring",
] as const;

export function FeaturesLandingHero() {
  return (
    <section
      aria-labelledby="features-hero-heading"
      className="home-hero-surface relative border-b border-[#DCE7F5] overflow-hidden"
    >
      {/* Soft radial blue/cyan background depth */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-28 -right-24 w-[460px] h-[460px] rounded-full bg-[#0866E9]/[0.08] blur-3xl home-hero-float"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-32 -left-24 w-[380px] h-[380px] rounded-full bg-[#19B9E8]/[0.12] blur-3xl"
      />

      <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-10 pb-14 sm:pt-14 sm:pb-20 lg:py-20">
        <div className="grid grid-cols-1 lg:grid-cols-12 items-center gap-10 lg:gap-12">
          {/* Left Column: Platform Headline, Copy, Primary & Secondary CTAs, Trust Items */}
          <div className="lg:col-span-6 text-center lg:text-left space-y-5 sm:space-y-6 home-hero-enter min-w-0">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/95 border border-[#DCE7F5] text-xs font-extrabold tracking-[0.06em] uppercase text-[#0B1733] shadow-2xs">
              <ShieldCheck className="w-4 h-4 text-[#0866E9] shrink-0" aria-hidden="true" />
              <span>WEBSITE SECURITY PLATFORM</span>
            </div>

            <h1
              id="features-hero-heading"
              className="text-[34px] sm:text-[42px] lg:text-[48px] xl:text-[54px] font-extrabold text-[#0B1733] tracking-[-0.025em] leading-[1.09]"
            >
              Website Security Scanner &amp; Monitoring for{" "}
              <span className="text-[#0866E9]">Modern Teams</span>
            </h1>

            <p className="text-base sm:text-lg text-[#475569] leading-relaxed max-w-xl mx-auto lg:mx-0">
              Scan, monitor and improve your website security with clear, actionable insights.
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="pt-1 flex flex-col sm:flex-row items-stretch sm:items-center justify-center lg:justify-start gap-3">
              <Link
                href="/tools/website-security-checker"
                className="min-h-[46px] inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-white bg-[#0866E9] hover:bg-[#0652BD] active:bg-[#0544A1] shadow-sm shadow-[#0866E9]/25 transition-all motion-reduce:transition-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
              >
                <span>Start Free Scan</span>
                <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
              </Link>

              <Link
                href="/pricing"
                className="min-h-[46px] inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-semibold text-sm text-[#0B1733] bg-white hover:bg-[#F3F7FF] border border-[#DCE7F5] hover:border-[#93BDF8] shadow-2xs transition-colors motion-reduce:transition-none focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
              >
                <span>View Plans &amp; Pricing</span>
              </Link>
            </div>

            {/* Compact Verified Trust Indicators */}
            <div className="pt-2 flex flex-wrap items-center justify-center lg:justify-start gap-x-6 gap-y-2.5 text-xs sm:text-sm text-[#0B1733]">
              {HERO_TRUST_ITEMS.map((item) => (
                <div key={item} className="inline-flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
                  <span className="font-medium text-[#334155]">{item}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Right Column: Focused Security Score + Security Trend Layered Visual Composition */}
          <div className="lg:col-span-6 w-full min-w-0">
            <div className="relative mx-auto max-w-xl md:max-w-[560px] lg:max-w-none md:h-[370px] lg:h-[390px] xl:h-[410px] flex flex-col gap-4 md:block">
              {/* Subtle Ambient Canvas Backdrop + Security Shield Motif (visible md+) */}
              <div
                aria-hidden="true"
                className="hidden md:flex items-center justify-center absolute inset-6 rounded-3xl bg-white/55 backdrop-blur-xs border border-[#DCE7F5]/90 shadow-[inset_0_1px_0_rgba(255,255,255,0.8)] overflow-hidden"
              >
                <div className="absolute -top-16 -right-12 w-56 h-56 rounded-full bg-[#19B9E8]/15 blur-2xl" />
                <div className="absolute -bottom-16 -left-12 w-56 h-56 rounded-full bg-[#0866E9]/10 blur-2xl" />
                {/* Subtle SVG connecting arc between Score (lower-left) & Trend (upper-right) */}
                <svg
                  viewBox="0 0 420 300"
                  className="w-full h-full opacity-60"
                  fill="none"
                >
                  <path
                    d="M 95 225 C 155 155, 250 140, 325 80"
                    stroke="#93BDF8"
                    strokeWidth="2"
                    strokeDasharray="6 6"
                  />
                  <circle cx="95" cy="225" r="4" fill="#16A34A" />
                  <circle cx="325" cy="80" r="4" fill="#0866E9" />
                </svg>
                <ShieldCheck
                  className="absolute w-32 h-32 text-[#0866E9]/[0.06]"
                  strokeWidth={1.25}
                />
              </div>

              {/* Card B — Security Trend (Upper-Right on md+, crisp stacked on mobile) */}
              <div
                aria-label="Illustrative security trend chart preview"
                className="relative md:absolute md:top-0 md:right-0 z-10 w-full md:w-[325px] lg:w-[310px] xl:w-[340px] rounded-2xl bg-white border border-[#DCE7F5] shadow-[0_22px_50px_-18px_rgba(11,23,51,0.16)] p-5 space-y-3"
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <div className="w-8 h-8 rounded-xl bg-[#EAF2FF] border border-[#DCE7F5] text-[#0866E9] flex items-center justify-center shrink-0">
                      <TrendingUp className="w-4 h-4" aria-hidden="true" />
                    </div>
                    <div>
                      <p className="text-sm font-bold text-[#0B1733] leading-tight">
                        Security Trend
                      </p>
                      <p className="text-[11px] text-[#64748B]">
                        Illustrative history view
                      </p>
                    </div>
                  </div>
                  <span className="px-2.5 py-0.5 rounded-full bg-emerald-50 text-[#16A34A] border border-emerald-200 text-[11px] font-bold shrink-0">
                    Tracked
                  </span>
                </div>

                {/* Refined Chart Surface */}
                <div className="rounded-xl bg-[#F8FBFF] border border-[#DCE7F5]/80 px-3 pt-3 pb-2">
                  <svg viewBox="0 0 260 66" className="w-full h-16 overflow-visible" aria-hidden="true">
                    <defs>
                      <linearGradient id="feat-hero-trend-fill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#0866E9" stopOpacity="0.22" />
                        <stop offset="100%" stopColor="#19B9E8" stopOpacity="0.01" />
                      </linearGradient>
                      <linearGradient id="feat-hero-trend-line" x1="0" y1="0" x2="1" y2="0">
                        <stop offset="0%" stopColor="#0866E9" />
                        <stop offset="100%" stopColor="#19B9E8" />
                      </linearGradient>
                    </defs>
                    <line x1="0" y1="16" x2="260" y2="16" stroke="#E2E8F0" strokeDasharray="3 3" />
                    <line x1="0" y1="36" x2="260" y2="36" stroke="#E2E8F0" strokeDasharray="3 3" />
                    <line x1="0" y1="56" x2="260" y2="56" stroke="#E2E8F0" />
                    <path
                      d="M 8 52 L 56 44 L 104 47 L 154 31 L 204 22 L 250 11 L 250 56 L 8 56 Z"
                      fill="url(#feat-hero-trend-fill)"
                    />
                    <path
                      d="M 8 52 L 56 44 L 104 47 L 154 31 L 204 22 L 250 11"
                      fill="none"
                      stroke="url(#feat-hero-trend-line)"
                      strokeWidth="2.5"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                    <circle cx="154" cy="31" r="3" fill="#FFFFFF" stroke="#0866E9" strokeWidth="2" />
                    <circle cx="250" cy="11" r="4" fill="#19B9E8" stroke="#FFFFFF" strokeWidth="2" />
                  </svg>
                </div>

                <div className="flex items-center justify-between text-[11px] text-[#64748B]">
                  <span>Sample history · 7D to 365D views</span>
                  <span className="font-semibold text-[#0866E9]">Posture progress</span>
                </div>
              </div>

              {/* Card A — Security Score (Lower-Left on md+, crisp stacked on mobile) */}
              <div
                aria-label="Illustrative security score preview card"
                className="relative md:absolute md:bottom-0 md:left-0 z-20 w-full md:w-[335px] lg:w-[325px] xl:w-[355px] rounded-2xl bg-white border border-[#DCE7F5] shadow-[0_24px_56px_-18px_rgba(8,102,233,0.22)] p-5 space-y-4"
              >
                <div className="flex items-center gap-4">
                  {/* Circular Deterministic Score Illustration */}
                  <div className="relative w-16 h-16 shrink-0 flex items-center justify-center">
                    <svg viewBox="0 0 64 64" className="w-16 h-16 -rotate-90" aria-hidden="true">
                      <circle
                        cx="32"
                        cy="32"
                        r="26"
                        fill="none"
                        stroke="#E2E8F0"
                        strokeWidth="6"
                      />
                      <circle
                        cx="32"
                        cy="32"
                        r="26"
                        fill="none"
                        stroke="#16A34A"
                        strokeWidth="6"
                        strokeLinecap="round"
                        strokeDasharray="163.36"
                        strokeDashoffset="16.3"
                      />
                    </svg>
                    <div className="absolute inset-0 flex flex-col items-center justify-center leading-none">
                      <span className="text-lg font-extrabold text-[#0B1733] tabular-nums">
                        90
                      </span>
                      <span className="text-[9px] font-bold text-[#64748B]">/ 100</span>
                    </div>
                  </div>

                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-[#0B1733] flex items-center gap-1.5">
                        <ShieldCheck className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
                        <span>Security Score</span>
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-[#16A34A] border border-emerald-200 text-[10px] font-bold">
                        Example
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-[#16A34A]">
                      Strong Posture Rating
                    </p>
                    <p className="text-[11px] text-[#64748B]">
                      Illustrative deterministic score example
                    </p>
                  </div>
                </div>

                {/* Compact Core Signal Pills */}
                <div className="pt-3 border-t border-[#DCE7F5] grid grid-cols-3 gap-2 text-[11px]">
                  <div className="px-2.5 py-1.5 rounded-lg bg-[#F8FBFF] border border-[#DCE7F5] flex items-center gap-1.5 text-[#0B1733] font-medium truncate">
                    <Lock className="w-3 h-3 text-[#16A34A] shrink-0" aria-hidden="true" />
                    <span className="truncate">SSL/TLS</span>
                  </div>
                  <div className="px-2.5 py-1.5 rounded-lg bg-[#F8FBFF] border border-[#DCE7F5] flex items-center gap-1.5 text-[#0B1733] font-medium truncate">
                    <Code2 className="w-3 h-3 text-[#0866E9] shrink-0" aria-hidden="true" />
                    <span className="truncate">Headers</span>
                  </div>
                  <div className="px-2.5 py-1.5 rounded-lg bg-[#F8FBFF] border border-[#DCE7F5] flex items-center gap-1.5 text-[#0B1733] font-medium truncate">
                    <Mail className="w-3 h-3 text-[#16A34A] shrink-0" aria-hidden="true" />
                    <span className="truncate">SPF/DMARC</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
