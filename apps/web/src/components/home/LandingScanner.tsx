"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader2, AlertCircle, CheckCircle2, X } from "lucide-react";
import { api } from "@/lib/api";
import { trackContentEvent } from "@/lib/analytics";
import { normalizeScannerDomain } from "@/lib/domainFavicon";
import { WebsiteFavicon } from "@/components/scan/WebsiteFavicon";

interface LandingScannerProps {
  buttonLabel?: string;
  placeholder?: string;
  helperText?: boolean;
  variant?: "hero" | "compact" | "cta";
}

export function LandingScanner({
  buttonLabel = "Scan Free",
  placeholder = "https://yourwebsite.com",
  helperText = false,
  variant = "hero",
}: LandingScannerProps) {
  const router = useRouter();
  const [domain, setDomain] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSubmitting) return;

    const trimmed = domain.trim();
    if (!trimmed) {
      setErrorMessage("Please enter a domain name or URL (e.g. yourcompany.com).");
      return;
    }

    // Clean protocol, credentials, path, query, and port cleanly for domain submission
    const cleanDomain = normalizeScannerDomain(trimmed);

    if (
      !cleanDomain ||
      !cleanDomain.includes(".") ||
      cleanDomain.startsWith(".") ||
      cleanDomain.endsWith(".") ||
      cleanDomain.includes("..") ||
      /\s/.test(cleanDomain)
    ) {
      setErrorMessage("Please enter a valid domain name with an extension (e.g. example.com).");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const scan = await api.startScan(cleanDomain);
      if (scan && scan.id) {
        trackContentEvent({
          event_name: "start_free_scan",
          content_type: "tool",
          content_id: "home-security-scanner",
          source: variant === "cta" ? "home_cta" : "home_hero",
        });
        router.push(`/scan/${scan.id}`);
      } else {
        throw new Error("Unable to create scan job. Please try again.");
      }
    } catch (err: any) {
      setErrorMessage(
        err.message || "Failed to initiate scan. Please verify the domain and try again."
      );
      setIsSubmitting(false);
    }
  };

  const isHero = variant === "hero";
  const inputId = `landing-scanner-domain-${variant}`;

  return (
    <div className={`w-full ${isHero ? "max-w-xl mx-auto lg:mx-0" : "max-w-2xl mx-auto"}`}>
      <form onSubmit={handleSubmit} className="space-y-3" noValidate>
        <div
          className={`flex flex-col sm:flex-row items-stretch gap-2.5 sm:gap-2 p-2.5 sm:p-2 bg-white rounded-2xl border transition-all duration-200 ${
            errorMessage
              ? "border-red-300 ring-4 ring-red-50 shadow-sm"
              : "border-[#CBDDF4] hover:border-[#7CB0F8] focus-within:border-[#0866E9] focus-within:ring-4 focus-within:ring-[#0866E9]/15 shadow-[0_12px_32px_-14px_rgba(11,23,51,0.14)]"
          }`}
        >
          <div className="relative flex-1 flex items-center min-w-0 bg-[#F8FBFF] sm:bg-transparent rounded-xl sm:rounded-none border border-[#DCE7F5]/80 sm:border-0 px-1 sm:px-0 min-h-[48px] sm:min-h-0">
            <label htmlFor={inputId} className="sr-only">
              Website domain to scan
            </label>
            <WebsiteFavicon
              domainInput={domain}
              debounceMs={420}
              size="sm"
              fallbackIcon="globe"
              className="ml-2.5 sm:ml-3 mr-2.5"
            />
            <input
              id={inputId}
              type="text"
              aria-invalid={errorMessage ? true : undefined}
              aria-describedby={errorMessage ? `${inputId}-error` : undefined}
              required
              disabled={isSubmitting}
              value={domain}
              onChange={(e) => {
                setDomain(e.target.value);
                if (errorMessage) setErrorMessage(null);
              }}
              placeholder={placeholder}
              autoCapitalize="none"
              autoCorrect="off"
              spellCheck="false"
              className={`w-full min-w-0 py-3 ${
                domain && !isSubmitting ? "pr-9" : "pr-3"
              } text-sm sm:text-base text-[#0B1733] placeholder:text-slate-500 bg-transparent focus:outline-none disabled:opacity-50`}
            />
            {domain && !isSubmitting && (
              <button
                type="button"
                onClick={() => {
                  document.getElementById(inputId)?.focus();
                  setDomain("");
                  setErrorMessage(null);
                }}
                aria-label="Clear website URL"
                className="absolute right-1.5 min-h-[36px] min-w-[36px] inline-flex items-center justify-center rounded-lg text-slate-500 hover:text-[#0B1733] hover:bg-slate-100 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            aria-busy={isSubmitting}
            className="w-full sm:w-auto min-h-[48px] sm:min-h-[46px] inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl font-bold text-sm sm:text-base text-white bg-[#0866E9] hover:bg-[#0652BD] active:bg-[#0544A1] shadow-[0_10px_22px_-10px_rgba(8,102,233,0.6)] hover:shadow-[0_14px_26px_-10px_rgba(8,102,233,0.65)] hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed disabled:transform-none transition-all duration-200 whitespace-nowrap cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" aria-hidden="true" />
                <span>Running Scan...</span>
              </>
            ) : (
              <>
                <span>{buttonLabel}</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </>
            )}
          </button>
        </div>

        <span role="status" className="sr-only">
          {isSubmitting ? "Running Scan..." : ""}
        </span>

        {errorMessage && (
          <div
            id={`${inputId}-error`}
            className="flex items-start gap-2 p-3 text-xs sm:text-sm text-red-700 bg-red-50 rounded-xl border border-red-200 animate-in fade-in duration-150"
            role="alert"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-red-600" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {helperText && !errorMessage && (
          <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1.5 text-xs text-slate-600 pt-1">
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A] shrink-0" aria-hidden="true" />
              <span>Free initial website security scan.</span>
            </span>
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A] shrink-0" aria-hidden="true" />
              <span>No credit card required.</span>
            </span>
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-[#16A34A] shrink-0" aria-hidden="true" />
              <span>Passive, non-intrusive assessment.</span>
            </span>
          </div>
        )}
      </form>
    </div>
  );
}
