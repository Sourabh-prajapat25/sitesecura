"use client";

import React, { useMemo, useState } from "react";
import { getPricingPlans } from "@/lib/constants";

type CurrencyCode = "inr" | "usd";
type BillingCycle = "month" | "year";
type PaidPlanId = "basic" | "pro" | "agency";

function formatMoney(amount: number, currency: CurrencyCode): string {
  return new Intl.NumberFormat(currency === "inr" ? "en-IN" : "en-US", {
    style: "currency",
    currency: currency === "inr" ? "INR" : "USD",
    minimumFractionDigits: amount % 1 === 0 ? 0 : 2,
    maximumFractionDigits: 2,
  }).format(amount);
}

/**
 * Minimal, beginner-friendly partner commission estimator powered directly by SiteSecura's
 * verified public pricing plans in @/lib/constants.
 */
export function PartnerCommissionCalculator() {
  const [currency, setCurrency] = useState<CurrencyCode>("inr");
  const [customers, setCustomers] = useState<number>(10);
  const [selectedPlanId, setSelectedPlanId] = useState<PaidPlanId>("pro");
  const [billingCycle, setBillingCycle] = useState<BillingCycle>("month");

  const paidPlans = useMemo(
    () => getPricingPlans(currency).filter((p) => p.id !== "free"),
    [currency]
  );

  const selectedPlan = useMemo(
    () => paidPlans.find((p) => p.id === selectedPlanId) || paidPlans[1] || paidPlans[0],
    [paidPlans, selectedPlanId]
  );

  const safeCustomers = Math.min(100, Math.max(1, Number.isFinite(customers) ? customers : 1));
  const eligibleAmount =
    billingCycle === "month" ? selectedPlan.monthlyPrice : selectedPlan.yearlyAnnualTotal;

  const firstPaymentCommission = safeCustomers * eligibleAmount * 0.5;
  const recurringCommission = safeCustomers * eligibleAmount * 0.2;

  const handleCustomerChange = (rawValue: string) => {
    if (rawValue === "") {
      setCustomers(1);
      return;
    }
    const parsed = Number.parseInt(rawValue, 10);
    if (!Number.isNaN(parsed)) {
      setCustomers(Math.min(100, Math.max(1, parsed)));
    }
  };

  return (
    <div className="bg-white border border-[#E2EAF5] rounded-[20px] p-6 sm:p-8 shadow-[0_8px_28px_-12px_rgba(16,27,54,0.06)] max-w-4xl mx-auto">
      {/* Subtle top meta bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-5 border-b border-[#E2EAF5]">
        <p className="text-sm font-semibold text-[#101B36]">
          Selected:{" "}
          <span className="text-[#1264E8]">
            {selectedPlan.name} ({billingCycle === "month" ? "Monthly" : "Yearly"},{" "}
            {currency.toUpperCase()})
          </span>
        </p>

        <div
          className="inline-flex items-center rounded-lg bg-[#F5F8FF] border border-[#E2EAF5] p-0.5"
          role="group"
          aria-label="Currency selector"
        >
          {(["inr", "usd"] as const).map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => setCurrency(code)}
              aria-pressed={currency === code}
              className={`px-3 py-1 rounded-md text-xs font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] ${
                currency === code
                  ? "bg-white text-[#101B36] shadow-xs border border-[#E2EAF5]"
                  : "text-[#526078] hover:text-[#101B36]"
              }`}
            >
              {code === "inr" ? "INR (₹)" : "USD ($)"}
            </button>
          ))}
        </div>
      </div>

      {/* Three clean primary inputs */}
      <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-6 items-end">
        {/* Input 1: Number of Referred Customers (1 - 100) */}
        <div>
          <div className="flex items-center justify-between gap-2 mb-2">
            <label
              htmlFor="partner-customers-input"
              className="text-sm font-semibold text-[#101B36]"
            >
              Referred Customers
            </label>
            <input
              id="partner-customers-input"
              type="number"
              min={1}
              max={100}
              step={1}
              value={safeCustomers}
              onChange={(e) => handleCustomerChange(e.target.value)}
              className="w-20 rounded-lg border border-[#E2EAF5] bg-[#F5F8FF] px-2.5 py-1.5 text-right text-sm font-bold text-[#101B36] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8]"
            />
          </div>

          <label htmlFor="partner-customers-range" className="sr-only">
            Number of referred customers from 1 to 100
          </label>
          <input
            id="partner-customers-range"
            type="range"
            min={1}
            max={100}
            step={1}
            value={safeCustomers}
            onChange={(e) => handleCustomerChange(e.target.value)}
            className="w-full h-7 partner-range-slider rounded-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8]"
          />
          <div className="flex justify-between text-xs text-[#526078] mt-1">
            <span>1</span>
            <span>50</span>
            <span>100</span>
          </div>
        </div>

        {/* Input 2: Average Eligible Subscription Dropdown (Basic / Pro / Agency) */}
        <div>
          <label
            htmlFor="partner-plan-select"
            className="block text-sm font-semibold text-[#101B36] mb-2"
          >
            Average Eligible Subscription
          </label>
          <select
            id="partner-plan-select"
            value={selectedPlan.id}
            onChange={(e) => setSelectedPlanId(e.target.value as PaidPlanId)}
            className="w-full h-11 rounded-xl border border-[#E2EAF5] bg-white px-3.5 text-sm font-medium text-[#101B36] focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8]"
          >
            {paidPlans.map((plan) => {
              const price =
                billingCycle === "month" ? plan.monthlyPrice : plan.yearlyAnnualTotal;
              return (
                <option key={plan.id} value={plan.id}>
                  {plan.name} — {formatMoney(price, currency)}/
                  {billingCycle === "month" ? "mo" : "yr"}
                </option>
              );
            })}
          </select>
        </div>

        {/* Input 3: Billing Cycle Segmented Switch */}
        <div>
          <span
            id="billing-cycle-label"
            className="block text-sm font-semibold text-[#101B36] mb-2"
          >
            Billing Cycle
          </span>
          <div
            className="grid grid-cols-2 h-11 rounded-xl bg-[#F5F8FF] border border-[#E2EAF5] p-1"
            role="group"
            aria-labelledby="billing-cycle-label"
          >
            {(
              [
                { value: "month", label: "Monthly" },
                { value: "year", label: "Yearly" },
              ] as const
            ).map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => setBillingCycle(option.value)}
                aria-pressed={billingCycle === option.value}
                className={`rounded-lg text-sm font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] ${
                  billingCycle === option.value
                    ? "bg-white text-[#101B36] shadow-xs border border-[#E2EAF5]"
                    : "text-[#526078] hover:text-[#101B36]"
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Two prominent result cards */}
      <div className="mt-7 grid grid-cols-1 sm:grid-cols-2 gap-4" aria-live="polite">
        <div className="rounded-xl bg-[#EAF2FF] border border-[#C6DDFC] p-5 transition-colors duration-200">
          <p className="text-xs font-bold uppercase tracking-wider text-[#1264E8]">
            First Payment Commission (50%)
          </p>
          <p className="mt-2 text-3xl font-extrabold text-[#101B36] tracking-tight transition-all duration-200">
            {formatMoney(firstPaymentCommission, currency)}
          </p>
          <p className="mt-1.5 text-xs text-[#526078]">
            {billingCycle === "month"
              ? "Estimated commission from the initial monthly payment"
              : "Estimated commission from the initial annual billing cycle"}
          </p>
        </div>

        <div className="rounded-xl bg-[#F5F8FF] border border-[#E2EAF5] p-5 transition-colors duration-200">
          <p className="text-xs font-bold uppercase tracking-wider text-[#101B36]">
            Recurring Commission (20%)
          </p>
          <p className="mt-2 text-3xl font-extrabold text-[#1264E8] tracking-tight transition-all duration-200">
            {formatMoney(recurringCommission, currency)}
          </p>
          <p className="mt-1.5 text-xs text-[#526078]">
            {billingCycle === "month"
              ? "Estimated per subsequent monthly billing cycle"
              : "Estimated per subsequent annual billing cycle"}
          </p>
        </div>
      </div>

      {/* Dynamic plain-English example */}
      <p className="mt-5 text-sm text-[#101B36] bg-[#F5F8FF] border border-[#E2EAF5] rounded-xl px-4 py-3 leading-relaxed">
        If <strong className="font-bold">{safeCustomers}</strong> referred{" "}
        {safeCustomers === 1 ? "customer makes" : "customers each make"} an eligible{" "}
        {billingCycle === "month" ? "monthly" : "annual"} subscription payment of{" "}
        <strong className="font-bold">{formatMoney(eligibleAmount, currency)}</strong>, your
        estimated first-payment commission would be{" "}
        <strong className="font-bold">{formatMoney(firstPaymentCommission, currency)}</strong>.
      </p>

      {/* Compact disclaimer */}
      <p className="mt-3 text-xs text-[#526078] leading-relaxed">
        Illustrative estimate only. Actual commissions depend on eligible payments, customer
        attribution, exclusions and program terms. This calculator does not guarantee earnings.
      </p>
    </div>
  );
}
