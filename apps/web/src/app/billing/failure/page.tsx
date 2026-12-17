"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";
import {
  BillingFailureView,
  BillingFailureScenario,
  normalizeFailureScenario,
} from "@/components/billing/BillingFailureView";
import { useAuth } from "@/components/auth/AuthProvider";
import { api } from "@/lib/api";
import { readPreferredCurrency } from "@/lib/currency";

function BillingFailureContent() {
  const searchParams = useSearchParams();
  const { isAuthenticated, plan: activePlan } = useAuth();

  const rawReason = searchParams.get("reason") || searchParams.get("status");
  const providerParam = searchParams.get("provider");
  const scenario: BillingFailureScenario = normalizeFailureScenario(rawReason);

  const [verifiedPlan, setVerifiedPlan] = useState<string | null>(null);
  const [hasPaidSub, setHasPaidSub] = useState(false);

  useEffect(() => {
    if (!isAuthenticated) return;
    let active = true;
    api
      .getBilling()
      .then((billing) => {
        if (!active) return;
        setVerifiedPlan(billing.plan || activePlan || null);
        const paid =
          Boolean(billing?.plan) &&
          billing.plan !== "free" &&
          billing.status !== "canceled" &&
          billing.status !== "expired";
        setHasPaidSub(paid);
      })
      .catch(() => {
        // Non-blocking account check
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated, activePlan]);

  const preferredCurr = readPreferredCurrency();
  const retryHref = preferredCurr ? `/pricing?currency=${preferredCurr}` : "/pricing";

  return (
    <BillingFailureView
      scenario={scenario}
      provider={providerParam}
      verifiedPlan={verifiedPlan}
      hasActivePaidSubscription={hasPaidSub}
      retryHref={retryHref}
    />
  );
}

export default function BillingFailurePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center p-6 text-white">
          <Loader2 className="w-8 h-8 text-sky-400 animate-spin mb-4" />
          <p className="text-xs font-semibold text-slate-400">Loading payment status...</p>
        </div>
      }
    >
      <BillingFailureContent />
    </Suspense>
  );
}
