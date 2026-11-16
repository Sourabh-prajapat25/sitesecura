"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { Check, ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { getPricingPlans, PlanPricingItem } from "@/lib/constants";

export function HomePricingSection() {
  const [currency, setCurrency] = useState<"inr" | "usd">("usd");
  const [billingInterval, setBillingInterval] = useState<"month" | "year">("month");

  // Client-side country awareness based on browser timezone and locale
  useEffect(() => {
    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
      const languages = navigator.languages || [navigator.language];
      const isIndiaTz = tz === "Asia/Kolkata" || tz === "Asia/Calcutta";
      const isIndiaLocale = languages.some((l) => l.toLowerCase().endsWith("-in") || l.toLowerCase() === "hi");

      if (isIndiaTz || isIndiaLocale) {
        setCurrency("inr");
      }
    } catch {
      // Safe fallback to USD
    }
  }, []);

  const plans = getPricingPlans(currency);
  const currencySymbol = currency === "inr" ? "₹" : "$";

  return (
    <section
      id="pricing"
      aria-labelledby="pricing-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#F5F8FC] border-b border-slate-200/80 scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Section Header */}
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-12">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-100/80 text-blue-800 text-xs font-bold border border-blue-200">
            <span>PRICING & PLANS</span>
          </div>
          <h2
            id="pricing-heading"
            className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-[#071426] tracking-tight leading-tight"
          >
            Simple, Transparent Pricing
          </h2>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            Start free with no credit card required. Upgrade as your domain portfolio and monitoring requirements grow.
          </p>

          {/* Controls: Currency Selector & Billing Interval Toggle */}
          <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-4">
            {/* Currency Selector: INR ₹ | USD $ */}
            <div className="inline-flex items-center p-1 rounded-xl bg-white border border-slate-200 shadow-2xs">
              <button
                type="button"
                onClick={() => setCurrency("inr")}
                aria-pressed={currency === "inr"}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  currency === "inr"
                    ? "bg-[#071426] text-white shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                INR (₹)
              </button>
              <button
                type="button"
                onClick={() => setCurrency("usd")}
                aria-pressed={currency === "usd"}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  currency === "usd"
                    ? "bg-[#071426] text-white shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                USD ($)
              </button>
            </div>

            {/* Billing Interval Toggle: Monthly | Yearly */}
            <div className="inline-flex items-center p-1 rounded-xl bg-white border border-slate-200 shadow-2xs">
              <button
                type="button"
                onClick={() => setBillingInterval("month")}
                aria-pressed={billingInterval === "month"}
                className={`px-4 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  billingInterval === "month"
                    ? "bg-[#1677FF] text-white shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Monthly
              </button>
              <button
                type="button"
                onClick={() => setBillingInterval("year")}
                aria-pressed={billingInterval === "year"}
                className={`inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-bold transition-all ${
                  billingInterval === "year"
                    ? "bg-[#1677FF] text-white shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <span>Yearly</span>
                <span className="px-1.5 py-0.2 rounded text-[10px] font-extrabold uppercase bg-emerald-100 text-emerald-800">
                  Save 17%
                </span>
              </button>
            </div>
          </div>
        </div>

        {/* 4 Pricing Cards Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {plans.map((plan) => {
            const isPro = plan.id === "pro";
            const isFree = plan.id === "free";

            // Determine formatted price based on interval
            let displayPrice = plan.price;
            let displayInterval = plan.interval;
            let subBillingNote = plan.supportingText;

            if (!isFree) {
              if (billingInterval === "year") {
                const equivMonthly =
                  currency === "inr"
                    ? `₹${Math.round(plan.yearlyEquivalentMonthly).toLocaleString()}`
                    : `$${plan.yearlyEquivalentMonthly.toFixed(2)}`;
                const annualTotal =
                  currency === "inr"
                    ? `₹${plan.yearlyAnnualTotal.toLocaleString()}`
                    : `$${plan.yearlyAnnualTotal}`;

                displayPrice = equivMonthly;
                displayInterval = "/month";
                subBillingNote = `Billed annually at ${annualTotal}/year`;
              } else {
                displayPrice =
                  currency === "inr"
                    ? `₹${plan.monthlyPrice.toLocaleString()}`
                    : `$${plan.monthlyPrice}`;
                displayInterval = "/month";
                subBillingNote = "Billed monthly. Cancel anytime.";
              }
            }

            const checkoutUrl = isFree
              ? "/register"
              : `/register?plan=${plan.id}&interval=${billingInterval}&currency=${currency}`;

            return (
              <div
                key={plan.id}
                className={`reveal-card relative flex flex-col justify-between p-7 rounded-3xl bg-white border transition-all duration-200 ${
                  isPro
                    ? "border-[#1677FF] shadow-xl ring-2 ring-blue-500/20 hover:-translate-y-1"
                    : "border-slate-200/90 shadow-xs hover:border-blue-300 hover:shadow-lg hover:-translate-y-1"
                }`}
              >
                {/* Popular / Recommended Badge */}
                {plan.badge && (
                  <div className="absolute -top-3 left-1/2 -translate-x-1/2 px-3 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-[#1677FF] text-white shadow-xs whitespace-nowrap">
                    {plan.badge}
                  </div>
                )}

                <div className="space-y-4">
                  <div>
                    <h3 className="text-xl font-bold text-[#071426] tracking-tight">{plan.name}</h3>
                    <p className="text-xs text-slate-500 mt-1 min-h-[32px] leading-relaxed">
                      {plan.description}
                    </p>
                  </div>

                  <div className="pt-2 pb-2 border-y border-slate-100 space-y-1">
                    <div className="flex items-baseline gap-1">
                      <span className="text-4xl font-black text-[#071426] tracking-tight">
                        {displayPrice}
                      </span>
                      <span className="text-xs text-slate-500 font-medium">
                        {displayInterval}
                      </span>
                    </div>
                    <span className="text-[11px] text-slate-400 block font-medium">
                      {subBillingNote}
                    </span>
                  </div>

                  <div className="space-y-2 pt-1">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                      Plan Inclusions:
                    </span>
                    <ul className="space-y-2 text-xs text-slate-600">
                      {plan.features.map((feat, fIdx) => (
                        <li key={fIdx} className="flex items-start gap-2">
                          <Check className="w-4 h-4 text-emerald-500 shrink-0 mt-0.5" />
                          <span className="leading-snug">{feat}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {/* Bottom CTA Button */}
                <div className="pt-6 mt-6 border-t border-slate-100">
                  <Link
                    href={checkoutUrl}
                    className={`w-full inline-flex items-center justify-center gap-1.5 py-3.5 px-4 rounded-xl text-xs sm:text-sm font-bold transition-all ${
                      isPro
                        ? "bg-[#1677FF] hover:bg-blue-600 active:bg-blue-700 text-white shadow-md shadow-blue-500/20 hover:-translate-y-0.5"
                        : "bg-slate-100 hover:bg-slate-200 text-slate-900 hover:-translate-y-0.5"
                    }`}
                  >
                    <span>{plan.cta}</span>
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>

        {/* Payment Policy & Transparency Disclosure */}
        <div className="mt-12 text-center text-xs text-slate-500 space-y-2 max-w-3xl mx-auto">
          <p>
            All paid plans include priority scan queues, continuous automated monitoring, and downloadable PDF reports.
          </p>
          <p className="text-[11px] text-slate-400 leading-relaxed">
            Transactions are securely processed via Razorpay in INR (₹) for Indian payment methods (UPI, Netbanking, Rupay, Domestic Cards) and USD ($) for international cards. Cancel anytime with zero penalty.
          </p>
          <div className="pt-1 flex flex-wrap items-center justify-center gap-x-6 gap-y-1 text-slate-400">
            <span className="flex items-center gap-1">✓ No credit card required to start free</span>
            <span className="flex items-center gap-1">✓ 256-Bit SSL Encrypted Checkout</span>
            <span className="flex items-center gap-1">✓ Instant Account Activation</span>
          </div>
        </div>
      </div>
    </section>
  );
}
