import React from "react";
import { FeatureStep } from "@/data/featuresData";

interface FeatureHowItWorksProps {
  steps: FeatureStep[];
  headline?: string;
  subheadline?: string;
}

export function FeatureHowItWorks({
  steps,
  headline = "How It Works",
  subheadline = "A streamlined, automated workflow designed to protect your web perimeter effortlessly.",
}: FeatureHowItWorksProps) {
  return (
    <section className="py-16 sm:py-20 bg-slate-900 border-b border-slate-800 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl mx-auto text-center space-y-3">
          <span className="text-xs font-mono uppercase tracking-wider text-sky-400 font-semibold">
            Step-by-Step Architecture
          </span>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
            {headline}
          </h2>
          <p className="text-sm sm:text-base text-slate-400">{subheadline}</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 relative">
          {steps.map((step, idx) => (
            <div
              key={idx}
              className="bg-slate-950/70 border border-slate-800 hover:border-slate-700 rounded-2xl p-6 relative flex flex-col justify-between transition-all hover:-translate-y-1 group"
            >
              <div className="space-y-4">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-sky-500/20 to-cyan-500/20 border border-sky-500/30 flex items-center justify-center text-sky-400 font-extrabold text-base group-hover:scale-105 transition-transform">
                  {step.stepNumber}
                </div>
                <h3 className="text-lg font-bold text-white leading-snug">
                  {step.title}
                </h3>
                <p className="text-xs text-slate-400 leading-relaxed">
                  {step.description}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
