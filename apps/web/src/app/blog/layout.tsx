import type { Metadata } from "next";
import { buildSocialMetadata } from "@/lib/seo";

const blogLayoutMetadata = buildSocialMetadata({
  title: "Website Security Blog & Practical Guides",
  description:
    "Practical website security guides, SSL and HTTPS explanations, HTTP security header tutorials, and DNS and email security advice from SiteSecura.",
  path: "/blog",
  preset: "blog",
  ogTitle: "Website Security Blog & Practical Guides | SiteSecura",
  robots: {
    index: true,
    follow: true,
  },
});

export const metadata: Metadata = {
  ...blogLayoutMetadata,
  title: {
    default: "Website Security Blog & Practical Guides | SiteSecura",
    template: "%s | SiteSecura",
  },
};

export default function BlogLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return children;
}
