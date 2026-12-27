/**
 * SiteSecura Phase OG4 — Edge-Compatible Public Content Fetchers for Dynamic OG Endpoints
 *
 * Uses pure Fetch + AbortSignal.timeout without importing browser/Firebase client modules so it
 * executes identically in Next.js Edge and Node.js runtimes across Windows and Linux Docker.
 */

import type { BlogPost, Resource } from "@/types";
import { isValidContentSlug } from "./dynamicOgHelpers";

export type PublicLookupResult<T> =
  | { status: "ok"; data: T }
  | { status: "not_found" }
  | { status: "unavailable" };

const OG_FETCH_TIMEOUT_MS = 3500;

export function resolveInternalCmsApiBase(): string {
  const internalBase = (process.env.INTERNAL_API_URL || "").trim();
  if (internalBase) {
    return internalBase.replace(/\/+$/, "");
  }

  const publicBase = (process.env.NEXT_PUBLIC_API_URL || "").trim();
  if (publicBase.startsWith("http://") || publicBase.startsWith("https://")) {
    return publicBase.replace(/\/+$/, "");
  }

  return "http://127.0.0.1:8000/api/v1";
}

function isRecordPublishedNow(status?: string | null, publishedAt?: string | null, isPublished?: boolean): boolean {
  if ((status || "").toLowerCase() !== "published") return false;
  if (isPublished === false) return false;
  if (!publishedAt) return false;
  const pubMs = Date.parse(publishedAt);
  if (!Number.isFinite(pubMs) || pubMs > Date.now()) return false;
  return true;
}

export async function fetchPublishedBlogPostForOg(slug: string): Promise<PublicLookupResult<BlogPost>> {
  if (!isValidContentSlug(slug)) {
    return { status: "not_found" };
  }

  const apiBase = resolveInternalCmsApiBase();
  const endpoint = `${apiBase}/blog/posts/${encodeURIComponent(slug)}`;

  try {
    const res = await fetch(endpoint, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(OG_FETCH_TIMEOUT_MS),
      next: { revalidate: 300, tags: ["blog", "blog-posts", `blog-post:${slug}`] },
    });

    if (res.status === 404) {
      return { status: "not_found" };
    }
    if (!res.ok) {
      return { status: "unavailable" };
    }

    const post = (await res.json()) as BlogPost;
    if (!post || !post.id || !isRecordPublishedNow(post.status, post.published_at, post.is_published)) {
      return { status: "not_found" };
    }

    return { status: "ok", data: post };
  } catch {
    return { status: "unavailable" };
  }
}

export async function fetchPublishedResourceForOg(slug: string): Promise<PublicLookupResult<Resource>> {
  if (!isValidContentSlug(slug)) {
    return { status: "not_found" };
  }

  const apiBase = resolveInternalCmsApiBase();
  const endpoint = `${apiBase}/resources/${encodeURIComponent(slug)}`;

  try {
    const res = await fetch(endpoint, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(OG_FETCH_TIMEOUT_MS),
      next: { revalidate: 60, tags: ["resources", `resource:${slug}`] },
    });

    if (res.status === 404) {
      return { status: "not_found" };
    }
    if (!res.ok) {
      return { status: "unavailable" };
    }

    const resource = (await res.json()) as Resource;
    if (!resource || !resource.id || !isRecordPublishedNow(resource.status, resource.published_at)) {
      return { status: "not_found" };
    }

    return { status: "ok", data: resource };
  } catch {
    return { status: "unavailable" };
  }
}
