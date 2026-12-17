"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Building2,
  CheckCircle2,
  Globe,
  Loader2,
  Mail,
  Send,
  ShieldCheck,
  User,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { ApiHttpError, api } from "@/lib/api";
import type { PartnerReferralCreateResponse } from "@/types";

const BUSINESS_TYPES = [
  "E-commerce / Retail",
  "SaaS / Technology",
  "Healthcare / Wellness",
  "Financial / Legal Services",
  "Media / Publishing",
  "Education / Nonprofit",
  "Local Business / Hospitality",
  "Other",
];

const WEBSITE_COUNT_OPTIONS = ["1–5", "6–20", "21–50", "51–100", "100+"];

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

export default function NewPartnerReferralPage() {
  const [customerBusinessName, setCustomerBusinessName] = useState("");
  const [businessType, setBusinessType] = useState("");
  const [estimatedWebsiteCount, setEstimatedWebsiteCount] = useState("");
  const [websiteUrl, setWebsiteUrl] = useState("");

  const [customerContactName, setCustomerContactName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");

  const [additionalContext, setAdditionalContext] = useState("");
  const [consentConfirmed, setConsentConfirmed] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [createdReferral, setCreatedReferral] = useState<PartnerReferralCreateResponse | null>(null);

  const validateClient = (): boolean => {
    const nextErrors: Record<string, string> = {};
    if (customerBusinessName.trim().length < 2) {
      nextErrors.customer_business_name = "Enter the customer business name (at least 2 characters).";
    }
    if (customerContactName.trim().length < 2) {
      nextErrors.customer_contact_name = "Enter the primary contact name (at least 2 characters).";
    }
    const emailTrim = customerEmail.trim();
    if (!emailTrim || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(emailTrim)) {
      nextErrors.customer_email = "Enter a valid customer business email address.";
    }
    const urlTrim = websiteUrl.trim();
    if (!urlTrim || !/^https?:\/\/[^\s/$.?#].[^\s]*$/i.test(urlTrim)) {
      nextErrors.website_url = "Enter a valid public website URL starting with https:// or http://.";
    }
    if (!consentConfirmed) {
      nextErrors.partner_consent_confirmed =
        "You must confirm customer authorization before sending a referral verification email.";
    }

    setFieldErrors(nextErrors);
    return Object.keys(nextErrors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!validateClient()) {
      return;
    }

    try {
      setSubmitting(true);
      const res = await api.submitPartnerReferral({
        customer_business_name: customerBusinessName.trim(),
        customer_contact_name: customerContactName.trim(),
        customer_email: customerEmail.trim(),
        website_url: websiteUrl.trim(),
        business_type: businessType.trim() || null,
        estimated_website_count: estimatedWebsiteCount.trim() || null,
        additional_context: additionalContext.trim() || null,
        partner_consent_confirmed: consentConfirmed,
      });
      setCreatedReferral(res);
    } catch (err: unknown) {
      if (err instanceof ApiHttpError) {
        const body = (err.body || {}) as Record<string, any>;
        if (Array.isArray(body?.detail)) {
          const nextFieldErrs: Record<string, string> = {};
          for (const item of body.detail) {
            const loc = Array.isArray(item?.loc) ? String(item.loc[item.loc.length - 1]) : "";
            if (loc && typeof item?.msg === "string") {
              nextFieldErrs[loc] = item.msg;
            }
          }
          if (Object.keys(nextFieldErrs).length > 0) {
            setFieldErrors(nextFieldErrs);
          }
        }
        setErrorMessage(
          err.message || "We could not submit this referral. Please check the fields and try again."
        );
      } else {
        setErrorMessage("Unexpected network error while submitting the referral.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleResetForAnother = () => {
    setCustomerBusinessName("");
    setBusinessType("");
    setEstimatedWebsiteCount("");
    setWebsiteUrl("");
    setCustomerContactName("");
    setCustomerEmail("");
    setAdditionalContext("");
    setConsentConfirmed(false);
    setFieldErrors({});
    setErrorMessage(null);
    setCreatedReferral(null);
  };

  return (
    <PartnerLayout>
      <div className="space-y-6 max-w-4xl">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="space-y-1">
            <Link
              href="/partner/referrals"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-800"
            >
              <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Back to Referrals</span>
            </Link>
            <h1 className="text-2xl sm:text-3xl font-bold text-[#142238] tracking-tight">
              Refer a Client to SiteSecura
            </h1>
            <p className="text-sm text-slate-600">
              Submit a customer introduction. We will email the customer contact to confirm and verify
              organization eligibility before an administrator approves attribution.
            </p>
          </div>
        </div>

        {createdReferral ? (
          <section
            aria-label="Referral submitted confirmation"
            className="rounded-2xl bg-white border border-emerald-200 p-6 sm:p-8 shadow-sm space-y-6"
          >
            <div className="flex items-start gap-3">
              <div className="w-11 h-11 rounded-xl bg-emerald-50 border border-emerald-200 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-6 h-6 text-emerald-700" aria-hidden="true" />
              </div>
              <div className="space-y-1">
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200">
                  Awaiting Customer Confirmation
                </span>
                <h2 className="text-xl font-bold text-[#142238]">
                  Referral Introduction Submitted
                </h2>
                <p className="text-sm text-slate-600 leading-relaxed">{createdReferral.message}</p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4 text-xs">
              <div>
                <p className="font-semibold text-slate-500">Referral Reference</p>
                <p className="mt-1 font-mono text-sm font-bold text-sky-800">
                  {createdReferral.referral_reference}
                </p>
              </div>
              <div>
                <p className="font-semibold text-slate-500">Verified Domain</p>
                <p className="mt-1 font-mono font-semibold text-[#142238]">
                  {createdReferral.normalized_website_domain}
                </p>
              </div>
              <div>
                <p className="font-semibold text-slate-500">Link Expires</p>
                <p className="mt-1 font-semibold text-[#142238]">
                  {formatDateTime(createdReferral.expires_at)}
                </p>
              </div>
            </div>

            <div className="rounded-xl bg-[#EFF7FF] border border-sky-200 p-4 text-xs text-slate-700 leading-relaxed space-y-1">
              <p className="font-semibold text-sky-900">What Happens Next</p>
              <p>
                1. Your client opens their confirmation link, signs in (or creates an account), and
                confirms an eligible SiteSecura organization.
              </p>
              <p>
                2. A SiteSecura administrator reviews attribution eligibility and approves or rejects
                the referral.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <Link
                href={`/partner/referrals/${createdReferral.id}`}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 text-white text-xs font-semibold transition-colors"
              >
                <span>View Referral Details</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
              <button
                type="button"
                onClick={handleResetForAnother}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-[#142238] border border-[#E5EDF5] text-xs font-semibold transition-colors"
              >
                <span>Refer Another Client</span>
              </button>
              <Link
                href="/partner/referrals"
                className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#F7FAFC] hover:bg-slate-100 text-slate-700 border border-[#E5EDF5] text-xs font-semibold transition-colors"
              >
                <span>All Referrals</span>
              </Link>
            </div>
          </section>
        ) : (
          <form onSubmit={handleSubmit} noValidate className="space-y-6">
            {errorMessage && (
              <div
                role="alert"
                className="rounded-xl bg-red-50 border border-red-200 p-4 flex items-start gap-2.5 text-sm text-red-900"
              >
                <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
                <p>{errorMessage}</p>
              </div>
            )}

            {/* Section 1: Customer Business Information */}
            <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-5">
              <div className="flex items-center gap-2 border-b border-[#E5EDF5] pb-3">
                <Building2 className="w-4 h-4 text-sky-700" aria-hidden="true" />
                <h2 className="text-base font-bold text-[#142238]">1. Business Information</h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5 sm:col-span-2">
                  <label
                    htmlFor="customer_business_name"
                    className="block text-xs font-semibold text-[#142238]"
                  >
                    Customer Business Name <span className="text-red-600">*</span>
                  </label>
                  <input
                    id="customer_business_name"
                    name="customer_business_name"
                    type="text"
                    required
                    value={customerBusinessName}
                    onChange={(e) => setCustomerBusinessName(e.target.value)}
                    placeholder="e.g., BrightLeaf Foods Ltd."
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-600"
                  />
                  {fieldErrors.customer_business_name && (
                    <p className="text-xs text-red-700">{fieldErrors.customer_business_name}</p>
                  )}
                </div>

                <div className="space-y-1.5 sm:col-span-2">
                  <label htmlFor="website_url" className="block text-xs font-semibold text-[#142238]">
                    Customer Website URL <span className="text-red-600">*</span>
                  </label>
                  <div className="relative">
                    <Globe
                      className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"
                      aria-hidden="true"
                    />
                    <input
                      id="website_url"
                      name="website_url"
                      type="url"
                      required
                      value={websiteUrl}
                      onChange={(e) => setWebsiteUrl(e.target.value)}
                      placeholder="https://example.com"
                      className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-600"
                    />
                  </div>
                  {fieldErrors.website_url && (
                    <p className="text-xs text-red-700">{fieldErrors.website_url}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="business_type" className="block text-xs font-semibold text-[#142238]">
                    Business Industry
                  </label>
                  <select
                    id="business_type"
                    name="business_type"
                    value={businessType}
                    onChange={(e) => setBusinessType(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                  >
                    <option value="">Select industry (optional)</option>
                    {BUSINESS_TYPES.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-1.5">
                  <label
                    htmlFor="estimated_website_count"
                    className="block text-xs font-semibold text-[#142238]"
                  >
                    Estimated Websites
                  </label>
                  <select
                    id="estimated_website_count"
                    name="estimated_website_count"
                    value={estimatedWebsiteCount}
                    onChange={(e) => setEstimatedWebsiteCount(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] focus:outline-none focus:ring-2 focus:ring-sky-600"
                  >
                    <option value="">Select range (optional)</option>
                    {WEBSITE_COUNT_OPTIONS.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt} websites
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </section>

            {/* Section 2: Customer Contact */}
            <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-5">
              <div className="flex items-center gap-2 border-b border-[#E5EDF5] pb-3">
                <User className="w-4 h-4 text-sky-700" aria-hidden="true" />
                <h2 className="text-base font-bold text-[#142238]">2. Primary Customer Contact</h2>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label
                    htmlFor="customer_contact_name"
                    className="block text-xs font-semibold text-[#142238]"
                  >
                    Contact Full Name <span className="text-red-600">*</span>
                  </label>
                  <input
                    id="customer_contact_name"
                    name="customer_contact_name"
                    type="text"
                    required
                    value={customerContactName}
                    onChange={(e) => setCustomerContactName(e.target.value)}
                    placeholder="e.g., Jordan Patel"
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-600"
                  />
                  {fieldErrors.customer_contact_name && (
                    <p className="text-xs text-red-700">{fieldErrors.customer_contact_name}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="customer_email" className="block text-xs font-semibold text-[#142238]">
                    Customer Business Email <span className="text-red-600">*</span>
                  </label>
                  <div className="relative">
                    <Mail
                      className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2"
                      aria-hidden="true"
                    />
                    <input
                      id="customer_email"
                      name="customer_email"
                      type="email"
                      required
                      value={customerEmail}
                      onChange={(e) => setCustomerEmail(e.target.value)}
                      placeholder="jordan@brightleaf.com"
                      className="w-full pl-10 pr-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-600"
                    />
                  </div>
                  <p className="text-[11px] text-slate-500">
                    The customer must confirm this referral using a verified account matching this email.
                  </p>
                  {fieldErrors.customer_email && (
                    <p className="text-xs text-red-700">{fieldErrors.customer_email}</p>
                  )}
                </div>
              </div>
            </section>

            {/* Section 3: Verification Consent & Optional Context */}
            <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-5">
              <div className="flex items-center gap-2 border-b border-[#E5EDF5] pb-3">
                <ShieldCheck className="w-4 h-4 text-sky-700" aria-hidden="true" />
                <h2 className="text-base font-bold text-[#142238]">
                  3. Verification Consent &amp; Optional Context
                </h2>
              </div>

              <div className="space-y-4">
                <div className="space-y-1.5">
                  <label
                    htmlFor="additional_context"
                    className="block text-xs font-semibold text-[#142238]"
                  >
                    Additional Context for SiteSecura Review (Optional)
                  </label>
                  <textarea
                    id="additional_context"
                    name="additional_context"
                    rows={2}
                    value={additionalContext}
                    onChange={(e) => setAdditionalContext(e.target.value)}
                    placeholder="Optional onboarding timeline or context for the admin review team..."
                    className="w-full px-3.5 py-2.5 rounded-xl border border-[#E5EDF5] bg-white text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-600"
                  />
                </div>

                <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-4 space-y-2">
                  <label className="flex items-start gap-3 cursor-pointer">
                    <input
                      id="partner_consent_confirmed"
                      name="partner_consent_confirmed"
                      type="checkbox"
                      checked={consentConfirmed}
                      onChange={(e) => setConsentConfirmed(e.target.checked)}
                      className="mt-1 h-4 w-4 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
                    />
                    <span className="text-xs text-slate-700 leading-relaxed">
                      I confirm that this customer expects this introduction to SiteSecura, has
                      authorized us to share their contact email for referral verification, and that
                      attribution remains subject to customer confirmation, eligibility checks (new
                      non-paid organizations only), admin approval, and the{" "}
                      <Link
                        href="/partners/terms"
                        className="text-sky-700 underline underline-offset-2 hover:text-sky-900 font-semibold"
                      >
                        Agency Partner Program Terms &amp; Conditions
                      </Link>
                      .
                    </span>
                  </label>
                  {fieldErrors.partner_consent_confirmed && (
                    <p className="text-xs text-red-700 pl-7">
                      {fieldErrors.partner_consent_confirmed}
                    </p>
                  )}
                </div>
              </div>
            </section>

            <div className="flex flex-wrap items-center justify-end gap-3">
              <Link
                href="/partner/referrals"
                className="px-4 py-2.5 rounded-xl bg-white hover:bg-slate-50 text-slate-700 border border-[#E5EDF5] text-sm font-semibold transition-colors"
              >
                Cancel
              </Link>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-sky-700 hover:bg-sky-800 disabled:opacity-60 text-white text-sm font-semibold transition-colors"
              >
                {submitting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
                    <span>Submitting Referral...</span>
                  </>
                ) : (
                  <>
                    <Send className="w-4 h-4" aria-hidden="true" />
                    <span>Submit Referral</span>
                  </>
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </PartnerLayout>
  );
}
