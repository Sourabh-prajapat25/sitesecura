"use client";

import React, { useState, useMemo, useEffect } from "react";
import Link from "next/link";
import {
  Search,
  X,
  Filter,
  ArrowRight,
  Shield,
  Lock,
  FileCode,
  Globe,
  Mail,
  Cookie,
  Activity,
  Layers,
  ChevronDown,
  ChevronUp,
  Link2,
  Check,
  BookOpen,
  Sparkles,
} from "lucide-react";
import {
  GLOSSARY_TERMS,
  GLOSSARY_CATEGORIES,
  GlossaryTerm,
  GlossaryCategory,
  getGlossaryTermLinks,
} from "@/data/glossaryData";

const CATEGORY_ICONS: Record<GlossaryCategory, React.ElementType> = {
  "Website Security Basics": Shield,
  "SSL & TLS": Lock,
  "HTTP Security Headers": FileCode,
  "DNS & Domain Security": Globe,
  "Email Authentication": Mail,
  "Cookies & Browser Security": Cookie,
  "Website Monitoring": Activity,
  "Web Security Architecture": Layers,
};

export function GlossaryClient() {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<GlossaryCategory | "All">("All");
  const [selectedLetter, setSelectedLetter] = useState<string | "All">("All");
  const [expandedTerms, setExpandedTerms] = useState<Record<string, boolean>>({});
  const [copiedTermId, setCopiedTermId] = useState<string | null>(null);

  // Available initial letters from the dataset
  const availableLetters = useMemo(() => {
    const letters = new Set<string>();
    GLOSSARY_TERMS.forEach((item) => {
      const firstChar = item.term.charAt(0).toUpperCase();
      if (/[A-Z]/.test(firstChar)) {
        letters.add(firstChar);
      }
    });
    return Array.from(letters).sort();
  }, []);

  // Filtered terms
  const filteredTerms = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();

    return GLOSSARY_TERMS.filter((item) => {
      // Category filter
      if (selectedCategory !== "All" && item.category !== selectedCategory) {
        return false;
      }

      // Letter filter
      if (selectedLetter !== "All") {
        const firstChar = item.term.charAt(0).toUpperCase();
        if (firstChar !== selectedLetter) {
          return false;
        }
      }

      // Search query filter
      if (query) {
        const matchesTerm = item.term.toLowerCase().includes(query);
        const matchesShortDef = item.shortDefinition.toLowerCase().includes(query);
        const matchesDetailed = item.detailedExplanation.toLowerCase().includes(query);
        const matchesCategory = item.category.toLowerCase().includes(query);
        const matchesWhy = item.whyItMatters.toLowerCase().includes(query);

        if (
          !matchesTerm &&
          !matchesShortDef &&
          !matchesDetailed &&
          !matchesCategory &&
          !matchesWhy
        ) {
          return false;
        }
      }

      return true;
    }).sort((a, b) => a.term.localeCompare(b.term));
  }, [searchQuery, selectedCategory, selectedLetter]);

  // Handle URL hash on initial load
  useEffect(() => {
    if (typeof window !== "undefined" && window.location.hash) {
      const targetId = window.location.hash.replace("#", "");
      if (targetId) {
        setExpandedTerms((prev) => ({ ...prev, [targetId]: true }));
        const element = document.getElementById(targetId);
        if (element) {
          element.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    }
  }, []);

  const toggleExpand = (id: string) => {
    setExpandedTerms((prev) => ({
      ...prev,
      [id]: !prev[id],
    }));
  };

  const copyAnchor = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (typeof window !== "undefined") {
      const url = `${window.location.origin}/glossary#${id}`;
      navigator.clipboard.writeText(url);
      setCopiedTermId(id);
      setTimeout(() => setCopiedTermId(null), 2000);
    }
  };

  const clearAllFilters = () => {
    setSearchQuery("");
    setSelectedCategory("All");
    setSelectedLetter("All");
  };

  return (
    <div className="space-y-12">
      {/* Search & Filter Toolbar */}
      <div className="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 sm:p-6 space-y-6">
        {/* Search Bar */}
        <div className="relative">
          <Search className="w-5 h-5 text-slate-400 absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={`Search across ${GLOSSARY_TERMS.length} cybersecurity terms, definitions, and concepts...`}
            className="w-full pl-12 pr-10 py-3.5 rounded-xl border border-slate-300 text-sm sm:text-base text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-sky-500 focus:border-transparent transition-all"
            aria-label="Search glossary terms"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              className="absolute right-3.5 top-1/2 -translate-y-1/2 p-1 rounded-md text-slate-400 hover:text-slate-600 hover:bg-slate-100"
              aria-label="Clear search input"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>

        {/* Category Filter Pills */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-slate-500 font-semibold">
            <span className="flex items-center gap-1.5 uppercase tracking-wider">
              <Filter className="w-3.5 h-3.5 text-sky-600" />
              Filter by Category
            </span>
            <span>
              Showing {filteredTerms.length} of {GLOSSARY_TERMS.length} terms
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setSelectedCategory("All")}
              className={`px-3 py-2 sm:py-1.5 min-h-[44px] sm:min-h-0 rounded-xl text-xs font-semibold transition-all inline-flex items-center justify-center ${
                selectedCategory === "All"
                  ? "bg-slate-900 text-white shadow-xs"
                  : "bg-slate-100 text-slate-600 hover:bg-slate-200/80"
              }`}
            >
              All Categories ({GLOSSARY_TERMS.length})
            </button>

            {GLOSSARY_CATEGORIES.map((cat) => {
              const Icon = CATEGORY_ICONS[cat.name] || Shield;
              const count = GLOSSARY_TERMS.filter((t) => t.category === cat.name).length;
              const isSelected = selectedCategory === cat.name;

              return (
                <button
                  key={cat.name}
                  type="button"
                  onClick={() => setSelectedCategory(cat.name)}
                  className={`inline-flex items-center gap-1.5 px-3 py-2 sm:py-1.5 min-h-[44px] sm:min-h-0 rounded-xl text-xs font-semibold transition-all ${
                    isSelected
                      ? "bg-sky-600 text-white shadow-xs shadow-sky-600/20"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200/80"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{cat.name}</span>
                  <span className={`text-[10px] px-1.5 py-0.2 rounded-full ${isSelected ? "bg-sky-700 text-sky-100" : "bg-slate-200 text-slate-600"}`}>
                    {count}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* A–Z Alphabet Bar */}
        <div className="pt-3 border-t border-slate-100 flex items-center gap-1.5 flex-wrap">
          <span className="text-[11px] font-bold uppercase text-slate-400 mr-1">A–Z:</span>
          <button
            type="button"
            onClick={() => setSelectedLetter("All")}
            className={`min-w-[44px] min-h-[44px] sm:min-w-[34px] sm:min-h-[34px] px-2.5 rounded-lg text-xs font-bold transition-all flex items-center justify-center ${
              selectedLetter === "All"
                ? "bg-slate-900 text-white shadow-xs"
                : "text-slate-600 hover:bg-slate-100"
            }`}
          >
            All
          </button>
          {availableLetters.map((letter) => {
            const isSelected = selectedLetter === letter;
            return (
              <button
                key={letter}
                type="button"
                onClick={() => setSelectedLetter(letter)}
                className={`min-w-[44px] min-h-[44px] sm:min-w-[34px] sm:min-h-[34px] rounded-lg text-xs font-bold transition-all flex items-center justify-center ${
                  isSelected
                    ? "bg-sky-600 text-white shadow-xs"
                    : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                {letter}
              </button>
            );
          })}
        </div>
      </div>

      {/* Active Filter Indicators & Reset */}
      {(searchQuery || selectedCategory !== "All" || selectedLetter !== "All") && (
        <div className="flex flex-wrap items-center justify-between gap-3 px-1 text-xs text-slate-600">
          <div className="flex items-center gap-2 flex-wrap">
            <span>Filtered by:</span>
            {searchQuery && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-sky-50 text-sky-700 border border-sky-200 font-medium">
                Keyword: &quot;{searchQuery}&quot;
                <button
                  type="button"
                  onClick={() => setSearchQuery("")}
                  className="hover:text-sky-900"
                  aria-label="Remove search filter"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}
            {selectedCategory !== "All" && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-sky-50 text-sky-700 border border-sky-200 font-medium">
                Category: {selectedCategory}
                <button
                  type="button"
                  onClick={() => setSelectedCategory("All")}
                  className="hover:text-sky-900"
                  aria-label="Remove category filter"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}
            {selectedLetter !== "All" && (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-sky-50 text-sky-700 border border-sky-200 font-medium">
                Starts with: {selectedLetter}
                <button
                  type="button"
                  onClick={() => setSelectedLetter("All")}
                  className="hover:text-sky-900"
                  aria-label="Remove letter filter"
                >
                  <X className="w-3 h-3" />
                </button>
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={clearAllFilters}
            className="text-sky-600 hover:text-sky-700 font-bold underline cursor-pointer"
          >
            Clear all filters
          </button>
        </div>
      )}

      {/* Terms Grid */}
      {filteredTerms.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {filteredTerms.map((item) => {
            const Icon = CATEGORY_ICONS[item.category] || Shield;
            const isExpanded = !!expandedTerms[item.id];
            const isCopied = copiedTermId === item.id;
            const termLinks = getGlossaryTermLinks(item);
            const detailId = `glossary-detail-${item.id}`;

            return (
              <article
                key={item.id}
                id={item.id}
                className="bg-white rounded-2xl border border-slate-200/90 shadow-sm hover:shadow-md transition-shadow p-6 flex flex-col justify-between scroll-mt-28"
              >
                <div className="space-y-4">
                  {/* Top Bar: Category badge & anchor link */}
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200/80">
                      <Icon className="w-3.5 h-3.5 text-sky-600" />
                      <span>{item.category}</span>
                    </span>

                    <button
                      type="button"
                      onClick={(e) => copyAnchor(item.id, e)}
                      title="Copy link to this definition"
                      className="text-slate-400 hover:text-slate-600 p-1.5 rounded-lg hover:bg-slate-50 transition-colors"
                      aria-label={`Copy link to ${item.term}`}
                    >
                      {isCopied ? (
                        <Check className="w-4 h-4 text-emerald-600" />
                      ) : (
                        <Link2 className="w-4 h-4" />
                      )}
                    </button>
                  </div>

                  {/* Term Heading & Short Definition */}
                  <div>
                    <h2 className="text-xl font-bold text-slate-900 tracking-tight">
                      {item.term}
                    </h2>
                    <p className="text-sm text-slate-600 mt-2 leading-relaxed">
                      {item.shortDefinition}
                    </p>
                  </div>

                  {/* Expandable Details (always rendered in SSR HTML; collapsed cleanly via CSS) */}
                  <div
                    id={detailId}
                    className={
                      isExpanded
                        ? "space-y-4 pt-3 border-t border-slate-100 text-xs leading-relaxed animate-in fade-in duration-150"
                        : "hidden"
                    }
                  >
                    <div>
                      <span className="font-bold text-slate-800 uppercase tracking-wider text-[11px] block mb-1">
                        In-Depth Explanation
                      </span>
                      <p className="text-slate-600">{item.detailedExplanation}</p>
                    </div>

                    <div className="p-3 rounded-xl bg-sky-50/70 border border-sky-100">
                      <span className="font-bold text-sky-900 uppercase tracking-wider text-[11px] block mb-1">
                        Why It Matters
                      </span>
                      <p className="text-sky-800">{item.whyItMatters}</p>
                    </div>

                    {item.practicalExample && (
                      <div className="space-y-1">
                        <span className="font-bold text-slate-800 uppercase tracking-wider text-[11px] block">
                          Practical Example
                        </span>
                        <div className="p-3 rounded-xl bg-slate-900 text-slate-200 font-mono text-[11px] overflow-x-auto">
                          <code>{item.practicalExample}</code>
                        </div>
                      </div>
                    )}

                    {/* Related Terms */}
                    {item.relatedTerms && item.relatedTerms.length > 0 && (
                      <div className="space-y-1.5 pt-1">
                        <span className="font-bold text-slate-500 uppercase tracking-wider text-[10px] block">
                          Related Terms:
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {item.relatedTerms.map((rt) => (
                            <button
                              key={rt}
                              type="button"
                              onClick={() => {
                                setSearchQuery(rt);
                                window.scrollTo({ top: 300, behavior: "smooth" });
                              }}
                              className="px-2 py-0.5 rounded-md bg-slate-100 hover:bg-slate-200 text-slate-700 text-[11px] font-medium transition-colors"
                            >
                              {rt}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </div>

                {/* Bottom Bar: Expand toggle & tool/guide actions */}
                <div className="pt-4 mt-4 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs">
                  <button
                    type="button"
                    aria-expanded={isExpanded}
                    aria-controls={detailId}
                    onClick={() => toggleExpand(item.id)}
                    className="inline-flex items-center gap-1 font-semibold text-slate-600 hover:text-slate-900"
                  >
                    <span>{isExpanded ? "Show less" : "Read full explanation"}</span>
                    {isExpanded ? (
                      <ChevronUp className="w-3.5 h-3.5" />
                    ) : (
                      <ChevronDown className="w-3.5 h-3.5" />
                    )}
                  </button>

                  <div className="flex flex-wrap items-center gap-3">
                    {termLinks.docUrl && (
                      <Link
                        href={termLinks.docUrl}
                        className="inline-flex items-center gap-1 font-semibold text-slate-600 hover:text-slate-900"
                      >
                        <BookOpen className="w-3 h-3 text-slate-500" />
                        <span>{termLinks.docLabel || "Docs"}</span>
                      </Link>
                    )}
                    {termLinks.blogUrl && (
                      <Link
                        href={termLinks.blogUrl}
                        className="inline-flex items-center gap-1 font-semibold text-slate-700 hover:text-sky-700"
                      >
                        <span>{termLinks.blogLabel || "Guide"}</span>
                      </Link>
                    )}
                    {termLinks.toolUrl && (
                      <Link
                        href={termLinks.toolUrl}
                        className="inline-flex items-center gap-1 font-bold text-sky-600 hover:text-sky-700 group"
                      >
                        <span>{termLinks.toolLabel || "Test in SiteSecura"}</span>
                        <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5" />
                      </Link>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        /* Empty Search / Filter State */
        <div className="text-center py-16 px-4 bg-white rounded-2xl border border-slate-200 shadow-sm space-y-4 max-w-xl mx-auto">
          <div className="w-12 h-12 rounded-xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto">
            <Search className="w-6 h-6" />
          </div>
          <h3 className="text-lg font-bold text-slate-900">No matching security terms found</h3>
          <p className="text-xs sm:text-sm text-slate-500 leading-relaxed">
            We couldn&apos;t find any terms matching &quot;{searchQuery}&quot;. Try checking for spelling errors, clearing your category filters, or browsing these popular topics:
          </p>
          <div className="flex flex-wrap justify-center gap-2 pt-2">
            {["CSP", "SSL", "DNS", "DMARC", "HSTS", "Cookies"].map((topic) => (
              <button
                key={topic}
                type="button"
                onClick={() => {
                  setSearchQuery(topic);
                  setSelectedCategory("All");
                  setSelectedLetter("All");
                }}
                className="px-3 py-1 rounded-lg bg-sky-50 text-sky-700 hover:bg-sky-100 text-xs font-semibold"
              >
                {topic}
              </button>
            ))}
          </div>
          <div className="pt-4">
            <button
              type="button"
              onClick={clearAllFilters}
              className="px-4 py-2 rounded-xl bg-slate-900 text-white text-xs font-bold hover:bg-slate-800"
            >
              Reset All Filters
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
