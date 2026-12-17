"use client";

import React, { useState, useEffect, useCallback, useRef, Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  ShieldCheck,
  CheckCircle2,
  Loader2,
  ArrowRight,
  RefreshCw,
  Clock,
  Receipt,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { api } from "@/lib/api";
import { trackFunnelEventOnce } from "@/lib/analytics";
import { BrandLogo } from "@/components/BrandLogo";
import { BillingFailureView } from "@/components/billing/BillingFailureView";
import {
  BillingVerificationState,
  extractSessionCorrelationCandidates,
  formatAmountFromMinorUnits,
  formatProviderDisplayName,
  pollBillingSessionVerification,
} from "@/lib/checkout";
import { SessionStatusResponse } from "@/types";

function BillingSuccessContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { refreshProfile, isAuthenticated, loading: authLoading } = useAuth();

  const correlationCandidates = React.useMemo(
    () => extractSessionCorrelationCandidates(searchParams),
    [searchParams]
  );
  const correlationKey = correlationCandidates.join("|");
  const providerHint = searchParams.get("provider");

  const [viewState, setViewState] = useState<BillingVerificationState>("verifying");
  const [verifiedSession, setVerifiedSession] = useState<SessionStatusResponse | null>(null);
  const [attemptInfo, setAttemptInfo] = useState<{ attempt: number; maxAttempts: number }>({
    attempt: 1,
    maxAttempts: 8,
  });
  const [retryToken, setRetryToken] = useState<number>(0);

  const isPollingRef = useRef<boolean>(false);

  const startVerification = useCallback(
    async (signal: AbortSignal) => {
      if (isPollingRef.current) return;
      isPollingRef.current = true;
      setViewState("verifying");

      try {
        const result = await pollBillingSessionVerification({
          candidates: correlationCandidates,
          fetchSessionStatus: (id) => api.getBillingSessionStatus(id),
          signal,
          onAttempt: (attempt, maxAttempts) => {
            if (!signal.aborted) {
              setAttemptInfo({ attempt, maxAttempts });
            }
          },
        });

        if (signal.aborted) return;

        if (result.state === "auth_expired") {
          const primaryRef = correlationCandidates[0];
          const safeReturnPath = primaryRef
            ? `/billing/success?session_ref=${encodeURIComponent(primaryRef)}`
            : "/billing/success";
          router.push(`/login?redirect=${encodeURIComponent(safeReturnPath)}`);
          return;
        }

        if (result.data) {
          setVerifiedSession(result.data);
        }
        setViewState(result.state);

        if (result.state === "active" && result.data) {
          const dedupId = result.data.checkout_session_id || result.data.session_id || correlationCandidates[0] || "confirmed";
          trackFunnelEventOnce(
            `purchase_${dedupId}`,
            {
              event_name: "purchase",
              content_type: "billing",
              content_id: (result.data.plan || "paid").toLowerCase(),
              source: "billing_success",
            },
            { persistLocal: true }
          );
          try {
            await refreshProfile();
          } catch {
            // Non-blocking UI profile refresh
          }
        }
      } finally {
        isPollingRef.current = false;
      }
    },
    [correlationKey, correlationCandidates, refreshProfile, router]
  );

  useEffect(() => {
    if (authLoading) return;
    if (!isAuthenticated) {
      const primaryRef = correlationCandidates[0];
      const safeReturnPath = primaryRef
        ? `/billing/success?session_ref=${encodeURIComponent(primaryRef)}`
        : "/billing/success";
      router.push(`/login?redirect=${encodeURIComponent(safeReturnPath)}`);
      return;
    }

    const controller = new AbortController();
    startVerification(controller.signal);

    return () => {
      controller.abort();
      isPollingRef.current = false;
    };
  }, [authLoading, isAuthenticated, retryToken, startVerification, router, correlationCandidates]);

  const handleManualRetry = () => {
    if (isPollingRef.current) return;
    setRetryToken((prev) => prev + 1);
  };

  if (viewState === "failed" || viewState === "canceled" || viewState === "expired" || viewState === "unverified" || viewState === "unavailable") {
    return (
      <BillingFailureView
        scenario={viewState}
        provider={verifiedSession?.provider || providerHint}
        verifiedPlan={verifiedSession?.plan}
        hasActivePaidSubscription={false}
        onRetryVerification={
          viewState === "unavailable" || viewState === "unverified"
            ? handleManualRetry
            : undefined
        }
        retryHref="/pricing"
      />
    );
  }

  const formattedAmount = verifiedSession
    ? formatAmountFromMinorUnits(verifiedSession.amount, verifiedSession.currency)
    : null;
  const resolvedProviderName = formatProviderDisplayName(verifiedSession?.provider || providerHint);
  const intervalLabel =
    verifiedSession?.billing_interval === "year"
      ? "Yearly"
      : verifiedSession?.billing_interval === "month"
      ? "Monthly"
      : null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col justify-center items-center p-4 sm:p-6 selection:bg-sky-500 selection:text-white">
      <div className="mb-8">
        <Link href="/">
          <BrandLogo size="md" />
        </Link>
      </div>

      <main className="w-full max-w-md bg-slate-900 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-2xl shadow-sky-950/20 text-center space-y-6">
        {/* State 1: Verifying / Bounded Sequential Polling */}
        {viewState === "verifying" && (
          <div className="space-y-4">
            <div className="relative w-16 h-16 mx-auto">
              <div className="w-16 h-16 border-4 border-sky-900 border-t-sky-400 rounded-full animate-spin" />
              <ShieldCheck className="w-7 h-7 text-sky-400 absolute inset-0 m-auto" aria-hidden="true" />
            </div>

            <div className="space-y-2">
              <h1 className="text-xl font-bold text-white tracking-tight">
                Verifying your payment
              </h1>
              <p className="text-xs text-slate-400 leading-relaxed max-w-xs mx-auto">
                We are securely confirming your payment and subscription activation with {resolvedProviderName}. This usually takes a few seconds.
              </p>
            </div>

            <div className="pt-2">
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-slate-800 text-[11px] text-slate-300 font-mono">
                <Loader2 className="w-3 h-3 animate-spin text-sky-400" />
                Checking confirmation ({attemptInfo.attempt}/{attemptInfo.maxAttempts})
              </span>
            </div>
          </div>
        )}

        {/* State 2: Authoritatively Confirmed & Active Subscription */}
        {viewState === "active" && verifiedSession && (
          <div className="space-y-5">
            <div className="w-16 h-16 rounded-2xl bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 flex items-center justify-center mx-auto shadow-sm">
              <CheckCircle2 className="w-8 h-8" aria-hidden="true" />
            </div>

            <div className="space-y-2">
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                Payment Confirmed
              </span>
              <h1 className="text-2xl font-extrabold text-white tracking-tight capitalize">
                {verifiedSession.plan} Plan Active
              </h1>
              <p className="text-xs text-slate-400 leading-relaxed max-w-xs mx-auto">
                Your payment has been confirmed and your workspace subscription entitlements are ready.
              </p>
            </div>

            <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4 text-left text-xs space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-400">Plan</span>
                <span className="font-bold text-white capitalize">{verifiedSession.plan}</span>
              </div>
              {intervalLabel && (
                <div className="flex items-center justify-between gap-2">
                  <span className="text-slate-400">Billing Cycle</span>
                  <span className="font-semibold text-slate-200">{intervalLabel}</span>
                </div>
              )}
              {formattedAmount && (
                <div className="flex items-center justify-between gap-2">
                  <span className="text-slate-400">Confirmed Amount</span>
                  <span className="font-semibold text-emerald-300">
                    {formattedAmount} {verifiedSession.currency ? verifiedSession.currency.toUpperCase() : ""}
                  </span>
                </div>
              )}
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-400">Status</span>
                <span className="font-semibold text-emerald-400 capitalize">
                  {verifiedSession.subscription_status || "Active"}
                </span>
              </div>
              {verifiedSession.provider && (
                <div className="flex items-center justify-between gap-2">
                  <span className="text-slate-400">Provider</span>
                  <span className="font-semibold text-slate-200">{resolvedProviderName}</span>
                </div>
              )}
            </div>

            <div className="space-y-2.5 pt-1">
              <Link
                href="/dashboard"
                className="w-full min-h-[44px] py-3 px-4 rounded-xl bg-sky-500 hover:bg-sky-400 active:bg-sky-600 text-slate-950 font-extrabold text-xs transition-all flex items-center justify-center gap-2 shadow-lg shadow-sky-500/20"
              >
                <span>Go to Security Dashboard</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/dashboard/billing"
                className="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center justify-center gap-2 transition-all border border-slate-700"
              >
                <Receipt className="w-3.5 h-3.5 text-sky-400" />
                <span>View Billing &amp; Payment History</span>
              </Link>
            </div>
          </div>
        )}

        {/* State 3: Bounded Polling Completed While Backend Reports Pending/Processing */}
        {viewState === "pending" && (
          <div className="space-y-5">
            <div className="w-16 h-16 rounded-2xl bg-sky-500/10 border border-sky-500/20 text-sky-400 flex items-center justify-center mx-auto shadow-sm">
              <Clock className="w-8 h-8" aria-hidden="true" />
            </div>

            <div className="space-y-2">
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider bg-sky-500/20 text-sky-300 border border-sky-500/30">
                Confirmation Pending
              </span>
              <h1 className="text-xl font-bold text-white tracking-tight">
                Payment is still processing
              </h1>
              <p className="text-xs text-slate-400 leading-relaxed max-w-xs mx-auto">
                Final confirmation from {resolvedProviderName} is taking slightly longer than usual. Your subscription will activate automatically once verified—do not start another checkout yet.
              </p>
            </div>

            <div className="space-y-3 pt-2">
              <button
                type="button"
                onClick={handleManualRetry}
                className="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 text-xs font-extrabold flex items-center justify-center gap-2 transition-all cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>Check Confirmation Status</span>
              </button>

              <Link
                href="/dashboard/billing"
                className="w-full min-h-[44px] py-2.5 px-4 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center justify-center gap-1.5 transition-all border border-slate-700"
              >
                <span>Return to Billing</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export default function BillingSuccessPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center p-6 text-white">
          <Loader2 className="w-8 h-8 text-sky-400 animate-spin mb-4" />
          <p className="text-xs font-semibold text-slate-400">Loading payment confirmation...</p>
        </div>
      }
    >
      <BillingSuccessContent />
    </Suspense>
  );
}
