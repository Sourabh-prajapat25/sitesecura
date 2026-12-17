import React from "react";
import type { Metadata } from "next";
import Link from "next/link";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { getSiteUrl, stripMarkdown, buildSocialMetadata, SOCIAL_OG_IMAGES } from "@/lib/seo";
import { PRICING_PLANS } from "@/lib/constants";
import { FeaturesLandingHero } from "@/components/features/FeaturesLandingHero";
import { CoreSecurityCapabilitiesSection } from "@/components/features/CoreSecurityCapabilitiesSection";
import { FeaturesWorkflowSection } from "@/components/features/FeaturesWorkflowSection";
import { FeaturesCapabilitiesShowcase } from "@/components/features/FeaturesCapabilitiesShowcase";
import { FeaturesDashboardShowcase } from "@/components/features/FeaturesDashboardShowcase";
import { WhySiteSecuraSection } from "@/components/features/WhySiteSecuraSection";
import { AudienceSection } from "@/components/home/AudienceSection";
import { FeaturesDirectorySection } from "@/components/features/FeaturesDirectorySection";
import { FeaturesPlanSnapshot } from "@/components/features/FeaturesPlanSnapshot";
import { FeaturesFaqAccordion } from "@/components/features/FeaturesFaqAccordion";
import { FEATURES_PAGE_FAQS } from "@/components/features/faqData";
import { FeaturesFinalCTA } from "@/components/features/FeaturesFinalCTA";

export function generateMetadata(): Metadata {
  return buildSocialMetadata({
    title: "Website Security Scanner Features & Capabilities | SiteSecura",
    description:
      "Explore SiteSecura website security features, including SSL/TLS checks, security headers, DNS and SPF/DMARC analysis, security scoring, scheduled monitoring, and PDF reports.",
    path: "/features",
    preset: "pricing",
    absoluteTitle: true,
    imageAlt: "SiteSecura Website Security Platform Features",
  });
}

export default function FeaturesPage() {
  const siteUrl = getSiteUrl();

  const breadcrumbsSchema = {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      {
        "@type": "ListItem",
        position: 1,
        name: "Home",
        item: `${siteUrl}/`,
      },
      {
        "@type": "ListItem",
        position: 2,
        name: "Features",
        item: `${siteUrl}/features`,
      },
    ],
  };

  const softwareAppSchema = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "SiteSecura Website Security Platform",
    applicationCategory: "SecurityApplication",
    operatingSystem: "Web",
    description:
      "Defensive website cybersecurity posture assessment, deterministic scoring, automated scheduled monitoring, and executive PDF reporting.",
    offers: {
      "@type": "AggregateOffer",
      priceCurrency: "USD",
      lowPrice: "0",
      highPrice: "990",
      offerCount: PRICING_PLANS.length.toString(),
      offers: PRICING_PLANS.map((plan) => ({
        "@type": "Offer",
        name: `${plan.name} Plan`,
        price: plan.monthlyPrice.toString(),
        priceCurrency: "USD",
        description: plan.description,
        url: `${siteUrl}/pricing`,
      })),
    },
  };

  const webPageSchema = {
    "@context": "https://schema.org",
    "@type": "WebPage",
    name: "Website Security Scanner Features & Capabilities | SiteSecura",
    description:
      "Explore SiteSecura website security features, including SSL/TLS checks, security headers, DNS and SPF/DMARC analysis, security scoring, scheduled monitoring, and PDF reports.",
    url: `${siteUrl}/features`,
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
      logo: {
        "@type": "ImageObject",
        url: `${siteUrl}${SOCIAL_OG_IMAGES.default.path}`,
      },
    },
  };

  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: FEATURES_PAGE_FAQS.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: stripMarkdown(faq.answer),
      },
    })),
  };

  return (
    <div className="flex flex-col min-h-screen bg-[#F3F7FF] text-[#0B1733] selection:bg-[#0866E9] selection:text-white">
      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={softwareAppSchema} />
      <JsonLd data={webPageSchema} />
      <JsonLd data={faqSchema} />

      <Navbar />

      <main className="flex-1">
        {/* Section 1: Premium Hero */}
        <FeaturesLandingHero />

        {/* Section 2: Core Security Capabilities (6 cards -> free tools) */}
        <CoreSecurityCapabilitiesSection />

        {/* Section 3: How SiteSecura Works (4 connected steps) */}
        <FeaturesWorkflowSection />

        {/* Section 4: In-Depth Product Capabilities (4 alternating blocks) */}
        <FeaturesCapabilitiesShowcase />

        {/* Section 5: Tabbed Product Workspace Showcase */}
        <FeaturesDashboardShowcase />

        {/* Section 6: Why SiteSecura Benefits */}
        <WhySiteSecuraSection />

        {/* Section 7: Built For Different Users (Reused Audience Section -> /solutions/*) */}
        <AudienceSection />

        {/* Section 8: Complete 14-Feature Guides Directory */}
        <FeaturesDirectorySection />

        {/* Section 9: Compact Plan Availability Snapshot */}
        <FeaturesPlanSnapshot />

        {/* Section 10: Frequently Asked Questions */}
        <section
          id="features-faq"
          aria-labelledby="features-faq-heading"
          className="py-16 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24"
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
            <div className="text-center max-w-3xl mx-auto space-y-3.5">
              <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#EAF2FF] text-[#0866E9] text-xs font-extrabold tracking-[0.06em] uppercase border border-[#DCE7F5]">
                <span>FAQ</span>
              </div>
              <h2
                id="features-faq-heading"
                className="text-3xl sm:text-4xl font-extrabold text-[#0B1733] tracking-tight"
              >
                Frequently Asked Questions
              </h2>
              <p className="text-base sm:text-lg text-[#475569]">
                Everything you need to know about SiteSecura&apos;s passive scanning engine, deterministic scoring, and monitoring capabilities.
              </p>
            </div>

            <FeaturesFaqAccordion />

            <div className="text-center pt-2 text-xs sm:text-sm text-[#475569]">
              <span>Have additional technical questions? Explore our </span>
              <Link
                href="/docs"
                className="text-[#0866E9] font-bold hover:text-[#0652BD] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
              >
                Documentation Guides
              </Link>
              <span> or browse our free </span>
              <Link
                href="/tools"
                className="text-[#0866E9] font-bold hover:text-[#0652BD] hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded"
              >
                Security Checking Tools
              </Link>
              .
            </div>
          </div>
        </section>

        {/* Section 11: Final Conversion CTA */}
        <FeaturesFinalCTA />
      </main>

      <Footer />
    </div>
  );
}
