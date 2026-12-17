"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Calendar,
  ExternalLink,
  FileText,
  Loader2,
  MoreVertical,
  PauseCircle,
  Play,
} from "lucide-react";
import { getWebsiteMonitoringState } from "@/lib/monitoring";
import type { Website } from "@/types";

export interface MonitoringActionMenuProps {
  site: Website;
  monitoringAllowed: boolean;
  canMutate: boolean;
  busy: boolean;
  onEnable: (site: Website) => void;
  onPause: (site: Website) => void;
  onResume: (site: Website) => void;
  onConfigureFrequency: (site: Website) => void;
}

export function MonitoringActionMenu({
  site,
  monitoringAllowed,
  canMutate,
  busy,
  onEnable,
  onPause,
  onResume,
  onConfigureFrequency,
}: MonitoringActionMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  const state = getWebsiteMonitoringState(site);

  useEffect(() => {
    if (!open) return;

    const handlePointerDown = (e: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        setOpen(false);
        buttonRef.current?.focus();
      }
    };

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  return (
    <div ref={containerRef} className="relative inline-block text-left">
      <button
        ref={buttonRef}
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={`Monitoring actions for ${site.normalized_domain}`}
        aria-expanded={open}
        aria-haspopup="menu"
        className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
      >
        {busy ? (
          <Loader2 className="w-4 h-4 animate-spin text-[var(--dashboard-cyan)]" aria-hidden="true" />
        ) : (
          <MoreVertical className="w-4 h-4" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div
          role="menu"
          aria-label={`Actions for ${site.normalized_domain}`}
          className="absolute right-0 mt-1.5 w-56 max-w-[calc(100vw-2rem)] z-40 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)] p-1.5 space-y-0.5"
        >
          <Link
            href={`/dashboard/websites/${site.id}`}
            role="menuitem"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
            <span>View Website</span>
          </Link>

          {site.last_scan_id && (
            <Link
              href={`/scan/${site.last_scan_id}`}
              role="menuitem"
              onClick={() => setOpen(false)}
              className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors"
            >
              <FileText className="w-3.5 h-3.5 text-[var(--dashboard-info)]" aria-hidden="true" />
              <span>View Latest Report</span>
            </Link>
          )}

          {monitoringAllowed && canMutate && (
            <div className="pt-1 mt-1 border-t border-[var(--dashboard-border-subtle)] space-y-0.5">
              {state === "not_enrolled" ? (
                <button
                  type="button"
                  role="menuitem"
                  disabled={busy}
                  onClick={() => {
                    setOpen(false);
                    onEnable(site);
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-success)] hover:bg-[var(--dashboard-success-bg)] transition-colors cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Enable Monitoring</span>
                </button>
              ) : state === "paused" ? (
                <button
                  type="button"
                  role="menuitem"
                  disabled={busy}
                  onClick={() => {
                    setOpen(false);
                    onResume(site);
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-success)] hover:bg-[var(--dashboard-success-bg)] transition-colors cursor-pointer"
                >
                  <Play className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Resume Monitoring</span>
                </button>
              ) : (
                <>
                  <button
                    type="button"
                    role="menuitem"
                    disabled={busy}
                    onClick={() => {
                      setOpen(false);
                      onConfigureFrequency(site);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
                  >
                    <Calendar className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                    <span>Configure Frequency</span>
                  </button>

                  <button
                    type="button"
                    role="menuitem"
                    disabled={busy}
                    onClick={() => {
                      setOpen(false);
                      onPause(site);
                    }}
                    className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-warning)] hover:bg-[var(--dashboard-warning-bg)] transition-colors cursor-pointer"
                  >
                    <PauseCircle className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>Pause Monitoring</span>
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
