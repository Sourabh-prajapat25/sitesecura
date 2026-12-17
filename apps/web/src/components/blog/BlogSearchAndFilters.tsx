"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Search, X, Filter, Tag as TagIcon, ChevronDown } from "lucide-react";
import { BlogCategory, BlogTag } from "@/types";

interface BlogSearchAndFiltersProps {
  categories: BlogCategory[];
  tags: BlogTag[];
  initialQuery: string;
  initialCategory: string;
  initialTag: string;
}

function buildBlogFilterHref(params: {
  q?: string | null;
  category?: string | null;
  tag?: string | null;
}): string {
  const sp = new URLSearchParams();
  if (params.q) sp.set("q", params.q);
  if (params.category) sp.set("category", params.category);
  if (params.tag) sp.set("tag", params.tag);
  const qs = sp.toString();
  return qs ? `/blog?${qs}` : "/blog";
}

export function BlogSearchAndFilters({
  categories,
  tags,
  initialQuery,
  initialCategory,
  initialTag,
}: BlogSearchAndFiltersProps) {
  const router = useRouter();
  const [searchInput, setSearchInput] = useState(initialQuery);
  const [topicsExpanded, setTopicsExpanded] = useState(Boolean(initialTag));

  useEffect(() => {
    setSearchInput(initialQuery);
  }, [initialQuery]);

  useEffect(() => {
    if (initialTag) setTopicsExpanded(true);
  }, [initialTag]);

  // Deduplicate display categories and hide empty categories cleanly
  const visibleCategories: BlogCategory[] = [];
  const seenCatNames = new Set<string>();
  for (const cat of categories) {
    const count = typeof cat.post_count === "number" ? cat.post_count : 1;
    const isSelected = initialCategory === cat.slug;
    if (count <= 0 && !isSelected) continue;
    const normName = cat.name.trim().toLowerCase();
    if (seenCatNames.has(normName) && !isSelected) continue;
    seenCatNames.add(normName);
    visibleCategories.push(cat);
  }

  // Filter popular tags to published post_count > 0, sorted by post_count descending
  const popularTags = [...tags]
    .filter((t) => (t.post_count ?? 0) > 0 || t.slug === initialTag)
    .sort((a, b) => (b.post_count ?? 0) - (a.post_count ?? 0))
    .slice(0, 10);

  const hasActiveFilters = Boolean(initialQuery || initialCategory || initialTag);
  const activeCategoryObj = categories.find((c) => c.slug === initialCategory);
  const activeTagObj = tags.find((t) => t.slug === initialTag);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const href = buildBlogFilterHref({
      q: searchInput.trim() || null,
      category: initialCategory || null,
      tag: initialTag || null,
    });
    router.push(href);
  };

  const handleClearSearch = () => {
    setSearchInput("");
    const href = buildBlogFilterHref({
      q: null,
      category: initialCategory || null,
      tag: initialTag || null,
    });
    router.push(href);
  };

  return (
    <section
      aria-label="Search and filter guides"
      className="bg-white p-4 sm:p-6 rounded-2xl border border-[#DCE7F5] shadow-[0_6px_24px_-12px_rgba(16,24,40,0.08)] space-y-5"
    >
      {/* Progressive-enhancement Search Form */}
      <form
        role="search"
        aria-label="Search website security articles"
        action="/blog"
        method="GET"
        onSubmit={handleSearchSubmit}
        className="space-y-2"
      >
        <label
          htmlFor="blog-search-input"
          className="block text-xs font-semibold text-[#101828]"
        >
          Search security guides
        </label>

        {initialCategory && (
          <input type="hidden" name="category" value={initialCategory} />
        )}
        {initialTag && <input type="hidden" name="tag" value={initialTag} />}

        <div className="relative flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5">
          <div className="relative flex-1">
            <Search
              className="w-4 h-4 text-[#475467] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
              aria-hidden="true"
            />
            <input
              id="blog-search-input"
              type="search"
              name="q"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search tutorials (e.g. HTTPS, CSP headers, DMARC, cookies)..."
              maxLength={150}
              className="w-full h-11 pl-10 pr-10 bg-[#F8FAFC] border border-[#DCE7F5] rounded-xl text-sm text-[#101828] placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:bg-white focus:border-[#155EEF] transition-colors"
            />
            {searchInput && (
              <button
                type="button"
                onClick={handleClearSearch}
                aria-label="Clear search query"
                className="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 text-[#475467] hover:text-[#101828] rounded-lg hover:bg-slate-200/70 transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            )}
          </div>

          <button
            type="submit"
            className="h-11 px-5 bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-sm font-semibold rounded-xl shadow-2xs transition-colors shrink-0 focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
          >
            Search
          </button>
        </div>
      </form>

      {/* Crawl-friendly Categories Navigation */}
      {visibleCategories.length > 0 && (
        <div className="space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-bold uppercase tracking-wider text-[#475467] flex items-center gap-1.5">
              <Filter className="w-3.5 h-3.5 text-[#155EEF]" aria-hidden="true" />
              Categories
            </span>
          </div>

          <nav
            aria-label="Article categories"
            className="flex items-center gap-2 overflow-x-auto no-scrollbar pb-1"
          >
            <Link
              href={buildBlogFilterHref({
                q: initialQuery || null,
                category: null,
                tag: initialTag || null,
              })}
              prefetch={false}
              aria-current={!initialCategory ? "true" : undefined}
              className={`whitespace-nowrap shrink-0 px-3.5 py-2 rounded-xl text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] ${
                !initialCategory
                  ? "bg-[#101828] text-white shadow-2xs"
                  : "bg-[#F8FAFC] text-[#475467] hover:text-[#101828] hover:bg-[#EFF5FF] border border-[#DCE7F5]"
              }`}
            >
              All Guides
            </Link>

            {visibleCategories.map((cat) => {
              const isActive = initialCategory === cat.slug;
              return (
                <Link
                  key={cat.id}
                  href={buildBlogFilterHref({
                    q: initialQuery || null,
                    category: isActive ? null : cat.slug,
                    tag: initialTag || null,
                  })}
                  prefetch={false}
                  aria-current={isActive ? "true" : undefined}
                  className={`whitespace-nowrap shrink-0 px-3.5 py-2 rounded-xl text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] ${
                    isActive
                      ? "bg-[#155EEF] text-white shadow-2xs"
                      : "bg-[#F8FAFC] text-[#475467] hover:text-[#101828] hover:bg-[#EFF5FF] border border-[#DCE7F5]"
                  }`}
                >
                  {cat.name}
                </Link>
              );
            })}
          </nav>
        </div>
      )}

      {/* Collapsible Popular Topics */}
      {popularTags.length > 0 && (
        <div className="pt-3 border-t border-[#DCE7F5]/80 space-y-2.5">
          <button
            type="button"
            onClick={() => setTopicsExpanded((prev) => !prev)}
            aria-expanded={topicsExpanded}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#475467] hover:text-[#101828] focus:outline-none focus:ring-2 focus:ring-[#155EEF] rounded-lg px-1 py-0.5"
          >
            <TagIcon className="w-3.5 h-3.5 text-[#155EEF]" aria-hidden="true" />
            <span>Popular topics ({popularTags.length})</span>
            <ChevronDown
              className={`w-3.5 h-3.5 transition-transform duration-150 ${
                topicsExpanded ? "rotate-180" : ""
              }`}
              aria-hidden="true"
            />
          </button>

          {topicsExpanded && (
            <div className="flex flex-wrap items-center gap-2 pt-1">
              {popularTags.map((t) => {
                const isSelected = initialTag === t.slug;
                return (
                  <Link
                    key={t.id}
                    href={buildBlogFilterHref({
                      q: initialQuery || null,
                      category: initialCategory || null,
                      tag: isSelected ? null : t.slug,
                    })}
                    prefetch={false}
                    aria-current={isSelected ? "true" : undefined}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] ${
                      isSelected
                        ? "bg-[#155EEF] text-white font-semibold"
                        : "bg-[#F8FAFC] text-[#475467] hover:text-[#101828] hover:bg-[#EFF5FF] border border-[#DCE7F5]"
                    }`}
                  >
                    <span>#{t.name}</span>
                    {typeof t.post_count === "number" && t.post_count > 0 && (
                      <span
                        className={`text-[10px] ${
                          isSelected ? "text-blue-100" : "text-slate-400"
                        }`}
                      >
                        ({t.post_count})
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Active Filter Indicators & Reset */}
      {hasActiveFilters && (
        <div className="flex flex-wrap items-center gap-2 pt-3 border-t border-[#DCE7F5]/80 text-xs">
          <span className="text-[#475467] font-medium">Active filters:</span>

          {initialQuery && (
            <Link
              href={buildBlogFilterHref({
                q: null,
                category: initialCategory || null,
                tag: initialTag || null,
              })}
              prefetch={false}
              aria-label={`Search: "${initialQuery}" — Remove search filter`}
              className="inline-flex items-center gap-1.5 bg-[#EFF5FF] text-[#155EEF] px-2.5 py-1 rounded-lg font-medium border border-[#DCE7F5] hover:bg-blue-100/70 transition-colors"
            >
              <span>Search: &quot;{initialQuery}&quot;</span>
              <X className="w-3 h-3" aria-hidden="true" />
            </Link>
          )}

          {initialCategory && (
            <Link
              href={buildBlogFilterHref({
                q: initialQuery || null,
                category: null,
                tag: initialTag || null,
              })}
              prefetch={false}
              aria-label={`Category: ${activeCategoryObj?.name || initialCategory} — Remove category filter`}
              className="inline-flex items-center gap-1.5 bg-[#EFF5FF] text-[#155EEF] px-2.5 py-1 rounded-lg font-medium border border-[#DCE7F5] hover:bg-blue-100/70 transition-colors"
            >
              <span>Category: {activeCategoryObj?.name || initialCategory}</span>
              <X className="w-3 h-3" aria-hidden="true" />
            </Link>
          )}

          {initialTag && (
            <Link
              href={buildBlogFilterHref({
                q: initialQuery || null,
                category: initialCategory || null,
                tag: null,
              })}
              prefetch={false}
              aria-label={`Topic: #${activeTagObj?.name || initialTag} — Remove topic filter`}
              className="inline-flex items-center gap-1.5 bg-[#EFF5FF] text-[#155EEF] px-2.5 py-1 rounded-lg font-medium border border-[#DCE7F5] hover:bg-blue-100/70 transition-colors"
            >
              <span>Topic: #{activeTagObj?.name || initialTag}</span>
              <X className="w-3 h-3" aria-hidden="true" />
            </Link>
          )}

          <Link
            href="/blog"
            prefetch={false}
            className="text-xs font-semibold text-[#155EEF] hover:text-[#1D4ED8] ml-auto underline underline-offset-2"
          >
            Reset all filters
          </Link>
        </div>
      )}
    </section>
  );
}
