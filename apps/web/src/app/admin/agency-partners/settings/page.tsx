"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AdminLayout } from "@/components/AdminLayout";
import { AgencyPartnerSectionNav } from "@/components/admin/AgencyPartnerSectionNav";
import { api } from "@/lib/api";
import type { AdminPartnerProgramSettingsResponse } from "@/types";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Mail,
  Settings,
  ShieldCheck,
} from "lucide-react";

export default function AdminAgencyPartnerSettingsPage() {
  const [settingsData, setSettingsData] = useState<AdminPartnerProgramSettingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAdminAgencyPartnerSettings();
      setSettingsData(res);
    } catch (err: any) {
      setError(err?.message || "Failed to load Agency Partner configuration.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSettings();
  }, [loadSettings]);

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-400">
            <Settings className="w-4 h-4" aria-hidden="true" />
            <span>Read-Only Server Configuration</span>
          </div>
          <h1 className="text-2xl font-bold text-white tracking-tight">
            Agency Partner Program Settings
          </h1>
          <p className="text-sm text-slate-400">
            Live environment configuration for partner commissions, invitation/referral windows, payout security, and Resend email dispatch.
          </p>
        </div>

        <AgencyPartnerSectionNav />

        {loading ? (
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-12 flex items-center justify-center gap-3 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" />
            <span className="text-sm">Loading partner configuration...</span>
          </div>
        ) : error ? (
          <div className="rounded-2xl bg-rose-950/30 border border-rose-500/40 p-5 flex items-start gap-3 text-rose-200 text-sm">
            <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
            <p>{error}</p>
          </div>
        ) : settingsData ? (
          <>
            {(settingsData.commission_hold_days === null ||
              settingsData.commission_hold_days === undefined ||
              settingsData.payout_min_threshold_inr_paise === null ||
              settingsData.payout_min_threshold_inr_paise === undefined ||
              settingsData.payout_min_threshold_usd_cents === null ||
              settingsData.payout_min_threshold_usd_cents === undefined ||
              !settingsData.payout_encryption_configured) && (
              <div className="rounded-2xl bg-amber-950/30 border border-amber-500/40 p-4 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-amber-300 uppercase tracking-wider">
                  <AlertTriangle className="w-4 h-4" aria-hidden="true" />
                  <span>Action Required — Fail-Closed Policy Configuration</span>
                </div>
                <p className="text-xs text-amber-100/90">
                  One or more required payout policies or encryption secrets are unset. Payout settlements remain blocked until configured.
                </p>
              </div>
            )}

            {settingsData.policy_notes.length > 0 && (
              <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-2">
                <div className="flex items-center gap-2 text-xs font-bold text-sky-300 uppercase tracking-wider">
                  <ShieldCheck className="w-4 h-4" aria-hidden="true" />
                  <span>Active Commission Hold &amp; Payout Policy Status</span>
                </div>
                <ul className="list-disc pl-5 space-y-1 text-xs text-slate-300">
                  {settingsData.policy_notes.map((note) => (
                    <li key={note}>{note}</li>
                  ))}
                </ul>
              </div>
            )}

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <section className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-sky-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                    Commission &amp; Lifecycle Rules
                  </h2>
                </div>
                <dl className="space-y-3 text-xs">
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">First Eligible Payment Rate</dt>
                    <dd className="font-bold text-white">{settingsData.first_payment_commission_percent}%</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Recurring Eligible Payment Rate</dt>
                    <dd className="font-bold text-white">{settingsData.recurring_payment_commission_percent}%</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Partner Invitation Expiry</dt>
                    <dd className="font-semibold text-white">{settingsData.invitation_expiry_hours} hours</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Invitation Resend Cooldown</dt>
                    <dd className="font-semibold text-white">{settingsData.invitation_resend_cooldown_seconds}s</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Client Referral Confirmation Expiry</dt>
                    <dd className="font-semibold text-white">{settingsData.referral_expiry_hours} hours</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Verified Payout Profile Required</dt>
                    <dd className="font-semibold text-white">
                      {settingsData.payout_require_verified_profile ? "Yes (Mandatory)" : "No"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Commission Hold Window (`PARTNER_COMMISSION_HOLD_DAYS`)</dt>
                    <dd
                      className={`font-mono font-semibold ${
                        settingsData.commission_hold_days !== null && settingsData.commission_hold_days !== undefined
                          ? "text-emerald-300"
                          : "text-amber-300"
                      }`}
                    >
                      {settingsData.commission_hold_days !== null && settingsData.commission_hold_days !== undefined
                        ? `${settingsData.commission_hold_days} days (UTC)`
                        : "Unset — fail-closed"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">INR Minimum Payout (`PARTNER_PAYOUT_MIN_THRESHOLD_INR_PAISE`)</dt>
                    <dd
                      className={`font-mono font-semibold ${
                        settingsData.payout_min_threshold_inr_paise !== null &&
                        settingsData.payout_min_threshold_inr_paise !== undefined
                          ? "text-emerald-300"
                          : "text-amber-300"
                      }`}
                    >
                      {settingsData.payout_min_threshold_inr_paise !== null &&
                      settingsData.payout_min_threshold_inr_paise !== undefined
                        ? `₹${(settingsData.payout_min_threshold_inr_paise / 100).toLocaleString("en-IN", {
                            minimumFractionDigits: 2,
                            maximumFractionDigits: 2,
                          })} (${settingsData.payout_min_threshold_inr_paise} paise)`
                        : "Unset — fail-closed"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">USD Minimum Payout (`PARTNER_PAYOUT_MIN_THRESHOLD_USD_CENTS`)</dt>
                    <dd
                      className={`font-mono font-semibold ${
                        settingsData.payout_min_threshold_usd_cents !== null &&
                        settingsData.payout_min_threshold_usd_cents !== undefined
                          ? "text-emerald-300"
                          : "text-amber-300"
                      }`}
                    >
                      {settingsData.payout_min_threshold_usd_cents !== null &&
                      settingsData.payout_min_threshold_usd_cents !== undefined
                        ? `$${(settingsData.payout_min_threshold_usd_cents / 100).toLocaleString("en-US", {
                            minimumFractionDigits: 2,
                            maximumFractionDigits: 2,
                          })} (${settingsData.payout_min_threshold_usd_cents} cents)`
                        : "Unset — fail-closed"}
                    </dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-400">Payout Encryption Key (`PARTNER_PAYOUT_ENCRYPTION_KEY`)</dt>
                    <dd className="inline-flex items-center gap-1.5 font-semibold">
                      {settingsData.payout_encryption_configured ? (
                        <>
                          <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400" />
                          <span className="text-emerald-300">Configured</span>
                        </>
                      ) : (
                        <span className="text-amber-300">Not configured</span>
                      )}
                    </dd>
                  </div>
                </dl>
              </section>

              <section className="rounded-2xl bg-slate-900 border border-slate-800 p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <Mail className="w-4 h-4 text-sky-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                    Partner Email Transport Policy
                  </h2>
                </div>
                <dl className="space-y-3 text-xs">
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Configured Email Provider</dt>
                    <dd className="font-mono font-bold text-sky-300 uppercase">{settingsData.email_provider}</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Default Sender (`EMAIL_FROM`)</dt>
                    <dd className="font-semibold text-white">{settingsData.email_from}</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Partner Reply-To</dt>
                    <dd className="font-semibold text-white">{settingsData.email_reply_to || "support@sitesecura.com"}</dd>
                  </div>
                  <div className="flex justify-between gap-4 border-b border-slate-800 pb-2">
                    <dt className="text-slate-400">Canonical Email Origin (`EMAIL_APP_URL`)</dt>
                    <dd className="font-mono text-white">{settingsData.email_app_url}</dd>
                  </div>
                  <div className="flex justify-between gap-4">
                    <dt className="text-slate-400">HMAC Hash Secret (`EMAIL_HASH_SECRET`)</dt>
                    <dd className="font-semibold text-slate-200">
                      {settingsData.email_hash_secret_configured ? "Dedicated secret configured" : "Derived from SECRET_KEY"}
                    </dd>
                  </div>
                </dl>
                <p className="text-[11px] text-slate-400 leading-relaxed pt-2 border-t border-slate-800">
                  Policy values are server-enforced environment settings and cannot be modified arbitrarily from the UI.
                </p>
              </section>
            </div>
          </>
        ) : null}
      </div>
    </AdminLayout>
  );
}
