"use client";

import React, { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type {
  AdminPartnerInvitationPreviewResponse,
  AdminPartnerInvitationTestSendResponse,
} from "@/types";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Code2,
  Eye,
  Loader2,
  Mail,
  Send,
  X,
} from "lucide-react";

interface PartnerInvitationPreviewModalProps {
  isOpen: boolean;
  applicationId: string;
  applicationReference: string;
  onClose: () => void;
  onTestSent?: () => void;
}

export function PartnerInvitationPreviewModal({
  isOpen,
  applicationId,
  applicationReference,
  onClose,
  onTestSent,
}: PartnerInvitationPreviewModalProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<AdminPartnerInvitationPreviewResponse | null>(null);
  const [viewMode, setViewMode] = useState<"html" | "text">("html");
  const [recipientEmail, setRecipientEmail] = useState("");
  const [sendingTest, setSendingTest] = useState(false);
  const [testResult, setTestResult] = useState<AdminPartnerInvitationTestSendResponse | null>(null);
  const [testError, setTestError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || !applicationId) return;
    let active = true;
    setLoading(true);
    setError(null);
    setTestResult(null);
    setTestError(null);
    api
      .getAdminPartnerInvitationPreview(applicationId)
      .then((res) => {
        if (active) setPreview(res);
      })
      .catch((err: any) => {
        if (active) setError(err?.message || "Failed to load invitation email preview.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isOpen, applicationId]);

  useEffect(() => {
    if (!isOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !sendingTest) {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen, sendingTest, onClose]);

  if (!isOpen) return null;

  const handleSendTest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (sendingTest) return;
    setSendingTest(true);
    setTestError(null);
    setTestResult(null);
    try {
      const cleanRecipient = recipientEmail.trim() || undefined;
      const res = await api.sendAdminPartnerInvitationTest(applicationId, cleanRecipient);
      setTestResult(res);
      if (onTestSent) onTestSent();
    } catch (err: any) {
      setTestError(err?.message || "Failed to send test preview email.");
    } finally {
      setSendingTest(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-slate-950/85 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="invite-preview-modal-title"
    >
      <div className="bg-slate-900 border border-slate-700 rounded-2xl max-w-4xl w-full max-h-[92vh] flex flex-col shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-800 flex items-center justify-between gap-4 bg-slate-950/60">
          <div className="flex items-center gap-2.5 min-w-0">
            <Mail className="w-5 h-5 text-sky-400 shrink-0" aria-hidden="true" />
            <div className="min-w-0">
              <h2
                id="invite-preview-modal-title"
                className="text-base sm:text-lg font-bold text-white truncate"
              >
                Invitation Email Preview — {applicationReference}
              </h2>
              <p className="text-xs text-slate-400">
                Server-rendered HTML &amp; plain-text template using non-activating preview links
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close invitation preview modal"
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
          >
            <X className="w-5 h-5" aria-hidden="true" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {loading ? (
            <div className="py-16 flex flex-col items-center justify-center gap-3 text-slate-400">
              <Loader2 className="w-6 h-6 animate-spin text-sky-400" />
              <p className="text-sm">Rendering server invitation template...</p>
            </div>
          ) : error ? (
            <div className="rounded-xl bg-rose-950/40 border border-rose-500/40 p-4 flex items-start gap-3 text-rose-200 text-sm">
              <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
              <p>{error}</p>
            </div>
          ) : preview ? (
            <>
              {/* Non-activating Preview Warning */}
              <div className="rounded-xl bg-amber-950/40 border border-amber-500/40 p-3.5 flex items-start gap-2.5 text-xs text-amber-100">
                <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" aria-hidden="true" />
                <span>{preview.warning_banner}</span>
              </div>

              {/* Header Envelope Summary */}
              <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-4 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div>
                  <p className="text-slate-400">Subject</p>
                  <p className="font-semibold text-white mt-0.5">{preview.subject}</p>
                </div>
                <div>
                  <p className="text-slate-400">From &amp; Reply-To</p>
                  <p className="font-semibold text-white mt-0.5">
                    {preview.sender_from}
                    {preview.reply_to ? ` (Reply-To: ${preview.reply_to})` : ""}
                  </p>
                </div>
                <div>
                  <p className="text-slate-400">Live Invitation Recipient</p>
                  <p className="font-semibold text-sky-300 mt-0.5">
                    {preview.applicant_name} &lt;{preview.applicant_email}&gt;
                  </p>
                </div>
                <div>
                  <p className="text-slate-400">Configured Email Provider</p>
                  <p className="font-mono font-semibold text-slate-200 uppercase mt-0.5">
                    {preview.email_provider} · Preview URL: {preview.preview_cta_url}
                  </p>
                </div>
              </div>

              {/* View Mode Switch */}
              <div className="flex items-center justify-between gap-3">
                <div className="inline-flex rounded-xl bg-slate-950 border border-slate-800 p-1">
                  <button
                    type="button"
                    onClick={() => setViewMode("html")}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                      viewMode === "html"
                        ? "bg-sky-700 text-white"
                        : "text-slate-400 hover:text-white"
                    }`}
                  >
                    <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Rendered HTML</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setViewMode("text")}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                      viewMode === "text"
                        ? "bg-sky-700 text-white"
                        : "text-slate-400 hover:text-white"
                    }`}
                  >
                    <Code2 className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Plain Text Fallback</span>
                  </button>
                </div>
                <span className="text-[11px] text-slate-400">
                  Sample Expiry: {preview.expires_at_preview}
                </span>
              </div>

              {viewMode === "html" ? (
                <div className="rounded-xl border border-slate-700 bg-white overflow-hidden">
                  <iframe
                    sandbox=""
                    srcDoc={preview.html_body}
                    title={`Partner invitation preview for ${preview.application_reference}`}
                    className="w-full h-[420px] border-0 bg-white"
                  />
                </div>
              ) : (
                <pre className="rounded-xl border border-slate-700 bg-slate-950 p-4 text-xs text-slate-200 whitespace-pre-wrap font-mono leading-relaxed max-h-[420px] overflow-y-auto">
                  {preview.text_body}
                </pre>
              )}

              {/* Controlled Test Send Form */}
              <form
                onSubmit={handleSendTest}
                className="rounded-xl bg-slate-950/70 border border-slate-800 p-4 space-y-3"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="text-xs font-bold text-white uppercase tracking-wider">
                      Send Non-Activating Test Email
                    </h3>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      Dispatches with [TEST PREVIEW] subject and a non-activating link. Leave blank to send to your signed-in admin email.
                    </p>
                  </div>
                </div>

                <div className="flex flex-col sm:flex-row gap-2.5">
                  <input
                    type="email"
                    value={recipientEmail}
                    onChange={(e) => setRecipientEmail(e.target.value)}
                    placeholder="Optional test recipient (defaults to your admin email)"
                    aria-label="Test preview email recipient"
                    className="flex-1 rounded-xl bg-slate-900 border border-slate-700 px-3.5 py-2 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-sky-400"
                  />
                  <button
                    type="submit"
                    disabled={sendingTest}
                    className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-50 text-xs font-bold text-white transition-colors whitespace-nowrap"
                  >
                    {sendingTest ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
                    ) : (
                      <Send className="w-3.5 h-3.5" aria-hidden="true" />
                    )}
                    <span>{sendingTest ? "Sending Test..." : "Send Test Email"}</span>
                  </button>
                </div>

                {testResult && (
                  <div className="rounded-lg bg-emerald-950/40 border border-emerald-500/40 p-3 flex items-start gap-2 text-xs text-emerald-200">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                    <div>
                      <p className="font-semibold">{testResult.message}</p>
                      <p className="text-[11px] text-emerald-200/80 mt-0.5">
                        Provider: {testResult.provider || "configured"}
                        {testResult.provider_message_id
                          ? ` · Provider ID: ${testResult.provider_message_id}`
                          : ""}
                        {testResult.delivery_id ? ` · Ledger ID: ${testResult.delivery_id}` : ""}
                      </p>
                    </div>
                  </div>
                )}

                {testError && (
                  <div className="rounded-lg bg-rose-950/40 border border-rose-500/40 p-3 flex items-start gap-2 text-xs text-rose-200">
                    <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                    <span>{testError}</span>
                  </div>
                )}
              </form>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
