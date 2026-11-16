import React from "react";
import { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  Lock,
  Globe,
  FileCode,
  Layers,
  ArrowRight,
  CheckCircle2,
  BookOpen,
  Sparkles,
  ExternalLink,
  Cpu,
  Mail,
  FileCheck,
  Compass,
  GraduationCap,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { api } from "@/lib/api";
import { Resource, BlogPost } from "@/types";
import { getSiteUrl } from "@/lib/seo";
import { JsonLd } from "@/components/JsonLd";
import { ResourcesHero } from "@/components/resources/ResourcesHero";
import { ResourceHubClient } from "@/components/resources/ResourceHubClient";
import { ResourceFAQ } from "@/components/resources/ResourceFAQ";
import { RESOURCE_FAQS } from "@/components/resources/faqData";
import { ResourcesConversionCTA } from "@/components/resources/ResourcesConversionCTA";
import { NewsletterSignup } from "@/components/blog/NewsletterSignup";

export const revalidate = 60; // ISR cache every 60 seconds

export function generateMetadata(): Metadata {
  const siteUrl = getSiteUrl();
  const title = "Website Security Tools, Checklists & Guides | SiteSecura Resources";
  const description =
    "Explore actionable website security implementation guides, hardening checklists, and free defensive web utilities from SiteSecura.";
  const canonical = `${siteUrl}/resources`;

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

const LEARNING_PATHS = [
  {
    title: "1. Web Transport & SSL/TLS Hardening",
    description: "Master modern cryptographic parameters, eliminate insecure protocol negotiation, and configure automated certificate renewal thresholds.",
    skills: ["Validate full certificate trust chains", "Configure HSTS with preload directives", "Eliminate port 80 cleartext transmission windows"],
    primaryToolHref: "/tools/ssl-checker",
    primaryToolName: "SSL Certificate Checker",
    docHref: "/docs/security-checks/ssl-tls-certificates",
    docName: "SSL/TLS Documentation",
    icon: Lock,
  },
  {
    title: "2. Defensive Response Headers & Browser Policies",
    description: "Protect client browsers from cross-site scripting (XSS), clickjacking frame embedding, and dangerous MIME-sniffing exploits.",
    skills: ["Draft robust Content Security Policies (CSP Level 3)", "Enforce clickjacking defense with X-Frame-Options", "Mitigate MIME confusion via nosniff directives"],
    primaryToolHref: "/tools/security-headers-checker",
    primaryToolName: "Security Headers Checker",
    docHref: "/docs/security-checks/http-security-headers",
    docName: "Security Headers Guide",
    icon: FileCode,
  },
  {
    title: "3. Domain Spoofing & Email Deliverability",
    description: "Prevent unauthorized third-party mail servers from spoofing your corporate brand domain and improve legitimate mailbox delivery rates.",
    skills: ["Audit SPF record IP inclusions and syntax", "Enforce strict p=reject DMARC policies", "Validate DNS CAA records for authorized certificate issuance"],
    primaryToolHref: "/tools/email-security-checker",
    primaryToolName: "SPF & DMARC Checker",
    docHref: "/docs/security-checks/dns-and-email-security",
    docName: "DNS & Email Guide",
    icon: Mail,
  },
  {
    title: "4. Vulnerability Governance & Reporting",
    description: "Establish transparent, standardized responsible disclosure channels and deploy continuous perimeter monitoring to prevent configuration drift.",
    skills: ["Deploy RFC 9116 compliant security.txt files", "Automate weekly perimeter vulnerability scans", "Deliver executive white-label security reports to stakeholders"],
    primaryToolHref: "/tools/security-txt-validator",
    primaryToolName: "security.txt Validator",
    docHref: "/docs/monitoring/scheduled-scans-and-alerts",
    docName: "Monitoring & Alerts Guide",
    icon: FileCheck,
  },
];

export default async function ResourcesPage() {
  const siteUrl = getSiteUrl();
  let initialResources: Resource[] = [];
  let initialArticles: BlogPost[] = [];

  // Graceful data fetching for offline development or initial empty databases
  try {
    const [resourceData, blogData] = await Promise.allSettled([
      api.getResources({ page_size: 50 }),
      api.getBlogPosts({ page_size: 6 }),
    ]);

    if (resourceData.status === "fulfilled" && resourceData.value?.items) {
      initialResources = resourceData.value.items;
    }

    if (blogData.status === "fulfilled" && blogData.value?.items) {
      initialArticles = blogData.value.items;
    }
  } catch (err) {
    initialResources = [];
    initialArticles = [];
  }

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
        name: "Resources",
        item: `${siteUrl}/resources`,
      },
    ],
  };

  const collectionSchema = {
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    name: "SiteSecura Website Security Resources",
    description:
      "A comprehensive directory of website security implementation guides, checklists, verification templates, and instant security testing utilities.",
    url: `${siteUrl}/resources`,
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
    },
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: RESOURCE_FAQS.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: faq.answer,
      },
    })),
  };

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC] text-slate-900 selection:bg-sky-500 selection:text-white">
      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={collectionSchema} />
      <JsonLd data={faqSchema} />
      <Navbar />

      <main className="flex-1">
        {/* Section B: Hero */}
        <ResourcesHero />

        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-14 space-y-16">
          {/* Section C (Finder/Filters), Section D (Tools), Section E (Guides), Section F (Checklists) */}
          <ResourceHubClient
            initialResources={initialResources}
            initialArticles={initialArticles}
          />

          {/* FACTUAL SECTION: STRUCTURED SECURITY LEARNING PATHS */}
          <section className="bg-white rounded-3xl p-8 sm:p-10 border border-slate-200 shadow-xs space-y-8">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-600 bg-sky-50 px-2.5 py-1 rounded-full">
                <GraduationCap className="w-3.5 h-3.5" />
                <span>Structured Learning Paths</span>
              </div>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
                Website Security Learning Paths &amp; Practical Roadmaps
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed max-w-3xl">
                Explore our curated learning paths designed to guide engineers, systems administrators, and agencies through progressive perimeter hardening milestones. Each path connects practical theory to actionable diagnostic tools.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
              {LEARNING_PATHS.map((path, idx) => {
                const IconComponent = path.icon;
                return (
                  <div
                    key={idx}
                    className="p-6 rounded-2xl bg-slate-50 border border-slate-200/80 hover:border-sky-300 transition-all flex flex-col justify-between space-y-4"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center gap-3">
                        <div className="w-10 h-10 rounded-xl bg-sky-100 text-sky-700 flex items-center justify-center">
                          <IconComponent className="w-5 h-5" />
                        </div>
                        <h3 className="font-bold text-base text-slate-900">
                          {path.title}
                        </h3>
                      </div>

                      <p className="text-xs text-slate-600 leading-relaxed">
                        {path.description}
                      </p>

                      <div className="space-y-1.5 pt-1">
                        <span className="text-[11px] font-bold text-slate-700 uppercase tracking-wider">
                          Key Technical Skills:
                        </span>
                        <ul className="space-y-1 text-xs text-slate-600">
                          {path.skills.map((skill, sIdx) => (
                            <li key={sIdx} className="flex items-center gap-2">
                              <CheckCircle2 className="w-3.5 h-3.5 text-sky-600 shrink-0" />
                              <span>{skill}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    </div>

                    <div className="pt-4 border-t border-slate-200/70 flex items-center justify-between text-xs font-bold">
                      <Link
                        href={path.primaryToolHref}
                        className="text-sky-600 hover:text-sky-700 inline-flex items-center gap-1"
                      >
                        <span>{path.primaryToolName}</span>
                        <ArrowRight className="w-3 h-3" />
                      </Link>

                      <Link
                        href={path.docHref}
                        className="text-slate-500 hover:text-slate-800 inline-flex items-center gap-1 font-medium"
                      >
                        <span>Documentation</span>
                        <BookOpen className="w-3 h-3" />
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          {/* Section: Core Navigation Links to Glossary & Tools */}
          <section className="bg-gradient-to-r from-sky-900/5 via-slate-100 to-sky-900/5 rounded-3xl p-8 border border-slate-200 text-left space-y-4">
            <h3 className="text-lg font-bold text-slate-900">
              Need Additional Implementation Reference?
            </h3>
            <p className="text-xs sm:text-sm text-slate-600 leading-relaxed max-w-2xl">
              Explore our comprehensive <Link href="/glossary" className="text-sky-600 font-bold hover:underline">Cybersecurity Glossary</Link> with 65+ technical terms explained, browse all 9 free diagnostic testing utilities in the <Link href="/tools" className="text-sky-600 font-bold hover:underline">Security Tools Directory</Link>, or read our in-depth tutorials on the <Link href="/blog" className="text-sky-600 font-bold hover:underline">SiteSecura Blog</Link>.
            </p>
          </section>

          {/* Section H: FAQ */}
          <ResourceFAQ />

          {/* Section G: Bottom Conversion CTA */}
          <ResourcesConversionCTA />

          {/* Newsletter Signup */}
          <div className="pt-2">
            <NewsletterSignup
              source="resources_hub"
              title="Stay Ahead of Emerging Vulnerabilities"
              description="Subscribe to receive our latest security checklists, defensive hardening walkthroughs, and CVE analyses directly in your inbox."
            />
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
