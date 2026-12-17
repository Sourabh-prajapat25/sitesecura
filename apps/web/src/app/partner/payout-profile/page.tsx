"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Landmark,
  Loader2,
  Lock,
  Plus,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { PartnerPayoutProfileStatusBadge } from "@/components/partner/PartnerPayoutStatusBadge";
import { api } from "@/lib/api";
import type {
  PartnerPayoutMethod,
  PartnerPayoutProfileItem,
  PartnerPayoutProfileListResponse,
} from "@/types";

const COUNTRY_NAMES: Record<string, string> = {
  IN: "India (IN)",
  US: "United States (US)",
  GB: "United Kingdom (GB)",
  CA: "Canada (CA)",
  AU: "Australia (AU)",
  DE: "Germany (DE)",
  FR: "France (FR)",
  NL: "Netherlands (NL)",
  IE: "Ireland (IE)",
  SG: "Singapore (SG)",
  AE: "United Arab Emirates (AE)",
};

export default function PartnerPayoutProfilePage() {
  const [data, setData] = useState<PartnerPayoutProfileListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; msg: string } | null>(null);

  const [editingProfile, setEditingProfile] = useState<PartnerPayoutProfileItem | null>(null);
  const [showForm, setShowForm] = useState(false);

  // Form fields
  const [payoutMethod, setPayoutMethod] = useState<PartnerPayoutMethod>("bank_transfer");
  const [accountHolderName, setAccountHolderName] = useState("");
  const [countryCode, setCountryCode] = useState("US");
  const [currency, setCurrency] = useState<"inr" | "usd">("usd");
  const [bankName, setBankName] = useState("");
  const [accountType, setAccountType] = useState<"checking" | "savings" | "business">("checking");
  const [accountNumber, setAccountNumber] = useState("");
  const [confirmAccountNumber, setConfirmAccountNumber] = useState("");
  const [ifscCode, setIfscCode] = useState("");
  const [routingNumber, setRoutingNumber] = useState("");
  const [swiftBic, setSwiftBic] = useState("");
  const [iban, setIban] = useState("");
  const [upiId, setUpiId] = useState("");
  const [isDefault, setIsDefault] = useState(true);
  const [confirmReplaceChecked, setConfirmReplaceChecked] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadProfiles = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getPartnerPayoutProfiles();
      setData(res);
      if (res.items.length === 0) {
        setShowForm(true);
      }
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load payout profiles.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfiles();
  }, [loadProfiles]);

  const resetForm = (nextCurrency: "inr" | "usd" = "usd", nextCountry = "US") => {
    setEditingProfile(null);
    setPayoutMethod("bank_transfer");
    setAccountHolderName("");
    setCountryCode(nextCountry);
    setCurrency(nextCurrency);
    setBankName("");
    setAccountType("checking");
    setAccountNumber("");
    setConfirmAccountNumber("");
    setIfscCode("");
    setRoutingNumber("");
    setSwiftBic("");
    setIban("");
    setUpiId("");
    setIsDefault(true);
    setConfirmReplaceChecked(false);
  };

  const startEdit = (profile: PartnerPayoutProfileItem) => {
    setEditingProfile(profile);
    setPayoutMethod(profile.payout_method);
    setAccountHolderName(profile.account_holder_name);
    setCountryCode(profile.country_code);
    setCurrency((profile.currency as "inr" | "usd") || "usd");
    setBankName(profile.bank_name || "");
    setAccountType((profile.account_type as "checking" | "savings" | "business") || "checking");
    setAccountNumber("");
    setConfirmAccountNumber("");
    setIfscCode(profile.ifsc_code || "");
    setRoutingNumber("");
    setSwiftBic(profile.swift_bic || "");
    setIban("");
    setUpiId("");
    setIsDefault(profile.is_default);
    setConfirmReplaceChecked(false);
    setFeedback(null);
    setShowForm(true);
  };

  const handleMethodChange = (nextMethod: PartnerPayoutMethod) => {
    setPayoutMethod(nextMethod);
    if (nextMethod === "upi") {
      setCountryCode("IN");
      setCurrency("inr");
    }
  };

  const handleCountryChange = (nextCountry: string) => {
    setCountryCode(nextCountry);
    if (nextCountry === "IN") {
      setCurrency("inr");
    } else if (payoutMethod === "upi") {
      setPayoutMethod("bank_transfer");
      setCurrency("usd");
    } else {
      setCurrency("usd");
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback(null);

    if (accountHolderName.trim().length < 2) {
      setFeedback({ type: "err", msg: "Account holder name must be at least 2 characters." });
      return;
    }

    if (payoutMethod === "upi") {
      if (countryCode !== "IN" || currency !== "inr") {
        setFeedback({ type: "err", msg: "UPI payouts are only supported for India (IN) in INR." });
        return;
      }
      if (!/^[a-zA-Z0-9._-]{2,64}@[a-zA-Z0-9]{2,32}$/.test(upiId.trim())) {
        setFeedback({ type: "err", msg: "Enter a valid UPI ID such as name@bankhandle." });
        return;
      }
    } else {
      if (bankName.trim().length < 2) {
        setFeedback({ type: "err", msg: "Bank name is required for bank transfers." });
        return;
      }
      if (accountNumber.trim() !== confirmAccountNumber.trim()) {
        setFeedback({ type: "err", msg: "Account number confirmation does not match." });
        return;
      }
      if (!accountNumber.trim() && !iban.trim()) {
        setFeedback({ type: "err", msg: "Provide your bank account number or IBAN." });
        return;
      }
    }

    if (editingProfile && !confirmReplaceChecked) {
      setFeedback({
        type: "err",
        msg: "Confirm that replacing saved payout details requires administrative re-verification.",
      });
      return;
    }

    try {
      setSubmitting(true);
      const payload = {
        payout_method: payoutMethod,
        account_holder_name: accountHolderName.trim(),
        country_code: countryCode,
        currency,
        bank_name: payoutMethod === "bank_transfer" ? bankName.trim() : null,
        account_type: payoutMethod === "bank_transfer" ? accountType : null,
        account_number: payoutMethod === "bank_transfer" && accountNumber.trim() ? accountNumber.trim() : null,
        confirm_account_number:
          payoutMethod === "bank_transfer" && confirmAccountNumber.trim() ? confirmAccountNumber.trim() : null,
        ifsc_code: payoutMethod === "bank_transfer" && countryCode === "IN" && ifscCode.trim() ? ifscCode.trim().toUpperCase() : null,
        routing_number: payoutMethod === "bank_transfer" && countryCode === "US" && routingNumber.trim() ? routingNumber.trim() : null,
        swift_bic: payoutMethod === "bank_transfer" && swiftBic.trim() ? swiftBic.trim().toUpperCase() : null,
        iban: payoutMethod === "bank_transfer" && iban.trim() ? iban.trim().toUpperCase() : null,
        upi_id: payoutMethod === "upi" ? upiId.trim().toLowerCase() : null,
        is_default: isDefault,
      };

      if (editingProfile) {
        const patchPayload: Record<string, any> = {
          payout_method: payoutMethod,
          account_holder_name: accountHolderName.trim(),
          country_code: countryCode,
          currency,
          is_default: isDefault,
        };
        if (payoutMethod === "bank_transfer") {
          patchPayload.bank_name = bankName.trim();
          patchPayload.account_type = accountType;
          if (accountNumber.trim()) {
            patchPayload.account_number = accountNumber.trim();
            patchPayload.confirm_account_number = confirmAccountNumber.trim();
          }
          if (countryCode === "IN" && ifscCode.trim()) patchPayload.ifsc_code = ifscCode.trim().toUpperCase();
          if (countryCode === "US" && routingNumber.trim()) patchPayload.routing_number = routingNumber.trim();
          if (swiftBic.trim()) patchPayload.swift_bic = swiftBic.trim().toUpperCase();
          if (iban.trim()) patchPayload.iban = iban.trim().toUpperCase();
        } else if (upiId.trim()) {
          patchPayload.upi_id = upiId.trim().toLowerCase();
        }
        const updated = await api.updatePartnerPayoutProfile(editingProfile.id, patchPayload);
        setFeedback({
          type: "ok",
          msg: `Payout profile ${updated.profile_reference} updated cleanly and queued for verification.`,
        });
      } else {
        const created = await api.createPartnerPayoutProfile(payload);
        setFeedback({
          type: "ok",
          msg: `Payout profile ${created.profile_reference} saved cleanly (${created.masked_destination}).`,
        });
      }
      resetForm();
      setShowForm(false);
      await loadProfiles();
    } catch (err: any) {
      setFeedback({ type: "err", msg: err?.message || "Unable to save payout details." });
    } finally {
      setSubmitting(false);
    }
  };

  const handleSetDefault = async (profile: PartnerPayoutProfileItem) => {
    try {
      setFeedback(null);
      await api.updatePartnerPayoutProfile(profile.id, { is_default: true });
      setFeedback({ type: "ok", msg: `${profile.profile_reference} is now your default ${profile.currency.toUpperCase()} payout method.` });
      await loadProfiles();
    } catch (err: any) {
      setFeedback({ type: "err", msg: err?.message || "Failed to update default payout method." });
    }
  };

  const handleDeleteProfile = async (profile: PartnerPayoutProfileItem) => {
    try {
      setDeletingId(profile.id);
      setFeedback(null);
      await api.deletePartnerPayoutProfile(profile.id);
      setFeedback({ type: "ok", msg: `Removed payout profile ${profile.profile_reference}.` });
      await loadProfiles();
    } catch (err: any) {
      setFeedback({ type: "err", msg: err?.message || "Failed to remove payout profile." });
    } finally {
      setDeletingId(null);
    }
  };

  const countries = data?.supported_countries || Object.keys(COUNTRY_NAMES);

  return (
    <PartnerLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <Link
              href="/partner/payouts"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-900"
            >
              <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Back to Partner Payouts</span>
            </Link>
            <h1 className="text-2xl font-bold text-[#142238] tracking-tight">
              Partner Payout Profile
            </h1>
            <p className="text-sm text-slate-600">
              Submit encrypted payout destination details for manual bank or UPI settlements.
            </p>
          </div>
          {!showForm && (
            <button
              type="button"
              onClick={() => {
                resetForm();
                setShowForm(true);
              }}
              className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold shadow-sm transition-colors"
            >
              <Plus className="w-4 h-4" aria-hidden="true" />
              <span>Add Payout Method</span>
            </button>
          )}
        </div>

        {/* Security Assurance Notice */}
        <section className="rounded-2xl bg-[#EFF7FF] border border-sky-200 p-4 flex items-start gap-3 text-xs text-slate-700">
          <ShieldCheck className="w-5 h-5 text-sky-700 shrink-0 mt-0.5" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-semibold text-[#142238]">Encrypted at Rest & Masked Display</p>
            <p>
              Sensitive bank account numbers, IBANs, routing numbers, and UPI IDs are encrypted before storage.
              Once saved, SiteSecura displays only masked identifiers and never exposes full credentials in API responses.
            </p>
          </div>
        </section>

        {data && !data.encryption_configured && (
          <div className="rounded-2xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-xs text-amber-900">
            <AlertCircle className="w-5 h-5 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
            <span>
              Payout encryption key is not configured on this server environment. Saving sensitive bank or UPI details is safely blocked until configured.
            </span>
          </div>
        )}

        {errorMessage && (
          <div className="rounded-2xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-sm text-red-900">
            <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {feedback && (
          <div
            className={`rounded-2xl p-4 flex items-start gap-3 text-sm ${
              feedback.type === "ok"
                ? "bg-emerald-50 border border-emerald-200 text-emerald-900"
                : "bg-red-50 border border-red-200 text-red-900"
            }`}
          >
            {feedback.type === "ok" ? (
              <CheckCircle2 className="w-5 h-5 text-emerald-700 shrink-0 mt-0.5" aria-hidden="true" />
            ) : (
              <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
            )}
            <span>{feedback.msg}</span>
          </div>
        )}

        {/* Saved Masked Profiles */}
        {loading ? (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-10 flex flex-col items-center gap-3 text-slate-600">
            <Loader2 className="w-6 h-6 animate-spin text-sky-700" aria-hidden="true" />
            <p className="text-sm">Loading payout profiles...</p>
          </div>
        ) : data && data.items.length > 0 ? (
          <section aria-label="Saved Payout Profiles" className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {data.items.map((prof) => (
              <div
                key={prof.id}
                className="bg-white rounded-2xl border border-[#E5EDF5] p-5 shadow-sm space-y-4"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs font-bold text-[#142238]">
                        {prof.profile_reference}
                      </span>
                      <span className="px-2 py-0.5 rounded-md bg-[#F7FAFC] border border-[#E5EDF5] text-[11px] font-bold uppercase text-slate-700">
                        {prof.currency}
                      </span>
                      {prof.is_default && (
                        <span className="px-2 py-0.5 rounded-md bg-sky-50 border border-sky-200 text-[11px] font-semibold text-sky-800">
                          Default
                        </span>
                      )}
                    </div>
                    <h2 className="text-base font-bold text-[#142238] truncate">
                      {prof.masked_destination}
                    </h2>
                    <p className="text-xs text-slate-600">
                      Holder: <strong className="text-[#142238]">{prof.account_holder_name}</strong> ·{" "}
                      {COUNTRY_NAMES[prof.country_code] || prof.country_code}
                    </p>
                  </div>
                  <PartnerPayoutProfileStatusBadge status={prof.verification_status} />
                </div>

                {prof.ifsc_code && (
                  <p className="text-xs text-slate-600">
                    IFSC: <span className="font-mono text-[#142238]">{prof.ifsc_code}</span>
                  </p>
                )}
                {prof.swift_bic && (
                  <p className="text-xs text-slate-600">
                    SWIFT/BIC: <span className="font-mono text-[#142238]">{prof.swift_bic}</span>
                  </p>
                )}

                {prof.verification_notes && (
                  <div className="rounded-xl bg-amber-50 border border-amber-200 px-3.5 py-2.5 text-xs text-amber-900">
                    <strong>Reviewer Feedback:</strong> {prof.verification_notes}
                  </div>
                )}

                {prof.is_locked_by_payout && (
                  <div className="rounded-xl bg-slate-100 border border-slate-300 px-3.5 py-2.5 text-xs text-slate-700 flex items-center gap-2">
                    <Lock className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                    <span>Locked while an active or processing payout uses this destination.</span>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {!prof.is_locked_by_payout && (
                    <button
                      type="button"
                      onClick={() => startEdit(prof)}
                      className="px-3 py-1.5 rounded-lg border border-[#E5EDF5] bg-white hover:bg-slate-50 text-xs font-semibold text-[#142238]"
                    >
                      Update Details
                    </button>
                  )}
                  {!prof.is_default && (
                    <button
                      type="button"
                      onClick={() => handleSetDefault(prof)}
                      className="px-3 py-1.5 rounded-lg border border-sky-200 bg-[#EFF7FF] hover:bg-sky-100 text-xs font-semibold text-sky-800"
                    >
                      Set Default
                    </button>
                  )}
                  {!prof.is_locked_by_payout && (
                    <button
                      type="button"
                      disabled={deletingId === prof.id}
                      onClick={() => handleDeleteProfile(prof)}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 hover:bg-red-100 text-xs font-semibold text-red-800 disabled:opacity-50"
                    >
                      <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>Remove</span>
                    </button>
                  )}
                </div>
              </div>
            ))}
          </section>
        ) : (
          <div className="bg-white rounded-2xl border border-[#E5EDF5] p-6 flex items-center gap-3 text-sm text-slate-700">
            <Landmark className="w-5 h-5 text-sky-700 shrink-0" aria-hidden="true" />
            <span>Add your payout details to prepare for future settlements.</span>
          </div>
        )}

        {/* Create / Update Form */}
        {showForm && (
          <section className="bg-white rounded-2xl border border-[#E5EDF5] p-5 sm:p-6 shadow-sm space-y-5">
            <div className="flex items-center justify-between border-b border-[#E5EDF5] pb-3">
              <h2 className="text-base font-bold text-[#142238]">
                {editingProfile ? `Update ${editingProfile.profile_reference}` : "Add Payout Details"}
              </h2>
              {data && data.items.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    resetForm();
                    setShowForm(false);
                  }}
                  className="text-xs font-semibold text-slate-600 hover:text-[#142238]"
                >
                  Cancel
                </button>
              )}
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div>
                  <label htmlFor="pp-method" className="block text-xs font-semibold text-slate-700 mb-1">
                    Payout Method
                  </label>
                  <select
                    id="pp-method"
                    value={payoutMethod}
                    onChange={(e) => handleMethodChange(e.target.value as PartnerPayoutMethod)}
                    className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                  >
                    <option value="bank_transfer">Bank Transfer</option>
                    <option value="upi">UPI (India INR)</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="pp-country" className="block text-xs font-semibold text-slate-700 mb-1">
                    Bank Country
                  </label>
                  <select
                    id="pp-country"
                    value={countryCode}
                    disabled={payoutMethod === "upi"}
                    onChange={(e) => handleCountryChange(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] disabled:bg-slate-100"
                  >
                    {countries.map((code) => (
                      <option key={code} value={code}>
                        {COUNTRY_NAMES[code] || code}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="pp-currency" className="block text-xs font-semibold text-slate-700 mb-1">
                    Settlement Currency
                  </label>
                  <select
                    id="pp-currency"
                    value={currency}
                    disabled={payoutMethod === "upi" || countryCode === "IN"}
                    onChange={(e) => setCurrency(e.target.value as "inr" | "usd")}
                    className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] disabled:bg-slate-100"
                  >
                    <option value="usd">USD ($)</option>
                    <option value="inr">INR (₹)</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="pp-holder" className="block text-xs font-semibold text-slate-700 mb-1">
                  Account Holder / Business Beneficiary Name
                </label>
                <input
                  id="pp-holder"
                  type="text"
                  required
                  value={accountHolderName}
                  onChange={(e) => setAccountHolderName(e.target.value)}
                  placeholder="Exact legal or business account name"
                  className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                />
              </div>

              {payoutMethod === "upi" ? (
                <div>
                  <label htmlFor="pp-upi" className="block text-xs font-semibold text-slate-700 mb-1">
                    UPI ID (VPA)
                  </label>
                  <input
                    id="pp-upi"
                    type="text"
                    required
                    value={upiId}
                    onChange={(e) => setUpiId(e.target.value)}
                    placeholder="yourname@bankhandle"
                    className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                  />
                </div>
              ) : (
                <div className="space-y-4">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="pp-bank" className="block text-xs font-semibold text-slate-700 mb-1">
                        Bank Name
                      </label>
                      <input
                        id="pp-bank"
                        type="text"
                        required
                        value={bankName}
                        onChange={(e) => setBankName(e.target.value)}
                        placeholder="e.g. HDFC Bank or Chase"
                        className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                      />
                    </div>
                    <div>
                      <label htmlFor="pp-acct-type" className="block text-xs font-semibold text-slate-700 mb-1">
                        Account Type
                      </label>
                      <select
                        id="pp-acct-type"
                        value={accountType}
                        onChange={(e) => setAccountType(e.target.value as "checking" | "savings" | "business")}
                        className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                      >
                        <option value="checking">Checking</option>
                        <option value="savings">Savings</option>
                        <option value="business">Business</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="pp-acct-num" className="block text-xs font-semibold text-slate-700 mb-1">
                        Account Number
                      </label>
                      <input
                        id="pp-acct-num"
                        type="password"
                        autoComplete="off"
                        value={accountNumber}
                        onChange={(e) => setAccountNumber(e.target.value)}
                        placeholder="Enter bank account number"
                        className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                      />
                    </div>
                    <div>
                      <label htmlFor="pp-acct-confirm" className="block text-xs font-semibold text-slate-700 mb-1">
                        Confirm Account Number
                      </label>
                      <input
                        id="pp-acct-confirm"
                        type="text"
                        autoComplete="off"
                        value={confirmAccountNumber}
                        onChange={(e) => setConfirmAccountNumber(e.target.value)}
                        placeholder="Re-enter bank account number"
                        className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                      />
                    </div>
                  </div>

                  {countryCode === "IN" ? (
                    <div>
                      <label htmlFor="pp-ifsc" className="block text-xs font-semibold text-slate-700 mb-1">
                        IFSC Code
                      </label>
                      <input
                        id="pp-ifsc"
                        type="text"
                        required
                        value={ifscCode}
                        onChange={(e) => setIfscCode(e.target.value.toUpperCase())}
                        placeholder="e.g. HDFC0001234"
                        className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] uppercase"
                      />
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                      {countryCode === "US" && (
                        <div>
                          <label htmlFor="pp-routing" className="block text-xs font-semibold text-slate-700 mb-1">
                            ACH Routing Number
                          </label>
                          <input
                            id="pp-routing"
                            type="text"
                            value={routingNumber}
                            onChange={(e) => setRoutingNumber(e.target.value)}
                            placeholder="9-digit routing number"
                            className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238]"
                          />
                        </div>
                      )}
                      <div>
                        <label htmlFor="pp-swift" className="block text-xs font-semibold text-slate-700 mb-1">
                          SWIFT / BIC
                        </label>
                        <input
                          id="pp-swift"
                          type="text"
                          value={swiftBic}
                          onChange={(e) => setSwiftBic(e.target.value.toUpperCase())}
                          placeholder="8 or 11 characters"
                          className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] uppercase"
                        />
                      </div>
                      <div>
                        <label htmlFor="pp-iban" className="block text-xs font-semibold text-slate-700 mb-1">
                          IBAN (if applicable)
                        </label>
                        <input
                          id="pp-iban"
                          type="text"
                          value={iban}
                          onChange={(e) => setIban(e.target.value.toUpperCase())}
                          placeholder="International Bank Account Number"
                          className="w-full px-3 py-2 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] uppercase"
                        />
                      </div>
                    </div>
                  )}
                </div>
              )}

              <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={isDefault}
                  onChange={(e) => setIsDefault(e.target.checked)}
                  className="rounded border-slate-300 text-sky-700"
                />
                <span>Use as default {currency.toUpperCase()} payout method</span>
              </label>

              {editingProfile && (
                <label className="flex items-start gap-2 rounded-xl bg-amber-50 border border-amber-200 p-3 text-xs text-amber-900 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={confirmReplaceChecked}
                    onChange={(e) => setConfirmReplaceChecked(e.target.checked)}
                    className="mt-0.5 rounded border-amber-400 text-sky-700"
                  />
                  <span>
                    I confirm I want to replace saved payout credentials. Updating details resets verification status until re-verified.
                  </span>
                </label>
              )}

              <div className="pt-2">
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold shadow-sm transition-colors disabled:opacity-50"
                >
                  {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                  <span>{editingProfile ? "Confirm & Update Details" : "Save Encrypted Payout Details"}</span>
                </button>
              </div>
            </form>
          </section>
        )}
      </div>
    </PartnerLayout>
  );
}
