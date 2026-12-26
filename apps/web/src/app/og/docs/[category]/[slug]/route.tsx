/**
 * SiteSecura Phase OG4 — Dynamic Documentation Article Open Graph Image Endpoint
 * URL: /og/docs/[category]/[slug]
 *
 * Reads strictly from the published static documentation catalog (`DOC_ARTICLES`),
 * returning 404 for unpublished, invalid, or nonexistent documentation slugs.
 */

import { getArticle } from "@/components/docs/docsArticles";
import { isValidContentSlug } from "@/lib/og/dynamicOgHelpers";
import {
  renderDynamicContentOgImage,
  renderFallbackOgImage,
} from "@/lib/og/dynamicOgRenderer";

export const runtime = "edge";

export async function GET(
  _request: Request,
  { params }: { params: { category: string; slug: string } }
) {
  const category = (params?.category || "").trim().toLowerCase();
  const slug = (params?.slug || "").trim().toLowerCase();

  if (!isValidContentSlug(category) || !isValidContentSlug(slug)) {
    return new Response("Not Found", {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const article = getArticle(category, slug);
  if (!article) {
    return new Response("Not Found", {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }

  try {
    return renderDynamicContentOgImage(
      {
        kind: "docs",
        title: article.title,
        description: article.description || article.summary,
        categoryName: article.categoryTitle,
        categorySlug: article.category,
        slug: article.slug,
        tags: article.keywords,
        destinationPath: `/docs/${article.category}/${article.slug}`,
      },
      {
        cacheControl: "public, s-maxage=3600, max-age=3600, stale-while-revalidate=86400",
      }
    );
  } catch {
    return renderFallbackOgImage("docs");
  }
}
