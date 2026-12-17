import React from "react";
import Link from "next/link";
import Image from "next/image";
import { Clock, ArrowRight } from "lucide-react";
import { BlogPost, BlogPostSummary } from "@/types";
import {
  resolveBlogCardImageUrl,
  isUnconfiguredExternalImage,
} from "@/lib/utils";
import { getPostReadingTime, formatDate } from "./blogUtils";
import { CategoryFallbackIllustration } from "./CategoryFallbackIllustration";

interface BlogArticleCardProps {
  post: BlogPost | BlogPostSummary;
}

export function BlogArticleCard({ post }: BlogArticleCardProps) {
  const featuredImageUrl = resolveBlogCardImageUrl(post);
  const featuredImageAlt = post.featured_media?.alt_text || post.title;
  const readingTime = getPostReadingTime(post);
  const formattedDate = formatDate(post.published_at);

  return (
    <article className="group h-full bg-white rounded-2xl border border-[#DCE7F5] shadow-[0_6px_20px_-14px_rgba(16,24,40,0.1)] hover:shadow-[0_12px_28px_-14px_rgba(21,94,239,0.18)] hover:border-[#155EEF]/50 transition-all duration-200 flex flex-col overflow-hidden">
      {/* Consistent 16:9 Media or Category Illustration */}
      <Link
        href={`/blog/${post.slug}`}
        prefetch={false}
        aria-label={`Read article: ${post.title}`}
        className="block aspect-[16/9] w-full overflow-hidden bg-[#F8FAFC] border-b border-[#DCE7F5] relative focus:outline-none focus:ring-2 focus:ring-inset focus:ring-[#155EEF]"
      >
        {featuredImageUrl ? (
          <Image
            src={featuredImageUrl}
            alt={featuredImageAlt}
            fill
            sizes="(max-width: 768px) 100vw, (max-width: 1200px) 50vw, 400px"
            loading="lazy"
            unoptimized={isUnconfiguredExternalImage(featuredImageUrl)}
            className="object-cover group-hover:scale-[1.03] transition-transform duration-300 ease-out"
          />
        ) : (
          <CategoryFallbackIllustration
            categorySlug={post.category?.slug}
            categoryName={post.category?.name}
            slug={post.slug}
            title={post.title}
            variant="card"
          />
        )}
      </Link>

      {/* Editorial Body */}
      <div className="p-5 sm:p-6 flex-1 flex flex-col space-y-3">
        {/* Category Label & Reading Time */}
        <div className="flex items-center justify-between gap-2 text-xs">
          {post.category ? (
            <Link
              href={`/blog?category=${post.category.slug}`}
              prefetch={false}
              className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold text-[#155EEF] bg-[#EFF5FF] hover:bg-blue-100/70 border border-[#DCE7F5] transition-colors truncate max-w-[65%] focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
            >
              {post.category.name}
            </Link>
          ) : (
            <span className="px-2.5 py-0.5 rounded-full text-[11px] font-semibold text-[#475467] bg-[#F8FAFC] border border-[#DCE7F5]">
              Security Guide
            </span>
          )}

          <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#475467] shrink-0">
            <Clock className="w-3 h-3 text-slate-400" aria-hidden="true" />
            <span>{readingTime} min read</span>
          </span>
        </div>

        {/* Title */}
        <h3 className="text-lg font-bold text-[#101828] group-hover:text-[#155EEF] transition-colors line-clamp-2 leading-snug">
          <Link
            href={`/blog/${post.slug}`}
            prefetch={false}
            className="focus:outline-none focus:underline"
          >
            {post.title}
          </Link>
        </h3>

        {/* Excerpt */}
        {post.excerpt && (
          <p className="text-sm text-[#475467] line-clamp-3 leading-relaxed">
            {post.excerpt}
          </p>
        )}

        {/* Clean Footer: Publication Date + Read Guide Link */}
        <div className="pt-3 mt-auto border-t border-[#DCE7F5]/70 flex items-center justify-between gap-2 text-xs">
          <span className="text-[#475467]">
            {formattedDate || "Security Guide"}
          </span>

          <Link
            href={`/blog/${post.slug}`}
            prefetch={false}
            className="inline-flex items-center gap-1.5 font-semibold text-[#155EEF] hover:text-[#1D4ED8] group/link focus:outline-none focus:ring-2 focus:ring-[#155EEF] rounded-md px-1 py-0.5"
          >
            <span>Read Guide</span>
            <ArrowRight
              className="w-3.5 h-3.5 group-hover/link:translate-x-0.5 transition-transform"
              aria-hidden="true"
            />
          </Link>
        </div>
      </div>
    </article>
  );
}
