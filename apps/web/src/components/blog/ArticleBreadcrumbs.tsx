import React from "react";
import Link from "next/link";
import { ChevronRight, Home } from "lucide-react";
import { BlogCategory } from "@/types";

interface ArticleBreadcrumbsProps {
  category?: BlogCategory | null;
  title: string;
}

export function ArticleBreadcrumbs({ category, title }: ArticleBreadcrumbsProps) {
  return (
    <nav
      aria-label="Breadcrumb"
      className="flex items-center gap-1.5 text-xs text-[#475467] overflow-hidden py-1"
    >
      <Link
        href="/"
        className="inline-flex items-center gap-1 hover:text-[#101828] transition-colors shrink-0 font-medium"
      >
        <Home className="w-3.5 h-3.5" aria-hidden="true" />
        <span className="sr-only sm:not-sr-only">Home</span>
      </Link>

      <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />

      <Link
        href="/blog"
        className="hover:text-[#101828] transition-colors shrink-0 font-medium"
      >
        Blog
      </Link>

      {category && (
        <>
          <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />
          <Link
            href={`/blog?category=${category.slug}`}
            className="hover:text-[#101828] transition-colors shrink-0 font-medium max-w-[140px] sm:max-w-[200px] truncate"
          >
            {category.name}
          </Link>
        </>
      )}

      <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" aria-hidden="true" />

      <span
        aria-current="page"
        className="text-[#101828] font-semibold truncate max-w-[180px] sm:max-w-[360px]"
        title={title}
      >
        {title}
      </span>
    </nav>
  );
}
