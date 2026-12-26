import * as React from "react";
import { api, FeaturedBadgeAssetType, FeaturedBadgePublicItem, FeaturedBadgeSurfaceTheme } from "@/lib/api";

const reactCache: <T extends (...args: any[]) => any>(fn: T) => T =
  typeof (React as any).cache === "function"
    ? (React as any).cache
    : ((fn) => fn);

const KNOWN_ASSET_TYPES = new Set<FeaturedBadgeAssetType>([
  "uploaded_asset",
  "custom_emblem_text",
  "text_pill",
  "external_url",
  "parsed_snippet",
]);

const KNOWN_THEMES = new Set<FeaturedBadgeSurfaceTheme>(["light", "dark", "auto"]);
const HEX_COLOR_RE = /^#[0-9a-fA-F]{3,8}$/;
const SAFE_MEDIA_PREFIX = "/api/v1/media/featured-badges/";
const PUBLIC_BADGE_TIMEOUT_MS = 2500;

export function sanitizePublicListingUrl(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!trimmed || trimmed.length > 1024) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== "https:") return null;
    if (parsed.username || parsed.password) return null;
    return trimmed;
  } catch {
    return null;
  }
}

export function sanitizePublicBadgeImageUrl(raw: unknown): string | null {
  if (typeof raw !== "string") return null;
  const trimmed = raw.trim();
  if (!trimmed || trimmed.length > 1024) return null;
  if (trimmed.startsWith(SAFE_MEDIA_PREFIX) && !trimmed.includes("..") && !trimmed.includes("\\")) {
    return trimmed;
  }
  return sanitizePublicListingUrl(trimmed);
}

function sanitizeCustomEmblem(raw: unknown): Record<string, any> | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const src = raw as Record<string, unknown>;
  const safe: Record<string, any> = {};

  if (typeof src.emblem_kind === "string") {
    safe.emblem_kind = src.emblem_kind.slice(0, 60);
  }
  if (typeof src.display_title === "string") {
    const clean = src.display_title.trim();
    if (clean && !clean.includes("<") && !clean.includes(">")) {
      safe.display_title = clean.slice(0, 120);
    }
  }
  if (typeof src.monogram === "string") {
    safe.monogram = src.monogram.trim().slice(0, 4);
  }
  if (typeof src.accent_bg === "string" && HEX_COLOR_RE.test(src.accent_bg.trim())) {
    safe.accent_bg = src.accent_bg.trim();
  }
  if (typeof src.accent_fg === "string" && HEX_COLOR_RE.test(src.accent_fg.trim())) {
    safe.accent_fg = src.accent_fg.trim();
  }
  if (typeof src.natural_width === "number" && Number.isFinite(src.natural_width) && src.natural_width > 0) {
    safe.natural_width = Math.min(4096, Math.round(src.natural_width));
  }
  if (typeof src.natural_height === "number" && Number.isFinite(src.natural_height) && src.natural_height > 0) {
    safe.natural_height = Math.min(4096, Math.round(src.natural_height));
  }
  if (typeof src.recommended_height_px === "number" && Number.isFinite(src.recommended_height_px)) {
    safe.recommended_height_px = Math.max(20, Math.min(64, Math.round(src.recommended_height_px)));
  }

  return Object.keys(safe).length > 0 ? safe : null;
}

/**
 * Validates and projects incoming public badge items defensively so malformed or unsafe
 * payloads cannot crash homepage SSR or inject unsafe URLs.
 */
export function normalizePublicFeaturedBadges(rawItems: unknown): FeaturedBadgePublicItem[] {
  if (!Array.isArray(rawItems)) return [];

  const result: FeaturedBadgePublicItem[] = [];
  for (const item of rawItems) {
    if (!item || typeof item !== "object" || Array.isArray(item)) continue;
    const rec = item as Record<string, unknown>;

    const listingUrl = sanitizePublicListingUrl(rec.listing_url);
    const platformName =
      typeof rec.platform_name === "string" ? rec.platform_name.trim() : "";
    const slug = typeof rec.slug === "string" ? rec.slug.trim() : "";

    if (!listingUrl || !platformName || !slug || typeof rec.id !== "string") {
      continue;
    }

    const rawAssetType = rec.asset_type as FeaturedBadgeAssetType;
    const assetType: FeaturedBadgeAssetType = KNOWN_ASSET_TYPES.has(rawAssetType)
      ? rawAssetType
      : "text_pill";

    const rawTheme = rec.surface_theme as FeaturedBadgeSurfaceTheme;
    const surfaceTheme: FeaturedBadgeSurfaceTheme = KNOWN_THEMES.has(rawTheme)
      ? rawTheme
      : "light";

    const imageUrl = sanitizePublicBadgeImageUrl(rec.image_url);

    result.push({
      id: rec.id,
      platform_name: platformName.slice(0, 120),
      slug: slug.slice(0, 100),
      eyebrow_text:
        typeof rec.eyebrow_text === "string" && rec.eyebrow_text.trim()
          ? rec.eyebrow_text.trim().slice(0, 60)
          : null,
      listing_url: listingUrl,
      asset_type: assetType,
      image_url: imageUrl,
      alt_text:
        typeof rec.alt_text === "string" && rec.alt_text.trim()
          ? rec.alt_text.trim().slice(0, 200)
          : `Featured on ${platformName}`.slice(0, 200),
      surface_theme: surfaceTheme,
      open_in_new_tab: rec.open_in_new_tab !== false,
      rel_policy:
        typeof rec.rel_policy === "string" && rec.rel_policy.trim()
          ? rec.rel_policy.trim().slice(0, 64)
          : "noopener noreferrer",
      display_order:
        typeof rec.display_order === "number" && Number.isFinite(rec.display_order)
          ? rec.display_order
          : result.length,
      custom_emblem: sanitizeCustomEmblem(rec.custom_emblem),
    });
  }

  return result.sort((a, b) => a.display_order - b.display_order);
}

/**
 * Server-side homepage badge loader wired to Next.js ISR (`featured-badges` tag, 300s).
 * Always fails closed to `[]` within a bounded timeout if backend API is unavailable.
 */
export const getHomepageFeaturedBadges = reactCache(
  async function getHomepageFeaturedBadges(): Promise<FeaturedBadgePublicItem[]> {
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      const data = await Promise.race([
        api.getPublicFeaturedBadges(),
        new Promise<null>((resolve) => {
          timer = setTimeout(() => resolve(null), PUBLIC_BADGE_TIMEOUT_MS);
        }),
      ]);
      if (!data || !Array.isArray(data.items)) {
        return [];
      }
      return normalizePublicFeaturedBadges(data.items);
    } catch (err) {
      const reason = err instanceof Error ? err.name : "UnknownError";
      console.warn(`[featured-badges] Falling back to empty list (${reason}).`);
      return [];
    } finally {
      if (timer) clearTimeout(timer);
    }
  }
);
