"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Receipt,
  RefreshCw,
  Search,
  Wrench,
  X,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import {
  ADMIN_COMMISSION_ENTRY_TYPE_LABELS,
  AdminPartnerCommissionStatusBadge,
} from "@/components/admin/AdminPartnerCommissionStatusBadge";
import { api } from "@/lib/api";
import type {
  AdminPartnerCommissionListItem,
  AdminPartnerCommissionReconcileResponse,
  AdminPartnerCommissionStats,
  PartnerCommissionSortMode,
} from "@/types";

const ENTRY_TYPE_OPTIONS = [
  { value: "", label: "All Types" },
  { value: "first_payment", label: "First Payment (50%)" },
  { value: "recurring_payment", label: "Recurring (20%)" },
  { value: "refund_reversal", label: "Refund Reversal" },
  { value: "chargeback_reversal", label: "Chargeback Reversal" },
  { value: "adjustment", label: "Manual Adjustment" },
] as const;

const STATUS_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "pending", label: "Pending" },
  { value: "eligible", label: "Eligible" },
  { value: "held", label: "Held" },
  { value: "settled", label: "Settled" },
  { value: "reversed", label: "Reversed" },
  { value: "adjusted", label: "Adjusted" },
  { value: "voided", label: "Voided" },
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

export default function AdminPartnerCommissionsPage() {
  const [items, setItems] = useState<AdminPartnerCommissionListItem[]>([]);
  const [stats, setStats] = useState<AdminPartnerCommissionStats | null>(null);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [entryTypeFilter, setEntryTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [currencyFilter, setCurrencyFilter] = useState("");
  const [reviewOnly, setReviewOnly] = useState(false);
  const [sortOrder, setSortOrder] = useState<PartnerCommissionSortMode>("newest");

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Reconciliation modal state
  const [reconcileOpen, setReconcileOpen] = useState(false);
  const [reconcileLoading, setReconcileLoading] = useState(false);
  const [reconcileResult, setReconcileResult] = useState<AdminPartnerCommissionReconcileResponse | null>(null);
  const [reconcileError, setReconcileError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadCommissions = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getAdminPartnerCommissions({
        search: debouncedSearch || undefined,
        entry_type: entryTypeFilter || undefined,
        status: statusFilter || undefined,
        currency: currencyFilter || undefined,
        requires_review: reviewOnly ? true : undefined,
        sort: sortOrder,
        page,
        page_size: 20,
      });
      setItems(res.items);
      setStats(res.stats);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load commission ledger.");
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, entryTypeFilter, statusFilter, currencyFilter, reviewOnly, sortOrder, page]);

  useEffect(() => {
    loadCommissions();
  }, [loadCommissions]);

  const handleRunReconcile = async (dryRun: boolean) => {
    try {
      setReconcileLoading(true);
      setReconcileError(null);
      const res = await api.reconcileAdminPartnerCommissions({
        dry_run: dryRun,
        limit: 500,
      });
      setReconcileResult(res);
      if (!dryRun) {
        await loadCommissions();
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
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl font-bold text-white tracking-tight">
              Partner Commissions
            </h1>
            <p className="text-sm text-slate-400">
              Audit immutable commission entries, currency-isolated totals, reversals, and reconciliation repairs.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={loadCommissions}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-slate-200 text-xs font-semibold transition-colors disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setReconcileOpen(true);
                setReconcileResult(null);
                setReconcileError(null);
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-sky-700 hover:bg-sky-600 text-white text-xs font-semibold shadow-sm transition-colors"
            >
              <Wrench className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Reconcile Ledger</span>
            </button>
          </div>
        </header>

        {/* Currency-Isolated Admin Summary Cards */}
        {stats && stats.currencies.length > 0 && (
          <section aria-label="Currency Separated Commission Totals" className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {stats.currencies.map((bucket) => (
              <div
                key={bucket.currency}
                className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 space-y-3.5"
              >
                <div className="flex items-center justify-between border-b border-slate-800 pb-2.5">
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded-md bg-sky-950 border border-sky-800 text-sky-300 text-xs font-bold uppercase">
                      {bucket.currency}
                    </span>
                    <span className="text-sm font-semibold text-slate-200">
                      {bucket.currency.toUpperCase()} Totals
                    </span>
                  </div>
                  <span className="text-xs text-slate-400">
                    {bucket.total_entries} entries
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                    <p className="text-slate-400">Net Recorded</p>
                    <p className="mt-1 text-base font-bold text-white">{bucket.net_recorded_display}</p>
                  </div>
                  <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                    <p className="text-emerald-300">Gross Earned</p>
                    <p className="mt-1 text-base font-bold text-emerald-200">{bucket.gross_earned_display}</p>
                  </div>
                  <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                    <p className="text-amber-300">Pending / Held</p>
                    <p className="mt-1 text-base font-bold text-amber-200">{bucket.pending_display}</p>
                    <p className="mt-0.5 text-[11px] text-amber-300/80">Held: {bucket.held_display}</p>
                  </div>
                  <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                    <p className="text-rose-300">Reversed</p>
                    <p className="mt-1 text-base font-bold text-rose-200">{bucket.reversed_display}</p>
                  </div>
                </div>
              </div>
            ))}
          </section>
        )}

        {/* Counters Row */}
        {stats && (
          <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <p className="text-xs text-slate-400">Total Entries</p>
              <p className="mt-1 text-xl font-bold text-white">{stats.total_entries}</p>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <p className="text-xs text-emerald-300">First Payments</p>
              <p className="mt-1 text-xl font-bold text-white">{stats.first_payment_count}</p>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <p className="text-xs text-sky-300">Recurring</p>
              <p className="mt-1 text-xl font-bold text-white">{stats.recurring_payment_count}</p>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <p className="text-xs text-orange-300">Held</p>
              <p className="mt-1 text-xl font-bold text-white">{stats.held_count}</p>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <p className="text-xs text-rose-300">Reversals</p>
              <p className="mt-1 text-xl font-bold text-white">{stats.reversal_count}</p>
            </div>
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-3.5">
              <p className="text-xs text-amber-300">Needs Review</p>
              <p className="mt-1 text-xl font-bold text-white">{stats.requires_admin_review_count}</p>
            </div>
          </section>
        )}

        {/* Filter Controls */}
        <section className="bg-slate-900 border border-slate-800 rounded-2xl p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <div className="lg:col-span-2">
            <label htmlFor="admin-comm-search" className="block text-xs font-semibold text-slate-300 mb-1">
              Search reference, partner, organization, or payment ID
            </label>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
              <input
                id="admin-comm-search"
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="COMM-2026-..., PART-..., or customer org"
                className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="admin-comm-type" className="block text-xs font-semibold text-slate-300 mb-1">
              Entry Type
            </label>
            <select
              id="admin-comm-type"
              value={entryTypeFilter}
              onChange={(e) => {
                setEntryTypeFilter(e.target.value);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              {ENTRY_TYPE_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label htmlFor="admin-comm-status" className="block text-xs font-semibold text-slate-300 mb-1">
              Status
            </label>
            <select
              id="admin-comm-status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-500"
            >
              {STATUS_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col justify-between gap-2">
            <div>
              <label htmlFor="admin-comm-currency" className="block text-xs font-semibold text-slate-300 mb-1">
                Currency & Sort
              </label>
              <div className="flex gap-2">
                <select
                  id="admin-comm-currency"
                  value={currencyFilter}
                  onChange={(e) => {
                    setCurrencyFilter(e.target.value);
                    setPage(1);
                  }}
                  className="w-24 px-2 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white"
                >
                  <option value="">All</option>
                  <option value="usd">USD</option>
                  <option value="inr">INR</option>
                </select>
                <select
                  aria-label="Sort order"
                  value={sortOrder}
                  onChange={(e) => {
                    setSortOrder(e.target.value as PartnerCommissionSortMode);
                    setPage(1);
                  }}
                  className="flex-1 px-2 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white"
                >
                  <option value="newest">Newest</option>
                  <option value="oldest">Oldest</option>
                  <option value="highest_amount">Highest</option>
                  <option value="lowest_amount">Lowest</option>
                </select>
              </div>
            </div>
            <label className="inline-flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={reviewOnly}
                onChange={(e) => {
                  setReviewOnly(e.target.checked);
                  setPage(1);
                }}
                className="rounded border-slate-600 bg-slate-950 text-sky-500"
              />
              <span>Requires admin review only</span>
            </label>
          </div>
        </section>

        {errorMessage && (
          <div className="rounded-2xl bg-red-950/60 border border-red-800 p-4 flex items-start gap-3 text-red-200 text-sm">
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Ledger Table */}
        <section className="bg-slate-900 border border-slate-800 rounded-2xl overflow-hidden">
          {loading ? (
            <div className="p-12 flex flex-col items-center justify-center gap-3 text-slate-400">
              <Loader2 className="w-7 h-7 animate-spin text-sky-400" aria-hidden="true" />
              <p className="text-sm">Loading partner commissions...</p>
            </div>
          ) : items.length === 0 ? (
            <div className="p-12 text-center space-y-3 text-slate-400">
              <Receipt className="w-9 h-9 mx-auto text-slate-500" aria-hidden="true" />
              <p className="text-sm font-semibold text-slate-200">No commission ledger entries found</p>
              <p className="text-xs text-slate-400">
                Try adjusting your filters or run a reconciliation check to verify payment attribution.
              </p>
            </div>
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse text-sm">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-950/70 text-[11px] font-bold uppercase tracking-wider text-slate-400">
                      <th className="px-4 py-3">Reference</th>
                      <th className="px-4 py-3">Partner</th>
                      <th className="px-4 py-3">Customer Org</th>
                      <th className="px-4 py-3">Type</th>
                      <th className="px-4 py-3 text-right">Eligible</th>
                      <th className="px-4 py-3 text-right">Commission</th>
                      <th className="px-4 py-3">Status</th>
                      <th className="px-4 py-3">Date</th>
                      <th className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {items.map((row) => (
                      <tr key={row.id} className="hover:bg-slate-800/40 transition-colors">
                        <td className="px-4 py-3.5 font-mono text-xs font-semibold text-white">
                          <div>{row.entry_reference}</div>
                          {row.requires_admin_review && (
                            <span className="inline-block mt-1 px-1.5 py-0.5 rounded bg-amber-950 text-amber-200 border border-amber-700 text-[10px] font-semibold">
                              Needs Review
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="text-slate-100 font-medium">{row.partner_business_name}</div>
                          <div className="text-xs text-slate-400 font-mono">{row.partner_reference}</div>
                        </td>
                        <td className="px-4 py-3.5 text-slate-200">
                          <div>{row.customer_organization_name}</div>
                          <div className="text-xs text-slate-400 uppercase">{row.provider}</div>
                        </td>
                        <td className="px-4 py-3.5 text-xs text-slate-300">
                          {ADMIN_COMMISSION_ENTRY_TYPE_LABELS[row.entry_type] || row.entry_type}
                        </td>
                        <td className="px-4 py-3.5 text-right text-slate-300">
                          {row.eligible_amount_display}
                        </td>
                        <td
                          className={`px-4 py-3.5 text-right font-bold ${
                            row.commission_amount_minor < 0 ? "text-rose-300" : "text-emerald-300"
                          }`}
                        >
                          {row.commission_amount_display}
                        </td>
                        <td className="px-4 py-3.5">
                          <AdminPartnerCommissionStatusBadge status={row.status} />
                        </td>
                        <td className="px-4 py-3.5 text-xs text-slate-400">
                          {formatAdminDate(row.created_at)}
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <Link
                            href={`/admin/partner-commissions/${row.id}`}
                            className="inline-flex items-center gap-1 text-xs font-semibold text-sky-400 hover:text-sky-300"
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

              {totalPages > 1 && (
                <div className="px-4 py-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400">
                  <span>
                    Page <strong className="text-white">{page}</strong> of{" "}
                    <strong className="text-white">{totalPages}</strong> ({total} entries)
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => setPage((p) => Math.max(1, p - 1))}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-200 disabled:opacity-40"
                    >
                      <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Previous</span>
                    </button>
                    <button
                      type="button"
                      disabled={page >= totalPages}
                      onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700 text-slate-200 disabled:opacity-40"
                    >
                      <span>Next</span>
                      <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </section>

        {/* Reconciliation Modal */}
        {reconcileOpen && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="reconcile-dialog-title"
            className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4"
          >
            <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-2xl w-full p-6 space-y-5 shadow-2xl max-h-[90vh] overflow-y-auto">
              <div className="flex items-start justify-between gap-4">
                <div>
                  <h2 id="reconcile-dialog-title" className="text-lg font-bold text-white">
                    Commission Ledger Reconciliation
                  </h2>
                  <p className="text-xs text-slate-400 mt-1">
                    Always run a read-only dry-run audit first to inspect discrepancies before applying repairs.
                  </p>
                </div>
                <button
                  type="button"
                  aria-label="Close reconciliation modal"
                  onClick={() => setReconcileOpen(false)}
                  className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
                >
                  <X className="w-4 h-4" aria-hidden="true" />
                </button>
              </div>

              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={reconcileLoading}
                  onClick={() => handleRunReconcile(true)}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-600 text-white text-xs font-semibold disabled:opacity-50"
                >
                  {reconcileLoading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
                  <span>Run Dry-Run Audit</span>
                </button>
                <button
                  type="button"
                  disabled={reconcileLoading}
                  onClick={() => handleRunReconcile(false)}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-sky-700 hover:bg-sky-600 text-white text-xs font-semibold disabled:opacity-50"
                >
                  <span>Apply Idempotent Repairs</span>
                </button>
              </div>

              {reconcileError && (
                <div className="rounded-xl bg-red-950/60 border border-red-800 p-3 text-xs text-red-200">
                  {reconcileError}
                </div>
              )}

              {reconcileResult && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <p className="text-slate-400">Mode</p>
                      <p className="mt-1 font-bold text-white">
                        {reconcileResult.dry_run ? "Dry Run" : "Repaired"}
                      </p>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <p className="text-slate-400">TXs Scanned</p>
                      <p className="mt-1 font-bold text-white">{reconcileResult.scanned_transactions}</p>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <p className="text-slate-400">Discrepancies</p>
                      <p className="mt-1 font-bold text-amber-300">{reconcileResult.discrepancies_found}</p>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <p className="text-slate-400">Repairs Applied</p>
                      <p className="mt-1 font-bold text-emerald-300">{reconcileResult.repairs_applied}</p>
                    </div>
                  </div>

                  {reconcileResult.items.length === 0 ? (
                    <div className="rounded-xl bg-emerald-950/40 border border-emerald-800 p-4 flex items-center gap-2.5 text-xs text-emerald-200">
                      <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
                      <span>All inspected transactions and commission ledger entries reconcile cleanly.</span>
                    </div>
                  ) : (
                    <div className="divide-y divide-slate-800 border border-slate-800 rounded-xl overflow-hidden max-h-64 overflow-y-auto">
                      {reconcileResult.items.map((item, idx) => (
                        <div key={idx} className="p-3 bg-slate-950/70 text-xs space-y-1">
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono font-semibold text-amber-300">
                              {item.discrepancy_type}
                            </span>
                            <span className="text-slate-400">{item.repair_outcome}</span>
                          </div>
                          <p className="text-slate-200">{item.summary}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
