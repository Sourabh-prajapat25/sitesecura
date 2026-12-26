import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  ShoppingCart,
  Shield,
  Lock,
  Mail,
  CheckCircle2,
  AlertTriangle,
  ArrowRight,
  ExternalLink,
  Layers,
  Sparkles,
  Globe,
  Bell,
  Eye,
  CreditCard,
  FileCheck,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, buildSocialMetadata } from "@/lib/seo";
import {
  SolutionBreadcrumb,
  SolutionHero,
  SolutionProblemSection,
  SolutionCapabilityGrid,
  SolutionWorkflow,
  SolutionAudienceSection,
  SolutionFaqAccordion,
  SolutionRelatedResources,
  SolutionFinalCta,
} from "@/components/solutions/SolutionSharedComponents";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "Website Security Solutions for E-Commerce Platforms | SiteSecura",
    description:
      "Protect customer trust and checkout confidence. Eliminate SSL browser warnings, defend against clickjacking, and ensure order emails reach inboxes.",
    path: "/solutions/ecommerce",
    preset: "default",
    absoluteTitle: true,
  });
}

const ECOMMERCE_PROBLEMS = [
  {
    title: "Checkout Abandonment from Security Warnings",
    description:
      "When an SSL certificate expires or mixed content triggers prominent browser warnings, shoppers hesitate to enter payment details and abandon checkout.",
    icon: AlertTriangle,
  },
  {
    title: "Clickjacking & Checkout Form Hijacking",
    description:
      "Without strict X-Frame-Options and Content-Security-Policy headers, malicious sites can embed your store inside invisible iframes to steal customer clicks or credentials.",
    icon: Eye,
  },
  {
    title: "Order Confirmation Emails Landing in Spam",
    description:
      "Missing or misaligned SPF, DKIM, and DMARC records cause order receipts, invoice PDFs, and tracking notifications to be blocked or sent to spam folders.",
    icon: Mail,
  },
  {
    title: "Third-Party App & Marketing Pixel Risks",
    description:
      "Modern e-commerce stores run dozens of third-party tags, marketing pixels, and review widgets that can introduce script vulnerabilities if CSP directives are absent.",
    icon: Sparkles,
  },
  {
    title: "Catastrophic Holiday Traffic Outages",
    description:
      "An unexpected SSL renewal failure during Black Friday, Cyber Monday, or promotional sales periods results in thousands of dollars in lost revenue per hour.",
    icon: Bell,
  },
  {
    title: "Domain Impersonation & Fake Store Scams",
    description:
      "Fraudsters exploit unauthenticated email domains to send fake shipping updates or refund requests, destroying brand reputation and customer loyalty.",
    icon: Globe,
  },
];

const ECOMMERCE_CAPABILITIES = [
  {
    title: "Storefront SSL/TLS & Expiration Buffer",
    description:
      "Verify modern TLS 1.2/1.3 encryption, certificate chain authenticity, and receive advance alerts 30 days before certificates expire so checkout is never interrupted.",
    badge: "Encryption",
    icon: Lock,
  },
  {
    title: "Clickjacking & Iframe Protection",
    description:
      "Validate X-Frame-Options and Content-Security-Policy frame-ancestors to ensure malicious actors cannot invisibly overlay your checkout or payment pages.",
    badge: "Storefront Defense",
    icon: Shield,
  },
  {
    title: "SPF, DKIM & DMARC Email Hygiene",
    description:
      "Ensure transactional order confirmations, password resets, and shipping notifications authenticate cleanly with Gmail, Outlook, and Yahoo inboxes.",
    badge: "Deliverability",
    icon: Mail,
  },
  {
    title: "Session & Cart Cookie Security",
    description:
      "Audit Set-Cookie headers for customer shopping carts and sessions to enforce Secure, HttpOnly, and SameSite attributes against session hijacking.",
    badge: "Cookies",
    icon: CreditCard,
  },
  {
    title: "Mixed Content Detection",
    description:
      "Identify insecure HTTP images, banners, or legacy scripts loaded across encrypted HTTPS pages that cause browsers to display broken padlock icons.",
    badge: "Asset Safety",
    icon: Layers,
  },
  {
    title: "Store Technology Fingerprint Concealment",
    description:
      "Identify exposed backend server headers and CMS version tags so opportunistic attackers cannot target known platform vulnerabilities.",
    badge: "Hardening",
    icon: FileCheck,
  },
];

const ECOMMERCE_STEPS = [
  {
    step: 1,
    title: "Scan Your Store URL",
    description:
      "Enter your primary storefront and checkout domains. SiteSecura evaluates public headers, TLS certificates, and DNS settings non-intrusively in seconds.",
  },
  {
    step: 2,
    title: "Review Store Health Score",
    description:
      "Get a clear 0–100 rating showing whether encryption, clickjacking defense, email deliverability, and cookie protections meet security standards.",
  },
  {
    step: 3,
    title: "Implement Platform Fixes",
    description:
      "Follow direct instructions for Shopify, WooCommerce, Magento, BigCommerce, or custom headless stacks to resolve flagged vulnerabilities.",
  },
  {
    step: 4,
    title: "Enable Continuous Monitoring",
    description:
      "Activate automated weekly or daily monitoring so SiteSecura alerts your team before certificate expirations or header modifications impact customers.",
  },
];

const ECOMMERCE_AUDIENCES = [
  {
    title: "Direct-to-Consumer (D2C) Brands",
    description: "Preserve customer checkout confidence and maximize conversion rates on custom storefronts.",
    icon: ShoppingCart,
  },
  {
    title: "Shopify & WooCommerce Merchants",
    description: "Ensure third-party apps and theme updates do not degrade essential security headers.",
    icon: Layers,
  },
  {
    title: "E-Commerce Web Agencies",
    description: "Audit client stores before major sales events and deliver professional white-label reports.",
    icon: Shield,
  },
  {
    title: "High-Volume Retailers",
    description: "Prevent costly downtime during peak holiday shopping surges with continuous monitoring.",
    icon: Bell,
  },
  {
    title: "B2B E-Commerce Portals",
    description: "Satisfy vendor security requirements for enterprise purchasing and invoicing portals.",
    icon: FileCheck,
  },
  {
    title: "Headless Commerce Teams",
    description: "Validate Next.js, Nuxt, or Gatsby e-commerce frontend edge headers and API gateways.",
    icon: Globe,
  },
];

const ECOMMERCE_FAQS = [
  {
    question: "Does SiteSecura replace PCI-DSS compliance certification?",
    answer:
      "No. SiteSecura is an external security posture and configuration auditor that verifies storefront TLS encryption, security headers, cookie flags, and DNS hygiene. It does not replace a formal PCI-DSS Qualified Security Assessor (QSA) audit, nor does it inspect backend credit card processing infrastructure or payment gateways.",
  },
  {
    question: "Will scanning my online store cause downtime or interrupt shoppers?",
    answer:
      "No. SiteSecura performs external, non-intrusive audits using standard HTTP requests and TLS handshakes. It does not inject malicious payloads, perform denial-of-service tests, or interact with shopping carts, ensuring 100% zero disruption to active shoppers.",
  },
  {
    question: "Why do my store's order confirmation emails end up in customers' spam folders?",
    answer:
      "In 2024, major email providers like Google and Yahoo implemented strict requirements for bulk and transactional senders: valid SPF records, DKIM signatures, and an active DMARC policy. If your e-commerce domain lacks these records, transactional order receipts and tracking emails are routinely marked as spam or rejected.",
  },
  {
    question: "Can SiteSecura audit both hosted platforms (Shopify) and self-hosted stores (WooCommerce)?",
    answer:
      "Yes. SiteSecura audits any publicly accessible web store, regardless of whether it is hosted on Shopify, BigCommerce, Magento/Adobe Commerce, WooCommerce, or a custom headless framework.",
  },
  {
    question: "How does SiteSecura protect against clickjacking on checkout pages?",
    answer:
      "Clickjacking occurs when an attacker embeds your store inside an invisible iframe on their malicious website, tricking users into clicking buttons they didn't intend to. SiteSecura checks for the X-Frame-Options: DENY/SAMEORIGIN header and Content-Security-Policy frame-ancestors directive to guarantee your store cannot be framed by unauthorized third parties.",
  },
  {
    question: "Can I show a security badge on my store footer to reassure shoppers?",
    answer:
      "Yes. Active subscribers on our Basic, Pro, and Agency plans can embed the official SiteSecura Verified trust badge on their website. Displaying verified security hygiene signals trust to hesitant first-time buyers and helps reduce cart abandonment.",
  },
];

export default function EcommerceSolutionsPage() {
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
        name: "Solutions",
        item: `${siteUrl}/solutions/ecommerce`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: "E-Commerce",
        item: `${siteUrl}/solutions/ecommerce`,
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: ECOMMERCE_FAQS.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: faq.answer,
      },
    })),
  };

  return (
    <div className="min-h-screen bg-slate-50 flex flex-col justify-between">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={faqSchema} />
      <Navbar />

      <main className="flex-1">
        {/* Breadcrumb */}
        <SolutionBreadcrumb
          items={[
            { name: "Solutions", href: "/solutions/ecommerce" },
            { name: "E-Commerce", href: "/solutions/ecommerce" },
          ]}
        />

        {/* Hero Section */}
        <SolutionHero
          eyebrow="Solutions for E-Commerce Platforms"
          eyebrowIcon={ShoppingCart}
          heading="Protect Shopper Trust and Safeguard Your Online Store"
          description="Eliminate browser security warnings, protect checkout forms from clickjacking and injection, and ensure order confirmation emails reach inboxes instead of spam folders."
          primaryCtaLabel="Scan Your Store Free"
          primaryCtaHref="/"
          secondaryCtaLabel="Explore Agency Solutions"
          secondaryCtaHref="/solutions/agencies"
          trustPills={[
            "Zero checkout disruption",
            "Continuous storefront monitoring",
            "Email deliverability protection",
            "Non-intrusive external audits",
          ]}
        >
          {/* Visual E-Commerce Trust Checklist (DEMO / SAMPLE DATA) */}
          <div className="max-w-3xl mx-auto rounded-2xl bg-white border border-slate-200 shadow-xl overflow-hidden text-left">
            <div className="px-5 py-3.5 bg-slate-900 border-b border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShoppingCart className="w-4 h-4 text-emerald-400" />
                <span className="text-xs font-semibold text-slate-200">
                  Storefront Trust Inspection — store.example.com
                </span>
              </div>
              <span className="text-[11px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-400/30">
                SAMPLE E-COMMERCE CHECKLIST
              </span>
            </div>

            <div className="p-6 space-y-4">
              <div className="flex items-center justify-between pb-4 border-b border-slate-100">
                <div>
                  <h2 className="text-base font-bold text-slate-900">E-Commerce Security Hygiene Status</h2>
                  <p className="text-xs text-slate-500">Continuous external verification for online retail</p>
                </div>
                <div className="text-right">
                  <span className="px-3 py-1 rounded-full text-xs font-extrabold bg-emerald-100 text-emerald-800">
                    Score: 96 / 100 • Excellent Posture
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs sm:text-sm">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <div>
                    <div className="font-bold text-slate-900">TLS 1.3 Checkout Encryption</div>
                    <div className="text-[11px] text-slate-500">Padlock green • Certificate valid 198 days</div>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <div>
                    <div className="font-bold text-slate-900">Clickjacking Defense</div>
                    <div className="text-[11px] text-slate-500">X-Frame-Options: SAMEORIGIN enforced</div>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <div>
                    <div className="font-bold text-slate-900">Transactional Email Alignment</div>
                    <div className="text-[11px] text-slate-500">SPF & DMARC (p=reject) active</div>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex items-center gap-3">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                  <div>
                    <div className="font-bold text-slate-900">Secure Cart Cookies</div>
                    <div className="text-[11px] text-slate-500">Secure, HttpOnly, and SameSite enabled</div>
                  </div>
                </div>
              </div>

              <div className="pt-2 flex items-center justify-between text-xs text-slate-500">
                <span>0 mixed-content vulnerabilities detected</span>
                <span className="font-semibold text-emerald-600">Checkout Safe</span>
              </div>
            </div>
          </div>
        </SolutionHero>

        {/* Disclaimer Notice */}
        <section className="py-8 bg-amber-50/60 border-b border-amber-200/80">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center sm:text-left flex flex-col sm:flex-row items-center gap-3 sm:gap-4">
            <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
            <p className="text-xs sm:text-sm text-amber-900 leading-relaxed">
              <strong>Compliance Notice:</strong> SiteSecura audits storefront infrastructure posture, external TLS/SSL configurations, security headers, cookie directives, and DNS hygiene. It does <strong>not</strong> provide PCI-DSS certification, internal penetration testing, or backend payment token database audits.
            </p>
          </div>
        </section>

        {/* Problem Section */}
        <SolutionProblemSection
          eyebrow="RETAIL VULNERABILITIES"
          heading="The Security Gaps That Drain E-Commerce Revenue"
          description="A single expired certificate or insecure header can derail customer trust, drive shopping cart abandonment, and damage brand reputation."
          problems={ECOMMERCE_PROBLEMS}
        />

        {/* Verified Capabilities */}
        <SolutionCapabilityGrid
          eyebrow="STOREFRONT SECURITY"
          heading="Essential Protection for High-Performing Online Stores"
          description="Everything you need to ensure your online storefront remains trusted, compliant, and continuously encrypted."
          capabilities={ECOMMERCE_CAPABILITIES}
        />

        {/* Workflow */}
        <SolutionWorkflow
          eyebrow="STORE AUDIT WORKFLOW"
          heading="Audit and Protect Your Store in Four Steps"
          description="Keep your checkout experience trusted and uninterrupted throughout peak retail seasons."
          steps={ECOMMERCE_STEPS}
        />

        {/* Audience Section */}
        <SolutionAudienceSection
          eyebrow="WHO WE SERVE"
          heading="Designed for E-Commerce Merchants & Agencies"
          description="Whether you run a single boutique brand or manage dozens of merchant stores."
          audiences={ECOMMERCE_AUDIENCES}
        />

        {/* Cross-Link to Agencies & Pricing */}
        <section className="py-14 sm:py-20 bg-white border-b border-slate-200">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="p-8 rounded-2xl bg-gradient-to-r from-slate-900 to-indigo-950 text-white shadow-xl flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="space-y-2 text-left">
                <span className="text-xs font-bold uppercase tracking-wider text-sky-400 bg-sky-950/80 px-3 py-1 rounded-full border border-sky-800">
                  Manage Multiple Stores?
                </span>
                <h2 className="text-2xl font-extrabold text-white">
                  Managing E-Commerce Clients as an Agency?
                </h2>
                <p className="text-sm text-slate-300 max-w-xl leading-relaxed">
                  Monitor up to 100 client merchant domains, track posture drift across Black Friday, and deliver branded white-label PDF security audits on our Agency plan ($99 /mo or ₹7,999 /mo).
                </p>
              </div>
              <div className="flex flex-col sm:flex-row gap-3 shrink-0">
                <Link
                  href="/solutions/agencies"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-md shadow-sky-600/30 transition-all"
                >
                  <span>Agency Solutions</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
                <Link
                  href="/pricing"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-all"
                >
                  <span>View All Plans</span>
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* FAQs */}
        <SolutionFaqAccordion
          eyebrow="E-COMMERCE SECURITY FAQS"
          heading="Frequently Asked Questions About Store Security"
          faqs={ECOMMERCE_FAQS}
        />

        {/* Related Tools, Features & Guides */}
        <SolutionRelatedResources
          heading="Essential Security Tools & Guides for Online Stores"
          description="Verify your checkout encryption, cookie session flags, and transactional email domain protection."
          items={[
            {
              category: "Tool",
              title: "SSL Certificate & Chain Checker",
              description: "Confirm your checkout domain serves a complete certificate chain without expiration risk.",
              href: "/tools/ssl-checker",
            },
            {
              category: "Tool",
              title: "HTTP Security Headers Checker",
              description: "Inspect HSTS, clickjacking framing protections, and browser defenses across storefront URLs.",
              href: "/tools/security-headers-checker",
            },
            {
              category: "Tool",
              title: "Email Security Checker (SPF & DMARC)",
              description: "Protect order confirmations and receipts from domain impersonation.",
              href: "/tools/email-security-checker",
            },
            {
              category: "Feature",
              title: "SiteSecura Verified Security Badge",
              description: "Reinforce shopper trust in footers and checkout flows with live verification.",
              href: "/features/verified-badge",
            },
            {
              category: "Feature",
              title: "Automated Email Alerts",
              description: "Get alerted early before expiring certificates disrupt store conversions.",
              href: "/features/email-alerts",
            },
            {
              category: "Guide",
              title: "Securing Session Cookies: HttpOnly & SameSite",
              description: "Harden shopping cart and customer session cookies against interception and CSRF.",
              href: "/blog/how-to-secure-session-cookies-httponly-secure-samesite",
            },
          ]}
        />

        {/* Final CTA */}
        <SolutionFinalCta
          heading="Scan Your Online Storefront Now"
          description="Verify your store's SSL certificate, clickjacking defenses, and email authentication in less than 15 seconds."
          buttonLabel="Run Free Store Audit"
          buttonHref="/"
          secondaryLabel="Explore Plans & Pricing"
          secondaryHref="/pricing"
        />
      </main>

      <Footer />
    </div>
  );
}
