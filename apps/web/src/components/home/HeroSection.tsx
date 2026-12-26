import React from "react";
import fs from "node:fs";
import path from "node:path";
import Image from "next/image";
import Link from "next/link";
import { ArrowRight, CheckCircle2, ImageIcon, ShieldCheck } from "lucide-react";
import { LandingScanner } from "@/components/home/LandingScanner";

const DASHBOARD_PREVIEW_SRC = "/images/home/sitesecura-dashboard-preview.webp";

function hasSuppliedDashboardPreview(): boolean {
  const candidates = [
    path.join(process.cwd(), "public", "images", "home", "sitesecura-dashboard-preview.webp"),
    path.join(process.cwd(), "apps", "web", "public", "images", "home", "sitesecura-dashboard-preview.webp"),
  ];
  return candidates.some((candidate) => {
    try {
      return fs.existsSync(candidate) && fs.statSync(candidate).size > 0;
    } catch {
      return false;
    }
  });
}

const HERO_TRUST_ITEMS = [
  "Real automated security checks",
  "No credit card required",
  "No account required",
];

export function HeroSection() {
  const hasDashboardAsset = hasSuppliedDashboardPreview();

  return (
    <section
      id="scan-hero"
      aria-labelledby="hero-heading"
      className="home-hero-surface relative border-b border-[#DCE7F5] overflow-hidden"
    >
      {/* Subtle decorative background accents (GPU-only, hidden from assistive tech) */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -top-28 -right-24 w-[420px] h-[420px] rounded-full bg-[#0866E9]/[0.07] blur-3xl home-hero-float"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-32 -left-24 w-[360px] h-[360px] rounded-full bg-[#60A5FA]/[0.12] blur-3xl"
      />

      <div className="relative max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-7 sm:py-12 lg:py-16">
        <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,45fr)_minmax(0,55fr)] items-center gap-7 sm:gap-10 xl:gap-12">
          {/* Left Column: Core Value Proposition, Live Scanner, Trust & Primary CTAs */}
          <div className="text-center lg:text-left min-w-0 home-hero-enter">
            {/* Soft-Blue Pill Badge */}
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/95 border border-[#CBDDF4] text-xs font-semibold text-[#0B1733] shadow-xs">
              <ShieldCheck className="w-4 h-4 text-[#0866E9] shrink-0" aria-hidden="true" />
              <span>Simple, clear website security.</span>
            </div>

            {/* Main H1 Heading — Immediately Visible for Zero LCP Delay */}
            <h1
              id="hero-heading"
              className="mt-3.5 sm:mt-5 text-[30px] min-[390px]:text-[33px] sm:text-[42px] lg:text-[48px] xl:text-[54px] font-extrabold text-[#0B1733] tracking-[-0.025em] leading-[1.12] sm:leading-[1.1] max-w-[340px] sm:max-w-none mx-auto lg:mx-0"
            >
              Check Your Website Security in{" "}
              <span className="text-[#0866E9] whitespace-nowrap">60 Seconds.</span>
            </h1>

            {/* Supporting Paragraph */}
            <p className="mt-3 sm:mt-5 text-[15px] sm:text-[17px] lg:text-lg text-[#475569] leading-relaxed max-w-[335px] sm:max-w-xl mx-auto lg:mx-0">
              Scan your website for SSL, security headers, DNS and more. Get a clear security score and simple steps to fix issues.
            </p>

            {/* Real Working Website Security Scanner */}
            <div className="mt-5 sm:mt-7">
              <LandingScanner
                buttonLabel="Scan Free"
                placeholder="https://yourwebsite.com"
                helperText={false}
                variant="hero"
              />
            </div>

            {/* Trust Indicators (balanced 2-row grouping on mobile, horizontal on sm+) */}
            <div className="mt-4 sm:mt-5 flex flex-col sm:flex-row sm:flex-wrap items-center justify-center lg:justify-start gap-y-2.5 sm:gap-x-6 text-xs sm:text-sm text-[#0B1733]">
              <div className="inline-flex items-center gap-1.5 sm:gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
                <span className="font-medium">{HERO_TRUST_ITEMS[0]}</span>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5 sm:contents">
                {HERO_TRUST_ITEMS.slice(1).map((item) => (
                  <div key={item} className="inline-flex items-center gap-1.5 sm:gap-2">
                    <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
                    <span className="font-medium">{item}</span>
                  </div>
                ))}
              </div>
            </div>

            {/* Mobile: Outlined Secondary Account CTA + Subtle Tertiary Link; Desktop Preserved */}
            <div className="mt-5 sm:mt-6 flex flex-col sm:flex-row items-center justify-center lg:justify-start gap-2.5 sm:gap-3">
              <Link
                href="/register"
                className="w-full sm:w-auto min-h-[48px] sm:min-h-[44px] inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl font-bold text-sm bg-white sm:bg-[#0866E9] hover:bg-[#F3F7FF] sm:hover:bg-[#0652BD] sm:active:bg-[#0544A1] text-[#0866E9] sm:text-white border border-[#93BDF8] sm:border-transparent shadow-2xs sm:shadow-sm sm:shadow-[#0866E9]/20 transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
              >
                <span>Create Free Account</span>
                <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
              </Link>
              <Link
                href="/features"
                className="w-auto min-h-[44px] inline-flex items-center justify-center gap-1.5 px-3 py-2 sm:px-5 sm:py-2.5 sm:rounded-xl font-semibold text-sm text-[#0866E9] sm:text-[#0B1733] bg-transparent sm:bg-white hover:text-[#0652BD] sm:hover:bg-[#F3F7FF] sm:border sm:border-[#DCE7F5] sm:shadow-2xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2 rounded-lg"
              >
                <span>Explore Platform Features</span>
                <ArrowRight className="w-3.5 h-3.5 sm:hidden shrink-0" aria-hidden="true" />
              </Link>
            </div>
          </div>

          {/* Right Column: Cleanly Framed Real SiteSecura Dashboard Screenshot */}
          <div className="w-full min-w-0 relative">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -inset-3 rounded-[28px] bg-gradient-to-tr from-[#0866E9]/[0.10] via-[#38BDF8]/[0.08] to-transparent blur-2xl"
            />
            <div className="relative dashboard-preview-frame p-1.5 sm:p-2 ring-1 ring-[#0866E9]/[0.08] overflow-hidden">
              {hasDashboardAsset ? (
                <div className="relative w-full overflow-hidden rounded-[15px] bg-white">
                  <Image
                    src={DASHBOARD_PREVIEW_SRC}
                    alt="SiteSecura website security dashboard showing 92/100 security score, SSL/TLS, security headers, email authentication checks, and score trend chart"
                    width={1548}
                    height={939}
                    quality={100}
                    unoptimized
                    sizes="(max-width: 1024px) 100vw, 760px"
                    priority
                    className="w-full h-auto block object-contain rounded-[15px]"
                  />
                </div>
              ) : (
                <div
                  role="img"
                  aria-label="Reserved placeholder waiting for the real SiteSecura dashboard screenshot"
                  className="aspect-[1548/939] w-full rounded-[15px] border border-dashed border-[#DCE7F5] bg-[#F3F7FF]/80 flex flex-col items-center justify-center px-6 py-8 text-center"
                >
                  <div className="w-12 h-12 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex items-center justify-center mb-3">
                    <ImageIcon className="w-6 h-6 text-[#0866E9]" aria-hidden="true" />
                  </div>
                  <p className="text-sm sm:text-base font-bold text-[#0B1733]">
                    Real Dashboard Preview Slot Ready
                  </p>
                  <p className="mt-1.5 text-xs sm:text-sm text-[#475569] max-w-sm leading-relaxed">
                    Waiting for authentic SiteSecura dashboard capture. Upload the verified file to render it here without layout shift:
                  </p>
                  <code className="mt-3 px-3 py-1.5 rounded-lg bg-white border border-[#DCE7F5] text-[11px] sm:text-xs font-mono text-[#0866E9] break-all">
                    public/images/home/sitesecura-dashboard-preview.webp
                  </code>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
