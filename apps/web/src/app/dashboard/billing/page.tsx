"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  Calendar,
  Check,
  Clock,
  CreditCard,
  ExternalLink,
  Globe,
  Loader2,
  Radar,
  Receipt,
  RefreshCw,
  Sparkles,
  Users,
  XCircle,
} from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import { api } from "@/lib/api";
import { getPricingPlans } from "@/lib/constants";
import {
  formatAmountFromMinorUnits,
  formatProviderDisplayName,
  initiatePaidCheckout,
  isTrustedBillingPortalUrl,
} from "@/lib/checkout";
import { normalizeCurrencyParam, readPreferredCurrency, savePreferredCurrency } from "@/lib/currency";
import { canAccessMonitoring } from "@/lib/entitlements";
import { canManageBilling } from "@/lib/permissions";
import { getMaxAdditionalTeamSeats } from "@/lib/team";
import { RazorpayCheckoutModal } from "@/components/pricing/RazorpayCheckoutModal";
import { useAuth } from "@/components/auth/AuthProvider";
import type {
  CheckoutSessionResponse,
  PaymentTransactionItem,
  SubscriptionInfo,
} from "@/types";

const TIER_ORDER: Record<string, number> = {
  free: 0,
  basic: 1,
  pro: 2,
  agency: 3,
  admin: 4,
};

export default function BillingPage() {
  const router = useRouter();
  const { user, profile, membershipRole, isAuthenticated, loading: authLoading, refreshProfile } = useAuth();

  const [billing, setBilling] = useState<SubscriptionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [billingError, setBillingError] = useState<string | null>(null);

  const [actionLoading, setActionLoading] = useState<string | null>(null);
  const actionInFlightRef = useRef<boolean>(false);
  const [currency, setCurrency] = useState<"inr" | "usd">(() => readPreferredCurrency() || "inr");
  const [billingInterval, setBillingInterval] = useState<"month" | "year">("month");

  const [history, setHistory] = useState<PaymentTransactionItem[]>([]);
  const [historyLoading, setHistoryLoading] = useState(true);
  const [historyError, setHistoryError] = useState<string | null>(null);

  const [razorpayData, setRazorpayData] = useState<CheckoutSessionResponse | null>(null);
  const [isRazorpayModalOpen, setIsRazorpayModalOpen] = useState(false);

  const [isCancelModalOpen, setIsCancelModalOpen] = useState(false);
  const [cancelAtPeriodEnd, setCancelAtPeriodEnd] = useState(true);
  const [cancelLoading, setCancelLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  const loadBilling = useCallback(async () => {
    setLoading(true);
    setBillingError(null);
    try {
      const data = await api.getBilling();
      setBilling(data);
      if (data.currency === "usd") setCurrency("usd");
      else setCurrency("inr");
    } catch (err: unknown) {
      setBillingError(
        err instanceof Error && err.message
          ? err.message
          : "Unable to retrieve billing status. Please check your connection."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  const loadHistory = useCallback(async () => {
    setHistoryLoading(true);
    setHistoryError(null);
    try {
      const res = await api.getPaymentHistory(20, 0);
      setHistory(res.items || []);
    } catch (err: unknown) {
      setHistoryError(
        err instanceof Error && err.message ? err.message : "Unable to load payment history."
      );
    } finally {
      setHistoryLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      void loadBilling();
      void loadHistory();
    }
  }, [authLoading, isAuthenticated, loadBilling, loadHistory]);

  useEffect(() => {
    if (!isCancelModalOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !cancelLoading) setIsCancelModalOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isCancelModalOpen, cancelLoading]);

  const pricingPlans = getPricingPlans(currency);
  const currencySymbol = currency === "inr" ? "₹" : "$";
  const amountLocale = currency === "inr" ? "en-IN" : "en-US";

  // All authenticated workspace members (owner, admin, member, viewer) may use shared billing operations.
  const canManageWorkspaceBilling = canManageBilling(profile, membershipRole);

  const handleUpgrade = async (planId: string) => {
    if (!canManageWorkspaceBilling || actionInFlightRef.current || actionLoading !== null) return;
    actionInFlightRef.current = true;
    setActionLoading(planId);
    setStatusMessage(null);
    try {
      const result = await initiatePaidCheckout({
        planId,
        interval: billingInterval,
        currency,
        createSession: (p, i, c) => api.createCheckoutSession(p, i, c),
      });
      if (result.kind === "razorpay" && result.response) {
        setRazorpayData(result.response);
        setIsRazorpayModalOpen(true);
      }
    } catch (err: unknown) {
      setStatusMessage({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to start checkout.",
      });
      setActionLoading(null);
      actionInFlightRef.current = false;
    }
  };

  const handleManageBilling = async () => {
    if (!canManageWorkspaceBilling || actionInFlightRef.current || actionLoading !== null) return;
    actionInFlightRef.current = true;
    setActionLoading("portal");
    try {
      const res = await api.createCustomerPortal();
      if (res.portal_url) {
        if (!isTrustedBillingPortalUrl(res.portal_url)) {
          throw new Error("Untrusted billing portal URL returned by server.");
        }
        window.location.assign(res.portal_url);
      } else {
        throw new Error("Billing portal URL is unavailable for your current subscription.");
      }
    } catch (err: unknown) {
      setStatusMessage({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to open customer portal.",
      });
      setActionLoading(null);
      actionInFlightRef.current = false;
    }
  };

  const handleConfirmCancel = async () => {
    if (!canManageWorkspaceBilling) return;
    setCancelLoading(true);
    try {
      const res = await api.cancelSubscription(cancelAtPeriodEnd);
      setStatusMessage({ type: "success", text: res.message });
      setIsCancelModalOpen(false);
      await Promise.all([loadBilling(), loadHistory(), refreshProfile()]);
    } catch (err: unknown) {
      setStatusMessage({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to cancel subscription.",
      });
    } finally {
      setCancelLoading(false);
    }
  };

  const planName = (billing?.plan || "free").toLowerCase();
  const currentTier = TIER_ORDER[planName] ?? 0;
  const isPaid =
    planName !== "free" &&
    billing?.status !== "canceled" &&
    billing?.status !== "expired";
  const isRazorpay = billing?.provider === "razorpay";
  const isStripeLegacy = billing?.provider === "stripe";
  const isCurrencyLockedByActiveSub = Boolean(isPaid && normalizeCurrencyParam(billing?.currency));
  const isScheduledCancel = Boolean(billing?.cancel_at_period_end);

  const monitoringEntitled = canAccessMonitoring(planName);
  const additionalSeats = getMaxAdditionalTeamSeats(planName);

  const formatDateTime = (dateStr?: string | null) => {
    if (!dateStr) return "Not recorded";
    const d = new Date(dateStr);
    if (Number.isNaN(d.getTime())) return "Not recorded";
    return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
  };

  const handleCurrencyToggle = (nextCurrency: "inr" | "usd") => {
    if (isCurrencyLockedByActiveSub) return;
    setCurrency(nextCurrency);
    savePreferredCurrency(nextCurrency);
  };

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        {/* Header */}
        <section
          aria-labelledby="billing-page-title"
          className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
        >
          <div className="space-y-1.5 min-w-0">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1
                id="billing-page-title"
                className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
              >
                Subscription &amp; Billing
              </h1>
              <span className="inline-flex items-center px-2.5 py-1 rounded-full border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-xs font-bold uppercase text-[var(--dashboard-cyan)]">
                {billing?.plan || "free"}
              </span>
            </div>
            <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
              Review your active plan, resource quotas, billing provider routing, and payment history.
            </p>
          </div>

          <button
            type="button"
            onClick={() => {
              void loadBilling();
              void loadHistory();
            }}
            disabled={loading || historyLoading}
            className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] cursor-pointer self-start xl:self-auto"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>Refresh Billing</span>
          </button>
        </section>

        {!authLoading && profile && !canManageWorkspaceBilling && (
          <div className="rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] px-4 py-3 text-xs text-[var(--dashboard-text-secondary)]">
            A valid workspace membership is required to manage or inspect organization billing.
          </div>
        )}

        {statusMessage && (
          <div
            role="status"
            className={`p-4 rounded-xl border flex items-center justify-between text-xs font-medium ${
              statusMessage.type === "success"
                ? "border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)]"
                : "border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)]"
            }`}
          >
            <span>{statusMessage.text}</span>
            <button
              type="button"
              onClick={() => setStatusMessage(null)}
              aria-label="Dismiss status message"
              className="underline ml-4 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
        )}

        {billingError && (
          <div className="p-4 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] text-xs flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{billingError}</span>
            </div>
            <button
              type="button"
              onClick={() => {
                void loadBilling();
                void loadHistory();
              }}
              className="inline-flex items-center gap-1.5 h-8 px-3 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Retry</span>
            </button>
          </div>
        )}

        {/* Current Plan Card */}
        <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-6 sm:p-7 shadow-[var(--dashboard-shadow-sm)] flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-bold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                Current Subscription
              </span>
              <span
                className={`px-2.5 py-0.5 rounded-full border text-xs font-semibold capitalize ${
                  billing?.status === "active"
                    ? "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]"
                    : billing?.status === "past_due"
                      ? "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
                      : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]"
                }`}
              >
                {billing?.status || "Active"}
              </span>
              {isPaid && billing?.provider && billing.provider !== "none" && (
                <span className="px-2.5 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-secondary)]">
                  Via{" "}
                  {isRazorpay
                    ? "Razorpay (INR)"
                    : billing.provider === "dodo"
                      ? "Dodo Payments (USD)"
                      : billing.provider === "stripe"
                        ? "Stripe (USD)"
                        : formatProviderDisplayName(billing.provider)}
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-baseline gap-2">
              <h2 className="text-2xl font-bold text-[var(--dashboard-text-primary)] capitalize">
                {billing?.plan || "Free"} Tier
              </h2>
              {isPaid && billing?.amount_cents ? (
                <span className="text-sm font-semibold text-[var(--dashboard-text-secondary)]">
                  ({billing.currency === "inr" ? "₹" : "$"}
                  {(billing.amount_cents / 100).toLocaleString(billing.currency === "inr" ? "en-IN" : "en-US")} /{" "}
                  {billing.billing_interval || "month"})
                </span>
              ) : null}
            </div>

            {billing?.current_period_end && isPaid && (
              <p className="text-xs text-[var(--dashboard-text-secondary)] flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                <span>
                  {isScheduledCancel ? "Paid access active until: " : "Current period ends: "}
                  <strong className="font-semibold text-[var(--dashboard-text-primary)]">
                    {formatDateTime(billing.current_period_end)}
                  </strong>
                </span>
              </p>
            )}

            {isScheduledCancel && (
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-xs text-[var(--dashboard-warning)] font-medium">
                <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                <span>
                  Cancellation scheduled; access continues through {formatDateTime(billing?.current_period_end)}.
                </span>
              </div>
            )}
          </div>

          {canManageWorkspaceBilling && (
            <div className="flex flex-wrap items-center gap-2.5 w-full md:w-auto">
              {!isPaid && (
                <a
                  href="#upgrade-plans-grid"
                  className="min-h-[42px] w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white font-semibold text-xs transition-colors"
                >
                  <Sparkles className="w-4 h-4" aria-hidden="true" />
                  <span>Upgrade Plan</span>
                </a>
              )}

              {isPaid && !isScheduledCancel && (
                <button
                  type="button"
                  onClick={() => setIsCancelModalOpen(true)}
                  className="min-h-[42px] w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] font-semibold text-xs cursor-pointer"
                >
                  <XCircle className="w-4 h-4" aria-hidden="true" />
                  <span>Cancel Subscription</span>
                </button>
              )}

              {isPaid && isScheduledCancel && (
                <div className="min-h-[42px] inline-flex items-center gap-1.5 px-3.5 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] text-xs font-semibold">
                  <Clock className="w-4 h-4" aria-hidden="true" />
                  <span>Cancellation Scheduled</span>
                </div>
              )}

              {isPaid && !isRazorpay && billing?.provider && billing.provider !== "none" && (
                <button
                  type="button"
                  onClick={() => void handleManageBilling()}
                  disabled={actionLoading !== null}
                  className="min-h-[42px] w-full sm:w-auto inline-flex items-center justify-center gap-2 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-[var(--dashboard-text-primary)] font-semibold text-xs cursor-pointer disabled:opacity-50"
                >
                  <CreditCard className="w-4 h-4 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                  <span>
                    {actionLoading === "portal"
                      ? "Opening..."
                      : isStripeLegacy
                        ? "Stripe Billing Portal"
                        : "Manage Billing Portal"}
                  </span>
                </button>
              )}
            </div>
          )}
        </section>

        {/* Real Quota & Entitlements Row */}
        <section aria-label="Plan usage and limits" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <DashboardMetricCard
            title="Websites Quota"
            value={billing?.used_websites ?? 0}
            denominator={`/ ${billing?.max_websites ?? 1}`}
            statusLabel={
              (billing?.used_websites ?? 0) >= (billing?.max_websites ?? 1) ? "At limit" : "Available"
            }
            statusTone={
              (billing?.used_websites ?? 0) >= (billing?.max_websites ?? 1) ? "warning" : "success"
            }
            subtitle="Registered domains in workspace"
            icon={Globe}
            iconTone="primary"
            loading={loading}
          />

          <DashboardMetricCard
            title="Monthly Scans"
            value={billing?.used_scans ?? 0}
            denominator={`/ ${billing?.max_scans_per_month ?? 10}`}
            statusLabel="UTC billing cycle"
            statusTone="info"
            subtitle="Scans executed this month"
            icon={Radar}
            iconTone="primary"
            loading={loading}
          />

          <DashboardMetricCard
            title="Continuous Monitoring"
            value={monitoringEntitled ? "Enabled" : "Locked"}
            statusLabel={
              planName === "pro" || planName === "agency" || planName === "admin"
                ? "Daily / Weekly"
                : planName === "basic"
                  ? "Weekly"
                  : "Upgrade required"
            }
            statusTone={monitoringEntitled ? "success" : "warning"}
            subtitle="Automated recurring checks"
            icon={Activity}
            iconTone={monitoringEntitled ? "success" : "warning"}
            loading={loading}
          />

          <DashboardMetricCard
            title="Team Seats Included"
            value={planName === "admin" ? "Unlimited" : additionalSeats + 1}
            statusLabel={additionalSeats > 0 || planName === "admin" ? "Multi-user" : "Single seat"}
            statusTone={additionalSeats > 0 || planName === "admin" ? "info" : "neutral"}
            subtitle={additionalSeats > 0 ? `Owner + ${additionalSeats} invited seats` : "Owner only"}
            icon={Users}
            iconTone="primary"
            loading={loading}
          />
        </section>

        {/* Upgrade Plans Grid */}
        <section id="upgrade-plans-grid" className="space-y-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-bold text-[var(--dashboard-text-primary)]">Subscription Plans</h2>
              <p className="text-xs text-[var(--dashboard-text-secondary)]">
                {isCurrencyLockedByActiveSub
                  ? `Active subscriptions remain billed in ${(billing?.currency || currency).toUpperCase()} (${formatProviderDisplayName(billing?.provider)}).`
                  : "INR subscriptions route through Razorpay; USD subscriptions route through Dodo Payments."}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="p-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] inline-flex items-center text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => handleCurrencyToggle("inr")}
                  disabled={isCurrencyLockedByActiveSub && currency !== "inr"}
                  className={`min-h-[36px] px-3 rounded-full cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
                    currency === "inr"
                      ? "bg-[var(--dashboard-primary)] text-white"
                      : "text-[var(--dashboard-text-secondary)]"
                  }`}
                >
                  ₹ INR
                </button>
                <button
                  type="button"
                  onClick={() => handleCurrencyToggle("usd")}
                  disabled={isCurrencyLockedByActiveSub && currency !== "usd"}
                  className={`min-h-[36px] px-3 rounded-full cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed ${
                    currency === "usd"
                      ? "bg-[var(--dashboard-primary)] text-white"
                      : "text-[var(--dashboard-text-secondary)]"
                  }`}
                >
                  $ USD
                </button>
              </div>

              <div className="p-1 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] inline-flex items-center text-xs font-semibold">
                <button
                  type="button"
                  onClick={() => setBillingInterval("month")}
                  className={`min-h-[36px] px-3 rounded-full cursor-pointer ${
                    billingInterval === "month"
                      ? "bg-[var(--dashboard-primary)] text-white"
                      : "text-[var(--dashboard-text-secondary)]"
                  }`}
                >
                  Monthly
                </button>
                <button
                  type="button"
                  onClick={() => setBillingInterval("year")}
                  className={`min-h-[36px] px-3 rounded-full cursor-pointer inline-flex items-center gap-1 ${
                    billingInterval === "year"
                      ? "bg-[var(--dashboard-primary)] text-white"
                      : "text-[var(--dashboard-text-secondary)]"
                  }`}
                >
                  <span>Yearly</span>
                  <span className="text-[10px] px-1.5 rounded-full bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] font-bold">
                    -17%
                  </span>
                </button>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
            {pricingPlans.map((p) => {
              const planTier = TIER_ORDER[p.id] ?? 0;
              const isCurrent = currentTier === planTier && planName === p.id;
              const isLowerTier = planTier < currentTier;
              const isYearly = billingInterval === "year";
              const priceDisplay =
                p.id === "free"
                  ? `${currencySymbol}0`
                  : isYearly
                    ? `${currencySymbol}${p.yearlyAnnualTotal.toLocaleString(amountLocale)}`
                    : `${currencySymbol}${p.monthlyPrice.toLocaleString(amountLocale)}`;
              const intervalText = p.id === "free" ? "forever" : isYearly ? "/year" : "/month";

              return (
                <div
                  key={p.id}
                  className={`rounded-2xl p-6 border flex flex-col justify-between bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] ${
                    isCurrent
                      ? "border-[var(--dashboard-cyan)] ring-2 ring-[var(--dashboard-focus-ring)]"
                      : "border-[var(--dashboard-border)]"
                  }`}
                >
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="font-bold text-[var(--dashboard-text-primary)] text-base">{p.name}</h3>
                      {isCurrent && (
                        <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)]">
                          Active Plan
                        </span>
                      )}
                    </div>

                    <div className="pb-3 border-b border-[var(--dashboard-border-subtle)]">
                      <span className="text-3xl font-extrabold text-[var(--dashboard-text-primary)] tabular-nums">
                        {priceDisplay}
                      </span>
                      <span className="text-xs text-[var(--dashboard-text-muted)] ml-1">{intervalText}</span>
                    </div>

                    <ul className="space-y-2 text-xs text-[var(--dashboard-text-secondary)]">
                      {p.features.slice(0, 6).map((f, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <Check className="w-3.5 h-3.5 text-[var(--dashboard-success)] shrink-0 mt-0.5" aria-hidden="true" />
                          <span>{f}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="pt-6">
                    {isCurrent ? (
                      <button
                        type="button"
                        disabled
                        className="w-full h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-muted)]"
                      >
                        Current Plan
                      </button>
                    ) : isLowerTier ? (
                      <button
                        type="button"
                        disabled
                        className="w-full h-10 rounded-xl border border-dashed border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-medium text-[var(--dashboard-text-muted)]"
                      >
                        Included in {billing?.plan?.toUpperCase()}
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() => void handleUpgrade(p.id)}
                        disabled={!canManageWorkspaceBilling || actionLoading !== null}
                        aria-busy={actionLoading === p.id}
                        className="w-full h-10 px-3 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white font-semibold text-xs transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
                      >
                        {!canManageWorkspaceBilling
                          ? "Membership Required"
                          : actionLoading === p.id
                            ? currency === "inr"
                              ? "Opening Razorpay..."
                              : "Redirecting to Dodo..."
                            : `Upgrade to ${p.name}`}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Payment History & Receipts */}
        <section className="space-y-4 pt-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold text-[var(--dashboard-text-primary)] flex items-center gap-2">
                <Receipt className="w-5 h-5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                <span>Payment History &amp; Receipts</span>
              </h2>
              <p className="text-xs text-[var(--dashboard-text-secondary)]">
                Verified transactions and invoice links associated with your organization.
              </p>
            </div>
            <button
              type="button"
              onClick={() => void loadHistory()}
              disabled={historyLoading}
              className="inline-flex items-center gap-1.5 min-h-[36px] px-2.5 rounded-lg text-xs font-semibold text-[var(--dashboard-cyan)] hover:bg-[var(--dashboard-card-hover)] hover:underline cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${historyLoading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Refresh History</span>
            </button>
          </div>

          {historyError && (
            <div className="p-3.5 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)] flex items-center justify-between">
              <span>{historyError}</span>
              <button type="button" onClick={() => void loadHistory()} className="underline font-bold ml-2 cursor-pointer">
                Retry
              </button>
            </div>
          )}

          {historyLoading ? (
            <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-8 text-center space-y-2">
              <Loader2 className="w-5 h-5 animate-spin text-[var(--dashboard-cyan)] mx-auto" aria-hidden="true" />
              <p className="text-xs text-[var(--dashboard-text-secondary)]">Loading payment records...</p>
            </div>
          ) : history.length === 0 ? (
            <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-8 text-center space-y-2">
              <Receipt className="w-7 h-7 text-[var(--dashboard-text-muted)] mx-auto" aria-hidden="true" />
              <p className="text-sm font-semibold text-[var(--dashboard-text-primary)]">No payment transactions recorded</p>
              <p className="text-xs text-[var(--dashboard-text-secondary)] max-w-md mx-auto">
                Completed subscription charges and downloadable receipts will appear here.
              </p>
            </div>
          ) : (
            <div className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] overflow-hidden shadow-[var(--dashboard-shadow-sm)]">
              <div className="hidden lg:block overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[var(--dashboard-card-elevated)] border-b border-[var(--dashboard-border)] text-[var(--dashboard-text-muted)] font-semibold uppercase tracking-wider text-[11px]">
                    <tr>
                      <th className="py-3 px-4">Date</th>
                      <th className="py-3 px-4">Description</th>
                      <th className="py-3 px-4">Amount</th>
                      <th className="py-3 px-4">Provider</th>
                      <th className="py-3 px-4">Reference</th>
                      <th className="py-3 px-4">Status</th>
                      <th className="py-3 px-4 text-right">Receipt</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--dashboard-border-subtle)]">
                    {history.map((tx) => {
                      const totalMinor = tx.gross_amount_minor ?? tx.amount;
                      const amountFormatted =
                        formatAmountFromMinorUnits(totalMinor, tx.currency) ??
                        `${tx.currency?.toLowerCase() === "inr" ? "₹" : "$"}${(totalMinor / 100).toLocaleString()}`;
                      const receiptUrl = tx.invoice_url || tx.receipt_url;
                      return (
                        <tr key={tx.id} className="hover:bg-[var(--dashboard-card-hover)] transition-colors">
                          <td className="py-3.5 px-4 text-[var(--dashboard-text-secondary)] whitespace-nowrap">
                            {formatDateTime(tx.created_at)}
                          </td>
                          <td className="py-3.5 px-4 font-semibold text-[var(--dashboard-text-primary)] capitalize">
                            {tx.plan ? `${tx.plan} Tier` : "Subscription Charge"} ({tx.billing_interval || "Monthly"})
                          </td>
                          <td className="py-3.5 px-4 font-mono font-semibold text-[var(--dashboard-text-primary)] whitespace-nowrap">
                            {amountFormatted}
                          </td>
                          <td className="py-3.5 px-4 uppercase text-[11px] text-[var(--dashboard-text-secondary)]">
                            {tx.provider}
                          </td>
                          <td className="py-3.5 px-4 font-mono text-[11px] text-[var(--dashboard-text-muted)] max-w-[140px] truncate" title={tx.provider_payment_id}>
                            {tx.provider_payment_id}
                          </td>
                          <td className="py-3.5 px-4">
                            <span
                              className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[10px] font-bold uppercase ${
                                tx.status === "succeeded" || tx.status === "paid"
                                  ? "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]"
                                  : tx.status === "refunded"
                                    ? "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]"
                                    : "bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border-[var(--dashboard-critical-border)]"
                              }`}
                            >
                              {tx.status}
                            </span>
                          </td>
                          <td className="py-3.5 px-4 text-right whitespace-nowrap">
                            {receiptUrl ? (
                              <a
                                href={receiptUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-[var(--dashboard-cyan)] font-semibold hover:underline"
                              >
                                <span>Receipt</span>
                                <ExternalLink className="w-3 h-3" aria-hidden="true" />
                              </a>
                            ) : (
                              <span className="text-[var(--dashboard-text-muted)] text-[11px]">Digital Record</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
                {history.map((tx) => {
                  const totalMinor = tx.gross_amount_minor ?? tx.amount;
                  const amountFormatted =
                    formatAmountFromMinorUnits(totalMinor, tx.currency) ??
                    `${tx.currency?.toLowerCase() === "inr" ? "₹" : "$"}${(totalMinor / 100).toLocaleString()}`;
                  const receiptUrl = tx.invoice_url || tx.receipt_url;
                  return (
                    <article key={tx.id} className="p-4 space-y-2 text-xs">
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-bold text-[var(--dashboard-text-primary)] capitalize">
                          {tx.plan ? `${tx.plan} Tier` : "Subscription"} ({tx.billing_interval || "Monthly"})
                        </span>
                        <span className="font-mono font-bold text-[var(--dashboard-text-primary)]">
                          {amountFormatted}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-[var(--dashboard-text-secondary)]">
                        <span>{formatDateTime(tx.created_at)} · {tx.provider.toUpperCase()}</span>
                        <span className="uppercase font-semibold">{tx.status}</span>
                      </div>
                      {receiptUrl && (
                        <a
                          href={receiptUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-[var(--dashboard-cyan)] font-semibold hover:underline"
                        >
                          <span>View Receipt</span>
                          <ExternalLink className="w-3 h-3" aria-hidden="true" />
                        </a>
                      )}
                    </article>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      </div>

      {/* Razorpay Checkout Modal (Preserved) */}
      <RazorpayCheckoutModal
        isOpen={isRazorpayModalOpen}
        onClose={() => {
          setIsRazorpayModalOpen(false);
          setActionLoading(null);
          actionInFlightRef.current = false;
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
            await Promise.all([loadBilling(), loadHistory(), refreshProfile()]);
            router.push(`/billing/success?session_id=${payment.subscriptionId}&provider=razorpay`);
          } catch (err: unknown) {
            setStatusMessage({
              type: "error",
              text: err instanceof Error ? err.message : "Payment verification failed.",
            });
            setActionLoading(null);
            actionInFlightRef.current = false;
          }
        }}
        onError={(err) => {
          setStatusMessage({
            type: "error",
            text: err.message || "Payment was not completed.",
          });
          setIsRazorpayModalOpen(false);
          setActionLoading(null);
          actionInFlightRef.current = false;
        }}
      />

      {/* Cancellation Modal (Unified Theme) */}
      {isCancelModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="cancel-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
        >
          <div
            className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
            onClick={() => {
              if (!cancelLoading) setIsCancelModalOpen(false);
            }}
            aria-hidden="true"
          />
          <div className="relative z-10 w-full max-w-md max-h-[90vh] overflow-y-auto rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] p-6 shadow-[var(--dashboard-shadow)] space-y-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] flex items-center justify-center shrink-0">
                <AlertCircle className="w-5 h-5" aria-hidden="true" />
              </div>
              <div>
                <h2 id="cancel-modal-title" className="font-bold text-base text-[var(--dashboard-text-primary)]">
                  Cancel Subscription
                </h2>
                <p className="text-xs text-[var(--dashboard-text-muted)]">
                  Active Tier: {billing?.plan?.toUpperCase()}
                </p>
              </div>
            </div>

            <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
              Choose whether to keep paid features until the end of your prepaid billing cycle or cancel immediately.
            </p>

            <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-3.5 space-y-2.5 text-xs">
              <label className="flex items-start gap-2.5 cursor-pointer">
                <input
                  type="radio"
                  name="cancelType"
                  checked={cancelAtPeriodEnd}
                  onChange={() => setCancelAtPeriodEnd(true)}
                  className="mt-0.5 accent-[var(--dashboard-primary)]"
                />
                <div>
                  <span className="font-bold text-[var(--dashboard-text-primary)] block">
                    Cancel at end of period (Recommended)
                  </span>
                  <span className="text-[11px] text-[var(--dashboard-text-secondary)]">
                    Retain paid features until {formatDateTime(billing?.current_period_end)}.
                  </span>
                </div>
              </label>

              <label className="flex items-start gap-2.5 cursor-pointer pt-2 border-t border-[var(--dashboard-border-subtle)]">
                <input
                  type="radio"
                  name="cancelType"
                  checked={!cancelAtPeriodEnd}
                  onChange={() => setCancelAtPeriodEnd(false)}
                  className="mt-0.5 accent-[var(--dashboard-primary)]"
                />
                <div>
                  <span className="font-bold text-[var(--dashboard-text-primary)] block">
                    Cancel immediately
                  </span>
                  <span className="text-[11px] text-[var(--dashboard-text-secondary)]">
                    Downgrade workspace to Free immediately.
                  </span>
                </div>
              </label>
            </div>

            <div className="flex flex-col-reverse sm:flex-row gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setIsCancelModalOpen(false)}
                disabled={cancelLoading}
                className="flex-1 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
              >
                Keep Subscription
              </button>
              <button
                type="button"
                onClick={() => void handleConfirmCancel()}
                disabled={cancelLoading}
                className="flex-1 h-10 rounded-xl bg-[var(--dashboard-critical)] text-xs font-bold text-white disabled:opacity-50 cursor-pointer flex items-center justify-center gap-1.5"
              >
                {cancelLoading ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                    <span>Processing...</span>
                  </>
                ) : (
                  <span>Confirm Cancellation</span>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
