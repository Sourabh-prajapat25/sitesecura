/**
 * SiteSecura Phase OG4 — Shared Reusable Dynamic Social Image Renderer
 *
 * Uses Next.js native `ImageResponse` from `next/og` in Satori-compatible Flexbox JSX.
 * Reuses the exact OG3 light-theme design palette (#FFFFFF / #F5F8FF / #0B1733 / #0866E9),
 * embedded verified logo asset (`SITESECURA_LOGO_DATA_URI`), and zero external network fetches.
 */

import React from "react";
import { ImageResponse } from "next/og";
import { SITESECURA_LOGO_DATA_URI } from "./logoAsset";
import {
  computeHeadlineTypography,
  normalizeOgHeadline,
  normalizeOgText,
  resolveDynamicOgVisual,
  type DynamicContentKind,
  type DynamicVisualTopic,
} from "./dynamicOgHelpers";

export interface DynamicOgCardInput {
  kind: DynamicContentKind;
  title: string;
  description?: string | null;
  categoryName?: string | null;
  categorySlug?: string | null;
  resourceType?: string | null;
  slug: string;
  tags?: Array<string | { name?: string | null; slug?: string | null }> | null;
  destinationPath: string;
}

const TONE_COLORS: Record<
  "ok" | "blue" | "warn" | "red",
  { bg: string; color: string; border: string }
> = {
  ok: { bg: "#E9F9F0", color: "#15803D", border: "#BBF7D0" },
  blue: { bg: "#EEF5FF", color: "#0866E9", border: "#C9DDFB" },
  warn: { bg: "#FEF6E6", color: "#B45309", border: "#FDE68A" },
  red: { bg: "#FEF2F2", color: "#DC2626", border: "#FECACA" },
};

function renderTopicIconSvg(topic: DynamicVisualTopic, stroke: string) {
  switch (topic) {
    case "ssl":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="4" y="11" width="16" height="10" rx="2" stroke={stroke} strokeWidth="2.2" />
          <path d="M8 11V7a4 4 0 0 1 8 0v4" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" />
        </svg>
      );
    case "headers":
    case "developer":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M16 18l6-6-6-6" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M8 6l-6 6 6 6" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case "dns":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="3" y="5" width="18" height="14" rx="2" stroke={stroke} strokeWidth="2.2" />
          <path d="M3 8l9 6 9-6" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case "monitoring":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M22 12h-4l-3 8-4-16-3 8H2" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    case "checklist":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="4" y="4" width="16" height="16" rx="3" stroke={stroke} strokeWidth="2.2" />
          <path d="M8.5 12l2.5 2.5 4.5-5" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
    default:
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path
            d="M12 2L4 5.5v6c0 5 3.4 9.5 8 10.5 4.6-1 8-5.5 8-10.5v-6L12 2z"
            stroke={stroke}
            strokeWidth="2.2"
            strokeLinejoin="round"
          />
          <path d="M9 12l2 2 4-4" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      );
  }
}

export function renderDynamicContentOgImage(
  input: DynamicOgCardInput,
  options?: {
    cacheControl?: string;
    status?: number;
  }
): ImageResponse {
  const headline = normalizeOgHeadline(input.title, "Website Security Guide");
  const { fontSize, lineHeight } = computeHeadlineTypography(headline);
  const subtitle = normalizeOgText(
    input.description,
    132,
    input.kind === "blog"
      ? "Practical website security insights and actionable configuration advice from SiteSecura."
      : input.kind === "docs"
      ? "Technical documentation, scoring methodology, and hardening workflows."
      : "Practical cybersecurity guidance, templates, and reference material."
  );

  const visual = resolveDynamicOgVisual({
    kind: input.kind,
    title: input.title,
    slug: input.slug,
    categorySlug: input.categorySlug,
    categoryName: input.categoryName,
    resourceType: input.resourceType,
    tags: input.tags,
  });

  const cleanDestPath = normalizeOgText(input.destinationPath, 68, "/blog");
  const sectionLabel =
    input.kind === "blog"
      ? "SECURITY JOURNAL"
      : input.kind === "docs"
      ? "DOCUMENTATION"
      : "SECURITY RESOURCE";
  const footerLeftCopy =
    input.kind === "blog"
      ? "SiteSecura Security Journal - Guides & Engineering Notes"
      : input.kind === "docs"
      ? "SiteSecura Technical Docs - Passive Architecture & Guides"
      : "SiteSecura Resources - Checklists, Guides & Templates";

  const cacheControl =
    options?.cacheControl ||
    "public, s-maxage=300, max-age=300, stale-while-revalidate=600";

  return new ImageResponse(
    (
      <div
        style={{
          width: "1200px",
          height: "630px",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          backgroundColor: "#FFFFFF",
          backgroundImage:
            "linear-gradient(155deg, #FFFFFF 0%, #F5F8FF 58%, #EBF3FF 100%)",
          color: "#0B1733",
          padding: "48px 56px 40px 56px",
          position: "relative",
        }}
      >
        {/* Top brand accent bar matching OG3 */}
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
            height: "6px",
            display: "flex",
            backgroundImage: "linear-gradient(90deg, #0866E9 0%, #06B6D4 100%)",
          }}
        />

        {/* Header Row: Real SiteSecura Logo + Content Type Pill */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            width: "100%",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
            <div
              style={{
                width: "42px",
                height: "42px",
                borderRadius: "10px",
                backgroundColor: "#FFFFFF",
                border: "1px solid #DCE7F5",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                boxShadow: "0 4px 12px rgba(11, 23, 51, 0.06)",
              }}
            >
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={SITESECURA_LOGO_DATA_URI}
                alt="SiteSecura"
                width={30}
                height={32}
                style={{ objectFit: "contain" }}
              />
            </div>
            <div
              style={{
                display: "flex",
                fontSize: "25px",
                fontWeight: 800,
                letterSpacing: "-0.02em",
                color: "#0B1733",
              }}
            >
              <span>SiteSecura</span>
              <span style={{ color: "#0866E9" }}>.</span>
            </div>
          </div>

          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              padding: "7px 14px",
              borderRadius: "999px",
              backgroundColor: "#EEF5FF",
              border: "1px solid #C9DDFB",
              color: "#0866E9",
              fontSize: "13px",
              fontWeight: 700,
              letterSpacing: "0.04em",
            }}
          >
            <div
              style={{
                width: "7px",
                height: "7px",
                borderRadius: "999px",
                backgroundColor: "#0866E9",
              }}
            />
            <span>{sectionLabel}</span>
          </div>
        </div>

        {/* Main Content Split */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: "38px",
            flex: 1,
            marginTop: "14px",
            marginBottom: "10px",
          }}
        >
          {/* Left Column: Category Pill + Title + Description */}
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              justifyContent: "center",
              width: "615px",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "8px",
                padding: "6px 13px",
                borderRadius: "999px",
                backgroundColor: visual.accentSoftBg,
                border: `1px solid ${visual.accentBorder}`,
                color: visual.accentColor,
                fontSize: "13px",
                fontWeight: 700,
                marginBottom: "16px",
                alignSelf: "flex-start",
              }}
            >
              <span>{visual.eyebrow}</span>
            </div>

            <div
              style={{
                display: "flex",
                fontSize: `${fontSize}px`,
                lineHeight,
                fontWeight: 800,
                color: "#0B1733",
                letterSpacing: "-0.025em",
                marginBottom: "16px",
              }}
            >
              {headline}
            </div>

            <div
              style={{
                display: "flex",
                fontSize: "19px",
                lineHeight: 1.45,
                color: "#475569",
                fontWeight: 500,
              }}
            >
              {subtitle}
            </div>
          </div>

          {/* Right Column: Content-Topic Visual Panel */}
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              width: "430px",
              backgroundColor: "#FFFFFF",
              border: "1px solid #DCE7F5",
              borderRadius: "18px",
              padding: "22px",
              boxShadow: "0 18px 40px rgba(11, 23, 51, 0.08)",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                paddingBottom: "14px",
                borderBottom: "1px solid #E6EEF8",
                marginBottom: "12px",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <div
                  style={{
                    width: "36px",
                    height: "36px",
                    borderRadius: "10px",
                    backgroundColor: visual.accentSoftBg,
                    border: `1px solid ${visual.accentBorder}`,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {renderTopicIconSvg(visual.topic, visual.accentColor)}
                </div>
                <div
                  style={{
                    display: "flex",
                    fontSize: "15px",
                    fontWeight: 800,
                    color: "#0B1733",
                  }}
                >
                  {visual.cardTitle}
                </div>
              </div>
              <div
                style={{
                  display: "flex",
                  fontSize: "11px",
                  fontWeight: 700,
                  padding: "4px 9px",
                  borderRadius: "999px",
                  backgroundColor: visual.accentSoftBg,
                  color: visual.accentColor,
                  border: `1px solid ${visual.accentBorder}`,
                }}
              >
                {visual.cardBadge}
              </div>
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: "9px" }}>
              {visual.rows.map((row, idx) => {
                const pill = TONE_COLORS[row.tone];
                return (
                  <div
                    key={idx}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      justifyContent: "space-between",
                      padding: "10px 12px",
                      borderRadius: "10px",
                      backgroundColor: "#F8FAFC",
                      border: "1px solid #E6EEF8",
                    }}
                  >
                    <span
                      style={{
                        fontSize: "13px",
                        fontWeight: 700,
                        color: "#0B1733",
                      }}
                    >
                      {row.label}
                    </span>
                    <span
                      style={{
                        fontSize: "11.5px",
                        fontWeight: 700,
                        padding: "3px 9px",
                        borderRadius: "999px",
                        backgroundColor: pill.bg,
                        color: pill.color,
                        border: `1px solid ${pill.border}`,
                      }}
                    >
                      {row.status}
                    </span>
                  </div>
                );
              })}

              {visual.codeLines && visual.codeLines.length > 0 && (
                <div
                  style={{
                    display: "flex",
                    flexDirection: "column",
                    gap: "3px",
                    padding: "10px 12px",
                    borderRadius: "10px",
                    backgroundColor: "#F4F8FF",
                    border: "1px solid #DCE7F5",
                    fontSize: "11.5px",
                    color: "#0B1733",
                  }}
                >
                  {visual.codeLines.map((line, i) => (
                    <span key={i}>{line}</span>
                  ))}
                </div>
              )}
            </div>

            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: "8px",
                marginTop: "14px",
                paddingTop: "12px",
                borderTop: "1px solid #E6EEF8",
              }}
            >
              {visual.chips.map((chip, idx) => (
                <div
                  key={idx}
                  style={{
                    display: "flex",
                    fontSize: "11.5px",
                    fontWeight: 700,
                    padding: "4px 10px",
                    borderRadius: "7px",
                    backgroundColor: "#F5F8FF",
                    border: "1px solid #DCE7F5",
                    color: "#334155",
                  }}
                >
                  {chip}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Footer Row */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            paddingTop: "14px",
            borderTop: "1px solid #E2ECF7",
            fontSize: "14px",
            fontWeight: 600,
            color: "#53627A",
          }}
        >
          <span>{footerLeftCopy}</span>
          <span style={{ color: "#0B1733", fontWeight: 700 }}>
            {`sitesecura.com${cleanDestPath.startsWith("/") ? cleanDestPath : `/${cleanDestPath}`}`}
          </span>
        </div>
      </div>
    ),
    {
      width: 1200,
      height: 630,
      status: options?.status ?? 200,
      headers: {
        "content-type": "image/png",
        "cache-control": cacheControl,
      },
    }
  );
}

/**
 * Renders a safe static-style fallback PNG via ImageResponse (with no-store cache) when
 * a verified backend content lookup fails due to temporary network/API unavailability.
 */
export function renderFallbackOgImage(kind: DynamicContentKind): ImageResponse {
  if (kind === "blog") {
    return renderDynamicContentOgImage(
      {
        kind: "blog",
        title: "Insights for a More Secure Web.",
        description: "Explore website security guides, practical advice and research.",
        categoryName: "Security Journal",
        slug: "blog",
        destinationPath: "/blog",
      },
      { cacheControl: "no-store" }
    );
  }

  return renderDynamicContentOgImage(
    {
      kind,
      title:
        kind === "docs"
          ? "SiteSecura Documentation & Guides"
          : "SiteSecura Security Resources",
      description: "Explore SiteSecura technical documentation, guides and security checklists.",
      categoryName: kind === "docs" ? "Documentation" : "Resources",
      slug: kind,
      destinationPath: kind === "docs" ? "/docs" : "/resources",
    },
    { cacheControl: "no-store" }
  );
}
