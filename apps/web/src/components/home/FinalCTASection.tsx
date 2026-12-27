import React from "react";
import Link from "next/link";
import { ShieldCheck, ArrowRight } from "lucide-react";
import { LandingScanner } from "@/components/home/LandingScanner";

export function FinalCTASection() {
  return (
    <section
      aria-labelledby="final-cta-heading"
      className="reveal-on-scroll home-hero-surface py-14 sm:py-20 lg:py-24 text-center relative overflow-hidden"
    >
      <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-subtle-grid" />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[560px] h-[280px] rounded-full bg-[#0866E9]/[0.09] blur-3xl"
      />

      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        <div className="relative overflow-hidden bg-white/85 backdrop-blur-sm rounded-3xl border border-[#CBDDF4] shadow-[0_24px_60px_-24px_rgba(11,23,51,0.18)] p-6 sm:p-10 lg:p-12 space-y-7">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute top-0 inset-x-0 h-[2px] bg-gradient-to-r from-transparent via-[#0866E9]/55 to-transparent"
          />

          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
            <ShieldCheck className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
            <span>Instant Defensive Audit</span>
          </div>

          <div className="space-y-4">
            <h2
              id="final-cta-heading"
              className="text-3xl sm:text-4xl lg:text-[44px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
            >
              Know Where Your Website Stands.{" "}
              <span className="text-[#0866E9]">Start With a Free Security Scan.</span>
            </h2>
            <p className="text-[#475569] text-base sm:text-lg max-w-2xl mx-auto leading-relaxed">
              Run an instant, passive assessment across your SSL/TLS certificates, HTTP security headers, DNS records, and cookies in under 60 seconds.
            </p>
          </div>

          {/* Compact Scanner */}
          <div className="pt-1">
            <LandingScanner
              buttonLabel="Scan Free"
              placeholder="https://yourwebsite.com"
              variant="cta"
            />
          </div>

          {/* Quick Actions & Related Destinations */}
          <div className="pt-1 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/register"
              className="min-h-[44px] inline-flex items-center justify-center gap-2 px-6 py-2.5 rounded-xl font-bold text-sm text-white bg-[#0866E9] hover:bg-[#0652BD] shadow-[0_10px_22px_-10px_rgba(8,102,233,0.6)] transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
            >
              <span>Create Free Account</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </Link>
            <Link
              href="/pricing"
              className="min-h-[44px] inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl font-semibold text-sm text-[#0B1733] bg-white hover:bg-[#F3F7FF] border border-[#CBDDF4] hover:border-[#93BDF8] shadow-2xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
            >
              <span>Explore Plans &amp; Pricing</span>
            </Link>
          </div>

          <div className="pt-3 border-t border-[#DCE7F5]/80 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-xs text-[#475569]">
            <Link
              href="/tools"
              className="min-h-[36px] inline-flex items-center gap-1 font-semibold text-[#0866E9] hover:text-[#0652BD] transition-colors focus-visible:outline-none focus-visible:underline"
            >
              <span>All Free Security Tools</span>
              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
            </Link>
            <span aria-hidden="true" className="hidden sm:inline text-[#CBDDF4]">·</span>
            <Link
              href="/blog"
              className="min-h-[36px] inline-flex items-center font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
            >
              <span>Security Blog</span>
            </Link>
            <span aria-hidden="true" className="hidden sm:inline text-[#CBDDF4]">·</span>
            <Link
              href="/security"
              className="min-h-[36px] inline-flex items-center font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
            >
              <span>Security Methodology</span>
            </Link>
            <span aria-hidden="true" className="hidden sm:inline text-[#CBDDF4]">·</span>
            <Link
              href="/about"
              className="min-h-[36px] inline-flex items-center font-semibold text-[#475569] hover:text-[#0B1733] transition-colors focus-visible:outline-none focus-visible:underline"
            >
              <span>About SiteSecura</span>
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
