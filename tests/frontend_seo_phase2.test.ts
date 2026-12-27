import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import { PRICING_PLANS } from "../apps/web/src/lib/constants";
import { FEATURES_DATA } from "../apps/web/src/data/featuresData";
import { DOC_ARTICLES } from "../apps/web/src/components/docs/docsArticles";
import { GET as getDocsSitemap } from "../apps/web/src/app/sitemap-docs.xml/route";
import { GET as getToolsSitemap } from "../apps/web/src/app/sitemap-tools.xml/route";
import { GET as getFeaturesSitemap } from "../apps/web/src/app/sitemap-features.xml/route";
import { GET as getStaticSitemap } from "../apps/web/src/app/sitemap-static.xml/route";
import { GET as getSolutionsSitemap } from "../apps/web/src/app/sitemap-solutions.xml/route";

const REPO_ROOT = fs.existsSync(path.join(process.cwd(), "apps/web"))
  ? process.cwd()
  : path.resolve(process.cwd(), "../..");
const WEB_APP_DIR = path.join(REPO_ROOT, "apps/web/src/app");
const WEB_SRC_DIR = path.join(REPO_ROOT, "apps/web/src");

function readRel(relPath: string): string {
  return fs.readFileSync(path.join(WEB_SRC_DIR, relPath), "utf8");
}

describe("SEO Phase 2 — Platform Titles & Meta Descriptions", () => {
  it("keeps updated hub and tool titles unique and <= 65 chars", () => {
    const routes = [
      "app/tools/page.tsx",
      "app/glossary/page.tsx",
      "app/resources/page.tsx",
      "app/tools/ssl-checker/page.tsx",
      "app/tools/security-headers-checker/page.tsx",
      "app/tools/email-security-checker/page.tsx",
    ];
    const seen = new Set<string>();
    for (const rel of routes) {
      const src = readRel(rel);
      const match = src.match(/title:\s*"([^"]+)"/);
      assert.ok(match, `Missing title in ${rel}`);
      assert.ok(
        match[1].length <= 65,
        `${rel} title too long (${match[1].length}): ${match[1]}`
      );
      assert.ok(
        match[1].endsWith("| SiteSecura"),
        `${rel} should use consistent | SiteSecura suffix: ${match[1]}`
      );
      assert.ok(!seen.has(match[1]), `Duplicate title: ${match[1]}`);
      seen.add(match[1]);
    }
  });

  it("maintains informative 70-165 char meta descriptions on key public pages", () => {
    for (const rel of [
      "app/page.tsx",
      "app/about/page.tsx",
      "app/features/page.tsx",
      "app/cookies/page.tsx",
    ]) {
      const src = readRel(rel);
      const m = src.match(/description:\s*(?:\r?\n\s*)?"([^"]+)"/);
      assert.ok(m, `Missing description in ${rel}`);
      assert.ok(
        m[1].length >= 70 && m[1].length <= 165,
        `${rel} description length (${m[1].length}) out of 70-165 range: ${m[1]}`
      );
    }
  });

  it("assigns distinct private descriptions and noindex to auth/billing/onboarding layouts", () => {
    const descs = new Set<string>();
    for (const rel of [
      "app/auth/layout.tsx",
      "app/billing/layout.tsx",
      "app/onboarding/layout.tsx",
    ]) {
      const src = readRel(rel);
      assert.match(src, /index:\s*false/);
      assert.match(src, /follow:\s*false/);
      const m = src.match(/description:\s*"([^"]+)"/);
      assert.ok(m && m[1].length >= 30, `Missing private description in ${rel}`);
      assert.ok(!descs.has(m[1]), `Duplicate layout description in ${rel}`);
      descs.add(m[1]);
    }
  });

  it("preserves title.template in blog/layout.tsx so blog/[slug] emits | SiteSecura", () => {
    const src = readRel("app/blog/layout.tsx");
    assert.match(src, /template:\s*"%s \| SiteSecura"/);
  });
});

describe("SEO Phase 2 — Schema Accuracy, Heading Semantics & Links", () => {
  it("aligns AggregateOffer.highPrice on /features with PRICING_PLANS monthly USD pricing", () => {
    const featuresPageSrc = readRel("app/features/page.tsx");
    const maxMonthly = Math.max(...PRICING_PLANS.map((p) => p.monthlyPrice));
    assert.equal(maxMonthly, 99);
    assert.ok(!featuresPageSrc.includes('highPrice: "990"'));
    assert.ok(featuresPageSrc.includes('highPrice: "99"'));
  });

  it("removes skipped heading levels in solutions, csp analyzer, and verification pages", () => {
    const smallBiz = readRel("app/solutions/small-businesses/page.tsx");
    assert.ok(smallBiz.includes('<h2 className="text-lg font-bold text-slate-900">Good Website Security Posture</h2>'));
    assert.ok(!smallBiz.includes('<h3 className="text-lg font-bold text-slate-900">Good Website Security Posture</h3>'));

    const ecom = readRel("app/solutions/ecommerce/page.tsx");
    assert.ok(ecom.includes('<h2 className="text-base font-bold text-slate-900">E-Commerce Security Hygiene Status</h2>'));
    assert.ok(ecom.includes('<h2 className="text-2xl font-extrabold text-white">'));

    const csp = readRel("app/tools/csp-policy-analyzer/page.tsx");
    assert.ok(csp.includes('<h3 className="text-xs sm:text-sm font-bold text-slate-900">{s.step}</h3>'));

    const verified = readRel("app/verified/[token]/page.tsx");
    assert.ok(verified.includes('<h2 className="text-base sm:text-lg font-bold">'));
  });

  it("gates above-the-fold BrandLogo priority and links /refunds in Footer", () => {
    const logoSrc = readRel("components/BrandLogo.tsx");
    assert.ok(logoSrc.includes("priority = false"));
    assert.ok(logoSrc.includes("priority={priority}"));

    const navbarSrc = readRel("components/Navbar.tsx");
    assert.ok(navbarSrc.includes('<BrandLogo variant="dark-text" size="md" priority />'));

    const footerSrc = readRel("components/Footer.tsx");
    assert.ok(footerSrc.includes('href="/refunds"'));
    assert.ok(!footerSrc.includes("priority"));
  });

  it("covers all active features and docs cleanly across sitemaps without redirects or noindex leaks", async () => {
    const featuresSitemap = readRel("app/sitemap-features.xml/route.ts");
    for (const slug of Object.keys(FEATURES_DATA)) {
      assert.ok(
        featuresSitemap.includes(`/features/${slug}`),
        `Missing active feature in sitemap-features.xml: ${slug}`
      );
    }
    const docsRes = await getDocsSitemap();
    const docsXml = await docsRes.text();
    for (const art of DOC_ARTICLES) {
      assert.ok(
        docsXml.includes(`/docs/${art.category}/${art.slug}`),
        `Missing doc in sitemap-docs.xml output: ${art.slug}`
      );
    }
    for (const [name, getter] of [
      ["sitemap-static.xml", getStaticSitemap],
      ["sitemap-tools.xml", getToolsSitemap],
      ["sitemap-docs.xml", getDocsSitemap],
      ["sitemap-features.xml", getFeaturesSitemap],
      ["sitemap-solutions.xml", getSolutionsSitemap],
    ] as const) {
      const xml = await (await getter()).text();
      for (const excluded of [
        "/scan-hero",
        "/tools/dns-lookup",
        "/features/white-label-pdf-reports",
        "/accept-invite",
        "/billing/",
        "/onboarding/",
        "/auth/",
        "/partner/dashboard",
        "/dashboard/",
        "/admin/",
      ]) {
        assert.ok(!xml.includes(excluded), `${name} must exclude ${excluded}`);
      }
    }
  });
});
