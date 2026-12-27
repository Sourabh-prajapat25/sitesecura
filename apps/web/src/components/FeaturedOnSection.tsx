import React from "react";
import { ArrowUpRight } from "lucide-react";
import { FeaturedBadgePublicItem } from "@/lib/api";
import { normalizePublicFeaturedBadges } from "@/lib/featured-badges";
import { FeaturedBadgeGraphic } from "@/components/FeaturedBadgeGraphic";

interface FeaturedOnSectionProps {
  badges: FeaturedBadgePublicItem[];
}

function buildSafeLinkRel(relPolicy: string, openInNewTab: boolean): string | undefined {
  const tokens = relPolicy
    .split(/\s+/)
    .map((t) => t.trim().toLowerCase())
    .filter((t) =>
      ["noopener", "noreferrer", "nofollow", "ugc", "sponsored"].includes(t)
    );
  if (openInNewTab) {
    if (!tokens.includes("noopener")) tokens.unshift("noopener");
    if (!tokens.includes("noreferrer")) tokens.push("noreferrer");
  }
  return tokens.length > 0 ? Array.from(new Set(tokens)).join(" ") : undefined;
}

function renderPillBody(badge: FeaturedBadgePublicItem, effectiveDark: boolean) {
  const customCfg = badge.custom_emblem || {};
  const displayTitle =
    typeof customCfg.display_title === "string" && customCfg.display_title.trim()
      ? customCfg.display_title.trim()
      : badge.platform_name;

  const hasImageAsset =
    Boolean(badge.image_url) &&
    (badge.asset_type === "uploaded_asset" ||
      badge.asset_type === "external_url" ||
      badge.asset_type === "parsed_snippet");

  if (hasImageAsset && badge.image_url) {
    return (
      <FeaturedBadgeGraphic
        imageUrl={badge.image_url}
        altText={badge.alt_text}
        platformName={badge.platform_name}
        eyebrowText={badge.eyebrow_text}
        effectiveDark={effectiveDark}
        displayTitle={displayTitle}
        naturalWidth={
          typeof customCfg.natural_width === "number"
            ? customCfg.natural_width
            : undefined
        }
        naturalHeight={
          typeof customCfg.natural_height === "number"
            ? customCfg.natural_height
            : undefined
        }
      />
    );
  }

  const eyebrowClass = effectiveDark ? "text-sky-300/90" : "text-[#475569]";
  const emblemKind = customCfg.emblem_kind;

  const showEyebrow =
    Boolean(badge.eyebrow_text) &&
    !displayTitle
      .toLowerCase()
      .startsWith((badge.eyebrow_text || "").trim().toLowerCase());

  return (
    <span className="inline-flex items-center gap-2.5 min-w-0">
      {emblemKind === "launched_tools" ? (
        <span
          className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md"
          style={{
            backgroundColor:
              typeof customCfg.accent_bg === "string"
                ? customCfg.accent_bg
                : "#C6F94E",
          }}
          aria-hidden="true"
        >
          <svg width="13" height="13" viewBox="128 120 264 264">
            <path d="M214 120 L392 120 L392 298 Z" fill="#15170F" />
            <path
              d="M156 356 L322 190"
              stroke="#15170F"
              strokeWidth="78"
              fill="none"
            />
          </svg>
        </span>
      ) : badge.image_url ? (
        <img
          src={badge.image_url}
          alt=""
          width={20}
          height={20}
          loading="lazy"
          decoding="async"
          className="h-5 w-5 shrink-0 rounded object-contain"
        />
      ) : (
        <span
          className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-[11px] font-bold ${
            effectiveDark
              ? "bg-sky-500/20 text-sky-300"
              : "bg-[#EAF2FF] text-[#0866E9]"
          }`}
          aria-hidden="true"
        >
          {(typeof customCfg.monogram === "string" && customCfg.monogram
            ? customCfg.monogram
            : badge.platform_name.slice(0, 1) || "S"
          ).toUpperCase()}
        </span>
      )}

      <span className="min-w-0 leading-tight text-left">
        {showEyebrow && badge.eyebrow_text && (
          <span
            className={`block truncate text-[10px] font-semibold uppercase tracking-[0.08em] ${eyebrowClass}`}
          >
            {badge.eyebrow_text}
          </span>
        )}
        <span className="flex items-center gap-1 text-xs font-bold whitespace-nowrap">
          <span className="truncate">{displayTitle}</span>
          <ArrowUpRight className="w-3 h-3 shrink-0 opacity-65" aria-hidden="true" />
        </span>
      </span>
    </span>
  );
}

interface PillLinkProps {
  badge: FeaturedBadgePublicItem;
  isDuplicateClone?: boolean;
}

function FeaturedBadgeLink({ badge, isDuplicateClone = false }: PillLinkProps) {
  const effectiveDark = badge.surface_theme === "dark";
  const surfaceClasses = effectiveDark
    ? "bg-[#081426] border-[#1E3354] text-white hover:border-[#38BDF8]/60 hover:bg-[#0B1B34]"
    : "bg-white border-[#DCE7F5] text-[#0B1733] hover:border-[#93BDF8] hover:shadow-[0_4px_12px_rgba(8,102,233,0.08)]";

  return (
    <a
      href={badge.listing_url}
      target={badge.open_in_new_tab ? "_blank" : undefined}
      rel={buildSafeLinkRel(badge.rel_policy, badge.open_in_new_tab)}
      tabIndex={isDuplicateClone ? -1 : undefined}
      aria-hidden={isDuplicateClone ? true : undefined}
      className={`group shrink-0 inline-flex h-12 max-w-[260px] items-center justify-center rounded-[10px] border px-3.5 shadow-[0_1px_2px_rgba(11,23,51,0.04)] transition-[border-color,box-shadow,background-color] duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-1 ${surfaceClasses}`}
    >
      {renderPillBody(badge, effectiveDark)}
    </a>
  );
}

/**
 * Compact, SiteSecura-native "Featured On" directory showcase rendered below HeroSection.
 * Completely collapses (renders nothing) when zero active badges are published.
 */
export function FeaturedOnSection({ badges }: FeaturedOnSectionProps) {
  const safeBadges = normalizePublicFeaturedBadges(badges);

  // Zero active badges -> completely omit section (zero height, borders, or margins)
  if (safeBadges.length === 0) {
    return null;
  }

  const count = safeBadges.length;
  const shouldAllowMarquee = count >= 3;
  // On wide desktops (lg+), 3–4 pills comfortably fit in a clean static row without sparse cloning;
  // 5+ distinct pills form a continuous desktop marquee while 3–4 pills animate on narrower viewports.
  const desktopStaticMode = count >= 3 && count <= 4;
  const durationSeconds = Math.max(22, Math.min(48, count * 6));

  return (
    <section
      id="featured-on"
      aria-labelledby="featured-on-heading"
      className="relative bg-[#F8FBFF] border-b border-[#DCE7F5] py-4 sm:py-5 overflow-x-clip"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex flex-col items-center gap-3.5 lg:flex-row lg:items-center lg:gap-6">
          <div className="shrink-0">
            <h2
              id="featured-on-heading"
              className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#475569] whitespace-nowrap"
            >
              Featured on
            </h2>
          </div>

          {!shouldAllowMarquee ? (
            <div className="w-full min-w-0 flex items-center justify-center lg:justify-start">
              <ul className="flex flex-wrap sm:flex-nowrap items-center justify-center lg:justify-start gap-3 max-w-full overflow-x-auto no-scrollbar py-0.5 px-1">
                {safeBadges.map((badge) => (
                  <li key={badge.id} className="shrink-0">
                    <FeaturedBadgeLink badge={badge} />
                  </li>
                ))}
              </ul>
            </div>
          ) : (
            <div
              className={`featured-marquee-viewport relative w-full min-w-0 overflow-hidden py-1 px-1 ${
                desktopStaticMode ? "featured-marquee-desktop-static" : ""
              }`}
            >
              <div
                aria-hidden="true"
                className="featured-marquee-fade pointer-events-none absolute inset-y-0 left-0 z-10 w-6 sm:w-10 bg-gradient-to-r from-[#F8FBFF] to-transparent"
              />
              <div
                aria-hidden="true"
                className="featured-marquee-fade pointer-events-none absolute inset-y-0 right-0 z-10 w-6 sm:w-10 bg-gradient-to-l from-[#F8FBFF] to-transparent"
              />

              <div
                className="featured-marquee-track flex w-max items-center"
                style={
                  {
                    "--featured-marquee-duration": `${durationSeconds}s`,
                  } as React.CSSProperties
                }
              >
                <ul className="featured-marquee-group flex shrink-0 items-center gap-3.5 pr-3.5 sm:gap-4 sm:pr-4">
                  {safeBadges.map((badge) => (
                    <li key={badge.id} className="shrink-0">
                      <FeaturedBadgeLink badge={badge} />
                    </li>
                  ))}
                </ul>

                <ul
                  aria-hidden="true"
                  className="featured-marquee-clone flex shrink-0 items-center gap-3.5 pr-3.5 sm:gap-4 sm:pr-4"
                >
                  {safeBadges.map((badge) => (
                    <li key={`${badge.id}-dup`} className="shrink-0">
                      <FeaturedBadgeLink badge={badge} isDuplicateClone />
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
