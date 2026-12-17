"use client";

import React, { useEffect, Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/components/auth/AuthProvider";
import { BillingFailureView } from "@/components/billing/BillingFailureView";
import { extractSessionCorrelationCandidates } from "@/lib/checkout";
import { readPreferredCurrency } from "@/lib/currency";

function BillingCancelContent() {
  const searchParams = useSearchParams();
  const { isAuthenticated, plan: activePlan } = useAuth();
  const providerParam = searchParams.get("provider");
  const candidates = extractSessionCorrelationCandidates(searchParams);
  const correlationId = candidates[0] || undefined;

  const [verifiedPlan, setVerifiedPlan] = useState<string | null>(null);
  const [hasPaidSub, setHasPaidSub] = useState(false);

  // Inform backend that checkout was canceled without logging sensitive tokens
  useEffect(() => {
    let active = true;
    const notifyCancel = async () => {
      try {
        await api.cancelCheckout(correlationId);
      } catch {
        // Non-critical tracking call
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
        // Ignore non-critical billing summary read error
      }
    };
    notifyCancel();
    return () => {
      active = false;
    };
  }, [correlationId, isAuthenticated, activePlan]);

  const preferredCurr = readPreferredCurrency();
  const retryHref = preferredCurr ? `/onboarding/plan?currency=${preferredCurr}` : "/onboarding/plan";

  return (
    <BillingFailureView
      scenario="canceled"
      provider={providerParam}
      verifiedPlan={verifiedPlan}
      hasActivePaidSubscription={hasPaidSub}
      retryHref={retryHref}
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
