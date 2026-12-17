"use client";

import React from "react";
import { BlogPostSummary, BlogCategory, BlogTag } from "@/types";
import { FeaturedArticle } from "@/components/blog/FeaturedArticle";
import { BlogSearchAndFilters } from "@/components/blog/BlogSearchAndFilters";
import { BlogGrid } from "@/components/blog/BlogGrid";
import { BlogArticleCard } from "@/components/blog/BlogArticleCard";
import { BlogPagination } from "@/components/blog/BlogPagination";
import { BlogEmptyState } from "@/components/blog/BlogEmptyState";
import { BlogErrorState } from "@/components/blog/BlogErrorState";

interface BlogDirectoryClientProps {
  initialPosts: BlogPostSummary[];
  initialCategories: BlogCategory[];
  initialTags: BlogTag[];
  initialTotal: number;
  initialTotalPages: number;
  initialHasNext: boolean;
  initialHasPrevious: boolean;
  initialQuery: string;
  initialCategory: string;
  initialTag: string;
  initialPage: number;
  initialError?: string | null;
}

export function BlogDirectoryClient({
  initialPosts,
  initialCategories,
  initialTags,
  initialTotal,
  initialTotalPages,
  initialHasNext,
  initialHasPrevious,
  initialQuery,
  initialCategory,
  initialTag,
  initialPage,
  initialError = null,
}: BlogDirectoryClientProps) {
  const hasActiveFilters = Boolean(initialQuery || initialCategory || initialTag);
  const featuredPost =
    !hasActiveFilters && initialPage === 1 && initialPosts.length > 0
      ? initialPosts.find((p) => p.is_featured) || null
      : null;
  const gridPosts = featuredPost
    ? initialPosts.filter((p) => p.id !== featuredPost.id)
    : initialPosts;
  const activeCategoryObj = initialCategories.find((c) => c.slug === initialCategory);

  const buildPageHref = (page: number) => {
    const params = new URLSearchParams();
    if (initialQuery) params.set("q", initialQuery);
    if (initialCategory) params.set("category", initialCategory);
    if (initialTag) params.set("tag", initialTag);
    if (page > 1) params.set("page", String(page));
    const qs = params.toString();
    return qs ? `/blog?${qs}` : "/blog";
  };

  return (
    <div className="space-y-10">
      {!initialError && featuredPost && (
        <section aria-label="Featured article spotlight">
          <FeaturedArticle post={featuredPost} />
        </section>
      )}

      <BlogSearchAndFilters
        categories={initialCategories}
        tags={initialTags}
        initialQuery={initialQuery}
        initialCategory={initialCategory}
        initialTag={initialTag}
      />

      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 px-1">
        <div>
          <h2 className="text-xl sm:text-2xl font-bold text-[#101828] tracking-tight">
            {activeCategoryObj
              ? `${activeCategoryObj.name} Articles`
              : initialTag
              ? `Articles Tagged #${initialTag}`
              : initialQuery
              ? `Search Results for "${initialQuery}"`
              : "Published Website Security Guides"}
          </h2>
          {activeCategoryObj?.description && (
            <p className="text-xs sm:text-sm text-[#475467] mt-1">
              {activeCategoryObj.description}
            </p>
          )}
        </div>
      </div>

      {initialError ? (
        <BlogErrorState message={initialError} retryHref={buildPageHref(initialPage)} />
      ) : initialPosts.length === 0 ? (
        <BlogEmptyState
          hasActiveFilters={hasActiveFilters}
          activeQuery={initialQuery}
          activeCategory={initialCategory}
          activeTag={initialTag}
        />
      ) : (
        <section aria-label="Security guides collection">
          <BlogGrid>
            {gridPosts.map((post) => (
              <BlogArticleCard key={post.id} post={post} />
            ))}
          </BlogGrid>
        </section>
      )}

      {!initialError && initialTotalPages > 1 && (
        <BlogPagination
          currentPage={initialPage}
          totalPages={initialTotalPages}
          hasNext={initialHasNext}
          hasPrevious={initialHasPrevious}
          totalItems={initialTotal}
          buildPageHref={buildPageHref}
        />
      )}
    </div>
  );
}
