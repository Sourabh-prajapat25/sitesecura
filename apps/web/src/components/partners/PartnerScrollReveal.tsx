"use client";

import React, { useEffect, useRef } from "react";

interface PartnerScrollRevealProps {
  children: React.ReactNode;
  className?: string;
}

/**
 * Progressive scroll-reveal container for the /partners page.
 * Keeps all content visible in SSR HTML on initial paint and opts into subtle
 * vertical motion only when IntersectionObserver is available and reduced-motion is off.
 */
export function PartnerScrollReveal({ children, className = "" }: PartnerScrollRevealProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const root = containerRef.current;
    if (!root) return;

    const prefersReducedMotion =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;

    if (prefersReducedMotion || typeof IntersectionObserver === "undefined") {
      return;
    }

    root.classList.add("partner-js-reveal");
    const targets = Array.from(root.querySelectorAll<HTMLElement>(".partner-reveal"));

    const markVisible = (el: HTMLElement) => {
      el.classList.add("partner-reveal-visible");
    };

    const revealUpToViewport = () => {
      const viewportHeight = window.innerHeight || 800;
      targets.forEach((el) => {
        if (el.classList.contains("partner-reveal-visible")) return;
        const rect = el.getBoundingClientRect();
        if (rect.top < viewportHeight * 0.98) {
          markVisible(el);
        }
      });
    };

    revealUpToViewport();

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            markVisible(entry.target as HTMLElement);
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.01, rootMargin: "0px 0px 40px 0px" }
    );

    targets.forEach((el) => {
      if (!el.classList.contains("partner-reveal-visible")) {
        observer.observe(el);
      }
    });

    window.addEventListener("scroll", revealUpToViewport, { passive: true });
    return () => {
      observer.disconnect();
      window.removeEventListener("scroll", revealUpToViewport);
    };
  }, []);

  return (
    <div ref={containerRef} className={className}>
      {children}
    </div>
  );
}
