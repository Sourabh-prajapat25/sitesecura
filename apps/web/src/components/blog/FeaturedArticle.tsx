import React from "react";
import Link from "next/link";
import Image from "next/image";
import { Star, Clock, ArrowRight, Calendar } from "lucide-react";
import { BlogPost, BlogPostSummary } from "@/types";
import {
  resolveBlogHeroImageUrl,
  isUnconfiguredExternalImage,
} from "@/lib/utils";
import { getPostReadingTime, formatDate } from "./blogUtils";
import { CategoryFallbackIllustration } from "./CategoryFallbackIllustration";

interface FeaturedArticleProps {
  post: BlogPost | BlogPostSummary;
}

export function FeaturedArticle({ post }: FeaturedArticleProps) {
  const featuredImageUrl = resolveBlogHeroImageUrl(post);
  const featuredImageAlt = post.featured_media?.alt_text || post.title;
  const readingTime = getPostReadingTime(post);
  const formattedDate = formatDate(post.published_at);

  return (
    <article className="group bg-white rounded-3xl border border-[#DCE7F5] shadow-[0_10px_30px_-16px_rgba(16,24,40,0.12)] hover:border-[#155EEF]/50 transition-colors overflow-hidden">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-0 items-stretch">
        {/* Left Column: Hero Image or Category Vector Illustration */}
        <Link
          href={`/blog/${post.slug}`}
          prefetch={false}
          aria-label={`Read featured article: ${post.title}`}
          className="lg:col-span-7 relative aspect-[16/9] bg-[#F8FAFC] overflow-hidden block border-b lg:border-b-0 lg:border-r border-[#DCE7F5]"
        >
          {featuredImageUrl ? (
            <Image
              src={featuredImageUrl}
              alt={featuredImageAlt}
              fill
              sizes="(max-width: 1024px) 100vw, 58vw"
              priority
              unoptimized={isUnconfiguredExternalImage(featuredImageUrl)}
              className="object-cover group-hover:scale-[1.02] transition-transform duration-300 ease-out"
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
        </Link>

        {/* Right Column: Editorial Summary */}
        <div className="lg:col-span-5 p-6 sm:p-8 lg:p-9 flex flex-col justify-between space-y-6">
          <div className="space-y-4">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold uppercase tracking-wider bg-amber-50 text-amber-800 border border-amber-200">
                <Star className="w-3 h-3 fill-amber-500 text-amber-500" aria-hidden="true" />
                Featured Guide
              </span>
              {post.category && (
                <Link
                  href={`/blog?category=${post.category.slug}`}
                  prefetch={false}
                  className="px-2.5 py-1 rounded-full text-[11px] font-semibold text-[#155EEF] bg-[#EFF5FF] hover:bg-blue-100/70 border border-[#DCE7F5] transition-colors"
                >
                  {post.category.name}
                </Link>
              )}
            </div>

            <h2 className="text-xl sm:text-2xl lg:text-[26px] font-bold text-[#101828] tracking-tight leading-snug group-hover:text-[#155EEF] transition-colors">
              <Link href={`/blog/${post.slug}`} prefetch={false}>
                {post.title}
              </Link>
            </h2>

            {post.excerpt && (
              <p className="text-[#475467] text-sm sm:text-base leading-relaxed line-clamp-3">
                {post.excerpt}
              </p>
            )}
          </div>

          <div className="pt-4 border-t border-[#DCE7F5] flex items-center justify-between gap-4 flex-wrap">
            <div className="flex items-center gap-3 text-xs text-[#475467]">
              {formattedDate && (
                <span className="inline-flex items-center gap-1">
                  <Calendar className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
                  <span>{formattedDate}</span>
                </span>
              )}
              <span className="inline-flex items-center gap-1">
                <Clock className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
                <span>{readingTime} min read</span>
              </span>
            </div>

            <Link
              href={`/blog/${post.slug}`}
              prefetch={false}
              className="inline-flex items-center gap-2 min-h-[40px] px-4 py-2 bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-xs font-semibold rounded-xl shadow-2xs transition-colors group/btn focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
            >
              <span>Read Guide</span>
              <ArrowRight
                className="w-3.5 h-3.5 group-hover/btn:translate-x-0.5 transition-transform"
                aria-hidden="true"
              />
            </Link>
          </div>
        </div>
      </div>
    </article>
  );
}
