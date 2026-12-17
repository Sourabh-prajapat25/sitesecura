"use client";

import React, { useEffect, useState } from "react";
import { Globe, Shield } from "lucide-react";
import {
  extractPublicHostname,
  getCachedFavicon,
  resolveWebsiteFavicon,
  FaviconStatus,
} from "@/lib/domainFavicon";

interface WebsiteFaviconProps {
  /** Raw URL or normalized domain string */
  domainInput?: string | null;
  /** Optional verified explicit icon URL if known */
  explicitIconUrl?: string | null;
  /** Debounce duration (ms) when typing in interactive inputs */
  debounceMs?: number;
  /** Visual size preset (always fixed square frame to avoid layout shifts) */
  size?: "xs" | "sm" | "md";
  /** Fallback icon style when idle or unavailable */
  fallbackIcon?: "globe" | "shield";
  /** Additional styling for the outer container */
  className?: string;
}

const SIZE_CLASSES = {
  xs: { box: "w-5 h-5 rounded-md", img: "w-3.5 h-3.5", icon: "w-3.5 h-3.5" },
  sm: { box: "w-6 h-6 rounded-lg", img: "w-4 h-4", icon: "w-4 h-4" },
  md: { box: "w-9 h-9 rounded-xl", img: "w-5 h-5", icon: "w-5 h-5" },
};

export function WebsiteFavicon({
  domainInput,
  explicitIconUrl,
  debounceMs = 450,
  size = "sm",
  fallbackIcon = "globe",
  className = "",
}: WebsiteFaviconProps) {
  const hostname = extractPublicHostname(domainInput);

  const [state, setState] = useState<{
    status: FaviconStatus;
    hostname: string | null;
    iconUrl: string | null;
  }>({
    status: "idle",
    hostname: null,
    iconUrl: null,
  });

  useEffect(() => {
    // URL cleared or currently invalid/incomplete -> reset immediately without flashing stale icon
    if (!hostname) {
      setState({ status: "idle", hostname: null, iconUrl: null });
      return;
    }

    // Immediate cache hit without network delay or debounce flicker
    const cached = getCachedFavicon(hostname, explicitIconUrl);
    if (cached) {
      setState({
        status: cached.status,
        hostname,
        iconUrl: cached.iconUrl,
      });
      return;
    }

    let cancelled = false;
    setState({ status: "loading", hostname, iconUrl: null });

    const runLookup = async () => {
      const result = await resolveWebsiteFavicon(hostname, explicitIconUrl);
      if (cancelled) return;
      setState({
        status: result.status,
        hostname,
        iconUrl: result.iconUrl,
      });
    };

    if (debounceMs <= 0) {
      void runLookup();
      return () => {
        cancelled = true;
      };
    }

    const timer = setTimeout(() => {
      void runLookup();
    }, debounceMs);

    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [hostname, explicitIconUrl, debounceMs]);

  const metrics = SIZE_CLASSES[size];
  const FallbackIcon = fallbackIcon === "shield" ? Shield : Globe;

  const isCurrentHost = hostname !== null && state.hostname === hostname;
  const showLoadedImage =
    isCurrentHost && state.status === "loaded" && Boolean(state.iconUrl);
  const showLoadingSkeleton = isCurrentHost && state.status === "loading";

  return (
    <span
      aria-hidden="true"
      data-favicon-status={isCurrentHost ? state.status : "idle"}
      data-favicon-host={hostname || ""}
      className={`inline-flex items-center justify-center shrink-0 overflow-hidden bg-slate-100 border border-slate-200/80 select-none ${metrics.box} ${className}`}
    >
      {showLoadedImage && state.iconUrl ? (
        <img
          src={state.iconUrl}
          alt=""
          referrerPolicy="no-referrer"
          decoding="async"
          className={`${metrics.img} object-contain block`}
          onError={() => {
            setState((prev) =>
              prev.hostname === hostname
                ? { status: "unavailable", hostname, iconUrl: null }
                : prev
            );
          }}
        />
      ) : showLoadingSkeleton ? (
        <span className="w-full h-full bg-slate-200/80 motion-safe:animate-pulse block" />
      ) : (
        <FallbackIcon
          className={`${metrics.icon} ${
            hostname ? "text-[#0B5ED7]" : "text-slate-500"
          }`}
        />
      )}
    </span>
  );
}
