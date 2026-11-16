import React from "react";
import {
  Shield,
  Activity,
  Bell,
  Clock,
  GitCompare,
  FileText,
  BadgeCheck,
  Palette,
  Sparkles,
  MailCheck,
  UploadCloud,
  DownloadCloud,
  FolderKanban,
  Headphones,
  CheckCircle2,
  AlertTriangle,
  Lock,
  Zap,
} from "lucide-react";
import { FeatureBenefit } from "@/data/featuresData";

interface FeatureBenefitsProps {
  benefits: FeatureBenefit[];
  headline?: string;
  subheadline?: string;
}

const ICON_MAP: Record<string, React.ElementType> = {
  Shield,
  Activity,
  Bell,
  Clock,
  GitCompare,
  FileText,
  BadgeCheck,
  Palette,
  Sparkles,
  MailCheck,
  UploadCloud,
  DownloadCloud,
  FolderKanban,
  Headphones,
  CheckCircle2,
  AlertTriangle,
  Lock,
  Zap,
};

export function FeatureBenefits({
  benefits,
  headline = "Key Capabilities & Core Benefits",
  subheadline = "Engineered to deliver continuous security confidence and actionable engineering clarity.",
}: FeatureBenefitsProps) {
  return (
    <section className="py-16 sm:py-20 bg-slate-950 border-b border-slate-800 text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl mx-auto text-center space-y-3">
          <span className="text-xs font-mono uppercase tracking-wider text-cyan-400 font-semibold">
            Defensive Advantages
          </span>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
            {headline}
          </h2>
          <p className="text-sm sm:text-base text-slate-400">{subheadline}</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
          {benefits.map((benefit, idx) => {
            const Icon = ICON_MAP[benefit.iconName] || Shield;
            return (
              <div
                key={idx}
                className="bg-slate-900/60 border border-slate-800 hover:border-slate-700 rounded-2xl p-6 transition-all hover:bg-slate-900/90 group"
              >
                <div className="w-12 h-12 rounded-xl bg-sky-500/10 border border-sky-500/20 text-sky-400 flex items-center justify-center mb-5 group-hover:bg-sky-500/20 group-hover:text-cyan-300 transition-colors">
                  <Icon className="w-6 h-6" />
                </div>
                <h3 className="text-base font-bold text-white mb-2 leading-snug">
                  {benefit.title}
                </h3>
                <p className="text-xs text-slate-400 leading-relaxed">
                  {benefit.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
