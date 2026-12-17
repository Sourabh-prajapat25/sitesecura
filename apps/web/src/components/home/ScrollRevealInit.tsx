"use client";

import { useEffect } from "react";

export function ScrollRevealInit() {
  useEffect(() => {
    if (typeof window === "undefined") return;

    // Signal that JS is active for progressive scroll-reveal styling
    document.documentElement.classList.add("js-reveal-ready");

    // If user prefers reduced motion, reveal everything immediately without transitions
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      document.querySelectorAll(".reveal-on-scroll, .reveal-card").forEach((el) => {
        el.classList.add("revealed");
      });
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("revealed");
            observer.unobserve(entry.target);
          }
        });
      },
      {
        threshold: 0.02,
        rootMargin: "0px 0px -20px 0px",
      }
    );

    const elements = document.querySelectorAll(".reveal-on-scroll, .reveal-card");
    elements.forEach((el) => observer.observe(el));

    return () => {
      observer.disconnect();
    };
  }, []);

  return null;
}
