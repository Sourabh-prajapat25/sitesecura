import React from "react";
import Link from "next/link";
import { BlogPostSummary } from "@/types";
import { BlogArticleCard } from "./BlogArticleCard";
import { BookOpen, ArrowRight } from "lucide-react";

interface RelatedArticlesProps {
  posts?: BlogPostSummary[] | null;
}

export function RelatedArticles({ posts }: RelatedArticlesProps) {
  const hasPosts = Boolean(posts && posts.length > 0);

  return (
    <section
      aria-label="Related articles"
      className="space-y-6"
    >
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BookOpen className="w-5 h-5 text-[#155EEF]" aria-hidden="true" />
          <h2 className="text-xl sm:text-2xl font-bold text-[#101828] tracking-tight">
            Related Security Guides
          </h2>
        </div>

        <Link
          href="/blog"
          className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-[#155EEF] hover:text-[#1D4ED8] transition-colors"
        >
          <span>All security guides</span>
          <ArrowRight className="w-4 h-4" aria-hidden="true" />
        </Link>
      </div>

      {hasPosts ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {posts!.map((relPost) => (
            <BlogArticleCard key={relPost.id} post={relPost} />
          ))}
        </div>
      ) : (
        <div className="rounded-2xl bg-white border border-[#DCE7F5] p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="space-y-1">
            <p className="text-sm font-semibold text-[#101828]">
              Continue exploring website security topics
            </p>
            <p className="text-xs sm:text-sm text-[#475467]">
              Browse our full catalog of SSL/TLS, security header, DNS and email authentication tutorials.
            </p>
          </div>
          <Link
            href="/blog"
            className="inline-flex items-center justify-center gap-1.5 min-h-[40px] px-4 py-2 rounded-xl bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-xs font-semibold transition-colors shrink-0"
          >
            <span>Browse All Articles</span>
            <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
          </Link>
        </div>
      )}
    </section>
  );
}
