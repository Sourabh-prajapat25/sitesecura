"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Loader2,
  PauseCircle,
  Play,
  RefreshCw,
  ShieldCheck,
  X,
  XCircle,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import {
  AdminPartnerPayoutProfileStatusBadge,
  AdminPartnerPayoutStatusBadge,
} from "@/components/admin/AdminPartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type { AdminPartnerPayoutDetail } from "@/types";

type ModalAction =
  | null
  | "approve"
  | "reject"
  | "processing"
  | "mark-paid"
  | "mark-failed"
  | "hold"
  | "release-hold";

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

export default function AdminPartnerPayoutDetailPage() {
  const params = useParams();
  const payoutId = typeof params?.id === "string" ? params.id : "";

  const [detail, setDetail] = useState<AdminPartnerPayoutDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [bannerSuccess, setBannerSuccess] = useState<string | null>(null);

  const [modalAction, setModalAction] = useState<ModalAction>(null);
  const [confirmApproval, setConfirmApproval] = useState(false);
  const [reasonText, setReasonText] = useState("");
  const [adminNotes, setAdminNotes] = useState("");
  const [externalPaymentRef, setExternalPaymentRef] = useState("");
  const [externalPaymentMethod, setExternalPaymentMethod] = useState("bank_transfer");
  const [paidAtInput, setPaidAtInput] = useState("");
  const [confirmedAmountMinor, setConfirmedAmountMinor] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!payoutId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getAdminPartnerPayoutDetail(payoutId);
      setDetail(res);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load payout statement.");
    } finally {
      setLoading(false);
    }
  }, [payoutId]);

  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);

  const openModal = (action: Exclude<ModalAction, null>) => {
    setModalAction(action);
    setModalError(null);
    setConfirmApproval(false);
    setReasonText("");
    setAdminNotes(detail?.admin_notes || "");
    if (detail) {
      setExternalPaymentMethod(detail.payout_method_snapshot || "bank_transfer");
      setConfirmedAmountMinor(String(detail.net_payout_amount_minor));
      const nowLocal = new Date(Date.now() - new Date().getTimezoneOffset() * 60_000);
      setPaidAtInput(nowLocal.toISOString().slice(0, 16));
    }
    setExternalPaymentRef("");
  };

  const handleTransitionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !modalAction) return;

    try {
      setModalError(null);
      let payload: Record<string, any> = {};

      if (modalAction === "approve") {
        if (!confirmApproval) {
          setModalError("Check the confirmation box to confirm payout approval (this does not record a payment).");
          return;
        }
        payload = { confirm_approval: true, admin_notes: adminNotes.trim() || undefined };
      } else if (modalAction === "processing") {
        payload = { admin_notes: adminNotes.trim() || undefined };
      } else if (modalAction === "mark-paid") {
        if (externalPaymentRef.trim().length < 4) {
          setModalError("Enter an external bank/UPI/transfer reference of at least 4 characters.");
          return;
        }
        const parsedMinor = Number.parseInt(confirmedAmountMinor.trim(), 10);
        if (!Number.isFinite(parsedMinor) || parsedMinor !== detail.net_payout_amount_minor) {
          setModalError(
            `Confirmed minor-unit amount must equal the net payout amount (${detail.net_payout_amount_minor}).`
          );
          return;
        }
        const paidAtIso = paidAtInput ? new Date(paidAtInput).toISOString() : new Date().toISOString();
        payload = {
          external_payment_reference: externalPaymentRef.trim(),
          paid_at: paidAtIso,
          external_payment_method: externalPaymentMethod.trim(),
          confirmed_paid_amount_minor: parsedMinor,
          currency: detail.currency,
          admin_notes: adminNotes.trim() || undefined,
        };
      } else {
        if (reasonText.trim().length < 5) {
          setModalError("Please provide a reason of at least 5 characters.");
          return;
        }
        payload = { reason: reasonText.trim(), admin_notes: adminNotes.trim() || undefined };
      }

      setSubmitting(true);
      const res = await api.transitionAdminPartnerPayout(detail.id, modalAction, payload);
      setDetail(res.payout);
      setModalAction(null);
      setBannerSuccess(`Updated payout ${detail.payout_reference} from ${res.previous_status} to ${res.new_status}.`);
    } catch (err: any) {
      setModalError(err?.message || "Transition failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <Link
            href="/admin/partner-payouts"
            className="inline-flex items-center gap-1.5 text-sm text-sky-300 hover:text-sky-200"
          >
            <ArrowLeft className="w-4 h-4" aria-hidden="true" />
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

        {loading ? (
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 flex items-center justify-center gap-3 text-slate-300 text-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
            <span>Loading payout statement...</span>
          </div>
        ) : errorMessage || !detail ? (
          <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-4 flex items-center gap-3 text-sm text-red-200">
            <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage || "Payout not found."}</span>
          </div>
        ) : (
          <>
            {/* Header & Action Controls */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-6 space-y-5">
              <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-xs text-sky-300">{detail.payout_reference}</span>
                    <AdminPartnerPayoutStatusBadge status={detail.status} />
                    <AdminPartnerPayoutProfileStatusBadge status={detail.payout_profile_verification_status} />
                  </div>
                  <h1 className="text-2xl font-bold text-slate-100 mt-2">
                    {detail.partner_business_name} — {detail.net_payout_display}
                  </h1>
                  <p className="text-xs text-slate-400 mt-1">
                    {detail.status_explanation} · Period: {formatDateTime(detail.settlement_period_start)} to{" "}
                    {formatDateTime(detail.settlement_period_end)}
                  </p>
                </div>

                {/* State-gated Manual Controls */}
                <div className="flex flex-wrap items-center gap-2">
                  {(detail.status === "draft" || detail.status === "pending_review") && (
                    <button
                      type="button"
                      onClick={() => openModal("approve")}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-sky-700 hover:bg-sky-600 text-white"
                    >
                      <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                      <span>Approve Payout</span>
                    </button>
                  )}
                  {(detail.status === "approved" || detail.status === "failed") && (
                    <button
                      type="button"
                      onClick={() => openModal("processing")}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-sky-700 hover:bg-sky-600 text-white"
                    >
                      <RefreshCw className="w-4 h-4" aria-hidden="true" />
                      <span>Mark Processing</span>
                    </button>
                  )}
                  {(detail.status === "approved" || detail.status === "processing") && (
                    <button
                      type="button"
                      onClick={() => openModal("mark-paid")}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-emerald-700 hover:bg-emerald-600 text-white"
                    >
                      <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                      <span>Record External Payment (Mark Paid)</span>
                    </button>
                  )}
                  {(detail.status === "approved" || detail.status === "processing") && (
                    <button
                      type="button"
                      onClick={() => openModal("mark-failed")}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-rose-900/70 text-rose-200 border border-slate-700"
                    >
                      <AlertTriangle className="w-4 h-4" aria-hidden="true" />
                      <span>Mark Failed</span>
                    </button>
                  )}
                  {(detail.status === "draft" ||
                    detail.status === "pending_review" ||
                    detail.status === "approved" ||
                    detail.status === "processing" ||
                    detail.status === "failed") && (
                    <button
                      type="button"
                      onClick={() => openModal("hold")}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-amber-200 border border-slate-700"
                    >
                      <PauseCircle className="w-4 h-4" aria-hidden="true" />
                      <span>Place On Hold</span>
                    </button>
                  )}
                  {detail.status === "on_hold" && (
                    <button
                      type="button"
                      onClick={() => openModal("release-hold")}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bg-sky-700 hover:bg-sky-600 text-white"
                    >
                      <Play className="w-4 h-4" aria-hidden="true" />
                      <span>Release Hold</span>
                    </button>
                  )}
                  {(detail.status === "draft" ||
                    detail.status === "pending_review" ||
                    detail.status === "approved" ||
                    detail.status === "on_hold" ||
                    detail.status === "failed") && (
                    <button
                      type="button"
                      onClick={() => openModal("reject")}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-medium bg-slate-800 hover:bg-red-900/70 text-red-200 border border-slate-700"
                    >
                      <XCircle className="w-4 h-4" aria-hidden="true" />
                      <span>Reject &amp; Release Commissions</span>
                    </button>
                  )}
                </div>
              </div>

              {detail.post_payout_discrepancy && (
                <div className="rounded-lg border border-amber-700/60 bg-amber-950/50 p-3 text-xs text-amber-200 flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span>
                    Post-payout discrepancy flagged: one or more settled commission entries were reversed or adjusted after payment.
                  </span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 pt-2">
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                  <div className="text-xs text-slate-400">Gross Eligible</div>
                  <div className="text-base font-semibold text-slate-100 mt-0.5">{detail.gross_commission_display}</div>
                </div>
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                  <div className="text-xs text-slate-400">Reversals / Adjustments</div>
                  <div className="text-base font-semibold text-slate-100 mt-0.5">
                    {detail.reversal_display} / {detail.adjustment_display}
                  </div>
                </div>
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                  <div className="text-xs text-slate-400">Masked Destination</div>
                  <div className="text-xs font-mono text-slate-100 mt-1">{detail.masked_destination_snapshot}</div>
                </div>
                <div className="bg-slate-950 border border-slate-800 rounded-lg p-3">
                  <div className="text-xs text-slate-400">External Payment Ref</div>
                  <div className="text-xs font-mono text-emerald-300 mt-1">
                    {detail.external_payment_reference || "Not yet paid"}
                  </div>
                </div>
              </div>
            </div>

            {/* Included Commission Entries */}
            <div className="bg-slate-900 border border-slate-800 rounded-xl overflow-hidden">
              <div className="px-4 py-3 border-b border-slate-800">
                <h2 className="text-sm font-semibold text-slate-100">
                  Included Commission Ledger Entries ({detail.items.length})
                </h2>
              </div>
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-slate-800 text-sm">
                  <thead className="bg-slate-950/60 text-left text-xs uppercase tracking-wider text-slate-400">
                    <tr>
                      <th className="px-4 py-3 font-medium">Commission Reference</th>
                      <th className="px-4 py-3 font-medium">Type</th>
                      <th className="px-4 py-3 font-medium">Amount</th>
                      <th className="px-4 py-3 font-medium">Reservation State</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800 text-slate-200">
                    {detail.items.map((it) => (
                      <tr key={it.id}>
                        <td className="px-4 py-3 font-mono text-xs text-sky-300">{it.entry_reference}</td>
                        <td className="px-4 py-3 text-xs">{it.entry_type.replace("_", " ")}</td>
                        <td className="px-4 py-3 font-semibold">{it.commission_amount_display}</td>
                        <td className="px-4 py-3 text-xs">
                          {it.is_released ? "Released back to ledger" : detail.status === "paid" ? "Settled" : "Reserved in payout"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Timeline & Audit History */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                <h2 className="text-sm font-semibold text-slate-100">Settlement Timeline</h2>
                <ul className="space-y-3">
                  {detail.timeline.map((ev) => (
                    <li key={ev.event_key} className="text-xs border-l-2 border-sky-700 pl-3">
                      <div className="font-semibold text-slate-100">{ev.label}</div>
                      <div className="text-slate-400">{formatDateTime(ev.timestamp)}</div>
                      {ev.detail && <div className="text-slate-300 mt-0.5">{ev.detail}</div>}
                    </li>
                  ))}
                </ul>
              </div>

              <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
                <h2 className="text-sm font-semibold text-slate-100">Admin Notes &amp; Audit Trail</h2>
                {detail.admin_notes && (
                  <div className="text-xs bg-slate-950 border border-slate-800 rounded-lg p-3 text-slate-300">
                    <span className="font-semibold text-slate-200">Private Admin Notes: </span>
                    {detail.admin_notes}
                  </div>
                )}
                {detail.audit_history.length === 0 ? (
                  <p className="text-xs text-slate-400">No admin audit actions recorded yet.</p>
                ) : (
                  <ul className="space-y-2.5 max-h-64 overflow-y-auto">
                    {detail.audit_history.map((a) => (
                      <li key={a.id} className="text-xs bg-slate-950 border border-slate-800 rounded-lg p-2.5">
                        <div className="flex items-center justify-between text-slate-300">
                          <span className="font-mono text-sky-300">{a.action}</span>
                          <span className="text-slate-400">{formatDateTime(a.created_at)}</span>
                        </div>
                        {a.actor_email && <div className="text-slate-400 mt-0.5">By: {a.actor_email}</div>}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </>
        )}
      </div>

      {/* Transition Modal */}
      {detail && modalAction && (
        <div
          className="fixed inset-0 z-50 bg-black/75 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="payout-transition-title"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-xl max-w-lg w-full p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="payout-transition-title" className="text-lg font-bold text-slate-100">
                  {modalAction === "approve" && "Confirm Payout Approval"}
                  {modalAction === "processing" && "Mark Payout Processing"}
                  {modalAction === "mark-paid" && "Record Manual External Payment"}
                  {modalAction === "mark-failed" && "Mark Transfer Failed"}
                  {modalAction === "hold" && "Place Payout On Hold"}
                  {modalAction === "release-hold" && "Release Payout Hold"}
                  {modalAction === "reject" && "Reject Payout & Release Commissions"}
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  {detail.payout_reference} · {detail.partner_business_name} · {detail.net_payout_display}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setModalAction(null)}
                aria-label="Close modal"
                className="text-slate-400 hover:text-slate-200 p-1"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {modalError && (
              <div className="rounded-lg border border-red-700/60 bg-red-950/60 p-3 text-xs text-red-200">
                {modalError}
              </div>
            )}

            <form onSubmit={handleTransitionSubmit} className="space-y-4">
              {modalAction === "approve" && (
                <label className="flex items-start gap-2.5 text-xs text-slate-200 bg-slate-950 border border-slate-800 rounded-lg p-3">
                  <input
                    type="checkbox"
                    checked={confirmApproval}
                    onChange={(e) => setConfirmApproval(e.target.checked)}
                    className="mt-0.5 rounded border-slate-600 bg-slate-900"
                  />
                  <span>
                    I confirm this payout of <strong>{detail.net_payout_display}</strong> to{" "}
                    <span className="font-mono">{detail.masked_destination_snapshot}</span> is approved for manual external transfer. Approving does NOT mark it paid.
                  </span>
                </label>
              )}

              {modalAction === "mark-paid" && (
                <>
                  <div>
                    <label htmlFor="mark-paid-ref" className="block text-xs font-medium text-slate-300 mb-1">
                      External Bank / UPI Transfer Reference
                    </label>
                    <input
                      id="mark-paid-ref"
                      type="text"
                      maxLength={150}
                      value={externalPaymentRef}
                      onChange={(e) => setExternalPaymentRef(e.target.value)}
                      placeholder="e.g., UTR-432198765432 or ACH-987654"
                      className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label htmlFor="mark-paid-method" className="block text-xs font-medium text-slate-300 mb-1">
                        Transfer Method
                      </label>
                      <select
                        id="mark-paid-method"
                        value={externalPaymentMethod}
                        onChange={(e) => setExternalPaymentMethod(e.target.value)}
                        className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                      >
                        <option value="bank_transfer">Bank Transfer (NEFT/IMPS/ACH/Wire)</option>
                        <option value="upi">UPI</option>
                      </select>
                    </div>
                    <div>
                      <label htmlFor="mark-paid-at" className="block text-xs font-medium text-slate-300 mb-1">
                        Paid Timestamp (Local to UTC)
                      </label>
                      <input
                        id="mark-paid-at"
                        type="datetime-local"
                        value={paidAtInput}
                        onChange={(e) => setPaidAtInput(e.target.value)}
                        className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                      />
                    </div>
                  </div>
                  <div>
                    <label htmlFor="mark-paid-minor" className="block text-xs font-medium text-slate-300 mb-1">
                      Confirmed Paid Minor Units ({detail.currency.toUpperCase()} — expected {detail.net_payout_amount_minor})
                    </label>
                    <input
                      id="mark-paid-minor"
                      type="number"
                      value={confirmedAmountMinor}
                      onChange={(e) => setConfirmedAmountMinor(e.target.value)}
                      className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100 font-mono"
                    />
                  </div>
                </>
              )}

              {(modalAction === "reject" ||
                modalAction === "mark-failed" ||
                modalAction === "hold" ||
                modalAction === "release-hold") && (
                <div>
                  <label htmlFor="transition-reason" className="block text-xs font-medium text-slate-300 mb-1">
                    Reason (Required, min 5 chars)
                  </label>
                  <textarea
                    id="transition-reason"
                    rows={3}
                    maxLength={1000}
                    value={reasonText}
                    onChange={(e) => setReasonText(e.target.value)}
                    placeholder="Provide clear reason for audit trail..."
                    className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                  />
                </div>
              )}

              <div>
                <label htmlFor="transition-admin-notes" className="block text-xs font-medium text-slate-300 mb-1">
                  Internal Admin Notes (Private — never shown to partner)
                </label>
                <textarea
                  id="transition-admin-notes"
                  rows={2}
                  maxLength={2000}
                  value={adminNotes}
                  onChange={(e) => setAdminNotes(e.target.value)}
                  placeholder="Optional internal audit note..."
                  className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-700 text-sm text-slate-100"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalAction(null)}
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
                  <span>Confirm Transition</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
