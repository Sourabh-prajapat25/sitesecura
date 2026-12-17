"use client";

import React, { useState } from "react";
import { ChevronDown } from "lucide-react";
import { FAQ_ITEMS } from "@/lib/constants";

interface HomeFaqAccordionProps {
  items?: { q: string; a: string }[];
}

export function HomeFaqAccordion({ items = FAQ_ITEMS }: HomeFaqAccordionProps) {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  const toggle = (idx: number) => {
    setOpenIndex(openIndex === idx ? null : idx);
  };

  return (
    <div className="space-y-3 max-w-3xl mx-auto" role="region" aria-label="Frequently Asked Questions">
      {items.map((item, idx) => {
        const isOpen = openIndex === idx;
        const headingId = `faq-heading-${idx}`;
        const panelId = `faq-panel-${idx}`;

        return (
          <div
            key={idx}
            className={`bg-white rounded-2xl border shadow-2xs overflow-hidden transition-colors ${
              isOpen ? "border-[#93BDF8]" : "border-[#DCE7F5] hover:border-[#BFD7FA]"
            }`}
          >
            <h3>
              <button
                type="button"
                id={headingId}
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggle(idx)}
                className="min-h-[56px] w-full flex items-center justify-between gap-4 p-5 sm:p-6 text-left font-bold text-[#0B1733] hover:text-[#0866E9] transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-inset rounded-2xl"
              >
                <span className="text-base sm:text-lg leading-snug">{item.q}</span>
                <ChevronDown
                  className={`w-5 h-5 shrink-0 transition-transform duration-200 ${
                    isOpen ? "rotate-180 text-[#0866E9]" : "text-[#475569]"
                  }`}
                  aria-hidden="true"
                />
              </button>
            </h3>

            <div
              id={panelId}
              role="region"
              aria-labelledby={headingId}
              aria-hidden={!isOpen}
              data-open={isOpen ? "true" : "false"}
              className="home-accordion-panel"
            >
              <div className="home-accordion-inner">
                <div className="px-5 sm:px-6 pb-6 pt-3 text-sm sm:text-base text-[#475569] leading-relaxed border-t border-[#DCE7F5]">
                  {item.a}
                </div>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
