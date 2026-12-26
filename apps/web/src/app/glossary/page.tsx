import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { BookOpen, Shield, ArrowRight, Sparkles } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, buildSocialMetadata } from "@/lib/seo";
import { GlossaryClient } from "@/components/glossary/GlossaryClient";
import { GLOSSARY_TERMS } from "@/data/glossaryData";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "Cybersecurity Glossary: Website Security Terms | SiteSecura",
    description:
      "Understand website security and cybersecurity terminology with the SiteSecura glossary. Explore SSL, TLS, DNS, CSP, HSTS, SPF, DKIM, DMARC and more.",
    path: "/glossary",
    preset: "docs",
    absoluteTitle: true,
    keywords: [
      "Cybersecurity glossary",
      "website security terms",
      "cybersecurity definitions",
      "SSL and TLS terminology",
      "DNS security glossary",
      "HTTP security headers explained",
      "email authentication terms",
      "web security dictionary",
    ],
  });
}

export default function GlossaryPage() {
  const siteUrl = getSiteUrl();

  const breadcrumbSchema = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      {
        "@type": "ListItem",
        position: 1,
        name: "Home",
        item: siteUrl,
      },
      {
        "@type": "ListItem",
        position: 2,
        name: "Resources",
        item: `${siteUrl}/resources`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "Cybersecurity Glossary",
        item: `${siteUrl}/glossary`,
      },
    ],
  };

  const collectionSchema = {
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    name: "Cybersecurity Glossary: Website Security Terms Explained",
    description:
      "A comprehensive A–Z dictionary of website security, SSL/TLS, DNS, HTTP headers, and email authentication terminology.",
    url: `${siteUrl}/glossary`,
    isPartOf: {
      "@type": "WebSite",
      name: "SiteSecura",
      url: siteUrl,
    },
    about: {
      "@type": "Thing",
      name: "Computer Security",
    },
    numberOfItems: GLOSSARY_TERMS.length,
  };

  const definedTermSetSchema = {
    "@context": "https://schema.org",
    "@type": "DefinedTermSet",
    name: "SiteSecura Website Security & Cybersecurity Glossary",
    description:
      "Concise technical definitions covering SSL/TLS, HTTPS, HTTP security headers, DNS, email authentication (SPF, DKIM, DMARC), and cookie attributes.",
    url: `${siteUrl}/glossary`,
    hasDefinedTerm: GLOSSARY_TERMS.map((item) => ({
      "@type": "DefinedTerm",
      name: item.term,
      description: item.shortDefinition,
      url: `${siteUrl}/glossary#${item.id}`,
      inDefinedTermSet: `${siteUrl}/glossary`,
    })),
  };

  return (
    <div className="min-h-screen bg-slate-50/70 flex flex-col justify-between">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={collectionSchema} />
      <JsonLd data={definedTermSetSchema} />
      <Navbar />

      <main className="flex-1 py-12 sm:py-16 lg:py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
          {/* Breadcrumb Navigation */}
          <nav aria-label="Breadcrumb" className="text-xs text-slate-500 flex items-center gap-2">
            <Link href="/" className="hover:text-slate-800 transition-colors">
              Home
            </Link>
            <span>/</span>
            <Link href="/resources" className="hover:text-slate-800 transition-colors">
              Resources
            </Link>
            <span>/</span>
            <span className="text-slate-800 font-semibold" aria-current="page">
              Cybersecurity Glossary
            </span>
          </nav>

          {/* Hero Section */}
          <div className="space-y-4 max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-50 border border-sky-200 text-sky-700 text-xs font-bold uppercase tracking-wider">
              <BookOpen className="w-3.5 h-3.5" />
              <span>SITESECURA KNOWLEDGE CENTER</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
              Cybersecurity Glossary: Understand Website Security Terms.
            </h1>

            <p className="text-base sm:text-lg text-slate-600 leading-relaxed">
              Explore clear, practical explanations of the technical terms behind website security.
              From SSL certificates and DNS records to security headers and email authentication,
              understand what these concepts mean and why they matter to your business.
            </p>

            <div className="pt-2 flex flex-wrap items-center gap-4 text-xs font-semibold text-slate-500">
              <span className="flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-sky-600" />
                <span>{GLOSSARY_TERMS.length} Curated Technical Definitions</span>
              </span>
              <span>•</span>
              <span>8 Specialized Security Categories</span>
              <span>•</span>
              <span>Updated for Modern Web Standards</span>
            </div>
          </div>

          {/* Interactive Glossary Client (Search, Filters, A-Z, Term Cards) */}
          <GlossaryClient />

          {/* Bottom Security Scanner Callout */}
          <section className="p-8 sm:p-10 rounded-3xl bg-gradient-to-br from-slate-900 via-slate-900 to-sky-950 text-white border border-slate-800 shadow-xl flex flex-col md:flex-row items-center justify-between gap-6">
            <div className="space-y-2 text-left">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-400 bg-sky-950/80 px-3 py-1 rounded-full border border-sky-800">
                Put Knowledge Into Practice
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-white">
                Scan Your Website Against These Security Standards
              </h2>
              <p className="text-sm text-slate-300 max-w-xl leading-relaxed">
                Test your live website against the SSL/TLS, HTTP header, and email authentication standards explained in this glossary in less than 15 seconds.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row gap-3 shrink-0">
              <Link
                href="/"
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-md shadow-sky-600/30 transition-all"
              >
                <span>Run Free Security Scan</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/pricing"
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-all"
              >
                <span>Compare Plans</span>
              </Link>
            </div>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
