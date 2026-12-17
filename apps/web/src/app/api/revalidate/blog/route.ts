import crypto from "crypto";
import { revalidatePath, revalidateTag } from "next/cache";
import { NextRequest, NextResponse } from "next/server";

const SLUG_REGEX = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
const ALLOWED_ACTIONS = new Set([
  "revalidate_post",
  "revalidate_listing",
  "revalidate_all",
]);

function constantTimeEquals(provided: string, expected: string): boolean {
  const a = Buffer.from(provided, "utf8");
  const b = Buffer.from(expected, "utf8");
  if (a.length !== b.length) return false;
  return crypto.timingSafeEqual(a, b);
}

function isValidSlug(value: unknown): value is string {
  return (
    typeof value === "string" &&
    value.length > 0 &&
    value.length <= 255 &&
    SLUG_REGEX.test(value)
  );
}

export async function POST(request: NextRequest) {
  const expectedSecret = (process.env.BLOG_REVALIDATE_SECRET || "").trim();
  if (!expectedSecret) {
    return NextResponse.json(
      { ok: false, error: "Blog revalidation secret is not configured." },
      { status: 503 }
    );
  }

  const providedSecret = (
    request.headers.get("x-revalidate-secret") || ""
  ).trim();
  if (!providedSecret || !constantTimeEquals(providedSecret, expectedSecret)) {
    return NextResponse.json(
      { ok: false, error: "Unauthorized" },
      { status: 401 }
    );
  }

  let body: { action?: unknown; slug?: unknown; old_slug?: unknown } = {};
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { ok: false, error: "Invalid JSON payload." },
      { status: 400 }
    );
  }

  const action =
    typeof body.action === "string" && body.action.trim()
      ? body.action.trim()
      : "revalidate_post";

  if (!ALLOWED_ACTIONS.has(action)) {
    return NextResponse.json(
      { ok: false, error: "Unsupported revalidation action." },
      { status: 400 }
    );
  }

  if (body.slug !== undefined && body.slug !== null && !isValidSlug(body.slug)) {
    return NextResponse.json(
      { ok: false, error: "Invalid slug format." },
      { status: 400 }
    );
  }

  if (
    body.old_slug !== undefined &&
    body.old_slug !== null &&
    !isValidSlug(body.old_slug)
  ) {
    return NextResponse.json(
      { ok: false, error: "Invalid old_slug format." },
      { status: 400 }
    );
  }

  const revalidatedTags: string[] = [
    "blog",
    "blog-posts",
    "blog-categories",
    "blog-tags",
    "blog-authors",
    "blog-redirects",
  ];
  const revalidatedPaths: string[] = [
    "/blog",
    "/blog/rss.xml",
    "/sitemap.xml",
    "/resources",
  ];

  if (isValidSlug(body.slug)) {
    revalidatedTags.push(`blog-post:${body.slug}`);
    revalidatedPaths.push(`/blog/${body.slug}`);
  }

  if (isValidSlug(body.old_slug) && body.old_slug !== body.slug) {
    revalidatedTags.push(`blog-post:${body.old_slug}`);
    revalidatedPaths.push(`/blog/${body.old_slug}`);
  }

  for (const tag of revalidatedTags) {
    revalidateTag(tag);
  }

  for (const path of revalidatedPaths) {
    revalidatePath(path);
  }

  return NextResponse.json(
    {
      ok: true,
      action,
      revalidated: {
        tags: revalidatedTags,
        paths: revalidatedPaths,
      },
    },
    { status: 200 }
  );
}
