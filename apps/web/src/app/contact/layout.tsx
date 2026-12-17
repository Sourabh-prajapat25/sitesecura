import type { Metadata } from "next";
import { getSiteUrl, buildSocialMetadata } from "@/lib/seo";
import { JsonLd } from "@/components/JsonLd";

export const metadata: Metadata = buildSocialMetadata({
  title: "Contact SiteSecura | Get in Touch With Our Team",
  description:
    "Contact SiteSecura for product questions, technical support, agency enquiries and business collaborations. SiteSecura is based in Indore, Madhya Pradesh, India.",
  path: "/contact",
  preset: "default",
  absoluteTitle: true,
  twitterDescription:
    "Contact SiteSecura for product questions, technical support, agency enquiries and business collaborations.",
  keywords: [
    "Contact SiteSecura",
    "SiteSecura contact",
    "Website security support",
    "SiteSecura support",
    "Website security platform enquiries",
  ],
});

export default function ContactLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const siteUrl = getSiteUrl();

  const contactSchema = {
    "@context": "https://schema.org",
    "@type": "ContactPage",
    name: "Contact SiteSecura",
    url: `${siteUrl}/contact`,
    description:
      "Contact SiteSecura for product questions, technical support, agency enquiries and business collaborations.",
    mainEntity: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
      email: "support@sitesecura.com",
      address: {
        "@type": "PostalAddress",
        addressLocality: "Indore",
        addressRegion: "Madhya Pradesh",
        addressCountry: "IN",
      },
      contactPoint: [
        {
          "@type": "ContactPoint",
          contactType: "customer support",
          email: "support@sitesecura.com",
          url: `${siteUrl}/contact`,
        },
        {
          "@type": "ContactPoint",
          contactType: "security reporting",
          email: "security@sitesecura.com",
          url: `${siteUrl}/responsible-disclosure`,
        },
        {
          "@type": "ContactPoint",
          contactType: "legal inquiries",
          email: "legal@sitesecura.com",
          url: `${siteUrl}/privacy`,
        },
      ],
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
        name: "Contact Us",
        item: `${siteUrl}/contact`,
      },
    ],
  };

  return (
    <>
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={contactSchema} />
      {children}
    </>
  );
}
