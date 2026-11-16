import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";

export const dynamic = "force-static";

/**
 * Solutions Sitemap Handler (/sitemap-solutions.xml)
 * Lists all active, standalone, public audience-focused solutions landing pages.
 */
export async function GET() {
  const solutions: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/solutions/agencies`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/solutions/developers`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/solutions/small-businesses`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/solutions/saas-startups`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/solutions/ecommerce`,
      changefreq: "weekly",
      priority: 0.8,
    },
  ];

  const xml = buildUrlSetXml(solutions);
  return createXmlResponse(xml, 86400);
}
