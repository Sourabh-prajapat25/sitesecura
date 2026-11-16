import {
  CANONICAL_ORIGIN,
  buildSitemapIndexXml,
  createXmlResponse,
  SitemapIndexEntry,
} from "@/lib/sitemap-utils";

export const dynamic = "force-static";

/**
 * Sitemap Index Handler (/sitemap.xml)
 * Returns a Google-compliant XML sitemap index referencing all active child sitemaps.
 * Omitted categories:
 * - guides (integrated inside docs and blog; avoiding duplicate canonical indexation)
 */
export async function GET() {
  const childSitemaps: SitemapIndexEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-static.xml`,
    },
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-tools.xml`,
    },
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-docs.xml`,
    },
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-blog.xml`,
    },
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-resources.xml`,
    },
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-solutions.xml`,
    },
    {
      loc: `${CANONICAL_ORIGIN}/sitemap-features.xml`,
    },
  ];

  const xml = buildSitemapIndexXml(childSitemaps);
  return createXmlResponse(xml, 86400);
}
