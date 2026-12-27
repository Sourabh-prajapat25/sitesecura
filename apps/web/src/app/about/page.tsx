import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  Shield,
  Target,
  Users,
  Zap,
  ArrowRight,
  CheckCircle2,
  Lock,
  FileCode,
  Globe,
  Mail,
  MapPin,
  Building,
  Sparkles,
  Layers,
  HeartHandshake,
  Compass,
  FileText,
  Activity,
  Briefcase,
  Code2,
  Building2,
  Rocket,
  ShoppingCart,
  ExternalLink,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, buildSocialMetadata, SOCIAL_OG_IMAGES } from "@/lib/seo";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "About SiteSecura | Website Security Made Simple",
    description:
      "Learn about SiteSecura, a website security platform based in Indore, India, helping businesses, developers, and agencies audit and monitor web security.",
    path: "/about",
    preset: "company",
    absoluteTitle: true,
    keywords: [
      "About SiteSecura",
      "SiteSecura website security",
      "Website security platform",
      "Website security assessment platform",
      "Website security monitoring",
      "SiteSecura India",
    ],
  });
}

const AUDIENCE_CARDS = [
  {
    title: "Digital Agencies",
    description: "Manage multiple client websites, monitor for configuration drift, and deliver branded white-label PDF audit reports.",
    href: "/solutions/agencies",
    icon: Briefcase,
    badge: "Agency Tier",
  },
  {
    title: "Developers & DevOps",
    description: "Validate edge response headers, prevent deployment regressions, and copy drop-in server configuration snippets.",
    href: "/solutions/developers",
    icon: Code2,
    badge: "Engineering",
  },
  {
    title: "Small Businesses",
    description: "Understand your website's security posture with clear 0–100 scores and plain-language fix instructions.",
    href: "/solutions/small-businesses",
    icon: Building2,
    badge: "Simple Fixes",
  },
  {
    title: "SaaS Startups",
    description: "Protect your attack surface across marketing, customer app, and API subdomains while preparing for enterprise reviews.",
    href: "/solutions/saas-startups",
    icon: Rocket,
    badge: "Attack Surface",
  },
  {
    title: "E-Commerce Platforms",
    description: "Eliminate checkout SSL warnings, protect customer shopping carts against clickjacking, and secure order emails.",
    href: "/solutions/ecommerce",
    icon: ShoppingCart,
    badge: "Checkout Trust",
  },
];

const PRINCIPLES = [
  {
    number: "01",
    title: "Clarity Over Complexity",
    description:
      "Cybersecurity has historically been obscured by opaque jargon and noisy dashboards. We translate complex cryptographic evidence into intuitive numerical scores and plain-language summaries so non-specialists can act with confidence.",
  },
  {
    number: "02",
    title: "Practical, Actionable Recommendations",
    description:
      "Finding an issue is only half the battle. For every identified weakness, we provide copy-pasteable server configuration directives tailored to Nginx, Apache, Caddy, Cloudflare, and Next.js.",
  },
  {
    number: "03",
    title: "Responsible & Non-Intrusive Assessment",
    description:
      "We strictly perform safe, read-only external inspections of publicly observable server responses, headers, and DNS records. We do not inject exploit payloads, attack login forms, or disrupt live customer traffic.",
  },
  {
    number: "04",
    title: "Transparency & Evidence-Based Scoring",
    description:
      "Every deduction in our 0–100 score is deterministically tied to verified cryptographic evidence. We do not inflate risks for marketing purposes or generate speculative false alarms.",
  },
  {
    number: "05",
    title: "Continuous Improvement & Adaptation",
    description:
      "Web security standards continuously evolve. We regularly update our checks against emerging W3C, RFC, and browser vendor requirements to ensure websites remain ahead of modern threats.",
  },
];

export default function AboutPage() {
  const siteUrl = getSiteUrl();

  const aboutSchema = {
    "@context": "https://schema.org",
    "@type": "AboutPage",
    name: "About SiteSecura",
    url: `${siteUrl}/about`,
    description:
      "SiteSecura helps website owners, developers and businesses understand their website security configuration through practical assessments, clear findings and actionable recommendations.",
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
      logo: `${siteUrl}${SOCIAL_OG_IMAGES.default.path}`,
      address: {
        "@type": "PostalAddress",
        addressLocality: "Indore",
        addressRegion: "Madhya Pradesh",
        addressCountry: "IN",
      },
      contactPoint: {
        "@type": "ContactPoint",
        contactType: "customer support",
        email: "support@sitesecura.com",
      },
    },
  };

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
        name: "About SiteSecura",
        item: `${siteUrl}/about`,
      },
    ],
  };

  return (
    <div className="min-h-screen bg-slate-50/70 flex flex-col justify-between selection:bg-sky-500 selection:text-white">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={aboutSchema} />
      <Navbar />

      <main className="flex-1 py-12 sm:py-16 lg:py-20">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 space-y-16 sm:space-y-24">
          {/* Breadcrumb Navigation */}
          <nav aria-label="Breadcrumb" className="text-xs text-slate-500 flex items-center gap-2">
            <Link href="/" className="hover:text-slate-800 transition-colors">
              Home
            </Link>
            <span>/</span>
            <span className="text-slate-800 font-semibold" aria-current="page">
              About SiteSecura
            </span>
          </nav>

          {/* Hero Section */}
          <div className="max-w-3xl space-y-5">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-50 border border-sky-200 text-sky-700 text-xs font-bold uppercase tracking-wider">
              <Shield className="w-3.5 h-3.5" />
              <span>ABOUT SITESECURA</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
              Making Website Security Easier to Understand.
            </h1>

            <p className="text-base sm:text-lg text-slate-600 leading-relaxed">
              SiteSecura helps website owners, developers and businesses understand their website security configuration through practical assessments, clear findings and actionable recommendations.
            </p>

            <div className="pt-3 flex flex-wrap gap-3">
              <Link
                href="/"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-white bg-sky-700 hover:bg-sky-600 shadow-md shadow-sky-600/30 transition-all"
              >
                <span>Start a Free Security Scan</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/features"
                className="inline-flex items-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-slate-700 bg-white hover:bg-slate-50 border border-slate-300 shadow-xs transition-all"
              >
                <span>Explore Our Platform</span>
              </Link>
            </div>
          </div>

          {/* Our Story Section */}
          <section className="bg-white rounded-3xl border border-slate-200 shadow-sm p-8 sm:p-12 space-y-8">
            <div className="max-w-3xl space-y-4">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-50 px-3 py-1 rounded-full border border-sky-100">
                OUR STORY &amp; PURPOSE
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                Why Website Security Configuration Matters
              </h2>
              <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
                Modern websites are built on intricate layers of cloud infrastructure, CDNs, reverse proxies, and third-party dependencies. While essential for performance, these architectures introduce critical perimeter security configurations that are easily overlooked.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8 text-sm text-slate-600 leading-relaxed pt-2 border-t border-slate-100">
              <div className="space-y-4">
                <h3 className="text-base font-bold text-slate-900">
                  The Problem with Traditional Scanners
                </h3>
                <p>
                  For years, website operators have faced two extremes: enterprise security tools that require five-figure contracts and produce overwhelming 100-page jargon-filled reports, or overly simplistic checkers that offer little actionable insight.
                </p>
                <p>
                  As a result, small business owners, agencies, and lean developer teams often struggle to determine whether their websites are truly protected against clickjacking, email impersonation, or SSL certificate expiration.
                </p>
              </div>

              <div className="space-y-4">
                <h3 className="text-base font-bold text-slate-900">
                  The SiteSecura Solution
                </h3>
                <p>
                  SiteSecura was designed to bridge this divide. We combine comprehensive, deterministic inspection of public cryptographic parameters with plain-language explanations and exact remediation commands.
                </p>
                <p>
                  By transforming raw HTTP headers, TLS cipher suites, and DNS records into understandable health scores, we empower organizations of all sizes to systematically harden their web properties without hiring a dedicated security firm.
                </p>
              </div>
            </div>
          </section>

          {/* Mission & Vision Cards */}
          <section className="grid grid-cols-1 md:grid-cols-2 gap-8">
            <div className="p-8 sm:p-10 rounded-3xl bg-gradient-to-br from-slate-900 to-slate-950 text-white border border-slate-800 shadow-xl space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-sky-500/20 text-sky-400 border border-sky-400/30 flex items-center justify-center">
                <Target className="w-6 h-6" />
              </div>
              <span className="text-xs font-bold uppercase tracking-wider text-sky-400">
                OUR MISSION
              </span>
              <h2 className="text-xl sm:text-2xl font-black text-white">
                Democratizing Security Understanding
              </h2>
              <blockquote className="text-sm sm:text-base text-slate-300 leading-relaxed border-l-2 border-sky-500 pl-4 italic">
                &ldquo;To make website security more understandable and accessible by helping people identify configuration weaknesses and take informed steps toward improvement.&rdquo;
              </blockquote>
            </div>

            <div className="p-8 sm:p-10 rounded-3xl bg-white border border-slate-200 shadow-sm space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-sky-50 text-sky-600 border border-sky-100 flex items-center justify-center">
                <Compass className="w-6 h-6" />
              </div>
              <span className="text-xs font-bold uppercase tracking-wider text-sky-700">
                OUR VISION
              </span>
              <h2 className="text-xl sm:text-2xl font-black text-slate-900">
                Every Website Secure by Default
              </h2>
              <blockquote className="text-sm sm:text-base text-slate-600 leading-relaxed border-l-2 border-sky-600 pl-4 italic">
                &ldquo;To make clear and practical website security assessments a normal part of managing every website, regardless of business size or technical expertise.&rdquo;
              </blockquote>
            </div>
          </section>

          {/* What SiteSecura Does */}
          <section className="space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-3">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-50 px-3 py-1 rounded-full border border-sky-100">
                CORE CAPABILITIES
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                What SiteSecura Does
              </h2>
              <p className="text-sm text-slate-600 leading-relaxed">
                Comprehensive, non-intrusive evaluation of your public website security configurations.
              </p>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
              <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                  <Lock className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">HTTPS & SSL/TLS Verification</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Verify modern TLS 1.2/1.3 protocol negotiation, certificate chain validity, cipher suites, and receive automated expiration warnings.
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                  <FileCode className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">HTTP Security Header Analysis</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Analyze Content-Security-Policy, HSTS, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, and Permissions-Policy.
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                  <Mail className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">DNS & Email Spoofing Defense</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Audit domain SPF syntax, DKIM keys, and DMARC enforcement policies (p=quarantine/reject) to ensure transactional email delivery.
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                  <Activity className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">Deterministic 0–100 Scoring</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Deterministic score calculated from verifiable evidence, mapped to clear Risk Levels (Excellent, Good, Medium, High Risk).
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                  <Zap className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">Continuous Automated Monitoring</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Scheduled daily or weekly background scans that alert engineering teams via email as soon as posture regressions or drift occur.
                </p>
              </div>

              <div className="p-6 rounded-2xl bg-white border border-slate-200/90 shadow-xs space-y-2.5">
                <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                  <FileText className="w-5 h-5" />
                </div>
                <h3 className="font-bold text-slate-900 text-base">Executive & White-Label PDF Reports</h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  Export multi-page vector PDF security reports, fully white-labeled with custom agency logos and hex colors on the Agency plan.
                </p>
              </div>
            </div>

            {/* Defensive Assessment Disclaimer */}
            <div className="p-5 rounded-2xl bg-amber-50/70 border border-amber-200/80 text-xs sm:text-sm text-amber-900 flex items-start gap-3">
              <Shield className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
              <div className="leading-relaxed">
                <strong>Defensive Assessment Scope:</strong> SiteSecura assesses publicly observable website security configurations, cryptographic protocols, and perimeter headers. It is designed to complement—not replace—broader application security testing, code audits (SAST/DAST), or manual penetration testing.
              </div>
            </div>
          </section>

          {/* Who We Serve Section */}
          <section className="space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-3">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-50 px-3 py-1 rounded-full border border-sky-100">
                TAILORED SOLUTIONS
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                Who We Serve
              </h2>
              <p className="text-sm text-slate-600">
                Purpose-built security workflows for diverse technical and operational requirements.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {AUDIENCE_CARDS.map((card) => {
                const Icon = card.icon;
                return (
                  <Link
                    key={card.title}
                    href={card.href}
                    className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs hover:border-sky-300 hover:shadow-md transition-all flex flex-col justify-between group"
                  >
                    <div className="space-y-3">
                      <div className="flex items-center justify-between">
                        <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center group-hover:bg-sky-600 group-hover:text-white transition-colors">
                          <Icon className="w-5 h-5" />
                        </div>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 border border-slate-200">
                          {card.badge}
                        </span>
                      </div>
                      <h3 className="font-bold text-slate-900 text-base group-hover:text-sky-600 transition-colors">
                        {card.title}
                      </h3>
                      <p className="text-xs text-slate-600 leading-relaxed">
                        {card.description}
                      </p>
                    </div>

                    <div className="pt-4 mt-2 border-t border-slate-100 flex items-center gap-1 text-xs font-bold text-sky-700 group-hover:text-sky-800">
                      <span>Explore solution</span>
                      <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-1" />
                    </div>
                  </Link>
                );
              })}
            </div>
          </section>

          {/* Guiding Principles */}
          <section className="space-y-8">
            <div className="text-center max-w-2xl mx-auto space-y-3">
              <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-50 px-3 py-1 rounded-full border border-sky-100">
                OUR CODE
              </span>
              <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900">
                Our Guiding Principles
              </h2>
              <p className="text-sm text-slate-600">
                The foundational values that guide how we engineer our product and support our users.
              </p>
            </div>

            <div className="space-y-4">
              {PRINCIPLES.map((principle) => (
                <div
                  key={principle.number}
                  className="p-6 rounded-2xl bg-white border border-slate-200 shadow-xs flex flex-col sm:flex-row items-start gap-4 sm:gap-6"
                >
                  <span className="text-xl sm:text-2xl font-black text-sky-600 shrink-0 font-mono">
                    {principle.number}
                  </span>
                  <div className="space-y-1">
                    <h3 className="font-bold text-slate-900 text-base">
                      {principle.title}
                    </h3>
                    <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                      {principle.description}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* Location & Legal Context Section */}
          <section className="p-8 sm:p-10 rounded-3xl bg-white border border-slate-200 shadow-sm flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-100 text-slate-700 text-xs font-bold">
                <MapPin className="w-3.5 h-3.5 text-sky-600" />
                <span>COMPANY LOCATION</span>
              </div>
              <h3 className="text-xl sm:text-2xl font-extrabold text-slate-900">
                Indore, Madhya Pradesh, India
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 max-w-xl leading-relaxed">
                SiteSecura is a website security platform associated with SiteSecura Pvt. Ltd., based in Indore, Madhya Pradesh, India. We build modern, defensive security tooling for web professionals worldwide.
              </p>
            </div>

            <div className="flex flex-col sm:flex-row gap-3 shrink-0">
              <Link
                href="/contact"
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl font-bold text-sm text-white bg-slate-900 hover:bg-slate-800 transition-colors"
              >
                <span>Contact Our Team</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </section>

          {/* Final Call to Action */}
          <section className="p-8 sm:p-12 rounded-3xl bg-gradient-to-br from-slate-900 via-slate-900 to-sky-950 text-white text-center space-y-6 shadow-xl border border-slate-800">
            <h2 className="text-2xl sm:text-3xl font-extrabold text-white">
              Understand Your Website Security. Take the First Step.
            </h2>
            <p className="text-sm sm:text-base text-slate-300 max-w-2xl mx-auto leading-relaxed">
              Run a free external perimeter scan in seconds to evaluate your SSL certificates, security headers, and domain authentication records.
            </p>
            <div className="flex flex-col sm:flex-row justify-center gap-3 pt-2">
              <Link
                href="/"
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-white bg-sky-700 hover:bg-sky-600 shadow-md shadow-sky-600/30 transition-all"
              >
                <span>Start Free Scan</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <Link
                href="/features"
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-all"
              >
                <span>Explore Features</span>
              </Link>
              <Link
                href="/docs/getting-started/understanding-security-scores"
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-slate-200 bg-slate-800/80 hover:bg-slate-700 border border-slate-700 transition-all"
              >
                <span>Scoring Methodology</span>
              </Link>
            </div>
          </section>
        </div>
      </main>

      <Footer />
    </div>
  );
}
