import React from "react";
import { CheckCircle2 } from "lucide-react";
import { LandingScanner } from "@/components/home/LandingScanner";

export function HeroSection() {
  return (
    <section
      id="scan-hero"
      aria-labelledby="hero-heading"
      className="relative pt-12 sm:pt-16 lg:pt-20 pb-16 sm:pb-20 lg:pb-24 bg-white border-b border-slate-200/80 overflow-hidden"
    >
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
        {/* Main H1 Heading — Exactly 2 Lines on Desktop with 68-76px Typography */}
        <h1
          id="hero-heading"
          className="animate-hero-h1 text-4xl sm:text-6xl lg:text-[72px] xl:text-[76px] font-black text-[#071426] tracking-tight leading-[1.08] sm:leading-[1.06] max-w-5xl mx-auto"
        >
          <span>Understand Your Website</span>
          <br className="hidden sm:inline" />
          <span> Security in <span className="text-[#1677FF]">60 Seconds.</span></span>
        </h1>

        {/* Supporting Description — Muted Slate Typography with 780-850px Max Width */}
        <p className="animate-hero-desc mt-5 sm:mt-6 text-slate-600 text-base sm:text-lg lg:text-xl max-w-[820px] mx-auto leading-relaxed">
          Scan your website for SSL/TLS, HTTPS, security headers, DNS, email authentication, cookies and configuration weaknesses. Get a clear security score, understandable findings and practical recommendations to improve your website&apos;s security posture.
        </p>

        {/* Hero Scanner Input Form (32-40px spacing below description) */}
        <div className="animate-hero-form mt-8 sm:mt-10">
          <LandingScanner
            buttonLabel="Scan Free"
            placeholder="https://yourwebsite.com"
            helperText={false}
            variant="hero"
          />
        </div>

        {/* Hero Trust Indicators (Restored from Production) */}
        <div className="animate-hero-trust mt-7 sm:mt-8 flex flex-wrap items-center justify-center gap-4 sm:gap-8 text-xs sm:text-sm text-slate-600">
          <div className="inline-flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" aria-hidden="true" />
            <span className="font-medium">Real automated security checks</span>
          </div>

          <div className="inline-flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" aria-hidden="true" />
            <span className="font-medium">No credit card required</span>
          </div>

          <div className="inline-flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" aria-hidden="true" />
            <span className="font-medium">No account required</span>
          </div>
        </div>
      </div>
    </section>
  );
}
