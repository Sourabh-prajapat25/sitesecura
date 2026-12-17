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
  Handshake,
  Layers,
  RefreshCw,
  Search,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AgencyPartnerSectionNav } from "@/components/admin/AgencyPartnerSectionNav";
import { PartnerStatusBadge } from "@/components/admin/PartnerStatusBadge";
import { PARTNER_BUSINESS_TYPES } from "@/components/partners/partnerApplyData";
import { api } from "@/lib/api";
import type {
  AdminPartnerApplicationListItem,
  AdminPartnerApplicationStats,
} from "@/types";

const STATUS_FILTER_OPTIONS = [
  { value: "all", label: "All Applications" },
  { value: "pending", label: "Pending" },
  { value: "under_review", label: "Under Review" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "withdrawn", label: "Withdrawn" },
] as const;

const SORT_OPTIONS = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "recently_updated", label: "Recently updated" },
] as const;

function formatAdminDate(iso: string): string {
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

export default function AdminPartnerApplicationsPage() {
  const [items, setItems] = useState<AdminPartnerApplicationListItem[]>([]);
  const [stats, setStats] = useState<AdminPartnerApplicationStats>({
    total: 0,
    pending: 0,
    under_review: 0,
    approved: 0,
    rejected: 0,
    withdrawn: 0,
  });
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);
  const pageSize = 20;

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [businessTypeFilter, setBusinessTypeFilter] = useState<string>("all");
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest" | "recently_updated">("newest");

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const urlStatus = new URLSearchParams(window.location.search).get("status");
      if (urlStatus && ["all", "pending", "under_review", "approved", "rejected", "withdrawn"].includes(urlStatus)) {
        setStatusFilter(urlStatus);
      }
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadApplications = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const data = await api.getAdminPartnerApplications({
        search: debouncedSearch || undefined,
        status: statusFilter,
        business_type: businessTypeFilter,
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
      setErrorMessage(err?.message || "Failed to load partner applications.");
    } finally {
      setLoading(false);
    }
  }, [businessTypeFilter, debouncedSearch, page, pageSize, sortOrder, statusFilter]);

  useEffect(() => {
    loadApplications();
  }, [loadApplications]);

  const summaryCards = [
    {
      label: "Total Applications",
      value: stats.total,
      icon: Layers,
      accent: "text-sky-300 bg-sky-950/60 border-sky-800/70",
      subtitle: stats.rejected > 0 ? `${stats.rejected} rejected` : "All submitted records",
    },
    {
      label: "Pending Review",
      value: stats.pending,
      icon: Clock,
      accent: "text-amber-300 bg-amber-950/60 border-amber-800/70",
      subtitle: "Awaiting initial triage",
    },
    {
      label: "Under Review",
      value: stats.under_review,
      icon: Eye,
      accent: "text-cyan-300 bg-cyan-950/60 border-cyan-800/70",
      subtitle: "Currently being evaluated",
    },
    {
      label: "Approved",
      value: stats.approved,
      icon: CheckCircle2,
      accent: "text-emerald-300 bg-emerald-950/60 border-emerald-800/70",
      subtitle: "Ready for next onboarding phase",
    },
  ];

  return (
    <AdminLayout>
      <div className="space-y-6">
        {/* Page Heading */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2.5">
              <Handshake className="w-6 h-6 text-sky-400 shrink-0" aria-hidden="true" />
              <h1 className="text-2xl font-bold text-white tracking-tight">Partner Applications</h1>
            </div>
            <p className="text-xs sm:text-sm text-slate-300 mt-1">
              Review and manage businesses interested in joining the SiteSecura Agency Partner Program.
            </p>
          </div>

          <button
            type="button"
            onClick={loadApplications}
            disabled={loading}
            className="self-start sm:self-auto inline-flex items-center gap-1.5 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 disabled:opacity-60 text-slate-100 text-xs font-semibold rounded-xl border border-slate-700 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>

        <AgencyPartnerSectionNav />

        {/* Summary Cards */}
        <section aria-label="Application summary metrics" className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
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

        {/* Search, Filter & Sort Toolbar */}
        <section
          aria-label="Search and filter applications"
          className="rounded-2xl bg-slate-950/90 border border-slate-800 p-4 space-y-3"
        >
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
            {/* Search Input */}
            <div className="md:col-span-5 relative">
              <label htmlFor="admin-partner-search" className="sr-only">
                Search by reference, business name, applicant name, or business email
              </label>
              <Search
                className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                id="admin-partner-search"
                type="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search reference, business, applicant, or email..."
                className="w-full rounded-xl bg-slate-900 border border-slate-700 pl-9 pr-3.5 py-2 text-xs sm:text-sm text-white placeholder:text-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              />
            </div>

            {/* Status Filter */}
            <div className="md:col-span-3">
              <label htmlFor="admin-partner-status-filter" className="sr-only">
                Filter by application status
              </label>
              <select
                id="admin-partner-status-filter"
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

            {/* Business Type Filter */}
            <div className="md:col-span-2">
              <label htmlFor="admin-partner-type-filter" className="sr-only">
                Filter by business type
              </label>
              <select
                id="admin-partner-type-filter"
                value={businessTypeFilter}
                onChange={(e) => {
                  setBusinessTypeFilter(e.target.value);
                  setPage(1);
                }}
                className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2 text-xs sm:text-sm text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                <option value="all">All Types</option>
                {PARTNER_BUSINESS_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>

            {/* Sort Selector */}
            <div className="md:col-span-2">
              <label htmlFor="admin-partner-sort" className="sr-only">
                Sort partner applications
              </label>
              <select
                id="admin-partner-sort"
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

        {/* Error Alert */}
        {errorMessage && (
          <div
            role="alert"
            className="rounded-2xl bg-red-950/70 border border-red-800 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-sm text-red-100"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-5 h-5 text-red-300 shrink-0 mt-0.5" aria-hidden="true" />
              <p>{errorMessage}</p>
            </div>
            <button
              type="button"
              onClick={loadApplications}
              className="self-start sm:self-auto px-3.5 py-1.5 rounded-lg bg-red-800 hover:bg-red-700 text-xs font-semibold text-white"
            >
              Retry
            </button>
          </div>
        )}

        {/* Applications Table / Loading / Empty State */}
        <section className="rounded-2xl bg-slate-950/90 border border-slate-800 overflow-hidden">
          {loading ? (
            <div className="p-6 space-y-3" aria-label="Loading partner applications">
              {[0, 1, 2, 3, 4].map((idx) => (
                <div
                  key={idx}
                  className="h-12 rounded-xl bg-slate-900/90 border border-slate-800/80 animate-pulse"
                />
              ))}
            </div>
          ) : items.length === 0 ? (
            <div className="p-10 text-center space-y-2">
              <Handshake className="w-8 h-8 text-slate-400 mx-auto" aria-hidden="true" />
              <h2 className="text-base font-bold text-white">No partner applications found.</h2>
              <p className="text-xs sm:text-sm text-slate-300 max-w-md mx-auto">
                Applications submitted through the SiteSecura Partner Program will appear here.
              </p>
            </div>
          ) : (
            <>
              {/* Desktop Table */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-900/60 text-[11px] font-bold uppercase tracking-wider text-slate-300">
                      <th className="py-3.5 px-4">Application</th>
                      <th className="py-3.5 px-4">Business</th>
                      <th className="py-3.5 px-4">Applicant</th>
                      <th className="py-3.5 px-4">Business Type</th>
                      <th className="py-3.5 px-4">Client Websites</th>
                      <th className="py-3.5 px-4">Submitted</th>
                      <th className="py-3.5 px-4">Status</th>
                      <th className="py-3.5 px-4 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/80 text-sm">
                    {items.map((item) => (
                      <tr key={item.id} className="hover:bg-slate-900/50 transition-colors">
                        <td className="py-3.5 px-4 font-mono text-xs font-bold text-sky-300 whitespace-nowrap">
                          {item.application_reference}
                        </td>
                        <td className="py-3.5 px-4">
                          <p className="font-semibold text-white">{item.business_name}</p>
                          <p className="text-xs text-slate-400">{item.country}</p>
                        </td>
                        <td className="py-3.5 px-4 text-slate-200">{item.full_name}</td>
                        <td className="py-3.5 px-4 text-xs text-slate-300">{item.business_type}</td>
                        <td className="py-3.5 px-4 text-xs text-slate-300 whitespace-nowrap">
                          {item.client_website_count}
                        </td>
                        <td className="py-3.5 px-4 text-xs text-slate-300 whitespace-nowrap">
                          {formatAdminDate(item.created_at)}
                        </td>
                        <td className="py-3.5 px-4">
                          <PartnerStatusBadge status={item.status} />
                        </td>
                        <td className="py-3.5 px-4 text-right">
                          <Link
                            href={`/admin/partner-applications/${item.id}`}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-sky-700 hover:bg-sky-800 text-white transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 whitespace-nowrap"
                          >
                            <span>View Details</span>
                            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Mobile Stacked List (< md) */}
              <div className="md:hidden divide-y divide-slate-800">
                {items.map((item) => (
                  <div key={item.id} className="p-4 space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-mono text-xs font-bold text-sky-300">
                          {item.application_reference}
                        </p>
                        <h2 className="text-sm font-bold text-white mt-0.5">{item.business_name}</h2>
                        <p className="text-xs text-slate-300">{item.full_name}</p>
                      </div>
                      <PartnerStatusBadge status={item.status} />
                    </div>

                    <div className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-300">
                      <span>{item.business_type}</span>
                      <span>• {item.client_website_count} websites</span>
                      <span>• {formatAdminDate(item.created_at)}</span>
                    </div>

                    <Link
                      href={`/admin/partner-applications/${item.id}`}
                      className="w-full inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-semibold bg-sky-700 hover:bg-sky-800 text-white transition-colors"
                    >
                      <span>View Details</span>
                      <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                ))}
              </div>

              {/* Pagination Footer */}
              <div className="px-4 py-3.5 border-t border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-slate-300 bg-slate-900/40">
                <p>
                  Showing <strong className="text-white">{items.length}</strong> of{" "}
                  <strong className="text-white">{total}</strong>{" "}
                  {total === 1 ? "application" : "applications"} (Page{" "}
                  <strong className="text-white">{page}</strong> of{" "}
                  <strong className="text-white">{totalPages}</strong>)
                </p>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-45 disabled:cursor-not-allowed text-white font-semibold border border-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Previous</span>
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-45 disabled:cursor-not-allowed text-white font-semibold border border-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                  >
                    <span>Next</span>
                    <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                </div>
              </div>
            </>
          )}
        </section>
      </div>
    </AdminLayout>
  );
}
