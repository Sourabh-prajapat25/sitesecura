import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  formatIsoDate,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";
import { getAllArticles } from "@/components/docs/docsArticles";

export const dynamic = "force-static";

/**
 * Documentation Sitemap Handler (/sitemap-docs.xml)
 * Lists all published technical documentation articles and interactive docs tools.
 * Uses exact lastUpdated dates from authoritative documentation source.
 */
export async function GET() {
  const articles = getAllArticles();

  const entries: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/docs`,
      changefreq: "weekly",
      priority: 0.8,
    },
    {
      loc: `${CANONICAL_ORIGIN}/docs/tools/security-config-generator`,
      changefreq: "weekly",
      priority: 0.8,
    },
    ...articles.map((art) => ({
      loc: `${CANONICAL_ORIGIN}/docs/${art.category}/${art.slug}`,
      lastmod: formatIsoDate(art.lastUpdated),
      changefreq: "weekly" as const,
      priority: 0.8,
    })),
  ];

  const xml = buildUrlSetXml(entries);
  return createXmlResponse(xml, 86400);
}
