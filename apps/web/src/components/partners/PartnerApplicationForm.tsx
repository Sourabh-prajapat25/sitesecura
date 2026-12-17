"use client";

import React, { useRef, useState } from "react";
import Link from "next/link";
import { AlertCircle, ArrowRight, CheckCircle2, Loader2 } from "lucide-react";
import { ApiHttpError, api } from "@/lib/api";
import type { PartnerApplicationResponse } from "@/types";
import {
  PARTNER_BUSINESS_TYPES,
  PARTNER_CLIENT_CATEGORIES,
  PARTNER_CLIENT_WEBSITE_COUNTS,
  PARTNER_COUNTRIES,
  PARTNER_INTEREST_OPTIONS,
  PARTNER_SECURITY_APPROACHES,
  PHONE_DIAL_CODES,
} from "./partnerApplyData";

interface FormState {
  full_name: string;
  business_email: string;
  phone_country_code: string;
  phone_number: string;
  country: string;
  business_name: string;
  website_url: string;
  business_type: string;
  city: string;
  region: string;
  social_profile_url: string;
  client_website_count: string;
  client_categories: string[];
  current_security_approach: string;
  partnership_interests: string[];
  accuracy_confirmed: boolean;
  privacy_acknowledged: boolean;
  company_fax_trap: string;
}

type FieldErrorMap = Partial<Record<keyof FormState, string>>;

const INITIAL_FORM_STATE: FormState = {
  full_name: "",
  business_email: "",
  phone_country_code: "+1",
  phone_number: "",
  country: "",
  business_name: "",
  website_url: "",
  business_type: "",
  city: "",
  region: "",
  social_profile_url: "",
  client_website_count: "",
  client_categories: [],
  current_security_approach: "",
  partnership_interests: [],
  accuracy_confirmed: false,
  privacy_acknowledged: false,
  company_fax_trap: "",
};

const FIELD_DOM_ORDER: Array<{ key: keyof FormState; elementId: string }> = [
  { key: "full_name", elementId: "partner-full-name" },
  { key: "business_email", elementId: "partner-business-email" },
  { key: "phone_country_code", elementId: "partner-phone-code" },
  { key: "phone_number", elementId: "partner-phone-number" },
  { key: "country", elementId: "partner-country" },
  { key: "business_name", elementId: "partner-business-name" },
  { key: "website_url", elementId: "partner-website-url" },
  { key: "business_type", elementId: "partner-business-type" },
  { key: "city", elementId: "partner-city" },
  { key: "region", elementId: "partner-region" },
  { key: "social_profile_url", elementId: "partner-social-url" },
  { key: "client_website_count", elementId: "partner-client-count" },
  { key: "partnership_interests", elementId: "partner-interests-group" },
  { key: "accuracy_confirmed", elementId: "partner-accuracy-checkbox" },
  { key: "privacy_acknowledged", elementId: "partner-privacy-checkbox" },
];

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function isValidOptionalHttpUrl(raw: string): boolean {
  const trimmed = raw.trim();
  if (!trimmed) return true;
  if (/\s/.test(trimmed)) return false;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return false;
    return parsed.hostname.includes(".");
  } catch {
    return false;
  }
}

export function PartnerApplicationForm() {
  const [form, setForm] = useState<FormState>(INITIAL_FORM_STATE);
  const [fieldErrors, setFieldErrors] = useState<FieldErrorMap>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState<boolean>(false);
  const [submittedResult, setSubmittedResult] = useState<PartnerApplicationResponse | null>(null);
  const submitLockRef = useRef<boolean>(false);
  const successRef = useRef<HTMLDivElement | null>(null);

  const updateField = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setFieldErrors((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
    if (serverError) setServerError(null);
  };

  const toggleMultiSelect = (
    key: "client_categories" | "partnership_interests",
    value: string
  ) => {
    setForm((prev) => {
      const exists = prev[key].includes(value);
      const nextList = exists
        ? prev[key].filter((item) => item !== value)
        : [...prev[key], value];
      return { ...prev, [key]: nextList };
    });
    setFieldErrors((prev) => {
      if (!prev[key]) return prev;
      const next = { ...prev };
      delete next[key];
      return next;
    });
    if (serverError) setServerError(null);
  };

  const validateClientForm = (data: FormState): FieldErrorMap => {
    const errors: FieldErrorMap = {};

    if (data.full_name.trim().length < 2) {
      errors.full_name = "Enter your full name (at least 2 characters).";
    }
    if (!EMAIL_RE.test(data.business_email.trim())) {
      errors.business_email = "Enter a valid business email address.";
    }
    if (!/^\+\d{1,4}$/.test(data.phone_country_code.trim())) {
      errors.phone_country_code = "Select a valid phone country code.";
    }
    const digitsOnly = data.phone_number.replace(/\D/g, "");
    if (digitsOnly.length < 6 || digitsOnly.length > 15) {
      errors.phone_number = "Enter a phone number with 6 to 15 digits.";
    }
    if (!data.country.trim()) {
      errors.country = "Select your country.";
    }

    if (data.business_name.trim().length < 2) {
      errors.business_name = "Enter your agency or business name.";
    }
    if (!isValidOptionalHttpUrl(data.website_url)) {
      errors.website_url = "Enter a valid URL starting with https:// or http://.";
    }
    if (!data.business_type) {
      errors.business_type = "Select the option that best describes your business.";
    }
    if (!data.city.trim()) {
      errors.city = "Enter your city.";
    }
    if (!data.region.trim()) {
      errors.region = "Enter your state, province, or region.";
    }
    if (!isValidOptionalHttpUrl(data.social_profile_url)) {
      errors.social_profile_url = "Enter a valid LinkedIn or portfolio URL starting with https://.";
    }

    if (!data.client_website_count) {
      errors.client_website_count = "Select the approximate number of active client websites.";
    }
    if (data.partnership_interests.length === 0) {
      errors.partnership_interests = "Select at least one partnership interest.";
    }

    if (!data.accuracy_confirmed) {
      errors.accuracy_confirmed =
        "Confirm accuracy and that submission does not automatically approve partnership.";
    }
    if (!data.privacy_acknowledged) {
      errors.privacy_acknowledged =
        "Acknowledge the Agency Partner Program Terms & Conditions and Privacy Policy before submitting.";
    }

    return errors;
  };

  const focusFirstError = (errors: FieldErrorMap) => {
    const match = FIELD_DOM_ORDER.find((entry) => Boolean(errors[entry.key]));
    if (!match) return;
    const el = document.getElementById(match.elementId);
    if (el) {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.focus({ preventScroll: true });
    }
  };

  const handleSubmit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (submitLockRef.current || isSubmitting || submittedResult) {
      return;
    }

    setServerError(null);
    const errors = validateClientForm(form);
    if (Object.keys(errors).length > 0) {
      setFieldErrors(errors);
      focusFirstError(errors);
      return;
    }

    submitLockRef.current = true;
    setIsSubmitting(true);

    try {
      const response = await api.submitPartnerApplication({
        full_name: form.full_name.trim(),
        business_email: form.business_email.trim().toLowerCase(),
        phone_country_code: form.phone_country_code.trim(),
        phone_number: form.phone_number.trim(),
        country: form.country.trim(),
        business_name: form.business_name.trim(),
        website_url: form.website_url.trim() || null,
        business_type: form.business_type,
        city: form.city.trim(),
        region: form.region.trim(),
        social_profile_url: form.social_profile_url.trim() || null,
        client_website_count: form.client_website_count,
        client_categories: form.client_categories,
        current_security_approach: form.current_security_approach || null,
        partnership_interests: form.partnership_interests,
        accuracy_confirmed: form.accuracy_confirmed,
        privacy_acknowledged: form.privacy_acknowledged,
        company_fax_trap: form.company_fax_trap || null,
      });

      setSubmittedResult(response);
      setFieldErrors({});
      requestAnimationFrame(() => {
        successRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        successRef.current?.focus({ preventScroll: true });
      });
    } catch (err: unknown) {
      if (err instanceof ApiHttpError && err.status >= 400 && err.status < 500) {
        setServerError(err.message);
      } else {
        setServerError(
          "We couldn't submit your application right now. Your information is still on this page. Please try again."
        );
      }
    } finally {
      submitLockRef.current = false;
      setIsSubmitting(false);
    }
  };

  if (submittedResult) {
    return (
      <div
        ref={successRef}
        tabIndex={-1}
        role="status"
        aria-live="polite"
        className="bg-white border border-[#E5EDF5] rounded-2xl p-7 sm:p-9 shadow-sm space-y-6 focus:outline-none"
      >
        <div className="w-12 h-12 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-700 flex items-center justify-center">
          <CheckCircle2 className="w-6 h-6" aria-hidden="true" />
        </div>

        <div className="space-y-2">
          <h2 className="text-2xl sm:text-3xl font-bold text-[#142238]">
            Application Submitted Successfully!
          </h2>
          <p className="text-base text-slate-600 leading-relaxed">
            Thank you for your interest in partnering with SiteSecura. Your application has been
            received and is awaiting review.
          </p>
        </div>

        <div className="rounded-xl bg-[#F7FAFC] border border-[#E5EDF5] p-5 grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Application Reference
            </p>
            <p className="mt-1 text-lg font-extrabold text-[#142238] font-mono">
              {submittedResult.application_reference}
            </p>
          </div>
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-slate-600">
              Current Status
            </p>
            <p className="mt-1 inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-bold bg-amber-50 border border-amber-200 text-amber-800">
              Pending Review
            </p>
          </div>
        </div>

        <p className="text-sm text-slate-600 leading-relaxed">
          {submittedResult.acknowledgement_email_status === "queued"
            ? "An acknowledgement email with your application reference is being delivered to your business email address."
            : "Your application record is saved safely. Email delivery is temporarily delayed and will be processed automatically."}
        </p>

        <div className="rounded-xl bg-[#EFF7FF] border border-sky-200 p-5 space-y-2">
          <p className="text-xs font-bold uppercase tracking-wider text-sky-800">What happens next</p>
          <ol className="space-y-1.5 text-sm text-[#142238] list-decimal list-inside">
            <li>Our team reviews your business details manually.</li>
            <li>We may follow up at your business email if clarification is needed.</li>
            <li>If approved, you will receive instructions for joining the partner program.</li>
          </ol>
        </div>

        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 pt-2">
          <Link
            href="/"
            className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl text-sm font-bold text-white bg-sky-700 hover:bg-sky-800 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
          >
            <span>Back to SiteSecura</span>
            <ArrowRight className="w-4 h-4" aria-hidden="true" />
          </Link>

          <Link
            href="/partners"
            className="inline-flex items-center justify-center px-5 py-3 rounded-xl text-sm font-semibold text-[#142238] bg-white hover:bg-[#F7FAFC] border border-[#E5EDF5] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
          >
            Explore the Partner Program
          </Link>
        </div>
      </div>
    );
  }

  const inputBaseClass =
    "w-full rounded-xl border bg-white px-3.5 py-2.5 text-sm text-[#142238] placeholder:text-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600";
  const getInputClass = (hasError: boolean) =>
    `${inputBaseClass} ${hasError ? "border-red-500" : "border-[#E5EDF5] hover:border-slate-300"}`;

  return (
    <form
      onSubmit={handleSubmit}
      noValidate
      className="bg-white border border-[#E5EDF5] rounded-2xl p-6 sm:p-8 shadow-sm space-y-8"
    >
      {serverError && (
        <div
          role="alert"
          className="rounded-xl bg-red-50 border border-red-200 p-4 flex items-start gap-3 text-sm text-red-900"
        >
          <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
          <p>{serverError}</p>
        </div>
      )}

      {/* Subtle honeypot trap for automated spam bots */}
      <div className="hidden" aria-hidden="true">
        <label htmlFor="partner-fax-trap">Leave this field blank</label>
        <input
          id="partner-fax-trap"
          name="company_fax_trap"
          type="text"
          tabIndex={-1}
          autoComplete="off"
          value={form.company_fax_trap}
          onChange={(e) => updateField("company_fax_trap", e.target.value)}
        />
      </div>

      {/* SECTION A — YOUR DETAILS */}
      <section aria-labelledby="section-your-details" className="space-y-4">
        <div className="pb-2 border-b border-[#E5EDF5]">
          <h2 id="section-your-details" className="text-base font-bold text-[#142238]">
            1. Your Details
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="partner-full-name"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Full Name <span className="text-red-600">*</span>
            </label>
            <input
              id="partner-full-name"
              name="full_name"
              type="text"
              autoComplete="name"
              required
              value={form.full_name}
              onChange={(e) => updateField("full_name", e.target.value)}
              aria-invalid={Boolean(fieldErrors.full_name)}
              aria-describedby={fieldErrors.full_name ? "err-full-name" : undefined}
              placeholder="Alex Morgan"
              className={getInputClass(Boolean(fieldErrors.full_name))}
            />
            {fieldErrors.full_name && (
              <p id="err-full-name" className="mt-1 text-xs text-red-700">
                {fieldErrors.full_name}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="partner-business-email"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Business Email <span className="text-red-600">*</span>
            </label>
            <input
              id="partner-business-email"
              name="business_email"
              type="email"
              autoComplete="email"
              required
              value={form.business_email}
              onChange={(e) => updateField("business_email", e.target.value)}
              aria-invalid={Boolean(fieldErrors.business_email)}
              aria-describedby={fieldErrors.business_email ? "err-business-email" : undefined}
              placeholder="alex@youragency.com"
              className={getInputClass(Boolean(fieldErrors.business_email))}
            />
            {fieldErrors.business_email && (
              <p id="err-business-email" className="mt-1 text-xs text-red-700">
                {fieldErrors.business_email}
              </p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="partner-phone-number"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Phone Number <span className="text-red-600">*</span>
            </label>
            <div className="flex gap-2">
              <label htmlFor="partner-phone-code" className="sr-only">
                Phone Country Code
              </label>
              <select
                id="partner-phone-code"
                name="phone_country_code"
                value={form.phone_country_code}
                onChange={(e) => updateField("phone_country_code", e.target.value)}
                aria-invalid={Boolean(fieldErrors.phone_country_code)}
                className="w-36 shrink-0 rounded-xl border border-[#E5EDF5] bg-[#F7FAFC] px-2.5 py-2.5 text-sm text-[#142238] focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
              >
                {PHONE_DIAL_CODES.map((entry) => (
                  <option key={entry.code} value={entry.code}>
                    {entry.label}
                  </option>
                ))}
              </select>

              <input
                id="partner-phone-number"
                name="phone_number"
                type="tel"
                autoComplete="tel-national"
                required
                value={form.phone_number}
                onChange={(e) => updateField("phone_number", e.target.value)}
                aria-invalid={Boolean(fieldErrors.phone_number)}
                aria-describedby={fieldErrors.phone_number ? "err-phone-number" : undefined}
                placeholder="555 234 5678"
                className={getInputClass(Boolean(fieldErrors.phone_number))}
              />
            </div>
            {(fieldErrors.phone_country_code || fieldErrors.phone_number) && (
              <p id="err-phone-number" className="mt-1 text-xs text-red-700">
                {fieldErrors.phone_number || fieldErrors.phone_country_code}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="partner-country"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Country <span className="text-red-600">*</span>
            </label>
            <select
              id="partner-country"
              name="country"
              required
              value={form.country}
              onChange={(e) => updateField("country", e.target.value)}
              aria-invalid={Boolean(fieldErrors.country)}
              aria-describedby={fieldErrors.country ? "err-country" : undefined}
              className={getInputClass(Boolean(fieldErrors.country))}
            >
              <option value="">Select country</option>
              {PARTNER_COUNTRIES.map((countryName) => (
                <option key={countryName} value={countryName}>
                  {countryName}
                </option>
              ))}
            </select>
            {fieldErrors.country && (
              <p id="err-country" className="mt-1 text-xs text-red-700">
                {fieldErrors.country}
              </p>
            )}
          </div>
        </div>
      </section>

      {/* SECTION B — BUSINESS INFORMATION */}
      <section aria-labelledby="section-business-info" className="space-y-4">
        <div className="pb-2 border-b border-[#E5EDF5]">
          <h2 id="section-business-info" className="text-base font-bold text-[#142238]">
            2. Business Information
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="partner-business-name"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Business / Agency Name <span className="text-red-600">*</span>
            </label>
            <input
              id="partner-business-name"
              name="business_name"
              type="text"
              autoComplete="organization"
              required
              value={form.business_name}
              onChange={(e) => updateField("business_name", e.target.value)}
              aria-invalid={Boolean(fieldErrors.business_name)}
              aria-describedby={fieldErrors.business_name ? "err-business-name" : undefined}
              placeholder="Northstar Web Studio"
              className={getInputClass(Boolean(fieldErrors.business_name))}
            />
            {fieldErrors.business_name && (
              <p id="err-business-name" className="mt-1 text-xs text-red-700">
                {fieldErrors.business_name}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="partner-business-type"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Business Type <span className="text-red-600">*</span>
            </label>
            <select
              id="partner-business-type"
              name="business_type"
              required
              value={form.business_type}
              onChange={(e) => updateField("business_type", e.target.value)}
              aria-invalid={Boolean(fieldErrors.business_type)}
              aria-describedby={fieldErrors.business_type ? "err-business-type" : undefined}
              className={getInputClass(Boolean(fieldErrors.business_type))}
            >
              <option value="">Select business type</option>
              {PARTNER_BUSINESS_TYPES.map((typeOption) => (
                <option key={typeOption} value={typeOption}>
                  {typeOption}
                </option>
              ))}
            </select>
            {fieldErrors.business_type && (
              <p id="err-business-type" className="mt-1 text-xs text-red-700">
                {fieldErrors.business_type}
              </p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="partner-website-url"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Website URL <span className="text-xs font-normal text-slate-500">(optional)</span>
            </label>
            <input
              id="partner-website-url"
              name="website_url"
              type="url"
              autoComplete="url"
              value={form.website_url}
              onChange={(e) => updateField("website_url", e.target.value)}
              aria-invalid={Boolean(fieldErrors.website_url)}
              aria-describedby={fieldErrors.website_url ? "err-website-url" : "hint-website-url"}
              placeholder="https://youragency.com"
              className={getInputClass(Boolean(fieldErrors.website_url))}
            />
            {fieldErrors.website_url ? (
              <p id="err-website-url" className="mt-1 text-xs text-red-700">
                {fieldErrors.website_url}
              </p>
            ) : (
              <p id="hint-website-url" className="mt-1 text-xs text-slate-600">
                Leave blank if you operate without a dedicated agency website.
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="partner-social-url"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Business Social Profile{" "}
              <span className="text-xs font-normal text-slate-500">(optional)</span>
            </label>
            <input
              id="partner-social-url"
              name="social_profile_url"
              type="url"
              value={form.social_profile_url}
              onChange={(e) => updateField("social_profile_url", e.target.value)}
              aria-invalid={Boolean(fieldErrors.social_profile_url)}
              aria-describedby={fieldErrors.social_profile_url ? "err-social-url" : undefined}
              placeholder="https://linkedin.com/company/youragency"
              className={getInputClass(Boolean(fieldErrors.social_profile_url))}
            />
            {fieldErrors.social_profile_url && (
              <p id="err-social-url" className="mt-1 text-xs text-red-700">
                {fieldErrors.social_profile_url}
              </p>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label htmlFor="partner-city" className="block text-sm font-semibold text-[#142238] mb-1.5">
              City <span className="text-red-600">*</span>
            </label>
            <input
              id="partner-city"
              name="city"
              type="text"
              autoComplete="address-level2"
              required
              value={form.city}
              onChange={(e) => updateField("city", e.target.value)}
              aria-invalid={Boolean(fieldErrors.city)}
              aria-describedby={fieldErrors.city ? "err-city" : undefined}
              placeholder="Toronto"
              className={getInputClass(Boolean(fieldErrors.city))}
            />
            {fieldErrors.city && (
              <p id="err-city" className="mt-1 text-xs text-red-700">
                {fieldErrors.city}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="partner-region"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              State / Region <span className="text-red-600">*</span>
            </label>
            <input
              id="partner-region"
              name="region"
              type="text"
              autoComplete="address-level1"
              required
              value={form.region}
              onChange={(e) => updateField("region", e.target.value)}
              aria-invalid={Boolean(fieldErrors.region)}
              aria-describedby={fieldErrors.region ? "err-region" : undefined}
              placeholder="Ontario"
              className={getInputClass(Boolean(fieldErrors.region))}
            />
            {fieldErrors.region && (
              <p id="err-region" className="mt-1 text-xs text-red-700">
                {fieldErrors.region}
              </p>
            )}
          </div>
        </div>
      </section>

      {/* SECTION C — YOUR CLIENT BASE */}
      <section aria-labelledby="section-client-base" className="space-y-4">
        <div className="pb-2 border-b border-[#E5EDF5]">
          <h2 id="section-client-base" className="text-base font-bold text-[#142238]">
            3. Your Client Base
          </h2>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label
              htmlFor="partner-client-count"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Active Client Websites <span className="text-red-600">*</span>
            </label>
            <select
              id="partner-client-count"
              name="client_website_count"
              required
              value={form.client_website_count}
              onChange={(e) => updateField("client_website_count", e.target.value)}
              aria-invalid={Boolean(fieldErrors.client_website_count)}
              aria-describedby={fieldErrors.client_website_count ? "err-client-count" : undefined}
              className={getInputClass(Boolean(fieldErrors.client_website_count))}
            >
              <option value="">Select website range</option>
              {PARTNER_CLIENT_WEBSITE_COUNTS.map((countOpt) => (
                <option key={countOpt} value={countOpt}>
                  {countOpt}
                </option>
              ))}
            </select>
            {fieldErrors.client_website_count && (
              <p id="err-client-count" className="mt-1 text-xs text-red-700">
                {fieldErrors.client_website_count}
              </p>
            )}
          </div>

          <div>
            <label
              htmlFor="partner-security-approach"
              className="block text-sm font-semibold text-[#142238] mb-1.5"
            >
              Current Website Security Approach{" "}
              <span className="text-xs font-normal text-slate-500">(optional)</span>
            </label>
            <select
              id="partner-security-approach"
              name="current_security_approach"
              value={form.current_security_approach}
              onChange={(e) => updateField("current_security_approach", e.target.value)}
              className={getInputClass(false)}
            >
              <option value="">Select current approach</option>
              {PARTNER_SECURITY_APPROACHES.map((approach) => (
                <option key={approach} value={approach}>
                  {approach}
                </option>
              ))}
            </select>
          </div>
        </div>

        <fieldset className="space-y-2">
          <legend className="text-sm font-semibold text-[#142238]">
            Primary Client Categories{" "}
            <span className="text-xs font-normal text-slate-500">(optional)</span>
          </legend>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
            {PARTNER_CLIENT_CATEGORIES.map((category) => {
              const checked = form.client_categories.includes(category);
              return (
                <label
                  key={category}
                  className={`flex items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm cursor-pointer transition-colors ${
                    checked
                      ? "bg-[#EFF7FF] border-sky-300 text-[#142238] font-medium"
                      : "bg-white border-[#E5EDF5] text-slate-700 hover:bg-[#F7FAFC]"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleMultiSelect("client_categories", category)}
                    className="h-4 w-4 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
                  />
                  <span>{category}</span>
                </label>
              );
            })}
          </div>
        </fieldset>
      </section>

      {/* SECTION D — PARTNERSHIP INTEREST */}
      <section aria-labelledby="section-partnership-interest" className="space-y-4">
        <div className="pb-2 border-b border-[#E5EDF5]">
          <h2 id="section-partnership-interest" className="text-base font-bold text-[#142238]">
            4. Partnership Interest
          </h2>
        </div>

        <fieldset
          id="partner-interests-group"
          tabIndex={-1}
          aria-describedby={fieldErrors.partnership_interests ? "err-interests" : undefined}
          className="space-y-2 focus:outline-none"
        >
          <legend className="text-sm font-semibold text-[#142238]">
            How would you like to work with SiteSecura? <span className="text-red-600">*</span>
          </legend>
          <div className="space-y-2.5 pt-1">
            {PARTNER_INTEREST_OPTIONS.map((option) => {
              const checked = form.partnership_interests.includes(option);
              return (
                <label
                  key={option}
                  className={`flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm cursor-pointer transition-colors ${
                    checked
                      ? "bg-[#EFF7FF] border-sky-300 text-[#142238] font-medium"
                      : "bg-white border-[#E5EDF5] text-slate-700 hover:bg-[#F7FAFC]"
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleMultiSelect("partnership_interests", option)}
                    className="h-4 w-4 mt-0.5 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
                  />
                  <span>{option}</span>
                </label>
              );
            })}
          </div>
          {fieldErrors.partnership_interests && (
            <p id="err-interests" className="mt-1 text-xs text-red-700">
              {fieldErrors.partnership_interests}
            </p>
          )}
        </fieldset>
      </section>

      {/* SECTION E — AGREEMENT & SUBMISSION */}
      <section aria-labelledby="section-agreement" className="space-y-4">
        <div className="pb-2 border-b border-[#E5EDF5]">
          <h2 id="section-agreement" className="text-base font-bold text-[#142238]">
            5. Confirmation &amp; Submit
          </h2>
        </div>

        <div className="space-y-3">
          <div>
            <label className="flex items-start gap-2.5 text-sm text-[#142238] cursor-pointer">
              <input
                id="partner-accuracy-checkbox"
                type="checkbox"
                checked={form.accuracy_confirmed}
                onChange={(e) => updateField("accuracy_confirmed", e.target.checked)}
                aria-invalid={Boolean(fieldErrors.accuracy_confirmed)}
                aria-describedby={fieldErrors.accuracy_confirmed ? "err-accuracy" : undefined}
                className="h-4 w-4 mt-0.5 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
              />
              <span>
                I confirm that the information provided is accurate and that submitting this
                application does not automatically approve me as a SiteSecura partner.{" "}
                <span className="text-red-600">*</span>
              </span>
            </label>
            {fieldErrors.accuracy_confirmed && (
              <p id="err-accuracy" className="mt-1 text-xs text-red-700 pl-6">
                {fieldErrors.accuracy_confirmed}
              </p>
            )}
          </div>

          <div>
            <label className="flex items-start gap-2.5 text-sm text-[#142238] cursor-pointer">
              <input
                id="partner-privacy-checkbox"
                type="checkbox"
                checked={form.privacy_acknowledged}
                onChange={(e) => updateField("privacy_acknowledged", e.target.checked)}
                aria-invalid={Boolean(fieldErrors.privacy_acknowledged)}
                aria-describedby={fieldErrors.privacy_acknowledged ? "err-privacy" : undefined}
                className="h-4 w-4 mt-0.5 rounded border-slate-300 text-sky-700 focus:ring-sky-600"
              />
              <span>
                I agree to be contacted by SiteSecura regarding this partner application, have
                reviewed the{" "}
                <Link
                  href="/partners/terms"
                  className="text-sky-700 underline underline-offset-2 hover:text-sky-800 font-semibold"
                >
                  Agency Partner Program Terms &amp; Conditions
                </Link>
                , and acknowledge the{" "}
                <Link
                  href="/privacy"
                  className="text-sky-700 underline underline-offset-2 hover:text-sky-800"
                >
                  Privacy Policy
                </Link>
                . <span className="text-red-600">*</span>
              </span>
            </label>
            {fieldErrors.privacy_acknowledged && (
              <p id="err-privacy" className="mt-1 text-xs text-red-700 pl-6">
                {fieldErrors.privacy_acknowledged}
              </p>
            )}
          </div>
        </div>

        <p className="text-xs text-slate-600 leading-relaxed">
          Partner applications are manually reviewed. Submission does not guarantee acceptance or
          commission eligibility.
        </p>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl text-sm font-bold text-white bg-sky-700 hover:bg-sky-800 disabled:opacity-65 disabled:cursor-not-allowed shadow-xs transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              <span>Submitting Application...</span>
            </>
          ) : (
            <>
              <span>Submit Partner Application</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </>
          )}
        </button>
      </section>
    </form>
  );
}
