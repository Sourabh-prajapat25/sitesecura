import React from "react";

interface TechnicalSpecItem {
  label: string;
  value: string;
}

interface FeatureTechnicalSpecsProps {
  specs: TechnicalSpecItem[];
}

export function FeatureTechnicalSpecs({ specs }: FeatureTechnicalSpecsProps) {
  return (
    <section className="py-14 bg-slate-950 border-b border-slate-800 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        <div className="max-w-3xl mx-auto text-center space-y-2">
          <span className="text-xs font-mono uppercase tracking-wider text-slate-500 font-semibold">
            System Specifications
          </span>
          <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
            Technical Architecture &amp; Execution Standards
          </h2>
        </div>

        <div className="max-w-4xl mx-auto bg-slate-900/60 border border-slate-800 rounded-2xl p-6 sm:p-8">
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-y-4 gap-x-8">
            {specs.map((spec, idx) => (
              <div key={idx} className="border-b border-slate-800/80 pb-3">
                <dt className="text-xs font-mono uppercase text-slate-400">
                  {spec.label}
                </dt>
                <dd className="text-sm font-semibold text-slate-100 mt-0.5">
                  {spec.value}
                </dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}
