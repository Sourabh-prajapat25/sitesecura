import type { Metadata } from "next";

import { JsonLd } from "@/components/JsonLd";
import { buildSocialMetadata, getSiteUrl } from "@/lib/seo";

export const metadata: Metadata = buildSocialMetadata({
  title: "System Status & Service Health | SiteSecura",
  description:
    "Check real-time operational status, scanner availability, API response health, and scheduled maintenance for SiteSecura cybersecurity services.",
  path: "/status",
  preset: "monitoring",
  absoluteTitle: true,
});

export default function StatusLayout({
  children,
}: {
  children: React.ReactNode;
}) {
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
        name: "System Status",
        item: `${siteUrl}/status`,
      },
    ],
  };

  return (
    <>
      <JsonLd data={breadcrumbSchema} />
      {children}
    </>
  );
}
