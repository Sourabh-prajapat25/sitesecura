"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader2, Shield, AlertCircle, CheckCircle2, X } from "lucide-react";
import { api } from "@/lib/api";
import { trackContentEvent } from "@/lib/analytics";

interface ToolScannerLauncherProps {
  toolName: string;
  toolSlug?: string;
  buttonLabel?: string;
  placeholder?: string;
  helperText?: string;
  autoFocus?: boolean;
  quickExamples?: string[];
}

export function ToolScannerLauncher({
  toolName,
  toolSlug = "website-security-checker",
  buttonLabel = "Run Free Security Scan",
  placeholder = "example.com",
  helperText = "Instant, non-intrusive assessment. No software installation required.",
  autoFocus = false,
  quickExamples,
}: ToolScannerLauncherProps) {
  const router = useRouter();
  const [domain, setDomain] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const paramDomain = new URLSearchParams(window.location.search).get("domain");
    if (paramDomain && paramDomain.trim()) {
      setDomain((prev) => (prev ? prev : paramDomain.trim()));
    }
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = domain.trim();
    if (!trimmed) {
      setErrorMessage("Please enter a domain name (e.g. example.com).");
      return;
    }

    // Clean leading protocol or trailing slashes for cleaner submission
    const cleanDomain = trimmed
      .replace(/^https?:\/\//i, "")
      .replace(/\/.*$/, "")
      .trim();

    if (!cleanDomain || !cleanDomain.includes(".")) {
      setErrorMessage("Please enter a valid domain name with a domain extension (e.g. example.com).");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);

    try {
      const scan = await api.startScan(cleanDomain);
      trackContentEvent({
        event_name: "start_free_scan",
        content_type: "tool",
        content_id: toolSlug,
        source: "tool_page",
      });
      router.push(`/scan/${scan.id}`);
    } catch (err: any) {
      setErrorMessage(
        err.message || "Failed to initiate scan. Please verify the domain and try again."
      );
      setIsSubmitting(false);
    }
  };

  return (
    <div className="w-full max-w-2xl mx-auto">
      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="flex flex-col sm:flex-row items-stretch gap-2.5 p-2 bg-white rounded-2xl border-2 border-slate-200/90 shadow-lg shadow-slate-200/50 hover:border-sky-400/80 transition-all focus-within:border-sky-500 focus-within:ring-4 focus-within:ring-sky-100">
          <div className="relative flex-1 flex items-center">
            <label htmlFor="tool-target-domain" className="sr-only">
              Target domain name for {toolName}
            </label>
            <Shield className="w-5 h-5 text-slate-400 ml-3.5 mr-2 shrink-0 pointer-events-none" />
            <input
              id="tool-target-domain"
              type="text"
              required
              autoFocus={autoFocus}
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
              className="w-full py-2.5 pr-9 text-base text-slate-900 placeholder:text-slate-400 bg-transparent focus:outline-none disabled:opacity-50"
            />
            {domain && !isSubmitting && (
              <button
                type="button"
                onClick={() => {
                  setDomain("");
                  setErrorMessage(null);
                }}
                aria-label="Clear domain input"
                className="absolute right-2 p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-slate-100 transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 active:bg-sky-700 shadow-md shadow-sky-600/20 disabled:opacity-60 disabled:cursor-not-allowed transition-all whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Initiating scan...</span>
              </>
            ) : (
              <>
                <span>{buttonLabel}</span>
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        </div>

        {isSubmitting && (
          <div
            role="status"
            aria-live="polite"
            className="flex items-center justify-center gap-2 p-3 rounded-xl bg-sky-50 border border-sky-200 text-sky-800 text-xs sm:text-sm"
          >
            <Loader2 className="w-4 h-4 animate-spin text-sky-600 shrink-0" />
            <span>Validating domain and queuing your passive security check. You will be redirected to the live report...</span>
          </div>
        )}

        {errorMessage ? (
          <div
            role="alert"
            className="flex items-start gap-2 p-3 rounded-xl bg-red-50 border border-red-200 text-red-800 text-xs sm:text-sm text-left animate-in fade-in"
          >
            <AlertCircle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" />
            <div className="flex-1">
              <span className="font-semibold">Unable to launch scan: </span>
              <span>{errorMessage}</span>
            </div>
          </div>
        ) : (
          <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between text-xs text-slate-500 gap-1 px-1">
            <span className="flex items-center gap-1.5 text-slate-500">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" />
              <span>{helperText}</span>
            </span>
            <span className="text-slate-500">
              Free anonymous limit: up to 3 scans / 24h
            </span>
          </div>
        )}

        {quickExamples && quickExamples.length > 0 && (
          <div className="flex items-center justify-center flex-wrap gap-1.5 text-xs text-slate-500 pt-1">
            <span className="font-semibold text-slate-600">Try an example:</span>
            {quickExamples.map((ex) => (
              <button
                key={ex}
                type="button"
                disabled={isSubmitting}
                onClick={() => {
                  setDomain(ex);
                  setErrorMessage(null);
                }}
                className="px-2.5 py-1 bg-slate-100 hover:bg-slate-200/80 rounded-lg text-slate-700 font-mono text-[11px] transition-colors disabled:opacity-50"
              >
                {ex}
              </button>
            ))}
          </div>
        )}
      </form>
    </div>
  );
}
