"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Link2, Check, ArrowLeft, Share2 } from "lucide-react";

interface ArticleShareBarProps {
  title: string;
  slug: string;
  variant?: "footer" | "compact";
}

export function ArticleShareBar({
  title,
  slug,
  variant = "footer",
}: ArticleShareBarProps) {
  const [copied, setCopied] = useState(false);

  const getArticleUrl = () => {
    if (typeof window !== "undefined") {
      return `${window.location.origin}/blog/${slug}`;
    }
    return `https://sitesecura.com/blog/${slug}`;
  };

  const handleCopyLink = async () => {
    try {
      const url = getArticleUrl();
      if (typeof navigator !== "undefined" && navigator.clipboard) {
        await navigator.clipboard.writeText(url);
        setCopied(true);
        setTimeout(() => setCopied(false), 2000);
      }
    } catch {
      // Clipboard API unavailable
    }
  };

  const articleUrl = getArticleUrl();
  const encodedUrl = encodeURIComponent(articleUrl);
  const encodedTitle = encodeURIComponent(`${title} | SiteSecura Blog`);

  const twitterUrl = `https://twitter.com/intent/tweet?text=${encodedTitle}&url=${encodedUrl}`;
  const linkedInUrl = `https://www.linkedin.com/sharing/share-offsite/?url=${encodedUrl}`;

  if (variant === "compact") {
    return (
      <div className="flex items-center gap-1.5 flex-wrap text-xs">
        <span className="text-[#475467] font-medium inline-flex items-center gap-1 mr-0.5">
          <Share2 className="w-3.5 h-3.5 text-[#155EEF]" aria-hidden="true" />
          <span className="sr-only sm:not-sr-only">Share</span>
        </span>
        <button
          type="button"
          onClick={handleCopyLink}
          aria-label="Copy link to article"
          className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#F8FAFC] border border-[#DCE7F5] text-[#101828] hover:bg-[#EFF5FF] transition-colors font-medium focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
              <span className="text-[#16A34A] font-semibold">Copied</span>
            </>
          ) : (
            <>
              <Link2 className="w-3.5 h-3.5 text-[#475467]" aria-hidden="true" />
              <span>Copy link</span>
            </>
          )}
        </button>
        <a
          href={twitterUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Share article on X (Twitter)"
          className="px-2.5 py-1 rounded-lg bg-[#F8FAFC] border border-[#DCE7F5] text-[#475467] hover:text-[#101828] hover:bg-[#EFF5FF] transition-colors font-medium focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
        >
          X
        </a>
        <a
          href={linkedInUrl}
          target="_blank"
          rel="noopener noreferrer"
          aria-label="Share article on LinkedIn"
          className="px-2.5 py-1 rounded-lg bg-[#F8FAFC] border border-[#DCE7F5] text-[#475467] hover:text-[#101828] hover:bg-[#EFF5FF] transition-colors font-medium focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
        >
          LinkedIn
        </a>
      </div>
    );
  }

  return (
    <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 py-4 px-5 bg-[#F8FAFC] border border-[#DCE7F5] rounded-2xl">
      <Link
        href="/blog"
        className="inline-flex items-center gap-1.5 text-xs sm:text-sm font-semibold text-[#155EEF] hover:text-[#1D4ED8] transition-colors"
      >
        <ArrowLeft className="w-4 h-4" aria-hidden="true" />
        <span>Back to all guides</span>
      </Link>

      <div className="flex items-center gap-2 text-xs flex-wrap">
        <span className="text-[#475467] font-medium flex items-center gap-1">
          <Share2 className="w-3.5 h-3.5 text-[#155EEF]" aria-hidden="true" />
          Share:
        </span>

        <button
          type="button"
          onClick={handleCopyLink}
          aria-label="Copy link to article"
          className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-white border border-[#DCE7F5] text-[#101828] hover:bg-[#EFF5FF] transition-colors font-medium shadow-2xs focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
              <span className="text-[#16A34A] font-semibold">Copied!</span>
            </>
          ) : (
            <>
              <Link2 className="w-3.5 h-3.5 text-[#475467]" aria-hidden="true" />
              <span>Copy Link</span>
            </>
          )}
        </button>

        <a
          href={twitterUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="px-3 py-1.5 rounded-lg bg-white border border-[#DCE7F5] text-[#101828] hover:bg-[#EFF5FF] transition-colors font-medium shadow-2xs focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
        >
          X (Twitter)
        </a>

        <a
          href={linkedInUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="px-3 py-1.5 rounded-lg bg-white border border-[#DCE7F5] text-[#101828] hover:bg-[#EFF5FF] transition-colors font-medium shadow-2xs focus:outline-none focus:ring-2 focus:ring-[#155EEF]"
        >
          LinkedIn
        </a>
      </div>
    </div>
  );
}
