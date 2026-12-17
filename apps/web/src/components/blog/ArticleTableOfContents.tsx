"use client";

import React, { useState, useEffect } from "react";
import { List, ChevronDown, ChevronUp } from "lucide-react";
import { TocItem } from "./blogUtils";

interface ArticleTableOfContentsProps {
  items: TocItem[];
  variant?: "desktop" | "mobile" | "both";
}

export function ArticleTableOfContents({
  items,
  variant = "both",
}: ArticleTableOfContentsProps) {
  const [activeId, setActiveId] = useState<string>("");
  const [mobileOpen, setMobileOpen] = useState(false);

  // Task 7.4: Display TOC only when at least 3 meaningful headings exist
  const isVisible = items.length >= 3;

  useEffect(() => {
    if (!isVisible) return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            setActiveId(entry.target.id);
            break;
          }
        }
      },
      {
        rootMargin: "-90px 0% -60% 0%",
        threshold: 0.1,
      }
    );

    items.forEach((item) => {
      const el = document.getElementById(item.id);
      if (el) observer.observe(el);
    });

    return () => observer.disconnect();
  }, [items, isVisible]);

  if (!isVisible) return null;

  const handleLinkClick = (
    e: React.MouseEvent<HTMLAnchorElement>,
    id: string
  ) => {
    e.preventDefault();
    const el = document.getElementById(id);
    if (el) {
      const prefersReducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      const yOffset = -92;
      const y = el.getBoundingClientRect().top + window.pageYOffset + yOffset;
      window.scrollTo({
        top: y,
        behavior: prefersReducedMotion ? "auto" : "smooth",
      });
      setActiveId(id);
      setMobileOpen(false);
      history.pushState(null, "", `#${id}`);
    }
  };

  const renderLinks = () => (
    <ul className="space-y-1.5 text-xs">
      {items.map((item) => {
        const isActive = activeId === item.id;
        const isH3 = item.level === 3;

        return (
          <li
            key={item.id}
            className={isH3 ? "ml-3.5 pl-2.5 border-l border-[#DCE7F5]" : ""}
          >
            <a
              href={`#${item.id}`}
              onClick={(e) => handleLinkClick(e, item.id)}
              aria-current={isActive ? "location" : undefined}
              className={`block py-1 transition-colors leading-relaxed rounded focus:outline-none focus:ring-2 focus:ring-[#155EEF] ${
                isActive
                  ? "text-[#155EEF] font-bold"
                  : "text-[#475467] hover:text-[#101828]"
              }`}
            >
              {item.text}
            </a>
          </li>
        );
      })}
    </ul>
  );

  return (
    <>
      {/* Mobile Collapsible TOC */}
      {(variant === "both" || variant === "mobile") && (
        <div className="lg:hidden my-5 bg-[#F8FAFC] border border-[#DCE7F5] rounded-2xl p-4">
          <button
            type="button"
            onClick={() => setMobileOpen(!mobileOpen)}
            className="w-full flex items-center justify-between text-left font-bold text-xs uppercase tracking-wider text-[#101828] focus:outline-none focus:ring-2 focus:ring-[#155EEF] rounded-lg px-1 py-1"
            aria-expanded={mobileOpen}
          >
            <span className="flex items-center gap-2">
              <List className="w-4 h-4 text-[#155EEF]" aria-hidden="true" />
              <span>Table of Contents ({items.length})</span>
            </span>
            {mobileOpen ? (
              <ChevronUp className="w-4 h-4 text-[#475467]" aria-hidden="true" />
            ) : (
              <ChevronDown className="w-4 h-4 text-[#475467]" aria-hidden="true" />
            )}
          </button>

          {mobileOpen && (
            <nav
              aria-label="Article sections"
              className="mt-3 pt-3 border-t border-[#DCE7F5]"
            >
              {renderLinks()}
            </nav>
          )}
        </div>
      )}

      {/* Desktop Sticky Sidebar TOC */}
      {(variant === "both" || variant === "desktop") && (
        <aside
          aria-label="Table of contents"
          className="hidden lg:block sticky top-24 max-h-[calc(100vh-7rem)] overflow-y-auto w-64 xl:w-72 shrink-0 p-5 bg-white rounded-2xl border border-[#DCE7F5] shadow-[0_6px_24px_-14px_rgba(16,24,40,0.08)]"
        >
          <div className="flex items-center gap-2 pb-3 mb-3 border-b border-[#DCE7F5] font-bold text-xs uppercase tracking-wider text-[#101828]">
            <List className="w-4 h-4 text-[#155EEF]" aria-hidden="true" />
            <span>On This Page</span>
          </div>

          <nav aria-label="Article sections" className="overflow-y-auto pr-1">
            {renderLinks()}
          </nav>
        </aside>
      )}
    </>
  );
}
