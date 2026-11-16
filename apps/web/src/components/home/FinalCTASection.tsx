import React from "react";
import Link from "next/link";
import { Shield, ArrowRight } from "lucide-react";
import { LandingScanner } from "@/components/home/LandingScanner";

export function FinalCTASection() {
  return (
    <section
      aria-labelledby="final-cta-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#071426] text-white text-center relative overflow-hidden"
    >
      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8 relative z-10">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-950/80 text-sky-400 text-xs font-bold border border-sky-800">
          <Shield className="w-3.5 h-3.5 text-sky-400" />
          <span>Instant Defensive Audit</span>
        </div>

        <div className="space-y-4">
          <h2
            id="final-cta-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-white tracking-tight leading-tight"
          >
            Know Where Your Website Stands.
            <br />
            <span className="text-sky-400">Start With a Free Security Scan.</span>
          </h2>
          <p className="text-slate-300 text-base sm:text-lg max-w-2xl mx-auto leading-relaxed">
            Run an instant, passive assessment across your SSL/TLS certificates, HTTP security headers, DNS records, and cookies in under 60 seconds.
          </p>
        </div>

        {/* Compact Hero Scanner */}
        <div className="pt-2">
          <LandingScanner
            buttonLabel="Scan Free"
            placeholder="https://yourwebsite.com"
            variant="cta"
          />
        </div>

        <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-4 text-xs text-slate-400">
          <span>Need continuous monitoring or agency reports?</span>
          <Link
            href="/pricing"
            className="inline-flex items-center gap-1 font-bold text-sky-400 hover:text-sky-300 transition-colors"
          >
            <span>Explore Plans & Pricing</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
      </div>
    </section>
  );
}
