import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";

export const dynamic = "force-static";

/**
 * Tools Sitemap Handler (/sitemap-tools.xml)
 * Lists all active, standalone, public cybersecurity tools.
 * Excludes backend tool APIs and legacy redirecting routes (e.g., /tools/dns-lookup).
 */
export async function GET() {
  const tools: SitemapUrlEntry[] = [
    {
      loc: `${CANONICAL_ORIGIN}/tools`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/website-security-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/ssl-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/security-headers-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/email-security-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/dns-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/http-status-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/security-txt-validator`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/robots-sitemap-checker`,
      changefreq: "weekly",
      priority: 0.9,
    },
    {
      loc: `${CANONICAL_ORIGIN}/tools/csp-policy-analyzer`,
      changefreq: "weekly",
      priority: 0.9,
    },
  ];

  const xml = buildUrlSetXml(tools);
  return createXmlResponse(xml, 86400);
}
