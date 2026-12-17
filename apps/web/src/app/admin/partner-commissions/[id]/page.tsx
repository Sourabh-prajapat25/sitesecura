"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Calculator,
  CheckCircle2,
  Loader2,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import {
  ADMIN_COMMISSION_ENTRY_TYPE_LABELS,
  AdminPartnerCommissionStatusBadge,
} from "@/components/admin/AdminPartnerCommissionStatusBadge";
import { api } from "@/lib/api";
import type { AdminPartnerCommissionDetail } from "@/types";

function formatAdminDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export default function AdminPartnerCommissionDetailPage() {
  const params = useParams();
  const commissionId = String(params?.id || "");

  const [detail, setDetail] = useState<AdminPartnerCommissionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Append-only manual adjustment form
  const [adjustmentMinor, setAdjustmentMinor] = useState("");
  const [adjustmentReason, setAdjustmentReason] = useState("");
  const [adjusting, setAdjusting] = useState(false);
  const [promoting, setPromoting] = useState(false);
  const [adjustFeedback, setAdjustFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  const loadDetail = useCallback(async () => {
    if (!commissionId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const data = await api.getAdminPartnerCommissionDetail(commissionId);
      setDetail(data);
    } catch (err: any) {
      setErrorMessage(err?.message || "Unable to load commission ledger detail.");
    } finally {
      setLoading(false);
    }
  }, [commissionId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleCreateAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    const parsedMinor = Number.parseInt(adjustmentMinor.trim(), 10);
    if (
      !Number.isFinite(parsedMinor) ||
      parsedMinor === 0 ||
      parsedMinor < -100_000_000 ||
      parsedMinor > 100_000_000
    ) {
      setAdjustFeedback({
        type: "err",
        msg: "Enter a non-zero integer adjustment between -100,000,000 and 100,000,000 minor units.",
      });
      return;
    }
    if (adjustmentReason.trim().length < 5 || adjustmentReason.trim().length > 1000) {
      setAdjustFeedback({
        type: "err",
        msg: "Provide a detailed audit reason between 5 and 1000 characters.",
      });
      return;
    }
    try {
      setAdjusting(true);
      setAdjustFeedback(null);
      const res = await api.createAdminPartnerCommissionAdjustment(detail.id, {
        adjustment_amount_minor: parsedMinor,
        currency: detail.currency,
        reason: adjustmentReason.trim(),
      });
      setAdjustmentMinor("");
      setAdjustmentReason("");
      setAdjustFeedback({
        type: "ok",
        msg: `Append-only adjustment ${res.adjustment.entry_reference} recorded (${res.adjustment.commission_amount_display}).`,
      });
      await loadDetail();
    } catch (err: any) {
      setAdjustFeedback({
        type: "err",
        msg: err?.message || "Failed to record manual adjustment.",
      });
    } finally {
      setAdjusting(false);
    }
  };

  const handleMarkEligible = async () => {
    if (!detail) return;
    try {
      setPromoting(true);
      setAdjustFeedback(null);
      const res = await api.promoteAdminPartnerCommissionsEligible({
        entry_ids: [detail.id],
        reason: `Admin marked ledger entry ${detail.entry_reference} eligible for settlement.`,
      });
      setAdjustFeedback({
        type: "ok",
        msg: res.message,
      });
      await loadDetail();
    } catch (err: any) {
      setAdjustFeedback({
        type: "err",
        msg: err?.message || "Failed to mark entry eligible.",
      });
    } finally {
      setPromoting(false);
    }
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div>
          <Link
            href="/admin/partner-commissions"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-400 hover:text-sky-300"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Partner Commissions</span>
          </Link>
        </div>

        {loading ? (
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-12 flex flex-col items-center justify-center gap-3 text-slate-400">
            <Loader2 className="w-7 h-7 animate-spin text-sky-400" aria-hidden="true" />
            <p className="text-sm">Loading ledger entry...</p>
          </div>
        ) : errorMessage || !detail ? (
          <div className="bg-red-950/60 border border-red-800 rounded-2xl p-6 text-red-200 text-sm flex items-start gap-3">
            <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage || "Commission entry not found."}</span>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Header */}
            <header className="bg-slate-900 border border-slate-800 rounded-2xl p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="space-y-1.5">
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-lg bg-sky-950 border border-sky-800 text-sky-300">
                    {detail.entry_reference}
                  </span>
                  <AdminPartnerCommissionStatusBadge status={detail.status} />
                  {detail.requires_admin_review && (
                    <span className="px-2.5 py-0.5 rounded-full bg-amber-950 border border-amber-700 text-amber-200 text-xs font-semibold">
                      Requires Review
                    </span>
                  )}
                </div>
                <h1 className="text-xl sm:text-2xl font-bold text-white">
                  {ADMIN_COMMISSION_ENTRY_TYPE_LABELS[detail.entry_type] || detail.entry_type}
                </h1>
                <p className="text-sm text-slate-300">
                  Partner: <strong className="text-white">{detail.partner_business_name}</strong> ({detail.partner_reference}) ·
                  Customer: <strong className="text-white">{detail.customer_organization_name}</strong>
                </p>
              </div>
              <div className="sm:text-right">
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Commission ({detail.currency.toUpperCase()})
                </p>
                <p
                  className={`text-2xl sm:text-3xl font-extrabold ${
                    detail.commission_amount_minor < 0 ? "text-rose-300" : "text-emerald-300"
                  }`}
                >
                  {detail.commission_amount_display}
                </p>
                <p className="text-xs text-slate-400 mt-1">
                  Net after linked entries:{" "}
                  <strong className="text-white">{detail.net_after_reversals_display}</strong>
                </p>
              </div>
            </header>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Left 2 cols */}
              <div className="lg:col-span-2 space-y-6">
                <section className="bg-slate-900 border border-slate-800 rounded-2xl p-5 space-y-4">
                  <div className="flex items-center gap-2 text-white">
                    <Calculator className="w-5 h-5 text-sky-400" aria-hidden="true" />
                    <h2 className="text-base font-bold">Calculation & Gateway Traceability</h2>
                  </div>
                  <p className="text-sm text-slate-200 bg-slate-950 border border-slate-800 rounded-xl p-4">
                    {detail.calculation_explanation}
                  </p>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <dt className="text-slate-400">Eligible Amount (Minor Units)</dt>
                      <dd className="mt-1 font-semibold text-white">
                        {detail.eligible_amount_display} ({detail.eligible_amount_minor})
                      </dd>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <dt className="text-slate-400">Commission Rate (bps)</dt>
                      <dd className="mt-1 font-semibold text-white">
                        {detail.rate_percentage_label} ({detail.commission_rate_bps} bps)
                      </dd>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <dt className="text-slate-400">Payment Provider / TX</dt>
                      <dd className="mt-1 font-mono text-slate-200 break-all">
                        {detail.provider.toUpperCase()} · {detail.provider_payment_reference || "—"}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <dt className="text-slate-400">Provider Event / Reversal Ref</dt>
                      <dd className="mt-1 font-mono text-slate-200 break-all">
                        {detail.provider_event_reference || "—"}
                        {detail.provider_reversal_reference ? ` / ${detail.provider_reversal_reference}` : ""}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <dt className="text-slate-400">Attribution Status & Timestamp</dt>
                      <dd className="mt-1 text-slate-200">
                        {detail.attribution_status} · {formatAdminDateTime(detail.attributed_at)}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-slate-950 border border-slate-800 p-3">
                      <dt className="text-slate-400">Partner Status at Creation</dt>
                      <dd className="mt-1 text-slate-200">
                        {detail.partner_status_at_creation} (current: {detail.partner_status})
                      </dd>
                    </div>
                  </dl>
                </section>

                {/* Linked Entries */}
                {(detail.original_entry || detail.linked_entries.length > 0) && (
                  <section className="bg-slate-900 border border-slate-800 rounded-2xl p-5 space-y-3">
                    <h2 className="text-sm font-bold text-white">Linked Ledger Entries</h2>
                    {detail.original_entry && (
                      <div className="rounded-xl bg-slate-950 border border-slate-800 p-3 flex items-center justify-between text-xs">
                        <div>
                          <span className="text-slate-400">Original Entry:</span>{" "}
                          <span className="font-mono font-semibold text-white">
                            {detail.original_entry.entry_reference}
                          </span>{" "}
                          ({detail.original_entry.commission_amount_display})
                        </div>
                        <Link
                          href={`/admin/partner-commissions/${detail.original_entry.id}`}
                          className="text-sky-400 hover:underline font-semibold inline-flex items-center gap-1"
                        >
                          <span>View</span>
                          <ArrowRight className="w-3 h-3" />
                        </Link>
                      </div>
                    )}
                    {detail.linked_entries.length > 0 && (
                      <div className="divide-y divide-slate-800 border border-slate-800 rounded-xl overflow-hidden">
                        {detail.linked_entries.map((item) => (
                          <div key={item.id} className="p-3 bg-slate-950/60 flex items-center justify-between gap-2 text-xs">
                            <div>
                              <span className="font-mono font-semibold text-white">{item.entry_reference}</span>
                              <span className="text-slate-400 ml-2">
                                {ADMIN_COMMISSION_ENTRY_TYPE_LABELS[item.entry_type]}
                              </span>
                              {item.reason && <p className="text-slate-400 mt-0.5">{item.reason}</p>}
                            </div>
                            <div className="flex items-center gap-3">
                              <span
                                className={`font-bold ${
                                  item.commission_amount_minor < 0 ? "text-rose-300" : "text-emerald-300"
                                }`}
                              >
                                {item.commission_amount_display}
                              </span>
                              <Link
                                href={`/admin/partner-commissions/${item.id}`}
                                className="text-sky-400 hover:underline font-semibold"
                              >
                                View
                              </Link>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </section>
                )}

                {/* Audit History */}
                <section className="bg-slate-900 border border-slate-800 rounded-2xl p-5 space-y-3">
                  <div className="flex items-center gap-2 text-white">
                    <ShieldCheck className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <h2 className="text-sm font-bold">Audit Trail</h2>
                  </div>
                  {detail.audit_history.length === 0 ? (
                    <p className="text-xs text-slate-400">No audit log entries recorded for this ledger row.</p>
                  ) : (
                    <div className="divide-y divide-slate-800 border border-slate-800 rounded-xl overflow-hidden">
                      {detail.audit_history.map((a) => (
                        <div key={a.id} className="p-3 bg-slate-950/50 text-xs space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-semibold text-sky-300">{a.action}</span>
                            <span className="text-slate-400">{formatAdminDateTime(a.created_at)}</span>
                          </div>
                          {a.actor_email && (
                            <p className="text-slate-400">Actor: {a.actor_email}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </section>
              </div>

              {/* Right Column: Append-Only Manual Adjustment */}
              <div className="space-y-6">
                {(detail.status === "pending" || detail.status === "adjusted") &&
                  !detail.requires_admin_review &&
                  detail.commission_amount_minor > 0 && (
                    <section className="bg-slate-900 border border-emerald-800/60 rounded-2xl p-5 space-y-3">
                      <div className="flex items-center gap-2 text-emerald-300">
                        <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                        <h2 className="text-sm font-bold">Release for Payout Eligibility</h2>
                      </div>
                      <p className="text-xs text-slate-300 leading-relaxed">
                        Promote this verified ledger entry from{" "}
                        <strong className="text-white">{detail.status}</strong> to{" "}
                        <strong className="text-emerald-300">eligible</strong> so it can be included in the next settlement batch.
                      </p>
                      <button
                        type="button"
                        disabled={promoting}
                        onClick={handleMarkEligible}
                        className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-600 disabled:opacity-60 text-white text-xs font-semibold"
                      >
                        {promoting ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                        <span>Mark Eligible for Settlement</span>
                      </button>
                    </section>
                  )}

                <section className="bg-slate-900 border border-slate-800 rounded-2xl p-5 space-y-4">
                  <div className="flex items-center gap-2 text-white">
                    <SlidersHorizontal className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <h2 className="text-sm font-bold">Record Manual Adjustment</h2>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    Creates a linked append-only adjustment ledger row in{" "}
                    <strong className="text-white">{detail.currency.toUpperCase()}</strong>. Original ledger figures remain immutable.
                  </p>

                  <form onSubmit={handleCreateAdjustment} className="space-y-3">
                    <div>
                      <label htmlFor="adj-amount-minor" className="block text-xs font-semibold text-slate-300 mb-1">
                        Adjustment Amount (minor units, {detail.currency.toUpperCase()})
                      </label>
                      <input
                        id="adj-amount-minor"
                        type="number"
                        step="1"
                        value={adjustmentMinor}
                        onChange={(e) => setAdjustmentMinor(e.target.value)}
                        placeholder="e.g. -500 or 1000"
                        className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-500"
                      />
                    </div>
                    <div>
                      <label htmlFor="adj-reason" className="block text-xs font-semibold text-slate-300 mb-1">
                        Audit Reason (required)
                      </label>
                      <textarea
                        id="adj-reason"
                        rows={3}
                        value={adjustmentReason}
                        onChange={(e) => setAdjustmentReason(e.target.value)}
                        placeholder="Explain why this manual adjustment is being recorded..."
                        className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-700 text-sm text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-500"
                      />
                    </div>

                    {adjustFeedback && (
                      <div
                        className={`rounded-xl p-3 text-xs flex items-start gap-2 ${
                          adjustFeedback.type === "ok"
                            ? "bg-emerald-950/60 border border-emerald-800 text-emerald-200"
                            : "bg-red-950/60 border border-red-800 text-red-200"
                        }`}
                      >
                        {adjustFeedback.type === "ok" ? (
                          <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                        ) : (
                          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                        )}
                        <span>{adjustFeedback.msg}</span>
                      </div>
                    )}

                    <button
                      type="submit"
                      disabled={adjusting}
                      className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-600 text-white text-xs font-semibold disabled:opacity-50"
                    >
                      {adjusting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
                      <span>Append Manual Adjustment</span>
                    </button>
                  </form>
                </section>
              </div>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
