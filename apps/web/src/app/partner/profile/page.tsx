"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowLeft,
  Building2,
  ExternalLink,
  Info,
  Loader2,
  ShieldCheck,
  UserCheck,
} from "lucide-react";
import { PartnerLayout } from "@/components/partner/PartnerLayout";
import { api } from "@/lib/api";
import type { PartnerProfileResponse } from "@/types";

function formatDate(iso?: string | null): string {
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

function safeHttpHref(raw?: string | null): string | null {
  if (!raw) return null;
  try {
    const parsed = new URL(raw.trim());
    if (parsed.protocol === "http:" || parsed.protocol === "https:") {
      return parsed.toString();
    }
    return null;
  } catch {
    return null;
  }
}

export default function PartnerProfilePage() {
  const [profile, setProfile] = useState<PartnerProfileResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadProfile = useCallback(async () => {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await api.getPartnerProfile();
      setProfile(res);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load partner profile.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadProfile();
  }, [loadProfile]);

  const websiteHref = safeHttpHref(profile?.website_url);

  return (
    <PartnerLayout>
      <div className="space-y-6">
        <div>
          <Link
            href="/partner/dashboard"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-700 hover:text-sky-900 transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Back to Partner Dashboard</span>
          </Link>
        </div>

        <div className="space-y-1">
          <h1 className="text-2xl sm:text-3xl font-bold text-[#142238] tracking-tight">
            Partner Profile
          </h1>
          <p className="text-sm text-slate-600">
            Verified business and contact information associated with your active SiteSecura Partner account.
          </p>
        </div>

        {loading ? (
          <div className="rounded-2xl bg-white border border-[#E5EDF5] p-10 flex items-center justify-center gap-3 text-sm text-slate-600 shadow-sm">
            <Loader2 className="w-5 h-5 animate-spin text-sky-700" aria-hidden="true" />
            <span>Loading partner profile...</span>
          </div>
        ) : errorMessage || !profile ? (
          <div
            role="alert"
            className="rounded-2xl bg-red-50 border border-red-200 p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4 text-sm text-red-900"
          >
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-5 h-5 text-red-700 shrink-0 mt-0.5" aria-hidden="true" />
              <p>{errorMessage || "Unable to load partner profile."}</p>
            </div>
            <button
              type="button"
              onClick={loadProfile}
              className="self-start sm:self-auto px-4 py-2 rounded-xl bg-red-700 hover:bg-red-800 text-xs font-semibold text-white"
            >
              Retry
            </button>
          </div>
        ) : (
          <>
            <div className="rounded-2xl bg-[#EFF7FF] border border-sky-200 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs sm:text-sm text-[#142238]">
              <div className="flex items-start gap-3">
                <Info className="w-4 h-4 text-sky-700 shrink-0 mt-0.5" aria-hidden="true" />
                <p className="text-slate-700">
                  Your partner identity, approved business email, and application linkage are read-only
                  and governed by your approved partner application and the{" "}
                  <Link href="/partners/terms" className="text-sky-700 underline font-semibold">
                    Agency Partner Program Terms
                  </Link>
                  .
                </p>
              </div>
              <a
                href="mailto:support@sitesecura.com"
                className="shrink-0 text-xs font-semibold text-sky-800 hover:text-sky-950 underline"
              >
                Need an update? support@sitesecura.com
              </a>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Account & Status */}
              <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-700" aria-hidden="true" />
                  <h2 className="text-base font-bold text-[#142238]">Partner Account Details</h2>
                </div>
                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                  <div>
                    <dt className="text-xs text-slate-600">Partner Reference</dt>
                    <dd className="mt-1 font-mono font-bold text-sky-800">{profile.partner_reference}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Partner Status</dt>
                    <dd className="mt-1">
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-800 border border-emerald-200 capitalize">
                        {profile.status}
                      </span>
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Activation Date</dt>
                    <dd className="mt-1 text-[#142238]">{formatDate(profile.activated_at)}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Application Reference</dt>
                    <dd className="mt-1 font-mono text-slate-700">{profile.application_reference}</dd>
                  </div>
                </dl>
              </section>

              {/* Contact Info */}
              <section className="rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <div className="flex items-center gap-2">
                  <UserCheck className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  <h2 className="text-base font-bold text-[#142238]">Primary Partner Contact</h2>
                </div>
                <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                  <div>
                    <dt className="text-xs text-slate-600">Applicant Name</dt>
                    <dd className="mt-1 font-semibold text-[#142238]">{profile.full_name}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Business Email</dt>
                    <dd className="mt-1 text-[#142238] break-all">{profile.business_email}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Phone Number</dt>
                    <dd className="mt-1 text-[#142238]">
                      {profile.phone_country_code} {profile.phone_number}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Country</dt>
                    <dd className="mt-1 text-[#142238]">{profile.country}</dd>
                  </div>
                </dl>
              </section>

              {/* Business Info */}
              <section className="lg:col-span-2 rounded-2xl bg-white border border-[#E5EDF5] p-6 shadow-sm space-y-4">
                <div className="flex items-center gap-2">
                  <Building2 className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  <h2 className="text-base font-bold text-[#142238]">Business Information</h2>
                </div>
                <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
                  <div>
                    <dt className="text-xs text-slate-600">Business Name</dt>
                    <dd className="mt-1 font-semibold text-[#142238]">{profile.business_name}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Business Type</dt>
                    <dd className="mt-1 text-[#142238]">{profile.business_type}</dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Business Location</dt>
                    <dd className="mt-1 text-[#142238]">
                      {profile.city}, {profile.region}, {profile.country}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs text-slate-600">Business Website</dt>
                    <dd className="mt-1">
                      {websiteHref ? (
                        <a
                          href={websiteHref}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-sky-700 hover:text-sky-900 underline underline-offset-2 break-all"
                        >
                          <span>{websiteHref}</span>
                          <ExternalLink className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
                        </a>
                      ) : (
                        <span className="text-slate-600">Not supplied</span>
                      )}
                    </dd>
                  </div>
                </dl>
              </section>
            </div>
          </>
        )}
      </div>
    </PartnerLayout>
  );
}
