import React from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck } from "lucide-react";

export function FeaturesFinalCTA() {
  return (
    <section
      aria-labelledby="features-final-cta-heading"
      className="py-16 sm:py-20 bg-[#F3F7FF]"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="relative rounded-3xl bg-gradient-to-br from-[#0866E9] via-[#0652BD] to-[#0B2D71] text-white p-8 sm:p-14 text-center overflow-hidden shadow-[0_24px_60px_-18px_rgba(8,102,233,0.38)]">
          {/* Subtle decorative geometric glows */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -top-24 -left-20 w-80 h-80 rounded-full bg-[#19B9E8]/20 blur-3xl"
          />
          <div
            aria-hidden="true"
            className="pointer-events-none absolute -bottom-28 -right-16 w-96 h-96 rounded-full bg-[#60A5FA]/20 blur-3xl"
          />
          <ShieldCheck
            aria-hidden="true"
            className="pointer-events-none hidden sm:block absolute -right-6 -bottom-6 w-56 h-56 text-white/[0.06]"
          />

          <div className="relative z-10 max-w-3xl mx-auto space-y-5">
            <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white/15 border border-white/20 text-xs font-bold tracking-wider uppercase text-white backdrop-blur-xs">
              <ShieldCheck className="w-3.5 h-3.5 text-[#5DD8F5]" aria-hidden="true" />
              <span>GET STARTED TODAY</span>
            </div>

            <h2
              id="features-final-cta-heading"
              className="text-3xl sm:text-4xl lg:text-[44px] font-extrabold tracking-tight text-white leading-tight"
            >
              Ready to Improve Your Website Security?
            </h2>

            <p className="text-base sm:text-lg text-[#DBEAFE] max-w-2xl mx-auto leading-relaxed">
              Run a security scan, understand your website&apos;s posture and discover practical ways to improve it.
            </p>

            <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center justify-center gap-3.5">
              <Link
                href="/tools/website-security-checker"
                className="min-h-[46px] inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl bg-white hover:bg-[#F3F7FF] text-[#0866E9] font-extrabold text-sm shadow-lg transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-[#0866E9]"
              >
                <span>Start Free Scan</span>
                <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
              </Link>

              <Link
                href="/pricing"
                className="min-h-[46px] inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl bg-white/10 hover:bg-white/20 border border-white/25 text-white font-bold text-sm backdrop-blur-xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-[#0866E9]"
              >
                <span>Explore Pricing</span>
              </Link>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
