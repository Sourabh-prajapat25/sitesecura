import type { Metadata } from "next";

import { getSiteUrl } from "@/lib/seo";

export const metadata: Metadata = {
  title: {
    absolute: "System Status & Service Health | SiteSecura",
  },
  description:
    "Check real-time operational status, scanner availability, API response health, and scheduled maintenance for SiteSecura cybersecurity services.",
  alternates: {
    canonical: `${getSiteUrl()}/status`,
  },
  openGraph: {
    title: "System Status & Service Health | SiteSecura",
    description:
      "Check real-time operational status, scanner availability, API response health, and scheduled maintenance for SiteSecura cybersecurity services.",
    url: `${getSiteUrl()}/status`,
    siteName: "SiteSecura",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "System Status & Service Health | SiteSecura",
    description:
      "Check real-time operational status, scanner availability, API response health, and scheduled maintenance for SiteSecura cybersecurity services.",
  },
};

export default function StatusLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return <>{children}</>;
}
