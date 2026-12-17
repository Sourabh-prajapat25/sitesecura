"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertCircle, ArrowLeft, Clock, Loader2, Receipt } from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { PartnerPayoutStatusBadge } from "@/components/partner/PartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type { PartnerPayoutDetailResponse } from "@/types";

function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export default function PartnerPayoutDetailPage() {
  const params = useParams();
  const payoutId = String(params?.id || "");
  const [detail, setDetail] = useState<PartnerPayoutDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!payoutId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getPartnerPayoutDetail(payoutId);
      setDetail(res);
    } catch (err: any) {
      setErrorMessage(err?.message || "Unable to load payout details.");
    } finally {
      setLoading(false);
    }
  }, [payoutId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  return (
    <PartnerLayout>
      <div className="space-y-6">
        <div>
          <Link
            href="/partner/payouts"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-900"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Partner Payouts</span>
          </Link>
        </div>

        {loading ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-12 flex flex-col items-center gap-3 text-slate-600">
            <Loader2 className="w-7 h-7 animate-spin text-sky-700" aria-hidden="true" />
            <p className="text-sm font-medium">Loading payout receipt...</p>
          </div>
        ) : errorMessage || !detail ? (
          <div className="bg-red-50 border border-red-200 rounded-2xl p-6 flex items-start gap-3 text-sm text-red-900">
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage || "Payout not found."}</span>
          </div>
        ) : (
          <div className="space-y-6">
            <header className="bg-white rounded-2xl border border-[#E5EDF5] p-5 sm:p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-lg bg-[#EFF7FF] text-sky-800 border border-sky-200">
                    {detail.payout_reference}
                  </span>
                  <PartnerPayoutStatusBadge status={detail.status} />
                </div>
                <h1 className="text-xl sm:text-2xl font-bold text-[#142238]">
                  Settlement Statement
                </h1>
                <p className="text-sm text-slate-600">{detail.status_explanation}</p>
              </div>
              <div className="sm:text-right">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Net Settlement ({detail.currency.toUpperCase()})
                </p>
                <p className="text-2xl sm:text-3xl font-extrabold text-[#142238]">
                  {detail.net_payout_display}
                </p>
                {detail.external_payment_reference && (
                  <p className="text-xs text-emerald-800 font-semibold mt-1">
                    Transfer Ref: <span className="font-mono">{detail.external_payment_reference}</span>
                  </p>
                )}
              </div>
            </header>

            <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
              <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                <p className="text-xs font-semibold text-slate-600">Masked Destination</p>
                <p className="mt-1 font-semibold text-[#142238]">{detail.masked_destination_snapshot}</p>
              </div>
              <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                <p className="text-xs font-semibold text-slate-600">Gross Commissions</p>
                <p className="mt-1 font-semibold text-[#142238]">{detail.gross_commission_display}</p>
              </div>
              <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                <p className="text-xs font-semibold text-slate-600">Reversals & Adjustments</p>
                <p className="mt-1 font-semibold text-[#142238]">
                  -{detail.reversal_display} / {detail.adjustment_display}
                </p>
              </div>
              <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                <p className="text-xs font-semibold text-slate-600">Paid At</p>
                <p className="mt-1 font-semibold text-[#142238]">{formatDateTime(detail.paid_at)}</p>
              </div>
            </section>

            {/* Included Commission Items */}
            <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-3">
              <div className="flex items-center gap-2 text-[#142238]">
                <Receipt className="w-4 h-4 text-sky-700" aria-hidden="true" />
                <h2 className="text-sm font-bold">Included Commission Entries ({detail.items.length})</h2>
              </div>
              <div className="divide-y divide-[#E5EDF5] border border-[#E5EDF5] rounded-xl overflow-hidden">
                {detail.items.map((item) => (
                  <div key={item.id} className="p-3.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div>
                      <span className="font-mono font-bold text-[#142238]">{item.entry_reference}</span>
                      <span className="text-slate-600 ml-2">{item.entry_type}</span>
                      {item.is_released && (
                        <span className="ml-2 px-1.5 py-0.5 rounded bg-slate-100 text-slate-700">Released</span>
                      )}
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-[#142238]">{item.commission_amount_display}</span>
                      <Link
                        href={`/partner/commissions/${item.commission_ledger_entry_id}`}
                        className="font-semibold text-sky-700 hover:underline"
                      >
                        View
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            </section>

            {/* Timeline */}
            <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-3">
              <div className="flex items-center gap-2 text-[#142238]">
                <Clock className="w-4 h-4 text-sky-700" aria-hidden="true" />
                <h2 className="text-sm font-bold">Settlement Timeline</h2>
              </div>
              <ol className="space-y-3 border-l-2 border-sky-200 pl-4 text-xs">
                {detail.timeline.map((ev) => (
                  <li key={ev.event_key} className="space-y-0.5">
                    <div className="font-bold text-[#142238]">{ev.label}</div>
                    <div className="text-slate-600">{formatDateTime(ev.timestamp)}</div>
                    {ev.detail && <div className="text-slate-700">{ev.detail}</div>}
                  </li>
                ))}
              </ol>
            </section>
          </div>
        )}
      </div>
    </PartnerLayout>
  );
}
