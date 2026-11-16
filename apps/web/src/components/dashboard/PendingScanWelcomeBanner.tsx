"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck, Plus, X, ArrowRight, Loader2, AlertCircle } from "lucide-react";
import { api } from "@/lib/api";
import { useToast } from "@/components/ui/Toast";
import { getPendingScan, clearPendingScan, sanitizeDomain, PendingScanContext } from "@/lib/scanContext";
import { Website } from "@/types";

interface PendingScanWelcomeBannerProps {
  websites: Website[];
  onWebsiteAdded: () => void;
  onUpgradeClick?: () => void;
}

export function PendingScanWelcomeBanner({
  websites,
  onWebsiteAdded,
  onUpgradeClick,
}: PendingScanWelcomeBannerProps) {
  const router = useRouter();
  const { toast } = useToast();
  const [pending, setPending] = useState<PendingScanContext | null>(null);
  const [adding, setAdding] = useState(false);
  const [dismissed, setDismissed] = useState(false);

  useEffect(() => {
    // Check URL search parameter or storage context
    if (typeof window !== "undefined") {
      const urlParams = new URLSearchParams(window.location.search);
      const urlDomain = urlParams.get("domain");
      const urlScanId = urlParams.get("scan_id");

      const cleanUrlDomain = sanitizeDomain(urlDomain);
      if (cleanUrlDomain) {
        setPending({
          domain: cleanUrlDomain,
          scanId: urlScanId || undefined,
          timestamp: Date.now(),
        });
        return;
      }

      const stored = getPendingScan();
      if (stored) {
        setPending(stored);
      }
    }
  }, []);

  if (!pending || dismissed) {
    return null;
  }

  // Check if website is already in the user's dashboard
  const cleanPendingDomain = sanitizeDomain(pending.domain);
  if (!cleanPendingDomain) {
    clearPendingScan();
    return null;
  }

  const existingSite = websites.find(
    (w) =>
      w.normalized_domain?.toLowerCase() === cleanPendingDomain ||
      w.domain?.toLowerCase() === cleanPendingDomain
  );

  const handleDismiss = () => {
    setDismissed(true);
    clearPendingScan();
  };

  const handleAddWebsite = async () => {
    setAdding(true);
    try {
      // 1. Create website on backend
      const site = await api.createWebsite({
        domain: cleanPendingDomain,
        name: cleanPendingDomain,
      });

      // 2. Trigger initial authenticated scan
      try {
        await api.triggerWebsiteScan(site.id);
      } catch (scanErr) {
        console.warn("Background scan trigger note:", scanErr);
      }

      // 3. Clear pending storage
      clearPendingScan();
      setDismissed(true);

      toast.success(
        "Website Added to Dashboard",
        `${site.domain || cleanPendingDomain} has been successfully registered for security analysis.`
      );

      onWebsiteAdded();

      // Navigate to website detail
      if (site.id) {
        router.push(`/dashboard/websites/${site.id}`);
      }
    } catch (err: any) {
      const msg = err.message || "";
      if (msg.toLowerCase().includes("quota") || msg.toLowerCase().includes("limit")) {
        toast.warning(
          "Plan Quota Reached",
          "Your current plan's domain limit has been reached. Please upgrade to monitor additional websites."
        );
        if (onUpgradeClick) onUpgradeClick();
      } else {
        toast.error("Unable to Add Website", msg || "An error occurred while registering the website.");
      }
    } finally {
      setAdding(false);
    }
  };

  return (
    <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-sky-950 via-slate-900 to-sky-950 border border-sky-500/30 p-5 sm:p-6 text-white shadow-lg animate-in fade-in slide-in-from-top-2 duration-200">
      <div className="absolute right-0 top-0 w-64 h-64 bg-sky-500/10 rounded-full blur-3xl pointer-events-none" />

      <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1.5 max-w-2xl">
          <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-sky-500/20 text-sky-300 text-xs font-bold border border-sky-500/30">
            <ShieldCheck className="w-3.5 h-3.5 text-sky-400" />
            <span>Public Scan Completed</span>
          </div>

          <h3 className="text-lg sm:text-xl font-bold tracking-tight text-white flex items-center gap-2">
            <span>Your website security scan is ready:</span>
            <span className="font-mono text-sky-300 underline underline-offset-4">
              {cleanPendingDomain}
            </span>
          </h3>

          <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
            Your website has already been evaluated with SiteSecura. Add it to your authenticated dashboard to enable continuous monitoring, track security drift, and download executive PDF reports.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-3 shrink-0">
          {existingSite ? (
            <div className="flex items-center gap-2">
              <Link
                href={`/dashboard/websites/${existingSite.id}`}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs rounded-xl shadow-md transition-colors"
                onClick={handleDismiss}
              >
                <span>View Existing Website</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
              <button
                type="button"
                onClick={handleDismiss}
                className="p-2 text-slate-400 hover:text-white rounded-lg transition-colors cursor-pointer"
                aria-label="Dismiss banner"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleAddWebsite}
                disabled={adding}
                className="inline-flex items-center gap-1.5 px-4 py-2.5 bg-sky-500 hover:bg-sky-400 active:bg-sky-600 text-slate-950 font-extrabold text-xs rounded-xl shadow-md shadow-sky-500/20 transition-colors disabled:opacity-50 cursor-pointer"
              >
                {adding ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Adding Website...</span>
                  </>
                ) : (
                  <>
                    <Plus className="w-4 h-4" />
                    <span>Add Website</span>
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={handleDismiss}
                disabled={adding}
                className="px-3.5 py-2.5 text-xs font-semibold text-slate-300 hover:text-white bg-white/5 hover:bg-white/10 rounded-xl transition-colors border border-white/10 cursor-pointer"
              >
                Not Now
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
