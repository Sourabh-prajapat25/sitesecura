import {
  CANONICAL_ORIGIN,
  buildUrlSetXml,
  createXmlResponse,
  formatIsoDate,
  SitemapUrlEntry,
} from "@/lib/sitemap-utils";
import { isSafeSeoUrl, toAbsoluteUrl } from "@/lib/seo";
import { api } from "@/lib/api";

export const revalidate = 3600; // Cache for 1 hour, revalidates on background requests

/**
 * Blog Sitemap Handler (/sitemap-blog.xml)
 * Dynamically queries published blog articles from the CMS API.
 * Drafts, scheduled, and deleted articles are strictly omitted by backend endpoint.
 */
export async function GET() {
  const entries: SitemapUrlEntry[] = [];

  try {
    const publishedPosts = await api.getBlogSitemapPosts();
    if (Array.isArray(publishedPosts)) {
      for (const post of publishedPosts) {
        if (!post || !post.slug) continue;

        const rawImg = post.featured_media_url || post.featured_image;
        const safeImg = rawImg && isSafeSeoUrl(rawImg) ? toAbsoluteUrl(rawImg) : undefined;
        const lastMod = formatIsoDate(post.updated_at || post.published_at);

        entries.push({
          loc: `${CANONICAL_ORIGIN}/blog/${post.slug}`,
          lastmod: lastMod,
          changefreq: "weekly",
          priority: 0.7,
          images: safeImg ? [safeImg] : undefined,
        });
      }
    }
  } catch (err) {
    console.error("Failed to fetch blog posts for sitemap-blog.xml:", err);
  }

  const xml = buildUrlSetXml(entries);
  return createXmlResponse(xml, 3600);
}
