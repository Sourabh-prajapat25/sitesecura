"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Check,
  CheckCircle2,
  Shield,
  ShieldCheck,
  ArrowRight,
  Sparkles,
  ExternalLink,
  ChevronDown,
  Info,
  RefreshCw,
  HelpCircle,
  Zap,
  Layers,
  CreditCard,
  Building2,
  Lock,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { api } from "@/lib/api";
import { trackContentEvent, trackFunnelEventOnce } from "@/lib/analytics";
import { CheckoutSessionResponse } from "@/types";
import {
  getPricingPlans,
  getPricingComparisonCategories,
  PLAN_DIFFERENCES,
  SECURITY_TRANSPARENCY_ITEMS,
  PRICING_PAGE_FAQS,
  PlanPricingItem,
} from "@/lib/constants";
import { FEATURE_SLUG_BY_NAME } from "@/data/featuresData";
import { RazorpayCheckoutModal } from "@/components/pricing/RazorpayCheckoutModal";
import { initiatePaidCheckout } from "@/lib/checkout";
import {
  buildAuthFlowUrl,
  normalizeCurrencyParam,
  readPreferredCurrency,
  savePreferredCurrency,
  SupportedCurrency,
} from "@/lib/currency";

export function PricingContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, isAuthenticated, loading: authLoading, plan: userPlan, onboardingStatus, refreshProfile } = useAuth();
  const urlCurrency = normalizeCurrencyParam(searchParams.get("currency"));
  const urlInterval = searchParams.get("interval")?.toLowerCase();
  const [currency, setCurrency] = useState<SupportedCurrency>(urlCurrency || "inr");
  const [billingInterval, setBillingInterval] = useState<"month" | "year">(
    urlInterval === "year" || urlInterval === "yearly" ? "year" : "month"
  );

  // Sync currency from URL query param, fallback session preference, or authoritative paid subscription
  useEffect(() => {
    const paramCurr = normalizeCurrencyParam(searchParams.get("currency"));
    if (paramCurr) {
      setCurrency(paramCurr);
      savePreferredCurrency(paramCurr);
    } else {
      const storedCurr = readPreferredCurrency();
      if (storedCurr) {
        setCurrency(storedCurr);
      }
    }
  }, [searchParams]);

  useEffect(() => {
    const paramInt = searchParams.get("interval")?.toLowerCase();
    if (paramInt === "year" || paramInt === "yearly") {
      setBillingInterval("year");
    } else if (paramInt === "month" || paramInt === "monthly") {
      setBillingInterval("month");
    }
  }, [searchParams]);

  useEffect(() => {
    if (!isAuthenticated || authLoading) return;
    let mounted = true;
    api
      .getBilling()
      .then((billing) => {
        if (!mounted) return;
        const hasPaidSub =
          billing?.plan &&
          billing.plan !== "free" &&
          billing?.status &&
          billing.status !== "canceled" &&
          billing.status !== "expired";
        const serverCurr = normalizeCurrencyParam(billing?.currency);
        if (hasPaidSub && serverCurr) {
          // Existing paid subscription currency takes precedence over temporary preference
          setCurrency(serverCurr);
        }
      })
      .catch(() => {
        // Preserve selected currency if billing endpoint is temporarily unavailable
      });
    return () => {
      mounted = false;
    };
  }, [isAuthenticated, authLoading]);

  const handleSelectCurrency = (nextCurrency: SupportedCurrency) => {
    setCurrency(nextCurrency);
    savePreferredCurrency(nextCurrency);
    const params = new URLSearchParams(searchParams.toString());
    params.set("currency", nextCurrency);
    router.replace(`/pricing?${params.toString()}`, { scroll: false });
  };

  const handleSelectInterval = (nextInterval: "month" | "year") => {
    setBillingInterval(nextInterval);
    const params = new URLSearchParams(searchParams.toString());
    params.set("interval", nextInterval);
    router.replace(`/pricing?${params.toString()}`, { scroll: false });
  };
  const [openFaqIndices, setOpenFaqIndices] = useState<number[]>([0, 1]); // First 2 open by default
  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const checkoutInFlightRef = useRef<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [activeTooltip, setActiveTooltip] = useState<string | null>(null);
  const [razorpayData, setRazorpayData] = useState<CheckoutSessionResponse | null>(null);
  const [isRazorpayModalOpen, setIsRazorpayModalOpen] = useState(false);

  const pricingPlans = getPricingPlans(currency);
  const comparisonCategories = getPricingComparisonCategories(currency);
  const currencySymbol = currency === "inr" ? "₹" : "$";
  const amountLocale = currency === "inr" ? "en-IN" : "en-US";

  const planMeta = {
    free: {
      icon: Shield,
      iconStyle: "bg-slate-100 text-[#475569] border-[#DCE7F5]",
      topAccent: "border-t-slate-400/70",
      pillStyle: "bg-slate-100 text-[#0B1733] border-[#DCE7F5]",
      monitoringLabel: "Manual",
      retentionLabel: "7 days",
      featureHeading: "Core starter checks",
      ctaFootnote: "Top 3 security findings unlocked per scan",
    },
    basic: {
      icon: ShieldCheck,
      iconStyle: "bg-[#EAF2FF] text-[#0866E9] border-[#BFD7FA]",
      topAccent: "border-t-[#0866E9]/60",
      pillStyle: "bg-[#EAF2FF] text-[#0866E9] border-[#BFD7FA]",
      monitoringLabel: "Weekly",
      retentionLabel: "30 days",
      featureHeading: "Included in Basic",
      ctaFootnote: "",
    },
    pro: {
      icon: Sparkles,
      iconStyle: "bg-[#0866E9] text-white border-[#0866E9] shadow-xs shadow-[#0866E9]/25",
      topAccent: "border-t-[#0866E9]",
      pillStyle: "bg-[#0866E9] text-white border-[#0866E9]",
      monitoringLabel: "Daily",
      retentionLabel: "90 days",
      featureHeading: "Included in Pro",
      ctaFootnote: "",
    },
    agency: {
      icon: Building2,
      iconStyle: "bg-[#0B1733] text-white border-[#0B1733]",
      topAccent: "border-t-[#0B1733]",
      pillStyle: "bg-[#0B1733] text-white border-[#0B1733]",
      monitoringLabel: "Daily",
      retentionLabel: "365 days",
      featureHeading: "Included in Agency",
      ctaFootnote: "",
    },
  } as const;

  const formatHeaderPlanPrice = (plan: PlanPricingItem) => {
    if (plan.id === "free") return `${currencySymbol}0 forever`;
    if (billingInterval === "year") {
      return `${currencySymbol}${plan.yearlyAnnualTotal.toLocaleString(amountLocale)}/yr`;
    }
    return `${currencySymbol}${plan.monthlyPrice.toLocaleString(amountLocale)}/mo`;
  };

  useEffect(() => {
    if (!activeTooltip) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setActiveTooltip(null);
    };
    const handlePointerDown = (e: PointerEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && !target.closest("[data-feature-tooltip]")) {
        setActiveTooltip(null);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("pointerdown", handlePointerDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("pointerdown", handlePointerDown);
    };
  }, [activeTooltip]);

  // Toggle FAQ accordion
  const toggleFaq = (index: number) => {
    setOpenFaqIndices((prev) =>
      prev.includes(index) ? prev.filter((i) => i !== index) : [...prev, index]
    );
  };

  // Smooth scroll helper
  const scrollToSection = (id: string) => {
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: "smooth" });
    }
  };

  // Checkout handling for authenticated users
  useEffect(() => {
    trackFunnelEventOnce("pricing_page", {
      event_name: "view_pricing",
      content_type: "pricing",
      content_id: "pricing_page",
    });
  }, []);

  const handleCheckout = async (planId: string) => {
    if (checkoutInFlightRef.current || actionLoading !== null) return;

    trackContentEvent({
      event_name: "select_plan",
      content_type: "plan",
      content_id: `${planId}_${billingInterval}_${currency}`,
      source: "pricing_page",
    });

    if (!isAuthenticated) {
      savePreferredCurrency(currency);
      router.push(
        buildAuthFlowUrl("/register", {
          plan: planId,
          interval: billingInterval,
          currency,
        })
      );
      return;
    }

    if (planId === "free") {
      if (onboardingStatus === "pending_plan_selection") {
        checkoutInFlightRef.current = true;
        setActionLoading("free");
        try {
          await api.activateFreePlan();
          await refreshProfile();
        } catch {
          // Non-critical, continue to dashboard
        } finally {
          checkoutInFlightRef.current = false;
        }
      }
      router.push("/dashboard");
      return;
    }

    checkoutInFlightRef.current = true;
    setActionLoading(planId);
    setErrorMessage(null);

    try {
      const result = await initiatePaidCheckout({
        planId,
        interval: billingInterval,
        currency,
        createSession: (p, i, c) => api.createCheckoutSession(p, i, c),
      });
      if (result.kind === "razorpay" && result.response) {
        trackContentEvent({
          event_name: "begin_checkout",
          content_type: "billing",
          content_id: `${planId}_${billingInterval}_${currency}`,
          source: "pricing_page",
        });
        setRazorpayData(result.response);
        setIsRazorpayModalOpen(true);
      } else if (result.kind === "redirect") {
        trackContentEvent({
          event_name: "begin_checkout",
          content_type: "billing",
          content_id: `${planId}_${billingInterval}_${currency}`,
          source: "pricing_page",
        });
      }
    } catch (err: any) {
      console.error("Checkout initiation error:", err);
      setErrorMessage(
        err.message || "Failed to start checkout. Please try again or contact support."
      );
      setActionLoading(null);
      checkoutInFlightRef.current = false;
    }
  };

  return (
    <div className="w-full">
      {/* ========================================================================= */}
      {/* 02. CURRENCY & BILLING TOGGLE BAND */}
      {/* ========================================================================= */}
      <section
        aria-label="Currency and billing frequency controls"
        className="relative pb-7 sm:pb-8 overflow-hidden bg-gradient-to-b from-white to-[#F5F8FF]/70 border-b border-[#DCE7F5]"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative text-center">
          {/* Currency Toggle & Segmented Billing Toggle */}
          <div className="pt-1 flex flex-col items-center gap-3.5">
            {/* Currency & Billing Row */}
            <div className="flex flex-col sm:flex-row items-center justify-center gap-3 sm:gap-4 max-w-full">
              {/* Currency Selector */}
              <div className="inline-flex flex-wrap items-center justify-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-[#475569]">
                  Currency:
                </span>
                <div
                  role="group"
                  aria-label="Currency selection"
                  className="bg-[#F5F8FF] p-1 rounded-xl border border-[#CBDDF4] inline-flex items-center gap-1 shadow-2xs text-xs font-bold"
                >
                  <button
                    type="button"
                    aria-pressed={currency === "inr"}
                    onClick={() => handleSelectCurrency("inr")}
                    className={`min-h-[40px] px-3.5 sm:px-4 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center justify-center cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                      currency === "inr"
                        ? "bg-[#0B1733] text-white shadow-xs"
                        : "text-[#475569] hover:text-[#0B1733]"
                    }`}
                  >
                    INR (₹)
                  </button>
                  <button
                    type="button"
                    aria-pressed={currency === "usd"}
                    onClick={() => handleSelectCurrency("usd")}
                    className={`min-h-[40px] px-3.5 sm:px-4 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center justify-center cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                      currency === "usd"
                        ? "bg-[#0B1733] text-white shadow-xs"
                        : "text-[#475569] hover:text-[#0B1733]"
                    }`}
                  >
                    USD ($)
                  </button>
                </div>
              </div>

              {/* Billing Interval Selector */}
              <div
                role="group"
                aria-label="Billing frequency selection"
                className="bg-[#F5F8FF] p-1 rounded-xl border border-[#CBDDF4] inline-flex items-center gap-1 shadow-2xs max-w-full"
              >
                {/* Monthly Button */}
                <button
                  type="button"
                  aria-pressed={billingInterval === "month"}
                  onClick={() => handleSelectInterval("month")}
                  className={`min-h-[40px] px-3.5 sm:px-4 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center justify-center cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                    billingInterval === "month"
                      ? "bg-[#0866E9] text-white shadow-xs"
                      : "text-[#475569] hover:text-[#0B1733]"
                  }`}
                >
                  Monthly Billing
                </button>

                {/* Annual Button */}
                <button
                  type="button"
                  aria-pressed={billingInterval === "year"}
                  onClick={() => handleSelectInterval("year")}
                  className={`min-h-[40px] px-3.5 sm:px-4 py-1.5 rounded-lg text-xs font-bold transition-all flex items-center justify-center gap-1.5 cursor-pointer whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] ${
                    billingInterval === "year"
                      ? "bg-[#0866E9] text-white shadow-xs"
                      : "text-[#475569] hover:text-[#0B1733]"
                  }`}
                >
                  <span>Annual Billing</span>
                  <span className="bg-emerald-50 text-[#15803D] border border-emerald-200 text-[10px] font-extrabold uppercase px-1.5 py-0.5 rounded whitespace-nowrap">
                    Save 16.7%
                  </span>
                </button>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-center gap-x-4 gap-y-1.5 text-xs text-[#475569] font-medium">
              <span>
                {billingInterval === "year"
                  ? "Billed once upfront annually — includes 2 full months free compared to monthly."
                  : "Billed monthly with no long-term lock-in. Switch to annual anytime."}
              </span>
              <span className="hidden sm:inline text-[#CBDDF4]" aria-hidden="true">•</span>
              <span className="inline-flex items-center gap-1.5 text-[#0B1733] font-semibold">
                <Lock className="w-3.5 h-3.5 text-[#0866E9] shrink-0" aria-hidden="true" />
                <span>
                  {currency === "inr"
                    ? "INR (₹) checkout via Razorpay (UPI, Netbanking, Cards)"
                    : "USD ($) international checkout via Dodo Payments"}
                </span>
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* Global Error Alert Banner if checkout fails */}
      {errorMessage && (
        <div className="max-w-4xl mx-auto px-4 mt-6">
          <div
            role="alert"
            className="p-4 bg-red-50 border border-red-200 text-red-800 rounded-xl text-sm font-medium flex items-start gap-3 shadow-xs"
          >
            <div className="shrink-0 mt-0.5">⚠️</div>
            <div className="flex-1">{errorMessage}</div>
            <button
              type="button"
              onClick={() => setErrorMessage(null)}
              aria-label="Dismiss error message"
              className="text-red-700 hover:text-red-900 font-bold px-2 py-1 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-red-500"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {/* ========================================================================= */}
      {/* 03. FOUR PRICING CARDS */}
      {/* ========================================================================= */}
      <section
        id="plans-grid"
        aria-label="Subscription Plans"
        className="pt-10 pb-14 sm:pt-12 sm:pb-16 lg:pb-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 sm:gap-6 items-stretch">
          {pricingPlans.map((plan: PlanPricingItem) => {
            const isCurrentPlan =
              isAuthenticated && (userPlan || "free").toLowerCase() === plan.id;
            const isYearly = billingInterval === "year";
            const isPro = plan.id === "pro";
            const isAgency = plan.id === "agency";
            const meta = planMeta[plan.id as keyof typeof planMeta] || planMeta.free;
            const TierIcon = meta.icon;

            return (
              <div
                key={plan.id}
                className={`relative rounded-3xl border border-t-2 ${meta.topAccent} flex flex-col justify-between p-6 xl:p-7 home-card-interactive ${
                  isPro
                    ? "bg-gradient-to-b from-[#F4F8FF]/70 via-white to-white border-[#0866E9] shadow-[0_20px_48px_-18px_rgba(8,102,233,0.24)] ring-2 ring-[#0866E9]/15"
                    : "bg-[#F8FBFF] border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] hover:border-[#93BDF8] hover:shadow-[0_16px_36px_-16px_rgba(8,102,233,0.16)]"
                }`}
              >
                {/* Highlight Badge */}
                {plan.badge && (
                  <div
                    className={`absolute -top-3 left-1/2 -translate-x-1/2 inline-flex items-center gap-1 text-[9.5px] xl:text-[10px] font-bold uppercase tracking-wider px-2.5 xl:px-3 py-0.5 rounded-full text-white shadow-xs whitespace-nowrap ${
                      isAgency ? "bg-[#0B1733]" : "bg-[#0866E9]"
                    }`}
                  >
                    {isAgency ? (
                      <Building2 className="w-3 h-3" aria-hidden="true" />
                    ) : (
                      <Sparkles className="w-3 h-3" aria-hidden="true" />
                    )}
                    <span>{plan.badge}</span>
                  </div>
                )}

                <div className="space-y-4">
                  {/* Plan Name & Audience */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <span
                          className={`w-8 h-8 rounded-lg border flex items-center justify-center shrink-0 ${meta.iconStyle}`}
                        >
                          <TierIcon className="w-4 h-4" aria-hidden="true" />
                        </span>
                        <div>
                          <h2 className="text-xl font-bold text-[#0B1733] tracking-tight leading-none">{plan.name}</h2>
                          <span className="text-[11px] font-medium text-[#475569] block mt-1">{plan.audience}</span>
                        </div>
                      </div>
                      {isCurrentPlan && (
                        <span className="text-[10px] font-bold uppercase tracking-wider bg-[#EAF2FF] text-[#0866E9] border border-[#BFD7FA] px-2 py-0.5 rounded-full shrink-0">
                          Current Plan
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#475569] min-h-[48px] leading-relaxed">
                      {plan.description}
                    </p>
                  </div>

                  {/* Pricing Display */}
                  <div className="py-3.5 border-y border-[#DCE7F5] space-y-1" aria-live="polite" aria-atomic="true">
                    {plan.id === "free" ? (
                      <div>
                        <div className="flex items-baseline gap-1.5">
                          <span className="text-4xl font-black text-[#0B1733] tracking-tight tabular-nums">
                            {currencySymbol}0
                          </span>
                          <span className="text-xs font-medium text-[#475569]">forever</span>
                        </div>
                        <p className="text-[11px] text-[#475569] font-medium mt-1">
                          No credit card required to start
                        </p>
                      </div>
                    ) : isYearly ? (
                      <div>
                        <div className="flex items-baseline gap-1.5">
                          <span className="text-3xl xl:text-4xl font-black text-[#0B1733] tracking-tight tabular-nums">
                            {currencySymbol}{plan.yearlyAnnualTotal.toLocaleString(amountLocale)}
                          </span>
                          <span className="text-xs font-medium text-[#475569]">/year</span>
                        </div>
                        <p className="text-[11px] font-semibold text-[#0B1733] mt-1 tabular-nums">
                          Billed once annually • Works out to{" "}
                          {currencySymbol}
                          {currency === "inr"
                            ? Math.round(plan.yearlyEquivalentMonthly).toLocaleString(amountLocale)
                            : plan.yearlyEquivalentMonthly.toFixed(2)}
                          /mo
                        </p>
                        <div className="pt-1.5">
                          <span className="inline-block text-[10.5px] font-bold text-[#15803D] bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full tabular-nums">
                            Save {currencySymbol}{plan.yearlySavings.toLocaleString(amountLocale)}/yr (2 months free)
                          </span>
                        </div>
                      </div>
                    ) : (
                      <div>
                        <div className="flex items-baseline gap-1">
                          <span className="text-3xl xl:text-4xl font-black text-[#0B1733] tracking-tight tabular-nums">
                            {currencySymbol}{plan.monthlyPrice.toLocaleString(amountLocale)}
                          </span>
                          <span className="text-xs font-medium text-[#475569]">/month</span>
                        </div>
                        <p className="text-[11px] text-[#475569] font-medium mt-1">
                          Billed monthly • Cancel anytime
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Quotas & Cadence Summary Grid */}
                  <div className="bg-white p-3 rounded-xl border border-[#DCE7F5] grid grid-cols-2 gap-x-3 gap-y-2 text-[11px] text-[#475569] shadow-2xs">
                    <div>
                      <span className="block text-[10px] uppercase tracking-wider font-semibold text-[#475569]">Websites</span>
                      <span className="font-bold text-[#0B1733] tabular-nums">{plan.websiteLimit} {plan.websiteLimit === 1 ? "site" : "sites"}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase tracking-wider font-semibold text-[#475569]">Monthly Scans</span>
                      <span className="font-bold text-[#0B1733] tabular-nums">{plan.scansLimit.toLocaleString()} scans</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase tracking-wider font-semibold text-[#475569]">Monitoring</span>
                      <span className="font-bold text-[#0B1733]">{meta.monitoringLabel}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] uppercase tracking-wider font-semibold text-[#475569]">History</span>
                      <span className="font-bold text-[#0B1733] tabular-nums">{meta.retentionLabel}</span>
                    </div>
                  </div>

                  {/* Features List */}
                  <div className="space-y-2.5">
                    <p className="text-[10.5px] font-bold uppercase tracking-wider text-[#475569]">
                      {meta.featureHeading}:
                    </p>
                    <ul className="space-y-2 text-xs text-[#475569]" aria-label={`${plan.name} features`}>
                      {plan.features.map((feat, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0 mt-0.5" aria-hidden="true" />
                          <span className="leading-snug">{feat}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>

                {/* Card CTA & Supporting Text */}
                <div className="pt-5 mt-6 border-t border-[#DCE7F5] space-y-2.5">
                  {isCurrentPlan ? (
                    <button
                      type="button"
                      disabled
                      className="w-full min-h-[44px] py-2.5 px-4 rounded-xl text-xs font-bold text-center bg-slate-100 text-[#475569] cursor-not-allowed border border-[#DCE7F5]"
                    >
                      Active Subscription
                    </button>
                  ) : plan.id === "free" ? (
                    <Link
                      href={isAuthenticated ? "/dashboard" : buildAuthFlowUrl("/register", { currency })}
                      onClick={() => {
                        savePreferredCurrency(currency);
                        trackContentEvent({
                          event_name: "select_plan",
                          content_type: "plan",
                          content_id: "free",
                          source: "pricing_page",
                        });
                      }}
                      className="w-full min-h-[44px] inline-flex items-center justify-center gap-1.5 py-2.5 px-4 rounded-xl text-xs xl:text-sm font-bold text-center bg-white hover:bg-[#EAF2FF] text-[#0B1733] border border-[#CBDDF4] hover:border-[#93BDF8] transition-all shadow-2xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
                    >
                      <span>{isAuthenticated ? "Go to Dashboard" : "Start Free"}</span>
                      <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
                    </Link>
                  ) : (
                    <button
                      type="button"
                      onClick={() => handleCheckout(plan.id)}
                      disabled={actionLoading !== null}
                      aria-busy={actionLoading === plan.id}
                      className={`w-full min-h-[44px] py-2.5 px-3 xl:px-4 rounded-xl text-xs xl:text-sm font-bold text-center transition-all duration-200 cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed flex items-center justify-center gap-1.5 whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2 ${
                        isPro
                          ? "bg-[#0866E9] hover:bg-[#0652BD] active:bg-[#0544A1] text-white shadow-[0_10px_22px_-10px_rgba(8,102,233,0.6)] hover:-translate-y-0.5"
                          : isAgency
                          ? "bg-[#0B1733] hover:bg-[#14274E] active:bg-[#071024] text-white shadow-xs hover:-translate-y-0.5"
                          : "bg-white hover:bg-[#EAF2FF] text-[#0B1733] border border-[#CBDDF4] hover:border-[#93BDF8] shadow-2xs hover:-translate-y-0.5"
                      }`}
                    >
                      {actionLoading === plan.id ? (
                        <>
                          <div className="w-3.5 h-3.5 border-2 border-current border-t-transparent rounded-full animate-spin" />
                          <span>{currency === "inr" ? "Connecting to Razorpay..." : "Redirecting to Dodo Payments..."}</span>
                        </>
                      ) : (
                        <>
                          <span>{isYearly ? plan.ctaYearly : plan.ctaMonthly}</span>
                          <ArrowRight className="w-4 h-4 shrink-0" aria-hidden="true" />
                        </>
                      )}
                    </button>
                  )}

                  <p className="text-[11px] text-[#475569] text-center font-medium leading-relaxed">
                    {meta.ctaFootnote || plan.supportingText}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 04. TRUST & VALUE PROPOSITION STRIP */}
      {/* ========================================================================= */}
      <section
        id="pricing-included"
        aria-labelledby="pricing-included-heading"
        className="bg-[#F5F8FF] border-y border-[#DCE7F5] py-12 sm:py-14"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-8 space-y-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#0866E9] font-mono block">
              Security insights you can act on
            </span>
            <h2
              id="pricing-included-heading"
              className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] tracking-tight"
            >
              Practical Protection Without Operational Noise
            </h2>
            <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
              Start with passive HTTPS, DNS, header, and cookie checks on Free—then add automated monitoring, full findings, AI guidance, and branded PDF reports as your needs grow.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 sm:gap-5">
            <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-[#EAF2FF] text-[#0866E9] flex items-center justify-center shrink-0 border border-[#BFD7FA]">
                <ShieldCheck className="w-4 h-4" aria-hidden="true" />
              </div>
              <div>
                <h3 className="text-xs font-bold text-[#0B1733]">Clear Security Findings</h3>
                <p className="text-[11px] text-[#475569] mt-0.5 leading-relaxed">
                  Deterministic mathematical score with itemized evidence.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-emerald-50 text-[#15803D] flex items-center justify-center shrink-0 border border-emerald-200">
                <Zap className="w-4 h-4" aria-hidden="true" />
              </div>
              <div>
                <h3 className="text-xs font-bold text-[#0B1733]">Practical Remediation</h3>
                <p className="text-[11px] text-[#475569] mt-0.5 leading-relaxed">
                  Actionable fix instructions for owners and developers.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-indigo-50 text-indigo-700 flex items-center justify-center shrink-0 border border-indigo-200">
                <Layers className="w-4 h-4" aria-hidden="true" />
              </div>
              <div>
                <h3 className="text-xs font-bold text-[#0B1733]">Transparent Limits</h3>
                <p className="text-[11px] text-[#475569] mt-0.5 leading-relaxed">
                  Predictable website and monthly scan allowances.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex items-start gap-3">
              <div className="w-9 h-9 rounded-xl bg-amber-50 text-[#B45309] flex items-center justify-center shrink-0 border border-amber-200">
                <CreditCard className="w-4 h-4" aria-hidden="true" />
              </div>
              <div>
                <h3 className="text-xs font-bold text-[#0B1733]">Secure Payments</h3>
                <p className="text-[11px] text-[#475569] mt-0.5 leading-relaxed">
                  Processed via {currency === "inr" ? "Razorpay" : "Dodo Payments"}. No raw card data stored.
                </p>
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs flex items-start gap-3 sm:col-span-2 lg:col-span-1">
              <div className="w-9 h-9 rounded-xl bg-slate-100 text-[#0B1733] flex items-center justify-center shrink-0 border border-[#DCE7F5]">
                <RefreshCw className="w-4 h-4" aria-hidden="true" />
              </div>
              <div>
                <h3 className="text-xs font-bold text-[#0B1733]">Self-Service Portal</h3>
                <p className="text-[11px] text-[#475569] mt-0.5 leading-relaxed">
                  Easily manage billing, invoices, and plans anytime.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 05. DETAILED PLAN COMPARISON TABLE */}
      {/* ========================================================================= */}
      <section
        id="comparison-table"
        aria-labelledby="comparison-heading"
        className="py-16 lg:py-22 bg-white border-b border-[#DCE7F5] scroll-mt-24"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
          <div className="max-w-3xl mx-auto text-center space-y-3">
            <div className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] border border-[#CBDDF4] text-xs font-bold uppercase tracking-wider font-mono shadow-2xs">
              <Layers className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
              <span>Feature Matrix</span>
            </div>
            <h2
              id="comparison-heading"
              className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight"
            >
              Compare Every Plan, Feature by Feature
            </h2>
            <p className="text-base text-[#475569] leading-relaxed font-normal">
              Explore exactly what is included in each plan and choose the subscription that matches
              your security and monitoring needs.
            </p>
          </div>

          {/* Responsive Table Container */}
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs text-[#475569] font-medium md:hidden px-1">
              <span>Sticky feature labels</span>
              <span className="text-[#0866E9] font-semibold">← Swipe plans →</span>
            </div>
            <div className="border border-[#CBDDF4] rounded-3xl overflow-hidden bg-white shadow-[0_12px_32px_-18px_rgba(11,23,51,0.12)]">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse min-w-[640px] sm:min-w-[740px]">
                  {/* Table Header */}
                  <thead>
                    <tr className="border-b border-[#DCE7F5] bg-[#F8FBFF]">
                      <th
                        scope="col"
                        className="sticky left-0 z-20 bg-[#F8FBFF] border-r border-[#DCE7F5] py-4 px-3.5 sm:px-5 text-xs sm:text-sm font-bold text-[#0B1733] w-[156px] min-w-[156px] sm:w-[240px] lg:w-2/5"
                      >
                        Feature
                      </th>
                      {pricingPlans.map((plan) => {
                        const isProCol = plan.id === "pro";
                        return (
                          <th
                            key={plan.id}
                            scope="col"
                            className={`py-3.5 px-3 sm:px-4 text-center w-[15%] min-w-[112px] ${
                              isProCol ? "bg-[#EAF2FF]/75" : ""
                            }`}
                          >
                            <div className="flex flex-col items-center gap-0.5">
                              {isProCol && (
                                <span className="text-[9px] font-extrabold uppercase tracking-wider px-2 py-0.5 rounded-full bg-[#0866E9] text-white mb-0.5">
                                  Recommended
                                </span>
                              )}
                              <span
                                className={`text-xs sm:text-sm font-bold ${
                                  isProCol ? "text-[#0866E9]" : "text-[#0B1733]"
                                }`}
                              >
                                {plan.name}
                              </span>
                              <span className="text-[11px] font-semibold text-[#475569] tabular-nums">
                                {formatHeaderPlanPrice(plan)}
                              </span>
                            </div>
                          </th>
                        );
                      })}
                    </tr>
                  </thead>

                  {/* Table Body by Categories */}
                  <tbody className="divide-y divide-[#DCE7F5]/70 text-xs text-[#475569]">
                    {comparisonCategories.map((category, catIdx) => (
                      <React.Fragment key={catIdx}>
                        {/* Category Header Row */}
                        <tr className="bg-[#F5F8FF] border-t border-b border-[#DCE7F5]">
                          <th
                            colSpan={5}
                            scope="colgroup"
                            className="py-3 px-3.5 sm:px-5 text-[11px] font-extrabold uppercase tracking-wider text-[#0B1733] font-mono"
                          >
                            <span className="sticky left-3.5 sm:left-5 inline-block">{category.title}</span>
                          </th>
                        </tr>

                        {/* Category Feature Rows */}
                        {category.features.map((feature, featIdx) => {
                          const isActiveIntervalRow =
                            (billingInterval === "month" && feature.name === "Monthly price") ||
                            (billingInterval === "year" && feature.name === "Annual payment");
                          const tooltipBelow = catIdx === 0 && featIdx <= 2;

                          return (
                            <tr
                              key={featIdx}
                              className={`transition-colors ${
                                isActiveIntervalRow
                                  ? "bg-[#EAF2FF]/35 hover:bg-[#EAF2FF]/50"
                                  : "hover:bg-[#F8FBFF]"
                              }`}
                            >
                              {/* Feature Name & Tooltip */}
                              <td
                                className={`sticky left-0 z-10 border-r border-[#DCE7F5] py-3.5 px-3.5 sm:px-5 font-medium text-[#0B1733] text-[12.5px] sm:text-xs ${
                                  isActiveIntervalRow ? "bg-[#EFF5FF]" : "bg-white"
                                }`}
                              >
                                <div className="flex items-center gap-1.5 flex-wrap">
                                  {FEATURE_SLUG_BY_NAME[feature.name] ? (
                                    <Link
                                      href={`/features/${FEATURE_SLUG_BY_NAME[feature.name]}`}
                                      className="text-[#0B1733] hover:text-[#0866E9] transition-colors inline-flex items-center gap-1 group/feat focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
                                      title={`Learn more about ${feature.name}`}
                                    >
                                      <span className="group-hover/feat:underline decoration-[#0866E9] underline-offset-2">{feature.name}</span>
                                      <ExternalLink className="w-3 h-3 text-[#475569] group-hover/feat:text-[#0866E9] shrink-0 opacity-60 group-hover/feat:opacity-100 transition-opacity" aria-hidden="true" />
                                    </Link>
                                  ) : (
                                    <span>{feature.name}</span>
                                  )}
                                  {isActiveIntervalRow && (
                                    <span className="text-[9.5px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded bg-[#0866E9] text-white">
                                      Selected
                                    </span>
                                  )}
                                  {feature.tooltip && (
                                    <div className="relative inline-block group" data-feature-tooltip>
                                      <button
                                        type="button"
                                        aria-label={`More info about ${feature.name}`}
                                        aria-expanded={activeTooltip === feature.name}
                                        className="text-[#475569] hover:text-[#0866E9] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] p-1 min-w-[28px] min-h-[28px] sm:min-w-[24px] sm:min-h-[24px] flex items-center justify-center rounded cursor-pointer"
                                        onClick={() =>
                                          setActiveTooltip(
                                            activeTooltip === feature.name ? null : feature.name
                                          )
                                        }
                                      >
                                        <Info className="w-3.5 h-3.5" aria-hidden="true" />
                                      </button>
                                      <div
                                        role="tooltip"
                                        className={`absolute left-0 w-56 max-w-[calc(100vw-4rem)] p-2.5 bg-[#0B1733] text-white text-[11px] leading-snug rounded-lg shadow-xl z-40 text-left border border-[#263B56] ${
                                          tooltipBelow ? "top-full mt-2" : "bottom-full mb-2"
                                        } ${
                                          activeTooltip === feature.name
                                            ? "block pointer-events-auto"
                                            : "hidden md:group-hover:block md:group-focus-within:block pointer-events-none"
                                        }`}
                                      >
                                        {feature.tooltip}
                                      </div>
                                    </div>
                                  )}
                                </div>
                              </td>

                            {/* Free Value */}
                            <td className="py-3.5 px-4 text-center">
                              {typeof feature.free === "boolean" ? (
                                feature.free ? (
                                  <Check className="w-4 h-4 text-[#16A34A] mx-auto" aria-label="Included" />
                                ) : (
                                  <span className="text-[#475569]/60 font-bold" aria-label="Not included">—</span>
                                )
                              ) : (
                                <span className="font-semibold text-[#475569] tabular-nums">{feature.free}</span>
                              )}
                            </td>

                            {/* Basic Value */}
                            <td className="py-3.5 px-4 text-center">
                              {typeof feature.basic === "boolean" ? (
                                feature.basic ? (
                                  <Check className="w-4 h-4 text-[#16A34A] mx-auto" aria-label="Included" />
                                ) : (
                                  <span className="text-[#475569]/60 font-bold" aria-label="Not included">—</span>
                                )
                              ) : (
                                <span className="font-semibold text-[#0B1733] tabular-nums">{feature.basic}</span>
                              )}
                            </td>

                            {/* Pro Value */}
                            <td className="py-3.5 px-4 text-center bg-[#F5F8FF]/55">
                              {typeof feature.pro === "boolean" ? (
                                feature.pro ? (
                                  <Check className="w-4 h-4 text-[#0866E9] mx-auto" aria-label="Included" />
                                ) : (
                                  <span className="text-[#475569]/60 font-bold" aria-label="Not included">—</span>
                                )
                              ) : (
                                <span className="font-bold text-[#0866E9] tabular-nums">{feature.pro}</span>
                              )}
                            </td>

                            {/* Agency Value */}
                            <td className="py-3.5 px-4 text-center">
                              {typeof feature.agency === "boolean" ? (
                                feature.agency ? (
                                  <Check className="w-4 h-4 text-[#16A34A] mx-auto" aria-label="Included" />
                                ) : (
                                  <span className="text-[#475569]/60 font-bold" aria-label="Not included">—</span>
                                )
                              ) : (
                                <span className="font-bold text-[#0B1733] tabular-nums">{feature.agency}</span>
                              )}
                            </td>
                        </tr>
                          );
                        })}
                      </React.Fragment>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 06. SECTION 5 — EXPLAIN THE DIFFERENCES BETWEEN PLANS */}
      {/* ========================================================================= */}
      <section
        aria-labelledby="plan-differences-heading"
        className="relative overflow-hidden py-16 lg:py-20 bg-[#F5F8FF] border-b border-[#DCE7F5]"
      >
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-subtle-grid" />
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
          <div className="max-w-3xl mx-auto text-center space-y-3">
            <h2
              id="plan-differences-heading"
              className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight"
            >
              Which Plan is Right for You?
            </h2>
            <p className="text-base text-[#475569] font-normal">
              Designed to support web security at every scale—from solo projects to high-volume agency client portfolios.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5 sm:gap-6">
            {PLAN_DIFFERENCES.map((item, idx) => {
              const key = item.plan.toLowerCase() as keyof typeof planMeta;
              const meta = planMeta[key] || planMeta.free;
              const PlanIcon = meta.icon;
              const matchingPlan = pricingPlans.find((p) => p.id === key);
              const isCurrent = isAuthenticated && (userPlan || "free").toLowerCase() === key;
              return (
                <div
                  key={idx}
                  className={`bg-white p-6 rounded-2xl border border-[#DCE7F5] border-t-2 ${meta.topAccent} shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] flex flex-col justify-between space-y-4 hover:border-[#93BDF8] home-card-interactive`}
                >
                  <div className="space-y-3">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold uppercase tracking-wider border ${meta.pillStyle}`}
                      >
                        {item.plan}
                      </span>
                      <span
                        className={`w-8 h-8 rounded-lg border flex items-center justify-center shrink-0 ${meta.iconStyle}`}
                      >
                        <PlanIcon className="w-4 h-4" aria-hidden="true" />
                      </span>
                    </div>
                    <h3 className="text-lg font-bold text-[#0B1733] leading-snug">{item.title}</h3>
                    <p className="text-[11px] font-semibold text-[#0866E9]">{item.tagline}</p>
                    <p className="text-xs text-[#475569] leading-relaxed font-normal">
                      {item.description}
                    </p>
                  </div>
                  <div className="pt-3 border-t border-[#DCE7F5] space-y-3">
                    <div className="text-[11px] font-bold text-[#0B1733] flex items-center gap-1.5">
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A] shrink-0" aria-hidden="true" />
                      <span>{item.highlight}</span>
                    </div>
                    {isCurrent ? (
                      <span className="inline-flex items-center text-[11px] font-bold text-[#475569]">
                        Your active plan
                      </span>
                    ) : key === "free" ? (
                      <Link
                        href={isAuthenticated ? "/dashboard" : buildAuthFlowUrl("/register", { currency })}
                        className="inline-flex items-center gap-1 text-xs font-bold text-[#0866E9] hover:text-[#0652BD] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
                      >
                        <span>{isAuthenticated ? "Open Dashboard" : "Start Free"}</span>
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Link>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleCheckout(key)}
                        disabled={actionLoading !== null}
                        className="inline-flex items-center gap-1 text-xs font-bold text-[#0866E9] hover:text-[#0652BD] hover:underline disabled:opacity-60 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
                      >
                        <span>
                          {billingInterval === "year"
                            ? matchingPlan?.ctaYearly || `Choose ${item.plan} Yearly`
                            : matchingPlan?.ctaMonthly || `Get ${item.plan}`}
                        </span>
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </button>
                    )}
                    <div className="pt-1">
                      <Link
                        href={
                          key === "free"
                            ? "/tools/website-security-checker"
                            : key === "basic"
                            ? "/solutions/small-businesses"
                            : key === "pro"
                            ? "/solutions/developers"
                            : "/solutions/agencies"
                        }
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#475569] hover:text-[#0866E9] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
                      >
                        <span>
                          {key === "free"
                            ? "Try free website security check"
                            : key === "basic"
                            ? "Explore small-business security guide"
                            : key === "pro"
                            ? "Explore developer workflows"
                            : "Explore agency workflows"}
                        </span>
                      </Link>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 07. SECTION 6 — SECURITY, BILLING & TRANSPARENCY */}
      {/* ========================================================================= */}
      <section
        aria-labelledby="transparency-heading"
        className="py-16 lg:py-20 bg-white border-b border-[#DCE7F5]"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
          <div className="max-w-3xl mx-auto text-center space-y-3">
            <h2
              id="transparency-heading"
              className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight"
            >
              Built for Transparent and Reliable Security Management
            </h2>
            <p className="text-base text-[#475569] font-normal">
              No hidden fees, no opaque contracts, and no unexpected changes. Everything about our platform is engineered for clarity.
            </p>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-5">
            {SECURITY_TRANSPARENCY_ITEMS.map((item, idx) => (
              <div
                key={idx}
                className={`bg-[#F8FBFF] p-5 rounded-2xl border border-[#DCE7F5] hover:border-[#93BDF8] home-card-interactive space-y-3 ${
                  idx === SECURITY_TRANSPARENCY_ITEMS.length - 1 ? "sm:col-span-2 lg:col-span-1" : ""
                }`}
              >
                <div className="w-8 h-8 rounded-lg bg-[#EAF2FF] border border-[#BFD7FA] text-[#0866E9] flex items-center justify-center font-mono font-bold text-xs">
                  {String(idx + 1).padStart(2, "0")}
                </div>
                <h3 className="text-sm font-bold text-[#0B1733]">{item.title}</h3>
                <p className="text-xs text-[#475569] leading-relaxed font-normal">
                  {item.description}
                </p>
              </div>
            ))}
          </div>

          <div className="bg-[#F5F8FF] border border-[#CBDDF4] rounded-2xl px-5 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-[#475569]">
            <p className="leading-relaxed">
              <strong className="text-[#0B1733]">Billing &amp; Policy Reference:</strong>{" "}
              Cancel recurring renewals anytime in <span className="font-semibold text-[#0B1733]">Dashboard → Settings → Billing</span>. Domestic INR billing runs via{" "}
              <a
                href="https://razorpay.com/"
                target="_blank"
                rel="noopener noreferrer"
                className="font-semibold text-[#0866E9] hover:underline"
              >
                Razorpay
              </a>{" "}
              and international USD billing runs via{" "}
              <a
                href="https://dodopayments.com/"
                target="_blank"
                rel="noopener noreferrer"
                className="font-semibold text-[#0866E9] hover:underline"
              >
                Dodo Payments
              </a>
              .
            </p>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 shrink-0">
              <Link
                href="/terms"
                className="inline-flex items-center gap-1 font-bold text-[#0B1733] hover:text-[#0866E9] hover:underline whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
              >
                <span>Terms of Service</span>
              </Link>
              <Link
                href="/refunds"
                className="inline-flex items-center gap-1.5 font-bold text-[#0866E9] hover:text-[#0652BD] hover:underline whitespace-nowrap focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
              >
                <span>Refund &amp; Cancellation Policy</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 08. SECTION 7 — PRICING FAQ */}
      {/* ========================================================================= */}
      <section
        id="pricing-faq"
        aria-labelledby="pricing-faq-heading"
        className="py-16 lg:py-22 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
      >
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <div className="text-center space-y-3">
            <div className="inline-flex items-center gap-1.5 px-3.5 py-1 rounded-full bg-white text-[#0866E9] border border-[#CBDDF4] text-xs font-bold uppercase tracking-wider font-mono shadow-2xs">
              <HelpCircle className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
              <span>Common Questions</span>
            </div>
            <h2
              id="pricing-faq-heading"
              className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight"
            >
              Frequently Asked Questions
            </h2>
            <p className="text-base text-[#475569] font-normal">
              Everything you need to know about SiteSecura pricing, billing, monitoring, and subscriptions.
            </p>
          </div>

          <div className="max-w-3xl mx-auto flex items-center justify-between text-xs text-[#475569]">
            <span className="font-medium">
              {openFaqIndices.length} of {PRICING_PAGE_FAQS.length} answers expanded
            </span>
            <button
              type="button"
              onClick={() =>
                setOpenFaqIndices(
                  openFaqIndices.length === PRICING_PAGE_FAQS.length
                    ? []
                    : PRICING_PAGE_FAQS.map((_, idx) => idx)
                )
              }
              className="font-bold text-[#0866E9] hover:text-[#0652BD] hover:underline cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded px-1.5 py-1"
            >
              {openFaqIndices.length === PRICING_PAGE_FAQS.length ? "Collapse all" : "Expand all"}
            </button>
          </div>

          {/* Accordion List */}
          <div className="space-y-3 max-w-3xl mx-auto" role="region" aria-label="Pricing Frequently Asked Questions">
            {PRICING_PAGE_FAQS.map((faq, idx) => {
              const isOpen = openFaqIndices.includes(idx);
              const headingId = `pricing-faq-q-${idx}`;
              const panelId = `pricing-faq-a-${idx}`;
              return (
                <div
                  key={idx}
                  className={`bg-white rounded-2xl border overflow-hidden transition-all duration-200 ${
                    isOpen
                      ? "border-[#0866E9]/65 ring-2 ring-[#0866E9]/10 shadow-[0_14px_32px_-18px_rgba(8,102,233,0.20)]"
                      : "border-[#DCE7F5] shadow-2xs hover:border-[#93BDF8] hover:shadow-[0_8px_20px_-14px_rgba(11,23,51,0.12)]"
                  }`}
                >
                  <h3>
                    <button
                      type="button"
                      id={headingId}
                      onClick={() => toggleFaq(idx)}
                      aria-expanded={isOpen}
                      aria-controls={panelId}
                      className="min-h-[56px] w-full flex items-center justify-between text-left gap-3 sm:gap-4 p-4 sm:p-5 font-bold text-[#0B1733] hover:text-[#0866E9] hover:bg-[#F8FBFF]/60 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-inset rounded-2xl cursor-pointer"
                    >
                      <span className="flex items-start sm:items-center gap-3 min-w-0">
                        <span
                          className={`font-mono text-[11px] font-bold px-2 py-0.5 rounded-md border shrink-0 mt-0.5 sm:mt-0 transition-colors ${
                            isOpen
                              ? "bg-[#0866E9] text-white border-[#0866E9]"
                              : "bg-[#F5F8FF] text-[#0866E9] border-[#DCE7F5]"
                          }`}
                        >
                          {String(idx + 1).padStart(2, "0")}
                        </span>
                        <span className="text-sm sm:text-base lg:text-lg leading-snug">{faq.q}</span>
                      </span>
                      <span
                        className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border transition-colors ${
                          isOpen
                            ? "bg-[#EAF2FF] border-[#BFD7FA] text-[#0866E9]"
                            : "bg-[#F8FBFF] border-[#DCE7F5] text-[#475569]"
                        }`}
                      >
                        <ChevronDown
                          className={`w-4 h-4 transition-transform duration-200 ${
                            isOpen ? "rotate-180" : ""
                          }`}
                          aria-hidden="true"
                        />
                      </span>
                    </button>
                  </h3>
                  {isOpen && (
                    <div
                      id={panelId}
                      role="region"
                      aria-labelledby={headingId}
                      className="px-5 sm:px-6 pb-5 pt-3.5 text-sm text-[#475569] leading-relaxed font-normal border-t border-[#DCE7F5]/80 bg-[#F8FBFF]/55"
                    >
                      <p>{faq.a}</p>
                      {faq.linkHref && faq.linkText && (
                        <p className="mt-2.5">
                          <Link
                            href={faq.linkHref}
                            className="inline-flex items-center gap-1 text-xs font-bold text-[#0866E9] hover:text-[#0652BD] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
                          >
                            <span>{faq.linkText}</span>
                            <ArrowRight className="w-3 h-3" aria-hidden="true" />
                          </Link>
                        </p>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 08B. EXPLORE TOOLS, CAPABILITIES & BILLING RESOURCES */}
      {/* ========================================================================= */}
      <section
        id="pricing-resources"
        aria-labelledby="pricing-resources-heading"
        className="py-12 sm:py-14 bg-white border-b border-[#DCE7F5]"
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
          <div className="max-w-2xl mx-auto text-center space-y-2">
            <h2
              id="pricing-resources-heading"
              className="text-2xl sm:text-3xl font-extrabold text-[#0B1733] tracking-tight"
            >
              Explore SiteSecura Before Choosing a Plan
            </h2>
            <p className="text-sm text-[#475569]">
              Try our free passive diagnostic tools, review monitoring capabilities, and read our billing and security documentation.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-5 sm:gap-6">
            <div className="bg-[#F8FBFF] border border-[#DCE7F5] rounded-2xl p-6 space-y-3">
              <h3 className="text-base font-bold text-[#0B1733]">Free Diagnostic Tools</h3>
              <p className="text-xs text-[#475569] leading-relaxed">
                Evaluate core security configurations against{" "}
                <a
                  href="https://developer.mozilla.org/en-US/docs/Web/Security"
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-[#0866E9] font-semibold hover:underline"
                >
                  MDN Web Security guidelines
                </a>{" "}
                before creating an account.
              </p>
              <ul className="space-y-1.5 text-xs font-semibold">
                <li>
                  <Link href="/tools/website-security-checker" className="text-[#0866E9] hover:underline">
                    Website Security Checker
                  </Link>
                </li>
                <li>
                  <Link href="/tools/ssl-checker" className="text-[#0866E9] hover:underline">
                    SSL &amp; Certificate Checker
                  </Link>
                </li>
                <li>
                  <Link href="/tools/security-headers-checker" className="text-[#0866E9] hover:underline">
                    HTTP Security Headers Checker
                  </Link>
                </li>
                <li>
                  <Link href="/tools/email-security-checker" className="text-[#0866E9] hover:underline">
                    SPF &amp; DMARC Email Checker
                  </Link>
                </li>
                <li>
                  <Link href="/tools/dns-checker" className="text-[#0866E9] hover:underline">
                    DNS Record Checker
                  </Link>
                </li>
              </ul>
            </div>

            <div className="bg-[#F8FBFF] border border-[#DCE7F5] rounded-2xl p-6 space-y-3">
              <h3 className="text-base font-bold text-[#0B1733]">Platform Capabilities &amp; Docs</h3>
              <p className="text-xs text-[#475569] leading-relaxed">
                Inspect how deterministic scoring, continuous monitoring, and white-label client reporting operate across tiers.
              </p>
              <ul className="space-y-1.5 text-xs font-semibold">
                <li>
                  <Link href="/features" className="text-[#0866E9] hover:underline">
                    All Website Security Features
                  </Link>
                </li>
                <li>
                  <Link href="/features/automated-monitoring" className="text-[#0866E9] hover:underline">
                    Automated Security Monitoring
                  </Link>
                </li>
                <li>
                  <Link href="/features/pdf-security-reports" className="text-[#0866E9] hover:underline">
                    Executive PDF Security Reports
                  </Link>
                </li>
                <li>
                  <Link href="/features/ai-security-advisor" className="text-[#0866E9] hover:underline">
                    AI Security Advisor Fix Plans
                  </Link>
                </li>
                <li>
                  <Link href="/docs/getting-started/understanding-security-scores" className="text-[#0866E9] hover:underline">
                    Security Scoring Methodology Docs
                  </Link>
                </li>
              </ul>
            </div>

            <div className="bg-[#F8FBFF] border border-[#DCE7F5] rounded-2xl p-6 space-y-3">
              <h3 className="text-base font-bold text-[#0B1733]">Billing Policies &amp; Support</h3>
              <p className="text-xs text-[#475569] leading-relaxed">
                Review refund eligibility, legal terms, agency partner opportunities, or reach our team prior to checkout.
              </p>
              <ul className="space-y-1.5 text-xs font-semibold">
                <li>
                  <Link href="/refunds" className="text-[#0866E9] hover:underline">
                    Refund &amp; Cancellation Policy
                  </Link>
                </li>
                <li>
                  <Link href="/terms" className="text-[#0866E9] hover:underline">
                    Terms of Service
                  </Link>
                </li>
                <li>
                  <Link href="/privacy" className="text-[#0866E9] hover:underline">
                    Privacy &amp; Data Protection Policy
                  </Link>
                </li>
                <li>
                  <Link href="/partners" className="text-[#0866E9] hover:underline">
                    SiteSecura Agency Partner Program
                  </Link>
                </li>
                <li>
                  <Link href="/contact" className="text-[#0866E9] hover:underline">
                    Contact Sales &amp; Billing Support
                  </Link>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* 09. SECTION 8 — FINAL CONVERSION CTA */}
      {/* ========================================================================= */}
      <section
        aria-labelledby="cta-heading"
        className="home-hero-surface py-14 sm:py-20 lg:py-24 text-center relative overflow-hidden"
      >
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 home-subtle-grid" />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 w-[560px] h-[280px] rounded-full bg-[#0866E9]/[0.09] blur-3xl"
        />

        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
          <div className="relative overflow-hidden bg-white/85 backdrop-blur-sm rounded-3xl border border-[#CBDDF4] shadow-[0_24px_60px_-24px_rgba(11,23,51,0.18)] p-6 sm:p-10 lg:p-12 space-y-6">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute top-0 inset-x-0 h-[2px] bg-gradient-to-r from-transparent via-[#0866E9]/55 to-transparent"
            />
            <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#CBDDF4] shadow-2xs">
              <ShieldCheck className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
              <span>Start In Seconds</span>
            </div>

            <div className="space-y-3">
              <h2
                id="cta-heading"
                className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
              >
                Ready to Make Your Website Security Easier?
              </h2>
              <p className="text-base sm:text-lg text-[#475569] max-w-2xl mx-auto leading-relaxed font-normal">
                Start with a free scan, explore your website&apos;s security posture, and choose a plan when
                you&apos;re ready for more visibility and control.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row items-center justify-center gap-3.5 pt-2">
              <Link
                href="/#scan-hero"
                className="min-h-[44px] w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3 rounded-xl font-bold text-sm bg-[#0866E9] hover:bg-[#0652BD] active:bg-[#0544A1] text-white shadow-[0_10px_22px_-10px_rgba(8,102,233,0.6)] transition-all duration-200 hover:-translate-y-0.5 active:translate-y-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
              >
                <span>Start Free Scan</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>

              <button
                type="button"
                onClick={() => scrollToSection("comparison-table")}
                className="min-h-[44px] w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3 rounded-xl font-bold text-sm bg-white hover:bg-[#F3F7FF] text-[#0B1733] border border-[#CBDDF4] hover:border-[#93BDF8] shadow-2xs transition-all hover:-translate-y-0.5 active:translate-y-0 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
              >
                <span>Compare Plans</span>
                <Layers className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            <div className="pt-1 text-xs text-[#475569] flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5">
              <Link
                href={isAuthenticated ? "/dashboard" : buildAuthFlowUrl("/register", { currency })}
                className="font-bold text-[#0866E9] hover:text-[#0652BD] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
              >
                {isAuthenticated ? "Open your dashboard →" : "Or create a free account →"}
              </Link>
              <span className="text-[#CBDDF4]" aria-hidden="true">•</span>
              <span>No credit card required for instant scans or Free plan</span>
            </div>
          </div>
        </div>
      </section>

      {/* Razorpay Checkout Modal */}
      <RazorpayCheckoutModal
        isOpen={isRazorpayModalOpen}
        onClose={() => {
          setIsRazorpayModalOpen(false);
          setActionLoading(null);
          checkoutInFlightRef.current = false;
        }}
        checkoutData={razorpayData}
        userEmail={user?.email || undefined}
        userName={user?.displayName || undefined}
        onSuccess={async (payment) => {
          setIsRazorpayModalOpen(false);
          setActionLoading("verifying");
          try {
            await api.verifyPayment({
              razorpay_payment_id: payment.paymentId,
              razorpay_subscription_id: payment.subscriptionId,
              razorpay_signature: payment.signature,
            });
            await refreshProfile();
            router.push(`/billing/success?session_id=${payment.subscriptionId}&provider=razorpay`);
          } catch (err: any) {
            setErrorMessage(err.message || "Payment signature verification failed. Please contact support.");
            setActionLoading(null);
            checkoutInFlightRef.current = false;
          }
        }}
        onError={(err) => {
          setErrorMessage(err.message || "Payment could not be completed.");
          setIsRazorpayModalOpen(false);
          setActionLoading(null);
          checkoutInFlightRef.current = false;
        }}
      />
    </div>
  );
}
