/**
 * SiteSecura Phase OG2 — Automated Unit & Security Regression Suite
 *
 * Tests:
 * - Centralized SOCIAL_OG_IMAGES registry integrity & backing 1200x630 PNG assets
 * - Environment-aware getSiteUrl() resolution (development, staging, production, whitespace)
 * - Hardened isRasterSocialImageUrl() and isSafeSeoUrl() validation
 * - buildSocialMetadata() canonical normalization, preset fallback, absoluteTitle, robots
 * - buildArticleMetadata() image precedence and fallback behavior
 *
 * Run with:
 *   node --experimental-strip-types apps/web/scripts/test_og2_social_metadata.mjs
 */

import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import {
  PRODUCTION_SITE_URL,
  SOCIAL_IMAGE_HEIGHT,
  SOCIAL_IMAGE_WIDTH,
  SOCIAL_OG_IMAGES,
  buildArticleMetadata,
  buildSocialMetadata,
  getSiteUrl,
  isRasterSocialImageUrl,
  isSafeSeoUrl,
  resolveSocialImage,
} from "../src/lib/seo.ts";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = path.resolve(__dirname, "../public");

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
  const previous = {};
  for (const key of Object.keys(vars)) {
    previous[key] = process.env[key];
    if (vars[key] === undefined) {
      delete process.env[key];
    } else {
      process.env[key] = vars[key];
    }
  }
  try {
    return fn();
  } finally {
    for (const key of Object.keys(vars)) {
      if (previous[key] === undefined) {
        delete process.env[key];
      } else {
        process.env[key] = previous[key];
      }
    }
  }
}

function readPngDimensions(filePath) {
  const buf = fs.readFileSync(filePath);
  assert.equal(buf.subarray(0, 8).toString("hex"), "89504e470d0a1a0a", `${filePath} not a PNG`);
  assert.equal(buf.subarray(12, 16).toString("ascii"), "IHDR", `${filePath} missing IHDR`);
  return {
    width: buf.readUInt32BE(16),
    height: buf.readUInt32BE(20),
  };
}

console.log("====================================================");
console.log("RUNNING PHASE OG2 SOCIAL METADATA & SECURITY SUITE");
console.log("====================================================");

test("SOCIAL_OG_IMAGES exposes expected semantic presets pointing to existing 1200x630 PNGs", () => {
  const expectedKeys = [
    "default",
    "home",
    "features",
    "tools",
    "scanner",
    "monitoring",
    "aiAdvisor",
    "reports",
    "pricing",
    "partners",
    "agency",
    "status",
    "blog",
    "docs",
    "company",
    "trust",
  ];
  const uniqueFiles = new Set();
  for (const key of expectedKeys) {
    assert.ok(SOCIAL_OG_IMAGES[key], `Missing preset: ${key}`);
    const entry = SOCIAL_OG_IMAGES[key];
    assert.ok(entry.path.startsWith("/og/") && entry.path.endsWith("-v2.png"), `Expected OG3 -v2.png for ${key}, got ${entry.path}`);
    assert.ok(entry.alt.length > 10);
    const diskPath = path.join(PUBLIC_DIR, entry.path.replace(/^\/+/, ""));
    assert.ok(fs.existsSync(diskPath), `Missing image asset for ${key}: ${diskPath}`);
    const sizeBytes = fs.statSync(diskPath).size;
    assert.ok(sizeBytes > 20_000 && sizeBytes < 500 * 1024, `${entry.path} size ${sizeBytes} bytes outside 20KB..500KB`);
    const dims = readPngDimensions(diskPath);
    assert.deepEqual(dims, { width: SOCIAL_IMAGE_WIDTH, height: SOCIAL_IMAGE_HEIGHT });
    uniqueFiles.add(entry.path);
  }
  assert.equal(uniqueFiles.size, 15, `Expected 15 distinct OG3 image files across 16 presets, got ${uniqueFiles.size}`);
});

test("getSiteUrl resolves development, staging, production, and ignores whitespace overrides", () => {
  withEnv(
    {
      NODE_ENV: "development",
      NEXT_PUBLIC_SITE_URL: undefined,
      NEXT_PUBLIC_APP_URL: undefined,
    },
    () => {
      assert.equal(getSiteUrl(), "http://localhost:3000");
    }
  );

  withEnv(
    {
      NODE_ENV: "production",
      NEXT_PUBLIC_SITE_URL: undefined,
      NEXT_PUBLIC_APP_URL: undefined,
    },
    () => {
      assert.equal(getSiteUrl(), PRODUCTION_SITE_URL);
    }
  );

  withEnv(
    {
      NODE_ENV: "production",
      NEXT_PUBLIC_SITE_URL: "https://staging.sitesecura.com///",
      NEXT_PUBLIC_APP_URL: undefined,
    },
    () => {
      assert.equal(getSiteUrl(), "https://staging.sitesecura.com");
    }
  );

  withEnv(
    {
      NODE_ENV: "production",
      NEXT_PUBLIC_SITE_URL: "   ",
      NEXT_PUBLIC_APP_URL: "https://preview.sitesecura.com/",
    },
    () => {
      assert.equal(getSiteUrl(), "https://preview.sitesecura.com");
    }
  );
});

test("isRasterSocialImageUrl accepts valid raster URLs and official CMS media paths", () => {
  withEnv(
    { NODE_ENV: "production", NEXT_PUBLIC_SITE_URL: undefined, NEXT_PUBLIC_APP_URL: undefined },
    () => {
      assert.equal(isRasterSocialImageUrl("/og/sitesecura-og.png"), true);
      assert.equal(isRasterSocialImageUrl("https://sitesecura.com/og/sitesecura-pricing-og.png"), true);
      assert.equal(isRasterSocialImageUrl("https://cdn.example.com/assets/hero.webp?v=2"), true);
      assert.equal(isRasterSocialImageUrl("https://cdn.example.com/assets/photo.jpg"), true);
      assert.equal(isRasterSocialImageUrl("/api/v1/media/sample-og-thumb.png"), true);
      assert.equal(isRasterSocialImageUrl("/api/v1/media/extensionless-slug"), true);
      assert.equal(isRasterSocialImageUrl("https://sitesecura.com/api/v1/media/2026/hero-card"), true);
      // In production origin, localhost HTTP must be rejected
      assert.equal(isRasterSocialImageUrl("http://localhost:8000/api/v1/media/local-thumb"), false);
      assert.equal(isRasterSocialImageUrl("http://127.0.0.1:8000/api/v1/media/local-thumb.png"), false);
    }
  );

  // In development origin (http://localhost:3000), local HTTP backend media paths are permitted
  withEnv(
    { NODE_ENV: "development", NEXT_PUBLIC_SITE_URL: undefined, NEXT_PUBLIC_APP_URL: undefined },
    () => {
      assert.equal(isRasterSocialImageUrl("http://localhost:8000/api/v1/media/local-thumb"), true);
      assert.equal(isRasterSocialImageUrl("http://127.0.0.1:8000/api/v1/media/local-thumb.png"), true);
    }
  );
});

test("isRasterSocialImageUrl rejects unsafe schemes, SVGs, external extensionless paths, traversal, and host spoofing", () => {
  withEnv(
    { NODE_ENV: "production", NEXT_PUBLIC_SITE_URL: undefined, NEXT_PUBLIC_APP_URL: undefined },
    () => {
      const invalidCases = [
        "",
        "   ",
        null,
        undefined,
        "javascript:alert(1)",
        "data:image/png;base64,iVBORw0KGgo=",
        "https://sitesecura.com/brand/sitesecura-logo.svg",
        "/og/badge.svg?cache=1",
        "https://cdn.example.com/image/no-extension",
        "https://sitesecura.com.evil.com/api/v1/media/hero",
        "https://sitesecura.com/og/../private.png",
        "https://sitesecura.com/%2e%2e/secret.png",
        "http://cdn.example.com/banner.png",
        "https://sitesecura.com/https://evil.com/og.png",
        "https://user:pass@sitesecura.com/og/sitesecura-og.png",
        "/api/v1/media/asset?evil=1",
        "/api/v1/media/asset#frag",
        "https://sitesecura.com/og/has space.png",
        "https://sitesecura.com/og/back\\slash.png",
      ];
      for (const candidate of invalidCases) {
        assert.equal(
          isRasterSocialImageUrl(candidate),
          false,
          `Expected rejection for candidate: ${String(candidate)}`
        );
      }
    }
  );
});

test("isSafeSeoUrl blocks traversal, credentials, backslash, and control characters", () => {
  assert.equal(isSafeSeoUrl("https://sitesecura.com/privacy"), true);
  assert.equal(isSafeSeoUrl("/privacy"), true);
  assert.equal(isSafeSeoUrl("javascript:alert(1)"), false);
  assert.equal(isSafeSeoUrl("https://user:pass@sitesecura.com/privacy"), false);
  assert.equal(isSafeSeoUrl("https://sitesecura.com/%2e%2e/admin"), false);
  assert.equal(isSafeSeoUrl("/og/../admin"), false);
  assert.equal(isSafeSeoUrl("https://sitesecura.com/ok\n"), false);
});

test("buildSocialMetadata normalizes paths, applies presets cleanly, preserves absoluteTitle and noindex", () => {
  withEnv(
    {
      NODE_ENV: "production",
      NEXT_PUBLIC_SITE_URL: "https://staging.sitesecura.com",
      NEXT_PUBLIC_APP_URL: undefined,
    },
    () => {
      const privacyMeta = buildSocialMetadata({
        title: "Privacy Policy | SiteSecura",
        description: "How SiteSecura handles personal data.",
        path: "privacy",
        preset: "trust",
        absoluteTitle: true,
        robots: { index: true, follow: true },
      });

      assert.deepEqual(privacyMeta.title, { absolute: "Privacy Policy | SiteSecura" });
      assert.equal(privacyMeta.alternates?.canonical, "https://staging.sitesecura.com/privacy");
      assert.equal(privacyMeta.openGraph?.url, "https://staging.sitesecura.com/privacy");
      assert.equal(privacyMeta.openGraph?.title, "Privacy Policy | SiteSecura");
      assert.equal(privacyMeta.twitter?.title, "Privacy Policy | SiteSecura");
      assert.equal(privacyMeta.twitter?.card, "summary_large_image");
      assert.equal(
        privacyMeta.openGraph?.images?.[0]?.url,
        "https://staging.sitesecura.com/og/sitesecura-trust-v2.png"
      );
      assert.deepEqual(privacyMeta.robots, { index: true, follow: true });

      const homeMeta = buildSocialMetadata({
        title: "SiteSecura — Website Security Should Be Simple",
        description: "Continuous website monitoring.",
        path: "/",
        preset: "home",
        image: SOCIAL_OG_IMAGES.default.path,
        imageAlt: SOCIAL_OG_IMAGES.default.alt,
        absoluteTitle: true,
        twitterDescription: "Short Twitter copy.",
      });
      assert.equal(homeMeta.alternates?.canonical, "https://staging.sitesecura.com");
      assert.equal(homeMeta.openGraph?.url, "https://staging.sitesecura.com");
      assert.equal(homeMeta.twitter?.description, "Short Twitter copy.");
      assert.equal(homeMeta.openGraph?.description, "Continuous website monitoring.");

      const unknownPresetMeta = buildSocialMetadata({
        title: "Fallback Check",
        description: "Ensures invalid runtime preset falls back safely.",
        path: "/fallback",
        // @ts-expect-error testing runtime safety with invalid preset
        preset: "nonexistentPreset",
      });
      assert.equal(
        unknownPresetMeta.openGraph?.images?.[0]?.url,
        "https://staging.sitesecura.com/og/sitesecura-home-v2.png"
      );
    }
  );
});

test("buildArticleMetadata preserves og_image -> featured_media -> featured_image -> blog precedence and rejects unsafe URLs", () => {
  withEnv(
    {
      NODE_ENV: "production",
      NEXT_PUBLIC_SITE_URL: undefined,
      NEXT_PUBLIC_APP_URL: undefined,
    },
    () => {
      const basePost = {
        id: "1",
        title: "HTTP Headers Guide",
        slug: "http-headers-guide",
        content: "Body content for meta description generation.",
        status: "published",
      };

      const withUnsafeOg = buildArticleMetadata({
        ...basePost,
        og_image: "https://external.example.com/no-extension",
        featured_media: {
          id: "m1",
          public_url: "https://sitesecura.com/api/v1/media/header-card",
          width: 1200,
          height: 630,
          alt_text: "Header security guide card",
        },
      });
      assert.equal(
        withUnsafeOg.openGraph?.images?.[0]?.url,
        "https://sitesecura.com/api/v1/media/header-card"
      );

      const dynamicBlogFallback = buildArticleMetadata({
        ...basePost,
        featured_image: "https://sitesecura.com/logo.svg",
      });
      assert.equal(
        dynamicBlogFallback.openGraph?.images?.[0]?.url,
        "https://sitesecura.com/og/blog/http-headers-guide"
      );

      const draftBlogFallback = buildArticleMetadata({
        ...basePost,
        status: "draft",
        featured_image: "https://sitesecura.com/logo.svg",
      });
      assert.equal(
        draftBlogFallback.openGraph?.images?.[0]?.url,
        "https://sitesecura.com/og/sitesecura-blog-v2.png"
      );

      const resolved = resolveSocialImage(null, "blog");
      assert.equal(resolved.url, "https://sitesecura.com/og/sitesecura-blog-v2.png");
    }
  );
});

console.log("====================================================");
console.log(`OG2 TEST SUMMARY: ${passed} passed, ${failed} failed`);
console.log("====================================================");
if (failed > 0) process.exit(1);
