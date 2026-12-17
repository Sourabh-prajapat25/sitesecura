"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Banknote,
  Building2,
  Calendar,
  CheckCircle2,
  Circle,
  Clock,
  Handshake,
  Landmark,
  Loader2,
  Percent,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  UserCheck,
  UserPlus,
  Users,
  Wallet,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { PartnerPayoutProfileStatusBadge } from "@/components/partner/PartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type {
  PartnerCommissionSummaryResponse,
  PartnerDashboardResponse,
  PartnerPayoutSummaryResponse,
} from "@/types";

function formatDate(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function getChecklistAction(key: string): { href: string; ctaLabel: string } {
  switch (key) {
    case "application_approved":
    case "account_activated":
      return { href: "/partner/profile", ctaLabel: "View profile" };
    case "payout_profile_submitted":
      return { href: "/partner/payout-profile", ctaLabel: "Add payout details" };
    case "payout_profile_verified":
      return { href: "/partner/payout-profile", ctaLabel: "Check status" };
    case "first_referral_submitted":
      return { href: "/partner/referrals/new", ctaLabel: "Refer a client" };
    default:
      return { href: "/partner/dashboard", ctaLabel: "Review" };
  }
}

export default function PartnerDashboardPage() {
  const [dashboard, setDashboard] = useState<PartnerDashboardResponse | null>(null);
  const [commissionSummary, setCommissionSummary] =
    useState<PartnerCommissionSummaryResponse | null>(null);
  const [payoutSummary, setPayoutSummary] = useState<PartnerPayoutSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [financialWarning, setFinancialWarning] = useState<string | null>(null);

  const loadDashboard = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      setFinancialWarning(null);
      const [dashResult, commResult, payResult] = await Promise.allSettled([
        api.getPartnerDashboard(),
        api.getPartnerCommissionSummary(),
        api.getPartnerPayoutSummary(),
      ]);
      if (dashResult.status === "rejected") {
        throw dashResult.reason;
      }
      setDashboard(dashResult.value);
      setCommissionSummary(commResult.status === "fulfilled" ? commResult.value : null);
      setPayoutSummary(payResult.status === "fulfilled" ? payResult.value : null);
      if (commResult.status === "rejected" || payResult.status === "rejected") {
        setFinancialWarning(
          "Some commission or payout summary figures could not be refreshed right now. Click Retry to update."
        );
      }
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load partner dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const metrics = dashboard?.referral_metrics ?? {
    total: 0,
    awaiting_customer_confirmation: 0,
    customer_confirmed: 0,
    under_review: 0,
    approved: 0,
    rejected: 0,
    declined: 0,
    expired: 0,
    withdrawn: 0,
    rejected_or_declined: 0,
  };
  const pendingAdminReview = metrics.customer_confirmed + metrics.under_review;

  const payoutBucketByCurrency = new Map(
    (payoutSummary?.currencies || []).map((b) => [b.currency.toUpperCase(), b])
  );
  const commissionBuckets = commissionSummary?.currencies || [];
  const allCurrencies = Array.from(
    new Set([
      ...commissionBuckets.map((c) => c.currency.toUpperCase()),
      ...(payoutSummary?.currencies || []).map((p) => p.currency.toUpperCase()),
    ])
  );

  return (
    <PartnerLayout>
      <div className="space-y-6">
        {loading ? (
          <div className="rounded-2xl bg-white border border-[#E5EDF5] p-10 flex items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-700" aria-hidden="true" />
            <span>Loading partner workspace...</span>
          </div>
        ) : errorMessage || !dashboard ? (
          <div
            role="alert"
            className="rounded-2xl bg-red-50 border border-red-200 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-sm text-red-900"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
              <p>{errorMessage || "Unable to load partner workspace."}</p>
            </div>
            <button
              type="button"
              onClick={loadDashboard}
              className="self-start sm:self-auto px-4 py-2 rounded-xl bg-red-700 hover:bg-red-800 text-xs font-semibold text-white"
            >
              Retry
            </button>
          </div>
        ) : (
          <>
            {/* Welcome Header */}
            <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 sm:p-7 shadow-sm space-y-5">
              <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                <div className="space-y-2 max-w-2xl">
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-[#EFF7FF] border border-sky-200 text-sky-800 text-xs font-semibold">
                    <Handshake className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Agency Partner Workspace</span>
                  </div>
                  <h1 className="text-2xl sm:text-3xl font-bold text-[#142238] tracking-tight">
                    {dashboard.full_name
                      ? `Welcome back, ${dashboard.full_name}`
                      : "Welcome to Your Partner Workspace"}
                  </h1>
                  <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                    Manage your client referrals, verify attributed organizations, review commission
                    ledgers, and track payout readiness for{" "}
                    <strong className="text-[#142238]">{dashboard.business_name}</strong>.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                  <button
                    type="button"
                    onClick={loadDashboard}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-[#F7FAFC] hover:bg-slate-100 text-[#142238] border border-[#E5EDF5] transition-colors"
                  >
                    <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Refresh</span>
                  </button>
                  <Link
                    href="/partner/referrals/new"
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-sky-700 hover:bg-sky-800 text-white transition-colors"
                  >
                    <UserPlus className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Refer a Client</span>
                  </Link>
                  <Link
                    href="/partner/profile"
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-[#F7FAFC] hover:bg-slate-100 text-[#142238] border border-[#E5EDF5] transition-colors"
                  >
                    <span>Partner Profile</span>
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-4 border-t border-[#E5EDF5] text-xs text-slate-600">
                {dashboard.full_name && (
                  <div className="inline-flex items-center gap-1.5">
                    <UserCheck className="w-3.5 h-3.5 text-sky-700" aria-hidden="true" />
                    <span className="font-semibold text-[#142238]">Partner Contact:</span>{" "}
                    <span>{dashboard.full_name}</span>
                  </div>
                )}
                <div>
                  <span className="font-semibold text-[#142238]">Partner Reference:</span>{" "}
                  <span className="font-mono font-bold text-sky-800">
                    {dashboard.partner_reference}
                  </span>
                </div>
                <div>
                  <span className="font-semibold text-[#142238]">Application Reference:</span>{" "}
                  <span className="font-mono font-semibold text-slate-700">
                    {dashboard.application_reference}
                  </span>
                </div>
                <div>
                  <span className="font-semibold text-[#142238]">Activated:</span>{" "}
                  <span>{formatDate(dashboard.activated_at)}</span>
                </div>
              </div>
            </section>

            {/* 4 Account Summary Cards */}
            <section
              aria-label="Partner account summary"
              className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
            >
              <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-600">Account Status</span>
                  <ShieldCheck className="w-4 h-4 text-emerald-700" aria-hidden="true" />
                </div>
                <p className="text-xl font-bold text-[#142238]">Active</p>
                <p className="text-xs text-slate-600">Partner account verified &amp; active</p>
              </div>

              <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-600">Business</span>
                  <Building2 className="w-4 h-4 text-sky-700" aria-hidden="true" />
                </div>
                <p className="text-lg font-bold text-[#142238] leading-snug break-words">
                  {dashboard.business_name}
                </p>
                <p className="text-xs font-mono text-slate-600">{dashboard.partner_reference}</p>
              </div>

              <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-600">Commission Structure</span>
                  <Percent className="w-4 h-4 text-sky-700" aria-hidden="true" />
                </div>
                <p className="text-xl font-bold text-[#142238]">
                  {dashboard.commission_structure.first_eligible_payment_percent}% /{" "}
                  {dashboard.commission_structure.recurring_eligible_payment_percent}%
                </p>
                <p className="text-xs text-slate-600">First eligible / recurring payments</p>
              </div>

              <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-600">Payout Profile</span>
                  <Landmark className="w-4 h-4 text-sky-700" aria-hidden="true" />
                </div>
                <div className="pt-0.5">
                  <PartnerPayoutProfileStatusBadge
                    status={payoutSummary?.payout_profile_status || "not_submitted"}
                  />
                </div>
                <p className="text-xs text-slate-600">
                  {payoutSummary?.payout_profile_status === "verified"
                    ? "Verified for manual payout review"
                    : "Manual finance review required before payouts"}
                </p>
              </div>
            </section>

            {/* Referral Pipeline Summary */}
            <section aria-label="Client referral overview" className="space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-[#142238]">Client Referral Pipeline</h2>
                  <p className="text-xs text-slate-600">
                    Live summary of client introductions, customer confirmations, and verified attributions.
                  </p>
                </div>
                <Link
                  href="/partner/referrals"
                  className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:text-sky-800"
                >
                  <span>View all referrals</span>
                  <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                </Link>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-600">Total Referrals</span>
                    <Users className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  </div>
                  <p className="text-2xl font-bold text-[#142238]">{metrics.total}</p>
                  <p className="text-xs text-slate-600">Submitted introductions</p>
                </div>

                <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-600">
                      Pending Customer Confirmations
                    </span>
                    <Clock className="w-4 h-4 text-amber-700" aria-hidden="true" />
                  </div>
                  <p className="text-2xl font-bold text-[#142238]">
                    {metrics.awaiting_customer_confirmation}
                  </p>
                  <p className="text-xs text-slate-600">Awaiting client email confirmation</p>
                </div>

                <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-600">
                      Awaiting Admin Review
                    </span>
                    <ShieldCheck className="w-4 h-4 text-indigo-700" aria-hidden="true" />
                  </div>
                  <p className="text-2xl font-bold text-[#142238]">{pendingAdminReview}</p>
                  <p className="text-xs text-slate-600">Customer confirmed &amp; in review</p>
                </div>

                <div className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-slate-600">
                      Approved Attributions
                    </span>
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" aria-hidden="true" />
                  </div>
                  <p className="text-2xl font-bold text-[#142238]">{metrics.approved}</p>
                  <p className="text-xs text-slate-600">
                    {metrics.rejected_or_declined > 0
                      ? `${metrics.rejected_or_declined} declined / not approved`
                      : "Verified client organizations"}
                  </p>
                </div>
              </div>

              {metrics.total === 0 && (
                <div className="rounded-2xl bg-[#EFF7FF] border border-sky-200 p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1 max-w-xl">
                    <h3 className="text-sm font-bold text-[#142238]">
                      Start building your partner network
                    </h3>
                    <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                      Introduce businesses or website owners to SiteSecura. We email a single-use
                      confirmation link to your client and establish attribution once verified.
                    </p>
                  </div>
                  <Link
                    href="/partner/referrals/new"
                    className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold transition-colors shrink-0"
                  >
                    <UserPlus className="w-4 h-4" aria-hidden="true" />
                    <span>Refer Your First Client</span>
                  </Link>
                </div>
              )}
            </section>

            {/* Commissions & Payout Status Overview (Strictly Separated by Currency) */}
            <section aria-label="Commissions and payout overview" className="space-y-4">
              {financialWarning && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900 flex items-center justify-between gap-3">
                  <span>{financialWarning}</span>
                  <button
                    type="button"
                    onClick={loadDashboard}
                    className="font-semibold underline shrink-0"
                  >
                    Retry
                  </button>
                </div>
              )}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-[#142238]">
                    Commissions &amp; Current Payout Status
                  </h2>
                  <p className="text-xs text-slate-600">
                    Calculated strictly per billing currency from eligible customer subscription
                    payments — never from referral submission alone.
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs font-semibold">
                  <Link
                    href="/partner/commissions"
                    className="inline-flex items-center gap-1 text-sky-700 hover:text-sky-800"
                  >
                    <Wallet className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Commissions</span>
                  </Link>
                  <Link
                    href="/partner/payouts"
                    className="inline-flex items-center gap-1 text-sky-700 hover:text-sky-800"
                  >
                    <Banknote className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Payouts</span>
                  </Link>
                </div>
              </div>

              {allCurrencies.length === 0 ? (
                <div className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div className="space-y-1.5">
                    <p className="text-sm font-bold text-[#142238]">
                      No Recorded Commissions or Payouts Yet
                    </p>
                    <p className="text-xs text-slate-600 leading-relaxed max-w-2xl">
                      Eligible, on-hold, and paid totals appear per billing currency (INR or USD) once
                      an attributed customer completes an eligible paid subscription transaction.
                    </p>
                    {(payoutSummary?.hold_policy_notice || payoutSummary?.threshold_notice) && (
                      <p className="text-xs text-slate-600 leading-relaxed max-w-2xl">
                        {[payoutSummary?.hold_policy_notice, payoutSummary?.threshold_notice]
                          .filter(Boolean)
                          .join(" ")}
                      </p>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 shrink-0 text-xs">
                    <span className="px-3 py-1.5 rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] font-semibold text-slate-700">
                      Current Payout Status:{" "}
                      {payoutSummary?.payout_profile_status === "verified"
                        ? "Ready for batching when eligible"
                        : "Payout profile setup / verification pending"}
                    </span>
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  {allCurrencies.map((currCode) => {
                    const comm = commissionBuckets.find(
                      (b) => b.currency.toUpperCase() === currCode
                    );
                    const pay = payoutBucketByCurrency.get(currCode);
                    const zeroCurrency = currCode === "INR" ? "₹0.00" : "$0.00";
                    const heldOrPendingMinor = (comm?.held_minor || 0) + (comm?.pending_minor || 0);
                    const heldOrPendingDisplay =
                      comm?.held_minor && comm?.held_display
                        ? comm.held_display
                        : comm?.pending_display || zeroCurrency;
                    const eligibleDisplay = comm?.eligible_display || zeroCurrency;
                    const netRecordedDisplay = comm?.net_recorded_display || zeroCurrency;
                    const paidDisplay = pay?.paid_total_display || zeroCurrency;
                    const thresholdDisplay =
                      comm?.minimum_threshold_display ||
                      (currCode === "INR"
                        ? payoutSummary?.minimum_threshold_inr_display
                        : currCode === "USD"
                        ? payoutSummary?.minimum_threshold_usd_display
                        : null);
                    const meetsThreshold = comm?.meets_minimum_threshold ?? false;
                    const processingOrPending =
                      (pay?.pending_review_minor || 0) +
                      (pay?.approved_minor || 0) +
                      (pay?.processing_minor || 0);
                    return (
                      <div
                        key={currCode}
                        className="rounded-2xl bg-white border border-[#E5EDF5] p-5 shadow-sm space-y-4"
                      >
                        <div className="flex items-center justify-between gap-2 border-b border-[#E5EDF5] pb-3">
                          <div className="flex items-center gap-2">
                            <span className="px-2.5 py-1 rounded-lg bg-[#EFF7FF] text-sky-800 border border-sky-200 text-xs font-bold uppercase">
                              {currCode}
                            </span>
                            <h3 className="text-sm font-bold text-[#142238]">
                              {currCode} Ledger &amp; Payout Status
                            </h3>
                          </div>
                          <span className="text-xs text-slate-600">
                            {pay?.last_paid_at
                              ? `Last paid ${formatDate(pay.last_paid_at)}`
                              : processingOrPending > 0
                              ? "Settlement in review / processing"
                              : "No payout batch paid yet"}
                          </span>
                        </div>
                        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                          <div className="rounded-xl bg-amber-50/70 border border-amber-200 p-3">
                            <p className="font-semibold text-amber-800">
                              On Hold{commissionSummary?.hold_days_configured ? ` (${commissionSummary.hold_days_configured}d)` : ""}
                            </p>
                            <p className="mt-1 text-base font-bold text-amber-900">
                              {heldOrPendingMinor > 0 ? heldOrPendingDisplay : zeroCurrency}
                            </p>
                          </div>
                          <div className="rounded-xl bg-sky-50/70 border border-sky-200 p-3">
                            <p className="font-semibold text-sky-800">Eligible Balance</p>
                            <p className="mt-1 text-base font-bold text-sky-900">
                              {eligibleDisplay}
                            </p>
                          </div>
                          <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3">
                            <p className="font-semibold text-slate-600">Net Recorded</p>
                            <p className="mt-1 text-base font-bold text-[#142238]">
                              {netRecordedDisplay}
                            </p>
                          </div>
                          <div className="rounded-xl bg-emerald-50/70 border border-emerald-200 p-3">
                            <p className="font-semibold text-emerald-800">Paid Out</p>
                            <p className="mt-1 text-base font-bold text-emerald-900">
                              {paidDisplay}
                            </p>
                          </div>
                        </div>
                        {thresholdDisplay && (
                          <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] px-3 py-2 text-xs text-slate-700 flex flex-wrap items-center justify-between gap-2">
                            <span>
                              Minimum {currCode} payout threshold: <strong>{thresholdDisplay}</strong>
                            </span>
                            <span className={meetsThreshold ? "font-semibold text-emerald-700" : "text-slate-600"}>
                              {meetsThreshold
                                ? `Minimum ${currCode} payout threshold met`
                                : comm?.remaining_to_threshold_display
                                ? `${comm.remaining_to_threshold_display} remaining to reach ${thresholdDisplay}`
                                : `Your eligible ${currCode} balance must reach ${thresholdDisplay} before payout`}
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            {/* Onboarding Checklist & Quick Actions */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Checklist */}
              <section className="lg:col-span-6 rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <div>
                  <h2 className="text-base font-bold text-[#142238]">
                    Partner Onboarding Checklist
                  </h2>
                  <p className="text-xs text-slate-600 mt-1">
                    Verified steps reflected from your live partner workspace state.
                  </p>
                </div>

                <ul className="space-y-3">
                  {dashboard.onboarding_checklist.map((item) => {
                    const action = getChecklistAction(item.key);
                    const isActionRequired =
                      !item.completed &&
                      (item.key === "payout_profile_submitted" ||
                        item.key === "first_referral_submitted");
                    const badgeText = item.completed
                      ? "Completed"
                      : isActionRequired
                      ? "Action required"
                      : "Pending";
                    const badgeClass = item.completed
                      ? "bg-emerald-100 text-emerald-800 border-emerald-200"
                      : isActionRequired
                      ? "bg-amber-100 text-amber-800 border-amber-200"
                      : "bg-slate-100 text-slate-700 border-slate-200";

                    return (
                      <li
                        key={item.key}
                        className={`rounded-xl border p-3.5 flex items-start justify-between gap-3 ${
                          item.completed
                            ? "bg-emerald-50/60 border-emerald-200"
                            : "bg-[#F7FAFC] border-[#E5EDF5]"
                        }`}
                      >
                        <div className="flex items-start gap-3 min-w-0">
                          {item.completed ? (
                            <CheckCircle2
                              className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5"
                              aria-hidden="true"
                            />
                          ) : (
                            <Circle
                              className="w-5 h-5 text-slate-500 shrink-0 mt-0.5"
                              aria-hidden="true"
                            />
                          )}
                          <div className="space-y-0.5 min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <p className="text-sm font-semibold text-[#142238]">{item.label}</p>
                              <span
                                className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold border ${badgeClass}`}
                              >
                                {badgeText}
                              </span>
                            </div>
                            <p className="text-xs text-slate-600 leading-relaxed">{item.detail}</p>
                          </div>
                        </div>
                        <Link
                          href={action.href}
                          className="shrink-0 text-xs font-semibold text-sky-700 hover:text-sky-900 whitespace-nowrap mt-0.5"
                        >
                          {action.ctaLabel} &rarr;
                        </Link>
                      </li>
                    );
                  })}
                </ul>

                <div className="rounded-xl bg-[#EFF7FF] border border-sky-200 p-4 text-xs text-slate-700 leading-relaxed space-y-1">
                  <p className="font-semibold text-sky-900">Commission Terms Note</p>
                  <p>{dashboard.commission_structure.duration_note}</p>
                  <p>{dashboard.commission_structure.eligibility_note}</p>
                  <p className="pt-1">
                    <Link
                      href="/partners/terms"
                      className="font-semibold text-sky-800 underline underline-offset-2 hover:text-sky-950"
                    >
                      Review Agency Partner Program Terms &amp; Conditions
                    </Link>
                  </p>
                </div>
              </section>

              {/* Workspace Quick Actions & Program Help */}
              <section className="lg:col-span-6 rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-sky-700 shrink-0" aria-hidden="true" />
                  <h2 className="text-base font-bold text-[#142238]">
                    Partner Workspace Actions &amp; Support
                  </h2>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Manage your client referrals, payout verification details, commissions, and
                  settlements from your partner portal.
                </p>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Link
                    href="/partner/referrals/new"
                    className="rounded-xl bg-[#F7FAFC] hover:bg-[#EFF7FF] border border-[#E5EDF5] hover:border-sky-300 p-4 transition-colors block"
                  >
                    <p className="text-sm font-semibold text-[#142238]">Refer a Client</p>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                      Submit a client referral for customer email confirmation and admin attribution
                      review.
                    </p>
                  </Link>
                  <Link
                    href="/partner/payout-profile"
                    className="rounded-xl bg-[#F7FAFC] hover:bg-[#EFF7FF] border border-[#E5EDF5] hover:border-sky-300 p-4 transition-colors block"
                  >
                    <p className="text-sm font-semibold text-[#142238]">Payout Profile</p>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                      Submit and maintain encrypted Bank Transfer or UPI payout instructions for
                      verification.
                    </p>
                  </Link>
                  <Link
                    href="/partner/commissions"
                    className="rounded-xl bg-[#F7FAFC] hover:bg-[#EFF7FF] border border-[#E5EDF5] hover:border-sky-300 p-4 transition-colors block"
                  >
                    <p className="text-sm font-semibold text-[#142238]">Commissions Ledger</p>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                      Inspect eligible 50% first-payment and 20% recurring commissions separated by
                      currency.
                    </p>
                  </Link>
                  <Link
                    href="/partner/payouts"
                    className="rounded-xl bg-[#F7FAFC] hover:bg-[#EFF7FF] border border-[#E5EDF5] hover:border-sky-300 p-4 transition-colors block"
                  >
                    <p className="text-sm font-semibold text-[#142238]">Monthly Payouts</p>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                      Track manual monthly settlement batches, approvals, and transfer references.
                    </p>
                  </Link>
                </div>

                <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
                  <span>Need help with attribution or payouts?</span>
                  <div className="flex flex-wrap items-center gap-4 font-semibold">
                    <Link href="/partners/terms" className="text-sky-700 hover:text-sky-900">
                      Partner Terms
                    </Link>
                    <Link href="/partners#partner-faq" className="text-sky-700 hover:text-sky-900">
                      Partner FAQ
                    </Link>
                    <a
                      href="mailto:support@sitesecura.com"
                      className="text-sky-700 hover:text-sky-900"
                    >
                      support@sitesecura.com
                    </a>
                  </div>
                </div>
              </section>
            </div>
          </>
        )}
      </div>
    </PartnerLayout>
  );
}
