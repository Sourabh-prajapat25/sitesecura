/**
 * SiteSecura Phase OG4 — Dynamic Content-Specific Social Image Test Suite
 *
 * Tests:
 * - Strict slug validation (`isValidContentSlug`) against traversal, encoding, schemes, and length bounds
 * - Plain-text XSS/Unicode/emoji normalization and adaptive headline sizing
 * - Deterministic visual topic classification across blog, docs, and resource types
 * - 5-tier blog article metadata precedence (`og_image` -> `featured_media` -> `featured_image` -> dynamic `/og/blog/<slug>` -> static blog fallback)
 * - Draft/unpublished blog article fallback & URL validation boundaries
 *
 * Run with:
 *   node --experimental-strip-types apps/web/scripts/test_og4_dynamic_og.mjs
 */

import assert from "node:assert/strict";
import {
  buildArticleJsonLd,
  buildArticleMetadata,
  isRasterSocialImageUrl,
} from "../src/lib/seo.ts";
import {
  buildDynamicBlogOgPath,
  buildDynamicDocsOgPath,
  buildDynamicResourceOgPath,
  computeHeadlineTypography,
  isValidContentSlug,
  normalizeOgHeadline,
  normalizeOgText,
  resolveDynamicOgVisual,
} from "../src/lib/og/dynamicOgHelpers.ts";

let passed = 0;
let failed = 0;

function test(name, fn) {
  try {
    fn();
    console.log(`  [PASS] ${name}`);
    passed++;
  } catch (err) {
    console.error(`  [FAIL] ${name}`);
    console.error("   ", err?.stack || err);
    failed++;
  }
}

function withEnv(vars, fn) {
  const prev = {};
  for (const k of Object.keys(vars)) {
    prev[k] = process.env[k];
    if (vars[k] === undefined) delete process.env[k];
    else process.env[k] = vars[k];
  }
  try {
    return fn();
  } finally {
    for (const k of Object.keys(vars)) {
      if (prev[k] === undefined) delete process.env[k];
      else process.env[k] = prev[k];
    }
  }
}

console.log("====================================================");
console.log("RUNNING PHASE OG4 DYNAMIC OG HELPER & SECURITY SUITE");
console.log("====================================================");

test("isValidContentSlug accepts canonical slugs and rejects traversal, schemes, encoding, and overlong values", () => {
  for (const valid of [
    "first-security-scan",
    "http-security-headers",
    "spf-dkim-dmarc-101",
    "a",
  ]) {
    assert.equal(isValidContentSlug(valid), true, `Should accept ${valid}`);
  }

  for (const invalid of [
    "",
    "   ",
    null,
    undefined,
    "../admin",
    "..%2fadmin",
    "a/b",
    "a\\b",
    "slug?title=evil",
    "slug#frag",
    "Uppercase-Slug",
    "has space",
    "http://evil.com/slug",
    "slug\n",
    "a".repeat(181),
  ]) {
    assert.equal(isValidContentSlug(invalid), false, `Should reject ${String(invalid)}`);
  }
});

test("isRasterSocialImageUrl permits valid same-origin OG4 routes and blocks external/query spoofing", () => {
  withEnv(
    { NODE_ENV: "production", NEXT_PUBLIC_SITE_URL: undefined, NEXT_PUBLIC_APP_URL: undefined },
    () => {
      assert.equal(isRasterSocialImageUrl("/og/blog/http-headers-guide"), true);
      assert.equal(isRasterSocialImageUrl("https://sitesecura.com/og/docs/security-checks/ssl-tls-certificates"), true);
      assert.equal(isRasterSocialImageUrl("/og/resources/website-hardening-checklist"), true);

      assert.equal(isRasterSocialImageUrl("https://evil.com/og/blog/http-headers-guide"), false);
      assert.equal(isRasterSocialImageUrl("/og/blog/http-headers-guide?title=hack"), false);
      assert.equal(isRasterSocialImageUrl("/og/unknown/http-headers-guide"), false);
      assert.equal(isRasterSocialImageUrl("/og/blog/../secret"), false);
    }
  );
});

test("normalizeOgText & computeHeadlineTypography safely handle Unicode, quotes, HTML text, and long titles", () => {
  const htmlLike = '<script>alert("xss")</script> HSTS & “Headers” Guide — Café 🔒\n';
  const cleaned = normalizeOgHeadline(htmlLike);
  assert.ok(!cleaned.includes("\n"));
  assert.ok(!cleaned.includes("🔒"));
  assert.ok(cleaned.includes('HSTS & "Headers" Guide - Café'));

  const longTitle =
    "A Comprehensive Engineering Walkthrough of Content Security Policy Level 3 Directives, Nonces, Reporting Endpoints, and Safe Rollout Strategies for Production Web Applications";
  const clamped = normalizeOgHeadline(longTitle);
  assert.ok(clamped.length <= 118);
  assert.ok(clamped.endsWith("..."));

  assert.equal(computeHeadlineTypography("Short SSL Guide").fontSize, 44);
  assert.equal(computeHeadlineTypography("Understanding HTTP Security Headers and HSTS Rollout").fontSize, 38);
  assert.equal(computeHeadlineTypography("Comprehensive Guide to Preventing Email Spoofing Using SPF DKIM and DMARC Enforcement").fontSize, 33);
  assert.equal(computeHeadlineTypography(clamped).fontSize, 30);

  // Brand suffix trimmed cleanly
  assert.equal(normalizeOgHeadline("Running Your First Scan | SiteSecura Docs"), "Running Your First Scan");
});

test("resolveDynamicOgVisual deterministically classifies blog, docs, and resource categories", () => {
  const sslBlog = resolveDynamicOgVisual({
    kind: "blog",
    title: "SSL Certificate Errors Explained",
    categoryName: "SSL & TLS",
    categorySlug: "ssl-tls",
    slug: "ssl-certificate-errors-explained",
  });
  assert.equal(sslBlog.topic, "ssl");
  assert.equal(sslBlog.eyebrow, "BLOG · SSL & TLS");

  const docsHeaders = resolveDynamicOgVisual({
    kind: "docs",
    title: "Content Security Policy (CSP) Directives",
    categoryName: "Security Checks Catalog",
    categorySlug: "security-checks",
    slug: "content-security-policy",
  });
  assert.equal(docsHeaders.topic, "headers");
  assert.equal(docsHeaders.eyebrow, "DOCUMENTATION · SECURITY CHECKS CATALOG");
  assert.ok(Array.isArray(docsHeaders.codeLines) && docsHeaders.codeLines.length > 0);

  const checklistRes = resolveDynamicOgVisual({
    kind: "resource",
    title: "Production Launch Hardening List",
    resourceType: "Checklist",
    categoryName: "Website Security",
    slug: "production-launch-hardening-list",
  });
  assert.equal(checklistRes.topic, "checklist");
  assert.ok(checklistRes.eyebrow.includes("RESOURCE"));
});

test("buildArticleMetadata enforces full 5-tier precedence and keeps og:url anchored to article destination", () => {
  withEnv(
    { NODE_ENV: "production", NEXT_PUBLIC_SITE_URL: undefined, NEXT_PUBLIC_APP_URL: undefined },
    () => {
      const base = {
        id: "post-1",
        title: "DMARC Alignment Explained",
        slug: "dmarc-alignment-explained",
        excerpt: "Learn SPF, DKIM and DMARC alignment.",
        content: "Body copy",
        status: "published",
        published_at: "2026-01-10T00:00:00Z",
      };

      // Tier 1: og_image wins over everything
      const t1 = buildArticleMetadata({
        ...base,
        og_image: "https://sitesecura.com/api/v1/media/explicit-og.png",
        featured_media: { id: "m1", public_url: "/api/v1/media/feat.png" },
        featured_image: "/og/sitesecura-scanner-v2.png",
      });
      assert.equal(t1.openGraph?.images?.[0]?.url, "https://sitesecura.com/api/v1/media/explicit-og.png");
      assert.equal(t1.openGraph?.url, "https://sitesecura.com/blog/dmarc-alignment-explained");
      assert.equal(t1.alternates?.canonical, "https://sitesecura.com/blog/dmarc-alignment-explained");

      // Tier 2: featured_media wins when og_image missing/invalid
      const t2 = buildArticleMetadata({
        ...base,
        og_image: "javascript:alert(1)",
        featured_media: { id: "m1", public_url: "/api/v1/media/feat-card" },
        featured_image: "https://sitesecura.com/og/sitesecura-blog-v2.png",
      });
      assert.equal(t2.openGraph?.images?.[0]?.url, "https://sitesecura.com/api/v1/media/feat-card");

      // Tier 3: featured_image wins when featured_media missing
      const t3 = buildArticleMetadata({
        ...base,
        featured_image: "https://sitesecura.com/api/v1/media/legacy-img.jpg",
      });
      assert.equal(t3.openGraph?.images?.[0]?.url, "https://sitesecura.com/api/v1/media/legacy-img.jpg");

      // Tier 4: dynamic OG4 endpoint when published post has no custom raster image
      const t4 = buildArticleMetadata({ ...base });
      assert.equal(t4.openGraph?.images?.[0]?.url, "https://sitesecura.com/og/blog/dmarc-alignment-explained");
      assert.equal(t4.openGraph?.images?.[0]?.type, "image/png");
      assert.equal(t4.twitter?.images?.[0], "https://sitesecura.com/og/blog/dmarc-alignment-explained");
      assert.equal(t4.openGraph?.url, "https://sitesecura.com/blog/dmarc-alignment-explained");
      const jsonLd = buildArticleJsonLd({ ...base });
      assert.equal(jsonLd.image, "https://sitesecura.com/og/blog/dmarc-alignment-explained");

      // Tier 5: static fallback if draft or invalid slug
      const t5Draft = buildArticleMetadata({ ...base, status: "draft" });
      assert.equal(t5Draft.openGraph?.images?.[0]?.url, "https://sitesecura.com/og/sitesecura-blog-v2.png");

      const t5BadSlug = buildArticleMetadata({ ...base, slug: "../draft" });
      assert.equal(t5BadSlug.openGraph?.images?.[0]?.url, "https://sitesecura.com/og/sitesecura-blog-v2.png");

      // Helper path builders
      assert.equal(buildDynamicBlogOgPath("test-slug"), "/og/blog/test-slug");
      assert.equal(buildDynamicDocsOgPath("Getting-Started", "First-Security-Scan"), "/og/docs/getting-started/first-security-scan");
      assert.equal(buildDynamicResourceOgPath("ssl-checklist"), "/og/resources/ssl-checklist");
      assert.equal(buildDynamicResourceOgPath("bad/slug"), null);
    }
  );
});

console.log("====================================================");
console.log(`OG4 TEST SUMMARY: ${passed} passed, ${failed} failed`);
console.log("====================================================");
if (failed > 0) process.exit(1);
