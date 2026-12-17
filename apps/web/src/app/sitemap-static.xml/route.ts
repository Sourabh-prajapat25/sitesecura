import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";

export const dynamic = "force-static";

/**
 * Static Sitemap Handler (/sitemap-static.xml)
 * Returns eligible, verified public static pages for SiteSecura.
 * Excludes private auth, dashboard, admin, and non-indexable routes.
 */
export async function GET() {
  const staticPages: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/`,
      changefreq: "daily",
      priority: 1.0,
    },
    {
      loc: `${CANONICAL_ORIGIN}/pricing`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/features`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/glossary`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/about`,
      changefreq: "monthly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/contact`,
      changefreq: "monthly",
      priority: 0.7,
    },
    {
      loc: `${CANONICAL_ORIGIN}/blog`,
      changefreq: "daily",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/security`,
      changefreq: "monthly",
      priority: 0.7,
    },
    {
      loc: `${CANONICAL_ORIGIN}/status`,
      changefreq: "hourly",
      priority: 0.6,
    },
    {
      loc: `${CANONICAL_ORIGIN}/privacy`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/terms`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/cookies`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/responsible-disclosure`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/fair-usage`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/subprocessors`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/refunds`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/service-availability`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/authorized-scanning`,
      changefreq: "monthly",
      priority: 0.5,
    },
    {
      loc: `${CANONICAL_ORIGIN}/partners`,
      changefreq: "monthly",
      priority: 0.8,
    },
  ];

  const xml = buildUrlSetXml(staticPages);
  return createXmlResponse(xml, 86400);
}
