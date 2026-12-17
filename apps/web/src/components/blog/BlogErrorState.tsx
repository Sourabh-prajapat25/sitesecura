import React from "react";
import Link from "next/link";
import { AlertCircle, RefreshCw } from "lucide-react";

interface BlogErrorStateProps {
  message?: string;
  retryHref?: string;
}

export function BlogErrorState({
  message = "The security articles service is temporarily unavailable. Please try again in a moment.",
  retryHref = "/blog",
}: BlogErrorStateProps) {
  return (
    <div
      role="alert"
      className="py-14 text-center bg-white rounded-3xl border border-rose-200 p-6 sm:p-8 space-y-4 shadow-2xs max-w-lg mx-auto"
    >
      <div className="w-12 h-12 rounded-2xl bg-rose-50 border border-rose-200 flex items-center justify-center mx-auto text-rose-600">
        <AlertCircle className="w-6 h-6" aria-hidden="true" />
      </div>

      <div className="space-y-1.5">
        <h3 className="text-base font-bold text-[#101828]">Unable to load publications</h3>
        <p className="text-xs sm:text-sm text-[#475467] leading-relaxed">{message}</p>
      </div>

      <div className="pt-2">
        <Link
          href={retryHref}
          className="inline-flex items-center gap-1.5 min-h-[40px] px-4 py-2 bg-[#155EEF] hover:bg-[#1D4ED8] text-white text-xs font-semibold rounded-xl shadow-2xs transition-colors focus:outline-none focus:ring-2 focus:ring-[#155EEF] focus:ring-offset-2"
        >
          <RefreshCw className="w-3.5 h-3.5" aria-hidden="true" />
          <span>Try again</span>
        </Link>
      </div>
    </div>
  );
}
