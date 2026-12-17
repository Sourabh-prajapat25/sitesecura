"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowRight, ChevronLeft, ChevronRight, Layers, Loader2 } from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { api } from "@/lib/api";
import type { AdminPartnerPayoutBatchItem } from "@/types";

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

export default function AdminPartnerPayoutBatchesPage() {
  const [items, setItems] = useState<AdminPartnerPayoutBatchItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const [currencyFilter, setCurrencyFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadBatches = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getAdminPartnerPayoutBatches({
        currency: currencyFilter || undefined,
        status: statusFilter || undefined,
        page,
        page_size: 20,
      });
      setItems(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(Math.max(1, res.total_pages || 1));
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load payout batches.");
    } finally {
      setLoading(false);
    }
  }, [currencyFilter, statusFilter, page]);

  useEffect(() => {
    void loadBatches();
  }, [loadBatches]);

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-100">Monthly Payout Batches</h1>
            <p className="text-sm text-slate-400 mt-1">
              Currency-separated monthly settlement runs grouping eligible partner commissions for review and transfer.
            </p>
          </div>
          <Link
            href="/admin/partner-payouts"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium bg-sky-700 hover:bg-sky-600 text-white transition-colors"
          >
            <span>Back to Partner Payouts</span>
          </Link>
        </div>

        {errorMessage && (
          <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-4 flex items-center gap-3 text-sm text-red-200">
            <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label htmlFor="batch-list-currency" className="sr-only">
              Filter batches by currency
            </label>
            <select
              id="batch-list-currency"
              value={currencyFilter}
              onChange={(e) => {
                setCurrencyFilter(e.target.value);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
            >
              <option value="">All Currencies</option>
              <option value="inr">INR (₹)</option>
              <option value="usd">USD ($)</option>
            </select>
          </div>
          <div>
            <label htmlFor="batch-list-status" className="sr-only">
              Filter batches by status
            </label>
            <select
              id="batch-list-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
            >
              <option value="">All Batch Statuses</option>
              <option value="draft">Draft</option>
              <option value="pending_review">Pending Review</option>
              <option value="approved">Approved</option>
              <option value="processing">Processing</option>
              <option value="completed">Completed</option>
              <option value="partially_completed">Partially Completed</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </div>
        </div>

        <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
          {loading ? (
            <div className="p-10 flex items-center justify-center gap-3 text-slate-300 text-sm">
              <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
              <span>Loading batches...</span>
            </div>
          ) : items.length === 0 ? (
            <div className="p-10 text-center space-y-2">
              <Layers className="w-8 h-8 text-slate-500 mx-auto" aria-hidden="true" />
              <p className="text-sm font-medium text-slate-200">No settlement batches yet</p>
              <p className="text-xs text-slate-400">
                Create a batch from Partner Payouts after verifying eligible commissions.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-800 text-sm">
                <thead className="bg-slate-950/60 text-left text-xs uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="px-4 py-3 font-medium">Batch Reference</th>
                    <th className="px-4 py-3 font-medium">Period</th>
                    <th className="px-4 py-3 font-medium">Currency / Partners</th>
                    <th className="px-4 py-3 font-medium">Total Amount</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 text-slate-200">
                  {items.map((b) => (
                    <tr key={b.id} className="hover:bg-slate-800/40 transition-colors">
                      <td className="px-4 py-3.5 align-top font-mono text-xs text-sky-300 font-semibold">
                        {b.batch_reference}
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs text-slate-300 whitespace-nowrap">
                        {formatAdminDate(b.settlement_period_start)} to {formatAdminDate(b.settlement_period_end)}
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs">
                        <span className="uppercase font-semibold text-slate-100">{b.currency}</span>
                        <span className="text-slate-400"> · {b.total_partners} partner(s)</span>
                      </td>
                      <td className="px-4 py-3.5 align-top font-semibold text-slate-100">
                        {b.total_payout_display}
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs uppercase tracking-wide text-slate-200">
                        {b.status.replace("_", " ")}
                      </td>
                      <td className="px-4 py-3.5 align-top text-right">
                        <Link
                          href={`/admin/partner-payouts/batches/${b.id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium bg-sky-700 hover:bg-sky-600 text-white"
                        >
                          <span>Inspect</span>
                          <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {totalPages > 1 && (
            <div className="px-4 py-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
              <span>
                Page {page} of {totalPages} ({total} total)
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="p-1.5 rounded border border-slate-700 text-slate-200 disabled:opacity-40"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="p-1.5 rounded border border-slate-700 text-slate-200 disabled:opacity-40"
                  aria-label="Next page"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </AdminLayout>
  );
}
