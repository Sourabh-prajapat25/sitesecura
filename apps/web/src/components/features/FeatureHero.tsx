"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, Check, Sparkles, Activity, ChevronRight } from "lucide-react";
import { FeatureItem } from "@/data/featuresData";
import { FeatureDashboardPreview } from "./FeatureDashboardPreview";

interface FeatureHeroProps {
  feature: FeatureItem;
}

export function FeatureHero({ feature }: FeatureHeroProps) {
  const getPrimaryCta = () => {
    if (feature.planAvailability.recommendedPlan === "agency") {
      return {
        label: "Upgrade to Agency",
        href: "/pricing",
      };
    }
    if (feature.planAvailability.recommendedPlan === "pro") {
      return {
        label: "Get Started with Pro",
        href: "/pricing",
      };
    }
    return {
      label: "Start Free Monitoring",
      href: "/pricing",
    };
  };

  const primaryCta = getPrimaryCta();

  return (
    <section className="relative pt-24 pb-16 lg:pt-32 lg:pb-24 overflow-hidden bg-gradient-to-b from-slate-950 via-slate-900 to-slate-950 text-white border-b border-slate-800">
      {/* Background glow effects */}
      <div className="absolute top-1/4 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[350px] bg-sky-500/10 blur-[120px] rounded-full pointer-events-none" />
      <div className="absolute top-1/3 right-10 w-[300px] h-[300px] bg-cyan-500/10 blur-[100px] rounded-full pointer-events-none" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        {/* Breadcrumb Navigation */}
        <nav aria-label="Breadcrumb" className="mb-8">
          <ol className="flex items-center space-x-2 text-xs text-slate-400">
            <li className="flex items-center space-x-2">
              <Link href="/" className="hover:text-slate-200 transition-colors">
                Home
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-500 shrink-0" aria-hidden="true" />
            </li>
            <li className="flex items-center space-x-2">
              <Link href="/features" className="hover:text-slate-200 transition-colors">
                Features
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-500 shrink-0" aria-hidden="true" />
            </li>
            <li className="text-sky-400 font-medium truncate max-w-[200px] sm:max-w-none" aria-current="page">
              {feature.name}
            </li>
          </ol>
        </nav>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
          {/* Left Column: Headlines & CTAs */}
          <div className="lg:col-span-7 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-sky-500/10 border border-sky-500/20 text-sky-400 text-xs font-semibold tracking-wide uppercase">
              <Sparkles className="w-3.5 h-3.5" />
              <span>{feature.eyebrow}</span>
            </div>

            <h1 className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-white tracking-tight leading-[1.15]">
              {feature.headline}
            </h1>

            <p className="text-lg text-slate-300 font-normal leading-relaxed">
              {feature.summary}
            </p>

            {/* CTAs */}
            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-4 pt-2">
              <Link
                href={primaryCta.href}
                className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm bg-gradient-to-r from-sky-500 to-cyan-500 hover:from-sky-400 hover:to-cyan-400 text-white shadow-lg shadow-sky-500/25 transition-all transform hover:-translate-y-0.5 active:translate-y-0 text-center"
              >
                <span>{primaryCta.label}</span>
                <ArrowRight className="w-4 h-4" />
              </Link>

              {feature.relatedToolRoute ? (
                <Link
                  href={feature.relatedToolRoute}
                  className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm bg-slate-800/80 hover:bg-slate-700/80 text-slate-200 border border-slate-700 transition-all text-center"
                >
                  <span>Try {feature.relatedToolName || "Free Tool"}</span>
                </Link>
              ) : (
                <Link
                  href="/pricing"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-semibold text-sm bg-slate-800/80 hover:bg-slate-700/80 text-slate-200 border border-slate-700 transition-all text-center"
                >
                  <span>Compare All Plans</span>
                </Link>
              )}
            </div>

            {/* Trust Signals */}
            <div className="grid grid-cols-3 gap-4 pt-6 border-t border-slate-800/80 text-xs text-slate-400">
              <div className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>100% Passive &amp; Safe</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Zero Server Agents</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                <span>Deterministic Scoring</span>
              </div>
            </div>
          </div>

          {/* Right Column: Visual Mockup */}
          <div className="lg:col-span-5">
            <FeatureDashboardPreview featureId={feature.id} />
          </div>
        </div>
      </div>
    </section>
  );
}
