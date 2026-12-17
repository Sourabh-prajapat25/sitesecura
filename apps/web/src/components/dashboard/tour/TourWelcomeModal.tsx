"use client";

import React, { useEffect, useRef } from "react";
import { ArrowRight, Compass, ShieldCheck, Sparkles, X } from "lucide-react";

export interface TourWelcomeModalProps {
  open: boolean;
  onTakeTour: () => void;
  onSkip: () => void;
}

export function TourWelcomeModal({ open, onTakeTour, onSkip }: TourWelcomeModalProps) {
  const takeTourButtonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;

    const rafId = requestAnimationFrame(() => {
      takeTourButtonRef.current?.focus();
    });

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onSkip();
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [open, onSkip]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-[75] flex items-center justify-center p-4 bg-[var(--dashboard-overlay)] backdrop-blur-[3px] animate-in fade-in zoom-in-95 duration-150 motion-reduce:animate-none"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          onSkip();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="welcome-tour-title"
        aria-describedby="welcome-tour-description"
        className="relative w-full max-w-[500px] rounded-2xl border border-[var(--dashboard-border-strong)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)] overflow-hidden"
      >
        {/* Subtle top brand gradient bar */}
        <div
          aria-hidden="true"
          className="h-1.5 w-full bg-gradient-to-r from-[#0969F5] via-[#19B9E8] to-[#0969F5]"
        />

        <div className="p-6 sm:p-8 space-y-6">
          <button
            type="button"
            onClick={onSkip}
            aria-label="Close welcome dialog"
            className="absolute top-5 right-5 w-9 h-9 rounded-xl inline-flex items-center justify-center text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>

          {/* Header & Refined Shield Container */}
          <div className="flex items-start gap-4 pr-8">
            <div className="relative w-12 h-12 rounded-2xl border border-[#0969F5]/35 dark:border-[#19B9E8]/40 bg-gradient-to-br from-[#0969F5]/18 via-[#19B9E8]/12 to-transparent text-[#0969F5] dark:text-[#5DD8F5] flex items-center justify-center shrink-0 shadow-xs">
              <ShieldCheck className="w-6 h-6" aria-hidden="true" />
            </div>
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border border-[#0969F5]/25 dark:border-[#19B9E8]/30 bg-[#0969F5]/10 dark:bg-[#0969F5]/18 text-[10px] font-extrabold uppercase tracking-[0.09em] text-[#0969F5] dark:text-[#5DD8F5]">
                <Sparkles className="w-3 h-3" aria-hidden="true" />
                <span>First-Time Workspace Guide</span>
              </div>
              <h2
                id="welcome-tour-title"
                className="text-xl sm:text-[22px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-snug"
              >
                Welcome to SiteSecura!
              </h2>
            </div>
          </div>

          <p
            id="welcome-tour-description"
            className="text-sm leading-relaxed text-[var(--dashboard-text-secondary)]"
          >
            Your website security command center is ready. Let&apos;s take a quick 7-step tour to
            help you add your domain, understand your security posture, enable monitoring and explore
            key workspace tools.
          </p>

          {/* Action Hierarchy */}
          <div className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center gap-3 pt-1">
            <button
              type="button"
              onClick={onSkip}
              className="sm:flex-1 min-h-[44px] px-4 py-2.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] hover:border-[var(--dashboard-border-strong)] text-sm font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
            >
              Skip for Now
            </button>
            <button
              ref={takeTourButtonRef}
              type="button"
              onClick={onTakeTour}
              className="sm:flex-[1.35] min-h-[44px] px-5 py-2.5 rounded-xl bg-gradient-to-r from-[#0969F5] to-[#0E83F0] hover:from-[#0758D1] hover:to-[#0969F5] text-white text-sm font-semibold shadow-sm inline-flex items-center justify-center gap-2 transition-all motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
            >
              <Compass className="w-4 h-4" aria-hidden="true" />
              <span>Take a Tour</span>
              <ArrowRight className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          <p className="text-center text-xs text-[var(--dashboard-text-muted)]">
            This quick tour takes less than a minute. Restart anytime from your account menu or Support.
          </p>
        </div>
      </div>
    </div>
  );
}
