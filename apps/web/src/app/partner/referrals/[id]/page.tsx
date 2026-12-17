"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Ban,
  CheckCircle2,
  Clock,
  Globe,
  Loader2,
  Mail,
  RefreshCw,
  Send,
  ShieldCheck,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { PartnerReferralStatusBadge } from "@/components/partner/PartnerReferralStatusBadge";
import { ApiHttpError, api } from "@/lib/api";
import type { PartnerReferralDetail } from "@/types";

function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export default function PartnerReferralDetailPage() {
  const params = useParams();
  const referralId = typeof params?.id === "string" ? params.id : "";

  const [referral, setReferral] = useState<PartnerReferralDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const [actionLoading, setActionLoading] = useState<"resend" | "withdraw" | null>(null);
  const [actionBanner, setActionBanner] = useState<{
    type: "success" | "error";
    text: string;
  } | null>(null);
  const [confirmWithdrawOpen, setConfirmWithdrawOpen] = useState(false);

  const loadDetail = useCallback(async () => {
    if (!referralId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getPartnerReferralDetail(referralId);
      setReferral(res);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load referral details.");
    } finally {
      setLoading(false);
    }
  }, [referralId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleResend = async () => {
    if (!referral) return;
    try {
      setActionLoading("resend");
      setActionBanner(null);
      const res = await api.resendPartnerReferralConfirmation(referral.id);
      setReferral(res.referral);
      setActionBanner({ type: "success", text: res.message });
    } catch (err: unknown) {
      const msg =
        err instanceof ApiHttpError
          ? err.message
          : "Unable to resend confirmation email right now.";
      setActionBanner({ type: "error", text: msg });
    } finally {
      setActionLoading(null);
    }
  };

  const handleWithdraw = async () => {
    if (!referral) return;
    try {
      setActionLoading("withdraw");
      setActionBanner(null);
      const res = await api.withdrawPartnerReferral(referral.id);
      setReferral(res.referral);
      setConfirmWithdrawOpen(false);
      setActionBanner({ type: "success", text: res.message });
    } catch (err: unknown) {
      const msg =
        err instanceof ApiHttpError ? err.message : "Unable to withdraw this referral right now.";
      setActionBanner({ type: "error", text: msg });
    } finally {
      setActionLoading(null);
    }
  };

  return (
    <PartnerLayout>
      <div className="space-y-6 max-w-4xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/partner/referrals"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-800"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Referrals</span>
          </Link>
          <button
            type="button"
            onClick={loadDetail}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5]"
          >
            <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>

        {loading ? (
          <div className="rounded-2xl bg-white border border-[#E5EDF5] p-10 flex items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-700" aria-hidden="true" />
            <span>Loading referral details...</span>
          </div>
        ) : errorMessage || !referral ? (
          <div
            role="alert"
            className="rounded-2xl bg-red-50 border border-red-200 p-6 flex items-start gap-2.5 text-sm text-red-900"
          >
            <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <p>{errorMessage || "Referral not found."}</p>
          </div>
        ) : (
          <>
            {actionBanner && (
              <div
                role="status"
                className={`rounded-xl border p-4 flex items-start gap-2.5 text-sm ${
                  actionBanner.type === "success"
                    ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                    : "bg-red-50 border-red-200 text-red-900"
                }`}
              >
                {actionBanner.type === "success" ? (
                  <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5" aria-hidden="true" />
                ) : (
                  <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                )}
                <p>{actionBanner.text}</p>
              </div>
            )}

            {/* Header Card */}
            <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-lg bg-[#EFF7FF] text-sky-800 border border-sky-200">
                      {referral.referral_reference}
                    </span>
                    <PartnerReferralStatusBadge status={referral.status} />
                  </div>
                  <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
                    {referral.customer_business_name}
                  </h1>
                  <p className="text-xs text-slate-600">
                    Contact: <strong className="text-[#142238]">{referral.customer_contact_name}</strong>{" "}
                    (<span className="font-mono">{referral.customer_email_masked}</span>)
                  </p>
                </div>

                {(referral.can_resend_confirmation || referral.can_withdraw) && (
                  <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                    {referral.can_resend_confirmation && (
                      <button
                        type="button"
                        disabled={actionLoading !== null}
                        onClick={handleResend}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white text-xs font-semibold transition-colors"
                      >
                        {actionLoading === "resend" ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                        ) : (
                          <Send className="w-3.5 h-3.5" aria-hidden="true" />
                        )}
                        <span>Resend Confirmation Email</span>
                      </button>
                    )}

                    {referral.can_withdraw && (
                      <button
                        type="button"
                        disabled={actionLoading !== null}
                        onClick={() => setConfirmWithdrawOpen(true)}
                        className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white hover:bg-red-50 text-red-700 border border-red-200 text-xs font-semibold transition-colors"
                      >
                        <Ban className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Withdraw</span>
                      </button>
                    )}
                  </div>
                )}
              </div>

              {referral.status === "approved" && (
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 flex items-start gap-2.5 text-xs text-emerald-900">
                  <ShieldCheck className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" aria-hidden="true" />
                  <div className="space-y-0.5">
                    <p className="font-bold">Verified Attribution Active</p>
                    <p>
                      Customer attribution was approved on {formatDateTime(referral.attributed_at)}.
                      Eligible subscription payments are tracked in your{" "}
                      <Link href="/partner/commissions" className="underline font-semibold">
                        Commissions Ledger
                      </Link>
                      .
                    </p>
                  </div>
                </div>
              )}

              {referral.status === "rejected" && (
                <div className="rounded-xl bg-red-50 border border-red-200 p-4 text-xs text-red-900 space-y-1">
                  <p className="font-bold">Referral Not Approved for Attribution</p>
                  <p>
                    {referral.customer_visible_rejection_reason ||
                      "This referral did not meet SiteSecura attribution eligibility criteria."}
                  </p>
                </div>
              )}

              {referral.status === "declined" && (
                <div className="rounded-xl bg-rose-50 border border-rose-200 p-4 text-xs text-rose-900 space-y-1">
                  <p className="font-bold">Customer Declined Introduction</p>
                  <p>
                    The customer contact declined this referral link on{" "}
                    {formatDateTime(referral.customer_declined_at)}.
                  </p>
                </div>
              )}
            </section>

            {/* Details Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <h2 className="text-sm font-bold text-[#142238] flex items-center gap-2">
                  <Globe className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  <span>Submitted Details</span>
                </h2>
                <dl className="space-y-3 text-xs">
                  <div>
                    <dt className="font-semibold text-slate-500">Submitted Website</dt>
                    <dd className="mt-0.5 font-mono text-[#142238] break-all">
                      {referral.submitted_website_url}
                    </dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-slate-500">Normalized Domain</dt>
                    <dd className="mt-0.5 font-mono font-semibold text-sky-800">
                      {referral.normalized_website_domain}
                    </dd>
                  </div>
                  {referral.business_type && (
                    <div>
                      <dt className="font-semibold text-slate-500">Business Industry</dt>
                      <dd className="mt-0.5 text-[#142238]">{referral.business_type}</dd>
                    </div>
                  )}
                  {referral.estimated_website_count && (
                    <div>
                      <dt className="font-semibold text-slate-500">Estimated Websites</dt>
                      <dd className="mt-0.5 text-[#142238]">{referral.estimated_website_count}</dd>
                    </div>
                  )}
                  {referral.relationship_description && (
                    <div>
                      <dt className="font-semibold text-slate-500">Relationship Summary</dt>
                      <dd className="mt-1 text-slate-700 leading-relaxed whitespace-pre-wrap">
                        {referral.relationship_description}
                      </dd>
                    </div>
                  )}
                </dl>
              </section>

              <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <h2 className="text-sm font-bold text-[#142238] flex items-center gap-2">
                  <Clock className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  <span>Confirmation &amp; Timeline</span>
                </h2>
                <dl className="space-y-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <dt className="font-semibold text-slate-500">Submitted</dt>
                    <dd className="text-[#142238]">{formatDateTime(referral.created_at)}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="font-semibold text-slate-500">Confirmation Expires</dt>
                    <dd className="text-[#142238]">{formatDateTime(referral.expires_at)}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="font-semibold text-slate-500">Last Confirmation Sent</dt>
                    <dd className="text-[#142238]">
                      {formatDateTime(referral.confirmation_last_sent_at)}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="font-semibold text-slate-500">Resend Count</dt>
                    <dd className="text-[#142238]">{referral.confirmation_resend_count}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="font-semibold text-slate-500">Customer Confirmed</dt>
                    <dd className="text-[#142238]">
                      {formatDateTime(referral.customer_confirmed_at)}
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <dt className="font-semibold text-slate-500">Admin Reviewed</dt>
                    <dd className="text-[#142238]">
                      {formatDateTime(referral.admin_reviewed_at)}
                    </dd>
                  </div>
                </dl>

                <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-3.5 flex items-start gap-2 text-[11px] text-slate-600">
                  <Mail className="w-4 h-4 text-slate-500 shrink-0 mt-0.5" aria-hidden="true" />
                  <p>
                    Customer email addresses remain masked after submission for privacy. Only
                    non-sensitive status milestones are visible in the Partner Workspace.
                  </p>
                </div>
              </section>
            </div>
          </>
        )}

        {/* Withdraw Confirmation Modal */}
        {confirmWithdrawOpen && referral && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="withdraw-dialog-title"
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
          >
            <div className="w-full max-w-md rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-xl space-y-4">
              <h2 id="withdraw-dialog-title" className="text-lg font-bold text-[#142238]">
                Withdraw Referral Introduction?
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                Withdrawing <strong>{referral.referral_reference}</strong> revokes the pending
                customer confirmation link immediately. You can submit a fresh referral later if
                needed.
              </p>
              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  disabled={actionLoading === "withdraw"}
                  onClick={() => setConfirmWithdrawOpen(false)}
                  className="px-4 py-2 rounded-xl border border-[#E5EDF5] bg-white text-xs font-semibold text-[#142238]"
                >
                  Keep Active
                </button>
                <button
                  type="button"
                  disabled={actionLoading === "withdraw"}
                  onClick={handleWithdraw}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-700 hover:bg-red-800 text-xs font-semibold text-white disabled:opacity-60"
                >
                  {actionLoading === "withdraw" && (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                  )}
                  <span>Confirm Withdraw</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </PartnerLayout>
  );
}
