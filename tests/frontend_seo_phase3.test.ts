import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { ServerMarkdownRenderer } from "../apps/web/src/components/ServerMarkdownRenderer";
import { ScoreRing } from "../apps/web/src/components/ScoreRing";
import { CspDirectiveTable } from "../apps/web/src/components/tools/csp-policy/CspDirectiveTable";
import { FeatureDashboardPreview } from "../apps/web/src/components/features/FeatureDashboardPreview";
import { BrandLogo } from "../apps/web/src/components/BrandLogo";

const REPO_ROOT = fs.existsSync(path.join(process.cwd(), "apps/web"))
  ? process.cwd()
  : path.resolve(process.cwd(), "../..");
const WEB_SRC_DIR = path.join(REPO_ROOT, "apps/web/src");
const WEB_PUBLIC_DIR = path.join(REPO_ROOT, "apps/web/public");

function readRel(relPath: string): string {
  return fs.readFileSync(path.join(WEB_SRC_DIR, relPath), "utf8");
}

describe("SEO Phase 3 — Frontend Performance, Server Rendering & Core Web Vitals", () => {
  it("renders documentation articles and resources with ServerMarkdownRenderer instead of client MarkdownRenderer", () => {
    const docsLayoutSrc = readRel("components/docs/DocsArticleLayout.tsx");
    assert.ok(docsLayoutSrc.includes("ServerMarkdownRenderer"));
    assert.ok(!docsLayoutSrc.includes("@/components/MarkdownRenderer"));
    assert.ok(docsLayoutSrc.includes("sidebarArticles"));
    assert.ok(docsLayoutSrc.includes("sidebarCategoryMetas"));

    const resourceDetailSrc = readRel("app/resources/[slug]/page.tsx");
    assert.ok(resourceDetailSrc.includes("ServerMarkdownRenderer"));
    assert.ok(!resourceDetailSrc.includes("@/components/MarkdownRenderer"));
  });

  it("keeps full docsArticles markdown content out of DocsSidebar and lazy-loads DocsCommandPalette", () => {
    const sidebarSrc = readRel("components/docs/DocsSidebar.tsx");
    assert.ok(!sidebarSrc.includes("./docsArticles"));
    assert.ok(sidebarSrc.includes("next/dynamic"));
    assert.ok(sidebarSrc.includes('ssr: false'));
    assert.ok(sidebarSrc.includes("paletteOpen &&"));

    const docsClientSrc = readRel("components/docs/DocsClient.tsx");
    assert.ok(docsClientSrc.includes("next/dynamic"));
    assert.ok(docsClientSrc.includes('ssr: false'));
    assert.ok(docsClientSrc.includes("isPaletteOpen &&"));
  });

  it("renders ServerMarkdownRenderer headings, IDs, H1 downgrade protection, lists, tables, and code copy button", () => {
    const sampleMd = [
      "# Top H1 Downgraded",
      "",
      "## Security Headers Checklist",
      "",
      "- Enable Strict-Transport-Security",
      "- Enforce Content-Security-Policy",
      "",
      "| Header | Status |",
      "| :--- | :--- |",
      "| Strict-Transport-Security | Required |",
      "",
      "```nginx",
      'add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;',
      "```",
    ].join("\n");

    const html = renderToStaticMarkup(
      React.createElement(ServerMarkdownRenderer, {
        content: sampleMd,
        variant: "article",
        allowH1: false,
      })
    );

    assert.ok(!html.includes("<h1"), "ServerMarkdownRenderer should not emit <h1> when allowH1=false");
    assert.ok(html.includes("<h2"), "Downgraded heading must emit <h2>");
    assert.ok(
      html.includes('id="security-headers-checklist"'),
      "Section headings must preserve deterministic anchor IDs for DocsTableOfContents"
    );
    assert.ok(html.includes("<table"), "GFM table must render on server");
    assert.ok(html.includes("Strict-Transport-Security"), "Code and table content must be present in SSR HTML");
    assert.ok(html.includes("Copy"), "Code blocks must preserve interactive CodeBlockCopyButton");
  });

  it("fixes /pricing raw Suspense fallback heading hierarchy so H1 -> H2 -> H3 is preserved without JS", () => {
    const pricingPageSrc = readRel("app/pricing/page.tsx");
    assert.ok(pricingPageSrc.includes("PricingSuspenseFallback"));
    assert.ok(pricingPageSrc.includes("<Suspense fallback={<PricingSuspenseFallback />}>"));
    assert.ok(pricingPageSrc.includes("<PricingHeroSection />"));
    assert.ok(pricingPageSrc.includes('<h2'));
    assert.ok(pricingPageSrc.includes("Website Security Plans &amp; Billing"));
    assert.ok(pricingPageSrc.includes('<h3 className="text-xl font-extrabold text-slate-900">{planName}</h3>'));
  });

  it("serves optimized PNG BrandLogo as a Server Component while preserving legacy SVG asset on disk", () => {
    const brandLogoSrc = readRel("components/BrandLogo.tsx");
    assert.ok(!brandLogoSrc.startsWith('"use client"'), "BrandLogo should not carry 'use client'");
    assert.ok(brandLogoSrc.includes('src="/brand/sitesecura-logo.png"'));
    assert.ok(!brandLogoSrc.includes('src="/brand/sitesecura-logo.svg"'));
    assert.ok(brandLogoSrc.includes('sizes="40px"'));
    assert.ok(brandLogoSrc.includes("priority = false"));

    assert.ok(
      fs.existsSync(path.join(WEB_PUBLIC_DIR, "brand/sitesecura-logo.png")),
      "Optimized sitesecura-logo.png asset must exist"
    );
    assert.ok(
      fs.existsSync(path.join(WEB_PUBLIC_DIR, "brand/sitesecura-logo.svg")),
      "Legacy sitesecura-logo.svg must be preserved on disk for backward compatibility"
    );

    const htmlDefault = renderToStaticMarkup(React.createElement(BrandLogo, { size: "md" }));
    assert.ok(htmlDefault.includes("SiteSecura Logo"));
  });

  it("removes provably unnecessary 'use client' directives from pure presentational components", () => {
    const pureComponents = [
      "components/BrandLogo.tsx",
      "components/features/FeatureHero.tsx",
      "components/features/FeatureDashboardPreview.tsx",
      "components/ScoreRing.tsx",
      "components/tools/csp-policy/CspDirectiveTable.tsx",
    ];
    for (const rel of pureComponents) {
      const src = readRel(rel);
      assert.ok(
        !src.trimStart().startsWith('"use client"'),
        `${rel} should remain a pure Server-compatible component without 'use client'`
      );
    }

    const scoreHtml = renderToStaticMarkup(React.createElement(ScoreRing, { score: 88 }));
    assert.ok(scoreHtml.includes("88"));

    const previewHtml = renderToStaticMarkup(
      React.createElement(FeatureDashboardPreview, { featureId: "automated-monitoring" })
    );
    assert.ok(previewHtml.includes("bg-slate-900") && previewHtml.length > 100);

    const cspHtml = renderToStaticMarkup(
      React.createElement(CspDirectiveTable, {
        directives: [
          {
            name: "default-src",
            values: ["'self'"],
            riskLevel: "SAFE",
            explanation: "Restricts fallback sources to same origin.",
          },
        ],
      })
    );
    assert.ok(cspHtml.includes("default-src"));
  });
});
