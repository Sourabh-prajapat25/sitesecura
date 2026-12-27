"use client";

import React, { useEffect, useRef, useState } from "react";
import { ArrowUpRight } from "lucide-react";

interface FeaturedBadgeGraphicProps {
  imageUrl: string;
  altText: string;
  platformName: string;
  eyebrowText: string | null;
  effectiveDark: boolean;
  displayTitle?: string;
  naturalWidth?: number;
  naturalHeight?: number;
}

/**
 * Client leaf strictly responsible for graceful runtime fallback if an external or
 * managed badge image fails to load, preventing broken-image icons on the homepage.
 */
export function FeaturedBadgeGraphic({
  imageUrl,
  altText,
  platformName,
  eyebrowText,
  effectiveDark,
  displayTitle,
  naturalWidth,
  naturalHeight,
}: FeaturedBadgeGraphicProps) {
  const imgRef = useRef<HTMLImageElement | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const img = imgRef.current;
    // Catch broken <img> requests that failed during SSR HTML parse before React hydration attached onError
    if (img && img.complete && img.naturalWidth === 0) {
      setFailed(true);
    }
  }, [imageUrl]);

  if (failed) {
    const eyebrowClass = effectiveDark ? "text-sky-300/90" : "text-[#475569]";
    const emblemBg = effectiveDark
      ? "bg-sky-500/20 text-sky-300"
      : "bg-[#EAF2FF] text-[#0866E9]";
    const resolvedTitle = displayTitle || platformName;
    const showEyebrow =
      Boolean(eyebrowText) &&
      !resolvedTitle
        .toLowerCase()
        .startsWith((eyebrowText || "").trim().toLowerCase());
    return (
      <span className="inline-flex items-center gap-2.5 min-w-0">
        <span
          className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-[11px] font-bold ${emblemBg}`}
          aria-hidden="true"
        >
          {(platformName.slice(0, 1) || "S").toUpperCase()}
        </span>
        <span className="min-w-0 leading-tight text-left">
          {showEyebrow && eyebrowText && (
            <span
              className={`block truncate text-[10px] font-semibold uppercase tracking-[0.08em] ${eyebrowClass}`}
            >
              {eyebrowText}
            </span>
          )}
          <span className="flex items-center gap-1 text-xs font-bold whitespace-nowrap">
            <span className="truncate">{resolvedTitle}</span>
            <ArrowUpRight className="w-3 h-3 shrink-0 opacity-65" aria-hidden="true" />
          </span>
        </span>
      </span>
    );
  }

  return (
    <img
      ref={imgRef}
      src={imageUrl}
      alt={altText}
      width={naturalWidth}
      height={naturalHeight}
      loading="eager"
      decoding="async"
      onError={() => setFailed(true)}
      className="h-7 sm:h-8 w-auto max-w-[164px] object-contain block shrink-0 select-none"
    />
  );
}
