import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  formatIsoDate,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";
import { api } from "@/lib/api";

export const revalidate = 3600; // Cache for 1 hour, revalidates on background requests

/**
 * Resources Sitemap Handler (/sitemap-resources.xml)
 * Lists the resources hub and dynamically queries published guides/resources.
 */
export async function GET() {
  const entries: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/resources`,
      changefreq: "weekly",
      priority: 0.8,
    },
  ];

  try {
    const resources = await api.getResourceSitemapItems();
    if (Array.isArray(resources)) {
      for (const res of resources) {
        if (!res || !res.slug) continue;
        const lastMod = formatIsoDate(res.updated_at || res.published_at);

        entries.push({
          loc: `${CANONICAL_ORIGIN}/resources/${res.slug}`,
          lastmod: lastMod,
          changefreq: "weekly",
          priority: 0.7,
        });
      }
    }
  } catch (err) {
    console.error("Failed to fetch resources for sitemap-resources.xml:", err);
  }

  const xml = buildUrlSetXml(entries);
  return createXmlResponse(xml, 3600);
}
