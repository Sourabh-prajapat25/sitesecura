"use client";

import React, { useState } from "react";
import { Plus, Minus } from "lucide-react";
import type { PartnerFaqItem } from "./partnerData";

interface PartnerFaqAccordionProps {
  faqs: PartnerFaqItem[];
}

/**
 * Light, accessible FAQ accordion with subtle plus/minus toggle and smooth CSS expansion.
 */
export function PartnerFaqAccordion({ faqs }: PartnerFaqAccordionProps) {
  const [openId, setOpenId] = useState<string | null>(faqs[0]?.id ?? null);

  const toggleItem = (id: string) => {
    setOpenId((current) => (current === id ? null : id));
  };

  return (
    <div className="space-y-3">
      {faqs.map((item) => {
        const isOpen = openId === item.id;
        const buttonId = `partner-faq-btn-${item.id}`;
        const panelId = `partner-faq-panel-${item.id}`;

        return (
          <div
            key={item.id}
            className="bg-white rounded-2xl border border-[#E2EAF5] shadow-[0_2px_10px_rgba(16,27,54,0.03)] hover:border-[#BFD7FA] transition-colors"
          >
            <h3>
              <button
                id={buttonId}
                type="button"
                aria-expanded={isOpen}
                aria-controls={panelId}
                onClick={() => toggleItem(item.id)}
                className="w-full flex items-center justify-between gap-4 px-5 sm:px-6 py-4 text-left focus:outline-none focus-visible:ring-2 focus-visible:ring-[#1264E8] rounded-2xl"
              >
                <span className="text-base font-semibold text-[#101B36] leading-snug">
                  {item.question}
                </span>
                <span
                  className="w-8 h-8 rounded-xl bg-[#EAF2FF] text-[#1264E8] flex items-center justify-center shrink-0 transition-colors"
                  aria-hidden="true"
                >
                  {isOpen ? <Minus className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
                </span>
              </button>
            </h3>

            <div
              id={panelId}
              role="region"
              aria-labelledby={buttonId}
              data-open={isOpen ? "true" : "false"}
              className="partner-accordion-panel"
            >
              <div className="partner-accordion-inner">
                <p className="px-5 sm:px-6 pb-5 pt-3 text-sm sm:text-[15px] text-[#526078] leading-relaxed border-t border-[#E2EAF5]">
                  {item.answer}
                </p>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
