"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { AlertCircle, ArrowLeft, ArrowRight, Loader2 } from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AdminPartnerPayoutStatusBadge } from "@/components/admin/AdminPartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type { AdminPartnerPayoutBatchDetailResponse } from "@/types";

function formatAdminDate(iso?: string | null): string {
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

export default function AdminPartnerPayoutBatchDetailPage() {
  const params = useParams();
  const batchId = typeof params?.id === "string" ? params.id : "";

  const [detail, setDetail] = useState<AdminPartnerPayoutBatchDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadBatch = useCallback(async () => {
    if (!batchId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getAdminPartnerPayoutBatchDetail(batchId);
      setDetail(res);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load payout batch.");
    } finally {
      setLoading(false);
    }
  }, [batchId]);

  useEffect(() => {
    void loadBatch();
  }, [loadBatch]);

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <Link
            href="/admin/partner-payouts/batches"
            className="inline-flex items-center gap-1.5 text-sm text-sky-300 hover:text-sky-200"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
            <span>Back to Batches</span>
          </Link>
        </div>

        {loading ? (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 flex items-center justify-center gap-3 text-slate-300 text-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
            <span>Loading settlement batch...</span>
          </div>
        ) : errorMessage || !detail ? (
          <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-4 flex items-center gap-3 text-sm text-red-200">
            <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage || "Payout batch not found."}</span>
          </div>
        ) : (
          <>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                <div>
                  <div className="font-mono text-xs text-sky-300">{detail.batch.batch_reference}</div>
                  <h1 className="text-2xl font-bold text-slate-100 mt-1">
                    {detail.batch.currency.toUpperCase()} Settlement Batch ({detail.batch.total_payout_display})
                  </h1>
                  <p className="text-xs text-slate-400 mt-1">
                    Period: {formatAdminDate(detail.batch.settlement_period_start)} to{" "}
                    {formatAdminDate(detail.batch.settlement_period_end)} · Created{" "}
                    {formatAdminDate(detail.batch.created_at)}
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full text-xs font-semibold uppercase tracking-wide bg-slate-800 text-slate-100 border border-slate-700 self-start">
                  {detail.batch.status.replace("_", " ")}
                </span>
              </div>
              {detail.batch.notes && (
                <p className="text-xs text-slate-300 bg-slate-950 border border-slate-800 rounded-lg p-3">
                  {detail.batch.notes}
                </p>
              )}
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-800">
                <h2 className="text-sm font-semibold text-slate-100">
                  Partner Payouts in Batch ({detail.payouts.length})
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-800 text-sm">
                  <thead className="bg-slate-950/60 text-left text-xs uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="px-4 py-3 font-medium">Payout Reference</th>
                      <th className="px-4 py-3 font-medium">Partner</th>
                      <th className="px-4 py-3 font-medium">Net Amount</th>
                      <th className="px-4 py-3 font-medium">Status</th>
                      <th className="px-4 py-3 font-medium text-right">Manage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800 text-slate-200">
                    {detail.payouts.map((p) => (
                      <tr key={p.id} className="hover:bg-slate-800/40 transition-colors">
                        <td className="px-4 py-3.5 font-mono text-xs text-sky-300">{p.payout_reference}</td>
                        <td className="px-4 py-3.5">
                          <div className="font-medium text-slate-100">{p.partner_business_name}</div>
                          <div className="text-xs text-slate-400 font-mono">{p.masked_destination_snapshot}</div>
                        </td>
                        <td className="px-4 py-3.5 font-semibold text-slate-100">{p.net_payout_display}</td>
                        <td className="px-4 py-3.5">
                          <AdminPartnerPayoutStatusBadge status={p.status} />
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <Link
                            href={`/admin/partner-payouts/${p.id}`}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium bg-sky-700 hover:bg-sky-600 text-white"
                          >
                            <span>Manage</span>
                            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </>
        )}
      </div>
    </AdminLayout>
  );
}
