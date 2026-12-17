"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Eye,
  GitBranch,
  Layers,
  RefreshCw,
  Search,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AdminPartnerReferralStatusBadge } from "@/components/admin/AdminPartnerReferralStatusBadge";
import { api } from "@/lib/api";
import type {
  AdminPartnerReferralListItem,
  AdminPartnerReferralStats,
} from "@/types";

const STATUS_FILTER_OPTIONS = [
  { value: "", label: "All Referrals" },
  { value: "awaiting_customer_confirmation", label: "Awaiting Customer Confirmation" },
  { value: "customer_confirmed", label: "Customer Confirmed" },
  { value: "under_review", label: "Under Review" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "declined", label: "Customer Declined" },
  { value: "expired", label: "Expired" },
  { value: "withdrawn", label: "Withdrawn" },
] as const;

const SORT_OPTIONS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "recently_updated", label: "Recently updated" },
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

export default function AdminPartnerReferralsPage() {
  const [items, setItems] = useState<AdminPartnerReferralListItem[]>([]);
  const [stats, setStats] = useState<AdminPartnerReferralStats>({
    total: 0,
    awaiting_customer_confirmation: 0,
    customer_confirmed: 0,
    under_review: 0,
    approved: 0,
    rejected: 0,
    declined: 0,
    expired: 0,
    withdrawn: 0,
  });
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [partnerFilter, setPartnerFilter] = useState("");
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest" | "recently_updated">("newest");

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadReferrals = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const data = await api.getAdminPartnerReferrals({
        search: debouncedSearch || undefined,
        status: statusFilter || undefined,
        partner_id: partnerFilter.trim() || undefined,
        sort: sortOrder,
        page,
        page_size: pageSize,
      });
      setItems(data.items || []);
      setTotal(data.total ?? 0);
      setTotalPages(data.total_pages ?? 1);
      if (data.stats) {
        setStats(data.stats);
      }
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load partner referrals.");
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, statusFilter, partnerFilter, sortOrder, page]);

  useEffect(() => {
    loadReferrals();
  }, [loadReferrals]);

  const summaryCards = [
    {
      label: "Total Referrals",
      value: stats.total,
      icon: Layers,
      accent: "text-sky-300 bg-sky-950/60 border-sky-800/70",
      subtitle: `${stats.awaiting_customer_confirmation} awaiting customer confirmation`,
    },
    {
      label: "Customer Confirmed",
      value: stats.customer_confirmed,
      icon: Clock,
      accent: "text-amber-300 bg-amber-950/60 border-amber-800/70",
      subtitle: "Ready for admin attribution triage",
    },
    {
      label: "Under Review",
      value: stats.under_review,
      icon: Eye,
      accent: "text-cyan-300 bg-cyan-950/60 border-cyan-800/70",
      subtitle: "Active eligibility evaluation",
    },
    {
      label: "Approved Attributions",
      value: stats.approved,
      icon: CheckCircle2,
      accent: "text-emerald-300 bg-emerald-950/60 border-emerald-800/70",
      subtitle: stats.rejected > 0 ? `${stats.rejected} rejected` : "Verified customer links",
    },
  ];

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <GitBranch className="w-6 h-6 text-sky-400 shrink-0" aria-hidden="true" />
              <h1 className="text-2xl font-bold text-white tracking-tight">Partner Referrals</h1>
            </div>
            <p className="text-xs sm:text-sm text-slate-300 mt-1">
              Verify customer confirmations, eligibility checks, and partner-to-organization attribution.
            </p>
          </div>

          <button
            type="button"
            onClick={loadReferrals}
            disabled={loading}
            className="self-start sm:self-auto inline-flex items-center gap-1.5 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-60 text-slate-100 text-xs font-semibold rounded-xl border border-slate-700 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>

        {/* Summary Cards */}
        <section
          aria-label="Referral summary metrics"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
        >
          {summaryCards.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.label}
                className="rounded-2xl bg-slate-950/90 border border-slate-800 p-4 sm:p-5 flex items-start justify-between gap-3"
              >
                <div>
                  <p className="text-xs font-medium text-slate-300">{card.label}</p>
                  <p className="mt-1.5 text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                    {card.value}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-400">{card.subtitle}</p>
                </div>
                <div className={`w-9 h-9 rounded-xl border flex items-center justify-center shrink-0 ${card.accent}`}>
                  <Icon className="w-4 h-4" aria-hidden="true" />
                </div>
              </div>
            );
          })}
        </section>

        {/* Search & Filters */}
        <section
          aria-label="Filter referrals"
          className="rounded-2xl bg-slate-950/90 border border-slate-800 p-4 space-y-3"
        >
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
            <div className="md:col-span-5 relative">
              <label htmlFor="admin-referral-search" className="sr-only">
                Search by reference, partner business, customer business, email, or domain
              </label>
              <Search
                className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                id="admin-referral-search"
                type="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search reference, customer, partner, email, or domain..."
                className="w-full rounded-xl bg-slate-900 border border-slate-700 pl-9 pr-3.5 py-2 text-xs sm:text-sm text-white placeholder:text-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              />
            </div>

            <div className="md:col-span-3">
              <label htmlFor="admin-referral-status" className="sr-only">
                Filter by referral status
              </label>
              <select
                id="admin-referral-status"
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs sm:text-sm text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                {STATUS_FILTER_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="md:col-span-2">
              <label htmlFor="admin-referral-partner-filter" className="sr-only">
                Filter by Partner UUID
              </label>
              <input
                id="admin-referral-partner-filter"
                type="text"
                value={partnerFilter}
                onChange={(e) => {
                  setPartnerFilter(e.target.value);
                  setPage(1);
                }}
                placeholder="Partner ID (UUID)"
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-white placeholder:text-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              />
            </div>

            <div className="md:col-span-2">
              <label htmlFor="admin-referral-sort" className="sr-only">
                Sort referrals
              </label>
              <select
                id="admin-referral-sort"
                value={sortOrder}
                onChange={(e) => {
                  setSortOrder(e.target.value as "newest" | "oldest" | "recently_updated");
                  setPage(1);
                }}
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs sm:text-sm text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                {SORT_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          </div>
        </section>

        {errorMessage && (
          <div
            role="alert"
            className="rounded-xl bg-red-950/60 border border-red-800/70 p-4 flex items-start gap-2.5 text-sm text-red-200"
          >
            <AlertCircle className="w-4 h-4 text-red-300 shrink-0 mt-0.5" aria-hidden="true" />
            <p>{errorMessage}</p>
          </div>
        )}

        {loading && items.length === 0 ? (
          <div className="rounded-2xl bg-slate-950/90 border border-slate-800 p-12 text-center text-sm text-slate-400">
            Loading partner referrals...
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-2xl bg-slate-950/90 border border-slate-800 p-12 text-center space-y-2">
            <p className="text-sm font-semibold text-white">No partner referrals found</p>
            <p className="text-xs text-slate-400">
              Try adjusting your search query or clearing status filters.
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {/* Desktop Table */}
            <div className="hidden lg:block rounded-2xl bg-slate-950/90 border border-slate-800 overflow-x-auto">
              <table className="w-full min-w-[920px] text-left border-collapse">
                <thead className="bg-slate-900/90 border-b border-slate-800 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="py-3.5 px-4">Reference</th>
                    <th className="py-3.5 px-4">Customer Business</th>
                    <th className="py-3.5 px-4">Referring Partner</th>
                    <th className="py-3.5 px-4">Domain</th>
                    <th className="py-3.5 px-4">Status</th>
                    <th className="py-3.5 px-4">Submitted</th>
                    <th className="py-3.5 px-4 text-right">Review</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 text-xs sm:text-sm">
                  {items.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-900/60 transition-colors">
                      <td className="py-3.5 px-4 font-mono text-xs font-bold text-sky-300 whitespace-nowrap">
                        {item.referral_reference}
                      </td>
                      <td className="py-3.5 px-4">
                        <p className="font-semibold text-white">{item.customer_business_name}</p>
                        <p className="text-xs text-slate-400">
                          {item.customer_contact_name} · {item.customer_email_normalized}
                        </p>
                      </td>
                      <td className="py-3.5 px-4">
                        <p className="font-medium text-slate-200">{item.partner_business_name}</p>
                        <p className="font-mono text-[11px] text-slate-400">
                          {item.partner_reference}
                        </p>
                      </td>
                      <td className="py-3.5 px-4 font-mono text-xs text-slate-300">
                        {item.normalized_website_domain}
                      </td>
                      <td className="py-3.5 px-4">
                        <AdminPartnerReferralStatusBadge status={item.status} />
                      </td>
                      <td className="py-3.5 px-4 text-xs text-slate-400 whitespace-nowrap">
                        {formatAdminDate(item.created_at)}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <Link
                          href={`/admin/partner-referrals/${item.id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-sky-300 hover:text-sky-200"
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

            {/* Mobile Cards */}
            <div className="lg:hidden space-y-3">
              {items.map((item) => (
                <Link
                  key={item.id}
                  href={`/admin/partner-referrals/${item.id}`}
                  className="block rounded-2xl bg-slate-950/90 border border-slate-800 p-4 space-y-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-sky-300">
                      {item.referral_reference}
                    </span>
                    <AdminPartnerReferralStatusBadge status={item.status} />
                  </div>
                  <div>
                    <p className="text-sm font-bold text-white">{item.customer_business_name}</p>
                    <p className="text-xs text-slate-400">
                      {item.customer_email_normalized} · {item.normalized_website_domain}
                    </p>
                  </div>
                  <div className="flex items-center justify-between text-xs text-slate-400 pt-2 border-t border-slate-800">
                    <span>Partner: {item.partner_business_name}</span>
                    <span className="text-sky-300 font-semibold">Inspect →</span>
                  </div>
                </Link>
              ))}
            </div>

            {totalPages > 1 && (
              <div className="flex items-center justify-between gap-4 pt-2">
                <p className="text-xs text-slate-400">
                  Page {page} of {totalPages} ({total} total)
                </p>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-semibold text-slate-200 disabled:opacity-50"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Previous</span>
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => p + 1)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs font-semibold text-slate-200 disabled:opacity-50"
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
    </AdminLayout>
  );
}
