import React from "react";
import Link from "next/link";
import { Check, X, ArrowRight, Sparkles } from "lucide-react";
import { FeaturePlanEntitlement } from "@/data/featuresData";

interface FeaturePlanAvailabilityProps {
  planAvailability: FeaturePlanEntitlement;
  featureName: string;
}

export function FeaturePlanAvailability({
  planAvailability,
  featureName,
}: FeaturePlanAvailabilityProps) {
  const plans = [
    {
      name: "Free",
      value: planAvailability.free,
      price: "$0",
      isRecommended: planAvailability.recommendedPlan === "free",
      description: "For testing individual public domains with essential checks.",
    },
    {
      name: "Basic",
      value: planAvailability.basic,
      price: "$9/mo",
      isRecommended: planAvailability.recommendedPlan === "basic",
      description: "Automated routine security checks for up to 2 websites.",
    },
    {
      name: "Pro",
      value: planAvailability.pro,
      price: "$49/mo",
      isRecommended: planAvailability.recommendedPlan === "pro",
      description: "Full security suite with daily monitoring for 10 websites.",
    },
    {
      name: "Agency",
      value: planAvailability.agency,
      price: "$99/mo",
      isRecommended: planAvailability.recommendedPlan === "agency",
      description: "White-label reports & client grouping for up to 100 websites.",
    },
  ];

  return (
    <section className="py-16 sm:py-20 bg-slate-900 border-b border-slate-800 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <div className="max-w-3xl mx-auto text-center space-y-3">
          <span className="text-xs font-mono uppercase tracking-wider text-sky-400 font-semibold">
            Subscription Entitlements
          </span>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
            Plan Availability for {featureName}
          </h2>
          <p className="text-sm text-slate-400">
            Transparent breakdown of feature availability and usage allowances across all SiteSecura subscription tiers.
          </p>
        </div>

        {/* 4 Plan Cards Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
          {plans.map((p, idx) => (
            <div
              key={idx}
              className={`rounded-2xl p-6 border flex flex-col justify-between transition-all relative ${
                p.isRecommended
                  ? "bg-gradient-to-b from-sky-950/60 to-slate-950 border-sky-500/50 shadow-xl shadow-sky-500/10 ring-1 ring-sky-500/30"
                  : "bg-slate-950/70 border-slate-800"
              }`}
            >
              {p.isRecommended && (
                <div className="absolute -top-3 left-1/2 -translate-x-1/2 px-3 py-0.5 rounded-full bg-gradient-to-r from-sky-500 to-cyan-500 text-white text-[10px] font-bold uppercase tracking-wider shadow">
                  Recommended Tier
                </div>
              )}

              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-lg font-bold text-white">{p.name}</h3>
                  <span className="text-sm font-semibold text-slate-400 font-mono">
                    {p.price}
                  </span>
                </div>
                <p className="text-xs text-slate-400">{p.description}</p>

                <div className="pt-3 border-t border-slate-800/80">
                  <span className="text-[10px] font-mono uppercase text-slate-500 block mb-1">
                    Entitlement
                  </span>
                  {typeof p.value === "boolean" ? (
                    p.value ? (
                      <div className="flex items-center gap-2 text-emerald-400 text-sm font-semibold">
                        <Check className="w-4 h-4 shrink-0" />
                        <span>Included</span>
                      </div>
                    ) : (
                      <div className="flex items-center gap-2 text-slate-500 text-sm font-medium">
                        <X className="w-4 h-4 shrink-0" />
                        <span>Not Included</span>
                      </div>
                    )
                  ) : (
                    <div className="flex items-center gap-2 text-sky-300 text-sm font-bold">
                      <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                      <span>{p.value}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="pt-6 mt-6 border-t border-slate-800/80">
                <Link
                  href="/pricing"
                  className={`w-full py-2.5 px-4 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 transition-all ${
                    p.isRecommended
                      ? "bg-sky-500 hover:bg-sky-400 text-white shadow"
                      : "bg-slate-800 hover:bg-slate-700 text-slate-200"
                  }`}
                >
                  <span>Select {p.name}</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>

        {/* Quota & Limit Note Banner */}
        <div className="max-w-4xl mx-auto bg-slate-950/80 border border-slate-800 rounded-xl p-4 text-center">
          <p className="text-xs text-slate-400">
            <span className="text-sky-400 font-semibold uppercase font-mono mr-2">Policy Note:</span>
            {planAvailability.notes}
          </p>
        </div>
      </div>
    </section>
  );
}
