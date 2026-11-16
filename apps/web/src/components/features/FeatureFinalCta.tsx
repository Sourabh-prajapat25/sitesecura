import React from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Zap } from "lucide-react";

interface FeatureFinalCtaProps {
  featureName: string;
}

export function FeatureFinalCta({ featureName }: FeatureFinalCtaProps) {
  return (
    <section className="py-20 bg-gradient-to-b from-slate-900 to-slate-950 text-white relative overflow-hidden">
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[500px] h-[300px] bg-sky-500/10 blur-[140px] rounded-full pointer-events-none" />

      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-8 relative z-10">
        <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-sky-500/10 border border-sky-500/20 text-sky-400 text-xs font-semibold uppercase tracking-wider">
          <ShieldCheck className="w-4 h-4" />
          <span>Defend Your Web Perimeter</span>
        </div>

        <h2 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight leading-tight">
          Ready to Elevate Your Website Security with {featureName}?
        </h2>

        <p className="text-base text-slate-300 max-w-2xl mx-auto leading-relaxed">
          Join developers, agencies, and businesses who rely on SiteSecura for continuous, passive security audits and proactive drift detection.
        </p>

        <div className="flex flex-col sm:flex-row items-center justify-center gap-4 pt-2">
          <Link
            href="/tools/website-security-checker"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl font-bold text-sm bg-gradient-to-r from-sky-500 to-cyan-500 hover:from-sky-400 hover:to-cyan-400 text-white shadow-lg shadow-sky-500/25 transition-all transform hover:-translate-y-0.5"
          >
            <Zap className="w-4 h-4" />
            <span>Run Free Security Scan</span>
          </Link>
          <Link
            href="/pricing"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl font-semibold text-sm bg-slate-800/80 hover:bg-slate-700/80 text-slate-200 border border-slate-700 transition-all"
          >
            <span>View All Plans &amp; Pricing</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>

        <div className="text-xs text-slate-500 pt-4">
          No credit card required for instant free scans • 100% passive &amp; non-disruptive
        </div>
      </div>
    </section>
  );
}
