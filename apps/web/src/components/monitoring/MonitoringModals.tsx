"use client";

import React, { useEffect, useState } from "react";
import { Loader2, Lock, PauseCircle, X } from "lucide-react";
import type { Website } from "@/types";

interface ConfigureMonitoringModalProps {
  isOpen: boolean;
  websites: Website[];
  targetSite: Website | null;
  maxFrequency?: string | null;
  onClose: () => void;
  onSave: (
    site: Website,
    frequency: "weekly" | "daily",
    mode: "enable" | "update"
  ) => Promise<void>;
  onOpenUpgrade: () => void;
}

export function ConfigureMonitoringModal({
  isOpen,
  websites,
  targetSite,
  maxFrequency,
  onClose,
  onSave,
  onOpenUpgrade,
}: ConfigureMonitoringModalProps) {
  const [selectedSiteId, setSelectedSiteId] = useState("");
  const [frequency, setFrequency] = useState<"weekly" | "daily">("weekly");
  const [saving, setSaving] = useState(false);

  const dailyAllowed = maxFrequency === "daily";

  useEffect(() => {
    if (!isOpen) {
      setSaving(false);
      return;
    }
    const chosen = targetSite || websites[0];
    if (chosen) {
      setSelectedSiteId(chosen.id);
      const existingFreq = (chosen.monitoring?.frequency || chosen.monitoring_frequency || "weekly") as
        | "weekly"
        | "daily";
      setFrequency(existingFreq === "daily" && dailyAllowed ? "daily" : "weekly");
    }
  }, [isOpen, targetSite, websites, dailyAllowed]);

  useEffect(() => {
    if (!isOpen) return;
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !saving) onClose();
    };
    window.addEventListener("keydown", onEsc);
    return () => window.removeEventListener("keydown", onEsc);
  }, [isOpen, saving, onClose]);

  if (!isOpen || websites.length === 0) return null;

  const activeSite = targetSite || websites.find((w) => w.id === selectedSiteId) || websites[0];
  const isAlreadyConfigured = Boolean(activeSite.monitoring);
  const currentSavedFreq = (activeSite.monitoring?.frequency ||
    activeSite.monitoring_frequency ||
    "weekly") as "weekly" | "daily";
  const isFrequencyChanged = isAlreadyConfigured && frequency !== currentSavedFreq;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (saving) return;
    setSaving(true);
    try {
      await onSave(
        activeSite,
        dailyAllowed ? frequency : "weekly",
        isAlreadyConfigured ? "update" : "enable"
      );
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="configure-monitoring-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
      onClick={() => !saving && onClose()}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] p-5 sm:p-6 shadow-[var(--dashboard-shadow)] relative space-y-4"
      >
        <button
          type="button"
          onClick={onClose}
          disabled={saving}
          aria-label="Close Configure Monitoring modal"
          className="absolute top-3.5 right-3.5 h-9 w-9 inline-flex items-center justify-center rounded-xl text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>

        <div className="space-y-1 pr-8">
          <h3 id="configure-monitoring-modal-title" className="text-lg font-bold">
            {targetSite ? "Configure Scan Frequency" : "Configure Website Monitoring"}
          </h3>
          <p className="text-xs text-[var(--dashboard-text-muted)]">
            {targetSite
              ? `Adjust recurring schedule cadence for ${targetSite.normalized_domain}.`
              : "Enable continuous monitoring or adjust schedule frequency for any website."}
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          {!targetSite && (
            <div className="space-y-1.5">
              <label htmlFor="mon-site-select" className="block font-semibold text-[var(--dashboard-text-secondary)]">
                Website
              </label>
              <select
                id="mon-site-select"
                value={activeSite.id}
                onChange={(e) => setSelectedSiteId(e.target.value)}
                disabled={saving}
                className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] outline-none focus:border-[var(--dashboard-primary)]"
              >
                {websites.map((w) => (
                  <option
                    key={w.id}
                    value={w.id}
                    className="bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)]"
                  >
                    {w.normalized_domain} {w.monitoring ? "(Configured)" : "(Not enrolled)"}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div className="space-y-2">
            <span className="block font-semibold text-[var(--dashboard-text-secondary)]">
              Scan Frequency
            </span>

            <label
              className={`flex items-start gap-2.5 p-3 rounded-xl border cursor-pointer transition-colors ${
                frequency === "weekly"
                  ? "border-[var(--dashboard-primary)] bg-[var(--dashboard-info-bg)]"
                  : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)]"
              }`}
            >
              <input
                type="radio"
                name="mon-freq"
                value="weekly"
                checked={frequency === "weekly"}
                onChange={() => setFrequency("weekly")}
                disabled={saving}
                className="mt-0.5"
              />
              <div>
                <span className="font-semibold text-[var(--dashboard-text-primary)] block">
                  Weekly automated scans
                </span>
                <span className="text-[11px] text-[var(--dashboard-text-muted)]">
                  Runs once every 7 days and checks SSL renewal windows.
                </span>
              </div>
            </label>

            <div
              className={`flex items-start justify-between gap-2.5 p-3 rounded-xl border transition-colors ${
                !dailyAllowed
                  ? "border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] opacity-80"
                  : frequency === "daily"
                  ? "border-[var(--dashboard-primary)] bg-[var(--dashboard-info-bg)] cursor-pointer"
                  : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] cursor-pointer"
              }`}
              onClick={() => dailyAllowed && !saving && setFrequency("daily")}
            >
              <div className="flex items-start gap-2.5">
                <input
                  type="radio"
                  name="mon-freq"
                  value="daily"
                  checked={frequency === "daily"}
                  disabled={!dailyAllowed || saving}
                  onChange={() => setFrequency("daily")}
                  className="mt-0.5"
                />
                <div>
                  <span className="font-semibold text-[var(--dashboard-text-primary)] block">
                    Daily automated scans
                  </span>
                  <span className="text-[11px] text-[var(--dashboard-text-muted)]">
                    {dailyAllowed
                      ? "Runs every 24 hours with immediate regression diff alerts."
                      : "Daily monitoring cadence requires Pro or Agency plans."}
                  </span>
                </div>
              </div>

              {!dailyAllowed && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onOpenUpgrade();
                  }}
                  className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] text-[10px] font-semibold shrink-0 cursor-pointer"
                >
                  <Lock className="w-2.5 h-2.5" aria-hidden="true" />
                  Upgrade
                </button>
              )}
            </div>
          </div>

          {isFrequencyChanged && (
            <div className="p-3 rounded-xl border border-[var(--dashboard-warning-border)] bg-[var(--dashboard-warning-bg)] text-[11px] text-[var(--dashboard-warning)]">
              Changing cadence from <strong>{currentSavedFreq}</strong> to{" "}
              <strong>{frequency}</strong> updates your schedule anchor and recalculates the next
              scheduled scan time.
            </div>
          )}

          <div className="flex items-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              className="flex-1 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex-1 h-10 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-60 cursor-pointer"
            >
              {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
              <span>
                {saving
                  ? "Saving..."
                  : isAlreadyConfigured
                  ? isFrequencyChanged
                    ? "Confirm & Save"
                    : "Save Schedule"
                  : "Enable Monitoring"}
              </span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface PauseMonitoringModalProps {
  site: Website | null;
  onClose: () => void;
  onConfirmPause: (site: Website) => Promise<void>;
}

export function PauseMonitoringModal({
  site,
  onClose,
  onConfirmPause,
}: PauseMonitoringModalProps) {
  const [pausing, setPausing] = useState(false);

  if (!site) return null;

  const handleConfirm = async () => {
    if (pausing) return;
    setPausing(true);
    try {
      await onConfirmPause(site);
      onClose();
    } finally {
      setPausing(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="pause-monitoring-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
      onClick={() => !pausing && onClose()}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] p-5 sm:p-6 shadow-[var(--dashboard-shadow)] space-y-4"
      >
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border border-[var(--dashboard-warning-border)] flex items-center justify-center shrink-0">
            <PauseCircle className="w-5 h-5" aria-hidden="true" />
          </div>
          <div className="space-y-1">
            <h3 id="pause-monitoring-modal-title" className="text-base font-bold">
              Pause monitoring for {site.normalized_domain}?
            </h3>
            <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
              Scheduled background scans will pause for this domain. Your monitoring configuration,
              scan history, reports, and alerts are preserved so you can resume anytime.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={pausing}
            className="flex-1 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] cursor-pointer"
          >
            Keep Active
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={pausing}
            className="flex-1 h-10 rounded-xl bg-[var(--dashboard-warning)] hover:opacity-90 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-60 cursor-pointer"
          >
            {pausing && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
            <span>{pausing ? "Pausing..." : "Pause Monitoring"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
