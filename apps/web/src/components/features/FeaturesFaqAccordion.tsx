"use client";

import React, { useState, useId } from "react";
import { ChevronDown } from "lucide-react";
import { FEATURES_PAGE_FAQS, FeatureFaqItem } from "./faqData";

export function FeaturesFaqAccordion({ faqs = FEATURES_PAGE_FAQS }: { faqs?: FeatureFaqItem[] }) {
  const [openIndex, setOpenIndex] = useState<number | null>(0);
  const baseId = useId();

  const toggle = (idx: number) => {
    setOpenIndex(openIndex === idx ? null : idx);
  };

  return (
    <div className="space-y-3 max-w-4xl mx-auto">
      {faqs.map((faq, idx) => {
        const isOpen = openIndex === idx;
        const btnId = `${baseId}-faq-btn-${idx}`;
        const panelId = `${baseId}-faq-panel-${idx}`;

        return (
          <div
            key={idx}
            className="bg-white rounded-2xl border border-[#DCE7F5] shadow-[0_8px_24px_-16px_rgba(11,23,51,0.08)] overflow-hidden transition-colors hover:border-[#93BDF8]"
          >
            <button
              type="button"
              id={btnId}
              onClick={() => toggle(idx)}
              aria-expanded={isOpen}
              aria-controls={panelId}
              className="w-full min-h-[56px] text-left px-5 sm:px-6 py-4 flex items-center justify-between gap-4 font-bold text-sm sm:text-base text-[#0B1733] hover:text-[#0866E9] transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-inset"
            >
              <span className="flex items-center gap-3 min-w-0">
                <span className="text-[#0866E9] font-mono text-xs shrink-0">
                  {idx < 9 ? `0${idx + 1}.` : `${idx + 1}.`}
                </span>
                <span>{faq.question}</span>
              </span>
              <ChevronDown
                className={`w-4 h-4 text-[#64748B] shrink-0 transition-transform duration-200 motion-reduce:transition-none ${
                  isOpen ? "rotate-180 text-[#0866E9]" : ""
                }`}
                aria-hidden="true"
              />
            </button>
            {isOpen && (
              <div
                id={panelId}
                role="region"
                aria-labelledby={btnId}
                className="px-5 sm:px-6 pb-5 pt-2 text-xs sm:text-sm text-[#475569] leading-relaxed border-t border-[#DCE7F5]/70"
              >
                {faq.answer}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
