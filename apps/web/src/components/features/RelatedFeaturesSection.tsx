import React from "react";
import Link from "next/link";
import { ArrowRight, Shield } from "lucide-react";
import { FEATURES_DATA, FEATURE_RELATED_RESOURCES } from "@/data/featuresData";

interface RelatedFeaturesSectionProps {
  relatedSlugs: string[];
  currentSlug?: string;
}

export function RelatedFeaturesSection({ relatedSlugs, currentSlug }: RelatedFeaturesSectionProps) {
  const relatedFeatures = relatedSlugs
    .map((slug) => FEATURES_DATA[slug])
    .filter(Boolean);
  const crossResources = currentSlug ? FEATURE_RELATED_RESOURCES[currentSlug] || [] : [];

  if (relatedFeatures.length === 0 && crossResources.length === 0) return null;

  return (
    <section className="py-16 bg-slate-950 border-b border-slate-800 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        {relatedFeatures.length > 0 && (
          <div className="space-y-10">
            <div className="max-w-3xl mx-auto text-center space-y-2">
              <span className="text-xs font-mono uppercase tracking-wider text-sky-400 font-semibold">
                Explore More Capabilities
              </span>
              <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
                Related Platform Features
              </h2>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {relatedFeatures.map((feat) => (
                <Link
                  key={feat.slug}
                  href={feat.route}
                  className="bg-slate-900/60 border border-slate-800 hover:border-sky-500/40 rounded-2xl p-6 transition-all hover:-translate-y-1 group flex flex-col justify-between space-y-4"
                >
                  <div className="space-y-3">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-slate-500 block">
                      {feat.category}
                    </span>
                    <h3 className="text-base font-bold text-white group-hover:text-sky-300 transition-colors">
                      {feat.name}
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed line-clamp-3">
                      {feat.tagline}
                    </p>
                  </div>

                  <div className="flex items-center text-xs font-semibold text-sky-400 group-hover:text-cyan-300 gap-1.5 pt-2 border-t border-slate-800/80">
                    <span>Explore {feat.name}</span>
                    <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-1 transition-transform" />
                  </div>
                </Link>
              ))}
            </div>
          </div>
        )}

        {crossResources.length > 0 && (
          <div className="space-y-6 pt-4 border-t border-slate-800/80">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-white tracking-tight">
                Related Documentation, Guides &amp; Solutions
              </h2>
              <Link
                href="/docs"
                className="text-xs font-semibold text-sky-400 hover:text-sky-300 inline-flex items-center gap-1"
              >
                <span>Browse all documentation</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
              {crossResources.map((res) => (
                <Link
                  key={res.href}
                  href={res.href}
                  className="bg-slate-900/40 border border-slate-800 hover:border-sky-500/40 rounded-2xl p-5 transition-colors group flex flex-col justify-between space-y-3"
                >
                  <div className="space-y-2">
                    <span className="text-[10px] font-mono uppercase tracking-wider text-sky-400 block">
                      {res.categoryLabel}
                    </span>
                    <h3 className="text-sm font-bold text-white group-hover:text-sky-300 transition-colors">
                      {res.title}
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      {res.description}
                    </p>
                  </div>
                  <div className="flex items-center text-xs font-semibold text-sky-400 group-hover:text-cyan-300 gap-1.5 pt-2 border-t border-slate-800/70">
                    <span>Open resource</span>
                    <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
                  </div>
                </Link>
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
