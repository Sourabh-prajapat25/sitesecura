import React from "react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { FeatureItem } from "@/data/featuresData";
import { FeatureHero } from "./FeatureHero";
import { FeatureProblemSolution } from "./FeatureProblemSolution";
import { FeatureHowItWorks } from "./FeatureHowItWorks";
import { FeatureBenefits } from "./FeatureBenefits";
import { FeatureTechnicalSpecs } from "./FeatureTechnicalSpecs";
import { FeaturePlanAvailability } from "./FeaturePlanAvailability";
import { FeatureFaqSection } from "./FeatureFaqSection";
import { RelatedFeaturesSection } from "./RelatedFeaturesSection";
import { FeatureFinalCta } from "./FeatureFinalCta";

interface FeaturePageLayoutProps {
  feature: FeatureItem;
  siteUrl: string;
}

export function FeaturePageLayout({ feature, siteUrl }: FeaturePageLayoutProps) {
  const canonicalUrl = `${siteUrl}${feature.route}`;

  // Breadcrumbs Schema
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
      {
        "@type": "ListItem",
        position: 3,
        name: feature.name,
        item: canonicalUrl,
      },
    ],
  };

  const { free, basic, pro } = feature.planAvailability;
  const availableTiers = [
    free !== false ? { price: "0" } : null,
    basic !== false ? { price: "9" } : null,
    pro !== false ? { price: "49" } : null,
    feature.planAvailability.agency !== false ? { price: "99" } : null,
  ].filter(Boolean) as Array<{ price: string }>;

  const lowestOfferPrice = availableTiers.length > 0 ? availableTiers[0].price : "0";
  const featureOfferCount = String(availableTiers.length || 1);

  // Software Application Feature Schema
  const softwareAppSchema = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: `SiteSecura - ${feature.name}`,
    description: feature.seoDescription,
    applicationCategory: "SecurityApplication",
    operatingSystem: "All",
    url: canonicalUrl,
    offers: {
      "@type": "AggregateOffer",
      priceCurrency: "USD",
      lowPrice: lowestOfferPrice,
      highPrice: "99",
      offerCount: featureOfferCount,
    },
  };

  // FAQ Schema
  const faqSchema = {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: feature.faqs.map((faq) => ({
      "@type": "Question",
      name: faq.question,
      acceptedAnswer: {
        "@type": "Answer",
        text: faq.answer,
      },
    })),
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col font-sans selection:bg-sky-500/30 selection:text-white">
      <JsonLd data={breadcrumbsSchema} />
      <JsonLd data={softwareAppSchema} />
      <JsonLd data={faqSchema} />

      <Navbar />

      <main className="flex-1">
        {/* 1. Hero Section */}
        <FeatureHero feature={feature} />

        {/* 2. Problem & Solution */}
        <FeatureProblemSolution
          problem={feature.problem}
          solution={feature.solution}
        />

        {/* 3. How It Works Workflow */}
        <FeatureHowItWorks
          steps={feature.howItWorks}
          headline={`How ${feature.name} Works`}
        />

        {/* 4. Core Benefits & Capabilities */}
        <FeatureBenefits benefits={feature.benefits} />

        {/* 5. Technical Specifications */}
        <FeatureTechnicalSpecs specs={feature.technicalSpecs} />

        {/* 6. Plan Availability & Entitlements */}
        <FeaturePlanAvailability
          planAvailability={feature.planAvailability}
          featureName={feature.name}
        />

        {/* 7. FAQs */}
        <FeatureFaqSection
          faqs={feature.faqs}
          featureName={feature.name}
        />

        {/* 8. Related Features & Cross-Cluster Resources */}
        <RelatedFeaturesSection
          relatedSlugs={feature.relatedFeatureSlugs}
          currentSlug={feature.slug}
        />

        {/* 9. Final High-Conversion CTA */}
        <FeatureFinalCta featureName={feature.name} />
      </main>

      <Footer />
    </div>
  );
}
