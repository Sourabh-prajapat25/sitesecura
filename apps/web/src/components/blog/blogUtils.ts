import React from "react";

export interface TocItem {
  id: string;
  text: string;
  level: number;
}

/**
 * Normalizes a heading text into a deterministic, URL-safe anchor slug.
 */
export function slugify(text: string): string {
  if (!text) return "";
  let cleaned = text.toLowerCase().trim();
  try {
    cleaned = cleaned.replace(new RegExp("[^\\p{L}\\p{N}\\s-]", "gu"), "");
  } catch {
    cleaned = cleaned.replace(/[^\w\s-]/g, "");
  }
  return cleaned
    .replace(/[\s_-]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

/**
 * Extracts plain text recursively from a React node tree (used for heading IDs).
 */
export function extractTextFromNode(node: React.ReactNode): string {
  if (!node) return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(extractTextFromNode).join("");
  if (React.isValidElement(node) && node.props && "children" in node.props) {
    return extractTextFromNode(node.props.children);
  }
  return "";
}

/**
 * Deterministically extracts Table of Contents (H2 and H3) from Markdown content.
 * Safely ignores headings nested within fenced code blocks (```).
 */
export function extractTocFromMarkdown(content?: string | null): TocItem[] {
  if (!content) return [];
  const lines = content.split("\n");
  const items: TocItem[] = [];
  let inCodeBlock = false;
  const seenSlugs: Record<string, number> = {};

  for (const line of lines) {
    const trimmed = line.trim();
    if (trimmed.startsWith("```")) {
      inCodeBlock = !inCodeBlock;
      continue;
    }
    if (inCodeBlock) continue;

    // Check for H2 (## ) and H3 (### )
    const h3Match = trimmed.match(/^###\s+(.+)$/);
    const h2Match = trimmed.match(/^##\s+(.+)$/);

    if (h3Match) {
      const rawText = h3Match[1].replace(/[*_~`]/g, "").trim();
      let slug = slugify(rawText);
      if (!slug) slug = `section-${items.length + 1}`;
      if (seenSlugs[slug]) {
        seenSlugs[slug] += 1;
        slug = `${slug}-${seenSlugs[slug]}`;
      } else {
        seenSlugs[slug] = 1;
      }
      items.push({ id: slug, text: rawText, level: 3 });
    } else if (h2Match) {
      const rawText = h2Match[1].replace(/[*_~`]/g, "").trim();
      let slug = slugify(rawText);
      if (!slug) slug = `section-${items.length + 1}`;
      if (seenSlugs[slug]) {
        seenSlugs[slug] += 1;
        slug = `${slug}-${seenSlugs[slug]}`;
      } else {
        seenSlugs[slug] = 1;
      }
      items.push({ id: slug, text: rawText, level: 2 });
    }
  }

  return items;
}

/**
 * Calculates estimated reading time in minutes based on average technical reading speed (220 WPM).
 */
export function calculateReadingTime(content?: string | null): number {
  if (!content) return 1;
  const words = content.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.ceil(words / 220));
}

/**
 * Resolves the authoritative backend-computed reading time when available,
 * falling back to content/excerpt estimation cleanly.
 */
export function getPostReadingTime(post: {
  reading_time_minutes?: number | null;
  content?: string | null;
  excerpt?: string | null;
}): number {
  if (typeof post.reading_time_minutes === "number" && post.reading_time_minutes >= 1) {
    return post.reading_time_minutes;
  }
  return calculateReadingTime(post.content || post.excerpt || "");
}

/**
 * Validates Markdown URLs against safe protocols (http, https, mailto, relative, hash).
 */
export function isSafeMarkdownUrl(url?: string): boolean {
  if (!url || typeof url !== "string") return false;
  const trimmed = url.trim().toLowerCase();
  if (
    trimmed.startsWith("javascript:") ||
    trimmed.startsWith("vbscript:") ||
    trimmed.startsWith("data:")
  ) {
    return false;
  }
  return (
    trimmed.startsWith("http://") ||
    trimmed.startsWith("https://") ||
    trimmed.startsWith("mailto:") ||
    trimmed.startsWith("/") ||
    trimmed.startsWith("#")
  );
}

/**
 * Formats an ISO date string into a consistent, human-readable publication date.
 */
export function formatDate(dateString?: string | null): string {
  if (!dateString) return "";
  try {
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return "";
    return date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return "";
  }
}

export type HeadingTagName = "h1" | "h2" | "h3" | "h4" | "h5" | "h6";

/**
 * Detects whether Markdown contains a top-level `# Heading` outside fenced code blocks.
 */
export function hasTopLevelMarkdownH1(content?: string | null): boolean {
  if (!content) return false;
  let inCodeBlock = false;
  for (const line of content.split("\n")) {
    const trimmed = line.trim();
    if (trimmed.startsWith("```") || trimmed.startsWith("~~~")) {
      inCodeBlock = !inCodeBlock;
      continue;
    }
    if (!inCodeBlock && /^#\s+\S/.test(trimmed)) {
      return true;
    }
  }
  return false;
}

/**
 * Resolves the safe semantic HTML heading tag (`h2`..`h6` when `allowH1` is false)
 * so Markdown bodies rendered below a page `<h1>` never produce duplicate H1 elements
 * and only shift `##`/`###` when top-level `#` headings are present or an explicit offset is set.
 */
export function resolveMarkdownHeadingLevel(
  markdownLevel: 1 | 2 | 3 | 4,
  options?: {
    allowH1?: boolean;
    headingOffset?: number;
    hasTopLevelH1?: boolean;
  }
): HeadingTagName {
  const allowH1 = Boolean(options?.allowH1);
  const offset =
    typeof options?.headingOffset === "number"
      ? Math.max(0, Math.floor(options.headingOffset))
      : allowH1
      ? 0
      : options?.hasTopLevelH1
      ? 1
      : 0;
  let resolved = Math.min(6, markdownLevel + offset);
  if (!allowH1 && resolved < 2) {
    resolved = 2;
  }
  return `h${resolved}` as HeadingTagName;
}
