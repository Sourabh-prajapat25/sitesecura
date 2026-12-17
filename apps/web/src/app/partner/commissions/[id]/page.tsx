"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Calculator,
  Loader2,
  Receipt,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import {
  COMMISSION_ENTRY_TYPE_LABELS,
  PartnerCommissionStatusBadge,
} from "@/components/partner/PartnerCommissionStatusBadge";
import { api } from "@/lib/api";
import type { PartnerCommissionDetailResponse } from "@/types";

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

export default function PartnerCommissionDetailPage() {
  const params = useParams();
  const commissionId = String(params?.id || "");

  const [detail, setDetail] = useState<PartnerCommissionDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!commissionId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const data = await api.getPartnerCommissionDetail(commissionId);
      setDetail(data);
    } catch (err: any) {
      setErrorMessage(err?.message || "Unable to load commission details.");
    } finally {
      setLoading(false);
    }
  }, [commissionId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  return (
    <PartnerLayout>
      <div className="space-y-6">
        <div>
          <Link
            href="/partner/commissions"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-900"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Partner Commissions</span>
          </Link>
        </div>

        {loading ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-12 flex flex-col items-center justify-center gap-3 text-slate-600">
            <Loader2 className="w-7 h-7 animate-spin text-sky-700" aria-hidden="true" />
            <p className="text-sm font-medium">Loading commission entry...</p>
          </div>
        ) : errorMessage || !detail ? (
          <div className="bg-white rounded-2xl border border-red-200 p-6 flex items-start gap-3 text-red-900 text-sm">
            <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div className="space-y-2">
              <p className="font-semibold">{errorMessage || "Commission entry not found."}</p>
              <Link
                href="/partner/commissions"
                className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:underline"
              >
                Return to commission history
              </Link>
            </div>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Title Card */}
            <header className="bg-white rounded-2xl border border-[#E5EDF5] p-5 sm:p-6 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-lg bg-[#EFF7FF] text-sky-800 border border-sky-200">
                    {detail.entry_reference}
                  </span>
                  <PartnerCommissionStatusBadge status={detail.status} />
                </div>
                <h1 className="text-xl sm:text-2xl font-bold text-[#142238] tracking-tight">
                  {COMMISSION_ENTRY_TYPE_LABELS[detail.entry_type] || detail.entry_type}
                </h1>
                <p className="text-sm text-slate-600">
                  Attributed Customer: <strong className="text-[#142238]">{detail.customer_organization_name}</strong>
                  {detail.customer_website_domain ? ` (${detail.customer_website_domain})` : ""}
                </p>
              </div>
              <div className="sm:text-right">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Recorded Commission ({detail.currency.toUpperCase()})
                </p>
                <p
                  className={`text-2xl sm:text-3xl font-extrabold ${
                    detail.commission_amount_minor < 0 ? "text-red-700" : "text-[#142238]"
                  }`}
                >
                  {detail.commission_amount_display}
                </p>
                {detail.linked_entries.length > 0 && (
                  <p className="text-xs text-slate-600 mt-1">
                    Net after reversals/adjustments:{" "}
                    <strong className="text-[#142238]">{detail.net_after_reversals_display}</strong>
                  </p>
                )}
              </div>
            </header>

            {/* Calculation Explanation */}
            <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 sm:p-6 shadow-sm space-y-4">
              <div className="flex items-center gap-2 text-[#142238]">
                <Calculator className="w-5 h-5 text-sky-700" aria-hidden="true" />
                <h2 className="text-base font-bold">Commission Calculation Breakdown</h2>
              </div>

              <p className="text-sm text-slate-700 leading-relaxed bg-[#F7FAFC] border border-[#E5EDF5] rounded-xl p-4">
                {detail.calculation_explanation}
              </p>

              <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
                <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                  <dt className="text-xs font-semibold text-slate-600">Eligible Collected Base</dt>
                  <dd className="mt-1 font-bold text-[#142238]">{detail.eligible_amount_display}</dd>
                </div>
                <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                  <dt className="text-xs font-semibold text-slate-600">Applied Rate</dt>
                  <dd className="mt-1 font-bold text-[#142238]">{detail.rate_percentage_label}</dd>
                </div>
                <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                  <dt className="text-xs font-semibold text-slate-600">Subscription Plan</dt>
                  <dd className="mt-1 font-semibold text-[#142238]">
                    {detail.plan_label || "Subscription"}
                    {detail.billing_interval ? ` (${detail.billing_interval})` : ""}
                  </dd>
                </div>
                {typeof detail.calculation_breakdown?.gross_amount_display === "string" && (
                  <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                    <dt className="text-xs font-semibold text-slate-600">Gross Customer Payment</dt>
                    <dd className="mt-1 font-semibold text-[#142238]">
                      {detail.calculation_breakdown.gross_amount_display}
                    </dd>
                  </div>
                )}
                {typeof detail.calculation_breakdown?.tax_amount_display === "string" && (
                  <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                    <dt className="text-xs font-semibold text-slate-600">Statutory Tax Excluded</dt>
                    <dd className="mt-1 font-semibold text-[#142238]">
                      {detail.calculation_breakdown.tax_amount_display}
                    </dd>
                  </div>
                )}
                <div className="rounded-xl border border-[#E5EDF5] p-3.5">
                  <dt className="text-xs font-semibold text-slate-600">Recorded At</dt>
                  <dd className="mt-1 font-semibold text-[#142238]">{formatDateTime(detail.created_at)}</dd>
                </div>
              </dl>

              {detail.hold_until && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs text-amber-900">
                  <strong>Verification Hold Window:</strong> This entry is scheduled under review hold until{" "}
                  <strong>{formatDateTime(detail.hold_until)}</strong>.
                </div>
              )}

              {detail.reason && (
                <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] px-4 py-3 text-xs text-slate-700">
                  <strong>Ledger Note:</strong> {detail.reason}
                </div>
              )}
            </section>

            {/* Original Entry Link (if reversal/adjustment) */}
            {detail.original_entry && (
              <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-3">
                <h2 className="text-sm font-bold text-[#142238]">Related Original Commission Entry</h2>
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4">
                  <div className="space-y-1">
                    <p className="font-mono text-xs font-bold text-[#142238]">
                      {detail.original_entry.entry_reference}
                    </p>
                    <p className="text-xs text-slate-600">
                      {COMMISSION_ENTRY_TYPE_LABELS[detail.original_entry.entry_type]} ·{" "}
                      {detail.original_entry.commission_amount_display}
                    </p>
                  </div>
                  <Link
                    href={`/partner/commissions/${detail.original_entry.id}`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:underline"
                  >
                    <span>View Original Entry</span>
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </Link>
                </div>
              </section>
            )}

            {/* Linked Reversals / Adjustments */}
            {detail.linked_entries.length > 0 && (
              <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-3">
                <div className="flex items-center gap-2 text-[#142238]">
                  <Receipt className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  <h2 className="text-sm font-bold">Linked Reversals & Adjustments</h2>
                </div>
                <div className="divide-y divide-[#E5EDF5] border border-[#E5EDF5] rounded-xl overflow-hidden">
                  {detail.linked_entries.map((item) => (
                    <div
                      key={item.id}
                      className="p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                    >
                      <div className="space-y-0.5">
                        <div className="flex items-center gap-2">
                          <span className="font-mono font-bold text-[#142238]">{item.entry_reference}</span>
                          <PartnerCommissionStatusBadge status={item.status} />
                        </div>
                        <p className="text-slate-600">
                          {COMMISSION_ENTRY_TYPE_LABELS[item.entry_type]}
                          {item.reason ? ` — ${item.reason}` : ""}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span
                          className={`font-bold ${
                            item.commission_amount_minor < 0 ? "text-red-700" : "text-[#142238]"
                          }`}
                        >
                          {item.commission_amount_display}
                        </span>
                        <Link
                          href={`/partner/commissions/${item.id}`}
                          className="font-semibold text-sky-700 hover:underline"
                        >
                          View
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}
      </div>
    </PartnerLayout>
  );
}
