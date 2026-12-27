/**
 * SiteSecura Phase OG4 — Dynamic Blog Article Open Graph Image Endpoint
 * URL: /og/blog/[slug]
 *
 * Security & Cache Policy:
 * - Validates slug strictly before backend lookup
 * - Enforces published status & published_at <= now (drafts/future posts/invalid slugs return 404)
 * - Serves safe static-template fallback (Cache-Control: no-store) only on transient backend/render error
 * - Caches published article previews cleanly for 5 minutes (matching page revalidate=300)
 */

import { isValidContentSlug } from "@/lib/og/dynamicOgHelpers";
import {
  renderDynamicContentOgImage,
  renderFallbackOgImage,
} from "@/lib/og/dynamicOgRenderer";
import { fetchPublishedBlogPostForOg } from "@/lib/og/publicContentFetch";

export const runtime = "edge";

export async function GET(
  _request: Request,
  { params }: { params: { slug: string } }
) {
  const slug = (params?.slug || "").trim();
  if (!isValidContentSlug(slug)) {
    return new Response("Not Found", {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const lookup = await fetchPublishedBlogPostForOg(slug);
  if (lookup.status === "not_found") {
    return new Response("Not Found", {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }

  if (lookup.status === "unavailable") {
    return renderFallbackOgImage("blog");
  }

  const post = lookup.data;
  try {
    return renderDynamicContentOgImage(
      {
        kind: "blog",
        title: post.seo_title?.trim() || post.title,
        description: post.meta_description?.trim() || post.excerpt,
        categoryName: post.category?.name,
        categorySlug: post.category?.slug,
        slug: post.slug,
        tags: post.tags,
        destinationPath: `/blog/${post.slug}`,
      },
      {
        cacheControl: "public, s-maxage=300, max-age=300, stale-while-revalidate=600",
      }
    );
  } catch {
    return renderFallbackOgImage("blog");
  }
}
