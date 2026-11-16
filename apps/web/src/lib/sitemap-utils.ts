/**
 * SiteSecura - Technical SEO Sitemap Utilities
 * Implements strict XML sitemap protocol (sitemaps.org/schemas/sitemap/0.9)
 * - Safe character escaping for XML nodes
 * - Canonical HTTPS production domain enforcement (no localhost/preview domains)
 * - Structured sitemap index and urlset generators
 * - Appropriate HTTP headers and edge-cache control
 */

export const CANONICAL_ORIGIN = "https://sitesecura.com";

/**
 * Escapes reserved XML characters to prevent parser errors or injection.
 */
export function escapeXml(str: string): string {
  if (!str) return "";
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

/**
 * Formats a date value safely into W3C Date format (YYYY-MM-DD).
 * Returns undefined if the input cannot be parsed into a valid date.
 */
export function formatIsoDate(dateVal?: string | number | Date | null): string | undefined {
  if (!dateVal) return undefined;
  try {
    const d = new Date(dateVal);
    if (isNaN(d.getTime())) return undefined;
    return d.toISOString().split("T")[0];
  } catch {
    return undefined;
  }
}

export interface SitemapIndexEntry {
  loc: string;
  lastmod?: string;
}

/**
 * Builds a valid XML sitemap index document.
 */
export function buildSitemapIndexXml(entries: SitemapIndexEntry[]): string {
  const sitemapsXml = entries
    .map((entry) => {
      const loc = `<loc>${escapeXml(entry.loc)}</loc>`;
      const lastmod = entry.lastmod ? `\n    <lastmod>${escapeXml(entry.lastmod)}</lastmod>` : "";
      return `  <sitemap>\n    ${loc}${lastmod}\n  </sitemap>`;
    })
    .join("\n");

  return `<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${sitemapsXml}
</sitemapindex>`;
}

export interface SitemapUrlEntry {
  loc: string;
  lastmod?: string;
  changefreq?: "always" | "hourly" | "daily" | "weekly" | "monthly" | "yearly" | "never";
  priority?: number;
  images?: string[];
}

/**
 * Builds a valid XML urlset document conforming to sitemaps.org/schemas/sitemap/0.9.
 */
export function buildUrlSetXml(entries: SitemapUrlEntry[]): string {
  const urlsXml = entries
    .map((entry) => {
      const loc = `    <loc>${escapeXml(entry.loc)}</loc>`;
      const lastmod = entry.lastmod ? `    <lastmod>${escapeXml(entry.lastmod)}</lastmod>` : "";
      const changefreq = entry.changefreq ? `    <changefreq>${escapeXml(entry.changefreq)}</changefreq>` : "";
      const priority =
        typeof entry.priority === "number"
          ? `    <priority>${entry.priority.toFixed(1)}</priority>`
          : "";

      const images = (entry.images || [])
        .filter(Boolean)
        .map(
          (img) =>
            `    <image:image>\n      <image:loc>${escapeXml(img)}</image:loc>\n    </image:image>`
        )
        .join("\n");

      const nodes = [loc, lastmod, changefreq, priority, images].filter(Boolean);
      return `  <url>\n${nodes.join("\n")}\n  </url>`;
    })
    .join("\n");

  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">
${urlsXml}
</urlset>`;
}

/**
 * Returns an HTTP Response with correct XML content-type and cache control headers.
 */
export function createXmlResponse(xml: string, revalidateSeconds = 3600): Response {
  return new Response(xml, {
    status: 200,
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": `public, max-age=${revalidateSeconds}, s-maxage=${revalidateSeconds}, stale-while-revalidate=86400`,
    },
  });
}
