"use client";

import React, { useEffect, useRef, useState } from "react";
import { AlertTriangle, Loader2, Lock, Play, X } from "lucide-react";
import { canAccessMonitoring } from "@/lib/entitlements";
import type { Website } from "@/types";

interface AddWebsiteModalProps {
  isOpen: boolean;
  plan?: string | null;
  onClose: () => void;
  onSubmit: (payload: {
    domain: string;
    name?: string;
    monitoring_enabled: boolean;
  }) => Promise<void>;
  onOpenUpgradeMonitoring: () => void;
}

export function AddWebsiteModal({
  isOpen,
  plan,
  onClose,
  onSubmit,
  onOpenUpgradeMonitoring,
}: AddWebsiteModalProps) {
  const [domain, setDomain] = useState("");
  const [name, setName] = useState("");
  const monitoringAllowed = canAccessMonitoring(plan);
  const [enableMonitoring, setEnableMonitoring] = useState(monitoringAllowed);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    setEnableMonitoring(monitoringAllowed);
  }, [monitoringAllowed]);

  useEffect(() => {
    if (!isOpen) {
      setDomain("");
      setName("");
      setError(null);
      setSubmitting(false);
      return;
    }
    const timer = window.setTimeout(() => inputRef.current?.focus(), 10);
    const onEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !submitting) onClose();
    };
    window.addEventListener("keydown", onEsc);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onEsc);
    };
  }, [isOpen, onClose, submitting]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = domain.trim();
    if (!trimmed || trimmed.length < 3 || !trimmed.includes(".")) {
      setError("Please enter a valid domain name (e.g. example.com).");
      return;
    }
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      await onSubmit({
        domain: trimmed,
        name: name.trim() || undefined,
        monitoring_enabled: monitoringAllowed ? enableMonitoring : false,
      });
    } catch (err: unknown) {
      const msg = err instanceof Error && err.message ? err.message : "Failed to create website.";
      setError(msg);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-website-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
      onClick={() => !submitting && onClose()}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md max-h-[90dvh] overflow-y-auto rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] p-5 sm:p-6 shadow-[var(--dashboard-shadow)] relative space-y-4"
      >
        <button
          type="button"
          onClick={onClose}
          disabled={submitting}
          aria-label="Close Add Website modal"
          className="absolute top-3.5 right-3.5 h-9 w-9 inline-flex items-center justify-center rounded-xl text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>

        <div className="space-y-1 pr-8">
          <h3 id="add-website-modal-title" className="text-lg font-bold">
            Add Website Target
          </h3>
          <p className="text-xs text-[var(--dashboard-text-muted)]">
            Register a domain and queue an automated baseline security scan.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)]"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4 text-xs">
          <div className="space-y-1.5">
            <label htmlFor="add-site-domain" className="block font-semibold text-[var(--dashboard-text-secondary)]">
              Domain Name (Required)
            </label>
            <input
              ref={inputRef}
              id="add-site-domain"
              type="text"
              value={domain}
              onChange={(e) => setDomain(e.target.value)}
              placeholder="example.com or https://app.example.com"
              disabled={submitting}
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] outline-none focus:border-[var(--dashboard-primary)]"
            />
          </div>

          <div className="space-y-1.5">
            <label htmlFor="add-site-name" className="block font-semibold text-[var(--dashboard-text-secondary)]">
              Friendly Label (Optional)
            </label>
            <input
              id="add-site-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Primary Production Portal"
              disabled={submitting}
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] outline-none focus:border-[var(--dashboard-primary)]"
            />
          </div>

          <div className="p-3 rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card-elevated)] space-y-1.5">
            <div className="flex items-start gap-2.5">
              <input
                type="checkbox"
                id="add-site-monitoring"
                checked={monitoringAllowed ? enableMonitoring : false}
                disabled={!monitoringAllowed || submitting}
                onChange={(e) => setEnableMonitoring(e.target.checked)}
                className="mt-0.5 rounded border-[var(--dashboard-border)]"
              />
              <div className="space-y-0.5">
                <label
                  htmlFor="add-site-monitoring"
                  className="font-semibold text-[var(--dashboard-text-primary)] flex items-center gap-1.5 cursor-pointer"
                >
                  <span>Enable weekly automated monitoring</span>
                  {!monitoringAllowed && (
                    <Lock className="w-3 h-3 text-[var(--dashboard-warning)]" aria-hidden="true" />
                  )}
                </label>
                {!monitoringAllowed && (
                  <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                    Continuous monitoring requires Basic or higher.{" "}
                    <button
                      type="button"
                      onClick={onOpenUpgradeMonitoring}
                      className="text-[var(--dashboard-cyan)] font-semibold hover:underline cursor-pointer"
                    >
                      Upgrade plan
                    </button>
                  </p>
                )}
              </div>
            </div>
          </div>

          <div className="pt-2 flex items-center gap-2.5">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="flex-1 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="flex-1 h-10 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5 transition-colors disabled:opacity-60 cursor-pointer"
            >
              {submitting && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
              <span>{submitting ? "Adding & Queuing..." : "Add & Queue Scan"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface EditWebsiteModalProps {
  site: Website | null;
  onClose: () => void;
  onSave: (siteId: string, name: string) => Promise<void>;
}

export function EditWebsiteModal({ site, onClose, onSave }: EditWebsiteModalProps) {
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (site) {
      setName(site.name || "");
      setError(null);
      setSaving(false);
    }
  }, [site]);

  if (!site) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) {
      setError("Website label cannot be empty.");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onSave(site.id, trimmed);
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error && err.message ? err.message : "Failed to update website.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="edit-website-modal-title"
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
          aria-label="Close Edit Website modal"
          className="absolute top-3.5 right-3.5 h-9 w-9 inline-flex items-center justify-center rounded-xl text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>

        <div className="space-y-1 pr-8">
          <h3 id="edit-website-modal-title" className="text-lg font-bold">
            Edit Website Label
          </h3>
          <p className="text-xs text-[var(--dashboard-text-muted)]">
            Target domain (<span className="font-mono">{site.normalized_domain}</span>) stays fixed to preserve historical audit continuity.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)]"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4 text-xs">
          <div className="space-y-1.5">
            <label htmlFor="edit-site-name" className="block font-semibold text-[var(--dashboard-text-secondary)]">
              Friendly Label
            </label>
            <input
              id="edit-site-name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={saving}
              className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] outline-none focus:border-[var(--dashboard-primary)]"
            />
          </div>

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
              <span>{saving ? "Saving..." : "Save Changes"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

interface RemoveWebsiteModalProps {
  site: Website | null;
  onClose: () => void;
  onConfirmRemove: (site: Website) => Promise<void>;
}

export function RemoveWebsiteModal({ site, onClose, onConfirmRemove }: RemoveWebsiteModalProps) {
  const [removing, setRemoving] = useState(false);

  if (!site) return null;

  const handleConfirm = async () => {
    if (removing) return;
    setRemoving(true);
    try {
      await onConfirmRemove(site);
      onClose();
    } finally {
      setRemoving(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="remove-website-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
      onClick={() => !removing && onClose()}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] p-5 sm:p-6 shadow-[var(--dashboard-shadow)] space-y-4"
      >
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] border border-[var(--dashboard-critical-border)] flex items-center justify-center shrink-0">
            <AlertTriangle className="w-5 h-5" aria-hidden="true" />
          </div>
          <div className="space-y-1">
            <h3 id="remove-website-modal-title" className="text-base font-bold">
              Remove {site.normalized_domain}?
            </h3>
            <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
              This permanently removes <strong>{site.name || site.normalized_domain}</strong> from your
              organization along with its linked scans, downloadable reports, continuous monitoring setup,
              and alert history. This action cannot be undone.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={removing}
            className="flex-1 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] cursor-pointer"
          >
            Keep Website
          </button>
          <button
            type="button"
            onClick={handleConfirm}
            disabled={removing}
            className="flex-1 h-10 rounded-xl bg-[var(--dashboard-critical)] hover:opacity-90 text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-60 cursor-pointer"
          >
            {removing && <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />}
            <span>{removing ? "Removing..." : "Remove Website"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}

interface RunScanModalProps {
  isOpen: boolean;
  websites: Website[];
  onClose: () => void;
  onTriggerScan: (site: Website) => Promise<void>;
}

export function RunScanModal({ isOpen, websites, onClose, onTriggerScan }: RunScanModalProps) {
  const [selectedId, setSelectedId] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen && websites.length > 0) {
      setSelectedId((prev) => (websites.some((w) => w.id === prev) ? prev : websites[0].id));
    }
  }, [isOpen, websites]);

  if (!isOpen || websites.length === 0) return null;

  const handleTrigger = async () => {
    const target = websites.find((w) => w.id === selectedId) || websites[0];
    if (!target || submitting) return;
    setSubmitting(true);
    try {
      await onTriggerScan(target);
      onClose();
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="run-scan-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
      onClick={() => !submitting && onClose()}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)] p-5 sm:p-6 shadow-[var(--dashboard-shadow)] relative space-y-4"
      >
        <button
          type="button"
          onClick={onClose}
          disabled={submitting}
          aria-label="Close Run Scan modal"
          className="absolute top-3.5 right-3.5 h-9 w-9 inline-flex items-center justify-center rounded-xl text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] transition-colors cursor-pointer"
        >
          <X className="w-4 h-4" aria-hidden="true" />
        </button>

        <div className="space-y-1 pr-8">
          <h3 id="run-scan-modal-title" className="text-lg font-bold">
            Run Security Scan
          </h3>
          <p className="text-xs text-[var(--dashboard-text-muted)]">
            Queue an immediate passive security check against a registered domain.
          </p>
        </div>

        <div className="space-y-1.5 text-xs">
          <label htmlFor="run-scan-site-select" className="block font-semibold text-[var(--dashboard-text-secondary)]">
            Target Website
          </label>
          <select
            id="run-scan-site-select"
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            disabled={submitting}
            className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] outline-none focus:border-[var(--dashboard-primary)]"
          >
            {websites.map((w) => (
              <option
                key={w.id}
                value={w.id}
                className="bg-[var(--dashboard-modal)] text-[var(--dashboard-text-primary)]"
              >
                {w.normalized_domain} {w.name && w.name !== w.normalized_domain ? `(${w.name})` : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2.5 pt-1">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="flex-1 h-10 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleTrigger}
            disabled={submitting}
            className="flex-1 h-10 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white text-xs font-semibold inline-flex items-center justify-center gap-1.5 disabled:opacity-60 cursor-pointer"
          >
            {submitting ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
            )}
            <span>{submitting ? "Queuing..." : "Queue Scan"}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
