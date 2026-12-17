"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Building2,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Search,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AdminPartnerPayoutProfileStatusBadge } from "@/components/admin/AdminPartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type { AdminPartnerPayoutProfileItem } from "@/types";

const STATUS_OPTIONS = [
  { value: "", label: "All Verification Statuses" },
  { value: "pending_review", label: "Pending Verification" },
  { value: "verified", label: "Verified" },
  { value: "needs_update", label: "Needs Update" },
  { value: "rejected", label: "Rejected" },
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

export default function AdminPartnerPayoutProfilesPage() {
  const [items, setItems] = useState<AdminPartnerPayoutProfileItem[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [page, setPage] = useState(1);

  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [currencyFilter, setCurrencyFilter] = useState("");

  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  const [activeProfile, setActiveProfile] = useState<AdminPartnerPayoutProfileItem | null>(null);
  const [targetStatus, setTargetStatus] = useState<"verified" | "rejected" | "needs_update">("verified");
  const [verificationNotes, setVerificationNotes] = useState("");
  const [adminNotes, setAdminNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchInput]);

  const loadProfiles = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getAdminPartnerPayoutProfiles({
        verification_status: statusFilter || undefined,
        currency: currencyFilter || undefined,
        search: debouncedSearch || undefined,
        page,
        page_size: 20,
      });
      setItems(res.items || []);
      setTotal(res.total || 0);
      setTotalPages(Math.max(1, res.total_pages || 1));
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load partner payout profiles.");
    } finally {
      setLoading(false);
    }
  }, [statusFilter, currencyFilter, debouncedSearch, page]);

  useEffect(() => {
    void loadProfiles();
  }, [loadProfiles]);

  const openVerifyModal = (
    profile: AdminPartnerPayoutProfileItem,
    initialTarget: "verified" | "rejected" | "needs_update"
  ) => {
    setActiveProfile(profile);
    setTargetStatus(initialTarget);
    setVerificationNotes(profile.verification_notes || "");
    setAdminNotes(profile.admin_notes || "");
    setModalError(null);
  };

  const handleSubmitVerification = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeProfile) return;
    if ((targetStatus === "rejected" || targetStatus === "needs_update") && verificationNotes.trim().length < 5) {
      setModalError("Please provide at least 5 characters explaining what needs to be updated or why this profile was rejected.");
      return;
    }
    try {
      setSubmitting(true);
      setModalError(null);
      await api.verifyAdminPartnerPayoutProfile(activeProfile.id, {
        target_status: targetStatus,
        verification_notes: verificationNotes.trim() || undefined,
        admin_notes: adminNotes.trim() || undefined,
      });
      setBannerSuccess(`Updated payout profile ${activeProfile.profile_reference} to "${targetStatus}".`);
      setActiveProfile(null);
      await loadProfiles();
    } catch (err: any) {
      setModalError(err?.message || "Failed to update verification status.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-slate-100">Partner Payout Profiles</h1>
            <p className="text-sm text-slate-400 mt-1">
              Review masked destination accounts submitted by active partners before authorizing monthly payouts.
            </p>
          </div>
          <Link
            href="/admin/partner-payouts"
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 transition-colors"
          >
            <span>Back to Partner Payouts</span>
          </Link>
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

        {/* Filters */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label htmlFor="profile-search" className="sr-only">
              Search partner or profile reference
            </label>
            <div className="relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
              <input
                id="profile-search"
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search partner name, reference, account holder..."
                className="w-full pl-9 pr-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="profile-status-filter" className="sr-only">
              Filter by verification status
            </label>
            <select
              id="profile-status-filter"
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
            <label htmlFor="profile-currency-filter" className="sr-only">
              Filter by currency
            </label>
            <select
              id="profile-currency-filter"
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
        </div>

        {/* Table */}
        <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
          {loading ? (
            <div className="p-10 flex items-center justify-center gap-3 text-slate-300 text-sm">
              <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
              <span>Loading payout profiles...</span>
            </div>
          ) : items.length === 0 ? (
            <div className="p-10 text-center space-y-2">
              <Building2 className="w-8 h-8 text-slate-500 mx-auto" aria-hidden="true" />
              <p className="text-sm font-medium text-slate-200">No payout profiles found</p>
              <p className="text-xs text-slate-400">
                Adjust filters or wait for approved partners to submit their payout details.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-800 text-sm">
                <thead className="bg-slate-950/60 text-left text-xs uppercase tracking-wider text-slate-400">
                  <tr>
                    <th className="px-4 py-3 font-medium">Partner</th>
                    <th className="px-4 py-3 font-medium">Profile &amp; Destination</th>
                    <th className="px-4 py-3 font-medium">Currency / Country</th>
                    <th className="px-4 py-3 font-medium">Status</th>
                    <th className="px-4 py-3 font-medium">Updated</th>
                    <th className="px-4 py-3 font-medium text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800 text-slate-200">
                  {items.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-800/40 transition-colors">
                      <td className="px-4 py-3.5 align-top">
                        <div className="font-semibold text-slate-100">{item.partner_business_name}</div>
                        <div className="text-xs text-slate-400 font-mono">{item.partner_reference}</div>
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs text-sky-300">{item.profile_reference}</span>
                          {item.is_default && (
                            <span className="px-1.5 py-0.5 text-[11px] rounded bg-sky-950 text-sky-200 border border-sky-800">
                              Default
                            </span>
                          )}
                        </div>
                        <div className="text-xs text-slate-200 mt-0.5">{item.account_holder_name}</div>
                        <div className="text-xs text-slate-400 font-mono mt-0.5">{item.masked_destination}</div>
                        {(item.ifsc_code || item.swift_bic || item.masked_routing_number) && (
                          <div className="text-[11px] text-slate-400 mt-0.5 space-x-2">
                            {item.ifsc_code && <span>IFSC: {item.ifsc_code}</span>}
                            {item.masked_routing_number && <span>Routing: {item.masked_routing_number}</span>}
                            {item.swift_bic && <span>SWIFT: {item.swift_bic}</span>}
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <div className="uppercase font-semibold text-slate-100">{item.currency}</div>
                        <div className="text-xs text-slate-400">{item.country_code} · {item.payout_method.replace("_", " ")}</div>
                      </td>
                      <td className="px-4 py-3.5 align-top">
                        <AdminPartnerPayoutProfileStatusBadge status={item.verification_status} />
                        {item.verification_notes && (
                          <p className="text-xs text-slate-400 mt-1 max-w-xs line-clamp-2">
                            {item.verification_notes}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3.5 align-top text-xs text-slate-400 whitespace-nowrap">
                        {formatAdminDate(item.updated_at)}
                      </td>
                      <td className="px-4 py-3.5 align-top text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => openVerifyModal(item, "verified")}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium bg-sky-700 hover:bg-sky-600 text-white transition-colors"
                          >
                            <ShieldCheck className="w-3.5 h-3.5" aria-hidden="true" />
                            <span>Review</span>
                          </button>
                          {item.verification_status !== "rejected" && (
                            <button
                              type="button"
                              onClick={() => openVerifyModal(item, "rejected")}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-md text-xs font-medium bg-slate-800 hover:bg-red-900/70 text-red-200 border border-slate-700 transition-colors"
                            >
                              <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                              <span>Reject</span>
                            </button>
                          )}
                        </div>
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
                Showing page {page} of {totalPages} ({total} total)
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

      {/* Review Modal */}
      {activeProfile && (
        <div
          className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="verify-profile-title"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="verify-profile-title" className="text-lg font-bold text-slate-100">
                  Verify Partner Payout Profile
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  {activeProfile.partner_business_name} · {activeProfile.profile_reference} ({activeProfile.masked_destination})
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveProfile(null)}
                aria-label="Close modal"
                className="text-slate-400 hover:text-slate-200 p-1"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {modalError && (
              <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-3 text-xs text-red-200">
                {modalError}
              </div>
            )}

            <form onSubmit={handleSubmitVerification} className="space-y-4">
              <div>
                <label htmlFor="verify-decision" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Verification Decision
                </label>
                <select
                  id="verify-decision"
                  value={targetStatus}
                  onChange={(e) => setTargetStatus(e.target.value as "verified" | "rejected" | "needs_update")}
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500"
                >
                  <option value="verified">Mark as Verified (Eligible for Payouts)</option>
                  <option value="needs_update">Request Update from Partner</option>
                  <option value="rejected">Reject Payout Profile</option>
                </select>
              </div>

              <div>
                <label htmlFor="verify-partner-notes" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Notes Visible to Partner {targetStatus === "verified" ? "(Optional)" : "(Required)"}
                </label>
                <textarea
                  id="verify-partner-notes"
                  rows={3}
                  value={verificationNotes}
                  onChange={(e) => setVerificationNotes(e.target.value)}
                  placeholder="Optional verification note or instructions for the partner (never paste full bank/UPI secrets)..."
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-500"
                />
              </div>

              <div>
                <label htmlFor="verify-admin-notes" className="block text-xs font-medium text-slate-300 mb-1.5">
                  Internal Admin Notes (Private — never shown to partners)
                </label>
                <textarea
                  id="verify-admin-notes"
                  rows={2}
                  value={adminNotes}
                  onChange={(e) => setAdminNotes(e.target.value)}
                  placeholder="Internal verification checks or audit comments..."
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-500"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setActiveProfile(null)}
                  className="px-4 py-2 rounded-lg text-sm font-medium bg-slate-800 hover:bg-slate-700 text-slate-200"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-sky-700 hover:bg-sky-600 text-white disabled:opacity-50"
                >
                  {submitting && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                  <span>Save Decision</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
