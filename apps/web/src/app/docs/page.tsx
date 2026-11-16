import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  Lock,
  Globe,
  FileCode,
  Activity,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  BookOpen,
  Terminal,
  HelpCircle,
  Sparkles,
  Layers,
  FileText,
  Sliders,
  ExternalLink,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { DocsClient } from "@/components/docs/DocsClient";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl } from "@/lib/seo";

export function generateMetadata(): Metadata {
  const siteUrl = getSiteUrl();
  const title = "SiteSecura Documentation | Website Security Guides & Architecture";
  const description =
    "Technical documentation for SiteSecura website security platform. Learn how passive perimeter scanning, scoring algorithms, and automated monitoring operate.";
  const canonical = `${siteUrl}/docs`;

  return {
    title: {
      absolute: title,
    },
    description,
    alternates: {
      canonical,
    },
    openGraph: {
      title,
      description,
      url: canonical,
      siteName: "SiteSecura",
      locale: "en_US",
      type: "website",
    },
    twitter: {
      card: "summary_large_image",
      title,
      description,
    },
  };
}

const DOCS_FAQS = [
  {
    question: "How does SiteSecura's passive perimeter audit differ from dynamic penetration testing?",
    answer: "SiteSecura inspects publicly advertised HTTP headers, TLS handshake negotiation, public DNS records, and publicly exposed policy files. It does not perform invasive authentication cracking, SQL injection fuzzing, or network denial-of-service tests, ensuring zero operational risk to client websites.",
  },
  {
    question: "How often should website security scans be executed?",
    answer: "For production websites, weekly or daily automated audits are recommended to detect configuration drift, upcoming SSL/TLS certificate expirations (within 30 days), and unintended security header removals following server deployments.",
  },
  {
    question: "Can I generate white-label PDF reports from documentation findings?",
    answer: "Yes. Subscribers on the Agency plan can configure custom white-label branding (logo, brand colors, custom footer disclaimer) to deliver professional executive PDF reports to their clients directly from scan outputs.",
  },
];

export default function DocsPage() {
  const siteUrl = getSiteUrl();

  const breadcrumbsSchema = {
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
        name: "Documentation",
        item: `${siteUrl}/docs`,
      },
    ],
  };

  const webPageSchema = {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: "SiteSecura Documentation",
    description:
      "Learn how to assess website security, understand scan results, and configure SiteSecura's defensive security tools.",
    url: `${siteUrl}/docs`,
    isPartOf: {
      "@type": "WebSite",
      name: "SiteSecura",
      url: siteUrl,
    },
    inLanguage: "en-US",
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: DOCS_FAQS.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: faq.answer,
      },
    })),
  };

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC]">
      {/* Global Header */}
      <Navbar />

      {/* Structured Data */}
      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={webPageSchema} />
      <JsonLd data={faqSchema} />

      {/* Interactive Documentation Portal (Hero, Search, Category Cards) */}
      <main className="flex-1">
        <DocsClient />

        {/* FACTUAL EDITORIAL KNOWLEDGE BASE: ARCHITECTURE & METHODOLOGY */}
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-16 space-y-16">
          {/* SECTION 1: Getting Started Guide */}
          <section className="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200/90 shadow-xs space-y-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-600 bg-sky-50 px-2.5 py-1 rounded-full">
                <Sparkles className="w-3.5 h-3.5" />
                <span>Foundational Onboarding</span>
              </div>
              <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                Getting Started with SiteSecura
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed max-w-3xl">
                SiteSecura evaluates the defensive posture of public-facing web perimeters. Follow these four foundational steps to run your initial scan, interpret the results, and configure automated monitoring.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-4 gap-6 pt-2">
              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 space-y-2.5">
                <span className="w-8 h-8 rounded-xl bg-sky-600 text-white font-bold text-xs flex items-center justify-center">
                  1
                </span>
                <h3 className="font-bold text-sm text-slate-900">Run Your First Scan</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Enter your target hostname into the scanner input. SiteSecura queries ports 80 and 443 with passive diagnostic probes.
                </p>
                <Link
                  href="/docs/getting-started/first-security-scan"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700 pt-1"
                >
                  <span>First scan tutorial</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 space-y-2.5">
                <span className="w-8 h-8 rounded-xl bg-sky-600 text-white font-bold text-xs flex items-center justify-center">
                  2
                </span>
                <h3 className="font-bold text-sm text-slate-900">Understand Scoring</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Every scan starts at 100 points. Verified deficiencies apply deterministic severity deductions (Critical, High, Medium, Low).
                </p>
                <Link
                  href="/docs/getting-started/understanding-security-scores"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700 pt-1"
                >
                  <span>Scoring algorithm</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 space-y-2.5">
                <span className="w-8 h-8 rounded-xl bg-sky-600 text-white font-bold text-xs flex items-center justify-center">
                  3
                </span>
                <h3 className="font-bold text-sm text-slate-900">Verify Ownership</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Add custom domain targets to your dashboard via DNS TXT token or HTML meta-tag verification to enable continuous audits.
                </p>
                <Link
                  href="/docs/getting-started/adding-and-verifying-domains"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700 pt-1"
                >
                  <span>Verification guide</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 space-y-2.5">
                <span className="w-8 h-8 rounded-xl bg-sky-600 text-white font-bold text-xs flex items-center justify-center">
                  4
                </span>
                <h3 className="font-bold text-sm text-slate-900">Enable Monitoring</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Configure automated recurring audits and receive immediate email notifications whenever configuration regressions occur.
                </p>
                <Link
                  href="/docs/monitoring/scheduled-scans-and-alerts"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700 pt-1"
                >
                  <span>Alert schedules</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
            </div>
          </section>

          {/* SECTION 2: How the Scanner Works & Audit Modules */}
          <section className="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200/90 shadow-xs space-y-8">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-600 bg-sky-50 px-2.5 py-1 rounded-full">
                <Layers className="w-3.5 h-3.5" />
                <span>Scanner Architecture</span>
              </div>
              <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                How the SiteSecura Scanner Works
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed max-w-3xl">
                When you initiate a scan, our distributed inspection engine dispatches four parallel defensive audit modules to analyze the target hostname. Each module operates independently and verifies compliance against established cryptographic and web standards.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div className="p-6 rounded-2xl border border-slate-200/80 hover:border-sky-300 transition-colors space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center border border-sky-100">
                    <Lock className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-sm text-slate-900">Module 1: SSL/TLS Handshake Inspection</h3>
                    <span className="text-[11px] text-slate-500 font-medium">Transport Layer Security</span>
                  </div>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Negotiates cryptographic handshakes, inspects the trust chain back to a recognized Root Certificate Authority (CA), calculates days until certificate expiration, and validates Subject Alternative Names (SANs).
                </p>
                <Link
                  href="/docs/security-checks/ssl-tls-certificates"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
                >
                  <span>Read SSL/TLS documentation</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="p-6 rounded-2xl border border-slate-200/80 hover:border-sky-300 transition-colors space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center border border-sky-100">
                    <FileCode className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-sm text-slate-900">Module 2: Defensive HTTP Response Headers</h3>
                    <span className="text-[11px] text-slate-500 font-medium">Browser Enforcement Directives</span>
                  </div>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Evaluates mandatory hardening headers: Strict-Transport-Security (HSTS), Content-Security-Policy (CSP), X-Frame-Options (clickjacking), X-Content-Type-Options (MIME-sniffing), and Referrer-Policy.
                </p>
                <Link
                  href="/docs/security-checks/http-security-headers"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
                >
                  <span>Read headers documentation</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="p-6 rounded-2xl border border-slate-200/80 hover:border-sky-300 transition-colors space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center border border-sky-100">
                    <Globe className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-sm text-slate-900">Module 3: DNS &amp; Email Authentication</h3>
                    <span className="text-[11px] text-slate-500 font-medium">Domain Spoofing &amp; Records</span>
                  </div>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Performs authoritative DNS queries to inspect SPF records, verify strict DMARC rejection policies, check MX records, and validate Certification Authority Authorization (CAA) issuance rules.
                </p>
                <Link
                  href="/docs/security-checks/dns-and-email-security"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
                >
                  <span>Read email security documentation</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="p-6 rounded-2xl border border-slate-200/80 hover:border-sky-300 transition-colors space-y-3">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center border border-sky-100">
                    <Activity className="w-5 h-5" />
                  </div>
                  <div>
                    <h3 className="font-bold text-sm text-slate-900">Module 4: HTTP Transport &amp; Redirect Routing</h3>
                    <span className="text-[11px] text-slate-500 font-medium">Cleartext &amp; Downgrades</span>
                  </div>
                </div>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Tests port 80 cleartext behavior to confirm permanent 301/308 redirection to HTTPS, checks intermediate hops for unencrypted downgrade windows, and verifies cookie security flags (Secure, HttpOnly, SameSite).
                </p>
                <Link
                  href="/docs/security-checks/cookie-security-flags"
                  className="inline-flex items-center gap-1 text-xs font-bold text-sky-600 hover:text-sky-700"
                >
                  <span>Read cookie security documentation</span>
                  <ArrowRight className="w-3 h-3" />
                </Link>
              </div>
            </div>
          </section>

          {/* SECTION 3: Interpreting Scores and Severity Tiers */}
          <section className="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200/90 shadow-xs space-y-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-600 bg-sky-50 px-2.5 py-1 rounded-full">
                <Sliders className="w-3.5 h-3.5" />
                <span>Deterministic Scoring Model</span>
              </div>
              <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                How to Interpret Security Scores &amp; Severity Levels
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed max-w-3xl">
                SiteSecura uses a deterministic deduction model. Every scanned website starts at a baseline of 100 points. Penalties are deducted based on verified perimeter risks:
              </p>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border border-slate-200 rounded-xl overflow-hidden">
                <thead className="bg-slate-50 border-b border-slate-200 font-bold text-slate-700">
                  <tr>
                    <th className="p-3.5">Severity Level</th>
                    <th className="p-3.5">Point Deduction</th>
                    <th className="p-3.5">Typical Security Finding</th>
                    <th className="p-3.5">Remediation Priority</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 text-slate-600">
                  <tr>
                    <td className="p-3.5 font-bold text-rose-600">Critical</td>
                    <td className="p-3.5 font-bold">-30 points</td>
                    <td className="p-3.5">Expired SSL certificate, cleartext HTTP on port 80 without HTTPS redirect, self-signed certificate.</td>
                    <td className="p-3.5">Immediate (within 24 hours)</td>
                  </tr>
                  <tr>
                    <td className="p-3.5 font-bold text-amber-600">High</td>
                    <td className="p-3.5 font-bold">-15 points</td>
                    <td className="p-3.5">Missing HSTS header, missing Content-Security-Policy (CSP), absent DMARC record, legacy TLS 1.0/1.1 enabled.</td>
                    <td className="p-3.5">High priority (within 7 days)</td>
                  </tr>
                  <tr>
                    <td className="p-3.5 font-bold text-yellow-600">Medium</td>
                    <td className="p-3.5 font-bold">-5 points</td>
                    <td className="p-3.5">Missing X-Frame-Options (clickjacking), missing X-Content-Type-Options (nosniff), permissive DMARC (p=none).</td>
                    <td className="p-3.5">Sprint task (within 30 days)</td>
                  </tr>
                  <tr>
                    <td className="p-3.5 font-bold text-blue-600">Low</td>
                    <td className="p-3.5 font-bold">-2 points</td>
                    <td className="p-3.5">Suboptimal Referrer-Policy, missing CAA DNS record, certificate expiring within 30 days.</td>
                    <td className="p-3.5">Hardening best practice</td>
                  </tr>
                  <tr>
                    <td className="p-3.5 font-bold text-slate-500">Informational</td>
                    <td className="p-3.5 font-bold">0 points</td>
                    <td className="p-3.5">Server software header disclosure, modern TLS 1.3 supported, valid SPF record detected.</td>
                    <td className="p-3.5">Informational note</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="pt-2 flex items-center justify-between">
              <span className="text-xs text-slate-500">
                Minimum score floor is 0. Maximum possible score is 100 (Grade A+).
              </span>
              <Link
                href="/docs/getting-started/understanding-security-scores"
                className="text-xs font-bold text-sky-600 hover:text-sky-700 inline-flex items-center gap-1"
              >
                <span>Read detailed scoring breakdown</span>
                <ArrowRight className="w-3 h-3" />
              </Link>
            </div>
          </section>

          {/* SECTION 4: Interactive Tools & Generators */}
          <section className="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200/90 shadow-xs space-y-6">
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-600 bg-sky-50 px-2.5 py-1 rounded-full">
                <Terminal className="w-3.5 h-3.5" />
                <span>Interactive Utilities</span>
              </div>
              <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                Security Configuration Generators &amp; Diagnostic Tools
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed max-w-3xl">
                Use our interactive tools to generate hardened web server configurations or perform isolated diagnostic checks:
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4 text-xs">
              <Link
                href="/docs/tools/security-config-generator"
                className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 hover:border-sky-300 hover:bg-sky-50/20 transition-all space-y-2 group"
              >
                <div className="flex items-center justify-between">
                  <div className="w-8 h-8 rounded-lg bg-sky-100 text-sky-700 flex items-center justify-center font-bold">
                    <FileCode className="w-4 h-4" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-sky-600 group-hover:translate-x-1 transition-all" />
                </div>
                <h3 className="font-bold text-sm text-slate-900 group-hover:text-sky-600 transition-colors">
                  Security Config Generator
                </h3>
                <p className="text-slate-600">
                  Generate copy-paste response header configurations for Nginx, Apache, Cloudflare, and Caddy.
                </p>
              </Link>

              <Link
                href="/tools/website-security-checker"
                className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 hover:border-sky-300 hover:bg-sky-50/20 transition-all space-y-2 group"
              >
                <div className="flex items-center justify-between">
                  <div className="w-8 h-8 rounded-lg bg-sky-100 text-sky-700 flex items-center justify-center font-bold">
                    <Shield className="w-4 h-4" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-sky-600 group-hover:translate-x-1 transition-all" />
                </div>
                <h3 className="font-bold text-sm text-slate-900 group-hover:text-sky-600 transition-colors">
                  Website Security Checker
                </h3>
                <p className="text-slate-600">
                  Run a live full-perimeter audit on any target hostname to inspect encryption, headers, and DNS.
                </p>
              </Link>

              <Link
                href="/tools"
                className="p-5 rounded-2xl bg-slate-50 border border-slate-200/70 hover:border-sky-300 hover:bg-sky-50/20 transition-all space-y-2 group"
              >
                <div className="flex items-center justify-between">
                  <div className="w-8 h-8 rounded-lg bg-sky-100 text-sky-700 flex items-center justify-center font-bold">
                    <Layers className="w-4 h-4" />
                  </div>
                  <ArrowRight className="w-4 h-4 text-slate-400 group-hover:text-sky-600 group-hover:translate-x-1 transition-all" />
                </div>
                <h3 className="font-bold text-sm text-slate-900 group-hover:text-sky-600 transition-colors">
                  Security Tools Directory
                </h3>
                <p className="text-slate-600">
                  Explore all 9 free diagnostic utilities for SSL, DNS, CSP, and HTTP redirect verification.
                </p>
              </Link>
            </div>
          </section>

          {/* SECTION 5: Documentation FAQs */}
          <section className="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200/90 shadow-xs space-y-6">
            <div className="space-y-2">
              <h2 className="text-2xl font-extrabold text-slate-900 tracking-tight">
                Frequently Asked Technical Questions
              </h2>
              <p className="text-sm text-slate-600">
                Common questions regarding scanner methodology, operational security, and monitoring.
              </p>
            </div>

            <div className="space-y-4 pt-2">
              {DOCS_FAQS.map((faq, idx) => (
                <div key={idx} className="p-5 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-1.5">
                  <h3 className="font-bold text-sm text-slate-900 flex items-center gap-2">
                    <HelpCircle className="w-4 h-4 text-sky-600 shrink-0" />
                    <span>{faq.question}</span>
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed pl-6">
                    {faq.answer}
                  </p>
                </div>
              ))}
            </div>
          </section>
        </div>
      </main>

      {/* Global Footer */}
      <Footer />
    </div>
  );
}
