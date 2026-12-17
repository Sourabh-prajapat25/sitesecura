"use client";

import React, { useState } from "react";
import { ChevronDown, HelpCircle } from "lucide-react";

export interface RenderedFaqItem {
  id?: string;
  question: string;
  answerNode: React.ReactNode;
}

interface ArticleFaqAccordionProps {
  items?: RenderedFaqItem[] | null;
}

export function ArticleFaqAccordion({ items }: ArticleFaqAccordionProps) {
  const [openIndices, setOpenIndices] = useState<Record<number, boolean>>({});

  if (!items || items.length === 0) return null;

  const validFaqs = items.filter((f) => f.question && f.question.trim().length > 0);

  if (validFaqs.length === 0) return null;

  const toggleIndex = (idx: number) => {
    setOpenIndices((prev) => ({
      ...prev,
      [idx]: !prev[idx],
    }));
  };

  return (
    <section
      className="my-10 pt-8 border-t border-[#DCE7F5]"
      aria-labelledby="article-faq-heading"
    >
      <div className="flex items-center gap-2 mb-5">
        <HelpCircle className="w-5 h-5 text-[#155EEF]" aria-hidden="true" />
        <h2
          id="article-faq-heading"
          className="text-xl sm:text-2xl font-bold text-[#101828] tracking-tight"
        >
          Frequently Asked Questions
        </h2>
      </div>

      <div className="space-y-3">
        {validFaqs.map((faq, idx) => {
          const isOpen = !!openIndices[idx];
          const faqId = `faq-panel-${idx}`;
          const btnId = `faq-btn-${idx}`;

          return (
            <div
              key={faq.id || idx}
              className="bg-[#F8FAFC] border border-[#DCE7F5] rounded-2xl overflow-hidden transition-colors hover:border-[#155EEF]/40"
            >
              <button
                type="button"
                id={btnId}
                aria-expanded={isOpen}
                aria-controls={faqId}
                onClick={() => toggleIndex(idx)}
                className="w-full flex items-center justify-between gap-3 p-4 sm:p-5 text-left text-sm sm:text-base font-semibold text-[#101828] hover:text-[#155EEF] transition-colors focus:outline-none focus:ring-2 focus:ring-inset focus:ring-[#155EEF]"
              >
                <span>{faq.question}</span>
                <ChevronDown
                  className={`w-4 h-4 text-[#475467] shrink-0 transition-transform duration-200 ${
                    isOpen ? "rotate-180 text-[#155EEF]" : ""
                  }`}
                  aria-hidden="true"
                />
              </button>

              <div
                id={faqId}
                role="region"
                aria-labelledby={btnId}
                className={
                  isOpen
                    ? "px-4 pb-4 sm:px-5 sm:pb-5 pt-0 text-sm text-[#475467] bg-white border-t border-[#DCE7F5]"
                    : "hidden"
                }
              >
                <div className="pt-3.5">{faq.answerNode}</div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
