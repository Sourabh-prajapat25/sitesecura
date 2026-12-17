import React from "react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { FEATURES_DATA } from "@/data/featuresData";
import { FeaturePageLayout } from "@/components/features/FeaturePageLayout";
import { getSiteUrl, buildSocialMetadata } from "@/lib/seo";

const FEATURE_KEY = "client-portfolio-management";

export function generateMetadata(): Metadata {
  const feature = FEATURES_DATA[FEATURE_KEY];
  if (!feature) return {};

  return buildSocialMetadata({
    title: feature.seoTitle,
    description: feature.seoDescription,
    path: feature.route,
    preset: "pricing",
    absoluteTitle: true,
  });
}

export default function ClientPortfolioManagementPage() {
  const feature = FEATURES_DATA[FEATURE_KEY];
  if (!feature) notFound();

  const siteUrl = getSiteUrl();

  return <FeaturePageLayout feature={feature} siteUrl={siteUrl} />;
}
