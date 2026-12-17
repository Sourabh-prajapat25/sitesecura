import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  formatIsoDate,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";
import { isSafeSeoUrl } from "@/lib/seo";
import { api } from "@/lib/api";

export const dynamic = "force-dynamic";

/**
 * Blog Sitemap Handler (/sitemap-blog.xml)
 * Fetches fresh published blog articles from CMS API with cache: "no-store" to prevent
 * stale .next/cache build snapshots, while setting predictable HTTP edge cache headers
 * (5 min CDN/browser TTL) on success and Cache-Control: no-store during API outages.
 */
export async function GET() {
  const entries: SitemapUrlEntry[] = [];
  const seenLocs = new Set<string>();
  const nowMs = Date.now();
  let apiFailed = false;

  try {
    const publishedPosts = await api.getBlogSitemapPosts({ cache: "no-store" }, true);
    if (Array.isArray(publishedPosts)) {
      for (const post of publishedPosts) {
        if (!post || typeof post.slug !== "string") continue;
        const cleanSlug = post.slug.trim().replace(/^\/+/, "");
        if (!cleanSlug) continue;

        if (post.status && post.status !== "published") continue;
        if (post.published_at) {
          const pubMs = Date.parse(post.published_at);
          if (Number.isFinite(pubMs) && pubMs > nowMs) continue;
        }

        const loc = `${CANONICAL_ORIGIN}/blog/${encodeURIComponent(cleanSlug)}`;
        if (seenLocs.has(loc)) continue;
        seenLocs.add(loc);

        const rawImg = post.featured_media_url || post.featured_image;
        const safeImg =
          rawImg && isSafeSeoUrl(rawImg)
            ? rawImg.trim().startsWith("/")
              ? `${CANONICAL_ORIGIN}${rawImg.trim()}`
              : rawImg.trim()
            : undefined;
        const lastMod = formatIsoDate(post.updated_at || post.published_at);

        entries.push({
          loc,
          lastmod: lastMod,
          changefreq: "weekly",
          priority: 0.7,
          images: safeImg ? [safeImg] : undefined,
        });
      }
    }
  } catch (err) {
    apiFailed = true;
    console.error("Failed to fetch blog posts for sitemap-blog.xml:", err);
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

  return createXmlResponse(xml, 300);
}
