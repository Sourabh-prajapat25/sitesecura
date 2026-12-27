import { describe, it } from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

import { FEATURES_DATA } from "../apps/web/src/data/featuresData";
import { DOC_ARTICLES } from "../apps/web/src/components/docs/docsArticles";
import { DOC_TOOLS } from "../apps/web/src/components/docs/docsData";
import { GLOSSARY_TERMS } from "../apps/web/src/data/glossaryData";
import { FINDING_KNOWLEDGE_CATALOG } from "../apps/web/src/lib/blog/findingArticleMap";
import { buildArticleJsonLd, buildArticleMetadata } from "../apps/web/src/lib/seo";

const REPO_ROOT = fs.existsSync(path.join(process.cwd(), "apps/web"))
  ? process.cwd()
  : path.resolve(process.cwd(), "../..");
const WEB_SRC_DIR = path.join(REPO_ROOT, "apps/web/src");

function readRel(relPath: string): string {
  return fs.readFileSync(path.join(WEB_SRC_DIR, relPath), "utf8");
}

function collectFiles(dir: string, ext = ".tsx"): string[] {
  const out: string[] = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...collectFiles(full, ext));
    else if (entry.name.endsWith(ext)) out.push(full);
  }
  return out;
}

describe("SEO Phase 4 — Content Quality, Product Accuracy, Search Intent & Topical Authority", () => {
  it("aligns docs guides and docs hub scoring/workflows with actual backend implementation", () => {
    const docsPage = readRel("app/docs/page.tsx");
    assert.ok(!docsPage.includes("Grade A+"), "/docs should not reference non-existent Grade A+");
    assert.ok(!docsPage.includes("-30 points"), "/docs should not use fictional -30/-15 tier table");
    assert.ok(docsPage.includes("90–100 Excellent"));

    const scoresDoc = DOC_ARTICLES.find((a) => a.slug === "understanding-security-scores");
    assert.ok(scoresDoc);
    assert.ok(!scoresDoc.content.includes("Grade A+"));
    assert.ok(scoresDoc.content.includes("90–100 — Excellent"));
    assert.ok(scoresDoc.content.includes("Missing HSTS (`-8`)"));

    const addDomainsDoc = DOC_ARTICLES.find((a) => a.slug === "adding-and-verifying-domains");
    assert.ok(addDomainsDoc);
    assert.ok(
      !addDomainsDoc.content.includes("sitesecura-site-verification"),
      "Should not document non-existent DNS TXT verification tokens"
    );
    assert.ok(addDomainsDoc.content.includes("100 websites"));
    assert.ok(addDomainsDoc.content.includes("domain,name"));

    const monitoringDoc = DOC_ARTICLES.find((a) => a.slug === "scheduled-scans-and-alerts");
    assert.ok(monitoringDoc);
    assert.ok(!monitoringDoc.content.includes("Unlimited client domains"));
    assert.ok(!monitoringDoc.content.includes("Real-time webhook"));
    assert.ok(monitoringDoc.content.includes("100 websites"));

    const agencyDoc = DOC_ARTICLES.find((a) => a.slug === "team-roles-and-whitelabeling");
    assert.ok(agencyDoc);
    assert.ok(!agencyDoc.content.includes("domain,client_name,tags"));
    assert.ok(agencyDoc.content.includes("domain,name"));
  });

  it("ensures homepage, tools, features, and solutions avoid unsupported capability or statistic claims", () => {
    const scoreSection = readRel("components/home/SecurityScoreSection.tsx");
    assert.ok(!scoreSection.includes("24 specific checks"));
    assert.ok(!scoreSection.includes("Directory listing enabled (-15 pts)"));
    assert.ok(scoreSection.includes("Missing CSP (-8 pts)"));

    const findingsShowcase = readRel("components/home/FindingsShowcase.tsx");
    assert.ok(!findingsShowcase.includes('scoreImpact: "-10 pts",\n      summary:\n        "No Content-Security-Policy'));
    assert.ok(findingsShowcase.includes("Missing DMARC Record"));

    const reportsSection = readRel("components/home/ReportsAgencySection.tsx");
    assert.ok(!reportsSection.includes("cryptographically signed security seal"));
    assert.ok(reportsSection.includes("70+ security score"));

    const cspPage = readRel("app/tools/csp-policy-analyzer/page.tsx");
    const robotsPage = readRel("app/tools/robots-sitemap-checker/page.tsx");
    const secTxtPage = readRel("app/tools/security-txt-validator/page.tsx");
    const cspResults = readRel("components/tools/csp-policy/CspPolicyResults.tsx");
    for (const src of [cspPage, robotsPage, secTxtPage, cspResults]) {
      assert.ok(!src.includes("open ports"), "Public passive scanner tools must not claim port scanning");
    }
    assert.ok(!secTxtPage.includes("exposed administration panels"));
    assert.ok(!cspPage.includes("DKIM"));

    assert.equal(FEATURES_DATA["verified-badge"].seoDescription.includes("70+ score"), true);
    assert.ok(!JSON.stringify(FEATURES_DATA["verified-badge"]).includes("75+"));
    assert.ok(!JSON.stringify(FEATURES_DATA["scan-comparison"]).includes("exact before-and-after HTTP header strings"));
    assert.ok(!JSON.stringify(FEATURES_DATA["change-notifications"]).includes("in real time"));
    assert.ok(!JSON.stringify(FEATURES_DATA["monthly-security-digest"]).includes("on the first of every month"));

    const ecomSrc = readRel("app/solutions/ecommerce/page.tsx");
    const smbSrc = readRel("app/solutions/small-businesses/page.tsx");
    assert.ok(!ecomSrc.includes("over 80%"));
    assert.ok(!smbSrc.includes("up to 85%"));
  });

  it("ensures internal cluster links point to valid canonical routes and published blog slugs", () => {
    const toolHrefs = new Set(DOC_TOOLS.map((t) => t.href));
    for (const expected of [
      "/tools/website-security-checker",
      "/tools/security-headers-checker",
      "/tools/email-security-checker",
      "/tools/ssl-checker",
      "/tools/dns-checker",
      "/tools/http-status-checker",
      "/tools/csp-policy-analyzer",
      "/tools/robots-sitemap-checker",
      "/tools/security-txt-validator",
      "/docs/tools/security-config-generator",
    ]) {
      assert.ok(toolHrefs.has(expected), `DOC_TOOLS missing ${expected}`);
    }

    const cspPage = readRel("app/tools/csp-policy-analyzer/page.tsx");
    const secTxtPage = readRel("app/tools/security-txt-validator/page.tsx");
    const cspResults = readRel("components/tools/csp-policy/CspPolicyResults.tsx");
    assert.ok(!cspPage.includes('href="/resources"\n                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-slate-800'));
    assert.ok(cspPage.includes('href="/tools"'));
    assert.ok(secTxtPage.includes('href="/tools"'));
    assert.ok(cspResults.includes('href="/tools"'));

    for (const mapping of Object.values(FINDING_KNOWLEDGE_CATALOG)) {
      assert.notEqual(mapping.activeSlug, "website-security-checklist-12-things-every-website-should-check");
      assert.notEqual(mapping.activeSlug, "website-vulnerability-scanning-guide");
    }

    const blogPage = readRel("app/blog/page.tsx");
    assert.ok(blogPage.includes('href: "/glossary"'));
    assert.ok(blogPage.includes('href: "/resources"'));
    assert.ok(blogPage.includes('href: "/solutions/agencies"'));

    const resourcesPage = readRel("app/resources/page.tsx");
    assert.ok(resourcesPage.includes('href="/features"'));
    assert.ok(resourcesPage.includes('href="/solutions/agencies"'));
    assert.ok(resourcesPage.includes('href="/pricing"'));

    const aboutPage = readRel("app/about/page.tsx");
    assert.ok(aboutPage.includes('href="/docs/getting-started/understanding-security-scores"'));

    const partnersPage = readRel("app/partners/page.tsx");
    assert.ok(!partnersPage.includes('href="/partner/dashboard"'));
    assert.ok(partnersPage.includes('href="/docs/agency/team-roles-and-whitelabeling"'));
  });

  it("validates structured data consistency, organization attribution, valid logos, and zero fake ratings", () => {
    const genPage = readRel("app/docs/tools/security-config-generator/page.tsx");
    assert.ok(!genPage.includes("/logo.png"));
    assert.ok(genPage.includes("/brand/sitesecura-logo.png"));
    assert.ok(genPage.includes('href="/tools/csp-policy-analyzer"'));

    const docSlugPage = readRel("app/docs/[category]/[slug]/page.tsx");
    assert.ok(docSlugPage.includes("security-checks-catalog"));
    assert.ok(docSlugPage.includes("monitoring-and-alerts"));
    assert.ok(docSlugPage.includes("agency-and-whitelabeling"));
    assert.ok(docSlugPage.includes('"@type": "Organization"'));
    assert.ok(docSlugPage.includes("SiteSecura Security Engineering"));

    const featureLayout = readRel("components/features/FeaturePageLayout.tsx");
    assert.ok(featureLayout.includes("lowestOfferPrice"));
    assert.ok(featureLayout.includes("featureOfferCount"));

    const glossaryPage = readRel("app/glossary/page.tsx");
    assert.ok(glossaryPage.includes('"@type": "DefinedTermSet"'));
    assert.ok(glossaryPage.includes("DefinedTerm"));
    assert.ok(GLOSSARY_TERMS.length >= 65);

    const samplePost = {
      id: 1,
      slug: "what-is-website-security-beginners-guide",
      title: "What Is Website Security?",
      excerpt: "Beginner security overview.",
      content: "## Basics\n\nHTTPS encrypts transport.",
      status: "published" as const,
      published_at: "2026-12-01T00:00:00Z",
      updated_at: "2026-12-10T00:00:00Z",
      created_at: "2026-12-01T00:00:00Z",
      author: { id: 1, name: "SiteSecura Security Engineering" },
      canonical_url: "https://sitesecura.com/blog/what-is-website-security-beginners-guide",
    };
    const meta = buildArticleMetadata(samplePost as any);
    assert.equal((meta.openGraph as any)?.url, "https://sitesecura.com/blog/what-is-website-security-beginners-guide");
    const jsonLd = buildArticleJsonLd(samplePost as any);
    assert.equal(jsonLd.author["@type"], "Organization");

    // Verify no fabricated Review or AggregateRating schemas anywhere in public web src
    const allFiles = collectFiles(path.join(WEB_SRC_DIR, "app")).concat(collectFiles(path.join(WEB_SRC_DIR, "components")));
    for (const file of allFiles) {
      const text = fs.readFileSync(file, "utf8");
      assert.ok(!text.includes('"AggregateRating"') && !text.includes('"@type": "Review"'), `Unexpected rating schema in ${file}`);
    }
  });

  it("preserves Phase 3 performance architecture, server markdown, optimized logo, and accessibility polish", () => {
    const docsLayout = readRel("components/docs/DocsArticleLayout.tsx");
    assert.ok(docsLayout.includes("ServerMarkdownRenderer"));
    assert.ok(!docsLayout.includes("@/components/MarkdownRenderer"));
    assert.ok(docsLayout.includes("text-sky-700 bg-sky-50"));
    assert.ok(!docsLayout.includes("text-[11px] font-semibold text-sky-600"));
    assert.ok(docsLayout.includes("text-slate-600 group-hover:text-sky-700"));

    const docsSidebar = readRel("components/docs/DocsSidebar.tsx");
    assert.ok(docsSidebar.includes("next/dynamic"));
    assert.ok(docsSidebar.includes("text-slate-600"));

    const brandLogo = readRel("components/BrandLogo.tsx");
    assert.ok(!brandLogo.startsWith('"use client"'));
    assert.ok(brandLogo.includes('/brand/sitesecura-logo.png'));

    const planAvail = readRel("components/features/FeaturePlanAvailability.tsx");
    assert.ok(!planAvail.includes("bg-sky-500 hover:bg-sky-400 text-white"));
    assert.ok(!planAvail.includes("text-slate-500"));
  });
});
