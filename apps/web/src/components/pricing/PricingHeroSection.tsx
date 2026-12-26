import React from "react";
import { Shield, CheckCircle2 } from "lucide-react";

/**
 * Server-rendered Pricing hero header.
 * Kept outside <Suspense> so initial HTML always exposes the primary pricing H1
 * without delaying interactive currency/billing controls below it.
 */
export function PricingHeroSection() {
  return (
    <section
      id="pricing-hero"
      aria-labelledby="pricing-hero-heading"
      className="relative pt-10 pb-6 lg:pt-14 lg:pb-8 overflow-hidden bg-gradient-to-b from-[#EAF2FF]/85 via-[#F5F8FF]/65 to-white"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-dot-matrix" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[780px] h-[320px] rounded-full bg-[#0866E9]/[0.06] blur-3xl"
      />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative text-center space-y-5">
        {/* Eyebrow */}
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
          <Shield className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
          <span className="tracking-wider uppercase text-[11px] font-mono">SiteSecura Plans</span>
        </div>

        {/* Heading */}
        <div className="max-w-3xl mx-auto space-y-3.5">
          <h1
            id="pricing-hero-heading"
            className="text-4xl sm:text-5xl lg:text-[52px] font-extrabold text-[#0B1733] tracking-tight leading-[1.08]"
          >
            Simple, Transparent Website Security Pricing
          </h1>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed font-normal max-w-2xl mx-auto">
            Run read-only SSL/TLS, DNS, header, and cookie checks for free, or upgrade for
            automated monitoring, Deep Scan, actionable fix guidance, and client PDF reports.
          </p>
        </div>

        {/* Value Highlights Strip */}
        <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs sm:text-sm font-medium text-[#0B1733] pt-0.5">
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
            <span>Start free with no card required</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
            <span>INR (₹) &amp; USD ($) pricing</span>
          </span>
          <span className="inline-flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
            <span>Monthly or annual billing (2 months free)</span>
          </span>
          <span className="inline-flex items-start sm:items-center gap-1.5 text-left">
            <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5 sm:mt-0" aria-hidden="true" />
            <span>Cancel anytime in billing settings</span>
          </span>
        </div>
      </div>
    </section>
  );
}
