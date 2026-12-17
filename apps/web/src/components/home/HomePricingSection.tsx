"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { Check, ArrowRight, ShieldCheck, Sparkles } from "lucide-react";
import { getPricingPlans, PlanPricingItem } from "@/lib/constants";
import { buildAuthFlowUrl, readPreferredCurrency, savePreferredCurrency } from "@/lib/currency";

export function HomePricingSection() {
  const [currency, setCurrency] = useState<"inr" | "usd">("usd");
  const [billingInterval, setBillingInterval] = useState<"month" | "year">("month");

  // Client-side country awareness based on sessionStorage preference or browser timezone/locale
  useEffect(() => {
    const saved = readPreferredCurrency();
    if (saved) {
      setCurrency(saved);
      return;
    }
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

  const handleCurrencyChange = (nextCurrency: "inr" | "usd") => {
    setCurrency(nextCurrency);
    savePreferredCurrency(nextCurrency);
  };

  const plans = getPricingPlans(currency);
  const currencySymbol = currency === "inr" ? "₹" : "$";

  return (
    <section
      id="pricing"
      aria-labelledby="pricing-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        {/* Section Header */}
        <div className="max-w-3xl mx-auto text-center space-y-4 mb-10 sm:mb-12">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-bold border border-[#DCE7F5]">
            <span>PRICING &amp; PLANS</span>
          </div>
          <h2
            id="pricing-heading"
            className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
          >
            Simple, Transparent Pricing
          </h2>
          <p className="text-[#475569] text-base sm:text-lg leading-relaxed">
            Start free with no credit card required. Upgrade as your domain portfolio and monitoring requirements grow.
          </p>

          {/* Controls: Currency Selector & Billing Interval Toggle */}
          <div className="pt-4 flex flex-col sm:flex-row items-center justify-center gap-4">
            {/* Currency Selector: INR ₹ | USD $ */}
            <div className="inline-flex items-center p-1 rounded-xl bg-[#F5F8FF] border border-[#DCE7F5] shadow-2xs">
              <button
                type="button"
                onClick={() => handleCurrencyChange("inr")}
                aria-pressed={currency === "inr"}
                className={`min-h-[38px] px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                  currency === "inr"
                    ? "bg-[#0B1733] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#0B1733]"
                }`}
              >
                INR (₹)
              </button>
              <button
                type="button"
                onClick={() => handleCurrencyChange("usd")}
                aria-pressed={currency === "usd"}
                className={`min-h-[38px] px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                  currency === "usd"
                    ? "bg-[#0B1733] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#0B1733]"
                }`}
              >
                USD ($)
              </button>
            </div>

            {/* Billing Interval Toggle: Monthly | Yearly */}
            <div className="inline-flex items-center p-1 rounded-xl bg-[#F5F8FF] border border-[#DCE7F5] shadow-2xs">
              <button
                type="button"
                onClick={() => setBillingInterval("month")}
                aria-pressed={billingInterval === "month"}
                className={`min-h-[38px] px-4 py-1.5 rounded-lg text-xs font-bold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                  billingInterval === "month"
                    ? "bg-[#0866E9] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#0B1733]"
                }`}
              >
                Monthly
              </button>
              <button
                type="button"
                onClick={() => setBillingInterval("year")}
                aria-pressed={billingInterval === "year"}
                className={`min-h-[38px] inline-flex items-center gap-1.5 px-4 py-1.5 rounded-lg text-xs font-bold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                  billingInterval === "year"
                    ? "bg-[#0866E9] text-white shadow-xs"
                    : "text-[#475569] hover:text-[#0B1733]"
                }`}
              >
                <span>Yearly</span>
                <span className="px-1.5 py-0.5 rounded text-[10px] font-extrabold uppercase bg-emerald-50 text-[#15803D] border border-emerald-200">
                  Save 16.7%
                </span>
              </button>
            </div>
          </div>
        </div>

        {/* 4 Pricing Cards Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 sm:gap-6">
          {plans.map((plan) => {
            const isPro = plan.id === "pro";
            const isFree = plan.id === "free";

            // Determine formatted price based on interval
            let displayPrice = plan.price;
            let displayInterval = plan.interval;
            let subBillingNote = plan.supportingText;

            if (!isFree) {
              const amountLocale = currency === "inr" ? "en-IN" : "en-US";
              if (billingInterval === "year") {
                const equivMonthly =
                  currency === "inr"
                    ? `₹${Math.round(plan.yearlyEquivalentMonthly).toLocaleString("en-IN")}`
                    : `$${plan.yearlyEquivalentMonthly.toFixed(2)}`;
                const annualTotal =
                  currency === "inr"
                    ? `₹${plan.yearlyAnnualTotal.toLocaleString("en-IN")}`
                    : `$${plan.yearlyAnnualTotal.toLocaleString("en-US")}`;

                displayPrice = equivMonthly;
                displayInterval = "/month";
                subBillingNote = `Billed annually at ${annualTotal}/year`;
              } else {
                displayPrice =
                  currency === "inr"
                    ? `₹${plan.monthlyPrice.toLocaleString(amountLocale)}`
                    : `$${plan.monthlyPrice.toLocaleString(amountLocale)}`;
                displayInterval = "/month";
                subBillingNote = "Billed monthly. Cancel anytime.";
              }
            }

            const checkoutUrl = buildAuthFlowUrl(
              "/register",
              isFree
                ? { currency }
                : { plan: plan.id, interval: billingInterval, currency }
            );

            return (
              <div
                key={plan.id}
                className={`reveal-card relative flex flex-col justify-between p-6 sm:p-7 rounded-3xl border transition-all duration-200 ${
                  isPro
                    ? "bg-white border-[#0866E9] shadow-[0_18px_46px_-18px_rgba(8,102,233,0.22)] ring-2 ring-[#0866E9]/15 hover:-translate-y-1"
                    : "bg-[#F8FBFF] border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:border-[#93BDF8] hover:shadow-[0_14px_32px_-16px_rgba(8,102,233,0.16)] hover:-translate-y-1"
                }`}
              >
                {/* Popular / Recommended Badge */}
                {plan.badge && (
                  <div className="absolute -top-3 left-1/2 -translate-x-1/2 px-3 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-[#0866E9] text-white shadow-xs whitespace-nowrap">
                    {plan.badge}
                  </div>
                )}

                <div className="space-y-4">
                  <div>
                    <h3 className="text-xl font-bold text-[#0B1733] tracking-tight">{plan.name}</h3>
                    <p className="text-xs text-[#475569] mt-1 min-h-[32px] leading-relaxed">
                      {plan.description}
                    </p>
                  </div>

                  <div className="pt-2.5 pb-2.5 border-y border-[#DCE7F5] space-y-1">
                    <div className="flex items-baseline gap-1">
                      <span className="text-4xl font-black text-[#0B1733] tracking-tight">
                        {displayPrice}
                      </span>
                      <span className="text-xs text-[#475569] font-medium">
                        {displayInterval}
                      </span>
                    </div>
                    <span className="text-[11px] text-[#475569] block font-medium">
                      {subBillingNote}
                    </span>
                  </div>

                  <div className="space-y-2 pt-1">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-[#475569] block">
                      Plan Inclusions:
                    </span>
                    <ul className="space-y-2 text-xs text-[#475569]">
                      {plan.features.map((feat, fIdx) => (
                        <li key={fIdx} className="flex items-start gap-2">
                          <Check className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                          <span className="leading-snug">{feat}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {/* Bottom CTA Button */}
                <div className="pt-6 mt-6 border-t border-[#DCE7F5]">
                  <Link
                    href={checkoutUrl}
                    className={`min-h-[44px] w-full inline-flex items-center justify-center gap-1.5 py-3 px-4 rounded-xl text-xs sm:text-sm font-bold transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2 ${
                      isPro
                        ? "bg-[#0866E9] hover:bg-[#0652BD] active:bg-[#0544A1] text-white shadow-sm shadow-[#0866E9]/20 hover:-translate-y-0.5"
                        : "bg-white hover:bg-[#EAF2FF] text-[#0B1733] border border-[#DCE7F5] shadow-2xs hover:-translate-y-0.5"
                    }`}
                  >
                    <span>{plan.cta}</span>
                    <ArrowRight className="w-4 h-4" aria-hidden="true" />
                  </Link>
                </div>
              </div>
            );
          })}
        </div>

        {/* Payment Policy & Transparency Disclosure */}
        <div className="mt-12 text-center text-xs text-[#475569] space-y-2 max-w-3xl mx-auto">
          <p>
            All paid plans include continuous automated monitoring and downloadable PDF reports, with priority scan queues on Pro and Agency.
          </p>
          <p className="text-[11px] text-[#475569] leading-relaxed">
            Transactions are securely processed in INR (₹) via Razorpay (UPI, Netbanking, RuPay, Domestic Cards) and in USD ($) via Dodo Payments for international billing. Cancel anytime directly from billing settings.
          </p>
          <div className="pt-1 flex flex-wrap items-center justify-center gap-x-6 gap-y-1.5 text-[#0B1733] font-medium">
            <span className="flex items-center gap-1.5"><Check className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" /> No credit card required to start free</span>
            <span className="flex items-center gap-1.5"><Check className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" /> 256-Bit SSL Encrypted Checkout</span>
            <span className="flex items-center gap-1.5"><Check className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" /> Instant Account Activation</span>
          </div>
        </div>
      </div>
    </section>
  );
}
