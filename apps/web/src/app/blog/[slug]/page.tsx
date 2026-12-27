import React, { cache } from "react";
import { Metadata } from "next";
import Link from "next/link";
import Image from "next/image";
import { notFound, redirect } from "next/navigation";
import { ArrowRight, Wrench } from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { ServerMarkdownRenderer } from "@/components/ServerMarkdownRenderer";
import { JsonLd } from "@/components/JsonLd";
import { ArticleFaqAccordion } from "@/components/ArticleFaqAccordion";
import { api } from "@/lib/api";
import { resolveBlogHeroImageUrl, isUnconfiguredExternalImage } from "@/lib/utils";
import {
  buildArticleMetadata,
  buildArticleJsonLd,
  buildBreadcrumbJsonLd,
  buildFaqJsonLd,
} from "@/lib/seo";
import { BlogPost } from "@/types";
import { ArticleBreadcrumbs } from "@/components/blog/ArticleBreadcrumbs";
import { ArticleHeader } from "@/components/blog/ArticleHeader";
import { ArticleTableOfContents } from "@/components/blog/ArticleTableOfContents";
import { ArticleShareBar } from "@/components/blog/ArticleShareBar";
import { BlogCTA, BlogCTAVariant } from "@/components/blog/BlogCTA";
import { NewsletterSignup } from "@/components/blog/NewsletterSignup";
import { BlogArticleTelemetry } from "@/components/blog/BlogArticleTelemetry";
import { RelatedArticles } from "@/components/blog/RelatedArticles";
import { CategoryFallbackIllustration } from "@/components/blog/CategoryFallbackIllustration";
import { extractTocFromMarkdown } from "@/components/blog/blogUtils";

export const revalidate = 300;

interface PageProps {
  params: {
    slug: string;
  };
}

const getPostOrRedirect = cache(async function getPostOrRedirect(slug: string): Promise<{
  post: BlogPost | null;
  targetSlug: string | null;
}> {
  try {
    const post = await api.getBlogPost(slug, {
      next: { revalidate: 300, tags: ["blog", "blog-posts", `blog-post:${slug}`] },
    });
    if (post && post.id) {
      return { post, targetSlug: null };
    }
  } catch {
    // Post not found directly under current slug
  }

  // Check for historical slug redirect (Phase E4)
  try {
    const redirectInfo = await api.getBlogRedirect(slug, {
      next: { revalidate: 300, tags: ["blog", "blog-redirects"] },
    });
    if (redirectInfo && redirectInfo.target_slug) {
      return { post: null, targetSlug: redirectInfo.target_slug };
    }
  } catch {
    // No redirect registered
  }

  return { post: null, targetSlug: null };
});

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { post, targetSlug } = await getPostOrRedirect(params.slug);
  if (!post) {
    if (!targetSlug) {
      notFound();
    }
    return {
      title: { absolute: "Redirecting | SiteSecura" },
      robots: { index: false, follow: false },
    };
  }

  return buildArticleMetadata(post);
}

export default async function BlogPostDetailPage({ params }: PageProps) {
  const { post, targetSlug } = await getPostOrRedirect(params.slug);

  if (targetSlug) {
    // 308 Permanent redirect to updated article slug (Phase E4)
    redirect(`/blog/${targetSlug}`);
  }

  if (!post) {
    notFound();
  }

  // Generate Schema.org JSON-LD structured data (Phase E4)
  const articleJsonLd = buildArticleJsonLd(post);
  const breadcrumbJsonLd = buildBreadcrumbJsonLd(post);
  const faqJsonLd = buildFaqJsonLd(post.faqs);

  const featuredImageUrl = resolveBlogHeroImageUrl(post);
  const featuredImageAlt = post.featured_media?.alt_text || post.title;
  const featuredImageCaption = post.featured_media?.caption;
  const renderedFaqs = (post.faqs || [])
    .filter((f) => f.question && f.question.trim().length > 0 && f.answer && f.answer.trim().length > 0)
    .map((f) => ({
      id: f.id,
      question: f.question,
      answerNode: <ServerMarkdownRenderer content={f.answer} theme="light" />,
    }));

  // Extract deterministic Table of Contents from content
  const tocItems = extractTocFromMarkdown(post.content);

  // Determine contextual CTA variant
  const getContextualVariant = (categorySlug?: string, title?: string): BlogCTAVariant => {
    const text = `${categorySlug || ""} ${title || ""}`.toLowerCase();
    if (text.includes("ssl") || text.includes("tls") || text.includes("cert")) return "ssl";
    if (text.includes("header") || text.includes("csp") || text.includes("hsts")) return "headers";
    if (text.includes("email") || text.includes("dns") || text.includes("dmarc") || text.includes("spf")) return "email";
    if (text.includes("compliance") || text.includes("nist") || text.includes("owasp")) return "compliance";
    return "general";
  };
  const ctaVariant = getContextualVariant(post.category?.slug, post.title);

  const getContextualResources = (variant: BlogCTAVariant, slug: string) => {
    if (slug.includes("redirect")) {
      return {
        tools: [
          {
            href: "/tools/http-status-checker",
            label: "HTTP Status & Redirect Checker",
            description: "Trace HTTP-to-HTTPS redirect hops, status codes (301/302/307/308), and loops.",
          },
          {
            href: "/tools/ssl-checker",
            label: "SSL & TLS Certificate Checker",
            description: "Confirm your HTTPS destination serves a valid certificate chain.",
          },
          {
            href: "/tools/website-security-checker",
            label: "Website Security Checker",
            description: "Run a passive HTTPS, headers, cookies, and DNS posture check.",
          },
        ],
        docs: [
          {
            href: "/docs/security-checks/ssl-tls-certificates",
            label: "SSL/TLS Certificates Guide",
          },
          {
            href: "/docs/getting-started/understanding-security-scores",
            label: "Understanding Your 0–100 Security Score",
          },
        ],
        nextSteps: [
          { href: "/blog/how-to-configure-hsts-without-breaking-subdomains", label: "Safe HSTS Configuration Guide" },
          { href: "/features/automated-monitoring", label: "Automated HTTPS & SSL Monitoring" },
          { href: "/solutions/developers", label: "Solutions for Developers & DevOps" },
        ],
      };
    }
    if (variant === "ssl" || slug.includes("https") || slug.includes("ssl")) {
      return {
        tools: [
          {
            href: "/tools/ssl-checker",
            label: "SSL & TLS Certificate Checker",
            description: "Inspect certificate validity, TLS protocol versions, and chain configuration.",
          },
          {
            href: "/tools/website-security-checker",
            label: "Website Security Checker",
            description: "Run a passive HTTPS, headers, cookies, and DNS security scan.",
          },
          {
            href: "/tools/http-status-checker",
            label: "HTTP Status & Redirect Checker",
            description: "Verify HTTP-to-HTTPS redirect chains and final status codes.",
          },
        ],
        docs: [
          {
            href: "/docs/security-checks/ssl-tls-certificates",
            label: "SSL/TLS Certificates Guide",
          },
          {
            href: "/docs/getting-started/understanding-security-scores",
            label: "Understanding Your 0–100 Security Score",
          },
        ],
        nextSteps: [
          { href: "/features/automated-monitoring", label: "Continuous SSL Expiry Monitoring" },
          { href: "/features/email-alerts", label: "Automated Expiry Email Alerts" },
          { href: "/solutions/ecommerce", label: "Checkout & Storefront SSL Security" },
        ],
      };
    }
    if (slug.includes("csp")) {
      return {
        tools: [
          {
            href: "/tools/csp-policy-analyzer",
            label: "CSP Policy Analyzer",
            description: "Inspect Content-Security-Policy directives offline or over live HTTPS.",
          },
          {
            href: "/tools/security-headers-checker",
            label: "HTTP Security Headers Checker",
            description: "Check HSTS, CSP, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy.",
          },
          {
            href: "/tools/website-security-checker",
            label: "Website Security Checker",
            description: "Evaluate headers alongside HTTPS, cookies, DNS, and server hygiene.",
          },
        ],
        docs: [
          {
            href: "/docs/security-checks/content-security-policy",
            label: "Content Security Policy Reference",
          },
          {
            href: "/docs/tools/security-config-generator",
            label: "Security Header Config Generator",
          },
        ],
        nextSteps: [
          { href: "/features/change-notifications", label: "Header Drift Notifications" },
          { href: "/solutions/developers", label: "Solutions for Developers & DevOps" },
          { href: "/glossary#content-security-policy", label: "CSP Terminology in Glossary" },
        ],
      };
    }
    if (variant === "headers" || slug.includes("header") || slug.includes("hsts")) {
      return {
        tools: [
          {
            href: "/tools/security-headers-checker",
            label: "HTTP Security Headers Checker",
            description: "Check HSTS, CSP, X-Frame-Options, X-Content-Type-Options, and Referrer-Policy.",
          },
          {
            href: "/tools/csp-policy-analyzer",
            label: "CSP Policy Analyzer",
            description: "Review Content-Security-Policy directives for common weaknesses.",
          },
          {
            href: "/tools/website-security-checker",
            label: "Website Security Checker",
            description: "Evaluate headers alongside HTTPS, cookies, DNS, and server hygiene.",
          },
        ],
        docs: [
          {
            href: "/docs/security-checks/http-security-headers",
            label: "HTTP Security Headers Documentation",
          },
          {
            href: "/docs/tools/security-config-generator",
            label: "Security Header Config Generator",
          },
        ],
        nextSteps: [
          { href: "/features/change-notifications", label: "Security Header Drift Alerts" },
          { href: "/features/scan-comparison", label: "Before & After Scan Comparison" },
          { href: "/solutions/saas-startups", label: "Security for SaaS Teams" },
        ],
      };
    }
    if (slug.includes("cookie")) {
      return {
        tools: [
          {
            href: "/tools/website-security-checker",
            label: "Website Security Checker",
            description: "Check Set-Cookie Secure, HttpOnly, and SameSite flags on live responses.",
          },
          {
            href: "/tools/security-headers-checker",
            label: "HTTP Security Headers Checker",
            description: "Pair cookie hardening with HSTS, CSP, and anti-clickjacking headers.",
          },
          {
            href: "/tools/ssl-checker",
            label: "SSL & TLS Certificate Checker",
            description: "Ensure your HTTPS transport layer supports Secure session cookies.",
          },
        ],
        docs: [
          {
            href: "/docs/security-checks/cookie-security-flags",
            label: "Cookie Security Flags Documentation",
          },
          {
            href: "/docs/getting-started/understanding-security-scores",
            label: "Understanding Your 0–100 Security Score",
          },
        ],
        nextSteps: [
          { href: "/solutions/saas-startups", label: "SaaS Authentication Hardening" },
          { href: "/solutions/ecommerce", label: "E-Commerce Session Protection" },
          { href: "/glossary#cookie-flags", label: "Cookie Flags Glossary Entry" },
        ],
      };
    }
    if (variant === "email" || slug.includes("dmarc") || slug.includes("spf")) {
      return {
        tools: [
          {
            href: "/tools/email-security-checker",
            label: "Email Security Checker (SPF & DMARC)",
            description: "Inspect live SPF and DMARC DNS records and policy enforcement.",
          },
          {
            href: "/tools/dns-checker",
            label: "DNS & DNSSEC Checker",
            description: "Verify public DNS resolution and DNSSEC signing status.",
          },
          {
            href: "/tools/website-security-checker",
            label: "Website Security Checker",
            description: "Check email authentication alongside HTTPS and header posture.",
          },
        ],
        docs: [
          {
            href: "/docs/security-checks/dns-and-email-security",
            label: "DNS & Email Security Documentation",
          },
          {
            href: "/docs/monitoring/scheduled-scans-and-alerts",
            label: "Continuous Monitoring & Alerts",
          },
        ],
        nextSteps: [
          { href: "/features/automated-monitoring", label: "Automated DNS Change Monitoring" },
          { href: "/solutions/small-businesses", label: "Email Spoofing Defense for SMBs" },
          { href: "/glossary#dmarc", label: "DMARC Glossary Definition" },
        ],
      };
    }
    return {
      tools: [
        {
          href: "/tools/website-security-checker",
          label: "Website Security Checker",
          description: "Run a passive external scan for HTTPS, headers, cookies, and DNS.",
        },
        {
          href: "/tools/ssl-checker",
          label: "SSL & TLS Certificate Checker",
          description: "Check certificate expiration, issuer chain, and TLS support.",
        },
        {
          href: "/tools/security-headers-checker",
          label: "HTTP Security Headers Checker",
          description: "Audit missing browser protection headers on your live domain.",
        },
      ],
      docs: [
        {
          href: "/docs/getting-started/first-security-scan",
          label: "Running Your First Security Scan",
        },
        {
          href: "/docs/getting-started/understanding-security-scores",
          label: "Understanding Security Scores",
        },
      ],
      nextSteps: [
        slug === "what-is-website-security-beginners-guide"
          ? { href: "/blog/how-to-check-your-website-security", label: "Step-by-Step Website Security Audit Guide" }
          : { href: "/blog/what-is-website-security-beginners-guide", label: "Website Security Fundamentals for Beginners" },
        { href: "/features/ai-security-advisor", label: "AI Security Advisor Fix Plans" },
        { href: "/solutions/small-businesses", label: "Website Security for Small Businesses" },
      ],
    };
  };

  const contextualResources = getContextualResources(ctaVariant, post.slug);

  return (
    <div className="flex flex-col min-h-screen bg-[#EFF5FF]">
      {/* Schema.org Structured Data */}
      <JsonLd data={articleJsonLd} />
      <JsonLd data={breadcrumbJsonLd} />
      {faqJsonLd && <JsonLd data={faqJsonLd} />}
      <BlogArticleTelemetry slug={post.slug} />

      <Navbar />

      <main className="flex-1 py-8 sm:py-12">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          {/* Breadcrumbs Navigation */}
          <div className="max-w-[760px] lg:max-w-6xl mx-auto mb-5">
            <ArticleBreadcrumbs category={post.category} title={post.title} />
          </div>

          {/* Two-Column Editorial Layout (Content + Optional Sticky TOC) */}
          <div className="flex flex-col lg:flex-row items-start justify-center gap-8 xl:gap-12">
            {/* Primary Reading Column */}
            <article className="w-full min-w-0 max-w-[760px] bg-white rounded-3xl border border-[#DCE7F5] p-5 sm:p-8 lg:p-11 shadow-[0_12px_32px_-18px_rgba(16,24,40,0.12)] space-y-7">
              {/* Structured Article Header */}
              <ArticleHeader post={post} />

              {/* High-Resolution Featured Image or Category Vector Illustration */}
              <figure className="my-6">
                <div className="relative aspect-[16/9] w-full overflow-hidden rounded-2xl border border-[#DCE7F5] bg-[#F8FAFC]">
                  {featuredImageUrl ? (
                    <Image
                      src={featuredImageUrl}
                      alt={featuredImageAlt}
                      fill
                      sizes="(max-width: 768px) 100vw, 760px"
                      priority
                      unoptimized={isUnconfiguredExternalImage(featuredImageUrl)}
                      className="object-cover"
                    />
                  ) : (
                    <CategoryFallbackIllustration
                      categorySlug={post.category?.slug}
                      categoryName={post.category?.name}
                      slug={post.slug}
                      title={post.title}
                      variant="hero"
                    />
                  )}
                </div>
                {featuredImageUrl && featuredImageCaption && (
                  <figcaption className="text-center text-xs text-[#475467] mt-2.5 italic">
                    {featuredImageCaption}
                  </figcaption>
                )}
              </figure>

              {/* Mobile Collapsible Table of Contents (>=3 headings only) */}
              <ArticleTableOfContents items={tocItems} variant="mobile" />

              {/* Safe Server-Rendered Markdown Content Body */}
              <section aria-label="Article content" className="pt-1 min-w-0">
                <ServerMarkdownRenderer content={post.content} theme="light" />
              </section>

              {/* Visible Frequently Asked Questions (FAQ) */}
              <ArticleFaqAccordion items={renderedFaqs} />

              {/* Share & Return-to-Blog Controls */}
              <div className="pt-4 border-t border-[#DCE7F5]">
                <ArticleShareBar title={post.title} slug={post.slug} />
              </div>

              {/* Single Contextual Next-Step CTA */}
              <BlogCTA
                theme="light"
                className="my-6"
                variant={ctaVariant}
                articleSlug={post.slug}
                source="blog_article"
                campaign={post.slug}
              />

              {/* Newsletter Dispatch */}
              <div className="pt-2">
                <NewsletterSignup
                  theme="light"
                  source={`article_${post.slug}`}
                  title="Subscribe to Security Insights"
                  description="Receive practical defensive blueprints, vulnerability analyses, and security updates directly from our engineering team."
                />
              </div>
            </article>

            {/* Desktop Sticky Table of Contents Sidebar (>=3 headings only) */}
            {tocItems.length >= 3 && (
              <ArticleTableOfContents items={tocItems} variant="desktop" />
            )}
          </div>

          {/* Contextual Tools & Documentation Links (Cohesive Light Cards) */}
          <section
            aria-label="Useful website security tools"
            className="max-w-[760px] lg:max-w-6xl mx-auto mt-10 rounded-3xl border border-[#DCE7F5] bg-white p-6 sm:p-8 shadow-[0_8px_24px_-14px_rgba(16,24,40,0.08)]"
          >
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-5">
              <div className="flex items-center gap-2">
                <Wrench className="w-5 h-5 text-[#155EEF]" aria-hidden="true" />
                <h2 className="text-lg sm:text-xl font-bold text-[#101828] tracking-tight">
                  Useful Website Security Tools
                </h2>
              </div>
              <Link
                href="/tools"
                className="text-xs sm:text-sm font-semibold text-[#155EEF] hover:text-[#1D4ED8] inline-flex items-center gap-1"
              >
                <span>All free tools</span>
                <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-5">
              {contextualResources.tools.map((tool) => (
                <Link
                  key={tool.href}
                  href={tool.href}
                  className="group rounded-2xl border border-[#DCE7F5] bg-[#F8FAFC] hover:bg-[#EFF5FF]/70 hover:border-[#155EEF]/50 p-4 sm:p-5 transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
                >
                  <div className="flex items-center justify-between gap-2 text-sm font-bold text-[#101828] group-hover:text-[#155EEF]">
                    <span>{tool.label}</span>
                    <ArrowRight className="w-4 h-4 text-[#155EEF] shrink-0" aria-hidden="true" />
                  </div>
                  <p className="mt-1.5 text-xs leading-relaxed text-[#475467]">
                    {tool.description}
                  </p>
                </Link>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pt-4 border-t border-[#DCE7F5] text-xs text-[#475467]">
              <span className="font-semibold text-[#101828]">Documentation:</span>
              {contextualResources.docs.map((doc) => (
                <Link
                  key={doc.href}
                  href={doc.href}
                  className="text-[#155EEF] hover:text-[#1D4ED8] font-medium underline underline-offset-4"
                >
                  {doc.label}
                </Link>
              ))}
              <Link
                href="/blog"
                className="text-[#101828] hover:text-[#155EEF] font-semibold underline underline-offset-4 ml-auto"
              >
                All Security Guides
              </Link>
            </div>

            {contextualResources.nextSteps && contextualResources.nextSteps.length > 0 && (
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2 pt-2.5 text-xs text-[#475467]">
                <span className="font-semibold text-[#101828]">
                  Related capabilities &amp; next steps:
                </span>
                {contextualResources.nextSteps.map((step) => (
                  <Link
                    key={step.href}
                    href={step.href}
                    className="text-[#155EEF] hover:text-[#1D4ED8] font-medium underline underline-offset-4"
                  >
                    {step.label}
                  </Link>
                ))}
              </div>
            )}
          </section>

          {/* Related Articles Section */}
          <div className="max-w-[760px] lg:max-w-6xl mx-auto mt-10">
            <RelatedArticles posts={post.related_posts} />
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
