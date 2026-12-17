import { MetadataRoute } from "next";

/**
 * Technical SEO Robots Configuration (RFC 9309 Compliant)
 * - Allows full crawling of public marketing, tools, blog, docs, and resources pages
 * - Disallows private authenticated areas, internal APIs, scan outputs, and transaction callbacks
 * - Explicitly permits crawling of /login, /register, etc. so search engines can read the "noindex, follow" metadata tag and drop them from the index
 * - References canonical sitemap index at https://sitesecura.com/sitemap.xml
 */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: ["/", "/api/v1/media/", "/og/"],
      disallow: [
        "/api/",
        "/dashboard/",
        "/partner/",
        "/admin/",
        "/scan/",
        "/auth/",
        "/billing/",
        "/verified/",
      ],
    },
    sitemap: "https://sitesecura.com/sitemap.xml",
  };
}
