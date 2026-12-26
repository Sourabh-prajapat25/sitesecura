/**
 * SiteSecura Phase OG4 — Dynamic Resource Open Graph Image Endpoint
 * URL: /og/resources/[slug]
 *
 * Strictly validates slug and enforces `status === "published"` and `published_at <= now`.
 */

import { isValidContentSlug } from "@/lib/og/dynamicOgHelpers";
import {
  renderDynamicContentOgImage,
  renderFallbackOgImage,
} from "@/lib/og/dynamicOgRenderer";
import { fetchPublishedResourceForOg } from "@/lib/og/publicContentFetch";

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

  const lookup = await fetchPublishedResourceForOg(slug);
  if (lookup.status === "not_found") {
    return new Response("Not Found", {
      status: 404,
      headers: { "Cache-Control": "no-store" },
    });
  }

  if (lookup.status === "unavailable") {
    return renderFallbackOgImage("resource");
  }

  const resource = lookup.data;
  try {
    return renderDynamicContentOgImage(
      {
        kind: "resource",
        title: resource.title,
        description: resource.description,
        categoryName: resource.category,
        categorySlug: resource.category,
        resourceType: resource.resource_type,
        slug: resource.slug,
        destinationPath: `/resources/${resource.slug}`,
      },
      {
        cacheControl: "public, s-maxage=60, max-age=60, stale-while-revalidate=300",
      }
    );
  } catch {
    return renderFallbackOgImage("resource");
  }
}
