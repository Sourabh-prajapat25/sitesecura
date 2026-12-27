"use client";

import React from "react";
import Link from "next/link";
import {
  AlertCircle,
  Clock,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  WifiOff,
  ArrowRight,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { formatProviderDisplayName } from "@/lib/checkout";

export type BillingFailureScenario =
  | "canceled"
  | "failed"
  | "expired"
  | "pending"
  | "unverified"
  | "unavailable";

export function normalizeFailureScenario(raw?: string | null): BillingFailureScenario {
  const norm = (raw || "").trim().toLowerCase();
  if (norm === "canceled" || norm === "cancelled" || norm === "cancel") return "canceled";
  if (norm === "failed" || norm === "payment_failed") return "failed";
  if (norm === "expired") return "expired";
  if (norm === "pending" || norm === "processing") return "pending";
  if (norm === "unavailable" || norm === "network_error") return "unavailable";
  return "unverified";
}

interface BillingFailureViewProps {
  scenario: BillingFailureScenario;
  provider?: string | null;
  verifiedPlan?: string | null;
  hasActivePaidSubscription?: boolean;
  onRetryVerification?: () => void;
  retryHref?: string;
  errorMessage?: string | null;
}

const SCENARIO_COPY: Record<
  BillingFailureScenario,
  {
    badge: string;
    title: string;
    description: string;
    tone: "amber" | "red" | "slate" | "sky";
  }
> = {
  canceled: {
    badge: "Checkout Cancelled",
    title: "Checkout was cancelled",
    description:
      "You returned before completing payment. No charge was authorized and your existing subscription state remains unchanged.",
    tone: "amber",
  },
  failed: {
    badge: "Payment Declined",
    title: "Payment could not be completed",
    description:
      "The payment provider reported that the transaction failed or was declined. No active paid upgrade was applied to your workspace.",
    tone: "red",
  },
  expired: {
    badge: "Session Expired",
    title: "Checkout session expired",
    description:
      "This payment checkout session has expired for your security. Start a fresh checkout from billing or pricing whenever you are ready.",
    tone: "amber",
  },
  pending: {
    badge: "Processing",
    title: "Payment is still processing",
    description:
      "Confirmation has not finalized yet. To avoid duplicate charges, please wait a moment and check your billing status before trying again.",
    tone: "sky",
  },
  unverified: {
    badge: "Verification Incomplete",
    title: "We could not verify this checkout session",
    description:
      "No matching active checkout session was confirmed for your account. Check your billing dashboard to verify your current subscription state.",
    tone: "slate",
  },
  unavailable: {
    badge: "Temporary Issue",
    title: "Verification service temporarily unavailable",
    description:
      "We could not reach our billing verification service right now. This does not mean your payment failed—please retry verification in a moment.",
    tone: "amber",
  },
};

export function BillingFailureView({
  scenario,
  provider,
  verifiedPlan,
  hasActivePaidSubscription = false,
  onRetryVerification,
  retryHref = "/pricing",
  errorMessage,
}: BillingFailureViewProps) {
  const copy = SCENARIO_COPY[scenario] || SCENARIO_COPY.unverified;
  const providerLabel = provider ? formatProviderDisplayName(provider) : null;

  const badgeColors =
    copy.tone === "red"
      ? "bg-red-500/10 text-red-300 border-red-500/30"
      : copy.tone === "sky"
      ? "bg-sky-500/10 text-sky-300 border-sky-500/30"
      : copy.tone === "slate"
      ? "bg-slate-700/40 text-slate-300 border-slate-600/50"
      : "bg-amber-500/10 text-amber-300 border-amber-500/30";

  const iconBgColors =
    copy.tone === "red"
      ? "bg-red-500/10 border-red-500/20 text-red-400"
      : copy.tone === "sky"
      ? "bg-sky-500/10 border-sky-500/20 text-sky-400"
      : "bg-amber-500/10 border-amber-500/20 text-amber-400";

  const Icon =
    scenario === "failed"
      ? AlertCircle
      : scenario === "pending"
      ? Clock
      : scenario === "unavailable"
      ? WifiOff
      : ShieldAlert;

  const showTryAgainAction =
    !hasActivePaidSubscription &&
    scenario !== "pending" &&
    scenario !== "unavailable";

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-center items-center p-4 sm:p-6 selection:bg-sky-500 selection:text-white">
      <div className="mb-8">
        <Link href="/">
          <BrandLogo size="md" />
        </Link>
      </div>

      <main className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl text-center space-y-6">
        <div className={`w-16 h-16 rounded-2xl border flex items-center justify-center mx-auto shadow-sm ${iconBgColors}`}>
          <Icon className="w-8 h-8" aria-hidden="true" />
        </div>

        <div className="space-y-2">
          <span
            className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border ${badgeColors}`}
          >
            {copy.badge}
          </span>
          <h1 className="text-xl sm:text-2xl font-extrabold text-white tracking-tight">
            {copy.title}
          </h1>
          <p className="text-xs text-slate-400 leading-relaxed max-w-xs mx-auto">
            {copy.description}
          </p>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="rounded-xl bg-red-500/10 border border-red-500/30 p-3.5 text-left text-xs text-red-200 flex items-start gap-2.5"
          >
            <AlertCircle className="w-4 h-4 text-red-400 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {(verifiedPlan || providerLabel) && (
          <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5 text-left text-xs space-y-1.5">
            {verifiedPlan && (
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-400">Account Tier</span>
                <span className="font-bold text-white capitalize">{verifiedPlan}</span>
              </div>
            )}
            {providerLabel && providerLabel !== "authorized billing gateway" && (
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-400">Gateway</span>
                <span className="font-semibold text-slate-200">{providerLabel}</span>
              </div>
            )}
          </div>
        )}

        <div className="space-y-3 pt-1">
          {onRetryVerification && (
            <button
              type="button"
              onClick={onRetryVerification}
              className="w-full min-h-[44px] py-3 px-4 rounded-xl bg-sky-500 hover:bg-sky-400 active:bg-sky-600 text-slate-950 font-extrabold text-xs transition-all flex items-center justify-center gap-2 shadow-lg shadow-sky-500/20 cursor-pointer"
            >
              <RefreshCw className="w-4 h-4" />
              <span>Check Status Again</span>
            </button>
          )}

          {showTryAgainAction && (
            <Link
              href={retryHref}
              className="w-full min-h-[44px] py-3 px-4 rounded-xl bg-sky-500 hover:bg-sky-400 active:bg-sky-600 text-slate-950 font-extrabold text-xs transition-all flex items-center justify-center gap-2 shadow-lg shadow-sky-500/20"
            >
              <RotateCcw className="w-4 h-4" />
              <span>Try Checkout Again</span>
            </Link>
          )}

          <Link
            href="/dashboard/billing"
            className="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 text-white text-xs font-semibold flex items-center justify-center gap-2 transition-all border border-slate-700"
          >
            <span>Return to Billing</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="pt-4 border-t border-slate-800/80">
          <p className="text-[11px] text-slate-400">
            Need help with billing or payment verification?{" "}
            <Link href="/contact" className="text-sky-400 hover:underline font-medium">
              Contact support
            </Link>
            .
          </p>
        </div>
      </main>
    </div>
  );
}
