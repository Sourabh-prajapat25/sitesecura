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
            className={`bg-white rounded-2xl border overflow-hidden transition-all duration-200 ${
              isOpen
                ? "border-[#0866E9]/65 ring-2 ring-[#0866E9]/10 shadow-[0_14px_32px_-18px_rgba(8,102,233,0.20)]"
                : "border-[#DCE7F5] shadow-2xs hover:border-[#93BDF8] hover:shadow-[0_8px_20px_-14px_rgba(11,23,51,0.12)]"
            }`}
          >
            <h3>
              <button
                type="button"
                id={headingId}
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggle(idx)}
                className="min-h-[56px] w-full flex items-center justify-between gap-3 sm:gap-4 p-4 sm:p-5 text-left font-bold text-[#0B1733] hover:text-[#0866E9] hover:bg-[#F8FBFF]/60 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-inset rounded-2xl"
              >
                <span className="flex items-start sm:items-center gap-3 min-w-0">
                  <span
                    className={`font-mono text-[11px] font-bold px-2 py-0.5 rounded-md border shrink-0 mt-0.5 sm:mt-0 transition-colors ${
                      isOpen
                        ? "bg-[#0866E9] text-white border-[#0866E9]"
                        : "bg-[#F5F8FF] text-[#0866E9] border-[#DCE7F5]"
                    }`}
                  >
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  <span className="text-sm sm:text-base lg:text-lg leading-snug">{item.q}</span>
                </span>
                <span
                  className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 border transition-colors ${
                    isOpen
                      ? "bg-[#EAF2FF] border-[#BFD7FA] text-[#0866E9]"
                      : "bg-[#F8FBFF] border-[#DCE7F5] text-[#475569]"
                  }`}
                >
                  <ChevronDown
                    className={`w-4 h-4 transition-transform duration-200 ${
                      isOpen ? "rotate-180" : ""
                    }`}
                    aria-hidden="true"
                  />
                </span>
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
                <div className="px-5 sm:px-6 pb-5 sm:pb-6 pt-3.5 text-sm sm:text-base text-[#475569] leading-relaxed border-t border-[#DCE7F5]/80 bg-[#F8FBFF]/55">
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
