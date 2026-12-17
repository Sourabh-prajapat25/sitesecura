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
  { path: "/", expectedPath: "", expectedImageSuffix: "/og/sitesecura-og.png" },
  { path: "/pricing", expectedPath: "/pricing", expectedImageSuffix: "/og/sitesecura-pricing-og.png" },
  { path: "/about", expectedPath: "/about", expectedImageSuffix: "/og/sitesecura-og.png" },
  { path: "/features", expectedPath: "/features", expectedImageSuffix: "/og/sitesecura-pricing-og.png" },
  {
    path: "/features/automated-monitoring",
    expectedPath: "/features/automated-monitoring",
    expectedImageSuffix: "/og/sitesecura-monitoring-og.png",
  },
  { path: "/tools", expectedPath: "/tools", expectedImageSuffix: "/og/sitesecura-scanner-og.png" },
  {
    path: "/tools/website-security-checker",
    expectedPath: "/tools/website-security-checker",
    expectedImageSuffix: "/og/sitesecura-scanner-og.png",
  },
  { path: "/blog", expectedPath: "/blog", expectedImageSuffix: "/og/sitesecura-blog-og.png" },
  { path: "/docs", expectedPath: "/docs", expectedImageSuffix: "/og/sitesecura-docs-og.png" },
  {
    path: "/docs/getting-started/first-security-scan",
    expectedPath: "/docs/getting-started/first-security-scan",
    expectedImageSuffix: "/og/sitesecura-docs-og.png",
  },
  {
    path: "/solutions/agencies",
    expectedPath: "/solutions/agencies",
    expectedImageSuffix: "/og/sitesecura-pricing-og.png",
  },
  { path: "/resources", expectedPath: "/resources", expectedImageSuffix: "/og/sitesecura-docs-og.png" },
  { path: "/glossary", expectedPath: "/glossary", expectedImageSuffix: "/og/sitesecura-docs-og.png" },
  { path: "/contact", expectedPath: "/contact", expectedImageSuffix: "/og/sitesecura-og.png" },
  { path: "/status", expectedPath: "/status", expectedImageSuffix: "/og/sitesecura-monitoring-og.png" },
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
      "https://sitesecura.com/og/sitesecura-blog-og.png"
    );
    expect(fallbackMeta.metaByKey["twitter:image"]?.[0]).toBe(
      "https://sitesecura.com/og/sitesecura-blog-og.png"
    );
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
    expect(homeOgImage).toBe("https://sitesecura.com/og/sitesecura-og.png");
    expect(homeTwitterCard).toBe("summary_large_image");

    await page.goto(`${WEB_URL}/pricing`, { waitUntil: "domcontentloaded" });
    const pricingOgImage = await page.locator('meta[property="og:image"]').getAttribute("content");
    expect(pricingOgImage).toBe("https://sitesecura.com/og/sitesecura-pricing-og.png");
    expect(errors).toEqual([]);
  });
});
