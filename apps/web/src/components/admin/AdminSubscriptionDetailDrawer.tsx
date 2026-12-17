"use client";

import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  Ban,
  CheckCircle2,
  Clock,
  CreditCard,
  Loader2,
  Mail,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sliders,
  Webhook,
  X,
} from "lucide-react";
import type {
  AdminSubscriptionActionResponse,
  AdminSubscriptionDetailResponse,
  AdminWebhookEventSummary,
} from "@/types";

interface AdminSubscriptionDetailDrawerProps {
  open: boolean;
  loading: boolean;
  error: string | null;
  detail: AdminSubscriptionDetailResponse | null;
  onClose: () => void;
  onOpenOverride: (orgId: string, orgName: string, currentPlan: string) => void;
  onReconcile: (subscriptionId: string, reason: string) => Promise<AdminSubscriptionActionResponse>;
  onCancel: (
    subscriptionId: string,
    cancelAtPeriodEnd: boolean,
    reason: string
  ) => Promise<AdminSubscriptionActionResponse>;
  onRetryWebhook: (webhookEventId: string, reason: string) => Promise<AdminSubscriptionActionResponse>;
}

export function formatMinorMoney(amountMinor?: number | null, currency?: string | null): string {
  if (amountMinor === null || amountMinor === undefined) return "—";
  const curr = (currency || "inr").toUpperCase();
  const major = amountMinor / 100;
  try {
    return new Intl.NumberFormat(curr === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency: curr,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(major);
  } catch {
    return `${curr} ${major.toFixed(2)}`;
  }
}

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

export function AdminSubscriptionStatusBadge({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  const tone =
    s === "active" || s === "processed" || s === "delivered" || s === "succeeded"
      ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
      : s === "trialing" || s === "sent" || s === "pending"
      ? "bg-cyan-500/15 text-cyan-300 border-cyan-500/30"
      : s === "past_due" || s === "on_hold" || s === "paused" || s === "bounced"
      ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
      : s === "failed" || s === "incomplete_expired" || s === "complained" || s === "refunded"
      ? "bg-red-500/15 text-red-300 border-red-500/30"
      : "bg-slate-800 text-slate-300 border-slate-700";

  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-[11px] font-semibold uppercase tracking-wide border ${tone}`}>
      {status}
    </span>
  );
}

export function AdminSubscriptionDetailDrawer({
  open,
  loading,
  error,
  detail,
  onClose,
  onOpenOverride,
  onReconcile,
  onCancel,
  onRetryWebhook,
}: AdminSubscriptionDetailDrawerProps) {
  const [confirmMode, setConfirmMode] = useState<
    | null
    | { type: "reconcile" }
    | { type: "cancel"; cancelAtPeriodEnd: boolean }
    | { type: "webhook"; webhook: AdminWebhookEventSummary }
  >(null);
  const [actionReason, setActionReason] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [actionFeedback, setActionFeedback] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (!open) {
      setConfirmMode(null);
      setActionReason("");
      setActionFeedback(null);
      setSubmitting(false);
    }
  }, [open]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open && !submitting) {
        if (confirmMode) setConfirmMode(null);
        else onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, confirmMode, submitting, onClose]);

  if (!open) return null;

  const sub = detail?.subscription;
  const caps = detail?.capabilities;

  const handleConfirmSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || !confirmMode || submitting) return;
    const trimmed = actionReason.trim();
    if (trimmed.length < 5) {
      setActionFeedback({ kind: "error", text: "Please enter a justification reason of at least 5 characters." });
      return;
    }

    try {
      setSubmitting(true);
      setActionFeedback(null);
      let res: AdminSubscriptionActionResponse;
      if (confirmMode.type === "reconcile") {
        res = await onReconcile(detail.subscription.id, trimmed);
      } else if (confirmMode.type === "cancel") {
        res = await onCancel(detail.subscription.id, confirmMode.cancelAtPeriodEnd, trimmed);
      } else {
        res = await onRetryWebhook(confirmMode.webhook.id, trimmed);
      }
      setActionFeedback({ kind: "success", text: res.message || "Operation completed." });
      setConfirmMode(null);
      setActionReason("");
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Operation failed.";
      setActionFeedback({ kind: "error", text: msg });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/70 backdrop-blur-sm">
      <div
        role="dialog"
        aria-modal="true"
        aria-label="Subscription & Billing Inspection Drawer"
        className="w-full max-w-3xl h-full bg-[#090f1d] border-l border-slate-800 flex flex-col shadow-2xl"
      >
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-800 bg-[#0d1527]">
          <div>
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <CreditCard className="w-5 h-5 text-cyan-400" />
              {sub ? sub.organization_name : "Subscription Details"}
            </h2>
            {sub && (
              <p className="text-xs text-slate-400 mt-0.5 font-mono">
                Sub ID: {sub.id} • Org ID: {sub.organization_id}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            aria-label="Close drawer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {loading ? (
            <div className="py-16 flex flex-col items-center justify-center text-slate-400 gap-3">
              <Loader2 className="w-7 h-7 animate-spin text-cyan-400" />
              <span className="text-sm">Loading subscription ledger and telemetry...</span>
            </div>
          ) : error ? (
            <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-sm flex items-start gap-2.5">
              <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" />
              <div>{error}</div>
            </div>
          ) : detail && sub && caps ? (
            <>
              {actionFeedback && (
                <div
                  className={`p-3.5 rounded-xl border text-sm flex items-start gap-2.5 ${
                    actionFeedback.kind === "success"
                      ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                      : "bg-red-500/10 border-red-500/30 text-red-300"
                  }`}
                >
                  {actionFeedback.kind === "success" ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
                  ) : (
                    <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
                  )}
                  <span>{actionFeedback.text}</span>
                </div>
              )}

              {/* Section 1: Organization & Entitlements */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    1. Organization & Entitlements
                  </h3>
                  <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 uppercase">
                    {detail.organization_type} • Onboarding: {detail.onboarding_status}
                  </span>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                  <div>
                    <div className="text-slate-500">Owner Email</div>
                    <div className="text-slate-200 font-medium break-all mt-0.5">
                      {detail.owner_email || "—"}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Websites Used</div>
                    <div className="text-white font-semibold mt-0.5">
                      {detail.entitlements.used_websites} /{" "}
                      {detail.entitlements.max_websites >= 999 ? "Unlimited" : detail.entitlements.max_websites}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Monthly Scans Used</div>
                    <div className="text-white font-semibold mt-0.5">
                      {detail.entitlements.used_scans} /{" "}
                      {detail.entitlements.max_scans_per_month >= 999999
                        ? "Unlimited"
                        : detail.entitlements.max_scans_per_month}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Effective Plan</div>
                    <div className="text-cyan-300 font-bold uppercase mt-0.5">{sub.plan}</div>
                  </div>
                </div>
              </section>

              {/* Section 2: Subscription & Masked Gateway Identifiers */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    2. Subscription & Gateway State
                  </h3>
                  <div className="flex items-center gap-2">
                    <span className="px-2 py-0.5 rounded bg-blue-500/15 border border-blue-500/30 text-blue-300 text-[11px] font-semibold uppercase">
                      {sub.provider}
                    </span>
                    <AdminSubscriptionStatusBadge status={sub.status} />
                    {sub.cancel_at_period_end && (
                      <span className="px-2 py-0.5 rounded bg-amber-500/15 border border-amber-500/30 text-amber-300 text-[11px] font-semibold">
                        Cancel at Period End
                      </span>
                    )}
                  </div>
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                  <div>
                    <div className="text-slate-500">Amount / Interval</div>
                    <div className="text-white font-semibold mt-0.5">
                      {formatMinorMoney(sub.amount_cents, sub.currency)} / {sub.billing_interval}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Current Period</div>
                    <div className="text-slate-200 mt-0.5">
                      {formatDateTime(sub.current_period_start)} → {formatDateTime(sub.current_period_end)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Last Webhook / Payment</div>
                    <div className="text-slate-300 mt-0.5">
                      WH: {formatDateTime(sub.last_webhook_event_at)}
                      <br />
                      Pay: {formatDateTime(sub.last_payment_succeeded_at)}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Provider Customer (Masked)</div>
                    <div className="font-mono text-slate-300 mt-0.5">
                      {sub.provider_customer_id_masked || sub.stripe_customer_id || "—"}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Provider Sub (Masked)</div>
                    <div className="font-mono text-slate-300 mt-0.5">
                      {sub.provider_subscription_id_masked || sub.razorpay_subscription_id_masked || sub.stripe_subscription_id || "—"}
                    </div>
                  </div>
                  <div>
                    <div className="text-slate-500">Currency</div>
                    <div className="text-slate-200 font-semibold uppercase mt-0.5">{sub.currency}</div>
                  </div>
                </div>
              </section>

              {/* Section 3: Capability-Gated Operations */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  3. Billing Operations
                </h3>
                <div className="flex flex-wrap gap-2.5">
                  <button
                    type="button"
                    disabled={submitting}
                    onClick={() => onOpenOverride(sub.organization_id, sub.organization_name, sub.plan)}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-colors"
                  >
                    <Sliders className="w-3.5 h-3.5" />
                    Override Plan
                  </button>

                  <button
                    type="button"
                    disabled={!caps.can_reconcile || submitting}
                    onClick={() => {
                      setActionReason("");
                      setActionFeedback(null);
                      setConfirmMode({ type: "reconcile" });
                    }}
                    title={caps.reconcile_reason || "Verify & sync latest state from payment gateway"}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 disabled:bg-slate-800 disabled:text-slate-500 disabled:border-slate-700 text-white border border-transparent transition-colors"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    Reconcile Provider State
                  </button>

                  <button
                    type="button"
                    disabled={!caps.can_cancel_period_end || submitting}
                    onClick={() => {
                      setActionReason("");
                      setActionFeedback(null);
                      setConfirmMode({ type: "cancel", cancelAtPeriodEnd: true });
                    }}
                    title={caps.cancel_reason || "Schedule cancellation at end of current cycle"}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-amber-600/90 hover:bg-amber-500 disabled:bg-slate-800 disabled:text-slate-500 text-white transition-colors"
                  >
                    <Clock className="w-3.5 h-3.5" />
                    Cancel at Period End
                  </button>

                  <button
                    type="button"
                    disabled={!caps.can_cancel_immediate || submitting}
                    onClick={() => {
                      setActionReason("");
                      setActionFeedback(null);
                      setConfirmMode({ type: "cancel", cancelAtPeriodEnd: false });
                    }}
                    title={caps.cancel_reason || "Cancel immediately at provider and downgrade to Free"}
                    className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold bg-red-600/90 hover:bg-red-500 disabled:bg-slate-800 disabled:text-slate-500 text-white transition-colors"
                  >
                    <Ban className="w-3.5 h-3.5" />
                    Cancel Immediately
                  </button>
                </div>

                {/* Capability Explanations & Read-Only Refund Policy Notice */}
                <div className="text-[11px] text-slate-400 space-y-1 pt-1">
                  {caps.reconcile_reason && <div>• Reconcile: {caps.reconcile_reason}</div>}
                  {caps.cancel_reason && <div>• Cancel: {caps.cancel_reason}</div>}
                  <div className="text-slate-400 flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-slate-500 shrink-0" />
                    <span>Refunds (Read-only): {caps.refund_reason}</span>
                  </div>
                </div>

                {/* Inline Audited Confirmation Form */}
                {confirmMode && (
                  <form
                    onSubmit={handleConfirmSubmit}
                    className="mt-3 p-3.5 rounded-xl bg-slate-950/90 border border-cyan-500/30 space-y-3"
                  >
                    <div className="text-xs font-semibold text-white">
                      {confirmMode.type === "reconcile"
                        ? "Confirm Provider Reconciliation (Dodo Payments)"
                        : confirmMode.type === "cancel"
                        ? confirmMode.cancelAtPeriodEnd
                          ? "Confirm Scheduled Cancellation (Period End)"
                          : "Confirm Immediate Subscription Cancellation & Downgrade to Free"
                        : `Confirm Failed Webhook Resync (${confirmMode.webhook.event_type})`}
                    </div>
                    <textarea
                      rows={2}
                      required
                      minLength={5}
                      value={actionReason}
                      onChange={(e) => setActionReason(e.target.value)}
                      placeholder="Mandatory audit justification reason (minimum 5 characters)..."
                      className="w-full px-3 py-2 rounded-lg bg-slate-900 border border-slate-700 text-xs text-white focus:outline-none focus:border-cyan-500"
                    />
                    <div className="flex justify-end gap-2">
                      <button
                        type="button"
                        disabled={submitting}
                        onClick={() => setConfirmMode(null)}
                        className="px-3 py-1.5 rounded-lg text-xs font-medium text-slate-300 bg-slate-800 hover:bg-slate-700"
                      >
                        Dismiss
                      </button>
                      <button
                        type="submit"
                        disabled={submitting}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white"
                      >
                        {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                        Confirm & Record Audit
                      </button>
                    </div>
                  </form>
                )}
              </section>

              {/* Section 4: Payment Transactions */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  4. Payment Transactions ({detail.transactions.length})
                </h3>
                {detail.transactions.length === 0 ? (
                  <p className="text-xs text-slate-500">No recorded payment transactions for this tenant.</p>
                ) : (
                  <div className="space-y-2">
                    {detail.transactions.map((tx) => (
                      <div
                        key={tx.id}
                        className="p-3 rounded-lg bg-slate-900/70 border border-slate-800 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-semibold text-white">
                              Total: {formatMinorMoney(tx.gross_amount_minor ?? tx.amount, tx.currency)}
                            </span>
                            <AdminSubscriptionStatusBadge status={tx.status} />
                            <span className="uppercase text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                              {tx.provider}
                            </span>
                            {tx.dispute_status && (
                              <span className="text-[10px] px-1.5 py-0.5 rounded bg-red-500/20 text-red-300">
                                Dispute: {tx.dispute_status}
                              </span>
                            )}
                          </div>
                          <div className="text-[11px] text-slate-400 font-mono">
                            Payment: {tx.provider_payment_id_masked}
                            {tx.refund_amount ? ` • Refunded: ${formatMinorMoney(tx.refund_amount, tx.currency)}` : ""}
                            {tx.net_amount_minor !== null && tx.net_amount_minor !== undefined
                              ? ` • Base (excl. tax): ${formatMinorMoney(tx.net_amount_minor, tx.currency)}`
                              : ""}
                            {tx.tax_amount_minor !== null && tx.tax_amount_minor !== undefined && tx.tax_amount_minor > 0
                              ? ` • Tax: ${formatMinorMoney(tx.tax_amount_minor, tx.currency)}`
                              : ""}
                          </div>
                          {tx.error_code && (
                            <div className="text-[11px] text-red-400">
                              Error: {tx.error_code} {tx.error_description ? `— ${tx.error_description}` : ""}
                            </div>
                          )}
                        </div>
                        <div className="text-[11px] text-slate-500 shrink-0">
                          {formatDateTime(tx.payment_succeeded_at || tx.created_at)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Section 5: Webhook Events */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Webhook className="w-3.5 h-3.5 text-cyan-400" />
                  5. Webhook Event Ledger ({detail.webhook_events.length})
                </h3>
                {detail.webhook_events.length === 0 ? (
                  <p className="text-xs text-slate-500">No webhook events matched for this organization.</p>
                ) : (
                  <div className="space-y-2">
                    {detail.webhook_events.map((wh) => (
                      <div
                        key={wh.id}
                        className="p-3 rounded-lg bg-slate-900/70 border border-slate-800 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                      >
                        <div className="space-y-0.5">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-mono font-semibold text-white">{wh.event_type}</span>
                            <AdminSubscriptionStatusBadge status={wh.processing_status} />
                            <span className="text-[10px] uppercase px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">
                              {wh.provider} • attempts: {wh.attempt_count}
                            </span>
                          </div>
                          <div className="text-[11px] text-slate-400 font-mono">
                            Event: {wh.provider_event_id_masked} • Received: {formatDateTime(wh.received_at)}
                          </div>
                          {wh.last_error_code && (
                            <div className="text-[11px] text-red-400">Error: {wh.last_error_code}</div>
                          )}
                        </div>
                        {wh.processing_status === "failed" && (
                          <button
                            type="button"
                            disabled={!wh.can_retry_resync || submitting}
                            title={wh.retry_disabled_reason || "Resync against authoritative gateway state"}
                            onClick={() => {
                              setActionReason("");
                              setActionFeedback(null);
                              setConfirmMode({ type: "webhook", webhook: wh });
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-cyan-600 hover:bg-cyan-500 disabled:bg-slate-800 disabled:text-slate-500 text-white shrink-0"
                          >
                            <RotateCcw className="w-3 h-3" />
                            Resync
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Section 6: Billing Email Deliveries */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <Mail className="w-3.5 h-3.5 text-blue-400" />
                  6. Billing Email Deliveries ({detail.email_deliveries.length})
                </h3>
                {detail.email_deliveries.length === 0 ? (
                  <p className="text-xs text-slate-500">No billing email delivery records found.</p>
                ) : (
                  <div className="space-y-2">
                    {detail.email_deliveries.map((ed) => (
                      <div
                        key={ed.id}
                        className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800 text-xs flex items-center justify-between gap-2"
                      >
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="font-mono text-white">{ed.template_id || "billing_email"}</span>
                            <AdminSubscriptionStatusBadge status={ed.status} />
                          </div>
                          <div className="text-[11px] text-slate-400 mt-0.5">
                            To: {ed.recipient_email_masked} • Attempts: {ed.attempt_count}
                            {ed.last_error_code ? ` • Error: ${ed.last_error_code}` : ""}
                          </div>
                        </div>
                        <div className="text-[11px] text-slate-500 shrink-0">
                          {formatDateTime(ed.delivered_at || ed.sent_at || ed.failed_at || ed.created_at)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Section 7: Audit Trail */}
              <section className="rounded-xl border border-slate-800 bg-[#0d1527] p-4 space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />
                  7. Subscription Audit Trail ({detail.audit_logs.length})
                </h3>
                {detail.audit_logs.length === 0 ? (
                  <p className="text-xs text-slate-500">No audit trail entries recorded yet.</p>
                ) : (
                  <div className="space-y-2">
                    {detail.audit_logs.map((log) => (
                      <div
                        key={log.id}
                        className="p-2.5 rounded-lg bg-slate-900/70 border border-slate-800 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono font-semibold text-cyan-300">{log.action}</span>
                          <span className="text-[11px] text-slate-500">{formatDateTime(log.created_at)}</span>
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Actor: {log.user_email || log.user_id || "System"} • Entity: {log.entity_type}
                        </div>
                        {log.metadata_json && Object.keys(log.metadata_json).length > 0 && (
                          <pre className="text-[10px] text-slate-400 bg-slate-950/70 rounded p-2 overflow-x-auto">
                            {JSON.stringify(log.metadata_json, null, 2)}
                          </pre>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </section>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
