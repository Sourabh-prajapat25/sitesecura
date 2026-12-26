import { test, expect } from "@playwright/test";

const WEB_URL = (process.env.SOCIAL_WEB_URL || "http://127.0.0.1:3011").replace(/\/+$/, "");

function extractMetaMap(html: string): {
  title: string;
  canonicals: string[];
  metaByKey: Record<string, string[]>;
} {
  const titleMatch = html.match(/<title[^>]*>([^<]*)<\/title>/i);
  const title = titleMatch ? titleMatch[1].trim() : "";

  const canonicals: string[] = [];
  const canonicalRegex = /<link\b[^>]*rel=["']canonical["'][^>]*>/gi;
  for (const tag of html.match(canonicalRegex) || []) {
    const href = tag.match(/href=["']([^"']+)["']/i);
    if (href) canonicals.push(href[1]);
  }

  const metaByKey: Record<string, string[]> = {};
  const metaRegex = /<meta\b[^>]*>/gi;
  for (const tag of html.match(metaRegex) || []) {
    const attrName =
      tag.match(/(?:property|name)=["']([^"']+)["']/i)?.[1]?.toLowerCase() || "";
    const content = tag.match(/content=["']([^"']*)["']/i)?.[1] ?? "";
    if (attrName) {
      metaByKey[attrName] = metaByKey[attrName] || [];
      metaByKey[attrName].push(content);
    }
  }

  return { title, canonicals, metaByKey };
}

const PUBLIC_PAGES_EXPECTING_IMAGES = [
  { path: "/", expectedPath: "", expectedImageSuffix: "/og/sitesecura-home-v2.png" },
  { path: "/pricing", expectedPath: "/pricing", expectedImageSuffix: "/og/sitesecura-pricing-v2.png" },
  { path: "/about", expectedPath: "/about", expectedImageSuffix: "/og/sitesecura-company-v2.png" },
  { path: "/features", expectedPath: "/features", expectedImageSuffix: "/og/sitesecura-features-v2.png" },
  {
    path: "/features/ai-security-advisor",
    expectedPath: "/features/ai-security-advisor",
    expectedImageSuffix: "/og/sitesecura-ai-advisor-v2.png",
  },
  {
    path: "/features/pdf-security-reports",
    expectedPath: "/features/pdf-security-reports",
    expectedImageSuffix: "/og/sitesecura-reports-v2.png",
  },
  {
    path: "/features/scan-comparison",
    expectedPath: "/features/scan-comparison",
    expectedImageSuffix: "/og/sitesecura-reports-v2.png",
  },
  {
    path: "/features/agency-support",
    expectedPath: "/features/agency-support",
    expectedImageSuffix: "/og/sitesecura-agency-v2.png",
  },
  {
    path: "/features/automated-monitoring",
    expectedPath: "/features/automated-monitoring",
    expectedImageSuffix: "/og/sitesecura-monitoring-v2.png",
  },
  { path: "/partners", expectedPath: "/partners", expectedImageSuffix: "/og/sitesecura-partners-v2.png" },
  { path: "/partners/apply", expectedPath: "/partners/apply", expectedImageSuffix: "/og/sitesecura-partners-v2.png" },
  { path: "/tools", expectedPath: "/tools", expectedImageSuffix: "/og/sitesecura-tools-v2.png" },
  { path: "/tools/ssl-checker", expectedPath: "/tools/ssl-checker", expectedImageSuffix: "/og/sitesecura-tools-v2.png" },
  {
    path: "/tools/website-security-checker",
    expectedPath: "/tools/website-security-checker",
    expectedImageSuffix: "/og/sitesecura-scanner-v2.png",
  },
  { path: "/blog", expectedPath: "/blog", expectedImageSuffix: "/og/sitesecura-blog-v2.png" },
  { path: "/docs", expectedPath: "/docs", expectedImageSuffix: "/og/sitesecura-docs-v2.png" },
  {
    path: "/docs/getting-started/first-security-scan",
    expectedPath: "/docs/getting-started/first-security-scan",
    expectedImageSuffix: "/og/docs/getting-started/first-security-scan",
  },
  {
    path: "/docs/security-checks/http-security-headers",
    expectedPath: "/docs/security-checks/http-security-headers",
    expectedImageSuffix: "/og/docs/security-checks/http-security-headers",
  },
  {
    path: "/solutions/agencies",
    expectedPath: "/solutions/agencies",
    expectedImageSuffix: "/og/sitesecura-agency-v2.png",
  },
  { path: "/resources", expectedPath: "/resources", expectedImageSuffix: "/og/sitesecura-docs-v2.png" },
  { path: "/glossary", expectedPath: "/glossary", expectedImageSuffix: "/og/sitesecura-docs-v2.png" },
  { path: "/contact", expectedPath: "/contact", expectedImageSuffix: "/og/sitesecura-company-v2.png" },
  { path: "/status", expectedPath: "/status", expectedImageSuffix: "/og/sitesecura-status-v2.png" },
  { path: "/privacy", expectedPath: "/privacy", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
  { path: "/terms", expectedPath: "/terms", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
  { path: "/cookies", expectedPath: "/cookies", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
  { path: "/refunds", expectedPath: "/refunds", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
  { path: "/fair-usage", expectedPath: "/fair-usage", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
  {
    path: "/authorized-scanning",
    expectedPath: "/authorized-scanning",
    expectedImageSuffix: "/og/sitesecura-trust-v2.png",
  },
  {
    path: "/responsible-disclosure",
    expectedPath: "/responsible-disclosure",
    expectedImageSuffix: "/og/sitesecura-trust-v2.png",
  },
  { path: "/security", expectedPath: "/security", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
  {
    path: "/service-availability",
    expectedPath: "/service-availability",
    expectedImageSuffix: "/og/sitesecura-trust-v2.png",
  },
  { path: "/subprocessors", expectedPath: "/subprocessors", expectedImageSuffix: "/og/sitesecura-trust-v2.png" },
];

test.describe("SOCIAL-A1 SSR Social Metadata & Crawler Verification", () => {
  for (const route of PUBLIC_PAGES_EXPECTING_IMAGES) {
    test(`SSR raw HTML exposes clean Open Graph, Twitter Card & single canonical on ${route.path}`, async ({
      request,
    }) => {
      const resp = await request.get(`${WEB_URL}${route.path}`);
      expect(resp.status(), `Unexpected HTTP status for ${route.path}`).toBe(200);
      const html = await resp.text();
      const { title, canonicals, metaByKey } = extractMetaMap(html);

      expect(title.length).toBeGreaterThan(5);
      expect(canonicals.length, `${route.path} duplicate canonicals`).toBe(1);
      expect(canonicals[0]).toBe(`https://sitesecura.com${route.expectedPath}`);

      expect(metaByKey["og:title"]?.length).toBe(1);
      if (route.path !== "/") {
        expect(metaByKey["og:title"][0]).not.toBe(
          "SiteSecura — Website Security Should Be Simple"
        );
      }
      expect(metaByKey["og:description"]?.length).toBe(1);
      expect(metaByKey["og:url"]?.length).toBe(1);
      expect(metaByKey["og:url"][0]).toBe(`https://sitesecura.com${route.expectedPath}`);
      expect(metaByKey["og:site_name"]?.[0]).toBe("SiteSecura");
      expect(metaByKey["og:type"]?.[0]).toBeTruthy();

      expect(metaByKey["og:image"]?.length).toBe(1);
      const ogImg = metaByKey["og:image"][0];
      expect(ogImg).toBe(`https://sitesecura.com${route.expectedImageSuffix}`);
      expect(ogImg).not.toMatch(/\.svg($|\?)/i);
      expect(metaByKey["og:image:width"]?.[0]).toBe("1200");
      expect(metaByKey["og:image:height"]?.[0]).toBe("630");

      expect(metaByKey["twitter:card"]?.length).toBe(1);
      expect(metaByKey["twitter:card"][0]).toBe("summary_large_image");
      expect(metaByKey["twitter:title"]?.length).toBe(1);
      expect(metaByKey["twitter:description"]?.length).toBe(1);
      expect(metaByKey["twitter:image"]?.length).toBe(1);
      expect(metaByKey["twitter:image"][0]).toBe(
        `https://sitesecura.com${route.expectedImageSuffix}`
      );
    });
  }

  test("Dynamic blog article with featured raster media uses article image; article without falls back to branded PNG", async ({
    request,
  }) => {
    const withMediaResp = await request.get(`${WEB_URL}/blog/raster-security-guide`);
    expect(withMediaResp.status()).toBe(200);
    const withMediaMeta = extractMetaMap(await withMediaResp.text());
    expect(withMediaMeta.metaByKey["og:type"]?.[0]).toBe("article");
    expect(withMediaMeta.metaByKey["og:image"]?.[0]).toBe(
      "https://sitesecura.com/api/v1/media/sample-og-thumb.png"
    );
    expect(withMediaMeta.metaByKey["twitter:image"]?.[0]).toBe(
      "https://sitesecura.com/api/v1/media/sample-og-thumb.png"
    );
    expect(withMediaMeta.canonicals).toEqual([
      "https://sitesecura.com/blog/raster-security-guide",
    ]);

    const fallbackResp = await request.get(`${WEB_URL}/blog/no-image-security-guide`);
    expect(fallbackResp.status()).toBe(200);
    const fallbackMeta = extractMetaMap(await fallbackResp.text());
    expect(fallbackMeta.metaByKey["og:type"]?.[0]).toBe("article");
    expect(fallbackMeta.metaByKey["og:image"]?.[0]).toBe(
      "https://sitesecura.com/og/blog/no-image-security-guide"
    );
    expect(fallbackMeta.metaByKey["twitter:image"]?.[0]).toBe(
      "https://sitesecura.com/og/blog/no-image-security-guide"
    );
  });

  test("OG4 dynamic docs image endpoints return public 1200x630 PNGs and 404 on invalid/missing slugs", async ({
    request,
  }) => {
    for (const docOgPath of [
      "/og/docs/getting-started/first-security-scan",
      "/og/docs/security-checks/http-security-headers",
      "/og/docs/monitoring/scheduled-scans-and-alerts",
      "/og/docs/agency/team-roles-and-whitelabeling",
    ]) {
      const resp = await request.get(`${WEB_URL}${docOgPath}`);
      expect(resp.status(), `${docOgPath} failed`).toBe(200);
      expect(resp.headers()["content-type"]).toContain("image/png");
      const body = await resp.body();
      expect(body.subarray(0, 8)).toEqual(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]));
      expect(body.readUInt32BE(16)).toBe(1200);
      expect(body.readUInt32BE(20)).toBe(630);
    }

    for (const badPath of [
      "/og/docs/getting-started/does-not-exist",
      "/og/docs/invalid-section/first-security-scan",
      "/og/blog/INVALID_SLUG!",
      "/og/resources/INVALID_SLUG!",
    ]) {
      const badResp = await request.get(`${WEB_URL}${badPath}`);
      expect(badResp.status(), `Expected 404 for ${badPath}`).toBe(404);
    }
  });

  test("Private and auth routes remain noindex in SSR HTML", async ({ request }) => {
    for (const privatePath of ["/dashboard", "/login"]) {
      const resp = await request.get(`${WEB_URL}${privatePath}`);
      expect(resp.status()).toBe(200);
      const { metaByKey } = extractMetaMap(await resp.text());
      const robots = (metaByKey["robots"] || []).join(",").toLowerCase();
      expect(robots).toContain("noindex");
    }
  });

  test("All /og/*.png assets and /robots.txt are publicly fetchable (HTTP 200) without auth", async ({
    request,
  }) => {
    const assets = [
      "/og/sitesecura-og.png",
      "/og/sitesecura-scanner-og.png",
      "/og/sitesecura-monitoring-og.png",
      "/og/sitesecura-pricing-og.png",
      "/og/sitesecura-blog-og.png",
      "/og/sitesecura-docs-og.png",
      "/og/sitesecura-home-v2.png",
      "/og/sitesecura-pricing-v2.png",
      "/og/sitesecura-features-v2.png",
      "/og/sitesecura-scanner-v2.png",
      "/og/sitesecura-monitoring-v2.png",
      "/og/sitesecura-ai-advisor-v2.png",
      "/og/sitesecura-reports-v2.png",
      "/og/sitesecura-agency-v2.png",
      "/og/sitesecura-partners-v2.png",
      "/og/sitesecura-tools-v2.png",
      "/og/sitesecura-blog-v2.png",
      "/og/sitesecura-docs-v2.png",
      "/og/sitesecura-company-v2.png",
      "/og/sitesecura-trust-v2.png",
      "/og/sitesecura-status-v2.png",
    ];
    for (const assetPath of assets) {
      const resp = await request.get(`${WEB_URL}${assetPath}`);
      expect(resp.status(), `${assetPath} failed`).toBe(200);
      expect(resp.headers()["content-type"]).toContain("image/png");
      const body = await resp.body();
      expect(body.subarray(0, 8)).toEqual(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]));
      const width = body.readUInt32BE(16);
      const height = body.readUInt32BE(20);
      expect(width).toBe(1200);
      expect(height).toBe(630);
    }

    const robotsResp = await request.get(`${WEB_URL}/robots.txt`);
    expect(robotsResp.status()).toBe(200);
    const robotsTxt = await robotsResp.text();
    expect(robotsTxt).toContain("Allow: /og/");
    expect(robotsTxt).toContain("Allow: /api/v1/media/");
    expect(robotsTxt).toContain("Disallow: /dashboard/");
  });

  test("Live browser render on homepage and pricing shows populated head social tags without errors", async ({
    page,
  }) => {
    const errors: string[] = [];
    page.on("pageerror", (err) => errors.push(err.message));

    await page.goto(`${WEB_URL}/`, { waitUntil: "domcontentloaded" });
    const homeOgImage = await page.locator('meta[property="og:image"]').getAttribute("content");
    const homeTwitterCard = await page.locator('meta[name="twitter:card"]').getAttribute("content");
    expect(homeOgImage).toBe("https://sitesecura.com/og/sitesecura-home-v2.png");
    expect(homeTwitterCard).toBe("summary_large_image");

    await page.goto(`${WEB_URL}/pricing`, { waitUntil: "domcontentloaded" });
    const pricingOgImage = await page.locator('meta[property="og:image"]').getAttribute("content");
    expect(pricingOgImage).toBe("https://sitesecura.com/og/sitesecura-pricing-v2.png");
    expect(errors).toEqual([]);
  });

  test("Partner Terms keeps noindex,follow while avoiding homepage Open Graph inheritance", async ({
    request,
  }) => {
    const resp = await request.get(`${WEB_URL}/partners/terms`);
    expect(resp.status()).toBe(200);
    const { canonicals, metaByKey } = extractMetaMap(await resp.text());
    expect(canonicals).toEqual(["https://sitesecura.com/partners/terms"]);
    expect(metaByKey["robots"]?.join(",")).toContain("noindex");
    expect(metaByKey["og:url"]?.[0]).toBe("https://sitesecura.com/partners/terms");
    expect(metaByKey["og:title"]?.[0]).toContain("Agency Partner Program Terms");
    expect(metaByKey["twitter:title"]?.[0]).toContain("Agency Partner Program Terms");
    expect(metaByKey["og:image"]?.[0]).toBe("https://sitesecura.com/og/sitesecura-trust-v2.png");
  });
});
