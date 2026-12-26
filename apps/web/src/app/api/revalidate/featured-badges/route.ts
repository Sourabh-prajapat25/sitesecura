import crypto from "crypto";
import { revalidatePath, revalidateTag } from "next/cache";
import { NextRequest, NextResponse } from "next/server";

const ALLOWED_ACTIONS = new Set([
  "revalidate_featured_badges",
  "created_active",
  "featured_badge.activated",
  "featured_badge.deactivated",
  "featured_badge.updated",
  "reordered",
  "deleted_active",
  "manual_admin_refresh",
]);

function constantTimeEquals(provided: string, expected: string): boolean {
  const a = Buffer.from(provided, "utf8");
  const b = Buffer.from(expected, "utf8");
  if (a.length !== b.length) return false;
  return crypto.timingSafeEqual(a, b);
}

export async function POST(request: NextRequest) {
  const expectedSecret = (
    process.env.FEATURED_BADGES_REVALIDATE_SECRET ||
    process.env.BLOG_REVALIDATE_SECRET ||
    ""
  ).trim();
  if (!expectedSecret) {
    return NextResponse.json(
      { ok: false, error: "Featured badges revalidation secret is not configured." },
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

  let body: { action?: unknown } = {};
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
      : "revalidate_featured_badges";

  if (!ALLOWED_ACTIONS.has(action)) {
    return NextResponse.json(
      { ok: false, error: "Unsupported revalidation action." },
      { status: 400 }
    );
  }

  revalidateTag("featured-badges");
  revalidatePath("/");

  return NextResponse.json({
    ok: true,
    action,
    revalidated_tags: ["featured-badges"],
    revalidated_paths: ["/"],
    revalidated_at: new Date().toISOString(),
  });
}
