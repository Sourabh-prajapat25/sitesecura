import React, { cache } from "react";
import type { Metadata } from "next";
import Link from "next/link";
import {
  ArrowRight,
  Lock,
  FileCode,
  Mail,
  ShieldCheck,
  Globe,
  Layers,
  BookOpen,
  CreditCard,
  Activity,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { JsonLd } from "@/components/JsonLd";
import { api } from "@/lib/api";
import {
  buildBlogListingMetadata,
  buildBlogListingBreadcrumbJsonLd,
  buildBlogListingCollectionJsonLd,
} from "@/lib/seo";
import { BlogPostSummary, BlogCategory, BlogTag } from "@/types";
import { BlogHero } from "@/components/blog/BlogHero";
import { BlogSearchAndFilters } from "@/components/blog/BlogSearchAndFilters";
import { FeaturedArticle } from "@/components/blog/FeaturedArticle";
import { BlogGrid } from "@/components/blog/BlogGrid";
import { BlogArticleCard } from "@/components/blog/BlogArticleCard";
import { BlogPagination } from "@/components/blog/BlogPagination";
import { BlogEmptyState } from "@/components/blog/BlogEmptyState";
import { BlogErrorState } from "@/components/blog/BlogErrorState";
import { BlogCTA } from "@/components/blog/BlogCTA";
import { NewsletterSignup } from "@/components/blog/NewsletterSignup";

export const revalidate = 300;

interface BlogPageProps {
  searchParams?: {
    q?: string;
    category?: string;
    tag?: string;
    page?: string;
  };
}

const VERIFIED_SECURITY_RESOURCES = [
  {
    title: "Website Security Checker",
    description:
      "Run a free passive security check across HTTPS, headers, cookies, SPF and DMARC.",
    href: "/tools/website-security-checker",
    category: "Free Security Tool",
    icon: ShieldCheck,
  },
  {
    title: "SSL & TLS Checker",
    description:
      "Inspect certificate expiration, issuer chain, SAN entries and TLS protocol posture.",
    href: "/tools/ssl-checker",
    category: "Free Security Tool",
    icon: Lock,
  },
  {
    title: "Security Headers Checker",
    description:
      "Audit HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options and Referrer-Policy.",
    href: "/tools/security-headers-checker",
    category: "Free Security Tool",
    icon: FileCode,
  },
  {
    title: "DNS & DNSSEC Checker",
    description:
      "Verify live DNS resolution, A/AAAA/MX/TXT/NS/CAA records and DNSSEC signatures.",
    href: "/tools/dns-checker",
    category: "Free Security Tool",
    icon: Globe,
  },
  {
    title: "Email Security Checker",
    description:
      "Inspect published SPF and DMARC records and align email authentication policies.",
    href: "/tools/email-security-checker",
    category: "Free Security Tool",
    icon: Mail,
  },
  {
    title: "HTTP Status & Redirect Checker",
    description:
      "Trace redirect hops, HTTPS upgrades, response codes and canonical host consistency.",
    href: "/tools/http-status-checker",
    category: "Free Security Tool",
    icon: Layers,
  },
  {
    title: "Monitoring & Alert Features",
    description:
      "See how automated daily scans, change detection and email notifications protect production sites.",
    href: "/features",
    category: "Platform",
    icon: Activity,
  },
  {
    title: "Plans & Pricing",
    description:
      "Compare free perimeter scans with continuous website monitoring plans for owners and agencies.",
    href: "/pricing",
    category: "Platform",
    icon: CreditCard,
  },
  {
    title: "Technical Security Docs",
    description:
      "Read reference documentation on security scoring, individual checks and header hardening.",
    href: "/docs",
    category: "Documentation",
    icon: BookOpen,
  },
  {
    title: "Cybersecurity Glossary",
    description:
      "Browse clear A–Z definitions for 65+ SSL/TLS, HTTP header, DNS, DMARC, and cookie security terms.",
    href: "/glossary",
    category: "Reference",
    icon: BookOpen,
  },
  {
    title: "Guides & Learning Paths",
    description:
      "Follow role-based security hardening roadmaps paired with free testing tools.",
    href: "/resources",
    category: "Resources",
    icon: ShieldCheck,
  },
  {
    title: "Agency Security Solutions",
    description:
      "See how agencies monitor multi-client websites with white-label PDF audit reports.",
    href: "/solutions/agencies",
    category: "Solutions",
    icon: Activity,
  },
];

const getBlogListingData = cache(async function getBlogListingData(
  qParam: string,
  categoryParam: string,
  tagParam: string,
  currentPage: number
) {
  let posts: BlogPostSummary[] = [];
  let categories: BlogCategory[] = [];
  let tags: BlogTag[] = [];
  let total = 0;
  let totalPages = 1;
  let hasNext = false;
  let hasPrevious = false;
  let error: string | null = null;

  try {
    const [postsRes, catsRes, tagsRes] = await Promise.all([
      api.getBlogPosts(
        {
          q: qParam || undefined,
          category: categoryParam || undefined,
          tag: tagParam || undefined,
          page: currentPage,
          page_size: 9,
        },
        qParam
          ? { cache: "no-store" }
          : { next: { revalidate: 300, tags: ["blog", "blog-posts"] } }
      ),
      api
        .getBlogCategories({
          next: { revalidate: 600, tags: ["blog", "blog-categories"] },
        })
        .catch(() => []),
      api
        .getBlogTags({ next: { revalidate: 600, tags: ["blog", "blog-tags"] } })
        .catch(() => []),
    ]);

    categories = Array.isArray(catsRes) ? catsRes : [];
    tags = Array.isArray(tagsRes) ? tagsRes : [];

    if (postsRes && Array.isArray(postsRes.items)) {
      posts = postsRes.items;
      total = postsRes.total;
      totalPages = postsRes.total_pages || 1;
      hasNext = Boolean(postsRes.has_next);
      hasPrevious = Boolean(postsRes.has_previous);
    } else if (Array.isArray(postsRes)) {
      posts = postsRes;
      total = postsRes.length;
    }
  } catch {
    error =
      "Unable to load security guides right now. Please try refreshing in a moment.";
  }

  return {
    posts,
    categories,
    tags,
    total,
    totalPages,
    hasNext,
    hasPrevious,
    error,
  };
});

function parseBlogParams(searchParams?: BlogPageProps["searchParams"]) {
  const qParam = (searchParams?.q || "").trim();
  const categoryParam = (searchParams?.category || "").trim();
  const tagParam = (searchParams?.tag || "").trim();
  const parsedPage = parseInt(searchParams?.page || "1", 10);
  const currentPage = isNaN(parsedPage) || parsedPage < 1 ? 1 : parsedPage;
  return { qParam, categoryParam, tagParam, currentPage };
}

export async function generateMetadata({
  searchParams,
}: BlogPageProps): Promise<Metadata> {
  const { qParam, categoryParam, tagParam, currentPage } =
    parseBlogParams(searchParams);
  const { categories, tags, total } = await getBlogListingData(
    qParam,
    categoryParam,
    tagParam,
    currentPage
  );
  const activeCategory = categories.find((c) => c.slug === categoryParam);
  const activeTag = tags.find((t) => t.slug === tagParam);

  return buildBlogListingMetadata({
    q: qParam,
    category: categoryParam,
    tag: tagParam,
    page: currentPage,
    activeCategory,
    activeTag,
    totalPosts: total,
  });
}

export default async function BlogListPage({ searchParams }: BlogPageProps) {
  const { qParam, categoryParam, tagParam, currentPage } =
    parseBlogParams(searchParams);
  const {
    posts,
    categories,
    tags,
    total,
    totalPages,
    hasNext,
    hasPrevious,
    error,
  } = await getBlogListingData(qParam, categoryParam, tagParam, currentPage);

  const hasActiveFilters = Boolean(qParam || categoryParam || tagParam);
  const featuredPost =
    !hasActiveFilters && currentPage === 1 && posts.length > 0
      ? posts.find((p) => p.is_featured) || null
      : null;
  const gridPosts = featuredPost
    ? posts.filter((p) => p.id !== featuredPost.id)
    : posts;
  const activeCategoryObj = categories.find((c) => c.slug === categoryParam);
  const activeTagObj = tags.find((t) => t.slug === tagParam);

  const buildPageHref = (page: number) => {
    const params = new URLSearchParams();
    if (qParam) params.set("q", qParam);
    if (categoryParam) params.set("category", categoryParam);
    if (tagParam) params.set("tag", tagParam);
    if (page > 1) params.set("page", String(page));
    const qs = params.toString();
    return qs ? `/blog?${qs}` : "/blog";
  };

  const currentPath = buildPageHref(currentPage);
  const breadcrumbSchema = buildBlogListingBreadcrumbJsonLd({
    category: activeCategoryObj,
    tag: activeTagObj,
  });
  const collectionSchema = buildBlogListingCollectionJsonLd({
    path: currentPath,
    posts,
    activeCategory: activeCategoryObj,
  });

  return (
    <div className="flex flex-col min-h-screen bg-[#EFF5FF]">
      <JsonLd data={breadcrumbSchema} />
      <JsonLd data={collectionSchema} />

      <Navbar />

      <main className="flex-1">
        {/* Section 1: Two-Column Publication Hero */}
        <BlogHero />

        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-10 sm:space-y-12">
          {/* Section 2: Unified Search & Category Discovery Panel */}
          <BlogSearchAndFilters
            categories={categories}
            tags={tags}
            initialQuery={qParam}
            initialCategory={categoryParam}
            initialTag={tagParam}
          />

          {/* Section 3: Data-Driven Featured Article (Rendered Only If One Exists) */}
          {!error && featuredPost && (
            <section aria-label="Featured security guide">
              <FeaturedArticle post={featuredPost} />
            </section>
          )}

          {/* Section 4 & 5: Published Guides Grid / Empty / Error States */}
          <section id="guides" aria-labelledby="guides-section-heading" className="space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2">
              <div className="space-y-1">
                <h2
                  id="guides-section-heading"
                  className="text-2xl sm:text-[28px] font-bold text-[#101828] tracking-tight"
                >
                  {activeCategoryObj
                    ? `${activeCategoryObj.name} Guides`
                    : activeTagObj
                    ? `#${activeTagObj.name} Guides`
                    : qParam
                    ? `Search Results for "${qParam}"`
                    : "Published Website Security Guides"}
                </h2>
                <p className="text-sm text-[#475467]">
                  {activeCategoryObj?.description ||
                    "Explore practical tutorials and clear technical guides to improve your website's security."}
                </p>
              </div>

              {!error && (
                <div className="flex items-center gap-3 text-xs text-[#475467] font-medium shrink-0">
                  <span>
                    Showing <span className="font-semibold text-[#101828]">{total}</span>{" "}
                    {total === 1 ? "guide" : "guides"}
                  </span>
                  {totalPages > 1 && (
                    <span>
                      Page {currentPage} of {totalPages}
                    </span>
                  )}
                </div>
              )}
            </div>

            {error ? (
              <BlogErrorState message={error} retryHref={currentPath} />
            ) : posts.length === 0 ? (
              <BlogEmptyState
                hasActiveFilters={hasActiveFilters}
                activeQuery={qParam}
                activeCategory={categoryParam}
                activeTag={tagParam}
                isOutOfRangePage={total > 0 && currentPage > totalPages}
                currentPage={currentPage}
                totalPages={totalPages}
              />
            ) : gridPosts.length > 0 ? (
              <BlogGrid>
                {gridPosts.map((post) => (
                  <BlogArticleCard key={post.id} post={post} />
                ))}
              </BlogGrid>
            ) : (
              featuredPost && (
                <div className="text-center py-6 text-xs text-[#475467]">
                  All matching guides are displayed in the featured spotlight above.
                </div>
              )
            )}

            {/* Section 6: Server-Rendered Crawlable Pagination */}
            {!error && totalPages > 1 && (
              <BlogPagination
                currentPage={currentPage}
                totalPages={totalPages}
                hasNext={hasNext}
                hasPrevious={hasPrevious}
                totalItems={total}
                buildPageHref={buildPageHref}
              />
            )}
          </section>

          {/* Section 7: Verified Internal Resource Discovery */}
          <section
            aria-labelledby="blog-resources-heading"
            className="bg-white rounded-3xl p-6 sm:p-8 lg:p-10 border border-[#DCE7F5] shadow-[0_8px_24px_-12px_rgba(16,24,40,0.08)] space-y-6"
          >
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div className="max-w-2xl space-y-1.5">
                <h2
                  id="blog-resources-heading"
                  className="text-xl sm:text-2xl font-bold text-[#101828] tracking-tight"
                >
                  Explore More Website Security Resources
                </h2>
                <p className="text-sm text-[#475467] leading-relaxed">
                  Pair these technical guides with SiteSecura&apos;s free diagnostic utilities,
                  monitoring platform and reference documentation.
                </p>
              </div>
              <Link
                href="/tools"
                className="text-xs sm:text-sm font-semibold text-[#155EEF] hover:text-[#1D4ED8] inline-flex items-center gap-1.5 shrink-0"
              >
                <span>View all security tools</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {VERIFIED_SECURITY_RESOURCES.map((item) => {
                const ResourceIcon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className="group rounded-2xl bg-[#F8FAFC] hover:bg-[#EFF5FF]/70 border border-[#DCE7F5] hover:border-[#155EEF]/50 p-4 sm:p-5 flex flex-col justify-between gap-3 transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <div className="w-9 h-9 rounded-xl bg-white border border-[#DCE7F5] text-[#155EEF] flex items-center justify-center shrink-0">
                          <ResourceIcon className="w-4 h-4" aria-hidden="true" />
                        </div>
                        <span className="text-[11px] font-semibold text-[#475467]">
                          {item.category}
                        </span>
                      </div>
                      <h3 className="text-sm sm:text-base font-bold text-[#101828] group-hover:text-[#155EEF] transition-colors">
                        {item.title}
                      </h3>
                      <p className="text-xs text-[#475467] leading-relaxed">
                        {item.description}
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#155EEF]">
                      <span>Open resource</span>
                      <ArrowRight
                        className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform"
                        aria-hidden="true"
                      />
                    </span>
                  </Link>
                );
              })}
            </div>
          </section>

          {/* Section 8: Light-Theme Newsletter & Diagnostic CTA */}
          <NewsletterSignup
            theme="light"
            source="blog_list"
            title="SiteSecura Security Dispatch"
            description="Receive practical website security guides, SSL/TLS best practices, and defensive configuration updates directly in your inbox."
          />

          <BlogCTA
            theme="light"
            source="blog_list"
            campaign="blog_list_bottom_cta"
          />
        </div>
      </main>

      <Footer />
    </div>
  );
}
