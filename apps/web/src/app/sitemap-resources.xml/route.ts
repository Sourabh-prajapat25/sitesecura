import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  formatIsoDate,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";
import { api } from "@/lib/api";

export const dynamic = "force-dynamic";

/**
 * Resources Sitemap Handler (/sitemap-resources.xml)
 * Lists the resources hub and dynamically queries published guides/resources
 * with cache: "no-store" so Docker builds without a running API never freeze an empty snapshot.
 */
export async function GET() {
  const entries: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/resources`,
      changefreq: "weekly",
      priority: 0.8,
    },
  ];
  let apiFailed = false;

  try {
    const resources = await api.getResourceSitemapItems({ cache: "no-store" }, true);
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
    apiFailed = true;
    console.error("Failed to fetch resources for sitemap-resources.xml:", err);
  }

  const xml = buildUrlSetXml(entries);
  if (apiFailed) {
    return new Response(xml, {
      status: 200,
      headers: {
        "Content-Type": "application/xml; charset=utf-8",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store, max-age=0",
      },
    });
  }

  return createXmlResponse(xml, 3600);
}
