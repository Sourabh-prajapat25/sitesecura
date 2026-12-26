"use client";

import React, { useEffect, Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/auth/AuthProvider";
import { BillingFailureView } from "@/components/billing/BillingFailureView";
import {
  resolveBillingCancelRetryHref,
  shouldRecordOnboardingCancel,
} from "@/lib/billingCancel";
import { extractSessionCorrelationCandidates } from "@/lib/checkout";
import { readPreferredCurrency } from "@/lib/currency";

function BillingCancelContent() {
  const searchParams = useSearchParams();
  const {
    isAuthenticated,
    loading: authLoading,
    plan: activePlan,
    profile,
    membershipRole,
    onboardingStatus,
  } = useAuth();
  const providerParam = searchParams.get("provider");
  const candidates = extractSessionCorrelationCandidates(searchParams);
  const correlationId = candidates[0] || undefined;

  const [verifiedPlan, setVerifiedPlan] = useState<string | null>(null);
  const [hasPaidSub, setHasPaidSub] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);

  // Inform backend of onboarding cancellation strictly for authenticated owners/admins
  useEffect(() => {
    if (authLoading) return;
    let active = true;
    setCancelError(null);

    const notifyCancel = async () => {
      if (
        shouldRecordOnboardingCancel({
          authLoading,
          isAuthenticated,
          profile,
          membershipRole,
          onboardingStatus,
          correlationId,
        })
      ) {
        try {
          await api.cancelCheckout(correlationId);
        } catch (err: unknown) {
          if (!active) return;
          const msg =
            err instanceof Error && err.message
              ? err.message
              : "Could not record checkout cancellation.";
          setCancelError(msg);
        }
      }

      if (!active || !isAuthenticated) return;
      try {
        const billing = await api.getBilling();
        if (!active) return;
        setVerifiedPlan(billing.plan || activePlan || null);
        setHasPaidSub(
          Boolean(billing?.plan) &&
            billing.plan !== "free" &&
            billing.status !== "canceled" &&
            billing.status !== "expired"
        );
      } catch {
        // Non-blocking billing summary read
      }
    };
    void notifyCancel();
    return () => {
      active = false;
    };
  }, [
    authLoading,
    isAuthenticated,
    profile,
    membershipRole,
    onboardingStatus,
    correlationId,
    activePlan,
  ]);

  const preferredCurr = readPreferredCurrency();
  const retryHref = resolveBillingCancelRetryHref({
    profile,
    membershipRole,
    onboardingStatus,
    preferredCurrency: preferredCurr,
  });

  return (
    <BillingFailureView
      scenario="canceled"
      provider={providerParam}
      verifiedPlan={verifiedPlan}
      hasActivePaidSubscription={hasPaidSub}
      retryHref={retryHref}
      errorMessage={cancelError}
    />
  );
}

export default function BillingCancelPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center p-6 text-white">
          <Loader2 className="w-8 h-8 text-sky-400 animate-spin mb-4" />
          <p className="text-xs font-semibold text-slate-400">Loading checkout status...</p>
        </div>
      }
    >
      <BillingCancelContent />
    </Suspense>
  );
}
