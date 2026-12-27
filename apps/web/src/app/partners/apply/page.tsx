import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { ArrowLeft, ChevronRight, Lock, ShieldCheck } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { buildSocialMetadata } from "@/lib/seo";
import "@/components/partners/partners.css";
import { PartnerApplicationForm } from "@/components/partners/PartnerApplicationForm";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "Apply to Become a SiteSecura Partner | SiteSecura",
    description:
      "Submit your agency or freelance business details to apply for the SiteSecura Agency Partner Program.",
    path: "/partners/apply",
    preset: "partners",
    absoluteTitle: true,
    robots: {
      index: false,
      follow: true,
    },
  });
}

export default function PartnerApplicationPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#F7FAFC] text-[#142238] selection:bg-sky-600 selection:text-white">
      <Navbar />

      <main className="flex-1 py-10 sm:py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          {/* Breadcrumb */}
          <nav aria-label="Breadcrumb" className="mb-8">
            <ol className="flex flex-wrap items-center gap-2 text-xs font-medium text-slate-600">
              <li>
                <Link
                  href="/"
                  className="hover:text-[#142238] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600 rounded px-1 py-0.5"
                >
                  Home
                </Link>
              </li>
              <li aria-hidden="true">
                <ChevronRight className="w-3.5 h-3.5 text-slate-400" />
              </li>
              <li>
                <Link
                  href="/partners"
                  className="hover:text-[#142238] transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-600 rounded px-1 py-0.5"
                >
                  Agency Partner Program
                </Link>
              </li>
              <li aria-hidden="true">
                <ChevronRight className="w-3.5 h-3.5 text-slate-400" />
              </li>
              <li aria-current="page" className="text-sky-700 font-semibold">
                Apply
              </li>
            </ol>
          </nav>

          {/* Two-column desktop layout: Heading/Overview Left + Real Application Form Right */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 lg:gap-12 items-start">
            {/* Left Column */}
            <aside className="lg:col-span-5 space-y-6 lg:sticky lg:top-24">
              <div className="space-y-4">
                <p className="text-xs font-bold uppercase tracking-widest text-sky-700">
                  SECURE YOUR PARTNERSHIP
                </p>

                <h1 className="text-3xl sm:text-4xl font-black text-[#142238] tracking-tight leading-[1.15]">
                  Apply to Become a SiteSecura Partner
                </h1>

                <p className="text-base text-slate-600 leading-relaxed">
                  Tell us a little about your business and how you work with websites. Our team will
                  review your application and contact you about the next steps.
                </p>
              </div>

              {/* Commission Summary Card */}
              <div className="bg-white border border-[#E5EDF5] rounded-2xl p-6 shadow-xs space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <p className="text-2xl sm:text-3xl font-black text-[#142238]">50%</p>
                    <p className="text-xs text-slate-600 mt-1">First eligible payment</p>
                  </div>
                  <div className="border-l border-[#E5EDF5] pl-4">
                    <p className="text-2xl sm:text-3xl font-black text-sky-700">20%</p>
                    <p className="text-xs text-slate-600 mt-1">
                      Subsequent eligible recurring payments
                    </p>
                  </div>
                </div>
                <p className="pt-3 border-t border-[#E5EDF5] text-xs text-slate-600 leading-relaxed">
                  Commission eligibility is subject to partner approval, verified customer
                  attribution and the{" "}
                  <Link
                    href="/partners/terms"
                    className="text-sky-700 underline underline-offset-2 font-semibold"
                  >
                    Agency Partner Program Terms &amp; Conditions
                  </Link>
                  .
                </p>
              </div>

              {/* What happens next */}
              <div className="bg-[#EFF7FF] border border-sky-200 rounded-2xl p-6 space-y-3">
                <h2 className="text-sm font-bold text-[#142238] flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-sky-700" aria-hidden="true" />
                  <span>What happens after submission</span>
                </h2>
                <ol className="space-y-2 text-sm text-[#142238] list-decimal list-inside">
                  <li>Submit your application.</li>
                  <li>Our team reviews your details.</li>
                  <li>If approved, receive instructions for joining the partner program.</li>
                </ol>
              </div>

              {/* Trust & Privacy Note */}
              <div className="flex items-start gap-2.5 text-xs text-slate-600 leading-relaxed">
                <Lock className="w-4 h-4 text-sky-700 shrink-0 mt-0.5" aria-hidden="true" />
                <p>
                  No payout credentials, bank accounts, or tax documents are collected on this form.
                  Details are used solely to review your partner application under our{" "}
                  <Link href="/privacy" className="text-sky-700 underline underline-offset-2">
                    Privacy Policy
                  </Link>
                  .
                </p>
              </div>

              <div className="pt-1">
                <Link
                  href="/partners"
                  className="inline-flex items-center gap-1.5 text-sm font-semibold text-sky-700 hover:text-sky-800 transition-colors"
                >
                  <ArrowLeft className="w-4 h-4" aria-hidden="true" />
                  <span>Back to Partner Program Overview</span>
                </Link>
              </div>
            </aside>

            {/* Right Column: Application Form */}
            <div className="lg:col-span-7">
              <PartnerApplicationForm />
            </div>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
