"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  ChevronRight,
  Clock,
  ExternalLink,
  Eye,
  FileText,
  History,
  Info,
  Loader2,
  Mail,
  RefreshCw,
  Save,
  Send,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { AgencyPartnerSectionNav } from "@/components/admin/AgencyPartnerSectionNav";
import { PartnerInvitationPreviewModal } from "@/components/admin/PartnerInvitationPreviewModal";
import { PartnerStatusBadge } from "@/components/admin/PartnerStatusBadge";
import { ApiHttpError, api } from "@/lib/api";
import type { AdminPartnerApplicationDetail, AdminPartnerInvitationSummary } from "@/types";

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

export default function AdminPartnerApplicationDetailPage() {
  const params = useParams<{ id: string }>();
  const applicationId = params?.id;

  const [detail, setDetail] = useState<AdminPartnerApplicationDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [actionFeedback, setActionFeedback] = useState<{
    tone: "success" | "warning" | "error";
    text: string;
  } | null>(null);

  const [notesDraft, setNotesDraft] = useState("");
  const [savingNotes, setSavingNotes] = useState(false);

  const [updatingStatus, setUpdatingStatus] = useState(false);
  const [updatingInvitation, setUpdatingInvitation] = useState(false);
  const [activeModal, setActiveModal] = useState<"approve" | "reject" | "invite" | "revoke_invite" | null>(null);
  const [rejectionReason, setRejectionReason] = useState("");
  const [previewModalOpen, setPreviewModalOpen] = useState(false);
  const [emailHealth, setEmailHealth] = useState<any>(null);
  const [retryingDeliveryId, setRetryingDeliveryId] = useState<string | null>(null);
  const [syncingDeliveryId, setSyncingDeliveryId] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!applicationId) return;
    try {
      setLoading(true);
      setErrorMessage(null);
      const [data, healthData] = await Promise.all([
        api.getAdminPartnerApplicationDetail(applicationId),
        api.getAdminEmailHealth().catch(() => null),
      ]);
      setDetail(data);
      setNotesDraft(data.admin_notes || "");
      if (healthData) setEmailHealth(healthData);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load application details.");
    } finally {
      setLoading(false);
    }
  }, [applicationId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  useEffect(() => {
    if (!activeModal) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !updatingStatus && !updatingInvitation) {
        setActiveModal(null);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeModal, updatingStatus, updatingInvitation]);

  const handleStatusTransition = async (
    targetStatus: "under_review" | "approved" | "rejected",
    reason?: string
  ) => {
    if (!detail || updatingStatus) return;
    try {
      setUpdatingStatus(true);
      setActionFeedback(null);
      const res = await api.updateAdminPartnerApplicationStatus(detail.id, {
        target_status: targetStatus,
        expected_current_status: detail.status,
        rejection_reason: reason?.trim() || undefined,
      });
      setDetail(res.application);
      setNotesDraft(res.application.admin_notes || "");
      setActiveModal(null);
      setRejectionReason("");

      if (targetStatus === "approved" || targetStatus === "rejected") {
        const emailNote =
          res.notification_email_status === "queued"
            ? "Applicant notification email queued."
            : "Status saved. Applicant notification email dispatch is deferred and will retry.";
        setActionFeedback({
          tone: res.notification_email_status === "deferred" ? "warning" : "success",
          text: `Application marked as ${targetStatus}. ${emailNote}`,
        });
      } else {
        setActionFeedback({
          tone: "success",
          text: "Application marked as Under Review.",
        });
      }
    } catch (err: unknown) {
      setActiveModal(null);
      if (err instanceof ApiHttpError && err.status === 409) {
        setActionFeedback({
          tone: "error",
          text:
            err.message ||
            "Application status changed concurrently. Reloading latest state now.",
        });
        await loadDetail();
      } else {
        setActionFeedback({
          tone: "error",
          text: err instanceof Error ? err.message : "Failed to update application status.",
        });
      }
    } finally {
      setUpdatingStatus(false);
    }
  };

  const handleApproveAndSendInvitation = async () => {
    if (!detail || updatingStatus || updatingInvitation) return;
    try {
      setUpdatingStatus(true);
      setUpdatingInvitation(true);
      setActionFeedback(null);
      await api.updateAdminPartnerApplicationStatus(detail.id, {
        target_status: "approved",
        expected_current_status: detail.status,
      });
      const invRes = await api.inviteAdminPartnerApplication(detail.id);
      setDetail(invRes.application);
      setNotesDraft(invRes.application.admin_notes || "");
      setActiveModal(null);
      setActionFeedback({
        tone: invRes.email_status === "deferred" ? "warning" : "success",
        text: `Application approved and partner invitation issued to ${detail.business_email}.`,
      });
    } catch (err: unknown) {
      setActiveModal(null);
      setActionFeedback({
        tone: "error",
        text: err instanceof Error ? err.message : "Failed to approve and send invitation.",
      });
      await loadDetail();
    } finally {
      setUpdatingStatus(false);
      setUpdatingInvitation(false);
    }
  };

  const handleRetryEmailDelivery = async (deliveryId: string) => {
    if (!detail || retryingDeliveryId) return;
    try {
      setRetryingDeliveryId(deliveryId);
      setActionFeedback(null);
      const updated = await api.retryAdminPartnerEmailDelivery(detail.id, deliveryId);
      setDetail(updated);
      setActionFeedback({
        tone: "success",
        text: "Email delivery retry executed. Inspect updated delivery ledger details below.",
      });
    } catch (err: unknown) {
      setActionFeedback({
        tone: "error",
        text: err instanceof Error ? err.message : "Failed to retry email delivery.",
      });
    } finally {
      setRetryingDeliveryId(null);
    }
  };

  const handleSyncEmailDeliveryStatus = async (deliveryId: string) => {
    if (!detail || syncingDeliveryId) return;
    try {
      setSyncingDeliveryId(deliveryId);
      setActionFeedback(null);
      const updated = await api.syncAdminPartnerEmailDeliveryStatus(detail.id, deliveryId);
      setDetail(updated);
      setActionFeedback({
        tone: "success",
        text: "Synced email delivery event state from Resend.",
      });
    } catch (err: unknown) {
      setActionFeedback({
        tone: "error",
        text: err instanceof Error ? err.message : "Failed to sync delivery status from Resend.",
      });
    } finally {
      setSyncingDeliveryId(null);
    }
  };

  const handleSaveNotes = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detail || savingNotes) return;
    try {
      setSavingNotes(true);
      setActionFeedback(null);
      const updated = await api.updateAdminPartnerApplicationNotes(detail.id, notesDraft);
      setDetail(updated);
      setNotesDraft(updated.admin_notes || "");
      setActionFeedback({
        tone: "success",
        text: "Internal admin notes saved.",
      });
    } catch (err: any) {
      setActionFeedback({
        tone: "error",
        text: err?.message || "Failed to save internal admin notes.",
      });
    } finally {
      setSavingNotes(false);
    }
  };

  const handleSendInvitation = async () => {
    if (!detail || updatingInvitation) return;
    try {
      setUpdatingInvitation(true);
      setActionFeedback(null);
      const res = await api.inviteAdminPartnerApplication(detail.id);
      setDetail(res.application);
      setActiveModal(null);
      const emailNote =
        res.email_status === "queued"
          ? "Invitation email queued for applicant."
          : "Invitation created; email dispatch is deferred.";
      setActionFeedback({
        tone: res.email_status === "deferred" ? "warning" : "success",
        text: `${res.message} ${emailNote}`,
      });
    } catch (err: any) {
      setActiveModal(null);
      setActionFeedback({
        tone: "error",
        text: err?.message || "Failed to send partner invitation.",
      });
      await loadDetail();
    } finally {
      setUpdatingInvitation(false);
    }
  };

  const handleResendInvitation = async (invitation: AdminPartnerInvitationSummary) => {
    if (!detail || updatingInvitation) return;
    try {
      setUpdatingInvitation(true);
      setActionFeedback(null);
      const res = await api.resendAdminPartnerInvitation(invitation.id);
      setDetail(res.application);
      setActionFeedback({
        tone: res.email_status === "deferred" ? "warning" : "success",
        text: res.message,
      });
    } catch (err: any) {
      setActionFeedback({
        tone: "error",
        text: err?.message || "Failed to resend partner invitation.",
      });
    } finally {
      setUpdatingInvitation(false);
    }
  };

  const handleRevokeInvitation = async (invitation: AdminPartnerInvitationSummary) => {
    if (!detail || updatingInvitation) return;
    try {
      setUpdatingInvitation(true);
      setActionFeedback(null);
      const res = await api.revokeAdminPartnerInvitation(invitation.id);
      setDetail(res.application);
      setActiveModal(null);
      setActionFeedback({
        tone: "success",
        text: res.message,
      });
    } catch (err: any) {
      setActiveModal(null);
      setActionFeedback({
        tone: "error",
        text: err?.message || "Failed to revoke partner invitation.",
      });
    } finally {
      setUpdatingInvitation(false);
    }
  };

  const getInvitationStateLabel = (appDetail: AdminPartnerApplicationDetail): string => {
    if (appDetail.partner?.status === "active") return "Partner active";
    const inv = appDetail.latest_invitation;
    if (!inv) return "Not invited";
    if (inv.is_expired || inv.status === "expired") return "Invitation expired";
    if (inv.status === "pending") return "Invitation pending";
    if (inv.status === "accepted") return "Invitation accepted";
    if (inv.status === "revoked") return "Invitation revoked";
    return "Not invited";
  };

  const websiteHref = safeExternalHttpHref(detail?.website_url);
  const socialHref = safeExternalHttpHref(detail?.social_profile_url);

  const canMarkUnderReview = detail?.status === "pending";
  const canApproveOrReject = detail?.status === "pending" || detail?.status === "under_review";

  return (
    <AdminLayout>
      <div className="space-y-6">
        {/* Breadcrumb */}
        <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-2 text-xs text-slate-300">
          <Link href="/admin" className="hover:text-white transition-colors">
            Admin
          </Link>
          <ChevronRight className="w-3.5 h-3.5 text-slate-500" aria-hidden="true" />
          <Link href="/admin/partner-applications" className="hover:text-white transition-colors">
            Partner Applications
          </Link>
          <ChevronRight className="w-3.5 h-3.5 text-slate-500" aria-hidden="true" />
          <span className="font-mono text-sky-300 font-semibold">
            {detail?.application_reference || "Details"}
          </span>
        </nav>

        <div>
          <Link
            href="/admin/partner-applications"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-300 hover:text-sky-200 transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Partner Applications</span>
          </Link>
        </div>

        <AgencyPartnerSectionNav />

        {loading ? (
          <div className="rounded-2xl bg-slate-950/90 border border-slate-800 p-10 flex items-center justify-center gap-3 text-sm text-slate-300">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" aria-hidden="true" />
            <span>Loading application record...</span>
          </div>
        ) : errorMessage || !detail ? (
          <div
            role="alert"
            className="rounded-2xl bg-red-950/70 border border-red-800 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-sm text-red-100"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-5 h-5 text-red-300 shrink-0 mt-0.5" aria-hidden="true" />
              <p>{errorMessage || "Partner application could not be loaded."}</p>
            </div>
            <button
              type="button"
              onClick={loadDetail}
              className="self-start sm:self-auto px-4 py-2 rounded-xl bg-red-800 hover:bg-red-700 text-xs font-semibold text-white"
            >
              Retry
            </button>
          </div>
        ) : (
          <>
            {/* Top Action & Reference Header */}
            <div className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 flex flex-col lg:flex-row lg:items-center justify-between gap-4">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-3">
                  <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
                    {detail.business_name}
                  </h1>
                  <PartnerStatusBadge status={detail.status} />
                </div>
                <p className="text-xs text-slate-300 font-mono">{detail.application_reference}</p>
              </div>

              {/* Context-Sensitive Admin Decision Buttons */}
              <div className="flex flex-wrap items-center gap-2.5">
                {canMarkUnderReview && (
                  <button
                    type="button"
                    disabled={updatingStatus}
                    onClick={() => handleStatusTransition("under_review")}
                    className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-white border border-slate-600 disabled:opacity-60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                  >
                    <Eye className="w-4 h-4 text-sky-300" aria-hidden="true" />
                    <span>Mark Under Review</span>
                  </button>
                )}

                {canApproveOrReject && (
                  <>
                    <button
                      type="button"
                      disabled={updatingStatus}
                      onClick={() => setActiveModal("approve")}
                      className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-emerald-700 hover:bg-emerald-800 text-white disabled:opacity-60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                    >
                      <CheckCircle2 className="w-4 h-4" aria-hidden="true" />
                      <span>Approve</span>
                    </button>

                    <button
                      type="button"
                      disabled={updatingStatus}
                      onClick={() => setActiveModal("reject")}
                      className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-red-800 hover:bg-red-900 text-white border border-red-600/50 disabled:opacity-60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
                    >
                      <XCircle className="w-4 h-4" aria-hidden="true" />
                      <span>Reject</span>
                    </button>
                  </>
                )}

                <button
                  type="button"
                  onClick={() => setPreviewModalOpen(true)}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-sky-200 border border-slate-600 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                >
                  <Mail className="w-4 h-4 text-sky-400" aria-hidden="true" />
                  <span>Preview Invitation Email</span>
                </button>

                <button
                  type="button"
                  onClick={loadDetail}
                  className="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl text-xs font-semibold bg-slate-900 hover:bg-slate-800 text-slate-300 border border-slate-700"
                >
                  <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Refresh</span>
                </button>
              </div>
            </div>

            {/* Partner Account Activation & Invitation Management (Approved Applications) */}
            {detail.status === "approved" && (() => {
              const partnerAcc = detail.partner;
              const latestInv = detail.latest_invitation || null;
              const invLabel = getInvitationStateLabel(detail);
              const isPartnerActive = partnerAcc?.status === "active";
              const isPartnerRestricted =
                partnerAcc?.status === "suspended" || partnerAcc?.status === "deactivated";
              const invIsExpired = Boolean(
                latestInv && (latestInv.is_expired || latestInv.status === "expired")
              );
              const invIsPendingValid = Boolean(
                latestInv && latestInv.status === "pending" && !latestInv.is_expired
              );
              const canSendInitialInvite =
                !isPartnerActive &&
                !isPartnerRestricted &&
                (!latestInv || latestInv.status === "revoked");
              const canResend = Boolean(
                !isPartnerActive &&
                  !isPartnerRestricted &&
                  latestInv &&
                  (invIsPendingValid || invIsExpired) &&
                  latestInv.status !== "accepted" &&
                  latestInv.status !== "revoked"
              );
              const canRevoke = Boolean(
                !isPartnerActive && latestInv && latestInv.status === "pending" && !invIsExpired
              );

              return (
                <section
                  aria-label="Partner Account Activation"
                  className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-5"
                >
                  <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
                    <div className="space-y-1.5 max-w-2xl">
                      <div className="flex flex-wrap items-center gap-2.5">
                        <ShieldCheck className="w-5 h-5 text-emerald-400 shrink-0" aria-hidden="true" />
                        <h2 className="text-base sm:text-lg font-bold text-white">
                          Partner Account Activation
                        </h2>
                        <span
                          className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                            isPartnerActive
                              ? "bg-emerald-950/80 text-emerald-200 border-emerald-700/70"
                              : invIsExpired || latestInv?.status === "revoked"
                              ? "bg-amber-950/80 text-amber-200 border-amber-700/70"
                              : invIsPendingValid
                              ? "bg-sky-950/80 text-sky-200 border-sky-700/70"
                              : "bg-slate-800 text-slate-200 border-slate-600"
                          }`}
                        >
                          {invLabel}
                        </span>
                      </div>
                      <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                        This application has been approved. You can now invite the applicant to create or
                        connect their SiteSecura account and activate their partner workspace.
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2.5 shrink-0">
                      <button
                        type="button"
                        onClick={() => setPreviewModalOpen(true)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-slate-700 text-sky-200 border border-slate-600 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                      >
                        <Mail className="w-4 h-4 text-sky-400" aria-hidden="true" />
                        <span>Preview Invitation Email</span>
                      </button>

                      {canSendInitialInvite && (
                        <button
                          type="button"
                          disabled={updatingInvitation}
                          onClick={() => setActiveModal("invite")}
                          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 text-white disabled:opacity-60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                        >
                          <Send className="w-4 h-4" aria-hidden="true" />
                          <span>Activate Partner &amp; Send Invitation</span>
                        </button>
                      )}

                      {canResend && latestInv && (
                        <button
                          type="button"
                          disabled={updatingInvitation}
                          onClick={() => handleResendInvitation(latestInv)}
                          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 text-white disabled:opacity-60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                        >
                          <RefreshCw className={`w-4 h-4 ${updatingInvitation ? "animate-spin" : ""}`} aria-hidden="true" />
                          <span>Resend Invitation</span>
                        </button>
                      )}

                      {canRevoke && (
                        <button
                          type="button"
                          disabled={updatingInvitation}
                          onClick={() => setActiveModal("revoke_invite")}
                          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold bg-slate-800 hover:bg-red-900 text-slate-100 border border-slate-600 hover:border-red-600 disabled:opacity-60 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
                        >
                          <XCircle className="w-4 h-4" aria-hidden="true" />
                          <span>Revoke Invitation</span>
                        </button>
                      )}
                    </div>
                  </div>

                  {/* 5-Stage Partner Onboarding Lifecycle Tracker */}
                  {(() => {
                    const invDelivery = detail.email_deliveries.find(
                      (d) => d.template_id === "partner_invitation"
                    );
                    const deliveryFailed =
                      invDelivery &&
                      ["failed", "bounced", "complained", "cancelled"].includes(
                        invDelivery.status.toLowerCase()
                      );
                    const deliverySent =
                      invDelivery &&
                      ["sent", "delivered"].includes(invDelivery.status.toLowerCase());
                    const stages = [
                      {
                        label: "1. Approved",
                        done: detail.status === "approved",
                        sub: detail.reviewed_at ? formatDateTime(detail.reviewed_at) : "Completed",
                      },
                      {
                        label: "2. Invitation Generated",
                        done: Boolean(latestInv),
                        sub: latestInv
                          ? `${latestInv.status}${latestInv.resend_count > 0 ? ` · ${latestInv.resend_count} resend(s)` : ""}`
                          : "Not generated yet",
                      },
                      {
                        label: "3. Email Tracked",
                        done: Boolean(deliverySent),
                        warning: Boolean(deliveryFailed),
                        sub: invDelivery
                          ? `${invDelivery.status}${invDelivery.provider ? ` (${invDelivery.provider})` : ""}`
                          : latestInv
                          ? "Queued"
                          : "Waiting",
                      },
                      {
                        label: "4. Accepted",
                        done: Boolean(latestInv?.accepted_at || isPartnerActive),
                        sub: latestInv?.accepted_at
                          ? formatDateTime(latestInv.accepted_at)
                          : "Awaiting applicant",
                      },
                      {
                        label: "5. Activated",
                        done: isPartnerActive,
                        sub: isPartnerActive
                          ? partnerAcc?.partner_reference || "Active"
                          : partnerAcc?.status || "Not active",
                      },
                    ];
                    return (
                      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 pt-1">
                        {stages.map((st) => (
                          <div
                            key={st.label}
                            className={`rounded-xl border px-3 py-2.5 text-xs ${
                              st.warning
                                ? "bg-rose-950/40 border-rose-500/40 text-rose-100"
                                : st.done
                                ? "bg-emerald-950/35 border-emerald-600/40 text-emerald-100"
                                : "bg-slate-900/60 border-slate-800 text-slate-300"
                            }`}
                          >
                            <p className="font-bold">{st.label}</p>
                            <p className="text-[11px] opacity-80 mt-0.5 truncate">{st.sub}</p>
                          </div>
                        ))}
                      </div>
                    );
                  })()}

                  <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 rounded-xl bg-slate-900/70 border border-slate-800 p-4 text-xs sm:text-sm">
                    <div>
                      <dt className="text-xs text-slate-400">Application Reference</dt>
                      <dd className="mt-1 font-mono font-bold text-white">{detail.application_reference}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Applicant Name</dt>
                      <dd className="mt-1 font-semibold text-white">{detail.full_name}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Approved Business Email</dt>
                      <dd className="mt-1 text-slate-200 break-all">{detail.business_email}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Approval Date</dt>
                      <dd className="mt-1 text-slate-200">{formatDateTime(detail.reviewed_at)}</dd>
                    </div>

                    <div>
                      <dt className="text-xs text-slate-400">Partner Account Status</dt>
                      <dd className="mt-1 font-semibold text-white capitalize">
                        {partnerAcc ? partnerAcc.status : "Not invited"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Partner Reference</dt>
                      <dd className="mt-1 font-mono font-bold text-sky-300">
                        {partnerAcc ? partnerAcc.partner_reference : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Invitation Created</dt>
                      <dd className="mt-1 text-slate-200">
                        {latestInv ? formatDateTime(latestInv.last_sent_at || latestInv.created_at) : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">
                        {latestInv?.accepted_at ? "Invitation Accepted" : "Invitation Expiry"}
                      </dt>
                      <dd className="mt-1 text-slate-200">
                        {latestInv
                          ? formatDateTime(latestInv.accepted_at || latestInv.expires_at)
                          : "—"}
                      </dd>
                    </div>
                  </dl>
                </section>
              );
            })()}

            {/* Action Feedback Banner */}
            {actionFeedback && (
              <div
                role="status"
                aria-live="polite"
                className={`rounded-2xl p-4 border flex items-start gap-3 text-sm ${
                  actionFeedback.tone === "success"
                    ? "bg-emerald-950/70 border-emerald-700 text-emerald-100"
                    : actionFeedback.tone === "warning"
                    ? "bg-amber-950/70 border-amber-700 text-amber-100"
                    : "bg-red-950/70 border-red-700 text-red-100"
                }`}
              >
                <AlertCircle className="w-5 h-5 shrink-0 mt-0.5" aria-hidden="true" />
                <p>{actionFeedback.text}</p>
              </div>
            )}

            {/* Main Structured Detail Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              {/* Left 8 columns: Overview, Applicant, Business, Client Base, Partnership Interest */}
              <div className="lg:col-span-8 space-y-6">
                {/* A. Application Overview */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-4">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300">
                    A. Application Overview
                  </h2>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-sm">
                    <div>
                      <dt className="text-xs text-slate-400">Reference</dt>
                      <dd className="mt-1 font-mono font-bold text-white">
                        {detail.application_reference}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Submitted</dt>
                      <dd className="mt-1 text-slate-200">{formatDateTime(detail.created_at)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Last Updated</dt>
                      <dd className="mt-1 text-slate-200">{formatDateTime(detail.updated_at)}</dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Reviewed At</dt>
                      <dd className="mt-1 text-slate-200">{formatDateTime(detail.reviewed_at)}</dd>
                    </div>
                    <div className="sm:col-span-2">
                      <dt className="text-xs text-slate-400">Last Reviewer</dt>
                      <dd className="mt-1 text-slate-200">
                        {detail.reviewer
                          ? `${detail.reviewer.name || detail.reviewer.email} (${detail.reviewer.email})`
                          : "Not reviewed yet"}
                      </dd>
                    </div>
                  </dl>
                </section>

                {/* B. Applicant Information & C. Business Information */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-4">
                    <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300">
                      B. Applicant Information
                    </h2>
                    <dl className="space-y-3 text-sm">
                      <div>
                        <dt className="text-xs text-slate-400">Full Name</dt>
                        <dd className="mt-0.5 font-semibold text-white">{detail.full_name}</dd>
                      </div>
                      <div>
                        <dt className="text-xs text-slate-400">Business Email</dt>
                        <dd className="mt-0.5 text-slate-200 break-all">{detail.business_email}</dd>
                      </div>
                      <div>
                        <dt className="text-xs text-slate-400">Phone Number</dt>
                        <dd className="mt-0.5 text-slate-200">
                          {detail.phone_country_code} {detail.phone_number}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs text-slate-400">Country</dt>
                        <dd className="mt-0.5 text-slate-200">{detail.country}</dd>
                      </div>
                    </dl>
                  </section>

                  <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-4">
                    <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300">
                      C. Business Information
                    </h2>
                    <dl className="space-y-3 text-sm">
                      <div>
                        <dt className="text-xs text-slate-400">Business Type</dt>
                        <dd className="mt-0.5 font-semibold text-white">{detail.business_type}</dd>
                      </div>
                      <div>
                        <dt className="text-xs text-slate-400">Location</dt>
                        <dd className="mt-0.5 text-slate-200">
                          {detail.city}, {detail.region}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs text-slate-400">Website URL</dt>
                        <dd className="mt-0.5">
                          {websiteHref ? (
                            <a
                              href={websiteHref}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-sky-300 hover:text-sky-200 underline underline-offset-2 break-all"
                            >
                              <span>{websiteHref}</span>
                              <ExternalLink className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                            </a>
                          ) : (
                            <span className="text-slate-400">Not supplied</span>
                          )}
                        </dd>
                      </div>
                      <div>
                        <dt className="text-xs text-slate-400">Social / Portfolio URL</dt>
                        <dd className="mt-0.5">
                          {socialHref ? (
                            <a
                              href={socialHref}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="inline-flex items-center gap-1 text-sky-300 hover:text-sky-200 underline underline-offset-2 break-all"
                            >
                              <span>{socialHref}</span>
                              <ExternalLink className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                            </a>
                          ) : (
                            <span className="text-slate-400">Not supplied</span>
                          )}
                        </dd>
                      </div>
                    </dl>
                  </section>
                </div>

                {/* D. Client Base */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-4">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300">
                    D. Client Base
                  </h2>
                  <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                    <div>
                      <dt className="text-xs text-slate-400">Active Client Websites</dt>
                      <dd className="mt-1 font-semibold text-white">
                        {detail.client_website_count}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-slate-400">Current Security Approach</dt>
                      <dd className="mt-1 text-slate-200">
                        {detail.current_security_approach || "Not specified"}
                      </dd>
                    </div>
                    <div className="sm:col-span-2">
                      <dt className="text-xs text-slate-400">Primary Client Categories</dt>
                      <dd className="mt-2 flex flex-wrap gap-2">
                        {detail.client_categories.length > 0 ? (
                          detail.client_categories.map((cat) => (
                            <span
                              key={cat}
                              className="px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-900 border border-slate-700 text-slate-200"
                            >
                              {cat}
                            </span>
                          ))
                        ) : (
                          <span className="text-slate-400">None selected</span>
                        )}
                      </dd>
                    </div>
                  </dl>
                </section>

                {/* E. Partnership Interest */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-4">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300">
                    E. Partnership Interest
                  </h2>
                  <div>
                    <h3 className="text-xs text-slate-400 mb-2">Selected Partnership Goals</h3>
                    <ul className="space-y-1.5 text-sm text-slate-200">
                      {detail.partnership_interests.map((interest) => (
                        <li key={interest} className="flex items-start gap-2">
                          <CheckCircle2
                            className="w-4 h-4 text-sky-400 shrink-0 mt-0.5"
                            aria-hidden="true"
                          />
                          <span>{interest}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {detail.business_description?.trim() && (
                    <div className="pt-3 border-t border-slate-800">
                      <h3 className="text-xs text-slate-400 mb-2">
                        Submitted Business Overview &amp; Rollout Plan
                      </h3>
                      <div className="rounded-xl bg-slate-900/80 border border-slate-800 p-4 text-sm text-slate-200 whitespace-pre-wrap leading-relaxed">
                        {detail.business_description}
                      </div>
                    </div>
                  )}
                </section>
              </div>

              {/* Right 4 columns: F. Private Internal Notes, Email Status, Audit History */}
              <div className="lg:col-span-4 space-y-6">
                {/* F. Internal Admin Notes */}
                <section className="rounded-2xl bg-slate-950/90 border border-amber-800/50 p-5 sm:p-6 space-y-4">
                  <div className="flex items-center justify-between gap-2">
                    <h2 className="text-sm font-bold uppercase tracking-wider text-amber-300 flex items-center gap-2">
                      <FileText className="w-4 h-4" aria-hidden="true" />
                      <span>Internal Admin Notes</span>
                    </h2>
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-amber-950 text-amber-200 border border-amber-700/70">
                      Private
                    </span>
                  </div>

                  <form onSubmit={handleSaveNotes} className="space-y-3">
                    <div>
                      <label htmlFor="admin-partner-notes" className="sr-only">
                        Internal Admin Notes
                      </label>
                      <textarea
                        id="admin-partner-notes"
                        rows={5}
                        maxLength={4000}
                        value={notesDraft}
                        onChange={(e) => setNotesDraft(e.target.value)}
                        placeholder="Record internal evaluation notes, verification observations, or private context..."
                        className="w-full rounded-xl bg-slate-900 border border-slate-700 px-3 py-2.5 text-sm text-white placeholder:text-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-400"
                      />
                      <p className="mt-1 text-[11px] text-slate-400 flex justify-between">
                        <span>Never visible to applicant or public endpoints.</span>
                        <span>{notesDraft.length} / 4,000</span>
                      </p>
                    </div>

                    {detail.notes_updated_at && (
                      <p className="text-xs text-slate-300">
                        Last saved {formatDateTime(detail.notes_updated_at)}
                        {detail.notes_updated_by
                          ? ` by ${detail.notes_updated_by.name || detail.notes_updated_by.email}`
                          : ""}
                      </p>
                    )}

                    <button
                      type="submit"
                      disabled={savingNotes}
                      className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                    >
                      {savingNotes ? (
                        <>
                          <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                          <span>Saving Notes...</span>
                        </>
                      ) : (
                        <>
                          <Save className="w-4 h-4" aria-hidden="true" />
                          <span>Save Notes</span>
                        </>
                      )}
                    </button>
                  </form>
                </section>

                {/* Email Delivery Ledger Status */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-3">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300 flex items-center gap-2">
                    <Mail className="w-4 h-4" aria-hidden="true" />
                    <span>Applicant Emails</span>
                  </h2>
                  {detail.email_deliveries.length === 0 ? (
                    <p className="text-xs text-slate-400">No applicant email ledger records found.</p>
                  ) : (
                    <ul className="space-y-2.5 text-xs">
                      {detail.email_deliveries.map((em, idx) => {
                        const rawStatus = (em.status || "").toLowerCase();
                        const isFailure = ["failed", "bounced", "complained", "cancelled"].includes(rawStatus);
                        const statusLabelMap: Record<string, string> = {
                          pending: "Queued",
                          processing: "Sending",
                          sent: "Accepted by provider",
                          delivered: "Delivered",
                          failed: "Failed",
                          bounced: "Bounced",
                          complained: "Complained",
                          cancelled: "Cancelled",
                        };
                        const friendlyStatus = statusLabelMap[rawStatus] || em.status;
                        const templateLabel =
                          em.template_id === "partner_invitation_test"
                            ? "partner_invitation_test (Admin Preview)"
                            : em.template_id || "notification";
                        return (
                          <li
                            key={em.id || `${em.template_id}-${idx}`}
                            className={`rounded-xl border p-3.5 space-y-2 ${
                              isFailure
                                ? "bg-rose-950/30 border-rose-500/40"
                                : "bg-slate-900 border-slate-800"
                            }`}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div className="min-w-0">
                                <p className="font-semibold text-white truncate">{templateLabel}</p>
                                {em.recipient_email && (
                                  <p className="text-[11px] text-sky-300 truncate mt-0.5">
                                    To: {em.recipient_email}
                                  </p>
                                )}
                              </div>
                              <span
                                className={`px-2 py-0.5 rounded border font-semibold text-[10px] whitespace-nowrap ${
                                  isFailure
                                    ? "bg-rose-950 border-rose-500/50 text-rose-200"
                                    : rawStatus === "delivered"
                                    ? "bg-emerald-950 border-emerald-600/50 text-emerald-200"
                                    : rawStatus === "sent"
                                    ? "bg-sky-950 border-sky-600/50 text-sky-200"
                                    : "bg-slate-800 border-slate-700 text-slate-200"
                                }`}
                              >
                                {friendlyStatus}
                              </span>
                            </div>

                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-1 text-[11px] text-slate-400">
                              <p>Provider: <span className="text-slate-200 uppercase">{em.provider || "resend"}</span></p>
                              <p>Attempts: <span className="text-slate-200">{em.attempt_count ?? 0}</span></p>
                              <p>Created: <span className="text-slate-200">{formatDateTime(em.created_at)}</span></p>
                              <p>Last Attempt: <span className="text-slate-200">{formatDateTime(em.updated_at || em.sent_at || em.created_at)}</span></p>
                              {em.delivered_at && (
                                <p className="sm:col-span-2 text-emerald-300">
                                  Delivered: {formatDateTime(em.delivered_at)}
                                </p>
                              )}
                            </div>

                            {em.provider_message_id && (
                              <p className="font-mono text-[11px] text-slate-300 break-all">
                                Provider ID: {em.provider_message_id}
                              </p>
                            )}
                            {(em.last_error_code || em.last_error_message) && (
                              <p className="text-[11px] text-rose-300">
                                {em.last_error_code ? `[${em.last_error_code}] ` : ""}
                                {em.last_error_message || "Delivery error recorded"}
                              </p>
                            )}

                            {(em.can_retry || (em.provider === "resend" && em.provider_message_id && rawStatus === "sent")) && em.id && (
                              <div className="flex flex-wrap gap-2 pt-1">
                                {em.can_retry && (
                                  <button
                                    type="button"
                                    disabled={Boolean(retryingDeliveryId)}
                                    onClick={() => handleRetryEmailDelivery(em.id!)}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-sky-700 hover:bg-sky-800 disabled:opacity-50 text-[11px] font-semibold text-white"
                                  >
                                    <RefreshCw className={`w-3 h-3 ${retryingDeliveryId === em.id ? "animate-spin" : ""}`} />
                                    <span>{retryingDeliveryId === em.id ? "Retrying..." : "Retry Delivery"}</span>
                                  </button>
                                )}
                                {em.provider === "resend" && em.provider_message_id && rawStatus === "sent" && (
                                  <button
                                    type="button"
                                    disabled={Boolean(syncingDeliveryId)}
                                    onClick={() => handleSyncEmailDeliveryStatus(em.id!)}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-600 disabled:opacity-50 text-[11px] font-semibold text-slate-200"
                                  >
                                    <RefreshCw className={`w-3 h-3 ${syncingDeliveryId === em.id ? "animate-spin" : ""}`} />
                                    <span>{syncingDeliveryId === em.id ? "Syncing..." : "Sync Resend Status"}</span>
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

                {/* Audit History */}
                <section className="rounded-2xl bg-slate-950/90 border border-slate-800 p-5 sm:p-6 space-y-3">
                  <h2 className="text-sm font-bold uppercase tracking-wider text-sky-300 flex items-center gap-2">
                    <History className="w-4 h-4" aria-hidden="true" />
                    <span>Audit History</span>
                  </h2>
                  {detail.audit_history.length === 0 ? (
                    <p className="text-xs text-slate-400">No audit entries recorded yet.</p>
                  ) : (
                    <ol className="space-y-2.5 text-xs">
                      {detail.audit_history.map((evt) => (
                        <li
                          key={evt.id}
                          className="rounded-xl bg-slate-900 border border-slate-800 p-3 space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-white">{evt.action}</span>
                            <span className="text-slate-400 flex items-center gap-1">
                              <Clock className="w-3 h-3" aria-hidden="true" />
                              {formatDateTime(evt.created_at)}
                            </span>
                          </div>
                          {evt.actor_email && (
                            <p className="text-slate-300">
                              By: {evt.actor_name ? `${evt.actor_name} (${evt.actor_email})` : evt.actor_email}
                            </p>
                          )}
                          {evt.metadata?.previous_status && evt.metadata?.new_status && (
                            <p className="text-sky-300">
                              {String(evt.metadata.previous_status)} → {String(evt.metadata.new_status)}
                            </p>
                          )}
                        </li>
                      ))}
                    </ol>
                  )}
                </section>
              </div>
            </div>
          </>
        )}
      </div>

      {/* Confirmation Modal: Approve */}
      {activeModal === "approve" && detail && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80"
          role="dialog"
          aria-modal="true"
          aria-labelledby="approve-modal-title"
          aria-describedby="approve-modal-desc"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-xl w-full p-6 space-y-4 shadow-2xl">
            <h2 id="approve-modal-title" className="text-lg font-bold text-white">
              Approve Agency Partner Application?
            </h2>
            <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5 text-xs space-y-1.5">
              <div className="flex justify-between gap-3">
                <span className="text-slate-400">Reference</span>
                <span className="font-mono font-bold text-sky-300">{detail.application_reference}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-400">Applicant</span>
                <span className="font-semibold text-white">{detail.full_name}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-400">Target Invitation Recipient</span>
                <span className="font-semibold text-sky-300">{detail.business_email}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-400">Business Name &amp; Type</span>
                <span className="font-semibold text-white">
                  {detail.business_name} · {detail.business_type}
                </span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-400">Client Websites</span>
                <span className="font-semibold text-white">{detail.client_website_count}</span>
              </div>
              <div className="flex justify-between gap-3">
                <span className="text-slate-400">Current Status / Email Provider</span>
                <span className="font-semibold text-white capitalize">
                  {detail.status} ·{" "}
                  {emailHealth?.provider?.provider || "resend"} (
                  {emailHealth?.provider?.api_key_configured ? "key ready" : "check config"})
                </span>
              </div>
            </div>
            <p id="approve-modal-desc" className="text-sm text-slate-300 leading-relaxed">
              Choosing <strong className="text-white">Approve &amp; Send Invitation</strong> marks this
              application as <strong className="text-white">approved</strong>, provisions the invited
              Agency Partner record, and generates and sends an actual invitation email to{" "}
              <strong className="text-sky-300">{detail.business_email}</strong>.
            </p>
            <div className="flex flex-col-reverse sm:flex-row sm:items-center sm:justify-between gap-2.5 pt-2">
              <button
                type="button"
                disabled={updatingStatus || updatingInvitation}
                onClick={() => {
                  setActiveModal(null);
                  setPreviewModalOpen(true);
                }}
                className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-sky-200 border border-slate-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                <Mail className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
                <span>Preview Invitation</span>
              </button>
              <div className="flex flex-col-reverse sm:flex-row gap-2">
                <button
                  type="button"
                  disabled={updatingStatus || updatingInvitation}
                  onClick={() => setActiveModal(null)}
                  className="px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={updatingStatus || updatingInvitation}
                  onClick={() => handleStatusTransition("approved")}
                  className="px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-emerald-200 border border-emerald-600/50 disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                >
                  Approve Only
                </button>
                <button
                  type="button"
                  disabled={updatingStatus || updatingInvitation}
                  onClick={handleApproveAndSendInvitation}
                  className="px-5 py-2.5 rounded-xl text-xs font-bold bg-emerald-700 hover:bg-emerald-800 text-white disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
                >
                  {updatingStatus || updatingInvitation ? "Processing..." : "Approve & Send Invitation"}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Modal: Reject */}
      {activeModal === "reject" && detail && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80"
          role="dialog"
          aria-modal="true"
          aria-labelledby="reject-modal-title"
          aria-describedby="reject-modal-desc"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h2 id="reject-modal-title" className="text-lg font-bold text-white">
              Reject Partner Application?
            </h2>
            <p id="reject-modal-desc" className="text-sm text-slate-300 leading-relaxed">
              This will mark the application as rejected and notify the applicant. Any internal
              rejection reason entered below stays private and is never emailed.
            </p>
            <div>
              <label
                htmlFor="reject-reason-input"
                className="block text-xs font-semibold text-slate-200 mb-1.5"
              >
                Optional Private Rejection Reason (Internal Only)
              </label>
              <textarea
                id="reject-reason-input"
                rows={3}
                maxLength={1000}
                value={rejectionReason}
                onChange={(e) => setRejectionReason(e.target.value)}
                placeholder="Internal context for the audit/notes log (never sent to applicant)..."
                className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3 py-2 text-sm text-white placeholder:text-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
              />
            </div>
            <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5 pt-2">
              <button
                type="button"
                disabled={updatingStatus}
                onClick={() => {
                  setActiveModal(null);
                  setRejectionReason("");
                }}
                className="px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={updatingStatus}
                onClick={() => handleStatusTransition("rejected", rejectionReason)}
                className="px-5 py-2.5 rounded-xl text-xs font-bold bg-red-800 hover:bg-red-900 text-white border border-red-600/50 disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
              >
                {updatingStatus ? "Rejecting..." : "Reject Application"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Modal: Send Partner Invitation */}
      {activeModal === "invite" && detail && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80"
          role="dialog"
          aria-modal="true"
          aria-labelledby="invite-modal-title"
          aria-describedby="invite-modal-desc"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h2 id="invite-modal-title" className="text-lg font-bold text-white">
              Send Partner Invitation?
            </h2>
            <p id="invite-modal-desc" className="text-sm text-slate-300 leading-relaxed">
              This will create a pending partner invitation for the approved applicant. Partner dashboard
              access will be granted only after the applicant accepts the invitation using the approved
              business email ({detail.business_email}).
            </p>
            <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5 pt-2">
              <button
                type="button"
                disabled={updatingInvitation}
                onClick={() => setActiveModal(null)}
                className="px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={updatingInvitation}
                onClick={handleSendInvitation}
                className="px-5 py-2.5 rounded-xl text-xs font-bold bg-sky-700 hover:bg-sky-800 text-white disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                {updatingInvitation ? "Sending..." : "Send Invitation"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Modal: Revoke Partner Invitation */}
      {activeModal === "revoke_invite" && detail?.latest_invitation && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/80"
          role="dialog"
          aria-modal="true"
          aria-labelledby="revoke-modal-title"
          aria-describedby="revoke-modal-desc"
        >
          <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-md w-full p-6 space-y-4 shadow-2xl">
            <h2 id="revoke-modal-title" className="text-lg font-bold text-white">
              Revoke Partner Invitation?
            </h2>
            <p id="revoke-modal-desc" className="text-sm text-slate-300 leading-relaxed">
              The existing invitation link will be invalidated immediately and cannot be used to activate
              a partner account. You can issue a new invitation later if needed.
            </p>
            <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2.5 pt-2">
              <button
                type="button"
                disabled={updatingInvitation}
                onClick={() => setActiveModal(null)}
                className="px-4 py-2.5 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-600 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={updatingInvitation}
                onClick={() => handleRevokeInvitation(detail.latest_invitation!)}
                className="px-5 py-2.5 rounded-xl text-xs font-bold bg-red-800 hover:bg-red-900 text-white border border-red-600/50 disabled:opacity-60 focus:outline-none focus-visible:ring-2 focus-visible:ring-red-400"
              >
                {updatingInvitation ? "Revoking..." : "Revoke Invitation"}
              </button>
            </div>
          </div>
        </div>
      )}

      {detail && (
        <PartnerInvitationPreviewModal
          isOpen={previewModalOpen}
          applicationId={detail.id}
          applicationReference={detail.application_reference}
          onClose={() => setPreviewModalOpen(false)}
          onTestSent={() => {
            loadDetail();
          }}
        />
      )}
    </AdminLayout>
  );
}
