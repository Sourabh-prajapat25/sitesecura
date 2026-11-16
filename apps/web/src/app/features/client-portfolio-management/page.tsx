import React from "react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { FEATURES_DATA } from "@/data/featuresData";
import { FeaturePageLayout } from "@/components/features/FeaturePageLayout";
import { getSiteUrl } from "@/lib/seo";

const FEATURE_KEY = "client-portfolio-management";

export function generateMetadata(): Metadata {
  const feature = FEATURES_DATA[FEATURE_KEY];
  if (!feature) return {};

  const siteUrl = getSiteUrl();
  const canonical = `${siteUrl}${feature.route}`;

  return {
    title: {
      absolute: feature.seoTitle,
    },
    description: feature.seoDescription,
    alternates: {
      canonical,
    },
    openGraph: {
      title: feature.seoTitle,
      description: feature.seoDescription,
      url: canonical,
      siteName: "SiteSecura",
      type: "website",
    },
    twitter: {
      card: "summary_large_image",
      title: feature.seoTitle,
      description: feature.seoDescription,
    },
  };
}

export default function ClientPortfolioManagementPage() {
  const feature = FEATURES_DATA[FEATURE_KEY];
  if (!feature) notFound();

  const siteUrl = getSiteUrl();

  return <FeaturePageLayout feature={feature} siteUrl={siteUrl} />;
}
