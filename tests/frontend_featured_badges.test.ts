import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const webRequire = createRequire(new URL("../apps/web/package.json", import.meta.url));
const React = webRequire("react") as typeof import("react");
const { renderToStaticMarkup } = webRequire("react-dom/server") as typeof import("react-dom/server");

import { FeaturedOnSection } from "../apps/web/src/components/FeaturedOnSection";
import {
  getHomepageFeaturedBadges,
  normalizePublicFeaturedBadges,
  sanitizePublicBadgeImageUrl,
  sanitizePublicListingUrl,
} from "../apps/web/src/lib/featured-badges";
import type { FeaturedBadgePublicItem } from "../apps/web/src/lib/api";

function makeBadge(overrides: Partial<FeaturedBadgePublicItem> = {}): FeaturedBadgePublicItem {
  return {
    id: "11111111-1111-1111-1111-111111111111",
    platform_name: "Directory Alpha",
    slug: "directory-alpha",
    eyebrow_text: "Featured on",
    listing_url: "https://directory-alpha.example.com/item/sitesecura",
    asset_type: "text_pill",
    image_url: null,
    alt_text: "Featured on Directory Alpha",
    surface_theme: "light",
    open_in_new_tab: true,
    rel_policy: "noopener noreferrer",
    display_order: 0,
    custom_emblem: null,
    ...overrides,
  };
}

describe("FeaturedOnSection & Public Featured Badges Integration", () => {
  it("renders nothing (null -> empty string) when zero active badges exist", () => {
    const html = renderToStaticMarkup(React.createElement(FeaturedOnSection, { badges: [] }));
    assert.equal(html, "");
  });

  it("renders single active badge statically without marquee cloning", () => {
    const html = renderToStaticMarkup(
      React.createElement(FeaturedOnSection, {
        badges: [makeBadge({ platform_name: "Launchtory", slug: "launchtory" })],
      })
    );
    assert.match(html, /id="featured-on"/);
    assert.match(html, /Launchtory/);
    assert.equal(html.includes("featured-marquee-clone"), false);
    assert.equal(html.includes("featured-marquee-track"), false);
  });

  it("renders two active badges statically in a balanced row without marquee cloning", () => {
    const html = renderToStaticMarkup(
      React.createElement(FeaturedOnSection, {
        badges: [
          makeBadge({ id: "1", slug: "a", platform_name: "Launched.tools", display_order: 0 }),
          makeBadge({ id: "2", slug: "b", platform_name: "Launchtory", display_order: 1 }),
        ],
      })
    );
    assert.match(html, /Launched\.tools/);
    assert.match(html, /Launchtory/);
    assert.equal(html.includes("featured-marquee-clone"), false);
  });

  it("renders 3+ active badges with accessible aria-hidden/tabIndex=-1 duplicate track", () => {
    const html = renderToStaticMarkup(
      React.createElement(FeaturedOnSection, {
        badges: [
          makeBadge({
            id: "1",
            slug: "launched-tools",
            platform_name: "Launched.tools",
            asset_type: "custom_emblem_text",
            custom_emblem: { emblem_kind: "launched_tools", display_title: "Featured on launched.tools", accent_bg: "#C6F94E" },
            display_order: 0,
          }),
          makeBadge({
            id: "2",
            slug: "launchtory",
            platform_name: "Launchtory",
            asset_type: "text_pill",
            display_order: 1,
          }),
          makeBadge({
            id: "3",
            slug: "tooldirs",
            platform_name: "ToolDirs",
            surface_theme: "dark",
            asset_type: "external_url",
            image_url: "https://tooldirs.com/badge/badge_dark.svg",
            display_order: 2,
          }),
          makeBadge({
            id: "4",
            slug: "turbo0",
            platform_name: "Turbo0",
            asset_type: "parsed_snippet",
            image_url: "https://img.turbo0.com/badge-listed-light.svg",
            display_order: 3,
          }),
          makeBadge({
            id: "5",
            slug: "custom-upload",
            platform_name: "Uploaded Partner",
            asset_type: "uploaded_asset",
            image_url: "/api/v1/media/featured-badges/2026/12/sample.png",
            display_order: 4,
          }),
        ],
      })
    );
    assert.match(html, /featured-marquee-track/);
    assert.match(html, /featured-marquee-clone/);
    assert.match(html, /aria-hidden="true"/);
    assert.match(html, /tabindex="-1"/i);
    assert.match(html, /Featured on launched\.tools/);
    assert.match(html, /https:\/\/tooldirs\.com\/badge\/badge_dark\.svg/);
    assert.match(html, /https:\/\/img\.turbo0\.com\/badge-listed-light\.svg/);
    assert.match(html, /\/api\/v1\/media\/featured-badges\/2026\/12\/sample\.png/);
  });

  it("respects open_in_new_tab=false without forcing target=_blank", () => {
    const html = renderToStaticMarkup(
      React.createElement(FeaturedOnSection, {
        badges: [
          makeBadge({
            open_in_new_tab: false,
            rel_policy: "nofollow",
          }),
        ],
      })
    );
    assert.equal(html.includes('target="_blank"'), false);
    assert.match(html, /rel="nofollow"/);
  });

  it("rejects unsafe listing_url and image_url and falls back cleanly on unknown asset_type", () => {
    assert.equal(sanitizePublicListingUrl("javascript:alert(1)"), null);
    assert.equal(sanitizePublicListingUrl("http://insecure.example.com"), null);
    assert.equal(sanitizePublicBadgeImageUrl("data:image/svg+xml;base64,PHN2Zz4="), null);
    assert.equal(sanitizePublicBadgeImageUrl("/api/v1/media/featured-badges/x.png"), "/api/v1/media/featured-badges/x.png");

    const normalized = normalizePublicFeaturedBadges([
      { id: "bad-url", platform_name: "Evil", slug: "evil", listing_url: "javascript:alert(1)" },
      { id: "malformed-item" },
      "not-an-object",
      {
        id: "unknown-type",
        platform_name: "Safe Fallback",
        slug: "safe-fallback",
        listing_url: "https://safe.example.com/item",
        asset_type: "legacy_unknown_format",
      },
    ]);

    assert.equal(normalized.length, 1);
    assert.equal(normalized[0].slug, "safe-fallback");
    assert.equal(normalized[0].asset_type, "text_pill");
  });

  it("fails gracefully to [] when API server is unavailable", async () => {
    const prevInternal = process.env.INTERNAL_API_URL;
    process.env.INTERNAL_API_URL = "http://127.0.0.1:19999/api/v1";
    try {
      const items = await getHomepageFeaturedBadges();
      assert.deepEqual(items, []);
    } finally {
      if (prevInternal === undefined) delete process.env.INTERNAL_API_URL;
      else process.env.INTERNAL_API_URL = prevInternal;
    }
  });
});
