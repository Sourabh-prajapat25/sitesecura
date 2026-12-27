"use client";

import React, { useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Globe, Loader2, Plus } from "lucide-react";

export interface DashboardOverviewHeaderProps {
  onAddDomain: (domain: string) => Promise<boolean>;
  addingDomain: boolean;
  quickInputRef?: React.RefObject<HTMLInputElement>;
}

export function DashboardOverviewHeader({
  onAddDomain,
  addingDomain,
  quickInputRef,
}: DashboardOverviewHeaderProps) {
  const localInputRef = useRef<HTMLInputElement>(null);
  const inputRef = quickInputRef ?? localInputRef;
  const [domainInput, setDomainInput] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = domainInput.trim();
    if (!trimmed) {
      setValidationError("Enter a domain name (e.g. app.com) to add and scan.");
      inputRef.current?.focus();
      return;
    }
    if (trimmed.length < 3 || !trimmed.includes(".")) {
      setValidationError("Please enter a valid domain name (e.g. example.com).");
      inputRef.current?.focus();
      return;
    }

    setValidationError(null);
    const ok = await onAddDomain(trimmed);
    if (ok) {
      setDomainInput("");
    }
  };

  return (
    <section
      aria-labelledby="overview-heading"
      className="flex flex-col xl:flex-row xl:items-center justify-between gap-4 pb-1"
    >
      <div className="space-y-1 min-w-0">
        <h1
          id="overview-heading"
          className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
        >
          Security Overview
        </h1>
        <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
          Live posture metrics and continuous monitoring status across your registered web properties.
        </p>
      </div>

      {/* Add Domain (quick register + scan) & Add Website (full portfolio workflow) */}
      <div className="flex flex-col items-stretch sm:items-end gap-1.5 w-full xl:w-auto">
        <form
          onSubmit={handleSubmit}
          noValidate
          className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5 w-full xl:w-auto"
        >
          <div
            data-tour="add-domain"
            className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 flex-1 sm:flex-initial"
          >
            <div className="relative flex-1 sm:flex-initial">
              <Globe
                className="w-4 h-4 text-[var(--dashboard-text-muted)] absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none"
                aria-hidden="true"
              />
              <input
                ref={inputRef}
                type="text"
                value={domainInput}
                onChange={(e) => {
                  setDomainInput(e.target.value);
                  if (validationError) setValidationError(null);
                }}
                placeholder="Add domain (e.g. app.com)"
                aria-label="Domain to register and scan"
                aria-invalid={Boolean(validationError)}
                disabled={addingDomain}
                className="w-full sm:w-56 h-10 pl-9 pr-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] outline-none focus:border-[var(--dashboard-primary)] focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] disabled:opacity-60 transition-colors"
              />
            </div>

            <button
              type="submit"
              disabled={addingDomain}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 min-h-[40px] h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-sm font-semibold shadow-xs transition-colors disabled:opacity-60 cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] shrink-0"
            >
              {addingDomain ? (
                <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
              ) : (
                <Plus className="w-4 h-4" aria-hidden="true" />
              )}
              <span>{addingDomain ? "Adding..." : "Add Domain"}</span>
            </button>
          </div>

          <Link
            href="/dashboard/websites"
            data-tour="add-website"
            className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] hover:border-[var(--dashboard-border-strong)] text-sm font-semibold text-[var(--dashboard-text-primary)] transition-colors outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)] shrink-0"
          >
            <span>Add Website</span>
            <ArrowRight className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
          </Link>
        </form>

        {validationError && (
          <p role="alert" className="text-xs text-[var(--dashboard-critical)] sm:text-right">
            {validationError}
          </p>
        )}
      </div>
    </section>
  );
}
