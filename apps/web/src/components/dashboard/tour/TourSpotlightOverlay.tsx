"use client";

import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, CheckCircle2, Compass, Sparkles, X } from "lucide-react";
import {
  calculateTourPopoverPosition,
  DASHBOARD_TOUR_STEPS,
  DashboardTourStep,
  mergeRectBoxes,
  PopoverLayout,
  RectBox,
} from "@/lib/dashboardTour";

export interface TourSpotlightOverlayProps {
  active: boolean;
  steps?: readonly DashboardTourStep[];
  stepIndex: number;
  onNext: () => void;
  onPrevious: () => void;
  onSkip: () => void;
  onFinish: () => void;
}

function isRectVisible(rect: DOMRect): boolean {
  return rect.width > 0 && rect.height > 0;
}

function resolveVisibleElement(selectorKey: string): HTMLElement | null {
  if (typeof document === "undefined") return null;
  const candidates = document.querySelectorAll<HTMLElement>(`[data-tour="${selectorKey}"]`);
  for (let i = 0; i < candidates.length; i += 1) {
    const el = candidates[i];
    const rect = el.getBoundingClientRect();
    if (isRectVisible(rect)) {
      return el;
    }
  }
  return null;
}

function toRectBox(r: DOMRect): RectBox {
  return {
    top: r.top,
    left: r.left,
    width: r.width,
    height: r.height,
    right: r.right,
    bottom: r.bottom,
  };
}

export function TourSpotlightOverlay({
  active,
  steps = DASHBOARD_TOUR_STEPS,
  stepIndex,
  onNext,
  onPrevious,
  onSkip,
  onFinish,
}: TourSpotlightOverlayProps) {
  const totalSteps = steps.length;
  const step = steps[stepIndex] ?? steps[0];
  const isFirstStep = stepIndex === 0;
  const isLastStep = stepIndex === totalSteps - 1;

  const popoverRef = useRef<HTMLDivElement>(null);
  const primaryButtonRef = useRef<HTMLButtonElement>(null);
  const activeTargetElRef = useRef<HTMLElement | null>(null);

  const [targetRect, setTargetRect] = useState<RectBox | null>(null);
  const [secondaryRect, setSecondaryRect] = useState<RectBox | null>(null);
  const [usingFallbackTarget, setUsingFallbackTarget] = useState(false);
  const [popoverLayout, setPopoverLayout] = useState<PopoverLayout>({
    top: 100,
    left: 20,
    placement: "center",
    centered: true,
  });

  const recomputePositions = useCallback(() => {
    if (!active || typeof window === "undefined") return;

    const primaryEl = resolveVisibleElement(step.target);
    let fallbackUsed = false;
    let resolvedElements: HTMLElement[] = [];

    if (primaryEl) {
      resolvedElements.push(primaryEl);
      if (step.unionTargets?.length) {
        for (const extraKey of step.unionTargets) {
          const extraEl = resolveVisibleElement(extraKey);
          if (extraEl) resolvedElements.push(extraEl);
        }
      }
    } else if (step.fallbackTarget) {
      const fbEl = resolveVisibleElement(step.fallbackTarget);
      if (fbEl) {
        resolvedElements = [fbEl];
        fallbackUsed = true;
      }
    }

    activeTargetElRef.current = resolvedElements[0] ?? null;
    setUsingFallbackTarget(fallbackUsed);

    const measuredRect = mergeRectBoxes(
      resolvedElements.map((el) => toRectBox(el.getBoundingClientRect())),
      6
    );
    setTargetRect(measuredRect);

    // Optional secondary visual indicator (only when distinct from fallback primary)
    let nextSecondary: RectBox | null = null;
    if (step.secondaryTarget && !fallbackUsed) {
      const secEl = resolveVisibleElement(step.secondaryTarget);
      if (secEl) {
        nextSecondary = mergeRectBoxes([toRectBox(secEl.getBoundingClientRect())], 5);
      }
    }
    setSecondaryRect(nextSecondary);

    const popRect = popoverRef.current?.getBoundingClientRect();
    const popWidth =
      popRect?.width && popRect.width > 0 ? popRect.width : Math.min(372, window.innerWidth - 24);
    const popHeight = popRect?.height && popRect.height > 0 ? popRect.height : 250;

    const layout = calculateTourPopoverPosition({
      targetRect: measuredRect,
      viewport: { width: window.innerWidth, height: window.innerHeight },
      popover: { width: popWidth, height: popHeight },
      preferredPlacement: fallbackUsed ? "bottom" : step.preferredPlacement,
    });
    setPopoverLayout(layout);
  }, [active, step]);

  // Scroll highlighted element smoothly into view on step changes and settle after drawer/scroll animations
  useEffect(() => {
    if (!active) return;

    let el = resolveVisibleElement(step.target);
    if (!el && step.fallbackTarget) {
      el = resolveVisibleElement(step.fallbackTarget);
    }

    if (el) {
      const reducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      el.scrollIntoView({
        behavior: reducedMotion ? "auto" : "smooth",
        block: step.isSidebarTarget ? "nearest" : "center",
        inline: "nearest",
      });
    }

    recomputePositions();
    const settleTimerA = window.setTimeout(recomputePositions, 120);
    const settleTimerB = window.setTimeout(recomputePositions, 280);
    const focusRaf = requestAnimationFrame(() => {
      primaryButtonRef.current?.focus({ preventScroll: true });
    });

    return () => {
      window.clearTimeout(settleTimerA);
      window.clearTimeout(settleTimerB);
      cancelAnimationFrame(focusRaf);
    };
  }, [active, stepIndex, step.target, step.fallbackTarget, step.isSidebarTarget, recomputePositions]);

  // Live position updates on scroll, resize, and DOM box changes
  useLayoutEffect(() => {
    if (!active) return;

    recomputePositions();

    const handleUpdate = () => recomputePositions();
    window.addEventListener("resize", handleUpdate);
    window.addEventListener("orientationchange", handleUpdate);
    window.visualViewport?.addEventListener("resize", handleUpdate);
    window.addEventListener("scroll", handleUpdate, true);

    let observer: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver(handleUpdate);
      observer.observe(document.body);
      if (activeTargetElRef.current) {
        observer.observe(activeTargetElRef.current);
      }
      if (popoverRef.current) {
        observer.observe(popoverRef.current);
      }
    }

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        onSkip();
      }
    };
    window.addEventListener("keydown", onKeyDown);

    return () => {
      window.removeEventListener("resize", handleUpdate);
      window.removeEventListener("orientationchange", handleUpdate);
      window.visualViewport?.removeEventListener("resize", handleUpdate);
      window.removeEventListener("scroll", handleUpdate, true);
      window.removeEventListener("keydown", onKeyDown);
      observer?.disconnect();
    };
  }, [active, stepIndex, recomputePositions, onSkip]);

  if (!active) return null;

  const paddedStep = String(stepIndex + 1).padStart(2, "0");
  const paddedTotal = String(totalSteps).padStart(2, "0");
  const progressPercent = Math.round(((stepIndex + 1) / totalSteps) * 100);

  return (
    <div className="fixed inset-0 z-[70] pointer-events-none" aria-live="polite">
      {/* Click-blocker overlay so highlighted dashboard targets cannot accidentally fire forms or links */}
      <div
        className={`fixed inset-0 pointer-events-auto ${
          targetRect ? "bg-transparent" : "bg-[var(--dashboard-overlay)] backdrop-blur-[1px]"
        }`}
        aria-hidden="true"
        onClick={onSkip}
      />

      {/* Primary Spotlight Cutout */}
      {targetRect && (
        <div
          aria-hidden="true"
          style={{
            top: `${Math.max(4, targetRect.top)}px`,
            left: `${Math.max(4, targetRect.left)}px`,
            width: `${Math.max(24, Math.min(window.innerWidth - 8, targetRect.width))}px`,
            height: `${Math.max(24, Math.min(window.innerHeight - 8, targetRect.height))}px`,
            boxShadow:
              "0 0 0 9999px var(--dashboard-overlay), 0 0 0 4px rgba(25, 185, 232, 0.24)",
          }}
          className="fixed z-[71] pointer-events-none rounded-2xl border-2 border-[var(--dashboard-cyan)] transition-all duration-200 motion-reduce:transition-none"
        />
      )}

      {/* Optional Subtle Secondary Reference Halo (e.g. notification bell on Step 4) */}
      {secondaryRect && (
        <div
          aria-hidden="true"
          style={{
            top: `${Math.max(4, secondaryRect.top)}px`,
            left: `${Math.max(4, secondaryRect.left)}px`,
            width: `${Math.max(20, secondaryRect.width)}px`,
            height: `${Math.max(20, secondaryRect.height)}px`,
          }}
          className="fixed z-[71] pointer-events-none rounded-xl border-2 border-dashed border-[var(--dashboard-cyan-light)] ring-4 ring-[#19B9E8]/20 transition-all duration-200 motion-reduce:transition-none"
        />
      )}

      {/* Premium Guided Step Tooltip */}
      <div
        ref={popoverRef}
        role="dialog"
        aria-modal="false"
        aria-labelledby="dashboard-tour-step-title"
        aria-describedby="dashboard-tour-step-desc"
        style={{
          top: `${popoverLayout.top}px`,
          left: `${popoverLayout.left}px`,
        }}
        className="fixed z-[72] pointer-events-auto w-[min(372px,calc(100vw-1.5rem))] max-h-[calc(100dvh-24px)] overflow-y-auto rounded-2xl border border-[var(--dashboard-border-strong)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)] transition-all duration-150 motion-reduce:transition-none"
      >
        {/* Accent hairline */}
        <div
          aria-hidden="true"
          className="h-1 w-full bg-gradient-to-r from-[#0969F5] to-[#19B9E8]"
        />

        <div className="p-4 sm:p-5 space-y-3.5">
          {/* Header Row: Category Pill + Zero-padded Counter + Close */}
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full border border-[#0969F5]/25 dark:border-[#19B9E8]/30 bg-[#0969F5]/10 dark:bg-[#0969F5]/18 text-[10px] font-extrabold uppercase tracking-[0.08em] text-[#0969F5] dark:text-[#5DD8F5]">
              <Compass className="w-3 h-3 shrink-0" aria-hidden="true" />
              <span>{step.categoryLabel}</span>
            </span>

            <div className="flex items-center gap-1.5 shrink-0">
              <span
                className="text-[11px] font-bold tracking-wider text-[var(--dashboard-text-muted)] tabular-nums"
                aria-label={`Step ${stepIndex + 1} of ${totalSteps}`}
              >
                {paddedStep} / {paddedTotal}
              </span>
              <button
                type="button"
                onClick={onSkip}
                aria-label="Close dashboard tour"
                className="min-w-[36px] min-h-[36px] w-9 h-9 rounded-lg inline-flex items-center justify-center text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
              >
                <X className="w-3.5 h-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>

          {/* Step Title, Description & Supporting Highlights */}
          <div className="space-y-2.5">
            <h3
              id="dashboard-tour-step-title"
              className="text-base font-bold text-[var(--dashboard-text-primary)] leading-snug"
            >
              {step.title}
            </h3>
            <p
              id="dashboard-tour-step-desc"
              className="text-xs sm:text-[13px] leading-relaxed text-[var(--dashboard-text-secondary)]"
            >
              {step.description}
            </p>

            {step.supportingPoints.length > 0 && (
              <ul className="space-y-1.5 pt-0.5">
                {step.supportingPoints.map((point) => (
                  <li
                    key={point}
                    className="flex items-start gap-2 text-[11px] sm:text-xs text-[var(--dashboard-text-secondary)]"
                  >
                    <span
                      aria-hidden="true"
                      className="mt-1.5 w-1.5 h-1.5 rounded-full bg-[var(--dashboard-cyan)] shrink-0"
                    />
                    <span>{point}</span>
                  </li>
                ))}
              </ul>
            )}

            {!targetRect && (
              <p className="text-[11px] text-[var(--dashboard-text-muted)] pt-0.5">
                This feature can be accessed anytime from the dashboard navigation menu.
              </p>
            )}
            {usingFallbackTarget && (
              <p className="text-[11px] text-[var(--dashboard-text-muted)] pt-0.5">
                Highlighted via the topbar notification bell; open the menu to visit Reports.
              </p>
            )}
          </div>

          {/* Completion Callout on Final Step */}
          {isLastStep && step.completionTitle && (
            <div className="rounded-xl border border-[#0969F5]/25 dark:border-[#19B9E8]/30 bg-[#0969F5]/8 dark:bg-[#0969F5]/14 p-3 space-y-1">
              <div className="flex items-center gap-1.5 text-xs font-bold text-[var(--dashboard-text-primary)]">
                <Sparkles className="w-3.5 h-3.5 text-[var(--dashboard-cyan)] shrink-0" aria-hidden="true" />
                <span>{step.completionTitle}</span>
              </div>
              {step.completionDescription && (
                <p className="text-[11px] leading-relaxed text-[var(--dashboard-text-secondary)]">
                  {step.completionDescription}
                </p>
              )}
            </div>
          )}

          {/* Progress Indicator (Step Count + Bar + 7 Dots) */}
          <div className="space-y-1.5">
            <div className="flex items-center justify-between text-[11px] text-[var(--dashboard-text-muted)]">
              <span>Step {stepIndex + 1} of {totalSteps}</span>
              <span className="tabular-nums font-medium">{progressPercent}%</span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-[var(--dashboard-card-elevated)] overflow-hidden" aria-hidden="true">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#0969F5] to-[#19B9E8] transition-all duration-200 motion-reduce:transition-none"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
            <div className="flex items-center gap-1.5 pt-0.5" aria-hidden="true">
              {steps.map((item, idx) => (
                <span
                  key={item.id}
                  className={`h-1.5 rounded-full transition-all duration-150 motion-reduce:transition-none ${
                    idx === stepIndex
                      ? "w-4 bg-[var(--dashboard-cyan)]"
                      : idx < stepIndex
                      ? "w-1.5 bg-[var(--dashboard-primary)]"
                      : "w-1.5 bg-[var(--dashboard-border)]"
                  }`}
                />
              ))}
            </div>
          </div>

          {/* Navigation Controls */}
          <div className="pt-2 flex flex-wrap items-center justify-between gap-2 border-t border-[var(--dashboard-border-subtle)]">
            {isLastStep ? (
              <button
                type="button"
                onClick={onFinish}
                className="min-h-[40px] px-3 py-1.5 rounded-lg text-xs font-semibold text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
              >
                Explore Dashboard
              </button>
            ) : (
              <button
                type="button"
                onClick={onSkip}
                className="min-h-[40px] px-3 py-1.5 rounded-lg text-xs font-semibold text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
              >
                Skip Tour
              </button>
            )}

            <div className="flex items-center gap-2">
              {!isFirstStep && (
                <button
                  type="button"
                  onClick={onPrevious}
                  className="inline-flex items-center gap-1 min-h-[40px] px-3 py-1.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
                >
                  <ArrowLeft className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </button>
              )}

              <button
                ref={primaryButtonRef}
                type="button"
                onClick={isLastStep ? onFinish : onNext}
                className="inline-flex items-center gap-1.5 min-h-[40px] px-4 py-1.5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold shadow-xs transition-colors motion-reduce:transition-none cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
              >
                {isLastStep ? (
                  <>
                    <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Finish Tour</span>
                  </>
                ) : (
                  <>
                    <span>Next</span>
                    <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
