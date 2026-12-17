import React from "react";
import Link from "next/link";
import Image from "next/image";
import { Clock, Calendar, RefreshCw } from "lucide-react";
import { BlogPost } from "@/types";
import {
  resolveBlogAvatarUrl,
  isUnconfiguredExternalImage,
} from "@/lib/utils";
import { getPostReadingTime, formatDate } from "./blogUtils";
import { ArticleShareBar } from "./ArticleShareBar";

interface ArticleHeaderProps {
  post: BlogPost;
}

export function ArticleHeader({ post }: ArticleHeaderProps) {
  const readingTime = getPostReadingTime(post);
  const formattedPublishedDate = formatDate(post.published_at);
  const formattedUpdatedDate = formatDate(post.updated_at);
  const showUpdatedDate =
    Boolean(formattedUpdatedDate) &&
    formattedUpdatedDate !== formattedPublishedDate;

  const authorName = post.author?.name || "SiteSecura Security Engineering";
  const authorBio =
    post.author?.bio || "Website Security Research & Defensive Engineering";
  const authorAvatarUrl = post.author?.avatar_url
    ? resolveBlogAvatarUrl(post.author.avatar_url) || null
    : null;

  return (
    <header className="space-y-5 pb-6 border-b border-[#DCE7F5]">
      {/* Category Pill */}
      {post.category && (
        <div>
          <Link
            href={`/blog?category=${post.category.slug}`}
            className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold text-[#155EEF] bg-[#EFF5FF] hover:bg-blue-100/70 border border-[#DCE7F5] transition-colors"
          >
            {post.category.name}
          </Link>
        </div>
      )}

      {/* Main Article H1 (Balanced size so body begins above fold) */}
      <h1 className="text-2xl sm:text-3xl lg:text-[38px] font-extrabold text-[#101828] tracking-tight leading-[1.18]">
        {post.title}
      </h1>

      {/* Excerpt Lead */}
      {post.excerpt && (
        <p className="text-base sm:text-lg text-[#475467] leading-relaxed">
          {post.excerpt}
        </p>
      )}

      {/* Author, Dates, Reading Time & Compact Share */}
      <div className="pt-3 flex flex-col gap-3 py-3.5 border-y border-[#DCE7F5]/80">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          {/* Author */}
          <div className="flex items-center gap-3 min-w-0">
            {authorAvatarUrl ? (
              <Image
                src={authorAvatarUrl}
                alt={authorName}
                width={40}
                height={40}
                unoptimized={isUnconfiguredExternalImage(authorAvatarUrl)}
                className="w-10 h-10 rounded-full object-cover border border-[#DCE7F5] shrink-0"
              />
            ) : (
              <div
                aria-hidden="true"
                className="w-10 h-10 rounded-full bg-[#EFF5FF] border border-[#DCE7F5] text-[#155EEF] flex items-center justify-center font-bold text-sm shrink-0"
              >
                {authorName.charAt(0).toUpperCase()}
              </div>
            )}
            <div className="flex flex-col min-w-0">
              <span className="text-sm font-bold text-[#101828] truncate">
                {authorName}
              </span>
              <span className="text-xs text-[#475467] truncate">
                {authorBio}
              </span>
            </div>
          </div>

          {/* Share */}
          <ArticleShareBar title={post.title} slug={post.slug} variant="compact" />
        </div>

        {/* Dates & Reading Time */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-[#475467]">
          {formattedPublishedDate && (
            <div className="inline-flex items-center gap-1.5">
              <Calendar className="w-3.5 h-3.5 text-[#155EEF]" aria-hidden="true" />
              <span>Published {formattedPublishedDate}</span>
            </div>
          )}
          {showUpdatedDate && (
            <div className="inline-flex items-center gap-1.5">
              <RefreshCw className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
              <span>Updated {formattedUpdatedDate}</span>
            </div>
          )}
          <div className="inline-flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-slate-400" aria-hidden="true" />
            <span>{readingTime} min read</span>
          </div>
        </div>
      </div>
    </header>
  );
}
