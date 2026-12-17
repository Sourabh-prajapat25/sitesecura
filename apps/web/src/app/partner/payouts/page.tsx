"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Banknote,
  ChevronLeft,
  ChevronRight,
  Info,
  Landmark,
  Loader2,
  RefreshCw,
  Search,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import {
  PartnerPayoutProfileStatusBadge,
  PartnerPayoutStatusBadge,
} from "@/components/partner/PartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type {
  PartnerPayoutCurrencySummary,
  PartnerPayoutListResponse,
  PartnerPayoutSortMode,
  PartnerPayoutSummaryResponse,
} from "@/types";

const PAYOUT_STATUS_FILTER_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "draft", label: "Draft" },
  { value: "pending_review", label: "Pending Review" },
  { value: "approved", label: "Approved (Unpaid)" },
  { value: "processing", label: "Processing Transfer" },
  { value: "paid", label: "Paid" },
  { value: "on_hold", label: "On Hold" },
  { value: "rejected", label: "Rejected" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
] as const;

function formatDate(iso?: string | null): string {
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

export default function PartnerPayoutsPage() {
  const [summary, setSummary] = useState<PartnerPayoutSummaryResponse | null>(null);
  const [listData, setListData] = useState<PartnerPayoutListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [currencyFilter, setCurrencyFilter] = useState("");
  const [sortOrder, setSortOrder] = useState<PartnerPayoutSortMode>("newest");
  const [page, setPage] = useState(1);

  const loadPayouts = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const [sumRes, listRes] = await Promise.all([
        api.getPartnerPayoutSummary(),
        api.getPartnerPayouts({
          status: statusFilter || undefined,
          currency: currencyFilter || undefined,
          search: appliedSearch || undefined,
          sort: sortOrder,
          page,
          page_size: 20,
        }),
      ]);
      setSummary(sumRes);
      setListData(listRes);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load payout history.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, currencyFilter, appliedSearch, sortOrder, page]);

  useEffect(() => {
    loadPayouts();
  }, [loadPayouts]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  };

  const currencies: PartnerPayoutCurrencySummary[] =
    summary?.currencies?.length ? summary.currencies : listData?.currencies || [];
  const items = listData?.items || [];
  const total = listData?.total ?? 0;
  const totalPages = listData?.total_pages ?? 1;
  const hasFilters = Boolean(statusFilter || currencyFilter || appliedSearch);

  return (
    <PartnerLayout>
      <div className="space-y-6">
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
              Partner Payouts & Settlements
            </h1>
            <p className="text-sm text-slate-600">
              Monitor manual monthly settlements, payout status, and confirmed payment references per currency.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={loadPayouts}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-[#E5EDF5] text-xs font-semibold transition-colors disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Refresh</span>
            </button>
            <Link
              href="/partner/payout-profile"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold shadow-sm transition-colors"
            >
              <Landmark className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Payout Details</span>
            </Link>
          </div>
        </header>

        {/* Payout Profile Readiness & Policy Banner */}
        <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                Payout Profile Status:
              </span>
              <PartnerPayoutProfileStatusBadge
                status={summary?.payout_profile_status || "not_submitted"}
              />
              {summary?.payout_profile_reference && (
                <span className="font-mono text-xs text-slate-700">
                  ({summary.payout_profile_reference})
                </span>
              )}
            </div>
            <p className="text-xs text-slate-600">
              {summary?.payout_profile_status === "not_submitted"
                ? `Add your payout details to prepare for future settlements. ${summary?.hold_policy_notice || ""}`
                : summary?.hold_policy_notice}
            </p>
            {summary?.threshold_notice && (
              <p className="text-xs text-slate-600">{summary.threshold_notice}</p>
            )}
          </div>
          <Link
            href="/partner/payout-profile"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl border border-[#E5EDF5] bg-[#F7FAFC] hover:bg-slate-100 text-xs font-semibold text-[#142238] shrink-0"
          >
            <span>
              {summary?.payout_profile_status === "not_submitted"
                ? "Set Up Payout Details"
                : "Manage Payout Details"}
            </span>
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </section>

        {/* Currency-Separated Payout Summaries (Strictly separate from Commission Totals) */}
        {currencies.length > 0 && (
          <section aria-label="Payout Totals By Currency" className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {currencies.map((bucket) => (
              <div
                key={bucket.currency}
                className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-4"
              >
                <div className="flex items-center justify-between border-b border-[#E5EDF5] pb-3">
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-1 rounded-lg bg-[#EFF7FF] text-sky-800 border border-sky-200 text-xs font-bold uppercase">
                      {bucket.currency}
                    </span>
                    <h2 className="text-sm font-bold text-[#142238]">
                      {bucket.currency.toUpperCase()} Payout Totals
                    </h2>
                  </div>
                  <span className="text-xs text-slate-600">
                    {bucket.last_paid_at ? `Last paid ${formatDate(bucket.last_paid_at)}` : "No completed payout yet"}
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div className="rounded-xl bg-emerald-50/70 border border-emerald-200 p-3">
                    <p className="font-semibold text-emerald-800">Completed Paid</p>
                    <p className="mt-1 text-base font-bold text-emerald-900">{bucket.paid_total_display}</p>
                  </div>
                  <div className="rounded-xl bg-amber-50/70 border border-amber-200 p-3">
                    <p className="font-semibold text-amber-800">Pending Review</p>
                    <p className="mt-1 text-base font-bold text-amber-900">{bucket.pending_review_display}</p>
                  </div>
                  <div className="rounded-xl bg-sky-50/70 border border-sky-200 p-3">
                    <p className="font-semibold text-sky-800">Approved (Unpaid)</p>
                    <p className="mt-1 text-base font-bold text-sky-900">{bucket.approved_display}</p>
                  </div>
                  <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3">
                    <p className="font-semibold text-slate-700">Processing</p>
                    <p className="mt-1 text-base font-bold text-[#142238]">{bucket.processing_display}</p>
                  </div>
                </div>
              </div>
            ))}
          </section>
        )}

        {/* Filters */}
        <section className="bg-white rounded-2xl border border-[#E5EDF5] p-4 shadow-sm">
          <form onSubmit={handleSearchSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <div>
              <label htmlFor="partner-payout-search" className="block text-xs font-semibold text-slate-700 mb-1">
                Search reference
              </label>
              <div className="relative">
                <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  id="partner-payout-search"
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="PAYOUT-2026-... or external ref"
                  className="w-full pl-9 pr-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                />
              </div>
            </div>
            <div>
              <label htmlFor="partner-payout-status" className="block text-xs font-semibold text-slate-700 mb-1">
                Status
              </label>
              <select
                id="partner-payout-status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
              >
                {PAYOUT_STATUS_FILTER_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="partner-payout-currency" className="block text-xs font-semibold text-slate-700 mb-1">
                Currency
              </label>
              <select
                id="partner-payout-currency"
                value={currencyFilter}
                onChange={(e) => {
                  setCurrencyFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
              >
                <option value="">All Currencies</option>
                <option value="usd">USD</option>
                <option value="inr">INR</option>
              </select>
            </div>
            <div>
              <label htmlFor="partner-payout-sort" className="block text-xs font-semibold text-slate-700 mb-1">
                Sort Order
              </label>
              <select
                id="partner-payout-sort"
                value={sortOrder}
                onChange={(e) => {
                  setSortOrder(e.target.value as PartnerPayoutSortMode);
                  setPage(1);
                }}
                className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
              >
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
                <option value="highest_amount">Highest amount</option>
                <option value="lowest_amount">Lowest amount</option>
              </select>
            </div>
          </form>
        </section>

        {errorMessage && (
          <div className="rounded-2xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-red-900 text-sm">
            <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* List / Empty State */}
        {loading ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-12 flex flex-col items-center gap-3 text-slate-600">
            <Loader2 className="w-7 h-7 animate-spin text-sky-700" aria-hidden="true" />
            <p className="text-sm font-medium">Loading payout history...</p>
          </div>
        ) : items.length === 0 ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-8 sm:p-12 text-center space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-[#EFF7FF] border border-sky-200 flex items-center justify-center mx-auto text-sky-700">
              <Banknote className="w-6 h-6" aria-hidden="true" />
            </div>
            <div className="max-w-md mx-auto space-y-1.5">
              <h2 className="text-base font-bold text-[#142238]">
                {hasFilters ? "No Matching Payouts" : "No Payouts Recorded Yet"}
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                {hasFilters
                  ? "No payouts match your selected filters."
                  : "Your payout history will appear here after your first eligible commission is included in a settlement."}
              </p>
            </div>
            <div className="pt-1 flex flex-wrap justify-center gap-2.5">
              <Link
                href="/partner/payout-profile"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold shadow-sm transition-colors"
              >
                <span>Set Up Payout Details</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
              <Link
                href="/partner/commissions"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl border border-[#E5EDF5] bg-white hover:bg-slate-50 text-[#142238] text-xs font-semibold"
              >
                <span>View Commission Ledger</span>
              </Link>
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] shadow-sm overflow-hidden">
            <div className="hidden md:block overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-[#E5EDF5] bg-[#F7FAFC] text-[11px] font-bold uppercase tracking-wider text-slate-600">
                    <th className="px-4 py-3">Payout Ref</th>
                    <th className="px-4 py-3">Settlement Period</th>
                    <th className="px-4 py-3">Destination</th>
                    <th className="px-4 py-3 text-right">Net Payout</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Paid Date</th>
                    <th className="px-4 py-3 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EDF5]">
                  {items.map((row) => (
                    <tr key={row.id} className="hover:bg-[#F7FAFC]/70 transition-colors">
                      <td className="px-4 py-3.5 font-mono text-xs font-bold text-[#142238]">
                        {row.payout_reference}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-700">
                        {formatDate(row.settlement_period_start)} – {formatDate(row.settlement_period_end)}
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-700">
                        {row.masked_destination_snapshot}
                      </td>
                      <td className="px-4 py-3.5 text-right font-bold text-[#142238]">
                        {row.net_payout_display}
                      </td>
                      <td className="px-4 py-3.5">
                        <PartnerPayoutStatusBadge status={row.status} />
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-600">
                        {formatDate(row.paid_at)}
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Link
                          href={`/partner/payouts/${row.id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:text-sky-900"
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

            <div className="md:hidden divide-y divide-[#E5EDF5]">
              {items.map((row) => (
                <Link
                  key={row.id}
                  href={`/partner/payouts/${row.id}`}
                  className="block p-4 space-y-2 hover:bg-[#F7FAFC]"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-[#142238]">{row.payout_reference}</span>
                    <span className="text-sm font-bold text-[#142238]">{row.net_payout_display}</span>
                  </div>
                  <div className="flex items-center justify-between gap-2 text-xs text-slate-600">
                    <span>{row.masked_destination_snapshot}</span>
                    <PartnerPayoutStatusBadge status={row.status} />
                  </div>
                </Link>
              ))}
            </div>

            {totalPages > 1 && (
              <div className="px-4 py-3 border-t border-[#E5EDF5] flex items-center justify-between text-xs text-slate-600">
                <span>
                  Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({total} payouts)
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white text-[#142238] font-semibold disabled:opacity-40"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                    <span>Previous</span>
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white text-[#142238] font-semibold disabled:opacity-40"
                  >
                    <span>Next</span>
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Clear Financial Status Explanations */}
        <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-[#142238]">
            <div className="flex items-center gap-2">
              <Info className="w-4 h-4 text-sky-700" aria-hidden="true" />
              <h2 className="text-sm font-bold">How Payout Statuses Work</h2>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-xs font-semibold">
              <Link href="/partners/terms" className="text-sky-700 underline hover:text-sky-900">
                Partner Program Terms
              </Link>
              <a href="mailto:support@sitesecura.com" className="text-sky-700 underline hover:text-sky-900">
                support@sitesecura.com
              </a>
            </div>
          </div>
          <p className="text-xs text-slate-600 leading-relaxed">
            Payouts require verified payout details, applicable commission eligibility checks, and manual
            administrative approval before external bank or UPI transfer processing.
          </p>
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs text-slate-600">
            <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3">
              <dt className="font-bold text-[#142238]">Pending Review</dt>
              <dd className="mt-1">Included in a payout awaiting administrative review.</dd>
            </div>
            <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3">
              <dt className="font-bold text-[#142238]">Approved (Unpaid)</dt>
              <dd className="mt-1">Approved for external transfer; payment has not happened yet.</dd>
            </div>
            <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3">
              <dt className="font-bold text-[#142238]">Paid</dt>
              <dd className="mt-1">SiteSecura has recorded a completed external transfer reference.</dd>
            </div>
          </dl>
        </section>
      </div>
    </PartnerLayout>
  );
}
