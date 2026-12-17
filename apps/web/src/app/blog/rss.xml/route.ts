import { NextResponse } from "next/server";
import { api } from "@/lib/api";
import { BlogPostSummary } from "@/types";

export const dynamic = "force-dynamic";

function escapeXml(unsafe?: string | null): string {
  if (!unsafe) return "";
  return unsafe.replace(/[<>&'"]/g, (c) => {
    switch (c) {
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      case "&":
        return "&amp;";
      case "'":
        return "&apos;";
      case '"':
        return "&quot;";
      default:
        return c;
    }
  });
}

function toSafeRfc2822Date(val?: string | null): string | null {
  if (!val) return null;
  const parsed = Date.parse(val);
  if (!Number.isFinite(parsed)) return null;
  return new Date(parsed).toUTCString();
}

export async function GET() {
  const siteUrl = "https://sitesecura.com";
  const nowMs = Date.now();
  let posts: Array<BlogPostSummary & { status?: string }> = [];
  let apiFailed = false;

  try {
    const res = await api.getBlogPosts(
      { page: 1, page_size: 50 },
      { cache: "no-store" }
    );
    const rawList: Array<BlogPostSummary & { status?: string }> = Array.isArray(res) ? res : res?.items || [];
    const seenUrls = new Set<string>();

    for (const post of rawList) {
      if (!post || typeof post.slug !== "string") continue;
      const cleanSlug = post.slug.trim().replace(/^\/+/, "");
      if (!cleanSlug) continue;
      if (post.status && post.status !== "published") continue;
      if (post.published_at) {
        const pubMs = Date.parse(post.published_at);
        if (Number.isFinite(pubMs) && pubMs > nowMs) continue;
      }

      const postUrl = `${siteUrl}/blog/${encodeURIComponent(cleanSlug)}`;
      if (seenUrls.has(postUrl)) continue;
      seenUrls.add(postUrl);

      posts.push({ ...post, slug: cleanSlug });
      if (posts.length >= 50) break;
    }
  } catch (err) {
    apiFailed = true;
    console.error("Failed to fetch blog posts for blog/rss.xml:", err);
    posts = [];
  }

  const latestPostDate =
    (posts.length > 0 && toSafeRfc2822Date(posts[0].published_at)) ||
    new Date(nowMs).toUTCString();

  const itemsXml = posts
    .map((post) => {
      const postUrl = `${siteUrl}/blog/${encodeURIComponent(post.slug)}`;
      const pubDate =
        toSafeRfc2822Date(post.published_at) ||
        toSafeRfc2822Date(post.created_at) ||
        new Date(nowMs).toUTCString();
      const categoryName = post.category ? post.category.name : "";
      const authorName = post.author ? post.author.name : "SiteSecura Security Engineering";

      return `    <item>
      <title>${escapeXml(post.title)}</title>
      <link>${escapeXml(postUrl)}</link>
      <guid isPermaLink="true">${escapeXml(postUrl)}</guid>
      <pubDate>${pubDate}</pubDate>
      <description>${escapeXml(post.excerpt || post.seo_title || post.title)}</description>
      ${categoryName ? `<category>${escapeXml(categoryName)}</category>` : ""}
      <author>${escapeXml(authorName)}</author>
    </item>`;
    })
    .join("\n");

  const rssFeed = `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>SiteSecura Cybersecurity Research &amp; Insights</title>
    <link>${siteUrl}/blog</link>
    <description>Actionable website security guides on HTTPS, SSL/TLS certificates, HTTP security headers, DMARC email authentication, and continuous monitoring.</description>
    <language>en-us</language>
    <lastBuildDate>${latestPostDate}</lastBuildDate>
    <atom:link href="${siteUrl}/blog/rss.xml" rel="self" type="application/rss+xml" />
${itemsXml}
  </channel>
</rss>`;

  return new NextResponse(rssFeed, {
    status: 200,
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "X-Content-Type-Options": "nosniff",
      "Cache-Control": apiFailed
        ? "no-store, max-age=0"
        : "public, max-age=300, s-maxage=300, stale-while-revalidate=3600",
    },
  });
}
