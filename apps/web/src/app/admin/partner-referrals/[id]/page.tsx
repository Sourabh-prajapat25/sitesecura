"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  CheckCircle2,
  ChevronRight,
  Clock,
  ExternalLink,
  Eye,
  FileText,
  Globe,
  History,
  Info,
  Loader2,
  Mail,
  RefreshCw,
  Save,
  Send,
  ShieldAlert,
  ShieldCheck,
  User,
  XCircle,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AdminPartnerReferralStatusBadge } from "@/components/admin/AdminPartnerReferralStatusBadge";
import { ApiHttpError, api } from "@/lib/api";
import type { AdminPartnerReferralDetail, DomainConsistencyStatus } from "@/types";

function formatDateTime(iso?: string | null): string {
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

function safeExternalHttpHref(raw?: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

function describeDomainConsistency(status: DomainConsistencyStatus): {
  label: string;
  toneClass: string;
} {
  switch (status) {
    case "matched_website_in_org":
      return {
        label: "Submitted domain matches a registered website inside the customer organization.",
        toneClass: "bg-emerald-950/60 border-emerald-800/70 text-emerald-200",
      };
    case "no_websites_in_org_admin_review_required":
      return {
        label:
          "Customer organization has no websites added yet. Manual domain verification recommended.",
        toneClass: "bg-amber-950/60 border-amber-800/70 text-amber-200",
      };
    case "different_domain_in_org_admin_review_required":
      return {
        label:
          "Customer organization owns different domain(s) than submitted website URL. Review carefully before approving.",
        toneClass: "bg-amber-950/60 border-amber-800/70 text-amber-200",
      };
    default:
      return {
        label: "Customer has not selected a SiteSecura organization yet.",
        toneClass: "bg-slate-900 border-slate-700 text-slate-300",
      };
  }
}

function formatDeliveryStatusLabel(status?: string | null): {
  label: string;
  toneClass: string;
} {
  switch ((status || "").toLowerCase()) {
    case "pending":
      return {
        label: "Queued",
        toneClass: "bg-amber-950/70 text-amber-200 border-amber-800/70",
      };
    case "processing":
      return {
        label: "Sending",
        toneClass: "bg-sky-950/70 text-sky-200 border-sky-800/70",
      };
    case "sent":
      return {
        label: "Accepted by provider",
        toneClass: "bg-sky-950/70 text-sky-200 border-sky-800/70",
      };
    case "delivered":
      return {
        label: "Delivered",
        toneClass: "bg-emerald-950/70 text-emerald-200 border-emerald-800/70",
      };
    case "bounced":
      return {
        label: "Bounced",
        toneClass: "bg-red-950/70 text-red-200 border-red-800/70",
      };
    case "complained":
      return {
        label: "Complained",
        toneClass: "bg-rose-950/70 text-rose-200 border-rose-800/70",
      };
    case "failed":
      return {
        label: "Failed",
        toneClass: "bg-red-950/70 text-red-200 border-red-800/70",
      };
    case "cancelled":
      return {
        label: "Cancelled",
        toneClass: "bg-slate-900 text-slate-300 border-slate-700",
      };
    default:
      return {
        label: status || "Unknown",
        toneClass: "bg-slate-900 text-slate-300 border-slate-700",
      };
  }
}

export default function AdminPartnerReferralDetailPage() {
  const params = useParams<{ id: string }>();
  const referralId = params?.id;

  const [detail, setDetail] = useState<AdminPartnerReferralDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{
    tone: "success" | "warning" | "error";
    text: string;
  } | null>(null);

  const [notesDraft, setNotesDraft] = useState("");
  const [savingNotes, setSavingNotes] = useState(false);

  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [deliveryActionId, setDeliveryActionId] = useState<string | null>(null);
  const [activeModal, setActiveModal] = useState<"approve" | "reject" | null>(null);
  const [rejectionReason, setRejectionReason] = useState("");
  const [customerVisibleReason, setCustomerVisibleReason] = useState("");

  const loadDetail = useCallback(async () => {
    if (!referralId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const data = await api.getAdminPartnerReferralDetail(referralId);
      setDetail(data);
      setNotesDraft(data.admin_notes || "");
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load referral detail.");
    } finally {
      setLoading(false);
    }
  }, [referralId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleSaveNotes = async () => {
    if (!detail) return;
    try {
      setSavingNotes(true);
      setFeedback(null);
      const updated = await api.updateAdminPartnerReferralNotes(detail.id, notesDraft);
      setDetail(updated);
      setNotesDraft(updated.admin_notes || "");
      setFeedback({ tone: "success", text: "Private internal admin notes saved." });
    } catch (err: any) {
      setFeedback({
        tone: "error",
        text: err?.message || "Unable to save internal notes.",
      });
    } finally {
      setSavingNotes(false);
    }
  };

  const handleStatusTransition = async (targetStatus: "under_review" | "approved" | "rejected") => {
    if (!detail) return;
    if (targetStatus === "rejected" && !rejectionReason.trim()) {
      setFeedback({
        tone: "error",
        text: "A private internal rejection reason is required when rejecting a referral.",
      });
      return;
    }

    try {
      setUpdatingStatus(true);
      setFeedback(null);
      const res = await api.updateAdminPartnerReferralStatus(detail.id, {
        target_status: targetStatus,
        expected_current_status: detail.status,
        ...(targetStatus === "rejected"
          ? {
              rejection_reason: rejectionReason.trim(),
              customer_visible_rejection_reason: customerVisibleReason.trim() || undefined,
            }
          : {}),
      });
      setDetail(res.referral);
      setActiveModal(null);
      setRejectionReason("");
      setCustomerVisibleReason("");

      if (targetStatus === "approved") {
        setFeedback({
          tone: res.notification_email_status === "deferred" ? "warning" : "success",
          text:
            res.notification_email_status === "deferred"
              ? "Attribution approved and recorded, though notification email dispatch was deferred."
              : "Attribution approved and recorded. Partner and customer notifications were queued.",
        });
      } else if (targetStatus === "rejected") {
        setFeedback({
          tone: "success",
          text: "Referral rejected and closed without creating attribution.",
        });
      } else {
        setFeedback({
          tone: "success",
          text: "Referral marked Under Review.",
        });
      }
    } catch (err: unknown) {
      const msg =
        err instanceof ApiHttpError
          ? err.message
          : "Unable to update referral status right now.";
      setFeedback({ tone: "error", text: msg });
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleRetryEmailDelivery = async (deliveryId: string) => {
    if (!detail) return;
    try {
      setDeliveryActionId(deliveryId);
      setFeedback(null);
      const updated = await api.retryAdminPartnerReferralEmailDelivery(detail.id, deliveryId);
      setDetail(updated);
      setFeedback({
        tone: "success",
        text: "Delivery attempt executed and ledger status refreshed.",
      });
    } catch (err: unknown) {
      const msg =
        err instanceof ApiHttpError
          ? err.message
          : "Unable to retry referral email delivery right now.";
      setFeedback({ tone: "error", text: msg });
    } finally {
      setDeliveryActionId(null);
    }
  };

  const handleSyncEmailStatus = async (deliveryId: string) => {
    if (!detail) return;
    try {
      setDeliveryActionId(deliveryId);
      setFeedback(null);
      const updated = await api.syncAdminPartnerReferralEmailDeliveryStatus(detail.id, deliveryId);
      setDetail(updated);
      setFeedback({
        tone: "success",
        text: "Synchronized authoritative Resend delivery status.",
      });
    } catch (err: unknown) {
      const msg =
        err instanceof ApiHttpError
          ? err.message
          : "Unable to sync delivery status from Resend right now.";
      setFeedback({ tone: "error", text: msg });
    } finally {
      setDeliveryActionId(null);
    }
  };

  const canMarkUnderReview = detail?.status === "customer_confirmed";
  const canReviewDecision =
    detail?.status === "customer_confirmed" || detail?.status === "under_review";
  const canApprove = Boolean(
    canReviewDecision && detail?.eligibility_checks.all_hard_checks_passed
  );
  const websiteHref = safeExternalHttpHref(detail?.submitted_website_url);

  const checkRows = detail
    ? [
        { label: "Partner account active", ok: detail.eligibility_checks.partner_active },
        {
          label: "Customer confirmation completed",
          ok: detail.eligibility_checks.customer_confirmation_completed,
        },
        {
          label: "Customer account email verified",
          ok: detail.eligibility_checks.customer_email_verified,
        },
        {
          label: "Organization ownership / admin role verified",
          ok: detail.eligibility_checks.organization_ownership_verified,
        },
        {
          label: "Organization not already attributed",
          ok: detail.eligibility_checks.organization_not_attributed,
        },
        {
          label: "No prior or active paid subscription payments",
          ok: detail.eligibility_checks.no_prior_paid_subscription,
        },
        {
          label: "No conflicting approved/pending referral",
          ok: detail.eligibility_checks.no_conflicting_referral,
        },
        {
          label: "Not expired or withdrawn",
          ok: detail.eligibility_checks.not_expired_or_withdrawn,
        },
      ]
    : [];

  return (
    <AdminLayout>
      <div className="space-y-6">
        {/* Breadcrumb / Top Nav */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <Link
              href="/admin/partner-referrals"
              className="inline-flex items-center gap-1.5 font-semibold text-sky-300 hover:text-sky-200"
            >
              <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Partner Referrals</span>
            </Link>
            {detail && (
              <>
                <ChevronRight className="w-3.5 h-3.5 text-slate-600" aria-hidden="true" />
                <span className="font-mono text-slate-200">{detail.referral_reference}</span>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={loadDetail}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-100 text-xs font-semibold rounded-xl border border-slate-700"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>Refresh</span>
          </button>
        </div>

        {feedback && (
          <div
            role="status"
            className={`rounded-xl border p-4 flex items-start gap-2.5 text-sm ${
              feedback.tone === "success"
                ? "bg-emerald-950/70 border-emerald-800/80 text-emerald-200"
                : feedback.tone === "warning"
                ? "bg-amber-950/70 border-amber-800/80 text-amber-200"
                : "bg-red-950/70 border-red-800/80 text-red-200"
            }`}
          >
            {feedback.tone === "success" ? (
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            ) : (
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
            )}
            <p>{feedback.text}</p>
          </div>
        )}

        {loading && !detail ? (
          <div className="rounded-2xl bg-slate-950/90 border border-slate-800 p-12 flex items-center justify-center gap-3 text-sm text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
            <span>Loading referral details...</span>
          </div>
        ) : errorMessage || !detail ? (
          <div
            role="alert"
            className="rounded-2xl bg-red-950/60 border border-red-800/70 p-6 flex items-start gap-2.5 text-sm text-red-200"
          >
            <AlertCircle className="w-5 h-5 text-red-300 shrink-0 mt-0.5" aria-hidden="true" />
            <p>{errorMessage || "Referral not found."}</p>
          </div>
        ) : (
          <>
            {/* Header Summary + Review Actions */}
            <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-5">
              <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center gap-2.5">
                    <span className="font-mono text-xs font-bold px-2.5 py-1 rounded-lg bg-sky-950/70 text-sky-300 border border-sky-800/70">
                      {detail.referral_reference}
                    </span>
                    <AdminPartnerReferralStatusBadge status={detail.status} />
                  </div>
                  <h1 className="text-2xl font-bold text-white tracking-tight">
                    {detail.customer_business_name}
                  </h1>
                  <p className="text-xs text-slate-400">
                    Submitted {formatDateTime(detail.created_at)} · Updated{" "}
                    {formatDateTime(detail.updated_at)}
                    {detail.reviewer?.name && <> · Reviewed by {detail.reviewer.name}</>}
                  </p>
                </div>

                {canReviewDecision && (
                  <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                    {canMarkUnderReview && (
                      <button
                        type="button"
                        disabled={updatingStatus}
                        onClick={() => handleStatusTransition("under_review")}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700 text-xs font-semibold disabled:opacity-50"
                      >
                        <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>Mark Under Review</span>
                      </button>
                    )}

                    <button
                      type="button"
                      disabled={updatingStatus || !canApprove}
                      onClick={() => setActiveModal("approve")}
                      title={
                        canApprove
                          ? "Approve partner attribution"
                          : "All hard eligibility checks must pass before approval"
                      }
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-600 disabled:opacity-45 disabled:cursor-not-allowed text-white text-xs font-semibold transition-colors"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Approve Attribution</span>
                    </button>

                    <button
                      type="button"
                      disabled={updatingStatus}
                      onClick={() => setActiveModal("reject")}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-700 hover:bg-red-600 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
                    >
                      <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Reject Referral</span>
                    </button>
                  </div>
                )}
              </div>

              {detail.attribution && (
                <div className="rounded-xl bg-emerald-950/60 border border-emerald-800/70 p-4 flex items-start gap-2.5 text-xs text-emerald-200">
                  <ShieldCheck className="w-4 h-4 text-emerald-300 shrink-0 mt-0.5" aria-hidden="true" />
                  <div>
                    <p className="font-bold">
                      Active Attribution Established ({detail.attribution.status.toUpperCase()})
                    </p>
                    <p className="mt-0.5 text-emerald-300/90">
                      Organization <span className="font-mono">{detail.attribution.organization_id}</span>{" "}
                      attributed to Partner{" "}
                      <span className="font-mono">{detail.partner.partner_reference}</span> on{" "}
                      {formatDateTime(detail.attribution.attributed_at)}.
                    </p>
                  </div>
                </div>
              )}

              {detail.status === "rejected" && (
                <div className="rounded-xl bg-red-950/60 border border-red-800/70 p-4 text-xs text-red-200 space-y-1.5">
                  <p className="font-bold">Referral Rejected</p>
                  <p>
                    <span className="text-red-300 font-semibold">Internal reason:</span>{" "}
                    {detail.rejection_reason || "—"}
                  </p>
                  <p>
                    <span className="text-red-300 font-semibold">External / partner-safe reason:</span>{" "}
                    {detail.customer_visible_rejection_reason || "(Default safe explanation shown)"}
                  </p>
                </div>
              )}
            </section>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              {/* Left 7 Columns */}
              <div className="lg:col-span-7 space-y-6">
                {/* Eligibility Checks Card */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-base font-bold text-white flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-sky-400" aria-hidden="true" />
                      <span>Attribution Eligibility Checks</span>
                    </h2>
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${
                        detail.eligibility_checks.all_hard_checks_passed
                          ? "bg-emerald-950/70 text-emerald-200 border-emerald-800/70"
                          : "bg-amber-950/70 text-amber-200 border-amber-800/70"
                      }`}
                    >
                      {detail.eligibility_checks.all_hard_checks_passed
                        ? "All Hard Checks Passed"
                        : "Checks Pending / Blocked"}
                    </span>
                  </div>

                  <ul className="space-y-2 text-xs">
                    {checkRows.map((row) => (
                      <li
                        key={row.label}
                        className="flex items-center justify-between gap-3 rounded-xl bg-slate-900/70 border border-slate-800 px-3.5 py-2.5"
                      >
                        <span className="text-slate-200">{row.label}</span>
                        {row.ok ? (
                          <span className="inline-flex items-center gap-1 text-emerald-300 font-semibold">
                            <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                            Pass
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-rose-300 font-semibold">
                            <XCircle className="w-3.5 h-3.5" aria-hidden="true" />
                            Fail
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>

                  {(() => {
                    const domInfo = describeDomainConsistency(
                      detail.eligibility_checks.domain_consistency_status
                    );
                    return (
                      <div className={`rounded-xl border p-3.5 text-xs flex items-start gap-2 ${domInfo.toneClass}`}>
                        <Info className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                        <div>
                          <p className="font-semibold">Domain Consistency Signal (Non-Blocking)</p>
                          <p className="mt-0.5">{domInfo.label}</p>
                        </div>
                      </div>
                    );
                  })()}

                  {detail.eligibility_checks.blocking_reasons.length > 0 && (
                    <div className="rounded-xl bg-rose-950/60 border border-rose-800/70 p-3.5 text-xs text-rose-200 space-y-1">
                      <p className="font-semibold flex items-center gap-1.5">
                        <ShieldAlert className="w-4 h-4" aria-hidden="true" />
                        <span>Blocking Reasons</span>
                      </p>
                      <ul className="list-disc pl-5 space-y-0.5">
                        {detail.eligibility_checks.blocking_reasons.map((r) => (
                          <li key={r}>{r}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </section>

                {/* Referral & Customer Details */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-4">
                  <h2 className="text-base font-bold text-white flex items-center gap-2">
                    <Globe className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <span>Submitted Referral Information</span>
                  </h2>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                    <div>
                      <dt className="text-slate-400 font-semibold">Customer Contact</dt>
                      <dd className="mt-1 text-white font-medium">{detail.customer_contact_name}</dd>
                    </div>
                    <div>
                      <dt className="text-slate-400 font-semibold">Customer Business Email</dt>
                      <dd className="mt-1 font-mono text-slate-200">
                        {detail.customer_email_normalized}
                      </dd>
                    </div>
                    <div className="sm:col-span-2">
                      <dt className="text-slate-400 font-semibold">Submitted Website</dt>
                      <dd className="mt-1 flex flex-wrap items-center gap-2 font-mono text-slate-200">
                        <span>{detail.submitted_website_url}</span>
                        {websiteHref && (
                          <a
                            href={websiteHref}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-sky-300 hover:underline font-sans"
                          >
                            <span>Open</span>
                            <ExternalLink className="w-3 h-3" aria-hidden="true" />
                          </a>
                        )}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-slate-400 font-semibold">Normalized Domain</dt>
                      <dd className="mt-1 font-mono text-sky-300">{detail.normalized_website_domain}</dd>
                    </div>
                    <div>
                      <dt className="text-slate-400 font-semibold">Partner Consent Confirmed</dt>
                      <dd className="mt-1 text-slate-200">
                        {detail.partner_consent_confirmed ? "Yes" : "No"}
                      </dd>
                    </div>
                    {detail.relationship_description && (
                      <div className="sm:col-span-2">
                        <dt className="text-slate-400 font-semibold">Agency-Customer Relationship</dt>
                        <dd className="mt-1 text-slate-200 leading-relaxed whitespace-pre-wrap">
                          {detail.relationship_description}
                        </dd>
                      </div>
                    )}
                    {detail.additional_context && (
                      <div className="sm:col-span-2">
                        <dt className="text-slate-400 font-semibold">Additional Context</dt>
                        <dd className="mt-1 text-slate-300 leading-relaxed whitespace-pre-wrap">
                          {detail.additional_context}
                        </dd>
                      </div>
                    )}
                  </dl>
                </section>

                {/* Audit History */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-4">
                  <h2 className="text-base font-bold text-white flex items-center gap-2">
                    <History className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <span>Audit Trail</span>
                  </h2>
                  {detail.audit_history.length === 0 ? (
                    <p className="text-xs text-slate-400">No audit events recorded yet.</p>
                  ) : (
                    <ul className="space-y-2.5 text-xs">
                      {detail.audit_history.map((ev) => (
                        <li
                          key={ev.id}
                          className="rounded-xl bg-slate-900/70 border border-slate-800 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                        >
                          <div>
                            <p className="font-mono font-semibold text-sky-300">{ev.action}</p>
                            {ev.actor_email && (
                              <p className="text-slate-400 mt-0.5">Actor: {ev.actor_email}</p>
                            )}
                          </div>
                          <span className="text-slate-400 shrink-0">
                            {formatDateTime(ev.created_at)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              </div>

              {/* Right 5 Columns */}
              <div className="lg:col-span-5 space-y-6">
                {/* Referring Partner Summary */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-3">
                  <h2 className="text-sm font-bold text-white flex items-center gap-2">
                    <User className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <span>Referring Agency Partner</span>
                  </h2>
                  <dl className="space-y-2 text-xs">
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-400">Business</dt>
                      <dd className="text-white font-semibold">{detail.partner.business_name}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-400">Partner Reference</dt>
                      <dd className="font-mono text-sky-300">{detail.partner.partner_reference}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-400">Partner Status</dt>
                      <dd className="capitalize text-slate-200">{detail.partner.partner_status}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-slate-400">Email</dt>
                      <dd className="font-mono text-slate-300">{detail.partner.business_email}</dd>
                    </div>
                  </dl>
                </section>

                {/* Verified Customer Account & Organization */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-3">
                  <h2 className="text-sm font-bold text-white flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <span>Customer Account &amp; Organization</span>
                  </h2>
                  {detail.selected_organization ? (
                    <dl className="space-y-2 text-xs">
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-400">Organization</dt>
                        <dd className="text-white font-semibold">
                          {detail.selected_organization.organization_name}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-400">Organization Plan</dt>
                        <dd className="uppercase font-semibold text-sky-300">
                          {detail.selected_organization.current_plan}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-400">Customer Role</dt>
                        <dd className="capitalize text-slate-200">
                          {detail.selected_organization.member_role || "—"}
                        </dd>
                      </div>
                      <div className="flex justify-between gap-2">
                        <dt className="text-slate-400">Verified Customer User</dt>
                        <dd className="font-mono text-slate-300">
                          {detail.customer_user?.email || "—"}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-slate-400">Registered Websites</dt>
                        <dd className="mt-1 font-mono text-slate-300">
                          {detail.selected_organization.website_domains.length > 0
                            ? detail.selected_organization.website_domains.join(", ")
                            : "None registered yet"}
                        </dd>
                      </div>
                    </dl>
                  ) : (
                    <p className="text-xs text-slate-400">
                      Customer has not confirmed and selected an organization yet.
                    </p>
                  )}
                </section>

                {/* Private Internal Admin Notes */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-3">
                  <h2 className="text-sm font-bold text-white flex items-center gap-2">
                    <FileText className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <span>Private Internal Admin Notes</span>
                  </h2>
                  <p className="text-[11px] text-slate-400">
                    Strictly private to SiteSecura administrators; never returned to partners or
                    customers.
                  </p>
                  <textarea
                    rows={4}
                    aria-label="Private internal admin notes"
                    value={notesDraft}
                    onChange={(e) => setNotesDraft(e.target.value)}
                    placeholder="Record attribution verification evidence or follow-up context..."
                    className="w-full rounded-xl bg-slate-900 border border-slate-700 p-3 text-xs text-white placeholder:text-slate-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                  />
                  <button
                    type="button"
                    disabled={savingNotes}
                    onClick={handleSaveNotes}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-sky-700 hover:bg-sky-600 disabled:opacity-50 text-white text-xs font-semibold"
                  >
                    {savingNotes ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Save className="w-3.5 h-3.5" aria-hidden="true" />
                    )}
                    <span>Save Internal Notes</span>
                  </button>
                </section>

                {/* Confirmation & Email Delivery */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-6 space-y-3">
                  <h2 className="text-sm font-bold text-white flex items-center gap-2">
                    <Mail className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <span>Email Delivery Log</span>
                  </h2>
                  <div className="text-xs text-slate-300 space-y-1">
                    <p>
                      <span className="text-slate-400">Confirmation Status:</span>{" "}
                      <span className="capitalize">{detail.confirmation_status || "—"}</span>
                    </p>
                    <p>
                      <span className="text-slate-400">Confirmation Expires:</span>{" "}
                      {formatDateTime(detail.confirmation_expires_at || detail.expires_at)}
                    </p>
                    <p>
                      <span className="text-slate-400">Confirmation Resends:</span>{" "}
                      {detail.confirmation_resend_count}
                    </p>
                  </div>
                  {detail.email_deliveries.length === 0 ? (
                    <p className="text-xs text-slate-400">No tracked deliveries recorded.</p>
                  ) : (
                    <ul className="space-y-2.5 text-[11px]">
                      {detail.email_deliveries.map((ed, idx) => {
                        const badge = formatDeliveryStatusLabel(ed.status);
                        const isBusy = Boolean(ed.id && deliveryActionId === ed.id);
                        return (
                          <li
                            key={ed.id || `${ed.template_id || "email"}-${ed.created_at}-${idx}`}
                            className="rounded-xl bg-slate-900 border border-slate-800 p-3 space-y-2"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-mono font-semibold text-slate-200">
                                {ed.template_id || "email"}
                              </span>
                              <span
                                className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-semibold border ${badge.toneClass}`}
                              >
                                {badge.label}
                              </span>
                            </div>

                            <div className="space-y-0.5 text-slate-400">
                              {ed.recipient_email && (
                                <p>
                                  Recipient: <span className="font-mono text-slate-300">{ed.recipient_email}</span>
                                </p>
                              )}
                              <p>
                                Provider: <span className="text-slate-300">{ed.provider || "—"}</span> ·
                                Attempts: <span className="text-slate-300">{ed.attempt_count ?? 0}</span>
                              </p>
                              {ed.provider_message_id && (
                                <p className="break-all">
                                  Message ID:{" "}
                                  <span className="font-mono text-slate-300">{ed.provider_message_id}</span>
                                </p>
                              )}
                              <p>
                                Sent: {formatDateTime(ed.sent_at)} · Delivered:{" "}
                                {formatDateTime(ed.delivered_at)}
                              </p>
                              {(ed.last_error_code || ed.last_error_message) && (
                                <p className="text-rose-300 break-words">
                                  Error: {ed.last_error_code ? `${ed.last_error_code} — ` : ""}
                                  {ed.last_error_message || ""}
                                </p>
                              )}
                            </div>

                            {ed.id && (ed.can_retry || (ed.provider === "resend" && ed.provider_message_id)) && (
                              <div className="flex flex-wrap items-center gap-2 pt-1">
                                {ed.can_retry && (
                                  <button
                                    type="button"
                                    disabled={isBusy}
                                    onClick={() => handleRetryEmailDelivery(ed.id!)}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-700 hover:bg-sky-600 text-white font-semibold disabled:opacity-50"
                                  >
                                    {isBusy ? (
                                      <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" />
                                    ) : (
                                      <Send className="w-3 h-3" aria-hidden="true" />
                                    )}
                                    <span>Retry Delivery</span>
                                  </button>
                                )}
                                {ed.provider === "resend" && ed.provider_message_id && (
                                  <button
                                    type="button"
                                    disabled={isBusy}
                                    onClick={() => handleSyncEmailStatus(ed.id!)}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 font-semibold disabled:opacity-50"
                                  >
                                    <RefreshCw
                                      className={`w-3 h-3 ${isBusy ? "animate-spin" : ""}`}
                                      aria-hidden="true"
                                    />
                                    <span>Sync Resend Status</span>
                                  </button>
                                )}
                              </div>
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </section>
              </div>
            </div>
          </>
        )}

        {/* Approve Attribution Confirmation Dialog */}
        {activeModal === "approve" && detail && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="approve-ref-title"
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
          >
            <div className="w-full max-w-md rounded-2xl bg-slate-900 border border-slate-700 p-6 shadow-xl space-y-4">
              <h2 id="approve-ref-title" className="text-lg font-bold text-white">
                Approve Partner Attribution?
              </h2>
              <p className="text-xs text-slate-300 leading-relaxed">
                This establishes an active attribution record linking{" "}
                <strong className="text-white">
                  {detail.selected_organization?.organization_name}
                </strong>{" "}
                to partner <strong className="text-white">{detail.partner.business_name}</strong> (
                <span className="font-mono">{detail.referral_reference}</span>). It does not
                calculate or pay commissions yet.
              </p>
              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  disabled={updatingStatus}
                  onClick={() => setActiveModal(null)}
                  className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 border border-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={updatingStatus}
                  onClick={() => handleStatusTransition("approved")}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-700 hover:bg-emerald-600 text-xs font-semibold text-white disabled:opacity-60"
                >
                  {updatingStatus && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                  <span>Confirm Approval</span>
                </button>
              </div>
            </div>
          </div>
        )}

        {/* Reject Referral Dialog */}
        {activeModal === "reject" && detail && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="reject-ref-title"
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4"
          >
            <div className="w-full max-w-lg rounded-2xl bg-slate-900 border border-slate-700 p-6 shadow-xl space-y-4">
              <h2 id="reject-ref-title" className="text-lg font-bold text-white">
                Reject Partner Referral
              </h2>
              <p className="text-xs text-slate-300 leading-relaxed">
                Provide a private internal rejection reason (required for audit history). Optionally
                add a sanitized external explanation safe to show the partner.
              </p>

              <div className="space-y-3">
                <div className="space-y-1.5">
                  <label htmlFor="reject-internal-reason" className="block text-xs font-semibold text-slate-200">
                    Private Internal Rejection Reason <span className="text-red-400">*</span>
                  </label>
                  <textarea
                    id="reject-internal-reason"
                    rows={3}
                    required
                    value={rejectionReason}
                    onChange={(e) => setRejectionReason(e.target.value)}
                    placeholder="Internal audit explanation (never shown externally)..."
                    className="w-full rounded-xl bg-slate-950 border border-slate-700 p-3 text-xs text-white placeholder:text-slate-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="reject-visible-reason" className="block text-xs font-semibold text-slate-200">
                    Safe External Explanation (Optional)
                  </label>
                  <input
                    id="reject-visible-reason"
                    type="text"
                    maxLength={500}
                    value={customerVisibleReason}
                    onChange={(e) => setCustomerVisibleReason(e.target.value)}
                    placeholder="e.g., Organization was not eligible under new-customer referral rules."
                    className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-xs text-white placeholder:text-slate-500 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  disabled={updatingStatus}
                  onClick={() => setActiveModal(null)}
                  className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 border border-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={updatingStatus || !rejectionReason.trim()}
                  onClick={() => handleStatusTransition("rejected")}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-red-700 hover:bg-red-600 text-xs font-semibold text-white disabled:opacity-50"
                >
                  {updatingStatus && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
                  <span>Confirm Reject</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
