"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Shield, ArrowRight, Loader2, AlertCircle, Sparkles, CheckCircle2 } from "lucide-react";
import { api } from "@/lib/api";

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
    const trimmed = domain.trim();
    if (!trimmed) {
      setErrorMessage("Please enter a domain name or URL (e.g. yourcompany.com).");
      return;
    }

    // Clean protocol, path, and port for clean domain normalization
    const cleanDomain = trimmed
      .replace(/^https?:\/\//i, "")
      .replace(/\/.*$/, "")
      .replace(/:[0-9]+$/, "")
      .trim();

    if (!cleanDomain || !cleanDomain.includes(".") || cleanDomain.startsWith(".") || cleanDomain.endsWith(".")) {
      setErrorMessage("Please enter a valid domain name with an extension (e.g. example.com).");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const scan = await api.startScan(cleanDomain);
      if (scan && scan.id) {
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
    <div className="w-full max-w-2xl mx-auto">
      <form onSubmit={handleSubmit} className="space-y-3">
        <div
          className={`flex flex-col sm:flex-row items-stretch gap-2 p-1.5 sm:p-2 bg-white rounded-2xl border transition-all ${
            errorMessage
              ? "border-red-300 ring-4 ring-red-50 shadow-sm"
              : variant === "cta"
              ? "border-slate-300 shadow-md shadow-slate-950/20 hover:border-blue-400 focus-within:border-[#1677FF] focus-within:ring-2 focus-within:ring-blue-500/30"
              : "border-slate-200/90 hover:border-blue-400 focus-within:border-[#1677FF] focus-within:ring-4 focus-within:ring-blue-100/80 shadow-md shadow-slate-200/40"
          }`}
        >
          <div className="relative flex-1 flex items-center min-w-0">
            <label htmlFor={inputId} className="sr-only">
              Website domain to scan
            </label>
            <Shield className="w-5 h-5 text-[#1677FF] ml-3.5 mr-2.5 shrink-0 pointer-events-none" />
            <input
              id={inputId}
              type="text"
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
              className="w-full py-3 pr-3 text-base text-slate-900 placeholder:text-slate-400 bg-transparent focus:outline-none disabled:opacity-50"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm sm:text-base text-white bg-[#1677FF] hover:bg-blue-600 active:bg-blue-700 shadow-md shadow-blue-500/20 hover:-translate-y-0.5 active:translate-y-0 disabled:opacity-60 disabled:cursor-not-allowed disabled:transform-none transition-all whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                <span>Running Scan...</span>
              </>
            ) : (
              <>
                <span>{buttonLabel}</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </div>

        {errorMessage && (
          <div
            className="flex items-start gap-2 p-3 text-xs sm:text-sm text-red-700 bg-red-50 rounded-xl border border-red-200 animate-in fade-in duration-150"
            role="alert"
          >
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-red-600" />
            <span>{errorMessage}</span>
          </div>
        )}

        {helperText && !errorMessage && (
          <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-1.5 text-xs text-slate-500 pt-1">
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              <span>Free initial website security scan.</span>
            </span>
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              <span>No credit card required.</span>
            </span>
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
              <span>Passive, non-intrusive assessment.</span>
            </span>
          </div>
        )}
      </form>
    </div>
  );
}
