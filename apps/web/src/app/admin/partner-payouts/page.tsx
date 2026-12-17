"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CalendarRange,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Layers,
  Loader2,
  Plus,
  Search,
  Wallet,
  Wrench,
  X,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AdminPartnerPayoutStatusBadge } from "@/components/admin/AdminPartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type {
  AdminPartnerPayoutListItem,
  AdminPartnerPayoutPreviewResponse,
  AdminPartnerPayoutReconcileResponse,
  AdminPartnerPayoutStats,
  PartnerPayoutSortMode,
} from "@/types";

const STATUS_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "draft", label: "Draft" },
  { value: "pending_review", label: "Pending Review" },
  { value: "approved", label: "Approved" },
  { value: "processing", label: "Processing" },
  { value: "paid", label: "Paid" },
  { value: "on_hold", label: "On Hold" },
  { value: "failed", label: "Failed" },
  { value: "rejected", label: "Rejected" },
  { value: "cancelled", label: "Cancelled" },
] as const;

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

function defaultSettlementDates(): { start: string; end: string } {
  const now = new Date();
  const prevMonthStart = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1));
  const prevMonthEnd = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), 0));
  return {
    start: prevMonthStart.toISOString().slice(0, 10),
    end: prevMonthEnd.toISOString().slice(0, 10),
  };
}

export default function AdminPartnerPayoutsPage() {
  const [items, setItems] = useState<AdminPartnerPayoutListItem[]>([]);
  const [stats, setStats] = useState<AdminPartnerPayoutStats | null>(null);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [currencyFilter, setCurrencyFilter] = useState("");
  const [sortOrder, setSortOrder] = useState<PartnerPayoutSortMode>("newest");

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  // Batch preview/create modal
  const defaults = defaultSettlementDates();
  const [batchModalOpen, setBatchModalOpen] = useState(false);
  const [previewCurrency, setPreviewCurrency] = useState<"inr" | "usd">("inr");
  const [periodStart, setPeriodStart] = useState(defaults.start);
  const [periodEnd, setPeriodEnd] = useState(defaults.end);
  const [batchNotes, setBatchNotes] = useState("");
  const [submitForReview, setSubmitForReview] = useState(true);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [batchCreating, setBatchCreating] = useState(false);
  const [previewResult, setPreviewResult] = useState<AdminPartnerPayoutPreviewResponse | null>(null);
  const [batchError, setBatchError] = useState<string | null>(null);

  // Reconciliation modal
  const [reconcileOpen, setReconcileOpen] = useState(false);
  const [reconcileLoading, setReconcileLoading] = useState(false);
  const [reconcileResult, setReconcileResult] = useState<AdminPartnerPayoutReconcileResponse | null>(null);
  const [reconcileError, setReconcileError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadPayouts = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getAdminPartnerPayouts({
        search: debouncedSearch || undefined,
        status: statusFilter || undefined,
        currency: currencyFilter || undefined,
        sort: sortOrder,
        page,
        page_size: 20,
      });
      setItems(res.items || []);
      setStats(res.stats || null);
      setTotal(res.total || 0);
      setTotalPages(Math.max(1, res.total_pages || 1));
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load partner payouts.");
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, statusFilter, currencyFilter, sortOrder, page]);

  useEffect(() => {
    void loadPayouts();
  }, [loadPayouts]);

  const handleRunPreview = async () => {
    if (!periodStart || !periodEnd) {
      setBatchError("Select both settlement start and end dates.");
      return;
    }
    if (periodEnd < periodStart) {
      setBatchError("Settlement end date must be on or after the start date.");
      return;
    }
    try {
      setPreviewLoading(true);
      setBatchError(null);
      const res = await api.previewAdminPartnerPayoutBatch({
        currency: previewCurrency,
        settlement_period_start: `${periodStart}T00:00:00Z`,
        settlement_period_end: `${periodEnd}T23:59:59.999Z`,
        include_pending_if_no_hold_policy: false,
      });
      setPreviewResult(res);
    } catch (err: any) {
      setBatchError(err?.message || "Failed to generate settlement preview.");
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleCreateBatch = async () => {
    if (!previewResult || previewResult.included_partners.length === 0) return;
    try {
      setBatchCreating(true);
      setBatchError(null);
      const created = await api.createAdminPartnerPayoutBatch({
        currency: previewCurrency,
        settlement_period_start: `${periodStart}T00:00:00Z`,
        settlement_period_end: `${periodEnd}T23:59:59.999Z`,
        include_pending_if_no_hold_policy: false,
        submit_for_review: submitForReview,
        notes: batchNotes.trim() || undefined,
      });
      setBatchModalOpen(false);
      setPreviewResult(null);
      setBatchNotes("");
      setBannerSuccess(
        `Created batch ${created.batch.batch_reference} with ${created.payouts.length} payout(s) totaling ${created.batch.total_payout_display}.`
      );
      await loadPayouts();
    } catch (err: any) {
      setBatchError(err?.message || "Failed to create monthly payout batch.");
    } finally {
      setBatchCreating(false);
    }
  };

  const handleRunReconcile = async (dryRun: boolean) => {
    try {
      setReconcileLoading(true);
      setReconcileError(null);
      const res = await api.reconcileAdminPartnerPayouts({
        dry_run: dryRun,
        currency: currencyFilter === "inr" || currencyFilter === "usd" ? currencyFilter : null,
        limit: 250,
      });
      setReconcileResult(res);
      if (!dryRun) {
        await loadPayouts();
      }
    } catch (err: any) {
      setReconcileError(err?.message || "Reconciliation check failed.");
    } finally {
      setReconcileLoading(false);
    }
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-100">Partner Payouts</h1>
            <p className="text-sm text-slate-400 mt-1">
              Preview monthly settlements, create currency-isolated batches, approve payouts, and record external transfer references.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/admin/partner-payouts/batches"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700"
            >
              <Layers className="w-4 h-4" aria-hidden="true" />
              <span>Batches</span>
            </Link>
            <Link
              href="/admin/partner-payout-profiles"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700"
            >
              <span>Payout Profiles</span>
            </Link>
            <button
              type="button"
              onClick={() => {
                setReconcileOpen(true);
                void handleRunReconcile(true);
              }}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700"
            >
              <Wrench className="w-4 h-4" aria-hidden="true" />
              <span>Reconcile Payouts</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setPreviewResult(null);
                setBatchError(null);
                setBatchModalOpen(true);
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium bg-sky-700 hover:bg-sky-600 text-white transition-colors"
            >
              <Plus className="w-4 h-4" aria-hidden="true" />
              <span>Create Settlement Batch</span>
            </button>
          </div>
        </div>

        {bannerSuccess && (
          <div className="rounded-lg border border-emerald-700/60 bg-emerald-950/60 p-4 flex items-center justify-between gap-3">
            <div className="flex items-center gap-2.5 text-sm text-emerald-200">
              <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{bannerSuccess}</span>
            </div>
            <button
              type="button"
              onClick={() => setBannerSuccess(null)}
              aria-label="Dismiss notification"
              className="text-emerald-300 hover:text-white p-1"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}

        {errorMessage && (
          <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-4 flex items-center gap-3 text-sm text-red-200">
            <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Currency-Isolated Stats */}
        {stats && (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-1">
              <div className="text-xs text-slate-400">Pending Review / Approved</div>
              <div className="text-2xl font-bold text-slate-100">
                {stats.pending_review_count + stats.approved_count + stats.processing_count}
              </div>
              <div className="text-xs text-slate-400">
                {stats.pending_review_count} review · {stats.approved_count} approved · {stats.processing_count} processing
              </div>
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-1">
              <div className="text-xs text-slate-400">Completed Paid Payouts</div>
              <div className="text-2xl font-bold text-emerald-300">{stats.paid_count}</div>
              <div className="text-xs text-slate-400">
                {stats.on_hold_count} on hold · {stats.failed_count} failed · {stats.post_payout_discrepancy_count} flagged
              </div>
            </div>

            {stats.currencies.map((cur) => (
              <div key={cur.currency} className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-1">
                <div className="flex items-center justify-between text-xs text-slate-400">
                  <span>{cur.currency.toUpperCase()} Settled Total</span>
                  <span className="uppercase font-semibold text-sky-300">{cur.currency}</span>
                </div>
                <div className="text-2xl font-bold text-slate-100">{cur.paid_total_display}</div>
                <div className="text-xs text-slate-400">
                  Review: {cur.pending_review_display} · Approved: {cur.approved_display}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Filter Bar */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label htmlFor="admin-payout-search" className="sr-only">
              Search payout reference or partner
            </label>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
              <input
                id="admin-payout-search"
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search reference, partner, payment ref..."
                className="w-full pl-9 pr-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="admin-payout-status" className="sr-only">
              Filter by payout status
            </label>
            <select
              id="admin-payout-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              {STATUS_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="admin-payout-currency" className="sr-only">
              Filter by currency
            </label>
            <select
              id="admin-payout-currency"
              value={currencyFilter}
              onChange={(e) => {
                setCurrencyFilter(e.target.value);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <option value="">All Currencies</option>
              <option value="inr">INR (₹)</option>
              <option value="usd">USD ($)</option>
            </select>
          </div>

          <div>
            <label htmlFor="admin-payout-sort" className="sr-only">
              Sort payouts
            </label>
            <select
              id="admin-payout-sort"
              value={sortOrder}
              onChange={(e) => {
                setSortOrder(e.target.value as PartnerPayoutSortMode);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              <option value="newest">Newest First</option>
              <option value="oldest">Oldest First</option>
              <option value="highest_amount">Highest Amount</option>
              <option value="lowest_amount">Lowest Amount</option>
            </select>
          </div>
        </div>

        {/* Payouts Table */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
          {loading ? (
            <div className="p-10 flex items-center justify-center gap-3 text-slate-300 text-sm">
              <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
              <span>Loading partner payouts...</span>
            </div>
          ) : items.length === 0 ? (
            <div className="p-10 text-center space-y-2">
              <Wallet className="w-8 h-8 text-slate-500 mx-auto" aria-hidden="true" />
              <p className="text-sm font-medium text-slate-200">No payouts match your filters</p>
              <p className="text-xs text-slate-400">
                Use “Create Settlement Batch” to preview eligible commissions and generate a monthly payout batch.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-800 text-sm">
                <thead className="bg-slate-950/60 text-left text-xs uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="px-4 py-3 font-medium">Reference / Batch</th>
                    <th className="px-4 py-3 font-medium">Partner</th>
                    <th className="px-4 py-3 font-medium">Period</th>
                    <th className="px-4 py-3 font-medium">Net Amount</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">External Ref</th>
                    <th className="px-4 py-3 font-medium text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 text-slate-200">
                  {items.map((p) => (
                    <tr key={p.id} className="hover:bg-slate-800/40 transition-colors">
                      <td className="px-4 py-3.5 align-top">
                        <div className="font-mono text-xs text-sky-300 font-semibold">{p.payout_reference}</div>
                        {p.batch_reference && (
                          <div className="text-[11px] text-slate-400 font-mono mt-0.5">{p.batch_reference}</div>
                        )}
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <div className="font-medium text-slate-100">{p.partner_business_name}</div>
                        <div className="text-xs text-slate-400 font-mono">{p.masked_destination_snapshot}</div>
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs text-slate-300 whitespace-nowrap">
                        <div>{formatAdminDate(p.settlement_period_start)}</div>
                        <div className="text-slate-400">to {formatAdminDate(p.settlement_period_end)}</div>
                      </td>
                      <td className="px-4 py-3.5 align-top whitespace-nowrap">
                        <div className="font-semibold text-slate-100">{p.net_payout_display}</div>
                        <div className="text-xs text-slate-400">
                          {p.entry_count} {p.entry_count === 1 ? "entry" : "entries"}
                        </div>
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <AdminPartnerPayoutStatusBadge status={p.status} />
                        {p.post_payout_discrepancy && (
                          <div className="mt-1 inline-flex items-center gap-1 text-[11px] text-amber-300">
                            <AlertTriangle className="w-3 h-3" aria-hidden="true" />
                            <span>Post-payout discrepancy</span>
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs font-mono text-slate-300">
                        {p.external_payment_reference || "—"}
                      </td>
                      <td className="px-4 py-3.5 align-top text-right whitespace-nowrap">
                        <Link
                          href={`/admin/partner-payouts/${p.id}`}
                          className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium bg-sky-700 hover:bg-sky-600 text-white transition-colors"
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

      {/* Settlement Preview & Batch Creation Modal */}
      {batchModalOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4 overflow-y-auto"
          role="dialog"
          aria-modal="true"
          aria-labelledby="settlement-preview-title"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl max-w-3xl w-full p-6 space-y-5 my-8">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h2 id="settlement-preview-title" className="text-lg font-bold text-slate-100 flex items-center gap-2">
                  <CalendarRange className="w-5 h-5 text-sky-400" aria-hidden="true" />
                  <span>Monthly Settlement Preview &amp; Batch Creation</span>
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  Run a read-only preview first to verify eligible partners and inspect any excluded commissions before creating a batch.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setBatchModalOpen(false)}
                aria-label="Close modal"
                className="text-slate-400 hover:text-slate-200 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {batchError && (
              <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-3 text-xs text-red-200">
                {batchError}
              </div>
            )}

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label htmlFor="batch-currency" className="block text-xs font-medium text-slate-300 mb-1">
                  Currency (Isolated)
                </label>
                <select
                  id="batch-currency"
                  value={previewCurrency}
                  onChange={(e) => {
                    setPreviewCurrency(e.target.value as "inr" | "usd");
                    setPreviewResult(null);
                  }}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                >
                  <option value="inr">INR (₹)</option>
                  <option value="usd">USD ($)</option>
                </select>
              </div>
              <div>
                <label htmlFor="batch-period-start" className="block text-xs font-medium text-slate-300 mb-1">
                  Period Start (UTC)
                </label>
                <input
                  id="batch-period-start"
                  type="date"
                  value={periodStart}
                  onChange={(e) => {
                    setPeriodStart(e.target.value);
                    setPreviewResult(null);
                  }}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                />
              </div>
              <div>
                <label htmlFor="batch-period-end" className="block text-xs font-medium text-slate-300 mb-1">
                  Period End (UTC)
                </label>
                <input
                  id="batch-period-end"
                  type="date"
                  value={periodEnd}
                  onChange={(e) => {
                    setPeriodEnd(e.target.value);
                    setPreviewResult(null);
                  }}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                />
              </div>
            </div>

            <div className="flex items-center justify-end">
              <button
                type="button"
                onClick={handleRunPreview}
                disabled={previewLoading}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-sky-700 hover:bg-sky-600 text-white disabled:opacity-50"
              >
                {previewLoading && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                <span>Run Dry-Run Preview</span>
              </button>
            </div>

            {previewResult && (
              <div className="space-y-4 border-t border-slate-800 pt-4">
                {previewResult.policy_ready === false && (
                  <div className="rounded-lg border border-rose-500/40 bg-rose-950/30 p-3 text-xs text-rose-200 space-y-1">
                    <div className="font-semibold">Payout policy fail-closed warning</div>
                    {(previewResult.policy_warnings || []).map((warn) => (
                      <div key={warn}>{warn}</div>
                    ))}
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-400">Eligible Partners</div>
                    <div className="text-lg font-bold text-slate-100">{previewResult.eligible_partner_count}</div>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-400">Eligible Entries</div>
                    <div className="text-lg font-bold text-slate-100">{previewResult.eligible_entry_count}</div>
                  </div>
                  <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                    <div className="text-xs text-slate-400">Total Batch Payout</div>
                    <div className="text-lg font-bold text-emerald-300">{previewResult.total_payout_display}</div>
                  </div>
                </div>
                <div className="text-xs text-slate-400 flex flex-wrap items-center gap-4">
                  <span>
                    Hold window:{" "}
                    <strong className="text-slate-200">
                      {previewResult.hold_days_configured !== null && previewResult.hold_days_configured !== undefined
                        ? `${previewResult.hold_days_configured} days`
                        : "Unset (blocked)"}
                    </strong>
                  </span>
                  <span>
                    Minimum {previewResult.currency.toUpperCase()} threshold:{" "}
                    <strong className="text-slate-200">
                      {previewResult.minimum_threshold_display || "Unset (blocked)"}
                    </strong>
                  </span>
                </div>

                {previewResult.included_partners.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
                      Included Partners ({previewResult.included_partners.length})
                    </h3>
                    <div className="max-h-48 overflow-y-auto border border-slate-800 rounded-lg divide-y divide-slate-800">
                      {previewResult.included_partners.map((inc) => (
                        <div key={inc.partner_id} className="p-3 flex items-center justify-between text-xs">
                          <div>
                            <div className="font-semibold text-slate-100">
                              {inc.partner_business_name}{" "}
                              <span className="font-mono text-slate-400">({inc.partner_reference})</span>
                            </div>
                            <div className="text-slate-400 font-mono">
                              {inc.masked_destination} · {inc.entry_count} entries
                            </div>
                          </div>
                          <div className="font-bold text-emerald-300">{inc.net_payout_display}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {previewResult.excluded_items.length > 0 && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-amber-300">
                      Excluded Commissions ({previewResult.excluded_items.length})
                    </h3>
                    <div className="max-h-48 overflow-y-auto border border-amber-900/50 bg-amber-950/20 rounded-lg divide-y divide-slate-800">
                      {previewResult.excluded_items.map((exc, idx) => (
                        <div key={`${exc.commission_entry_id || idx}`} className="p-3 text-xs space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-slate-100">
                              {exc.partner_business_name || exc.partner_reference || "Partner"}{" "}
                              {exc.commission_reference ? `· ${exc.commission_reference}` : ""}
                            </span>
                            <span className="font-mono text-amber-200">{exc.reason_code}</span>
                          </div>
                          <p className="text-slate-300">{exc.reason_detail}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {previewResult.included_partners.length > 0 && (
                  <div className="space-y-3 border-t border-slate-800 pt-4">
                    <label className="flex items-center gap-2 text-xs text-slate-200">
                      <input
                        type="checkbox"
                        checked={submitForReview}
                        onChange={(e) => setSubmitForReview(e.target.checked)}
                        className="rounded border-slate-600 bg-slate-950"
                      />
                      <span>Create payouts directly in Pending Review status (uncheck for Draft)</span>
                    </label>
                    <div>
                      <label htmlFor="batch-notes" className="block text-xs font-medium text-slate-300 mb-1">
                        Batch Notes (Optional)
                      </label>
                      <input
                        id="batch-notes"
                        type="text"
                        maxLength={2000}
                        value={batchNotes}
                        onChange={(e) => setBatchNotes(e.target.value)}
                        placeholder="e.g., November 2026 INR settlement cycle"
                        className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                      />
                    </div>
                    <div className="flex items-center justify-end gap-2">
                      <button
                        type="button"
                        onClick={() => setBatchModalOpen(false)}
                        className="px-4 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-200"
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        disabled={batchCreating}
                        onClick={handleCreateBatch}
                        className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-emerald-700 hover:bg-emerald-600 text-white disabled:opacity-50"
                      >
                        {batchCreating && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                        <span>Create Payout Batch ({previewResult.total_payout_display})</span>
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Reconciliation Modal */}
      {reconcileOpen && (
        <div
          className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4 overflow-y-auto"
          role="dialog"
          aria-modal="true"
          aria-labelledby="reconcile-payouts-title"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl max-w-2xl w-full p-6 space-y-4 my-8">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="reconcile-payouts-title" className="text-lg font-bold text-slate-100">
                  Payout Reconciliation Check
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Detects item sum mismatches, paid payouts missing external payment references, and post-payout reversals.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setReconcileOpen(false)}
                aria-label="Close modal"
                className="text-slate-400 hover:text-slate-200 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {reconcileError && (
              <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-3 text-xs text-red-200">
                {reconcileError}
              </div>
            )}

            {reconcileLoading ? (
              <div className="py-8 flex items-center justify-center gap-2 text-sm text-slate-300">
                <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
                <span>Scanning payout records...</span>
              </div>
            ) : (
              reconcileResult && (
                <div className="space-y-4">
                  <div className="grid grid-cols-3 gap-3 text-center">
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-xs text-slate-400">Mode</div>
                      <div className="text-sm font-bold text-slate-100 mt-0.5">
                        {reconcileResult.dry_run ? "Dry Run" : "Applied"}
                      </div>
                    </div>
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-xs text-slate-400">Scanned Payouts</div>
                      <div className="text-sm font-bold text-slate-100 mt-0.5">{reconcileResult.scanned_payouts}</div>
                    </div>
                    <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                      <div className="text-xs text-slate-400">Discrepancies</div>
                      <div className="text-sm font-bold text-amber-300 mt-0.5">
                        {reconcileResult.discrepancies_found}
                      </div>
                    </div>
                  </div>

                  {reconcileResult.items.length === 0 ? (
                    <div className="rounded-lg border border-emerald-800/60 bg-emerald-950/30 p-4 text-xs text-emerald-200">
                      No payout discrepancies detected.
                    </div>
                  ) : (
                    <div className="max-h-60 overflow-y-auto border border-slate-800 rounded-lg divide-y divide-slate-800">
                      {reconcileResult.items.map((d, i) => (
                        <div key={`${d.payout_id || i}`} className="p-3 text-xs space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-mono text-sky-300">{d.payout_reference || d.discrepancy_type}</span>
                            <span className="uppercase text-amber-300 font-semibold">{d.severity}</span>
                          </div>
                          <p className="text-slate-200">{d.summary}</p>
                        </div>
                      ))}
                    </div>
                  )}

                  <div className="flex items-center justify-end gap-2">
                    {reconcileResult.dry_run && reconcileResult.discrepancies_found > 0 && (
                      <button
                        type="button"
                        onClick={() => void handleRunReconcile(false)}
                        className="px-4 py-2 rounded-lg text-sm font-medium bg-sky-700 hover:bg-sky-600 text-white"
                      >
                        Flag Discrepancies for Review
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setReconcileOpen(false)}
                      className="px-4 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-200"
                    >
                      Close
                    </button>
                  </div>
                </div>
              )
            )}
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
