import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";

export const dynamic = "force-static";

/**
 * Features Sitemap Handler (/sitemap-features.xml)
 * Lists all active, standalone, public feature detail landing pages.
 */
export async function GET() {
  const features: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/features/automated-monitoring`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/email-alerts`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/change-notifications`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/security-health-timeline`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/scan-comparison`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/pdf-security-reports`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/verified-badge`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/white-label-branding`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/ai-security-advisor`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/monthly-security-digest`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/bulk-website-import`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/bulk-csv-export`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/client-portfolio-management`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features/agency-support`,
      changefreq: "weekly",
      priority: 0.8,
    },
  ];

  const xml = buildUrlSetXml(features);
  return createXmlResponse(xml, 86400);
}
