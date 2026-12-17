import React from "react";
import Link from "next/link";
import { ChevronLeft, ChevronRight } from "lucide-react";

interface BlogPaginationProps {
  currentPage: number;
  totalPages: number;
  hasNext: boolean;
  hasPrevious: boolean;
  totalItems?: number;
  buildPageHref: (page: number) => string;
}

export function BlogPagination({
  currentPage,
  totalPages,
  hasNext,
  hasPrevious,
  totalItems,
  buildPageHref,
}: BlogPaginationProps) {
  if (totalPages <= 1) return null;

  const getPageNumbers = () => {
    const pages: (number | string)[] = [];
    if (totalPages <= 7) {
      for (let i = 1; i <= totalPages; i++) pages.push(i);
    } else if (currentPage <= 4) {
      pages.push(1, 2, 3, 4, 5, "...", totalPages);
    } else if (currentPage >= totalPages - 3) {
      pages.push(
        1,
        "...",
        totalPages - 4,
        totalPages - 3,
        totalPages - 2,
        totalPages - 1,
        totalPages
      );
    } else {
      pages.push(
        1,
        "...",
        currentPage - 1,
        currentPage,
        currentPage + 1,
        "...",
        totalPages
      );
    }
    return pages;
  };

  const pageNumbers = getPageNumbers();

  return (
    <nav
      role="navigation"
      aria-label="Blog pagination navigation"
      className="flex flex-col sm:flex-row items-center justify-between gap-4 pt-6 border-t border-[#DCE7F5]"
    >
      <div className="text-xs text-[#475467] font-medium order-2 sm:order-1">
        Page <span className="font-semibold text-[#101828]">{currentPage}</span> of{" "}
        <span className="font-semibold text-[#101828]">{totalPages}</span>
        {typeof totalItems === "number" && (
          <span className="ml-1 text-[#475467]">({totalItems} guides)</span>
        )}
      </div>

      <div className="flex items-center justify-center gap-1.5 order-1 sm:order-2 flex-wrap max-w-full">
        {/* Previous Control (visible label across mobile & desktop) */}
        {hasPrevious ? (
          <Link
            href={buildPageHref(currentPage - 1)}
            prefetch={false}
            aria-label="Go to previous page"
            className="inline-flex items-center gap-1 min-h-[38px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-white border border-[#DCE7F5] text-[#101828] hover:bg-[#EFF5FF] hover:border-[#155EEF]/40 transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
          >
            <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Previous</span>
          </Link>
        ) : (
          <span
            aria-disabled="true"
            aria-label="Previous page unavailable"
            className="inline-flex items-center gap-1 min-h-[38px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/70 border border-[#DCE7F5] text-slate-400 cursor-not-allowed"
          >
            <ChevronLeft className="w-3.5 h-3.5" aria-hidden="true" />
            <span>Previous</span>
          </span>
        )}

        {/* Numbered Page Links (tablet/desktop) */}
        <div className="hidden sm:flex items-center gap-1 mx-1">
          {pageNumbers.map((page, idx) => {
            if (typeof page === "string") {
              return (
                <span
                  key={`ellipsis-${idx}`}
                  className="px-2 py-1 text-xs text-slate-400 select-none"
                >
                  ...
                </span>
              );
            }

            const isCurrent = page === currentPage;
            return (
              <Link
                key={page}
                href={buildPageHref(page)}
                prefetch={false}
                aria-current={isCurrent ? "page" : undefined}
                aria-label={`Go to page ${page}`}
                className={`min-w-[38px] h-[38px] px-2.5 rounded-xl text-xs font-semibold transition-colors inline-flex items-center justify-center focus:outline-none focus:ring-2 focus:ring-[#155EEF] ${
                  isCurrent
                    ? "bg-[#155EEF] text-white shadow-2xs"
                    : "bg-white text-[#475467] hover:text-[#101828] hover:bg-[#EFF5FF] border border-[#DCE7F5]"
                }`}
              >
                {page}
              </Link>
            );
          })}
        </div>

        {/* Compact Mobile Page Number Pill */}
        <span className="sm:hidden px-2.5 py-1.5 text-xs font-semibold text-[#101828] bg-white border border-[#DCE7F5] rounded-xl">
          {currentPage} / {totalPages}
        </span>

        {/* Next Control (visible label across mobile & desktop) */}
        {hasNext ? (
          <Link
            href={buildPageHref(currentPage + 1)}
            prefetch={false}
            aria-label="Go to next page"
            className="inline-flex items-center gap-1 min-h-[38px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-white border border-[#DCE7F5] text-[#101828] hover:bg-[#EFF5FF] hover:border-[#155EEF]/40 transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
          >
            <span>Next</span>
            <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        ) : (
          <span
            aria-disabled="true"
            aria-label="Next page unavailable"
            className="inline-flex items-center gap-1 min-h-[38px] px-3 py-1.5 rounded-xl text-xs font-semibold bg-white/70 border border-[#DCE7F5] text-slate-400 cursor-not-allowed"
          >
            <span>Next</span>
            <ChevronRight className="w-3.5 h-3.5" aria-hidden="true" />
          </span>
        )}
      </div>
    </nav>
  );
}
