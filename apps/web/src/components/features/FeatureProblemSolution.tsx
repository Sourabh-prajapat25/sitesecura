import React from "react";
import { AlertCircle, CheckCircle2 } from "lucide-react";

interface ProblemSolutionData {
  title: string;
  description: string;
  points: { title: string; text: string }[];
}

interface FeatureProblemSolutionProps {
  problem: ProblemSolutionData;
  solution: ProblemSolutionData;
}

export function FeatureProblemSolution({
  problem,
  solution,
}: FeatureProblemSolutionProps) {
  return (
    <section className="py-16 sm:py-20 bg-slate-950 border-b border-slate-800 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 lg:gap-12">
          {/* Problem Card */}
          <div className="bg-slate-900/40 border border-rose-950/40 rounded-2xl p-6 sm:p-8 space-y-6">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-rose-500/10 border border-rose-500/20 text-rose-400 text-xs font-semibold tracking-wide uppercase">
                <AlertCircle className="w-3.5 h-3.5" />
                <span>The Challenge</span>
              </div>
              <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
                {problem.title}
              </h2>
              <p className="text-sm text-slate-400 leading-relaxed">
                {problem.description}
              </p>
            </div>

            <div className="space-y-4 pt-2">
              {problem.points.map((pt, idx) => (
                <div key={idx} className="flex items-start gap-3">
                  <div className="w-5 h-5 rounded-full bg-rose-500/10 text-rose-400 flex items-center justify-center shrink-0 mt-0.5 border border-rose-500/20 text-xs font-bold">
                    ✕
                  </div>
                  <div className="space-y-1">
                    <h3 className="text-sm font-semibold text-slate-200">
                      {pt.title}
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      {pt.text}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Solution Card */}
          <div className="bg-slate-900/60 border border-sky-950/50 rounded-2xl p-6 sm:p-8 space-y-6">
            <div className="space-y-3">
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-sky-500/10 border border-sky-500/20 text-sky-400 text-xs font-semibold tracking-wide uppercase">
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>The Solution</span>
              </div>
              <h2 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
                {solution.title}
              </h2>
              <p className="text-sm text-slate-400 leading-relaxed">
                {solution.description}
              </p>
            </div>

            <div className="space-y-4 pt-2">
              {solution.points.map((pt, idx) => (
                <div key={idx} className="flex items-start gap-3">
                  <div className="w-5 h-5 rounded-full bg-emerald-500/10 text-emerald-400 flex items-center justify-center shrink-0 mt-0.5 border border-emerald-500/20 text-xs font-bold">
                    ✓
                  </div>
                  <div className="space-y-1">
                    <h3 className="text-sm font-semibold text-white">
                      {pt.title}
                    </h3>
                    <p className="text-xs text-slate-400 leading-relaxed">
                      {pt.text}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
