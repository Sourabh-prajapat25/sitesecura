import React from "react";
import { Building2, UsersRound, ArrowRight, ArrowDown, CheckCircle2 } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";

const WORKFLOW_BENEFITS = [
  "Add security to your existing services",
  "Earn commission on subscriptions",
  "Build long-term client relationships",
] as const;

/**
 * Light-theme partnership workflow illustration built purely with HTML, CSS, Lucide icons,
 * and the existing SiteSecura BrandLogo component:
 * Your Agency -> SiteSecura -> Your Clients + three green-check benefit indicators below.
 */
export function PartnerHeroVisual() {
  return (
    <div
      className="w-full max-w-[730px] lg:ml-auto bg-white border border-[#E2EAF5] rounded-[20px] p-5 sm:p-8 shadow-[0_14px_40px_-14px_rgba(16,27,54,0.08)] partner-hero-enter-delay"
      role="region"
      aria-label="Illustration showing how Your Agency connects clients to SiteSecura security checks and monitoring"
    >
      {/* Top 3-card workflow row */}
      <div className="flex flex-col md:grid md:grid-cols-[1fr_auto_1.15fr_auto_1fr] items-center gap-3.5 md:gap-3">
        {/* Card 1: Your Agency */}
        <div className="w-full h-full bg-white border border-[#E2EAF5] rounded-2xl p-4 sm:p-5 shadow-[0_2px_10px_rgba(16,27,54,0.03)] text-center flex flex-col items-center justify-center transition-all duration-200 hover:-translate-y-0.5 hover:border-[#BFD7FA] partner-flow-step-1">
          <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] border border-[#D9EBFF] text-[#1264E8] flex items-center justify-center">
            <Building2 className="w-5 h-5" aria-hidden="true" />
          </div>
          <p className="mt-3.5 text-sm font-bold text-[#101B36]">Your Agency</p>
          <p className="mt-1 text-xs text-[#526078] leading-snug">
            Brings &amp; manages clients
          </p>
        </div>

        {/* Arrow 1 */}
        <div
          className="flex items-center justify-center text-[#1264E8] shrink-0 partner-flow-arrow-1"
          aria-hidden="true"
        >
          <span className="hidden md:inline-flex items-center justify-center w-8 h-8 rounded-full bg-[#EAF2FF] border border-[#D9EBFF]">
            <ArrowRight className="w-4 h-4" />
          </span>
          <span className="md:hidden inline-flex items-center justify-center w-7 h-7 rounded-full bg-[#EAF2FF] border border-[#D9EBFF]">
            <ArrowDown className="w-4 h-4" />
          </span>
        </div>

        {/* Card 2: SiteSecura (Central Highlighted Card) */}
        <div className="w-full h-full bg-[#EAF2FF]/75 border-2 border-[#93C0FF] rounded-2xl p-5 shadow-[0_6px_20px_rgba(18,100,232,0.08)] text-center flex flex-col items-center justify-center transition-all duration-200 hover:-translate-y-0.5 hover:border-[#1264E8] partner-flow-step-2">
          <div className="flex justify-center">
            <BrandLogo variant="public" size="sm" />
          </div>
          <p className="mt-2.5 text-xs font-semibold text-[#101B36] leading-snug">
            Security checks &amp; continuous monitoring
          </p>
        </div>

        {/* Arrow 2 */}
        <div
          className="flex items-center justify-center text-[#1264E8] shrink-0 partner-flow-arrow-2"
          aria-hidden="true"
        >
          <span className="hidden md:inline-flex items-center justify-center w-8 h-8 rounded-full bg-[#EAF2FF] border border-[#D9EBFF]">
            <ArrowRight className="w-4 h-4" />
          </span>
          <span className="md:hidden inline-flex items-center justify-center w-7 h-7 rounded-full bg-[#EAF2FF] border border-[#D9EBFF]">
            <ArrowDown className="w-4 h-4" />
          </span>
        </div>

        {/* Card 3: Your Clients */}
        <div className="w-full h-full bg-white border border-[#E2EAF5] rounded-2xl p-4 sm:p-5 shadow-[0_2px_10px_rgba(16,27,54,0.03)] text-center flex flex-col items-center justify-center transition-all duration-200 hover:-translate-y-0.5 hover:border-[#BFD7FA] partner-flow-step-3">
          <div className="w-11 h-11 rounded-xl bg-[#EAF2FF] border border-[#D9EBFF] text-[#1264E8] flex items-center justify-center">
            <UsersRound className="w-5 h-5" aria-hidden="true" />
          </div>
          <p className="mt-3.5 text-sm font-bold text-[#101B36]">Your Clients</p>
          <p className="mt-1 text-xs text-[#526078] leading-snug">
            Protected &amp; monitored
          </p>
        </div>
      </div>

      {/* Thin horizontal divider */}
      <div className="my-6 border-t border-[#E2EAF5]" aria-hidden="true" />

      {/* Three horizontal benefit indicators */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 sm:gap-0 sm:divide-x sm:divide-[#E2EAF5]">
        {WORKFLOW_BENEFITS.map((benefit, index) => (
          <div
            key={benefit}
            className={`flex items-start gap-2.5 ${
              index === 0 ? "sm:pr-4" : index === 1 ? "sm:px-4" : "sm:pl-4"
            }`}
          >
            <CheckCircle2
              className="w-4 h-4 text-[#159957] shrink-0 mt-0.5"
              aria-hidden="true"
            />
            <span className="text-xs sm:text-[13px] font-medium text-[#101B36] leading-snug">
              {benefit}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
