"use client";

import React, { useState, useEffect, useCallback } from "react";
import { useRouter } from "next/navigation";
import { BlogCategory, BlogTag } from "@/types";
import { BlogSearch } from "@/components/blog/BlogSearch";
import { BlogFilters } from "@/components/blog/BlogFilters";

interface BlogSearchPanelClientProps {
  categories: BlogCategory[];
  tags: BlogTag[];
  initialQuery: string;
  initialCategory: string;
  initialTag: string;
  initialPage: number;
}

export function BlogSearchPanelClient({
  categories,
  tags,
  initialQuery,
  initialCategory,
  initialTag,
  initialPage,
}: BlogSearchPanelClientProps) {
  const router = useRouter();
  const [searchInput, setSearchInput] = useState(initialQuery);

  useEffect(() => {
    setSearchInput(initialQuery);
  }, [initialQuery]);

  const updateFilters = useCallback(
    (newParams: {
      q?: string | null;
      category?: string | null;
      tag?: string | null;
      page?: number | null;
    }) => {
      const params = new URLSearchParams();
      const nextQ = newParams.q !== undefined ? newParams.q : initialQuery;
      const nextCat =
        newParams.category !== undefined ? newParams.category : initialCategory;
      const nextTag = newParams.tag !== undefined ? newParams.tag : initialTag;
      const nextPage = newParams.page !== undefined ? newParams.page : initialPage;

      if (nextQ) params.set("q", nextQ);
      if (nextCat) params.set("category", nextCat);
      if (nextTag) params.set("tag", nextTag);
      if (nextPage && nextPage > 1) params.set("page", String(nextPage));

      const qs = params.toString();
      router.push(`/blog${qs ? `?${qs}` : ""}`);
    },
    [router, initialQuery, initialCategory, initialTag, initialPage]
  );

  const handleSearchSubmit = () => {
    updateFilters({ q: searchInput.trim() || null, page: 1 });
  };

  const handleClearSearch = () => {
    setSearchInput("");
    updateFilters({ q: null, page: 1 });
  };

  const handleSelectCategory = (slug: string | null) => {
    updateFilters({ category: slug, page: 1 });
  };

  const handleSelectTag = (slug: string | null) => {
    updateFilters({ tag: slug, page: 1 });
  };

  const handleClearAllFilters = () => {
    setSearchInput("");
    router.push("/blog");
  };

  return (
    <section
      aria-label="Search and filter guides"
      className="bg-white p-5 sm:p-6 rounded-3xl border border-slate-200/90 shadow-sm space-y-5"
    >
      <BlogSearch
        value={searchInput}
        onChange={setSearchInput}
        onSubmit={handleSearchSubmit}
        onClear={handleClearSearch}
      />

      <BlogFilters
        categories={categories}
        tags={tags}
        activeCategory={initialCategory || null}
        activeTag={initialTag || null}
        activeQuery={initialQuery || null}
        onSelectCategory={handleSelectCategory}
        onSelectTag={handleSelectTag}
        onClearQuery={handleClearSearch}
        onClearAll={handleClearAllFilters}
      />
    </section>
  );
}
