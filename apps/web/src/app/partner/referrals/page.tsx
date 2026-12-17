"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  Search,
  UserPlus,
  Users,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { PartnerReferralStatusBadge } from "@/components/partner/PartnerReferralStatusBadge";
import { api } from "@/lib/api";
import type { PartnerReferralListResponse } from "@/types";

const STATUS_FILTER_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "awaiting_customer_confirmation", label: "Awaiting Confirmation" },
  { value: "customer_confirmed", label: "Customer Confirmed" },
  { value: "under_review", label: "Under Review" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "declined", label: "Customer Declined" },
  { value: "expired", label: "Expired" },
  { value: "withdrawn", label: "Withdrawn" },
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

export default function PartnerReferralsListPage() {
  const [data, setData] = useState<PartnerReferralListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [page, setPage] = useState(1);

  const loadReferrals = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getPartnerReferrals({
        search: appliedSearch || undefined,
        status: statusFilter || undefined,
        page,
        page_size: 20,
      });
      setData(res);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load referrals.");
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, statusFilter, page]);

  useEffect(() => {
    loadReferrals();
  }, [loadReferrals]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setAppliedSearch(searchInput.trim());
  };

  const metrics = data?.metrics ?? {
    total: 0,
    awaiting_customer_confirmation: 0,
    customer_confirmed: 0,
    under_review: 0,
    approved: 0,
    rejected: 0,
    declined: 0,
    expired: 0,
    withdrawn: 0,
    rejected_or_declined: 0,
  };

  return (
    <PartnerLayout>
      <div className="space-y-6">
        <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <h1 className="text-2xl sm:text-3xl font-bold text-[#142238] tracking-tight">
              Client Referrals
            </h1>
            <p className="text-sm text-slate-600">
              Track customer confirmations, attribution review decisions, and pending introductions.
            </p>
          </div>
          <div className="flex items-center gap-2.5 shrink-0">
            <button
              type="button"
              onClick={loadReferrals}
              className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl text-xs font-semibold bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5] transition-colors"
            >
              <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Refresh</span>
            </button>
            <Link
              href="/partner/referrals/new"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold bg-sky-700 hover:bg-sky-800 text-white transition-colors"
            >
              <UserPlus className="w-4 h-4" aria-hidden="true" />
              <span>Refer a Client</span>
            </Link>
          </div>
        </header>

        {/* Summary Metrics Strip */}
        <section
          aria-label="Referral counts"
          className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4"
        >
          <div className="rounded-xl bg-white border border-[#E5EDF5] p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-600">Total Referrals</p>
            <p className="text-2xl font-bold text-[#142238] mt-1">{metrics.total}</p>
          </div>
          <div className="rounded-xl bg-white border border-[#E5EDF5] p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-600">Awaiting Confirmation</p>
            <p className="text-2xl font-bold text-amber-700 mt-1">
              {metrics.awaiting_customer_confirmation}
            </p>
          </div>
          <div className="rounded-xl bg-white border border-[#E5EDF5] p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-600">Pending Review</p>
            <p className="text-2xl font-bold text-indigo-700 mt-1">
              {metrics.customer_confirmed + metrics.under_review}
            </p>
          </div>
          <div className="rounded-xl bg-white border border-[#E5EDF5] p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-600">Approved Attributions</p>
            <p className="text-2xl font-bold text-emerald-700 mt-1">{metrics.approved}</p>
          </div>
        </section>

        {/* Filters */}
        <section className="rounded-2xl bg-white border border-[#E5EDF5] p-4 shadow-sm">
          <form
            onSubmit={handleSearchSubmit}
            className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3"
          >
            <div className="relative flex-1">
              <Search
                className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"
                aria-hidden="true"
              />
              <input
                type="search"
                aria-label="Search referrals"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search by reference, customer business, or domain..."
                className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-600"
              />
            </div>

            <select
              aria-label="Filter by referral status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
            >
              {STATUS_FILTER_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <button
              type="submit"
              className="px-4 py-2.5 rounded-xl bg-[#F7FAFC] hover:bg-slate-100 text-[#142238] border border-[#E5EDF5] text-sm font-semibold transition-colors"
            >
              Apply
            </button>
          </form>
        </section>

        {/* Content */}
        {loading ? (
          <div className="rounded-2xl bg-white border border-[#E5EDF5] p-10 flex items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-700" aria-hidden="true" />
            <span>Loading referrals...</span>
          </div>
        ) : errorMessage ? (
          <div
            role="alert"
            className="rounded-2xl bg-red-50 border border-red-200 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-sm text-red-900"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
              <p>{errorMessage}</p>
            </div>
            <button
              type="button"
              onClick={loadReferrals}
              className="self-start sm:self-auto px-4 py-2 rounded-xl bg-red-700 hover:bg-red-800 text-xs font-semibold text-white"
            >
              Retry
            </button>
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="rounded-2xl bg-white border border-[#E5EDF5] p-8 sm:p-12 text-center shadow-sm space-y-4">
            <div className="w-12 h-12 rounded-2xl bg-[#EFF7FF] border border-sky-200 flex items-center justify-center mx-auto">
              <Users className="w-6 h-6 text-sky-700" aria-hidden="true" />
            </div>
            <div className="space-y-1.5 max-w-md mx-auto">
              <h2 className="text-lg font-bold text-[#142238]">
                {appliedSearch || statusFilter
                  ? "No referrals match your filters"
                  : "Start building your partner network"}
              </h2>
              <p className="text-sm text-slate-600">
                {appliedSearch || statusFilter
                  ? "Try clearing your search or selecting All Statuses."
                  : "Submit your first client referral to initiate verified customer attribution with SiteSecura."}
              </p>
            </div>
            {appliedSearch || statusFilter ? (
              <button
                type="button"
                onClick={() => {
                  setSearchInput("");
                  setAppliedSearch("");
                  setStatusFilter("");
                  setPage(1);
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#F7FAFC] hover:bg-slate-100 text-[#142238] border border-[#E5EDF5] text-xs font-semibold"
              >
                Clear Filters
              </button>
            ) : (
              <Link
                href="/partner/referrals/new"
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-sm font-semibold"
              >
                <UserPlus className="w-4 h-4" aria-hidden="true" />
                <span>Refer Your First Client</span>
              </Link>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {/* Desktop Table */}
            <div className="hidden md:block rounded-2xl bg-white border border-[#E5EDF5] shadow-sm overflow-x-auto">
              <table className="w-full min-w-[740px] text-left border-collapse">
                <thead className="bg-[#F7FAFC] border-b border-[#E5EDF5] text-xs font-semibold text-slate-600">
                  <tr>
                    <th className="py-3.5 px-4">Reference</th>
                    <th className="py-3.5 px-4">Client Business</th>
                    <th className="py-3.5 px-4">Website Domain</th>
                    <th className="py-3.5 px-4">Status</th>
                    <th className="py-3.5 px-4">Submitted</th>
                    <th className="py-3.5 px-4 text-right">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E5EDF5] text-sm">
                  {data.items.map((item) => (
                    <tr key={item.id} className="hover:bg-[#F7FAFC]/70 transition-colors">
                      <td className="py-3.5 px-4 font-mono text-xs font-bold text-sky-800 whitespace-nowrap">
                        {item.referral_reference}
                      </td>
                      <td className="py-3.5 px-4">
                        <p className="font-semibold text-[#142238]">{item.customer_business_name}</p>
                        <p className="text-xs text-slate-600">{item.customer_contact_name}</p>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-slate-700">
                        {item.normalized_website_domain}
                      </td>
                      <td className="py-3.5 px-4">
                        <PartnerReferralStatusBadge status={item.status} />
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-600 whitespace-nowrap">
                        {formatDate(item.created_at)}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <Link
                          href={`/partner/referrals/${item.id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:text-sky-800"
                        >
                          <span>View</span>
                          <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Mobile Card List */}
            <div className="md:hidden space-y-3">
              {data.items.map((item) => (
                <Link
                  key={item.id}
                  href={`/partner/referrals/${item.id}`}
                  className="block rounded-2xl bg-white border border-[#E5EDF5] p-4 shadow-sm space-y-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-sky-800">
                      {item.referral_reference}
                    </span>
                    <PartnerReferralStatusBadge status={item.status} />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-[#142238]">
                      {item.customer_business_name}
                    </p>
                    <p className="text-xs text-slate-600">
                      {item.customer_contact_name} ·{" "}
                      <span className="font-mono">{item.normalized_website_domain}</span>
                    </p>
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-[#E5EDF5]">
                    <span>Submitted {formatDate(item.created_at)}</span>
                    <span className="font-semibold text-sky-700 inline-flex items-center gap-1">
                      View Details <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </span>
                  </div>
                </Link>
              ))}
            </div>

            {/* Pagination */}
            {data.total_pages > 1 && (
              <div className="flex items-center justify-between gap-4 pt-2">
                <p className="text-xs text-slate-600">
                  Page {data.page} of {data.total_pages} ({data.total} total)
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white text-xs font-semibold text-[#142238] disabled:opacity-50"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Previous</span>
                  </button>
                  <button
                    type="button"
                    disabled={page >= data.total_pages}
                    onClick={() => setPage((p) => p + 1)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white text-xs font-semibold text-[#142238] disabled:opacity-50"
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
