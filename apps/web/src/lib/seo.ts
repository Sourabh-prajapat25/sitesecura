/**
 * SiteSecura - SEO Engine & Structured Data Utilities
 * Phase E4: Dynamic Article Metadata, JSON-LD Schemas, Canonical URLs, and Sanitization
 */
import { Metadata } from "next";
import { BlogCategory, BlogPost, BlogPostFAQ, BlogPostSummary, BlogTag } from "@/types";

/**
 * Canonical production domain used as fallback when no site URL override is configured.
 */
export const PRODUCTION_SITE_URL = "https://sitesecura.com";

export const SOCIAL_IMAGE_WIDTH = 1200;
export const SOCIAL_IMAGE_HEIGHT = 630;

/**
 * Centralized registry mapping semantic page presets to static raster PNG assets in
 * `apps/web/public/og/`. Replacing an existing PNG at the mapped path (keeping 1200x630 PNG)
 * automatically updates all routes bound to that preset via `layout.tsx`, `page.tsx`,
 * `buildSocialMetadata`, and `buildArticleMetadata`.
 */
export const SOCIAL_OG_IMAGES = {
  default: {
    path: "/og/sitesecura-og.png",
    alt: "SiteSecura — Website Security Scanner & Continuous Monitoring",
  },
  scanner: {
    path: "/og/sitesecura-scanner-og.png",
    alt: "SiteSecura — Deep Security Checks & Diagnostic Tools",
  },
  monitoring: {
    path: "/og/sitesecura-monitoring-og.png",
    alt: "SiteSecura — Continuous Security Monitoring & Drift Alerts",
  },
  pricing: {
    path: "/og/sitesecura-pricing-og.png",
    alt: "SiteSecura — Website Security Plans for Teams & Agencies",
  },
  blog: {
    path: "/og/sitesecura-blog-og.png",
    alt: "SiteSecura Security Journal — Website Security Guides & Research",
  },
  docs: {
    path: "/og/sitesecura-docs-og.png",
    alt: "SiteSecura Documentation — Security Checks, Architecture & Snippets",
  },
} as const;

export type SocialImagePreset = keyof typeof SOCIAL_OG_IMAGES;

const RASTER_SOCIAL_IMAGE_EXTENSIONS = [".png", ".jpg", ".jpeg", ".webp", ".gif"];
const UNSUPPORTED_SOCIAL_IMAGE_EXTENSIONS = [
  ".svg",
  ".svgz",
  ".ico",
  ".pdf",
  ".html",
  ".htm",
  ".xml",
  ".txt",
];

/**
 * Returns the normalized site origin URL from environment variables,
 * defaulting to https://sitesecura.com in production and http://localhost:3000 in development.
 * Guarantees no trailing slashes.
 */
export function getSiteUrl(): string {
  const configured =
    process.env.NEXT_PUBLIC_SITE_URL ||
    process.env.NEXT_PUBLIC_APP_URL ||
    (process.env.NODE_ENV === "production" ? PRODUCTION_SITE_URL : "http://localhost:3000");

  return configured.replace(/\/+$/, "");
}

/**
 * Validates whether a URL uses an allowed web protocol (http, https) or valid relative path.
 * Strictly neutralizes javascript:, data:, vbscript:, file:, and protocol-relative // schemes.
 */
export function isSafeSeoUrl(url?: string | null): boolean {
  if (!url || typeof url !== "string") return false;
  const trimmed = url.trim().toLowerCase();
  if (
    trimmed.startsWith("javascript:") ||
    trimmed.startsWith("data:") ||
    trimmed.startsWith("vbscript:") ||
    trimmed.startsWith("file:") ||
    trimmed.startsWith("//")
  ) {
    return false;
  }
  return (
    trimmed.startsWith("http://") ||
    trimmed.startsWith("https://") ||
    trimmed.startsWith("/")
  );
}

/**
 * Checks whether a candidate URL points to a social-crawler-compatible raster image.
 * Explicitly rejects SVG/ICO/document paths so vector assets are never emitted as og:image.
 */
export function isRasterSocialImageUrl(url?: string | null): boolean {
  if (!isSafeSeoUrl(url)) return false;
  const trimmed = url!.trim();
  const cleanPath = trimmed.split("#")[0].split("?")[0].toLowerCase();
  if (!cleanPath || cleanPath === "/") return false;

  if (UNSUPPORTED_SOCIAL_IMAGE_EXTENSIONS.some((ext) => cleanPath.endsWith(ext))) {
    return false;
  }

  if (RASTER_SOCIAL_IMAGE_EXTENSIONS.some((ext) => cleanPath.endsWith(ext))) {
    return true;
  }

  // Extensionless public media endpoints (e.g. /api/v1/media/<id>)
  const lastSegment = cleanPath.split("/").filter(Boolean).pop() || "";
  return !lastSegment.includes(".");
}

function inferSocialImageMimeType(imageUrl: string): string | undefined {
  const cleanPath = imageUrl.split("#")[0].split("?")[0].toLowerCase();
  if (cleanPath.endsWith(".png")) return "image/png";
  if (cleanPath.endsWith(".jpg") || cleanPath.endsWith(".jpeg")) return "image/jpeg";
  if (cleanPath.endsWith(".webp")) return "image/webp";
  if (cleanPath.endsWith(".gif")) return "image/gif";
  return undefined;
}

export interface ResolvedSocialImage {
  url: string;
  width: number;
  height: number;
  alt: string;
  type?: string;
}

/**
 * Resolves a validated raster social image URL with clean branded PNG fallback.
 */
export function resolveSocialImage(
  candidateUrl?: string | null,
  preset: SocialImagePreset = "default",
  options?: {
    alt?: string;
    width?: number;
    height?: number;
  }
): ResolvedSocialImage {
  const siteUrl = getSiteUrl();
  const fallback = SOCIAL_OG_IMAGES[preset] || SOCIAL_OG_IMAGES.default;

  if (candidateUrl && isRasterSocialImageUrl(candidateUrl)) {
    const absoluteUrl = toAbsoluteUrl(candidateUrl);
    if (absoluteUrl) {
      return {
        url: absoluteUrl,
        width: options?.width || SOCIAL_IMAGE_WIDTH,
        height: options?.height || SOCIAL_IMAGE_HEIGHT,
        alt: options?.alt || fallback.alt,
        type: inferSocialImageMimeType(absoluteUrl),
      };
    }
  }

  return {
    url: `${siteUrl}${fallback.path}`,
    width: SOCIAL_IMAGE_WIDTH,
    height: SOCIAL_IMAGE_HEIGHT,
    alt: options?.alt || fallback.alt,
    type: "image/png",
  };
}

export interface SocialMetadataInput {
  title: string;
  description: string;
  path: string;
  preset?: SocialImagePreset;
  image?: string | null;
  imageAlt?: string;
  ogTitle?: string;
  ogDescription?: string;
  twitterTitle?: string;
  twitterDescription?: string;
  type?: "website" | "article";
  absoluteTitle?: boolean;
  keywords?: string[];
  robots?: Metadata["robots"];
  publishedTime?: string;
  modifiedTime?: string;
}

/**
 * Builds consistent Next.js Metadata including canonical URL, Open Graph, and Twitter Card tags
 * with guaranteed raster 1200x630 PNG preview image fallback.
 */
export function buildSocialMetadata(input: SocialMetadataInput): Metadata {
  const siteUrl = getSiteUrl();
  const normalizedPath = input.path === "/" ? "" : (input.path.startsWith("/") ? input.path : `/${input.path}`);
  const canonicalUrl = `${siteUrl}${normalizedPath}`;
  const ogTitle = input.ogTitle || input.title;
  const ogDescription = input.ogDescription || input.description;
  const twitterTitle = input.twitterTitle || ogTitle;
  const twitterDescription = input.twitterDescription || ogDescription;
  const resolvedImage = resolveSocialImage(input.image, input.preset || "default", {
    alt: input.imageAlt || ogTitle,
  });

  const metadata: Metadata = {
    title: input.absoluteTitle ? { absolute: input.title } : input.title,
    description: input.description,
    alternates: {
      canonical: canonicalUrl,
    },
    openGraph: {
      title: ogTitle,
      description: ogDescription,
      url: canonicalUrl,
      siteName: "SiteSecura",
      locale: "en_US",
      type: input.type || "website",
      ...(input.publishedTime ? { publishedTime: input.publishedTime } : {}),
      ...(input.modifiedTime ? { modifiedTime: input.modifiedTime } : {}),
      images: [
        {
          url: resolvedImage.url,
          width: resolvedImage.width,
          height: resolvedImage.height,
          alt: resolvedImage.alt,
          ...(resolvedImage.type ? { type: resolvedImage.type } : {}),
        },
      ],
    },
    twitter: {
      card: "summary_large_image",
      title: twitterTitle,
      description: twitterDescription,
      images: [resolvedImage.url],
    },
  };

  if (input.keywords && input.keywords.length > 0) {
    metadata.keywords = input.keywords;
  }

  if (input.robots) {
    metadata.robots = input.robots;
  }

  return metadata;
}

/**
 * Converts a path or URL into an absolute URL using the configured site origin.
 * Rejects unsafe schemes and handles both relative paths and external absolute URLs.
 */
export function toAbsoluteUrl(pathOrUrl?: string | null): string {
  if (!pathOrUrl || typeof pathOrUrl !== "string") return "";
  const trimmed = pathOrUrl.trim();
  if (!isSafeSeoUrl(trimmed)) return "";

  if (trimmed.startsWith("http://") || trimmed.startsWith("https://")) {
    return trimmed;
  }

  const siteUrl = getSiteUrl();
  const cleanPath = trimmed.startsWith("/") ? trimmed : `/${trimmed}`;
  return `${siteUrl}${cleanPath}`;
}

/**
 * Safely strips Markdown formatting, code blocks, images, and HTML tags,
 * converting rich text to clean plain text.
 */
export function stripMarkdown(markdown?: string | null): string {
  if (!markdown) return "";
  let text = markdown;

  // Remove code blocks
  text = text.replace(/```[\s\S]*?```/g, " ");
  text = text.replace(/`([^`]+)`/g, "$1");

  // Remove images ![alt](url)
  text = text.replace(/!\[([^\]]*)\]\([^)]*\)/g, "");

  // Convert links [text](url) -> text
  text = text.replace(/\[([^\]]+)\]\([^)]*\)/g, "$1");

  // Remove HTML tags
  text = text.replace(/<[^>]*>/g, " ");

  // Remove headings (# Heading)
  text = text.replace(/^#{1,6}\s+/gm, "");

  // Remove blockquotes (> Quote)
  text = text.replace(/^>\s+/gm, "");

  // Remove bullet points / list markers
  text = text.replace(/^[\s]*[-*+]\s+/gm, "");
  text = text.replace(/^[\s]*\d+\.\s+/gm, "");

  // Remove bold / italic / strikethrough tokens
  text = text.replace(/(\*\*|__)(.*?)\1/g, "$2");
  text = text.replace(/(\*|_)(.*?)\1/g, "$2");
  text = text.replace(/~~(.*?)~~/g, "$1");

  // Remove horizontal rules
  text = text.replace(/^[-*_]{3,}\s*$/gm, "");

  // Collapse multiple whitespaces and newlines
  text = text.replace(/\s+/g, " ").trim();

  return text;
}

/**
 * Derives a clean meta description from excerpt or article Markdown body,
 * safely truncating to the specified maximum length without mutating stored content.
 */
export function deriveMetaDescription(
  content?: string | null,
  fallbackExcerpt?: string | null,
  maxLength: number = 160
): string {
  if (fallbackExcerpt && fallbackExcerpt.trim().length > 0) {
    const cleanExcerpt = fallbackExcerpt.trim().replace(/\s+/g, " ");
    if (cleanExcerpt.length <= maxLength) return cleanExcerpt;
    return cleanExcerpt.substring(0, maxLength - 3).trim() + "...";
  }

  const plain = stripMarkdown(content || "");
  if (!plain) return "SiteSecura website security guide and technical insights.";
  if (plain.length <= maxLength) return plain;

  // Truncate at word boundary
  const sub = plain.substring(0, maxLength - 3);
  const lastSpace = sub.lastIndexOf(" ");
  const truncated = lastSpace > 100 ? sub.substring(0, lastSpace) : sub;
  return `${truncated}...`;
}

/**
 * Safely serializes data to a JSON string for application/ld+json scripts.
 * Replaces '<' with '\u003c' and '>' with '\u003e' to neutralize script breakouts like
 * </script><script>alert(1)</script>.
 */
export function safeJsonLd(data: any): string {
  return JSON.stringify(data).replace(/</g, "\\u003c").replace(/>/g, "\\u003e");
}

function isSameOriginOrCanonical(candidateUrl: string, siteUrl: string): boolean {
  try {
    const parsed = new URL(candidateUrl);
    const activeOrigin = new URL(siteUrl).hostname.toLowerCase();
    const host = parsed.hostname.toLowerCase();
    return (
      host === activeOrigin ||
      host === "sitesecura.com" ||
      host.endsWith(".sitesecura.com")
    );
  } catch {
    return false;
  }
}

/**
 * Builds deterministic Next.js Metadata for a published blog post.
 */
export function buildArticleMetadata(post: BlogPost): Metadata {
  const siteUrl = getSiteUrl();

  // 1. Title precedence (avoid accidental double " | SiteSecura" suffix)
  const rawTitle =
    post.seo_title && post.seo_title.trim().length > 0
      ? post.seo_title.trim()
      : post.title.trim();
  const useAbsoluteTitle = /\|\s*sitesecura\s*$/i.test(rawTitle);
  const fullTitle = useAbsoluteTitle ? rawTitle : `${rawTitle} | SiteSecura`;

  // 2. Description precedence
  const description =
    post.meta_description && post.meta_description.trim().length > 0
      ? post.meta_description.trim()
      : post.excerpt && post.excerpt.trim().length > 0
      ? post.excerpt.trim()
      : deriveMetaDescription(post.content);

  // 3. Canonical URL (strictly verify same-site origin)
  const postUrl = `${siteUrl}/blog/${post.slug}`;
  let canonicalUrl = postUrl;
  if (post.canonical_url && isSafeSeoUrl(post.canonical_url)) {
    const trimmed = post.canonical_url.trim();
    const candidate = trimmed.startsWith("http") ? trimmed : toAbsoluteUrl(trimmed);
    if (candidate && isSameOriginOrCanonical(candidate, siteUrl)) {
      canonicalUrl = candidate;
    }
  }

  // 4. Representative Image Precedence (OG & Twitter)
  let rawCandidate: string | null = null;
  let imageWidth: number | undefined;
  let imageHeight: number | undefined;
  let imageAlt: string | undefined;

  if (post.og_image && isRasterSocialImageUrl(post.og_image)) {
    rawCandidate = post.og_image;
  } else if (post.featured_media?.public_url && isRasterSocialImageUrl(post.featured_media.public_url)) {
    rawCandidate = post.featured_media.public_url;
    imageWidth = post.featured_media.width || undefined;
    imageHeight = post.featured_media.height || undefined;
    imageAlt = post.featured_media.alt_text || post.title;
  } else if (post.featured_image && isRasterSocialImageUrl(post.featured_image)) {
    rawCandidate = post.featured_image;
  }

  const resolvedImage = resolveSocialImage(rawCandidate, "blog", {
    width: imageWidth,
    height: imageHeight,
    alt: imageAlt || rawTitle,
  });

  const ogImages = [
    {
      url: resolvedImage.url,
      width: resolvedImage.width,
      height: resolvedImage.height,
      alt: resolvedImage.alt,
      ...(resolvedImage.type ? { type: resolvedImage.type } : {}),
    },
  ];

  const authorName = post.author?.name || "SiteSecura Security Engineering";

  return {
    title: useAbsoluteTitle ? { absolute: rawTitle } : rawTitle,
    description,
    authors: [{ name: authorName }],
    robots: {
      index: true,
      follow: true,
    },
    alternates: {
      canonical: canonicalUrl,
    },
    openGraph: {
      title: fullTitle,
      description,
      url: postUrl,
      siteName: "SiteSecura",
      locale: "en_US",
      type: "article",
      publishedTime: post.published_at || undefined,
      modifiedTime: post.updated_at || post.published_at || undefined,
      authors: [authorName],
      images: ogImages,
    },
    twitter: {
      card: "summary_large_image",
      title: fullTitle,
      description,
      images: [resolvedImage.url],
    },
  };
}

/**
 * Builds Schema.org BlogPosting structured data for published articles.
 */
export function buildArticleJsonLd(post: BlogPost): Record<string, any> {
  const siteUrl = getSiteUrl();
  let canonicalUrl = `${siteUrl}/blog/${post.slug}`;
  if (post.canonical_url && isSafeSeoUrl(post.canonical_url)) {
    const candidate = toAbsoluteUrl(post.canonical_url);
    if (candidate && isSameOriginOrCanonical(candidate, siteUrl)) {
      canonicalUrl = candidate;
    }
  }

  const headline =
    post.seo_title && post.seo_title.trim().length > 0
      ? post.seo_title.trim()
      : post.title;

  const description =
    post.meta_description && post.meta_description.trim().length > 0
      ? post.meta_description.trim()
      : post.excerpt && post.excerpt.trim().length > 0
      ? post.excerpt.trim()
      : deriveMetaDescription(post.content);

  const rawImageUrl = [
    post.featured_media?.optimized_url,
    post.featured_media?.public_url,
    post.featured_image,
    post.og_image,
  ].find((candidate) => isRasterSocialImageUrl(candidate));
  const resolvedArticleImage = resolveSocialImage(rawImageUrl, "blog", { alt: headline });

  const plainBody = stripMarkdown(post.content || "");
  const computedWordCount = plainBody
    ? plainBody.split(/\s+/).filter(Boolean).length
    : 0;
  const readingMinutes =
    typeof post.reading_time_minutes === "number" && post.reading_time_minutes >= 1
      ? post.reading_time_minutes
      : Math.max(1, Math.ceil(computedWordCount / 220));

  const authorEntity: Record<string, any> = post.author?.name
    ? {
        "@type": "Person",
        name: post.author.name,
      }
    : {
        "@type": "Organization",
        name: "SiteSecura Security Engineering",
        url: siteUrl,
      };

  const schema: Record<string, any> = {
    "@context": "https://schema.org",
    "@type": "BlogPosting",
    headline,
    description,
    url: canonicalUrl,
    mainEntityOfPage: {
      "@type": "WebPage",
      "@id": canonicalUrl,
    },
    datePublished: post.published_at || post.created_at,
    dateModified: post.updated_at || post.published_at || post.created_at,
    author: authorEntity,
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
      logo: {
        "@type": "ImageObject",
        url: `${siteUrl}/brand/sitesecura-logo.png`,
        width: 168,
        height: 180,
      },
    },
    timeRequired: `PT${readingMinutes}M`,
  };

  if (computedWordCount > 0) {
    schema.wordCount = computedWordCount;
  }

  if (resolvedArticleImage.url) {
    schema.image = resolvedArticleImage.url;
  }

  if (post.category?.name) {
    schema.articleSection = post.category.name;
  }

  return schema;
}

/**
 * Builds Schema.org BreadcrumbList structured data for an article.
 * Matches visible ArticleBreadcrumbs hierarchy: Home -> Blog -> [Category] -> Article.
 */
export function buildBreadcrumbJsonLd(post: BlogPost): Record<string, any> {
  const siteUrl = getSiteUrl();
  const postUrl = `${siteUrl}/blog/${post.slug}`;

  const itemListElement: Array<Record<string, any>> = [
    {
      "@type": "ListItem",
      position: 1,
      name: "Home",
      item: `${siteUrl}/`,
    },
    {
      "@type": "ListItem",
      position: 2,
      name: "Blog",
      item: `${siteUrl}/blog`,
    },
  ];

  if (post.category?.name && post.category?.slug) {
    itemListElement.push({
      "@type": "ListItem",
      position: itemListElement.length + 1,
      name: post.category.name,
      item: `${siteUrl}/blog?category=${post.category.slug}`,
    });
  }

  itemListElement.push({
    "@type": "ListItem",
    position: itemListElement.length + 1,
    name: post.title,
    item: postUrl,
  });

  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement,
  };
}

/**
 * Builds Schema.org FAQPage structured data from article FAQs.
 * Returns null if no valid FAQs are present.
 */
export function buildFaqJsonLd(faqs?: BlogPostFAQ[] | null): Record<string, any> | null {
  if (!faqs || faqs.length === 0) return null;

  const validFaqs = faqs.filter(
    (f) => f.question && f.question.trim().length > 0 && f.answer && f.answer.trim().length > 0
  );

  if (validFaqs.length === 0) return null;

  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: validFaqs.map((f) => ({
      "@type": "Question",
      name: f.question.trim(),
      acceptedAnswer: {
        "@type": "Answer",
        text: stripMarkdown(f.answer.trim()),
      },
    })),
  };
}

/**
 * Builds Schema.org BreadcrumbList structured data for a cybersecurity tool.
 * Adheres strictly to: Home -> Tools -> Tool Name.
 */
export function buildToolBreadcrumbsJsonLd(
  toolName: string,
  toolSlug: string
): Record<string, any> {
  const siteUrl = getSiteUrl();
  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement: [
      {
        "@type": "ListItem",
        position: 1,
        name: "Home",
        item: siteUrl,
      },
      {
        "@type": "ListItem",
        position: 2,
        name: "Tools",
        item: `${siteUrl}/tools`,
      },
      {
        "@type": "ListItem",
        position: 3,
        name: toolName,
        item: `${siteUrl}/tools/${toolSlug}`,
      },
    ],
  };
}

/**
 * Builds Schema.org WebApplication structured data for a SiteSecura utility tool.
 */
export function buildToolJsonLd(options: {
  name: string;
  description: string;
  slug: string;
  applicationCategory?: string;
}): Record<string, any> {
  const siteUrl = getSiteUrl();
  return {
    "@context": "https://schema.org",
    "@type": "WebApplication",
    name: options.name,
    description: options.description,
    url: `${siteUrl}/tools/${options.slug}`,
    applicationCategory: options.applicationCategory || "SecurityApplication",
    operatingSystem: "All",
    browserRequirements: "Requires JavaScript. Requires HTML5.",
    offers: {
      "@type": "Offer",
      price: "0",
      priceCurrency: "USD",
    },
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
    },
  };
}

/**
 * Builds Schema.org FAQPage structured data from general question/answer pairs.
 * Ensures strict synchronization between visible text and structured data.
 */
export function buildFaqPageJsonLd(
  faqs: Array<{ question: string; answer: string }>
): Record<string, any> | null {
  if (!faqs || faqs.length === 0) return null;

  const validFaqs = faqs.filter(
    (f) =>
      f.question &&
      f.question.trim().length > 0 &&
      f.answer &&
      f.answer.trim().length > 0
  );

  if (validFaqs.length === 0) return null;

  return {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: validFaqs.map((f) => ({
      "@type": "Question",
      name: f.question.trim(),
      acceptedAnswer: {
        "@type": "Answer",
        text: stripMarkdown(f.answer.trim()),
      },
    })),
  };
}

export interface BlogListingSeoInput {
  q?: string;
  category?: string;
  tag?: string;
  page?: number;
  activeCategory?: BlogCategory;
  activeTag?: BlogTag;
  totalPosts?: number;
}

/**
 * Computes canonical policy, robots directives, title, and description for /blog
 * across unfiltered pages, paginated views, categories, tags, and search queries.
 */
export function buildBlogListingMetadata(input: BlogListingSeoInput): Metadata {
  const q = (input.q || "").trim();
  const category = (input.category || "").trim();
  const tag = (input.tag || "").trim();
  const page = input.page && input.page > 1 ? input.page : 1;

  // 1. Search queries (?q=): noindex, follow; canonical consolidates to /blog
  if (q) {
    return buildSocialMetadata({
      title: `Search Results for "${q}" — Security Blog`,
      description: `Search results for "${q}" across SiteSecura website security guides, HTTPS tutorials, and configuration checklists.`,
      path: "/blog",
      preset: "blog",
      robots: { index: false, follow: true },
    });
  }

  // 2. Faceted combinations (?category=...&tag=... or ?tag=...): noindex, follow to prevent thin parameter bloat
  if (tag) {
    const tagName = input.activeTag?.name || tag;
    const tagParams = new URLSearchParams();
    if (category) tagParams.set("category", category);
    tagParams.set("tag", tag);
    if (page > 1) tagParams.set("page", String(page));
    return buildSocialMetadata({
      title: `#${tagName} Website Security Guides${page > 1 ? ` — Page ${page}` : ""}`,
      description: `Practical website security guides and technical walkthroughs tagged with ${tagName} from SiteSecura.`,
      path: `/blog?${tagParams.toString()}`,
      preset: "blog",
      robots: { index: false, follow: true },
    });
  }

  // 3. Single Category view (?category=...)
  if (category) {
    const catName = input.activeCategory?.name || category;
    const catDesc =
      input.activeCategory?.description?.trim() ||
      `Browse practical website security guides and configuration walkthroughs in ${catName}.`;
    const isIndexableCategory =
      Boolean(input.activeCategory) && (input.totalPosts ?? 0) > 0 && page === 1;
    const catParams = new URLSearchParams();
    catParams.set("category", category);
    if (page > 1) catParams.set("page", String(page));

    return buildSocialMetadata({
      title: `${catName} — Website Security Guides${page > 1 ? ` (Page ${page})` : ""}`,
      description: catDesc,
      path: `/blog?${catParams.toString()}`,
      preset: "blog",
      robots: {
        index: isIndexableCategory,
        follow: true,
      },
    });
  }

  // 4. Unfiltered Paginated Listing (/blog?page=N) -> self-referencing canonical, indexable when non-empty
  if (page > 1) {
    const hasItems = (input.totalPosts ?? 0) > 0;
    return buildSocialMetadata({
      title: `Website Security Blog & Practical Guides — Page ${page}`,
      description: `Page ${page} of SiteSecura's website security guides, HTTPS and SSL/TLS tutorials, security headers advice, and DNS security resources.`,
      path: `/blog?page=${page}`,
      preset: "blog",
      robots: { index: hasItems, follow: true },
    });
  }

  // 5. Default Unfiltered /blog landing page
  return buildSocialMetadata({
    title: "Website Security Blog & Practical Guides",
    description:
      "Practical website security guides, HTTPS and SSL/TLS explanations, HTTP security header tutorials, and DNS and email security advice from SiteSecura.",
    path: "/blog",
    preset: "blog",
    ogTitle: "Website Security Blog & Practical Guides | SiteSecura",
    robots: { index: true, follow: true },
  });
}

export function buildBlogListingBreadcrumbJsonLd(input?: {
  category?: BlogCategory;
  tag?: BlogTag;
}): Record<string, any> {
  const siteUrl = getSiteUrl();
  const itemListElement: Array<Record<string, any>> = [
    {
      "@type": "ListItem",
      position: 1,
      name: "Home",
      item: `${siteUrl}/`,
    },
    {
      "@type": "ListItem",
      position: 2,
      name: "Blog",
      item: `${siteUrl}/blog`,
    },
  ];

  if (input?.category?.name && input?.category?.slug) {
    itemListElement.push({
      "@type": "ListItem",
      position: 3,
      name: input.category.name,
      item: `${siteUrl}/blog?category=${encodeURIComponent(input.category.slug)}`,
    });
  } else if (input?.tag?.name && input?.tag?.slug) {
    itemListElement.push({
      "@type": "ListItem",
      position: 3,
      name: `#${input.tag.name}`,
      item: `${siteUrl}/blog?tag=${encodeURIComponent(input.tag.slug)}`,
    });
  }

  return {
    "@context": "https://schema.org",
    "@type": "BreadcrumbList",
    itemListElement,
  };
}

export function buildBlogListingCollectionJsonLd(input: {
  path: string;
  posts: BlogPostSummary[];
  activeCategory?: BlogCategory;
}): Record<string, any> {
  const siteUrl = getSiteUrl();
  const cleanPath = input.path.startsWith("/") ? input.path : `/${input.path}`;
  const url = `${siteUrl}${cleanPath}`;
  const name = input.activeCategory
    ? `${input.activeCategory.name} — SiteSecura Website Security Blog`
    : "SiteSecura Website Security Blog & Practical Guides";
  const description =
    input.activeCategory?.description?.trim() ||
    "Practical website security guides, SSL and HTTPS explanations, HTTP security header tutorials, and DNS and email security advice.";

  const schema: Record<string, any> = {
    "@context": "https://schema.org",
    "@type": "CollectionPage",
    name,
    description,
    url,
    publisher: {
      "@type": "Organization",
      name: "SiteSecura",
      url: siteUrl,
      logo: {
        "@type": "ImageObject",
        url: `${siteUrl}/brand/sitesecura-logo.png`,
        width: 168,
        height: 180,
      },
    },
  };

  if (input.posts.length > 0) {
    schema.mainEntity = {
      "@type": "ItemList",
      itemListElement: input.posts.map((post, idx) => ({
        "@type": "ListItem",
        position: idx + 1,
        name: post.title,
        url: `${siteUrl}/blog/${encodeURIComponent(post.slug)}`,
      })),
    };
  }

  return schema;
}
