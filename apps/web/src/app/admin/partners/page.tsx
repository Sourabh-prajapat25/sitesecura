"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AdminLayout } from "@/components/AdminLayout";
import { AgencyPartnerSectionNav } from "@/components/admin/AgencyPartnerSectionNav";
import type { AdminPartnerDirectoryItem, PartnerAccountStatus } from "@/types";
import {
  AlertCircle,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Loader2,
  PauseCircle,
  PlayCircle,
  Search,
  ShieldAlert,
  UserCheck,
  X,
} from "lucide-react";

import { api } from "@/lib/api";

const PARTNER_STATUS_BADGE_MAP: Record<PartnerAccountStatus, string> = {
  active: "bg-emerald-950/80 text-emerald-200 border-emerald-700/70",
  invited: "bg-sky-950/80 text-sky-200 border-sky-700/70",
  suspended: "bg-amber-950/80 text-amber-200 border-amber-700/70",
  deactivated: "bg-rose-950/80 text-rose-200 border-rose-700/70",
};

function PartnerAccountBadge({ status }: { status: PartnerAccountStatus }) {
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold border capitalize ${
        PARTNER_STATUS_BADGE_MAP[status] || "bg-slate-800 text-slate-200 border-slate-700"
      }`}
    >
      {status}
    </span>
  );
}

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
function formatMinor(currency: string, minor: number): string {
  const c = currency.toUpperCase();
  const val = minor / 100;
  try {
    return new Intl.NumberFormat(c === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency: c,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(val);
  } catch {
    return `${c} ${val.toFixed(2)}`;
  }
}

export default function AdminPartnersDirectoryPage() {
  const [items, setItems] = useState<AdminPartnerDirectoryItem[]>([]);
  const [statusCounts, setStatusCounts] = useState<Record<string, number>>({});
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);

  const [statusModalPartner, setStatusModalPartner] = useState<AdminPartnerDirectoryItem | null>(null);
  const [targetPartnerStatus, setTargetPartnerStatus] = useState<"active" | "suspended" | "deactivated">("suspended");
  const [statusReason, setStatusReason] = useState("");
  const [statusNotes, setStatusNotes] = useState("");
  const [statusSubmitting, setStatusSubmitting] = useState(false);
  const [statusModalError, setStatusModalError] = useState<string | null>(null);
  const [statusSuccess, setStatusSuccess] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadDirectory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAdminPartnersDirectory({
        search: searchQuery || undefined,
        status: statusFilter || undefined,
        page,
        page_size: 20,
      });
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
      setStatusCounts(res.status_counts || {});
    } catch (err: any) {
      setError(err?.message || "Failed to load Agency Partner accounts.");
    } finally {
      setLoading(false);
    }
  }, [page, searchQuery, statusFilter]);

  useEffect(() => {
    loadDirectory();
  }, [loadDirectory]);

  const openStatusModal = (
    partner: AdminPartnerDirectoryItem,
    nextStatus: "active" | "suspended" | "deactivated"
  ) => {
    setStatusModalPartner(partner);
    setTargetPartnerStatus(nextStatus);
    setStatusReason("");
    setStatusNotes("");
    setStatusModalError(null);
  };

  const handleSubmitStatusUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!statusModalPartner) return;
    if (statusReason.trim().length < 3) {
      setStatusModalError("Provide a reason of at least 3 characters.");
      return;
    }
    try {
      setStatusSubmitting(true);
      setStatusModalError(null);
      const res = await api.updateAdminPartnerStatus(statusModalPartner.id, {
        target_status: targetPartnerStatus,
        reason: statusReason.trim(),
        admin_notes: statusNotes.trim() || undefined,
      });
      setStatusSuccess(res.message);
      setStatusModalPartner(null);
      await loadDirectory();
    } catch (err: any) {
      setStatusModalError(err?.message || "Failed to update partner status.");
    } finally {
      setStatusSubmitting(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    setSearchQuery(searchInput.trim());
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-400">
            <UserCheck className="w-4 h-4" aria-hidden="true" />
            <span>Agency Partner Accounts</span>
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Partners Directory
          </h1>
          <p className="text-sm text-slate-400">
            Invited, active, suspended, and deactivated Agency Partner profiles isolated from SiteSecura&apos;s paid Agency SaaS tier.
          </p>
        </div>

        <AgencyPartnerSectionNav />

        {/* Status Summary Strip */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {[
            { label: "Active", key: "active", tone: "text-emerald-300" },
            { label: "Invited", key: "invited", tone: "text-sky-300" },
            { label: "Suspended", key: "suspended", tone: "text-amber-300" },
            { label: "Deactivated", key: "deactivated", tone: "text-rose-300" },
          ].map((stat) => (
            <div key={stat.key} className="rounded-xl bg-slate-900 border border-slate-800 p-4">
              <p className="text-xs text-slate-400">{stat.label}</p>
              <p className={`text-xl font-bold mt-1 ${stat.tone}`}>
                {statusCounts[stat.key] || 0}
              </p>
            </div>
          ))}
        </div>

        {/* Search + Filter */}
        <section className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-3">
          <form onSubmit={handleSearch} className="grid grid-cols-1 md:grid-cols-12 gap-3">
            <div className="md:col-span-6 relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" aria-hidden="true" />
              <input
                type="search"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search partner reference, business name, applicant, or email..."
                aria-label="Search partners"
                className="w-full pl-10 pr-3 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-400"
              />
            </div>
            <div className="md:col-span-3">
              <select
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value);
                  setPage(1);
                }}
                aria-label="Filter partners by status"
                className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white focus:outline-none focus:ring-2 focus:ring-sky-400"
              >
                <option value="">All Statuses</option>
                <option value="active">Active</option>
                <option value="invited">Invited</option>
                <option value="suspended">Suspended</option>
                <option value="deactivated">Deactivated</option>
              </select>
            </div>
            <div className="md:col-span-3 flex gap-2">
              <button
                type="submit"
                className="flex-1 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-xs font-semibold text-white transition-colors"
              >
                Search
              </button>
              {(searchQuery || statusFilter) && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchInput("");
                    setSearchQuery("");
                    setStatusFilter("");
                    setPage(1);
                  }}
                  className="px-3 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 border border-slate-700"
                >
                  Clear
                </button>
              )}
            </div>
          </form>
        </section>

        {/* Results */}
        {statusSuccess && (
          <div className="rounded-xl border border-emerald-800/70 bg-emerald-950/60 p-4 text-xs text-emerald-200 flex items-center justify-between gap-3">
            <span>{statusSuccess}</span>
            <button type="button" onClick={() => setStatusSuccess(null)} className="underline">
              Dismiss
            </button>
          </div>
        )}
        <section className="rounded-2xl bg-slate-900 border border-slate-800 overflow-hidden">
          {loading ? (
            <div className="p-10 flex items-center justify-center gap-3 text-slate-400">
              <Loader2 className="w-5 h-5 animate-spin text-sky-400" />
              <span className="text-sm">Loading partner directory...</span>
            </div>
          ) : error ? (
            <div className="p-6 flex items-start gap-3 text-rose-200">
              <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              <p className="text-sm">{error}</p>
            </div>
          ) : items.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-400">
              No partner accounts match your filters yet. Approved applications appear here once an invitation is issued or accepted.
            </div>
          ) : (
            <>
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full text-left border-collapse text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 bg-slate-950/60 text-slate-400 uppercase tracking-wider text-[11px]">
                      <th className="py-3 px-4 font-semibold">Partner</th>
                      <th className="py-3 px-4 font-semibold">Business &amp; Contact</th>
                      <th className="py-3 px-4 font-semibold">Status</th>
                      <th className="py-3 px-4 font-semibold">Referrals / Attr.</th>
                      <th className="py-3 px-4 font-semibold">Payout Profile</th>
                      <th className="py-3 px-4 font-semibold">Commissions</th>
                      <th className="py-3 px-4 font-semibold text-right">Application</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {items.map((partner) => {
                      const commEntries = Object.entries(
                        partner.commission_earned_minor_by_currency || {}
                      );
                      return (
                        <tr key={partner.id} className="hover:bg-slate-800/40 transition-colors">
                          <td className="py-3.5 px-4 align-top">
                            <p className="font-mono font-bold text-sky-300">
                              {partner.partner_reference}
                            </p>
                            <p className="text-[11px] text-slate-400 mt-0.5">
                              {partner.activated_at
                                ? `Activated ${formatAdminDate(partner.activated_at)}`
                                : `Invited ${formatAdminDate(partner.created_at)}`}
                            </p>
                          </td>
                          <td className="py-3.5 px-4 align-top">
                            <p className="font-semibold text-white">{partner.business_name}</p>
                            <p className="text-slate-300">{partner.full_name}</p>
                            <p className="text-[11px] text-slate-400">
                              {partner.linked_user_email || partner.business_email} · {partner.country}
                            </p>
                          </td>
                          <td className="py-3.5 px-4 align-top">
                            <PartnerAccountBadge status={partner.status} />
                          </td>
                          <td className="py-3.5 px-4 align-top text-slate-200">
                            <p>{partner.referral_count} referrals</p>
                            <p className="text-[11px] text-slate-400">
                              {partner.active_attribution_count} active attribution(s)
                            </p>
                          </td>
                          <td className="py-3.5 px-4 align-top">
                            {partner.payout_profile_status ? (
                              <span className="inline-flex px-2 py-0.5 rounded-full bg-slate-800 border border-slate-700 text-slate-200 font-medium capitalize">
                                {partner.payout_profile_status.replace("_", " ")}
                              </span>
                            ) : (
                              <span className="text-slate-500">Not submitted</span>
                            )}
                          </td>
                          <td className="py-3.5 px-4 align-top text-slate-200">
                            {commEntries.length === 0 ? (
                              <span className="text-slate-500">No entries</span>
                            ) : (
                              commEntries.map(([curr, minor]) => (
                                <p key={curr} className="font-semibold">
                                  {formatMinor(curr, minor)}
                                </p>
                              ))
                            )}
                          </td>
                          <td className="py-3.5 px-4 align-top text-right space-y-2">
                            <Link
                              href={`/admin/partner-applications/${partner.application_id}`}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-sky-700 hover:bg-sky-800 text-white font-semibold whitespace-nowrap"
                            >
                              <span>{partner.application_reference}</span>
                              <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                            </Link>
                            {partner.status !== "invited" && (
                              <div className="flex items-center justify-end gap-1.5 flex-wrap">
                                {partner.status === "active" && (
                                  <button
                                    type="button"
                                    onClick={() => openStatusModal(partner, "suspended")}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-950/80 hover:bg-amber-900/90 text-amber-200 border border-amber-700/60 text-[11px] font-semibold"
                                  >
                                    <PauseCircle className="w-3 h-3" aria-hidden="true" />
                                    <span>Suspend</span>
                                  </button>
                                )}
                                {(partner.status === "suspended" || partner.status === "deactivated") && (
                                  <button
                                    type="button"
                                    onClick={() => openStatusModal(partner, "active")}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-950/80 hover:bg-emerald-900/90 text-emerald-200 border border-emerald-700/60 text-[11px] font-semibold"
                                  >
                                    <PlayCircle className="w-3 h-3" aria-hidden="true" />
                                    <span>Reactivate</span>
                                  </button>
                                )}
                                {partner.status !== "deactivated" && (
                                  <button
                                    type="button"
                                    onClick={() => openStatusModal(partner, "deactivated")}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-rose-950/80 hover:bg-rose-900/90 text-rose-200 border border-rose-700/60 text-[11px] font-semibold"
                                  >
                                    <ShieldAlert className="w-3 h-3" aria-hidden="true" />
                                    <span>Deactivate</span>
                                  </button>
                                )}
                              </div>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              {/* Mobile Stacked Cards */}
              <div className="md:hidden divide-y divide-slate-800">
                {items.map((partner) => (
                  <div key={partner.id} className="p-4 space-y-2.5 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-mono font-bold text-sky-300">
                          {partner.partner_reference}
                        </p>
                        <p className="text-sm font-bold text-white">{partner.business_name}</p>
                        <p className="text-slate-300">{partner.business_email}</p>
                      </div>
                      <PartnerAccountBadge status={partner.status} />
                    </div>
                    <div className="flex flex-wrap gap-3 text-slate-400">
                      <span>{partner.referral_count} referrals</span>
                      <span>{partner.active_attribution_count} attributions</span>
                      <span>
                        Payout: {partner.payout_profile_status ? partner.payout_profile_status.replace("_", " ") : "None"}
                      </span>
                    </div>
                    <Link
                      href={`/admin/partner-applications/${partner.application_id}`}
                      className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-sky-700 hover:bg-sky-800 text-white font-semibold"
                    >
                      <span>Open Application {partner.application_reference}</span>
                      <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                ))}
              </div>

              <div className="px-4 py-3 border-t border-slate-800 flex items-center justify-between text-xs text-slate-400 bg-slate-900/50">
                <span>
                  Page <strong className="text-white">{page}</strong> of{" "}
                  <strong className="text-white">{totalPages}</strong> ({total} total)
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-white border border-slate-700"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" />
                    <span>Prev</span>
                  </button>
                  <button
                    type="button"
                    disabled={page >= totalPages}
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-40 text-white border border-slate-700"
                  >
                    <span>Next</span>
                    <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </>
          )}
        </section>
      </div>

      {statusModalPartner && (
        <div
          className="fixed inset-0 z-50 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-white capitalize">
                  {targetPartnerStatus === "active"
                    ? "Reactivate Partner Account"
                    : targetPartnerStatus === "suspended"
                    ? "Suspend Partner Account"
                    : "Deactivate Partner Account"}
                </h2>
                <p className="text-xs text-slate-400 mt-1">
                  {statusModalPartner.partner_reference} · {statusModalPartner.business_name}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setStatusModalPartner(null)}
                className="text-slate-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            {statusModalError && (
              <div className="rounded-lg border border-rose-800 bg-rose-950/60 p-3 text-xs text-rose-200">
                {statusModalError}
              </div>
            )}
            <form onSubmit={handleSubmitStatusUpdate} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Audit Reason (Required)
                </label>
                <textarea
                  rows={3}
                  required
                  minLength={3}
                  maxLength={1000}
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder="Provide reason recorded in AuditLog..."
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Internal Admin Notes (Optional)
                </label>
                <textarea
                  rows={2}
                  maxLength={2000}
                  value={statusNotes}
                  onChange={(e) => setStatusNotes(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-xs text-slate-100"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setStatusModalPartner(null)}
                  className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={statusSubmitting}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-sky-700 hover:bg-sky-600 disabled:opacity-60 text-xs font-semibold text-white"
                >
                  {statusSubmitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>Confirm Status Change</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
