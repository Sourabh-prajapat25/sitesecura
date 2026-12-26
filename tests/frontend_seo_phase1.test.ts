import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { DOC_ARTICLES } from "../apps/web/src/components/docs/docsArticles";
import {
  buildArticleMetadata,
  buildBlogListingMetadata,
  buildSocialMetadata,
} from "../apps/web/src/lib/seo";
import {
  hasTopLevelMarkdownH1,
  resolveMarkdownHeadingLevel,
} from "../apps/web/src/components/blog/blogUtils";
import { ServerMarkdownRenderer } from "../apps/web/src/components/ServerMarkdownRenderer";
import { PricingHeroSection } from "../apps/web/src/components/pricing/PricingHeroSection";
import robots from "../apps/web/src/app/robots";

const REPO_ROOT = fs.existsSync(path.join(process.cwd(), "apps/web"))
  ? process.cwd()
  : path.resolve(process.cwd(), "../..");
const WEB_APP_DIR = path.join(REPO_ROOT, "apps/web/src/app");

function walkFiles(dir: string, predicate: (file: string) => boolean): string[] {
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      out.push(...walkFiles(full, predicate));
    } else if (predicate(full)) {
      out.push(full);
    }
  }
  return out;
}

describe("SEO Phase 1 — Documentation & Platform Titles", () => {
  it("renders unique, concise <= 65 char titles for every docs article", () => {
    const seen = new Set<string>();
    for (const article of DOC_ARTICLES) {
      const resolved = article.seoTitle || `${article.title} | SiteSecura Docs`;
      assert.ok(
        resolved.length <= 65,
        `Docs title too long (${resolved.length}): ${resolved}`
      );
      assert.ok(
        !resolved.includes("| SiteSecura Documentation"),
        `Legacy verbose docs suffix remained on ${article.slug}`
      );
      assert.ok(!seen.has(resolved), `Duplicate docs title: ${resolved}`);
      seen.add(resolved);
    }
  });

  it("ensures security-config-generator has concise title and description", () => {
    const genSrc = fs.readFileSync(
      path.join(WEB_APP_DIR, "docs/tools/security-config-generator/page.tsx"),
      "utf8"
    );
    const titleMatch = genSrc.match(/title:\s*"([^"]+)"/);
    const descMatch = genSrc.match(/description:\s*\n?\s*"([^"]+)"/);
    assert.ok(titleMatch, "Missing title in security-config-generator");
    assert.ok(descMatch, "Missing description in security-config-generator");
    assert.ok(
      titleMatch[1].length <= 65,
      `security-config-generator title too long (${titleMatch[1].length})`
    );
    assert.ok(
      descMatch[1].length <= 160,
      `security-config-generator description too long (${descMatch[1].length})`
    );
    assert.ok(genSrc.includes("absoluteTitle: true"));
  });

  it("prevents duplicated '| SiteSecura' suffixes across all public pages and layouts", () => {
    const files = walkFiles(WEB_APP_DIR, (f) => f.endsWith("page.tsx") || f.endsWith("layout.tsx"));
    for (const file of files) {
      const rel = path.relative(WEB_APP_DIR, file).replace(/\\/g, "/");
      if (
        rel === "layout.tsx" ||
        rel.startsWith("admin/") ||
        rel.startsWith("dashboard/") ||
        rel.startsWith("partner/")
      ) {
        continue;
      }
      const src = fs.readFileSync(file, "utf8");
      if (!src.includes("export const metadata") && !src.includes("generateMetadata")) {
        continue;
      }
      const stringTitleMatch = src.match(/title:\s*"([^"]*\|\s*SiteSecura[^"]*)"/);
      if (stringTitleMatch) {
        const usesAbsolute =
          src.includes("absoluteTitle: true") || src.includes("title: { absolute:");
        assert.ok(
          usesAbsolute,
          `${rel} passes plain string '${stringTitleMatch[1]}' without absolute/absoluteTitle`
        );
      }
    }
  });

  it("preserves single brand suffix in buildArticleMetadata and buildSocialMetadata", () => {
    const metaNoSuffix = buildArticleMetadata({
      id: "1",
      slug: "test-post",
      title: "HSTS Configuration Guide",
      seo_title: "HSTS Configuration Guide",
      content: "## Overview\nText",
      status: "published",
    });
    assert.equal(metaNoSuffix.title, "HSTS Configuration Guide");

    const metaWithSuffix = buildArticleMetadata({
      id: "2",
      slug: "test-post-2",
      title: "HSTS Guide | SiteSecura",
      seo_title: "HSTS Guide | SiteSecura",
      content: "## Overview\nText",
      status: "published",
    });
    assert.deepEqual(metaWithSuffix.title, { absolute: "HSTS Guide | SiteSecura" });

    const socialAbs = buildSocialMetadata({
      title: "Privacy Policy | SiteSecura",
      description: "Privacy policy details.",
      path: "/privacy",
      absoluteTitle: true,
    });
    assert.deepEqual(socialAbs.title, { absolute: "Privacy Policy | SiteSecura" });
  });
});

describe("SEO Phase 1 — Server-Rendered H1 & Auth/Pricing Boundaries", () => {
  it("renders PricingHeroSection with a single H1 outside Suspense", () => {
    const html = renderToStaticMarkup(React.createElement(PricingHeroSection));
    const h1Matches = html.match(/<h1\b[^>]*>[\s\S]*?<\/h1>/g) || [];
    assert.equal(h1Matches.length, 1);
    assert.ok(html.includes("Simple, Transparent Website Security Pricing"));

    const pricingPageSrc = fs.readFileSync(path.join(WEB_APP_DIR, "pricing/page.tsx"), "utf8");
    const heroIdx = pricingPageSrc.indexOf("<PricingHeroSection");
    const suspenseIdx = pricingPageSrc.indexOf("<Suspense");
    assert.ok(heroIdx > -1 && suspenseIdx > -1 && heroIdx < suspenseIdx);
  });

  it("renders visible H1 in AuthSplitLayout outside Suspense across auth pages", () => {
    const layoutSrc = fs.readFileSync(
      path.join(REPO_ROOT, "apps/web/src/components/auth/AuthSplitLayout.tsx"),
      "utf8"
    );
    const asideBlock = layoutSrc.split("<main")[0];
    const mainBlock = layoutSrc.split("<main")[1];
    assert.ok(!asideBlock.includes("<h1"), "AuthSplitLayout aside must not render a hidden desktop-only H1");
    assert.ok(mainBlock.includes("<h1"), "AuthSplitLayout main content must render visible H1");

    for (const authPage of [
      "login/page.tsx",
      "register/page.tsx",
      "forgot-password/page.tsx",
      "verify-email/page.tsx",
      "auth/action/page.tsx",
    ]) {
      const src = fs.readFileSync(path.join(WEB_APP_DIR, authPage), "utf8");
      const exportIdx = src.indexOf("export default function");
      assert.ok(exportIdx > -1);
      const exportBody = src.slice(exportIdx);
      assert.ok(
        exportBody.includes("<AuthSplitLayout") &&
          exportBody.indexOf("<AuthSplitLayout") < exportBody.indexOf("<Suspense"),
        `${authPage} must render AuthSplitLayout outside <Suspense>`
      );
    }
  });
});

describe("SEO Phase 1 — Markdown Heading Semantics", () => {
  it("detects unfenced H1 while ignoring hashes inside code fences", () => {
    assert.equal(hasTopLevelMarkdownH1("## Section\n```bash\n# comment\n```"), false);
    assert.equal(hasTopLevelMarkdownH1("# Article Subheading\n## Details"), true);
  });

  it("prevents duplicate H1 tags and shifts hierarchy cleanly only when needed", () => {
    assert.equal(
      resolveMarkdownHeadingLevel(1, { allowH1: false, hasTopLevelH1: true }),
      "h2"
    );
    assert.equal(
      resolveMarkdownHeadingLevel(2, { allowH1: false, hasTopLevelH1: true }),
      "h3"
    );
    assert.equal(
      resolveMarkdownHeadingLevel(2, { allowH1: false, hasTopLevelH1: false }),
      "h2"
    );
    assert.equal(
      resolveMarkdownHeadingLevel(1, { allowH1: true, hasTopLevelH1: true }),
      "h1"
    );

    const htmlWithTopH1 = renderToStaticMarkup(
      React.createElement(ServerMarkdownRenderer, {
        content: "# Body Title\n\n## Major Section\n\n```nginx\n# header comment\n```",
      })
    );
    assert.equal((htmlWithTopH1.match(/<h1\b/g) || []).length, 0);
    assert.ok(htmlWithTopH1.includes("<h2"));
    assert.ok(htmlWithTopH1.includes("<h3"));

    const htmlNormal = renderToStaticMarkup(
      React.createElement(ServerMarkdownRenderer, {
        content: "## Major Section\n\n### Subsection",
      })
    );
    assert.equal((htmlNormal.match(/<h1\b/g) || []).length, 0);
    assert.ok(htmlNormal.includes("<h2"));
    assert.ok(htmlNormal.includes("<h3"));
  });
});

describe("SEO Phase 1 — Robots, Invitations, Partners & Sitemaps", () => {
  it("protects /accept-invite with noindex/nofollow while remaining crawlable", () => {
    const inviteLayout = fs.readFileSync(
      path.join(WEB_APP_DIR, "accept-invite/layout.tsx"),
      "utf8"
    );
    assert.match(inviteLayout, /index:\s*false/);
    assert.match(inviteLayout, /follow:\s*false/);

    const robotsConfig = robots();
    const rule = Array.isArray(robotsConfig.rules) ? robotsConfig.rules[0] : robotsConfig.rules;
    const disallowed = Array.isArray(rule.disallow) ? rule.disallow : [rule.disallow || ""];
    assert.ok(!disallowed.includes("/accept-invite"), "/accept-invite must remain crawlable so bots read noindex");
    assert.ok(disallowed.includes("/partner/"));
    assert.ok(disallowed.includes("/dashboard/"));
    assert.ok(disallowed.includes("/admin/"));
  });

  it("routes public partner login CTA through /login redirect instead of blocked /partner/dashboard", () => {
    const partnersSrc = fs.readFileSync(path.join(WEB_APP_DIR, "partners/page.tsx"), "utf8");
    assert.ok(!partnersSrc.includes('href="/partner/dashboard"'));
    assert.ok(partnersSrc.includes('href="/login?redirect=%2Fpartner%2Fdashboard"'));
  });

  it("keeps auth pages noindex, canonicalized, and excluded from sitemaps", () => {
    for (const [route, canon] of [
      ["login/layout.tsx", "/login"],
      ["register/layout.tsx", "/register"],
    ] as const) {
      const src = fs.readFileSync(path.join(WEB_APP_DIR, route), "utf8");
      assert.match(src, /index:\s*false/);
      assert.match(src, /follow:\s*true/);
      assert.ok(src.includes(`canonical: "${canon}"`));
    }

    const sitemapFiles = walkFiles(WEB_APP_DIR, (f) => path.basename(f) === "route.ts" && f.includes("sitemap"));
    assert.ok(sitemapFiles.length >= 7);
    for (const smFile of sitemapFiles) {
      const src = fs.readFileSync(smFile, "utf8");
      for (const excluded of ["/login", "/register", "/accept-invite", "/partner/dashboard", "/dashboard"]) {
        assert.ok(!src.includes(excluded), `${path.basename(path.dirname(smFile))} must exclude ${excluded}`);
      }
    }

    const qMeta = buildBlogListingMetadata({ q: "hsts" });
    assert.deepEqual(qMeta.robots, { index: false, follow: true });
    assert.equal(qMeta.alternates?.canonical, "http://localhost:3000/blog");
  });
});
