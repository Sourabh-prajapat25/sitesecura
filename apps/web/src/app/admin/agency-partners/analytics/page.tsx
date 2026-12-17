"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AdminLayout } from "@/components/AdminLayout";
import { AgencyPartnerSectionNav } from "@/components/admin/AgencyPartnerSectionNav";
import { api } from "@/lib/api";
import type { AdminAgencyPartnerOverviewResponse } from "@/types";
import {
  AlertCircle,
  Loader2,
  Mail,
  RefreshCw,
  TrendingUp,
} from "lucide-react";

function formatMinorAmount(currency: string, amountMinor: number): string {
  const c = currency.toUpperCase();
  const value = amountMinor / 100;
  try {
    return new Intl.NumberFormat(c === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency: c,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${c} ${value.toFixed(2)}`;
  }
}

export default function AdminAgencyPartnerAnalyticsPage() {
  const [data, setData] = useState<AdminAgencyPartnerOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAdminAgencyPartnerOverview();
      setData(res);
    } catch (err: any) {
      setError(err?.message || "Failed to load partner analytics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAnalytics();
  }, [loadAnalytics]);

  const approvedCount = data?.applications_by_status.approved || 0;
  const activePartnersCount = data?.partners_by_status.active || 0;
  const activationRate =
    approvedCount > 0 ? Math.round((activePartnersCount / approvedCount) * 100) : 0;

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-400">
              <TrendingUp className="w-4 h-4" aria-hidden="true" />
              <span>Program Funnel &amp; Financials</span>
            </div>
            <h1 className="text-2xl font-bold text-white tracking-tight">
              Agency Partner Analytics
            </h1>
            <p className="text-sm text-slate-400">
              Live database aggregations across onboarding conversion, client attributions, currency commissions, and partner email delivery.
            </p>
          </div>
          <button
            type="button"
            onClick={loadAnalytics}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-semibold text-slate-200 self-start"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>

        <AgencyPartnerSectionNav />

        {loading && !data ? (
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-12 flex items-center justify-center gap-3 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" />
            <span className="text-sm">Calculating partner funnel analytics...</span>
          </div>
        ) : error ? (
          <div className="rounded-2xl bg-rose-950/30 border border-rose-500/40 p-5 flex items-start gap-3 text-rose-200 text-sm">
            <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
            <p>{error}</p>
          </div>
        ) : data ? (
          <>
            {/* Onboarding Funnel */}
            <section className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                  Partner Onboarding Funnel
                </h2>
                <span className="text-xs font-semibold text-sky-300">
                  Approved-to-Active Rate: {activationRate}%
                </span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
                {[
                  { label: "Total Applications", value: data.applications_total },
                  { label: "Approved Apps", value: approvedCount },
                  { label: "Invitations Issued", value: Object.values(data.invitations_by_status).reduce((a, b) => a + b, 0) },
                  { label: "Activated Partners", value: activePartnersCount },
                  { label: "Submitted Referrals", value: data.referrals_total },
                  { label: "Active Attributions", value: data.active_attributions },
                ].map((step) => (
                  <div key={step.label} className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5">
                    <p className="text-slate-400">{step.label}</p>
                    <p className="text-xl font-bold text-white mt-1">{step.value}</p>
                  </div>
                ))}
              </div>
            </section>

            {/* Currency-Separated Financials */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
                <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                  Currency-Separated Commission &amp; Payout Totals
                </h2>
                <div className="space-y-3 text-xs">
                  {["INR", "USD"].map((curr) => (
                    <div
                      key={curr}
                      className="rounded-xl bg-slate-950/70 border border-slate-800 p-4 flex flex-wrap items-center justify-between gap-3"
                    >
                      <div>
                        <p className="font-bold text-sky-300">{curr}</p>
                        <p className="text-slate-400">Net Earned Ledger</p>
                      </div>
                      <div className="text-right space-y-0.5">
                        <p className="text-sm font-bold text-white">
                          {formatMinorAmount(curr, data.commission_totals_by_currency[curr] || 0)}
                        </p>
                        <p className="text-slate-400">
                          Eligible: {formatMinorAmount(curr, data.eligible_unsettled_by_currency[curr] || 0)} · Paid:{" "}
                          {formatMinorAmount(curr, data.payout_paid_by_currency[curr] || 0)}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </section>

              <section className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <Mail className="w-4 h-4 text-sky-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                    Partner Email Delivery Breakdown
                  </h2>
                </div>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                    <p className="text-slate-400">Total Email Deliveries</p>
                    <p className="text-xl font-bold text-white mt-1">{data.email_deliveries.total}</p>
                  </div>
                  <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                    <p className="text-slate-400">Sent / Delivered</p>
                    <p className="text-xl font-bold text-emerald-300 mt-1">
                      {data.email_deliveries.sent_or_delivered}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                    <p className="text-slate-400">Queued / Pending</p>
                    <p className="text-xl font-bold text-amber-300 mt-1">
                      {data.email_deliveries.queued_or_pending}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4">
                    <p className="text-slate-400">Failed / Bounced</p>
                    <p className="text-xl font-bold text-rose-300 mt-1">
                      {data.email_deliveries.failed_or_bounced}
                    </p>
                  </div>
                </div>
              </section>
            </div>
          </>
        ) : null}
      </div>
    </AdminLayout>
  );
}
