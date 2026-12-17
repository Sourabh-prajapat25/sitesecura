"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Info,
  Loader2,
  RefreshCw,
  Search,
  Users,
  Wallet,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import {
  COMMISSION_ENTRY_TYPE_LABELS,
  PartnerCommissionStatusBadge,
} from "@/components/partner/PartnerCommissionStatusBadge";
import { api } from "@/lib/api";
import type {
  PartnerCommissionCurrencySummary,
  PartnerCommissionListResponse,
  PartnerCommissionSortMode,
  PartnerCommissionSummaryResponse,
} from "@/types";

const ENTRY_TYPE_FILTER_OPTIONS = [
  { value: "", label: "All Entry Types" },
  { value: "first_payment", label: "First Payment (50%)" },
  { value: "recurring_payment", label: "Recurring Payment (20%)" },
  { value: "refund_reversal", label: "Refund Reversal" },
  { value: "chargeback_reversal", label: "Chargeback Reversal" },
  { value: "adjustment", label: "Adjustment" },
] as const;

const STATUS_FILTER_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "pending", label: "Pending Verification" },
  { value: "eligible", label: "Eligible" },
  { value: "held", label: "On Hold" },
  { value: "settled", label: "Settled" },
  { value: "reversed", label: "Reversed" },
  { value: "adjusted", label: "Adjusted" },
  { value: "voided", label: "Voided" },
] as const;

const SORT_OPTIONS: Array<{ value: PartnerCommissionSortMode; label: string }> = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "highest_amount", label: "Highest amount" },
  { value: "lowest_amount", label: "Lowest amount" },
];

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

export default function PartnerCommissionsPage() {
  const [summary, setSummary] = useState<PartnerCommissionSummaryResponse | null>(null);
  const [listData, setListData] = useState<PartnerCommissionListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [entryTypeFilter, setEntryTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [currencyFilter, setCurrencyFilter] = useState("");
  const [sortOrder, setSortOrder] = useState<PartnerCommissionSortMode>("newest");
  const [page, setPage] = useState(1);

  const loadCommissions = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const [summaryRes, listRes] = await Promise.all([
        api.getPartnerCommissionSummary(),
        api.getPartnerCommissions({
          entry_type: entryTypeFilter || undefined,
          status: statusFilter || undefined,
          currency: currencyFilter || undefined,
          search: appliedSearch || undefined,
          sort: sortOrder,
          page,
          page_size: 20,
        }),
      ]);
      setSummary(summaryRes);
      setListData(listRes);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load commission activity.");
    } finally {
      setLoading(false);
    }
  }, [entryTypeFilter, statusFilter, currencyFilter, appliedSearch, sortOrder, page]);

  useEffect(() => {
    loadCommissions();
  }, [loadCommissions]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  };

  const currencies: PartnerCommissionCurrencySummary[] =
    summary?.currencies?.length ? summary.currencies : listData?.currencies || [];
  const items = listData?.items || [];
  const total = listData?.total ?? 0;
  const totalPages = listData?.total_pages ?? 1;
  const hasFilters = Boolean(entryTypeFilter || statusFilter || currencyFilter || appliedSearch);

  return (
    <PartnerLayout>
      <div className="space-y-6">
        {/* Header */}
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
              Partner Commissions
            </h1>
            <p className="text-sm text-slate-600">
              Track verified commission earnings and reversals separated strictly by billing currency.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={loadCommissions}
              disabled={loading}
              className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-[#E5EDF5] text-xs font-semibold transition-colors disabled:opacity-60"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Refresh</span>
            </button>
            <Link
              href="/partner/referrals"
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold shadow-sm transition-colors"
            >
              <Users className="w-3.5 h-3.5" aria-hidden="true" />
              <span>View My Referrals</span>
            </Link>
          </div>
        </header>

        {/* Currency-Isolated Summary Cards */}
        {currencies.length > 0 && (
          <section aria-label="Commission Totals By Currency" className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {currencies.map((bucket) => (
              <div
                key={bucket.currency}
                className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-4"
              >
                <div className="flex items-center justify-between gap-3 border-b border-[#E5EDF5] pb-3">
                  <div className="flex items-center gap-2.5">
                    <span className="inline-flex items-center justify-center px-2.5 py-1 rounded-lg bg-[#EFF7FF] text-sky-800 border border-sky-200 text-xs font-bold uppercase tracking-wider">
                      {bucket.currency}
                    </span>
                    <h2 className="text-sm font-bold text-[#142238]">
                      {bucket.currency.toUpperCase()} Commission Summary
                    </h2>
                  </div>
                  <span className="text-xs font-medium text-slate-600">
                    {bucket.total_entries} ledger {bucket.total_entries === 1 ? "entry" : "entries"}
                  </span>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-600">
                      Net Recorded
                    </p>
                    <p className="mt-1 text-lg font-bold text-[#142238]">
                      {bucket.net_recorded_display}
                    </p>
                  </div>
                  <div className="rounded-xl bg-emerald-50/70 border border-emerald-200 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-emerald-800">
                      First Payment (50%)
                    </p>
                    <p className="mt-1 text-base font-bold text-emerald-900">
                      {bucket.first_payment_display}
                    </p>
                  </div>
                  <div className="rounded-xl bg-sky-50/70 border border-sky-200 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-sky-800">
                      Recurring (20%)
                    </p>
                    <p className="mt-1 text-base font-bold text-sky-900">
                      {bucket.recurring_payment_display}
                    </p>
                  </div>
                  <div className="rounded-xl bg-rose-50/70 border border-rose-200 p-3">
                    <p className="text-[11px] font-semibold uppercase tracking-wide text-rose-800">
                      Reversed
                    </p>
                    <p className="mt-1 text-base font-bold text-rose-900">
                      {bucket.reversed_display}
                    </p>
                  </div>
                </div>
              </div>
            ))}
          </section>
        )}

        {/* Overview Metrics & Disclosure Strip */}
        <section className="bg-white rounded-2xl border border-[#E5EDF5] p-4 sm:p-5 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-5 text-xs">
            <div>
              <span className="text-slate-600 font-medium">Attributed Customers:</span>{" "}
              <strong className="text-[#142238]">{summary?.attributed_customers_count ?? 0}</strong>
            </div>
            <div>
              <span className="text-slate-600 font-medium">First-Payment Rate:</span>{" "}
              <strong className="text-[#142238]">
                {summary?.commission_rules?.first_eligible_payment_percent ??
                  summary?.commission_rules?.first_payment_rate_percent ??
                  50}%
              </strong>
            </div>
            <div>
              <span className="text-slate-600 font-medium">Recurring Rate:</span>{" "}
              <strong className="text-[#142238]">
                {summary?.commission_rules?.recurring_eligible_payment_percent ??
                  summary?.commission_rules?.recurring_payment_rate_percent ??
                  20}%
              </strong>
            </div>
          </div>
          <div className="flex items-start gap-2 text-xs text-slate-600 max-w-xl">
            <Info className="w-4 h-4 text-sky-700 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              {summary?.payout_notice ||
                "Commissions are earned on eligible settled subscription payments (excluding taxes and refunds) after verified customer attribution — not merely referral submission."}{" "}
              <Link href="/partners/terms" className="text-sky-700 underline font-semibold">
                Partner Terms
              </Link>
            </span>
          </div>
        </section>

        {/* Filters */}
        <section className="bg-white rounded-2xl border border-[#E5EDF5] p-4 shadow-sm">
          <form onSubmit={handleSearchSubmit} className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
            <div className="lg:col-span-2">
              <label htmlFor="partner-comm-search" className="block text-xs font-semibold text-slate-700 mb-1">
                Search ledger or customer
              </label>
              <div className="relative">
                <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  id="partner-comm-search"
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Reference (COMM-...) or organization"
                  className="w-full pl-9 pr-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-600"
                />
              </div>
            </div>

            <div>
              <label htmlFor="partner-comm-type" className="block text-xs font-semibold text-slate-700 mb-1">
                Entry Type
              </label>
              <select
                id="partner-comm-type"
                value={entryTypeFilter}
                onChange={(e) => {
                  setEntryTypeFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
              >
                {ENTRY_TYPE_FILTER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="partner-comm-status" className="block text-xs font-semibold text-slate-700 mb-1">
                Status
              </label>
              <select
                id="partner-comm-status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
              >
                {STATUS_FILTER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-col sm:flex-row lg:flex-col gap-2">
              <div className="flex-1">
                <label htmlFor="partner-comm-sort" className="block text-xs font-semibold text-slate-700 mb-1">
                  Sort / Currency
                </label>
                <div className="flex gap-2">
                  <select
                    id="partner-comm-currency"
                    aria-label="Filter by currency"
                    value={currencyFilter}
                    onChange={(e) => {
                      setCurrencyFilter(e.target.value);
                      setPage(1);
                    }}
                    className="w-24 px-2.5 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                  >
                    <option value="">All</option>
                    <option value="usd">USD</option>
                    <option value="inr">INR</option>
                  </select>
                  <select
                    id="partner-comm-sort"
                    value={sortOrder}
                    onChange={(e) => {
                      setSortOrder(e.target.value as PartnerCommissionSortMode);
                      setPage(1);
                    }}
                    className="flex-1 px-2.5 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                  >
                    {SORT_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>
          </form>
        </section>

        {/* Error banner */}
        {errorMessage && (
          <div className="rounded-2xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-red-900 text-sm">
            <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <div>{errorMessage}</div>
          </div>
        )}

        {/* Loading / Empty / List */}
        {loading ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-12 flex flex-col items-center justify-center gap-3 text-slate-600">
            <Loader2 className="w-7 h-7 animate-spin text-sky-700" aria-hidden="true" />
            <p className="text-sm font-medium">Loading commission ledger...</p>
          </div>
        ) : items.length === 0 ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-8 sm:p-12 text-center space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-[#EFF7FF] border border-sky-200 flex items-center justify-center mx-auto text-sky-700">
              <Wallet className="w-6 h-6" aria-hidden="true" />
            </div>
            <div className="max-w-md mx-auto space-y-1.5">
              <h2 className="text-base font-bold text-[#142238]">
                {hasFilters ? "No Matching Commission Entries" : "No Commission Activity Yet"}
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                {hasFilters
                  ? "No commission entries match your selected filters."
                  : "Your commission activity will appear here once an eligible referred customer completes a successful subscription payment."}
              </p>
            </div>
            <div className="pt-1 flex flex-wrap justify-center gap-2.5">
              {hasFilters && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchInput("");
                    setAppliedSearch("");
                    setEntryTypeFilter("");
                    setStatusFilter("");
                    setCurrencyFilter("");
                    setPage(1);
                  }}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl border border-[#E5EDF5] bg-white hover:bg-slate-50 text-[#142238] text-xs font-semibold"
                >
                  Clear Filters
                </button>
              )}
              <Link
                href="/partner/referrals"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold shadow-sm transition-colors"
              >
                <span>View My Referrals</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>
        ) : (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] shadow-sm overflow-hidden">
            {/* Desktop Table */}
            <div className="hidden md:block overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#E5EDF5] bg-[#F7FAFC] text-[11px] font-bold uppercase tracking-wider text-slate-600">
                    <th className="px-4 py-3">Reference</th>
                    <th className="px-4 py-3">Customer Organization</th>
                    <th className="px-4 py-3">Type & Rate</th>
                    <th className="px-4 py-3 text-right">Eligible Base</th>
                    <th className="px-4 py-3 text-right">Commission</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Recorded</th>
                    <th className="px-4 py-3 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EDF5] text-sm">
                  {items.map((row) => (
                    <tr key={row.id} className="hover:bg-[#F7FAFC]/70 transition-colors">
                      <td className="px-4 py-3.5 font-mono text-xs font-semibold text-[#142238]">
                        {row.entry_reference}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-[#142238]">
                          {row.customer_organization_name}
                        </div>
                        {row.plan_label && (
                          <div className="text-xs text-slate-600">
                            {row.plan_label}
                            {row.billing_interval ? ` (${row.billing_interval})` : ""}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5 text-xs font-medium text-slate-700">
                        {COMMISSION_ENTRY_TYPE_LABELS[row.entry_type] || row.entry_type}
                      </td>
                      <td className="px-4 py-3.5 text-right font-medium text-slate-700">
                        {row.eligible_amount_display}
                      </td>
                      <td
                        className={`px-4 py-3.5 text-right font-bold ${
                          row.commission_amount_minor < 0 ? "text-red-700" : "text-[#142238]"
                        }`}
                      >
                        {row.commission_amount_display}
                      </td>
                      <td className="px-4 py-3.5">
                        <PartnerCommissionStatusBadge status={row.status} />
                      </td>
                      <td className="px-4 py-3.5 text-xs text-slate-600">
                        {formatDate(row.created_at)}
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <Link
                          href={`/partner/commissions/${row.id}`}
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

            {/* Mobile Cards (< md) */}
            <div className="md:hidden divide-y divide-[#E5EDF5]">
              {items.map((row) => (
                <Link
                  key={row.id}
                  href={`/partner/commissions/${row.id}`}
                  className="block p-4 space-y-2.5 hover:bg-[#F7FAFC] transition-colors"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="font-mono text-xs font-bold text-[#142238] truncate">
                        {row.entry_reference}
                      </p>
                      <p className="text-sm font-semibold text-[#142238] truncate">
                        {row.customer_organization_name}
                      </p>
                    </div>
                    <p
                      className={`text-sm font-bold shrink-0 ${
                        row.commission_amount_minor < 0 ? "text-red-700" : "text-[#142238]"
                      }`}
                    >
                      {row.commission_amount_display}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
                    <span>{COMMISSION_ENTRY_TYPE_LABELS[row.entry_type] || row.entry_type}</span>
                    <PartnerCommissionStatusBadge status={row.status} />
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-600">
                    <span>Eligible base: {row.eligible_amount_display}</span>
                    <span>{formatDate(row.created_at)}</span>
                  </div>
                </Link>
              ))}
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className="px-4 py-3 border-t border-[#E5EDF5] flex items-center justify-between gap-3 text-xs text-slate-600">
                <span>
                  Page <strong>{page}</strong> of <strong>{totalPages}</strong> ({total} entries)
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white hover:bg-slate-50 text-[#142238] font-semibold disabled:opacity-40"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Previous</span>
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white hover:bg-slate-50 text-[#142238] font-semibold disabled:opacity-40"
                  >
                    <span>Next</span>
                    <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </PartnerLayout>
  );
}
