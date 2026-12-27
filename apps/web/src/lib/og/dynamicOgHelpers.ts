/**
 * SiteSecura Phase OG4 — Pure Content & Security Helpers for Dynamic OG Images
 *
 * Strictly zero DOM, filesystem, Next runtime, or Firebase dependencies so it can
 * be shared identically across Edge Route Handlers, RSC Metadata builders, and Node unit tests.
 */

export const OG4_MAX_SLUG_LENGTH = 180;
export const STRICT_SLUG_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;
export const DOCS_STATIC_CATEGORIES = new Set([
  "getting-started",
  "security-checks",
  "monitoring",
  "agency",
]);

export type DynamicContentKind = "blog" | "docs" | "resource";

export type DynamicVisualTopic =
  | "ssl"
  | "headers"
  | "dns"
  | "scanner"
  | "monitoring"
  | "vulnerabilities"
  | "developer"
  | "agency"
  | "checklist"
  | "template"
  | "general";

export interface DynamicOgVisualSpec {
  topic: DynamicVisualTopic;
  eyebrow: string;
  accentColor: string;
  accentSoftBg: string;
  accentBorder: string;
  cardTitle: string;
  cardBadge: string;
  rows: Array<{ label: string; status: string; tone: "ok" | "blue" | "warn" | "red" }>;
  codeLines?: string[];
  chips: string[];
}

/**
 * Validates that a route slug parameter matches lowercase canonical CMS/docs slug rules
 * and contains no path traversal, encoded bytes, whitespace, slashes, or scheme characters.
 */
export function isValidContentSlug(slug?: string | null): boolean {
  if (!slug || typeof slug !== "string") return false;
  if (slug.length === 0 || slug.length > OG4_MAX_SLUG_LENGTH) return false;
  if (
    slug.includes("..") ||
    slug.includes("/") ||
    slug.includes("\\") ||
    slug.includes("%") ||
    slug.includes("?") ||
    slug.includes("#") ||
    /[\u0000-\u0020\u007F]/.test(slug)
  ) {
    return false;
  }
  return STRICT_SLUG_RE.test(slug);
}

/**
 * Normalizes untrusted dynamic CMS text into clean, plain text safe for JSX Satori rendering:
 * - Strips control, zero-width, and non-Latin glyphs unsupported by the bundled Latin font
 * - Maps curly typography punctuation to crisp ASCII/Latin equivalents so zero tofu boxes appear
 * - Collapses repeated whitespace and caps length cleanly at word boundaries
 */
export function normalizeOgText(
  raw?: string | null,
  maxLength: number = 140,
  fallback: string = ""
): string {
  if (!raw || typeof raw !== "string") return fallback;

  const cleaned = raw
    .replace(/[\u0000-\u001F\u007F]/g, (ch) => (/\s/.test(ch) ? " " : ""))
    .replace(/[\u200B-\u200D\uFEFF]/g, "")
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201C\u201D]/g, '"')
    .replace(/\u2014/g, " - ")
    .replace(/\u2013/g, "-")
    .replace(/\u2026/g, "...")
    // Strip characters outside Basic Latin / Latin-1 / Latin Extended-A/B printable glyphs
    // so Satori's bundled Latin font never hits missing glyph boxes or remote emoji CDN fetches.
    .replace(/[^\u0020-\u007E\u00A0-\u024F]/g, "")
    .replace(/\s+/g, " ")
    .trim();

  if (!cleaned) return fallback;
  if (cleaned.length <= maxLength) return cleaned;

  const slice = cleaned.slice(0, maxLength - 3);
  const lastSpace = slice.lastIndexOf(" ");
  const boundary = lastSpace > Math.floor(slice.length * 0.55) ? slice.slice(0, lastSpace) : slice;
  return `${boundary.replace(/[,:;.\-]+$/, "")}...`;
}

/**
 * Strips well-known SiteSecura brand suffixes for clean card headline presentation.
 */
export function normalizeOgHeadline(raw?: string | null, fallback: string = "Website Security Guide"): string {
  const withoutSuffix = (raw || "")
    .replace(/\s*\|\s*SiteSecura(?:\s+(?:Docs|Resources|Blog))?\s*$/i, "")
    .trim();
  return normalizeOgText(withoutSuffix, 118, fallback);
}

/**
 * Computes responsive headline sizing so short, medium, and long titles render crisply
 * within the left headline column without clipping or overlapping.
 */
export function computeHeadlineTypography(headline: string): {
  fontSize: number;
  lineHeight: number;
} {
  const len = headline.length;
  if (len <= 34) return { fontSize: 44, lineHeight: 1.12 };
  if (len <= 62) return { fontSize: 38, lineHeight: 1.15 };
  if (len <= 92) return { fontSize: 33, lineHeight: 1.18 };
  return { fontSize: 30, lineHeight: 1.2 };
}

export function buildDynamicBlogOgPath(slug: string): string | null {
  if (!isValidContentSlug(slug)) return null;
  return `/og/blog/${slug}`;
}

export function buildDynamicDocsOgPath(category: string, slug: string): string | null {
  const normCat = category.trim().toLowerCase();
  const normSlug = slug.trim().toLowerCase();
  if (!isValidContentSlug(normCat) || !isValidContentSlug(normSlug)) return null;
  return `/og/docs/${normCat}/${normSlug}`;
}

export function buildDynamicResourceOgPath(slug: string): string | null {
  if (!isValidContentSlug(slug)) return null;
  return `/og/resources/${slug}`;
}

export interface VisualClassificationInput {
  kind: DynamicContentKind;
  title?: string | null;
  slug?: string | null;
  categorySlug?: string | null;
  categoryName?: string | null;
  resourceType?: string | null;
  tags?: Array<string | { name?: string | null; slug?: string | null }> | null;
}

/**
 * Deterministically maps verified CMS / documentation / resource metadata to a tailored
 * OG3-style visual panel configuration. Never produces random output.
 */
export function resolveDynamicOgVisual(input: VisualClassificationInput): DynamicOgVisualSpec {
  const tagText = (input.tags || [])
    .map((t) => (typeof t === "string" ? t : `${t?.name || ""} ${t?.slug || ""}`))
    .join(" ");
  const hay = `${input.categorySlug || ""} ${input.categoryName || ""} ${input.resourceType || ""} ${input.slug || ""} ${input.title || ""} ${tagText}`.toLowerCase();

  const catDisplay = normalizeOgText(
    input.categoryName || input.resourceType,
    34,
    input.kind === "blog"
      ? "Security Guide"
      : input.kind === "docs"
      ? "Technical Documentation"
      : "Security Resource"
  );
  const kindPrefix =
    input.kind === "blog"
      ? "BLOG"
      : input.kind === "docs"
      ? "DOCUMENTATION"
      : `RESOURCE${input.resourceType ? ` · ${normalizeOgText(input.resourceType, 18).toUpperCase()}` : ""}`;

  const eyebrow = `${kindPrefix} · ${catDisplay.toUpperCase()}`;

  // Checklist / Template specifics for resources
  if (input.kind === "resource") {
    const rType = (input.resourceType || "").toLowerCase();
    if (rType.includes("checklist") || hay.includes("checklist")) {
      return {
        topic: "checklist",
        eyebrow,
        accentColor: "#16A34A",
        accentSoftBg: "#E9F9F0",
        accentBorder: "#BBF7D0",
        cardTitle: "Security Implementation Checklist",
        cardBadge: "Actionable",
        rows: [
          { label: "Verify HTTPS & TLS certificate validity", status: "Step 01", tone: "ok" },
          { label: "Enforce HSTS, CSP & framing headers", status: "Step 02", tone: "blue" },
          { label: "Validate SPF, DKIM & DMARC records", status: "Step 03", tone: "ok" },
        ],
        chips: ["Checklist", "Verification", "Hardening"],
      };
    }
    if (rType.includes("template") || hay.includes("template") || hay.includes("policy")) {
      return {
        topic: "template",
        eyebrow,
        accentColor: "#0866E9",
        accentSoftBg: "#EEF5FF",
        accentBorder: "#C9DDFB",
        cardTitle: "Structured Security Template",
        cardBadge: "Template",
        rows: [
          { label: "Executive Summary & Scope", status: "Section 1", tone: "blue" },
          { label: "Technical Controls & Standards", status: "Section 2", tone: "blue" },
          { label: "Remediation & Sign-off", status: "Section 3", tone: "ok" },
        ],
        chips: ["Ready Format", "Best Practice", "Security"],
      };
    }
  }

  if (/\b(ssl|tls|https|certificate|handshake|redirect|san)\b/i.test(hay)) {
    return {
      topic: "ssl",
      eyebrow,
      accentColor: "#16A34A",
      accentSoftBg: "#E9F9F0",
      accentBorder: "#BBF7D0",
      cardTitle: "Transport & Certificate Inspection",
      cardBadge: "TLS 1.3",
      rows: [
        { label: "X.509 Trust Chain & SAN", status: "Verified", tone: "ok" },
        { label: "HTTPS Redirect Hygiene", status: "Port 80 -> 443", tone: "blue" },
        { label: "Certificate Expiry Window", status: "Monitored", tone: "ok" },
      ],
      chips: ["HTTPS", "X.509", "TLS Posture"],
    };
  }

  if (/\b(header|headers|csp|hsts|cookie|cookies|samesite|httponly|x-frame|nosniff)\b/i.test(hay)) {
    return {
      topic: "headers",
      eyebrow,
      accentColor: "#0866E9",
      accentSoftBg: "#EEF5FF",
      accentBorder: "#C9DDFB",
      cardTitle: "HTTP Defense & Header Policy",
      cardBadge: "Browser Defense",
      rows: [
        { label: "Strict-Transport-Security", status: "HTTPS Only", tone: "ok" },
        { label: "Content-Security-Policy", status: "XSS Guard", tone: "blue" },
      ],
      codeLines: [
        'add_header Strict-Transport-Security "max-age=31536000";',
        'add_header X-Content-Type-Options "nosniff";',
      ],
      chips: ["HSTS", "CSP", "Cookies"],
    };
  }

  if (/\b(spf|dkim|dmarc|dns|email|spoofing|mx|txt|caa|dnssec)\b/i.test(hay)) {
    return {
      topic: "dns",
      eyebrow,
      accentColor: "#0284C7",
      accentSoftBg: "#ECFEFF",
      accentBorder: "#A5F3FC",
      cardTitle: "DNS & Email Authentication",
      cardBadge: "Domain Auth",
      rows: [
        { label: "SPF Sender Authorization", status: "TXT Record", tone: "ok" },
        { label: "DKIM Cryptographic Signing", status: "Key Match", tone: "blue" },
        { label: "DMARC Alignment Policy", status: "p=reject", tone: "ok" },
      ],
      chips: ["SPF", "DKIM", "DMARC"],
    };
  }

  if (/\b(monitor|monitoring|alert|alerts|drift|timeline|scheduled)\b/i.test(hay)) {
    return {
      topic: "monitoring",
      eyebrow,
      accentColor: "#0866E9",
      accentSoftBg: "#EEF5FF",
      accentBorder: "#C9DDFB",
      cardTitle: "Automated Drift & Alerting",
      cardBadge: "Continuous",
      rows: [
        { label: "Scheduled Background Audits", status: "Daily / Weekly", tone: "blue" },
        { label: "Certificate Expiry Warnings", status: "30d / 14d", tone: "warn" },
        { label: "Header & Score Change Alerts", status: "Active", tone: "ok" },
      ],
      chips: ["Drift Tracking", "Alerts", "Timeline"],
    };
  }

  if (/\b(agency|white-label|whitelabel|client|team|portfolio|rbac)\b/i.test(hay)) {
    return {
      topic: "agency",
      eyebrow,
      accentColor: "#0866E9",
      accentSoftBg: "#EEF5FF",
      accentBorder: "#C9DDFB",
      cardTitle: "Agency Portfolio & Reporting",
      cardBadge: "Multi-Site",
      rows: [
        { label: "Client Folders & Permissions", status: "Team Roles", tone: "blue" },
        { label: "White-Label PDF Exports", status: "Branded", tone: "ok" },
        { label: "Scheduled Client Audits", status: "Automated", tone: "ok" },
      ],
      chips: ["Client Folders", "White-Label", "Team Seats"],
    };
  }

  if (/\b(scan|scanner|scanning|score|grade|getting-started|domain)\b/i.test(hay)) {
    return {
      topic: "scanner",
      eyebrow,
      accentColor: "#0866E9",
      accentSoftBg: "#EEF5FF",
      accentBorder: "#C9DDFB",
      cardTitle: "Passive Security Assessment",
      cardBadge: "0-100 Score",
      rows: [
        { label: "HTTPS & TLS Transport", status: "Passive Check", tone: "ok" },
        { label: "Headers & Cookie Flags", status: "Inspected", tone: "blue" },
        { label: "DNS & Email Posture", status: "Verified", tone: "ok" },
      ],
      chips: ["Deterministic", "No Agents", "Passive"],
    };
  }

  if (/\b(vulnerability|vulnerabilities|cve|xss|owasp|severity|finding)\b/i.test(hay)) {
    return {
      topic: "vulnerabilities",
      eyebrow,
      accentColor: "#D97706",
      accentSoftBg: "#FEF6E6",
      accentBorder: "#FDE68A",
      cardTitle: "Prioritized Risk Remediation",
      cardBadge: "Severity Audit",
      rows: [
        { label: "Critical Exposure Signals", status: "High Impact", tone: "red" },
        { label: "Configuration Weaknesses", status: "Actionable", tone: "warn" },
        { label: "Verified Posture Controls", status: "Hardened", tone: "ok" },
      ],
      chips: ["Findings", "Priority", "Mitigation"],
    };
  }

  if (/\b(developer|devops|nginx|apache|caddy|cloudflare|config|code|snippet|api)\b/i.test(hay)) {
    return {
      topic: "developer",
      eyebrow,
      accentColor: "#0866E9",
      accentSoftBg: "#EEF5FF",
      accentBorder: "#C9DDFB",
      cardTitle: "Engineering Configuration Guide",
      cardBadge: "Server Config",
      rows: [
        { label: "Production Edge Hardening", status: "Copy-Ready", tone: "blue" },
      ],
      codeLines: [
        "# Defensive response headers",
        'add_header X-Frame-Options "DENY" always;',
        'add_header Referrer-Policy "strict-origin";',
      ],
      chips: ["Nginx", "Caddy", "Cloudflare"],
    };
  }

  return {
    topic: "general",
    eyebrow,
    accentColor: "#0866E9",
    accentSoftBg: "#EEF5FF",
    accentBorder: "#C9DDFB",
    cardTitle:
      input.kind === "blog"
        ? "Website Security Guidance"
        : input.kind === "docs"
        ? "Platform Reference Guide"
        : "Defensive Security Resource",
    cardBadge: "SiteSecura",
    rows: [
      { label: "Transport & SSL/TLS", status: "Checked", tone: "ok" },
      { label: "Security Headers & Cookies", status: "Audited", tone: "blue" },
      { label: "DNS & Email Auth", status: "Verified", tone: "ok" },
    ],
    chips: ["Best Practices", "Actionable", "Passive Security"],
  };
}
