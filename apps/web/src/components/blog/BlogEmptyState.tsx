import React from "react";
import Link from "next/link";
import { SearchX, RotateCcw, BookOpen } from "lucide-react";

interface BlogEmptyStateProps {
  hasActiveFilters: boolean;
  activeQuery?: string | null;
  activeCategory?: string | null;
  activeTag?: string | null;
  isOutOfRangePage?: boolean;
  currentPage?: number;
  totalPages?: number;
  resetHref?: string;
}

export function BlogEmptyState({
  hasActiveFilters,
  activeQuery,
  activeCategory,
  activeTag,
  isOutOfRangePage = false,
  currentPage = 1,
  totalPages = 1,
  resetHref = "/blog",
}: BlogEmptyStateProps) {
  const headingText = activeQuery
    ? "No matching search results found"
    : activeCategory
    ? "No articles found in this category"
    : activeTag
    ? "No articles found for this topic"
    : isOutOfRangePage
    ? `No articles on page ${currentPage}`
    : "No guides published yet";

  const showResetAction = hasActiveFilters || isOutOfRangePage;

  return (
    <div className="py-16 text-center bg-white rounded-3xl border border-[#DCE7F5] p-6 sm:p-10 space-y-5 shadow-2xs max-w-2xl mx-auto">
      <div className="w-14 h-14 rounded-2xl bg-[#EFF5FF] border border-[#DCE7F5] flex items-center justify-center mx-auto text-[#155EEF]">
        {showResetAction ? (
          <SearchX className="w-7 h-7" aria-hidden="true" />
        ) : (
          <BookOpen className="w-7 h-7" aria-hidden="true" />
        )}
      </div>

      <div className="space-y-2">
        <h3 className="text-xl font-bold text-[#101828] tracking-tight">
          {headingText}
        </h3>
        <p className="text-sm text-[#475467] max-w-md mx-auto leading-relaxed">
          {hasActiveFilters ? (
            <>
              We couldn&apos;t find any published guides matching{" "}
              {activeQuery && (
                <span className="font-semibold text-[#101828]">&quot;{activeQuery}&quot;</span>
              )}
              {activeCategory && <span> category &quot;{activeCategory}&quot;</span>}
              {activeTag && <span> topic #{activeTag}</span>}. Try another keyword or clear your
              active filters.
            </>
          ) : isOutOfRangePage ? (
            <>
              Requested page {currentPage} exceeds the available{" "}
              {totalPages === 1 ? "1 page" : `${totalPages} pages`} of published guides. Return to
              the first page to browse all security guides.
            </>
          ) : (
            "Our engineering team is currently preparing technical security publications. Check back soon or explore our free diagnostic tools below."
          )}
        </p>
      </div>

      {showResetAction ? (
        <div className="pt-1">
          <Link
            href={resetHref}
            className="inline-flex items-center gap-2 min-h-[40px] px-5 py-2 bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-xs font-semibold rounded-xl shadow-2xs transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
          >
            <RotateCcw className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{isOutOfRangePage && !hasActiveFilters ? "Back to page 1" : "Reset all filters"}</span>
          </Link>
        </div>
      ) : (
        <div className="pt-1">
          <Link
            href="/tools/website-security-checker"
            className="inline-flex items-center gap-2 min-h-[40px] px-5 py-2 bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-xs font-semibold rounded-xl shadow-2xs transition-colors"
          >
            <span>Try Website Security Checker</span>
          </Link>
        </div>
      )}
    </div>
  );
}
