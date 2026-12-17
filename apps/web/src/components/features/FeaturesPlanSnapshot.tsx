import React from "react";
import Link from "next/link";
import { ArrowRight, Check, Sparkles } from "lucide-react";
import { PRICING_PLANS } from "@/lib/constants";

const PLAN_SUMMARY_META: Record<
  "free" | "basic" | "pro" | "agency",
  { monitoring: string; history: string; teamSeats: string; highlights: string[] }
> = {
  free: {
    monitoring: "On-demand only",
    history: "7 days",
    teamSeats: "1 owner",
    highlights: ["Top 3 findings unlocked", "Watermarked preview PDF", "Core DNS, SSL & header checks"],
  },
  basic: {
    monitoring: "Weekly automated",
    history: "30 days",
    teamSeats: "1 owner",
    highlights: ["Full findings & fixes", "Full PDF report exports", "SiteSecura Verified Badge"],
  },
  pro: {
    monitoring: "Daily automated",
    history: "90 days",
    teamSeats: "Owner + 3 seats",
    highlights: ["AI Security Advisor", "Deep Crawl (50 pages)", "Bulk CSV import & export"],
  },
  agency: {
    monitoring: "Daily automated",
    history: "365 days",
    teamSeats: "Owner + 15 seats",
    highlights: ["Custom White-Label PDFs", "Deep Crawl (100 pages)", "500 AI Security Advisor req/mo"],
  },
};

export function FeaturesPlanSnapshot() {
  return (
    <section
      id="plan-availability"
      aria-labelledby="plan-availability-heading"
      className="py-16 sm:py-20 lg:py-24 bg-[#F3F7FF] border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <div className="max-w-3xl mx-auto text-center space-y-3.5">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5] shadow-2xs">
            <span>PLAN AVAILABILITY</span>
          </div>
          <h2
            id="plan-availability-heading"
            className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Scale From Your First Domain to Agency Portfolios
          </h2>
          <p className="text-base sm:text-lg text-[#475569] leading-relaxed">
            Every plan uses the same deterministic scanning engine. Quotas, monitoring cadence, AI advisor access, team seats, and white-label reporting scale with your plan.
          </p>
        </div>

        {/* Compact Entitlement Overview Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 items-stretch">
          {PRICING_PLANS.map((plan) => {
            const meta = PLAN_SUMMARY_META[plan.id];
            const isPro = plan.id === "pro";

            return (
              <div
                key={plan.id}
                className={`relative p-6 rounded-2xl bg-white flex flex-col justify-between space-y-5 transition-all ${
                  isPro
                    ? "border-2 border-[#0866E9] shadow-[0_18px_40px_-16px_rgba(8,102,233,0.22)]"
                    : "border border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)]"
                }`}
              >
                {isPro && (
                  <div className="absolute -top-3 left-5">
                    <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-[#0866E9] text-white shadow-xs">
                      <Sparkles className="w-3 h-3" aria-hidden="true" />
                      Recommended
                    </span>
                  </div>
                )}

                <div className="space-y-4">
                  <div>
                    <h3 className="text-lg font-bold text-[#0B1733]">{plan.name}</h3>
                    <p className="text-xs text-[#64748B] mt-0.5">{plan.audience}</p>
                  </div>

                  {/* Verified Quotas Summary */}
                  <div className="space-y-2 pt-2 border-t border-[#DCE7F5] text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[#64748B]">Websites</span>
                      <span className="font-bold text-[#0B1733]">
                        {plan.websiteLimit === 1 ? "1 Website" : `Up to ${plan.websiteLimit}`}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[#64748B]">Monthly Scans</span>
                      <span className="font-bold text-[#0B1733]">
                        {plan.scansLimit.toLocaleString()}
                      </span>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[#64748B]">Monitoring</span>
                      <span className="font-bold text-[#0B1733]">{meta.monitoring}</span>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[#64748B]">History</span>
                      <span className="font-bold text-[#0B1733]">{meta.history}</span>
                    </div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[#64748B]">Team Access</span>
                      <span className="font-bold text-[#0B1733]">{meta.teamSeats}</span>
                    </div>
                  </div>

                  <ul className="space-y-1.5 pt-2 border-t border-[#DCE7F5]">
                    {meta.highlights.map((feat) => (
                      <li key={feat} className="flex items-start gap-2 text-xs text-[#475569]">
                        <Check className="w-3.5 h-3.5 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                        <span>{feat}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="pt-2">
                  <Link
                    href={plan.id === "free" ? "/tools/website-security-checker" : "/pricing"}
                    className={`min-h-[44px] w-full inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2 ${
                      isPro
                        ? "bg-[#0866E9] hover:bg-[#0652BD] text-white"
                        : "bg-[#F3F7FF] hover:bg-[#EAF2FF] text-[#0B1733] border border-[#DCE7F5]"
                    }`}
                  >
                    <span>{plan.id === "free" ? "Start Free Scan" : `View ${plan.name} Details`}</span>
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>

        {/* Prominent Pricing Link */}
        <div className="text-center pt-2">
          <Link
            href="/pricing"
            className="min-h-[46px] inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-white hover:bg-[#EAF2FF] border border-[#DCE7F5] hover:border-[#93BDF8] text-sm font-bold text-[#0866E9] shadow-2xs transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
          >
            <span>Compare All Plans &amp; Pricing</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>
      </div>
    </section>
  );
}
