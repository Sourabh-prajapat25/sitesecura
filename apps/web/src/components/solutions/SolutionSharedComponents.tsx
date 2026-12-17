import React from "react";
import Link from "next/link";
import {
  ChevronRight,
  Shield,
  ArrowRight,
  CheckCircle2,
  AlertTriangle,
  Info,
  HelpCircle,
  LucideIcon,
} from "lucide-react";

export { SolutionFaqAccordion } from "./SolutionFaqAccordion";
export type { FaqItem } from "./SolutionFaqAccordion";

// ============================================================================
// 1. Solution Breadcrumbs
// ============================================================================
export interface BreadcrumbItem {
  name: string;
  href: string;
}

export function SolutionBreadcrumb({ items }: { items: BreadcrumbItem[] }) {
  return (
    <nav aria-label="Breadcrumb" className="w-full border-b border-slate-200/80 bg-white/70 backdrop-blur-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-3">
        <ol className="flex items-center space-x-2 text-xs sm:text-sm text-slate-500">
          <li>
            <Link href="/" className="hover:text-sky-600 transition-colors font-medium">
              Home
            </Link>
          </li>
          {items.map((item, index) => {
            const isLast = index === items.length - 1;
            return (
              <li key={item.href} className="flex items-center space-x-2">
                <ChevronRight className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                {isLast ? (
                  <span className="text-slate-900 font-semibold truncate max-w-[200px] sm:max-w-none" aria-current="page">
                    {item.name}
                  </span>
                ) : (
                  <Link href={item.href} className="hover:text-sky-600 transition-colors font-medium">
                    {item.name}
                  </Link>
                )}
              </li>
            );
          })}
        </ol>
      </div>
    </nav>
  );
}

// ============================================================================
// 2. Solution Hero
// ============================================================================
export interface SolutionHeroProps {
  eyebrow: string;
  eyebrowIcon?: LucideIcon;
  heading: string;
  description: string;
  primaryCtaLabel: string;
  primaryCtaHref: string;
  secondaryCtaLabel?: string;
  secondaryCtaHref?: string;
  trustPills?: string[];
  children?: React.ReactNode;
}

export function SolutionHero({
  eyebrow,
  eyebrowIcon: EyebrowIcon = Shield,
  heading,
  description,
  primaryCtaLabel,
  primaryCtaHref,
  secondaryCtaLabel,
  secondaryCtaHref,
  trustPills = [
    "No credit card required",
    "Instant non-intrusive scan",
    "Zero code installation",
  ],
  children,
}: SolutionHeroProps) {
  return (
    <section className="relative pt-10 sm:pt-14 pb-12 sm:pb-16 overflow-hidden bg-gradient-to-b from-slate-50 via-sky-50/20 to-white border-b border-slate-200/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-3xl mx-auto space-y-5">
          {/* Eyebrow Badge */}
          <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-bold uppercase tracking-wider bg-sky-100/80 text-sky-800 border border-sky-200/90 shadow-sm">
            <EyebrowIcon className="w-3.5 h-3.5 text-sky-600" />
            <span>{eyebrow}</span>
          </div>

          {/* Main H1 */}
          <h1 className="text-3xl sm:text-4xl md:text-5xl font-extrabold text-slate-900 tracking-tight leading-tight">
            {heading}
          </h1>

          {/* Subheading / Description */}
          <p className="text-base sm:text-lg text-slate-600 leading-relaxed max-w-2xl mx-auto">
            {description}
          </p>

          {/* CTAs */}
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
            <Link
              href={primaryCtaHref}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm sm:text-base text-white bg-sky-600 hover:bg-sky-500 active:bg-sky-700 shadow-md shadow-sky-600/20 transition-all focus:outline-none focus:ring-2 focus:ring-sky-500 focus:ring-offset-2"
            >
              <span>{primaryCtaLabel}</span>
              <ArrowRight className="w-4 h-4" />
            </Link>

            {secondaryCtaLabel && secondaryCtaHref && (
              <Link
                href={secondaryCtaHref}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm sm:text-base text-slate-700 bg-white hover:bg-slate-50 hover:text-slate-900 border border-slate-200 shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-slate-300"
              >
                <span>{secondaryCtaLabel}</span>
              </Link>
            )}
          </div>

          {/* Trust Indicators */}
          {trustPills && trustPills.length > 0 && (
            <div className="pt-3 flex flex-wrap items-center justify-center gap-y-2 gap-x-4 text-xs font-medium text-slate-500">
              {trustPills.map((pill, idx) => (
                <span key={idx} className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-500 shrink-0" />
                  <span>{pill}</span>
                </span>
              ))}
            </div>
          )}
        </div>

        {/* Visual Slot */}
        {children && <div className="mt-10 sm:mt-12">{children}</div>}
      </div>
    </section>
  );
}

// ============================================================================
// 3. Problem / Challenge Section
// ============================================================================
export interface ProblemCardItem {
  title: string;
  description: string;
  icon?: LucideIcon;
}

export function SolutionProblemSection({
  eyebrow = "THE CHALLENGE",
  heading,
  description,
  problems,
}: {
  eyebrow?: string;
  heading: string;
  description: string;
  problems: ProblemCardItem[];
}) {
  return (
    <section className="py-14 sm:py-20 bg-white border-b border-slate-200/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto space-y-3 mb-10 sm:mb-14">
          <p className="text-xs font-bold uppercase tracking-wider text-rose-600 bg-rose-50 border border-rose-200/70 inline-block px-3 py-1 rounded-full">
            {eyebrow}
          </p>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {heading}
          </h2>
          <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
            {description}
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {problems.map((prob, idx) => {
            const Icon = prob.icon || AlertTriangle;
            return (
              <div
                key={idx}
                className="p-6 rounded-2xl bg-slate-50/80 border border-slate-200/80 hover:border-slate-300 shadow-sm hover:shadow transition-all space-y-3"
              >
                <div className="w-10 h-10 rounded-xl bg-rose-100/80 text-rose-600 flex items-center justify-center border border-rose-200/60">
                  <Icon className="w-5 h-5" />
                </div>
                <h3 className="text-base sm:text-lg font-bold text-slate-900">
                  {prob.title}
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  {prob.description}
                </p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

// ============================================================================
// 4. Feature / Capability Grid
// ============================================================================
export interface CapabilityItem {
  title: string;
  description: string;
  badge?: string;
  icon?: LucideIcon;
}

export function SolutionCapabilityGrid({
  eyebrow = "VERIFIED CAPABILITIES",
  heading,
  description,
  capabilities,
}: {
  eyebrow?: string;
  heading: string;
  description: string;
  capabilities: CapabilityItem[];
}) {
  return (
    <section className="py-14 sm:py-20 bg-[#F7F9FC] border-b border-slate-200/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto space-y-3 mb-10 sm:mb-14">
          <p className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100/70 border border-sky-200/80 inline-block px-3 py-1 rounded-full">
            {eyebrow}
          </p>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {heading}
          </h2>
          <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
            {description}
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {capabilities.map((cap, idx) => {
            const Icon = cap.icon || CheckCircle2;
            return (
              <div
                key={idx}
                className="p-6 rounded-2xl bg-white border border-slate-200/90 hover:border-sky-300 shadow-sm hover:shadow-md transition-all flex flex-col justify-between space-y-4"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="w-10 h-10 rounded-xl bg-sky-100 text-sky-600 flex items-center justify-center border border-sky-200/80">
                      <Icon className="w-5 h-5" />
                    </div>
                    {cap.badge && (
                      <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-200">
                        {cap.badge}
                      </span>
                    )}
                  </div>
                  <h3 className="text-base sm:text-lg font-bold text-slate-900">
                    {cap.title}
                  </h3>
                  <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                    {cap.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

// ============================================================================
// 5. Workflow / How It Works
// ============================================================================
export interface WorkflowStep {
  step: number;
  title: string;
  description: string;
}

export function SolutionWorkflow({
  eyebrow = "HOW IT WORKS",
  heading,
  description,
  steps,
}: {
  eyebrow?: string;
  heading: string;
  description: string;
  steps: WorkflowStep[];
}) {
  return (
    <section className="py-14 sm:py-20 bg-white border-b border-slate-200/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto space-y-3 mb-10 sm:mb-14">
          <p className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-100/70 border border-sky-200/80 inline-block px-3 py-1 rounded-full">
            {eyebrow}
          </p>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {heading}
          </h2>
          <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
            {description}
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 relative">
          {steps.map((st, idx) => (
            <div
              key={st.step}
              className="p-6 rounded-2xl bg-slate-50/80 border border-slate-200/80 flex flex-col justify-between space-y-4"
            >
              <div className="space-y-3">
                <span className="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-sky-600 text-white font-extrabold text-sm shadow-sm">
                  {st.step}
                </span>
                <h3 className="text-base font-bold text-slate-900">
                  {st.title}
                </h3>
                <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                  {st.description}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}

// ============================================================================
// 6. Audience / Who Benefits
// ============================================================================
export function SolutionAudienceSection({
  eyebrow = "WHO SHOULD USE IT",
  heading,
  description,
  audiences,
}: {
  eyebrow?: string;
  heading: string;
  description: string;
  audiences: { title: string; description: string; icon?: LucideIcon }[];
}) {
  return (
    <section className="py-14 sm:py-20 bg-[#F7F9FC] border-b border-slate-200/70">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center max-w-2xl mx-auto space-y-3 mb-10 sm:mb-14">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-600 bg-slate-200/70 inline-block px-3 py-1 rounded-full">
            {eyebrow}
          </p>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {heading}
          </h2>
          <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
            {description}
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {audiences.map((aud, idx) => {
            const Icon = aud.icon || CheckCircle2;
            return (
              <div
                key={idx}
                className="p-5 rounded-xl bg-white border border-slate-200/80 shadow-sm space-y-2 flex items-start gap-3.5"
              >
                <div className="w-8 h-8 rounded-lg bg-sky-100 text-sky-600 flex items-center justify-center shrink-0 mt-0.5">
                  <Icon className="w-4 h-4" />
                </div>
                <div>
                  <h3 className="text-sm sm:text-base font-bold text-slate-900">
                    {aud.title}
                  </h3>
                  <p className="text-xs text-slate-600 leading-relaxed mt-0.5">
                    {aud.description}
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}

// ============================================================================
// 7. Solution Related Resources Strip (Tools, Features & Educational Guides)
// ============================================================================
export interface SolutionResourceLink {
  category: "Tool" | "Feature" | "Documentation" | "Guide";
  title: string;
  description: string;
  href: string;
}

export function SolutionRelatedResources({
  heading = "Helpful Tools, Features & Documentation",
  description,
  items,
}: {
  heading?: string;
  description?: string;
  items: SolutionResourceLink[];
}) {
  if (!items || items.length === 0) return null;

  return (
    <section className="py-12 sm:py-16 bg-white border-b border-slate-200/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        <div className="max-w-2xl space-y-2">
          <span className="text-xs font-bold uppercase tracking-wider text-sky-700 bg-sky-50 border border-sky-200/80 px-3 py-1 rounded-full inline-block">
            Related Resources
          </span>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
            {heading}
          </h2>
          {description && (
            <p className="text-sm text-slate-600 leading-relaxed">{description}</p>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {items.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="group p-5 rounded-2xl bg-[#F7F9FC] border border-slate-200/90 hover:border-sky-400 hover:bg-white shadow-2xs hover:shadow-sm transition-all flex flex-col justify-between space-y-3"
            >
              <div className="space-y-2">
                <span className="text-[10px] font-bold uppercase tracking-wider text-sky-700 bg-sky-100/80 px-2 py-0.5 rounded">
                  {item.category}
                </span>
                <h3 className="text-sm sm:text-base font-bold text-slate-900 group-hover:text-sky-600 transition-colors pt-1">
                  {item.title}
                </h3>
                <p className="text-xs text-slate-600 leading-relaxed">
                  {item.description}
                </p>
              </div>
              <div className="flex items-center gap-1.5 text-xs font-bold text-sky-600 group-hover:text-sky-700 pt-2 border-t border-slate-200/70">
                <span>Explore {item.category.toLowerCase()}</span>
                <ArrowRight className="w-3.5 h-3.5 group-hover:translate-x-0.5 transition-transform" />
              </div>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}

// ============================================================================
// 8. Solution Final CTA
// ============================================================================
export function SolutionFinalCta({
  heading,
  description,
  buttonLabel,
  buttonHref,
  secondaryLabel,
  secondaryHref,
}: {
  heading: string;
  description: string;
  buttonLabel: string;
  buttonHref: string;
  secondaryLabel?: string;
  secondaryHref?: string;
}) {
  return (
    <section className="py-16 sm:py-20 bg-slate-900 text-white relative overflow-hidden">
      {/* Background glow effects */}
      <div className="absolute -left-20 -top-20 w-80 h-80 bg-sky-500/10 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -right-20 -bottom-20 w-80 h-80 bg-cyan-500/10 rounded-full blur-3xl pointer-events-none" />

      <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-6 relative z-10">
        <h2 className="text-2xl sm:text-3xl md:text-4xl font-extrabold tracking-tight">
          {heading}
        </h2>
        <p className="text-sm sm:text-base text-slate-300 max-w-2xl mx-auto leading-relaxed">
          {description}
        </p>

        <div className="pt-2 flex flex-col sm:flex-row items-center justify-center gap-3">
          <Link
            href={buttonHref}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl font-bold text-sm sm:text-base text-white bg-sky-600 hover:bg-sky-500 active:bg-sky-700 shadow-lg shadow-sky-600/30 transition-all focus:outline-none focus:ring-2 focus:ring-sky-400 focus:ring-offset-2 focus:ring-offset-slate-900"
          >
            <span>{buttonLabel}</span>
            <ArrowRight className="w-4 h-4" />
          </Link>

          {secondaryLabel && secondaryHref && (
            <Link
              href={secondaryHref}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl font-bold text-sm sm:text-base text-slate-200 bg-slate-800/80 hover:bg-slate-800 hover:text-white border border-slate-700 shadow-sm transition-all focus:outline-none focus:ring-2 focus:ring-slate-500"
            >
              <span>{secondaryLabel}</span>
            </Link>
          )}
        </div>
      </div>
    </section>
  );
}
