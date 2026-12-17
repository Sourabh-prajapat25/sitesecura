"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Edit3,
  ExternalLink,
  Loader2,
  Lock,
  MoreVertical,
  Play,
  Trash2,
} from "lucide-react";
import { isWebsiteMonitoringActive } from "@/lib/websites";
import type { Website } from "@/types";

export interface WebsiteActionMenuProps {
  site: Website;
  monitoringEntitled: boolean;
  canScan: boolean;
  canEdit: boolean;
  canDelete: boolean;
  scanningId: string | null;
  monitoringBusyId: string | null;
  onRunScan: (site: Website) => void;
  onToggleMonitoring: (site: Website) => void;
  onEditWebsite: (site: Website) => void;
  onRemoveWebsite: (site: Website) => void;
}

export function WebsiteActionMenu({
  site,
  monitoringEntitled,
  canScan,
  canEdit,
  canDelete,
  scanningId,
  monitoringBusyId,
  onRunScan,
  onToggleMonitoring,
  onEditWebsite,
  onRemoveWebsite,
}: WebsiteActionMenuProps) {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  const isScanning = scanningId === site.id;
  const isMonitoringBusy = monitoringBusyId === site.id;
  const monActive = isWebsiteMonitoringActive(site);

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
        aria-label={`Actions for ${site.normalized_domain}`}
        aria-expanded={open}
        aria-haspopup="menu"
        className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
      >
        {isScanning || isMonitoringBusy ? (
          <Loader2 className="w-4 h-4 animate-spin text-[var(--dashboard-cyan)]" aria-hidden="true" />
        ) : (
          <MoreVertical className="w-4 h-4" aria-hidden="true" />
        )}
      </button>

      {open && (
        <div
          role="menu"
          aria-label={`Website actions for ${site.normalized_domain}`}
          className="absolute right-0 mt-1.5 w-56 max-w-[calc(100vw-2rem)] z-40 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] shadow-[var(--dashboard-shadow)] p-1.5 space-y-0.5"
        >
          <Link
            href={`/dashboard/websites/${site.id}`}
            role="menuitem"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors"
          >
            <ExternalLink className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
            <span>View Details</span>
          </Link>

          <button
            type="button"
            role="menuitem"
            disabled={!canScan || isScanning}
            onClick={() => {
              setOpen(false);
              onRunScan(site);
            }}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] disabled:opacity-50 transition-colors cursor-pointer"
          >
            <Play className="w-3.5 h-3.5 text-[var(--dashboard-primary)]" aria-hidden="true" />
            <span>{isScanning ? "Queuing Scan..." : "Run Security Scan"}</span>
          </button>

          <button
            type="button"
            role="menuitem"
            disabled={isMonitoringBusy || (!canEdit && monitoringEntitled)}
            onClick={() => {
              setOpen(false);
              onToggleMonitoring(site);
            }}
            className="w-full flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] disabled:opacity-50 transition-colors cursor-pointer"
          >
            <span className="flex items-center gap-2.5">
              <Activity className="w-3.5 h-3.5 text-[var(--dashboard-success)]" aria-hidden="true" />
              <span>
                {!monitoringEntitled
                  ? "Configure Monitoring"
                  : monActive
                  ? "Pause Monitoring"
                  : "Enable Monitoring"}
              </span>
            </span>
            {!monitoringEntitled && (
              <Lock className="w-3 h-3 text-[var(--dashboard-warning)]" aria-hidden="true" />
            )}
          </button>

          <Link
            href="/dashboard/monitoring"
            role="menuitem"
            onClick={() => setOpen(false)}
            className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-secondary)] hover:bg-[var(--dashboard-card-hover)] hover:text-[var(--dashboard-text-primary)] transition-colors"
          >
            <Activity className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
            <span>Monitoring Schedule</span>
          </Link>

          <button
            type="button"
            role="menuitem"
            disabled={!canEdit}
            onClick={() => {
              setOpen(false);
              onEditWebsite(site);
            }}
            className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] disabled:opacity-50 transition-colors cursor-pointer"
          >
            <Edit3 className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
            <span>Edit Website Label</span>
          </button>

          {canDelete && (
            <div className="pt-1 mt-1 border-t border-[var(--dashboard-border-subtle)]">
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  setOpen(false);
                  onRemoveWebsite(site);
                }}
                className="w-full flex items-center gap-2.5 px-3 py-2 rounded-xl text-xs font-medium text-[var(--dashboard-critical)] hover:bg-[var(--dashboard-critical-bg)] transition-colors cursor-pointer"
              >
                <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                <span>Remove Website</span>
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
