import React from "react";
import { Metadata } from "next";
import { HelpCircle } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { PRICING_PLANS, FAQ_ITEMS } from "@/lib/constants";
import {
  getSiteUrl,
  PRODUCTION_SITE_URL,
  SOCIAL_IMAGE_HEIGHT,
  SOCIAL_IMAGE_WIDTH,
  SOCIAL_OG_IMAGES,
} from "@/lib/seo";

// Homepage Sections
import { HeroSection } from "@/components/home/HeroSection";
import { DashboardShowcase } from "@/components/home/DashboardShowcase";
import { SecurityChallengesSection } from "@/components/home/SecurityChallengesSection";
import { FindingsShowcase } from "@/components/home/FindingsShowcase";
import { AIAdvisorSection } from "@/components/home/AIAdvisorSection";
import { MonitoringShowcase } from "@/components/home/MonitoringShowcase";
import { ReportsAgencySection } from "@/components/home/ReportsAgencySection";
import { HowItWorksSection } from "@/components/home/HowItWorksSection";
import { AudienceSection } from "@/components/home/AudienceSection";
import { HomePricingSection } from "@/components/home/HomePricingSection";
import { HomeFaqAccordion } from "@/components/home/HomeFaqAccordion";
import { FinalCTASection } from "@/components/home/FinalCTASection";
import { ScrollRevealInit } from "@/components/home/ScrollRevealInit";

export const metadata: Metadata = {
  title: "Website Security Checker & Scanner | SiteSecura",
  description:
    "Check your website's SSL/TLS, HTTPS, security headers, DNS, email authentication and cookie configuration with SiteSecura. Get a clear security score and practical recommendations in 60 seconds.",
  alternates: {
    canonical: "https://sitesecura.com",
  },
  openGraph: {
    title: "Website Security Checker & Scanner | SiteSecura",
    description:
      "Check your website's SSL/TLS, HTTPS, security headers, DNS, email authentication and cookie configuration with SiteSecura. Get a clear security score and practical recommendations in 60 seconds.",
    url: "https://sitesecura.com",
    siteName: "SiteSecura",
    locale: "en_US",
    type: "website",
    images: [
      {
        url: `${PRODUCTION_SITE_URL}${SOCIAL_OG_IMAGES.default.path}`,
        width: SOCIAL_IMAGE_WIDTH,
        height: SOCIAL_IMAGE_HEIGHT,
        alt: SOCIAL_OG_IMAGES.default.alt,
        type: "image/png",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "Website Security Checker & Scanner | SiteSecura",
    description:
      "Check your website's SSL/TLS, HTTPS, security headers, DNS, email authentication and cookie configuration with SiteSecura. Get a clear security score and actionable fixes.",
    images: [`${PRODUCTION_SITE_URL}${SOCIAL_OG_IMAGES.default.path}`],
  },
};

export default function HomePage() {
  const siteUrl = getSiteUrl();

  // Structured Data Schemas
  const organizationSchema = {
    "@context": "https://schema.org",
    "@type": "Organization",
    name: "SiteSecura",
    url: siteUrl,
    logo: `${siteUrl}/android-chrome-512x512.png`,
    description:
      "Website Security Assessment, Security Monitoring and Reporting SaaS.",
    contactPoint: {
      "@type": "ContactPoint",
      email: "support@sitesecura.com",
      contactType: "customer support",
    },
  };

  const websiteSchema = {
    "@context": "https://schema.org",
    "@type": "WebSite",
    name: "SiteSecura",
    url: siteUrl,
  };

  const softwareAppSchema = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "SiteSecura Website Security Scanner",
    applicationCategory: "SecurityApplication",
    operatingSystem: "Cloud / Web",
    offers: [
      {
        "@type": "Offer",
        name: "Free Tier",
        price: "0",
        priceCurrency: "USD",
      },
      {
        "@type": "Offer",
        name: "Basic Plan",
        price: "9.00",
        priceCurrency: "USD",
      },
      {
        "@type": "Offer",
        name: "Pro Plan",
        price: "49.00",
        priceCurrency: "USD",
      },
      {
        "@type": "Offer",
        name: "Agency Plan",
        price: "99.00",
        priceCurrency: "USD",
      },
    ],
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: FAQ_ITEMS.map((item) => ({
      "@type": "Question",
      name: item.q,
      acceptedAnswer: {
        "@type": "Answer",
        text: item.a,
      },
    })),
  };

  return (
    <div className="flex flex-col min-h-screen bg-[#F5F8FC] text-slate-900 selection:bg-blue-500 selection:text-white">
      {/* Schema.org Structured Data */}
      <JsonLd data={organizationSchema} />
      <JsonLd data={websiteSchema} />
      <JsonLd data={softwareAppSchema} />
      <JsonLd data={faqSchema} />

      {/* Progressive Scroll Reveal Observer */}
      <ScrollRevealInit />

      {/* Global Navigation */}
      <Navbar />

      <main className="flex-1">
        {/* ============================================================== */}
        {/* 01. HERO SECTION & COMPACT SCANNER */}
        {/* ============================================================== */}
        <HeroSection />

        {/* ============================================================== */}
        {/* 02. PROMINENT DASHBOARD SHOWCASE (PRODUCT PREVIEW) */}
        {/* ============================================================== */}
        <DashboardShowcase />

        {/* ============================================================== */}
        {/* 03. WEBSITE SECURITY CHALLENGES */}
        {/* ============================================================== */}
        <SecurityChallengesSection />

        {/* ============================================================== */}
        {/* 04. FINDINGS & REMEDIATION (SAMPLE DIRECTIVES) */}
        {/* ============================================================== */}
        <FindingsShowcase />

        {/* ============================================================== */}
        {/* 05. AI SECURITY ADVISOR (AUTHORIZED CAPABILITIES) */}
        {/* ============================================================== */}
        <AIAdvisorSection />

        {/* ============================================================== */}
        {/* 06. CONTINUOUS MONITORING & DRIFT DETECTION */}
        {/* ============================================================== */}
        <MonitoringShowcase />

        {/* ============================================================== */}
        {/* 07. REPORTS & AGENCY MANAGEMENT */}
        {/* ============================================================== */}
        <ReportsAgencySection />

        {/* ============================================================== */}
        {/* 08. HOW IT WORKS (4-STEP WORKFLOW) */}
        {/* ============================================================== */}
        <HowItWorksSection />

        {/* ============================================================== */}
        {/* 09. WHO SITESECURA IS BUILT FOR */}
        {/* ============================================================== */}
        <AudienceSection />

        {/* ============================================================== */}
        {/* 10. SIMPLE, TRANSPARENT PRICING */}
        {/* ============================================================== */}
        <HomePricingSection />

        {/* ============================================================== */}
        {/* 11. FREQUENTLY ASKED QUESTIONS */}
        {/* ============================================================== */}
        <section
          id="faq"
          aria-labelledby="faq-heading"
          className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-[#F5F8FF] border-b border-[#DCE7F5] scroll-mt-24"
        >
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center space-y-4 mb-10 sm:mb-14">
              <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-white text-[#0866E9] text-xs font-bold border border-[#DCE7F5] shadow-2xs">
                <HelpCircle className="w-3.5 h-3.5 text-[#0866E9]" aria-hidden="true" />
                <span>Frequently Asked Questions</span>
              </div>
              <h2
                id="faq-heading"
                className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
              >
                Clear Answers to Common Questions
              </h2>
              <p className="text-[#475569] text-base sm:text-lg leading-relaxed max-w-2xl mx-auto">
                Everything you need to know about our passive scanner, deterministic scoring methodology, and continuous monitoring service.
              </p>
            </div>

            <HomeFaqAccordion items={FAQ_ITEMS} />
          </div>
        </section>

        {/* ============================================================== */}
        {/* 14. SECTION 12: FINAL CONVERSION CTA */}
        {/* ============================================================== */}
        <FinalCTASection />
      </main>

      {/* Global Footer */}
      <Footer />
    </div>
  );
}
