"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Check,
  ExternalLink,
  Eye,
  Image as ImageIcon,
  Loader2,
  Palette,
  RefreshCw,
  RotateCcw,
  Shield,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import {
  DashboardLoadError,
  DashboardLoadErrorBanner,
  extractDashboardLoadError,
} from "@/components/dashboard/DashboardLoadErrorBanner";
import { UpgradeModal } from "@/components/UpgradeModal";
import { FeatureUpgradePage } from "@/components/dashboard/FeatureUpgradePage";
import { WhiteLabelLockedPreview } from "@/components/dashboard/previews/LockedFeaturePreviews";
import { api, resolveAssetUrl } from "@/lib/api";
import { canAccessWhiteLabel } from "@/lib/entitlements";
import { canManageWorkspace } from "@/lib/permissions";
import { useAuth } from "@/components/auth/AuthProvider";
import { useToast } from "@/components/ui/Toast";
import type { Organization, UserProfile } from "@/types";

const COLOR_PRESETS = [
  { name: "SiteSecura Blue", hex: "#0284c7" },
  { name: "Indigo Tech", hex: "#4f46e5" },
  { name: "Emerald Security", hex: "#059669" },
  { name: "Violet Enterprise", hex: "#7c3aed" },
  { name: "Slate Corporate", hex: "#334155" },
  { name: "Crimson Defensive", hex: "#dc2626" },
];

const DEFAULT_BRAND_NAME = "SiteSecura";
const DEFAULT_PRIMARY_COLOR = "#0284c7";
const DEFAULT_FOOTER_TEXT = "Website Security Should Be Simple.";

export default function WhiteLabelPage() {
  const { isAuthenticated, loading: authLoading, plan, membershipRole } = useAuth();
  const { toast } = useToast();

  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [, setOrg] = useState<Organization | null>(null);
  const [brandName, setBrandName] = useState("");
  const [primaryColor, setPrimaryColor] = useState(DEFAULT_PRIMARY_COLOR);
  const [footerText, setFooterText] = useState("");

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<DashboardLoadError | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveSuccess, setSaveSuccess] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);

  // Logo management
  const [uploadingLogo, setUploadingLogo] = useState(false);
  const [logoError, setLogoError] = useState<string | null>(null);
  const [logoSuccess, setLogoSuccess] = useState<string | null>(null);
  const [localLogoPreview, setLocalLogoPreview] = useState<string | null>(null);
  const [imageLoadError, setImageLoadError] = useState(false);
  const [deleteLogoConfirmOpen, setDeleteLogoConfirmOpen] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const isRestricted = !canAccessWhiteLabel(plan);
  const isOwnerOrAdmin = canManageWorkspace(profile, membershipRole);

  const loadBranding = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const res = await api.getCurrentUser();
      setProfile({
        ...res.user,
        membership_role: res.membership_role ?? res.user.membership_role ?? null,
      });
      setOrg(res.organization);
      setBrandName(res.organization.brand_name || "");
      setPrimaryColor(res.organization.primary_color || DEFAULT_PRIMARY_COLOR);
      setFooterText(res.organization.footer_text || "");
      if (res.organization.logo_url) {
        setLocalLogoPreview(resolveAssetUrl(res.organization.logo_url));
        setImageLoadError(false);
      } else {
        setLocalLogoPreview(null);
        setImageLoadError(false);
      }
    } catch (err) {
      setLoadError(extractDashboardLoadError(err, "Failed to load white-label settings."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      if (isRestricted) {
        setLoading(false);
        return;
      }
      void loadBranding();
    }
  }, [authLoading, isAuthenticated, isRestricted, loadBranding]);

  useEffect(() => {
    if (!deleteLogoConfirmOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !uploadingLogo) setDeleteLogoConfirmOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [deleteLogoConfirmOpen, uploadingLogo]);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isOwnerOrAdmin) return;
    const cleanHex = primaryColor.trim();
    if (!/^#[0-9a-fA-F]{6}$/.test(cleanHex)) {
      setFormError("Primary color must be a valid 6-digit hex code (e.g. #0284c7).");
      return;
    }

    setSaving(true);
    setFormError(null);
    setSaveSuccess(false);
    try {
      const updated = await api.updateWhiteLabelSettings({
        brand_name: brandName.trim() || DEFAULT_BRAND_NAME,
        primary_color: cleanHex,
        footer_text: footerText.trim() || DEFAULT_FOOTER_TEXT,
      });
      setOrg(updated);
      setSaveSuccess(true);
      toast.success(
        "Branding Saved",
        "PDF exports will automatically compile using your updated agency identity."
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to update branding settings.";
      setFormError(msg);
      toast.error("Save Failed", msg);
    } finally {
      setSaving(false);
    }
  };

  const handleResetDefaults = async () => {
    if (!isOwnerOrAdmin) return;
    setBrandName(DEFAULT_BRAND_NAME);
    setPrimaryColor(DEFAULT_PRIMARY_COLOR);
    setFooterText(DEFAULT_FOOTER_TEXT);
    setSaving(true);
    setFormError(null);
    setSaveSuccess(false);
    try {
      const updated = await api.updateWhiteLabelSettings({
        brand_name: DEFAULT_BRAND_NAME,
        primary_color: DEFAULT_PRIMARY_COLOR,
        footer_text: DEFAULT_FOOTER_TEXT,
      });
      setOrg(updated);
      setSaveSuccess(true);
      toast.success("Defaults Restored", "Branding settings reset to SiteSecura defaults.");
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : "Failed to reset branding settings.");
    } finally {
      setSaving(false);
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !isOwnerOrAdmin) return;

    if (file.size > 2 * 1024 * 1024) {
      setLogoError("File size exceeds the 2MB limit. Please choose a smaller logo.");
      return;
    }

    setUploadingLogo(true);
    setLogoError(null);
    setLogoSuccess(null);

    try {
      const updatedOrg = await api.uploadWhiteLabelLogo(file);
      setOrg(updatedOrg);
      if (updatedOrg.logo_url) {
        const resolved = resolveAssetUrl(updatedOrg.logo_url);
        setLocalLogoPreview(resolved ? `${resolved}?t=${Date.now()}` : null);
        setImageLoadError(false);
      }
      setLogoSuccess("Logo uploaded and activated for new and recompiled PDF reports.");
    } catch (err: unknown) {
      setLogoError(err instanceof Error ? err.message : "Failed to upload logo.");
    } finally {
      setUploadingLogo(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleConfirmDeleteLogo = async () => {
    if (!isOwnerOrAdmin) return;
    setUploadingLogo(true);
    setLogoError(null);
    try {
      const updatedOrg = await api.deleteWhiteLabelLogo();
      setOrg(updatedOrg);
      setLocalLogoPreview(null);
      setImageLoadError(false);
      setDeleteLogoConfirmOpen(false);
      setLogoSuccess("Custom agency logo removed. PDF reports will use default branding.");
    } catch (err: unknown) {
      setLogoError(err instanceof Error ? err.message : "Failed to delete logo.");
    } finally {
      setUploadingLogo(false);
    }
  };

  const previewColor = /^#[0-9a-fA-F]{6}$/.test(primaryColor.trim())
    ? primaryColor.trim()
    : DEFAULT_PRIMARY_COLOR;
  const displayBrand = brandName.trim() || DEFAULT_BRAND_NAME;
  const displayFooter =
    footerText.trim() || `${DEFAULT_FOOTER_TEXT} • ${displayBrand}`;

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        {isRestricted ? (
          <FeatureUpgradePage
            icon={Palette}
            badgeText="Available on Agency Plan"
            title="White Label Branding"
            description="Customize your agency's security reports with your own brand identity, helping you deliver a consistent experience to your clients."
            requiredPlanLabel="Agency Plan Exclusive"
            benefits={[
              "Upload a custom agency logo (PNG, JPG, WebP, or SVG up to 2MB)",
              "Set your custom agency display name across exported reports",
              "Configure a primary brand accent hex color",
              "Customize PDF report footer messaging for clients",
              "Generate branded client security PDFs without default attribution",
            ]}
            primaryCtaLabel="Explore Agency Plan"
            onPrimaryCta={() => setUpgradeModalOpen(true)}
            secondaryCtaLabel="Compare Plans"
            previewTitle="Illustrative Preview · Branded Client Security Report"
            previewBadge="Sample Report"
            footnote="Fictional agency sample (Northstar Security · client.example.org). Existing Agency workspaces retain full branding controls."
          >
            <WhiteLabelLockedPreview />
          </FeatureUpgradePage>
        ) : (
          <>
            {/* Header */}
            <section
              aria-labelledby="whitelabel-page-title"
              className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1
                    id="whitelabel-page-title"
                    className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
                  >
                    White Label Branding
                  </h1>
                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border text-xs font-semibold bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]">
                    <Sparkles className="w-3.5 h-3.5" aria-hidden="true" />
                    Active on PDF Exports
                  </span>
                </div>
                <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
                  Customize your agency logo, brand display name, primary accent color, and PDF footer across generated client security reports.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => void loadBranding()}
                  disabled={loading}
                  className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
                  <span>Refresh</span>
                </button>

                <Link
                  href="/dashboard/reports"
                  className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)]"
                >
                  <span>Open Security Reports</span>
                  <ExternalLink className="w-3.5 h-3.5 text-[var(--dashboard-text-muted)]" aria-hidden="true" />
                </Link>
              </div>
            </section>

            {loadError ? (
          <DashboardLoadErrorBanner
            title="Could not load white-label settings"
            error={loadError}
            onRetry={() => void loadBranding()}
          />
        ) : loading ? (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-7 h-96 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] animate-pulse" />
            <div className="lg:col-span-5 h-96 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] animate-pulse" />
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            {/* Left Column: Forms */}
            <div className="lg:col-span-7 space-y-6">
              {!isOwnerOrAdmin && (
                <div className="rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] px-4 py-3 text-xs text-[var(--dashboard-text-secondary)]">
                  Read-only access: only organization Owners and Admins can modify white-label branding or logos.
                </div>
              )}

              {/* Logo Upload Card */}
              <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] space-y-4">
                <div>
                  <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)] flex items-center gap-2">
                    <ImageIcon className="w-4 h-4 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                    <span>Agency Logo Asset</span>
                  </h2>
                  <p className="text-xs text-[var(--dashboard-text-secondary)] mt-0.5">
                    Rendered in PDF cover headers and scaled automatically (PNG, JPG, WebP, or SVG up to 2MB).
                  </p>
                </div>

                {logoError && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)] flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{logoError}</span>
                  </div>
                )}

                {logoSuccess && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-xs text-[var(--dashboard-success)] flex items-center gap-2">
                    <Check className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{logoSuccess}</span>
                  </div>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)]">
                  <div className="flex items-center gap-4">
                    <div className="w-24 h-14 bg-white rounded-xl border border-[var(--dashboard-border)] p-1.5 flex items-center justify-center overflow-hidden shrink-0">
                      {localLogoPreview && !imageLoadError ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={localLogoPreview}
                          alt="Agency Logo Preview"
                          onError={() => setImageLoadError(true)}
                          className="max-h-full max-w-full object-contain"
                        />
                      ) : imageLoadError ? (
                        <span className="text-[10px] text-amber-600 font-medium text-center px-1">
                          Preview unavailable
                        </span>
                      ) : (
                        <span className="text-[10px] text-slate-400 font-bold uppercase">No Logo</span>
                      )}
                    </div>
                    <div>
                      <p className="text-xs font-semibold text-[var(--dashboard-text-primary)]">
                        {localLogoPreview && !imageLoadError ? "Active Custom Logo" : "Default SiteSecura Mark"}
                      </p>
                      <p className="text-[11px] text-[var(--dashboard-text-muted)]">
                        Tenant-isolated storage with magic-byte verification
                      </p>
                    </div>
                  </div>

                  {isOwnerOrAdmin && (
                    <div className="flex items-center gap-2 shrink-0">
                      <input
                        ref={fileInputRef}
                        type="file"
                        accept="image/png,image/jpeg,image/svg+xml,image/webp"
                        onChange={handleFileChange}
                        className="hidden"
                        id="agency-logo-file-input"
                      />
                      <button
                        type="button"
                        disabled={uploadingLogo}
                        onClick={() => fileInputRef.current?.click()}
                        className="inline-flex items-center gap-1.5 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] disabled:opacity-50 cursor-pointer"
                      >
                        {uploadingLogo ? (
                          <Loader2 className="w-3.5 h-3.5 animate-spin text-[var(--dashboard-cyan)]" aria-hidden="true" />
                        ) : (
                          <Upload className="w-3.5 h-3.5" aria-hidden="true" />
                        )}
                        <span>{uploadingLogo ? "Uploading..." : localLogoPreview ? "Replace Logo" : "Upload Logo"}</span>
                      </button>

                      {localLogoPreview && (
                        <button
                          type="button"
                          disabled={uploadingLogo}
                          onClick={() => setDeleteLogoConfirmOpen(true)}
                          aria-label="Remove custom agency logo"
                          className="p-2 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-critical)] transition-colors cursor-pointer"
                        >
                          <Trash2 className="w-4 h-4" aria-hidden="true" />
                        </button>
                      )}
                    </div>
                  )}
                </div>
              </section>

              {/* Brand Identity Form */}
              <section className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] space-y-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-bold text-[var(--dashboard-text-primary)] flex items-center gap-2">
                      <Palette className="w-4 h-4 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                      <span>Brand Identity &amp; PDF Typography</span>
                    </h2>
                    <p className="text-xs text-[var(--dashboard-text-secondary)] mt-0.5">
                      Properties consumed directly by SiteSecura&apos;s server-side PDF generator.
                    </p>
                  </div>

                  {isOwnerOrAdmin && (
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => void handleResetDefaults()}
                      className="inline-flex items-center gap-1 min-h-[36px] h-9 px-3 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-medium text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
                    >
                      <RotateCcw className="w-3 h-3" aria-hidden="true" />
                      <span>Reset Defaults</span>
                    </button>
                  )}
                </div>

                {formError && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)] flex items-center gap-2">
                    <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>{formError}</span>
                  </div>
                )}

                {saveSuccess && (
                  <div className="p-3 rounded-xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-xs text-[var(--dashboard-success)] font-medium flex items-center gap-2">
                    <Check className="w-4 h-4 shrink-0" aria-hidden="true" />
                    <span>Custom branding saved. Download or recompile any PDF from Security Reports to verify.</span>
                  </div>
                )}

                <form onSubmit={handleSaveSettings} className="space-y-4 text-xs">
                  <div>
                    <label htmlFor="wl-brand-name" className="block font-semibold text-[var(--dashboard-text-primary)] mb-1.5">
                      Agency / Brand Display Name
                    </label>
                    <input
                      id="wl-brand-name"
                      type="text"
                      maxLength={120}
                      disabled={!isOwnerOrAdmin}
                      value={brandName}
                      onChange={(e) => setBrandName(e.target.value)}
                      placeholder="e.g. Apex Security Consultants"
                      className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] disabled:opacity-60"
                    />
                  </div>

                  <div>
                    <span className="block font-semibold text-[var(--dashboard-text-primary)] mb-2">
                      Primary Brand Color (PDF Accent &amp; Filename Brand)
                    </span>
                    <div className="flex flex-wrap items-center gap-2.5 mb-2.5">
                      {COLOR_PRESETS.map((p) => (
                        <button
                          key={p.hex}
                          type="button"
                          disabled={!isOwnerOrAdmin}
                          onClick={() => setPrimaryColor(p.hex)}
                          aria-label={p.name}
                          title={p.name}
                          className={`w-9 h-9 rounded-full border-2 transition-transform cursor-pointer disabled:opacity-50 ${
                            primaryColor.toLowerCase() === p.hex.toLowerCase()
                              ? "scale-110 border-[var(--dashboard-text-primary)]"
                              : "border-[var(--dashboard-border)] hover:scale-105"
                          }`}
                          style={{ backgroundColor: p.hex }}
                        />
                      ))}
                    </div>

                    <div className="flex items-center gap-2.5">
                      <input
                        type="color"
                        disabled={!isOwnerOrAdmin}
                        aria-label="Pick primary brand color"
                        value={previewColor}
                        onChange={(e) => setPrimaryColor(e.target.value)}
                        className="w-10 h-10 p-1 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] cursor-pointer"
                      />
                      <input
                        type="text"
                        disabled={!isOwnerOrAdmin}
                        aria-label="Hex color code"
                        value={primaryColor}
                        onChange={(e) => setPrimaryColor(e.target.value)}
                        placeholder="#0284c7"
                        className="w-36 h-10 px-3 font-mono text-xs rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-[var(--dashboard-text-primary)] uppercase"
                      />
                    </div>
                  </div>

                  <div>
                    <label htmlFor="wl-footer-text" className="block font-semibold text-[var(--dashboard-text-primary)] mb-1.5">
                      PDF Confidential Footer Notice
                    </label>
                    <textarea
                      id="wl-footer-text"
                      rows={2}
                      maxLength={280}
                      disabled={!isOwnerOrAdmin}
                      value={footerText}
                      onChange={(e) => setFooterText(e.target.value)}
                      placeholder="e.g. Prepared by Apex Cyber Defense • Confidential"
                      className="w-full p-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-xs text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)] disabled:opacity-60"
                    />
                  </div>

                  {isOwnerOrAdmin && (
                    <button
                      type="submit"
                      disabled={saving}
                      data-testid="save-white-label-btn"
                      className="w-full h-10 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white transition-colors disabled:opacity-50 cursor-pointer"
                    >
                      {saving ? "Saving Branding Settings..." : "Save Branding Settings"}
                    </button>
                  )}
                </form>
              </section>
            </div>

            {/* Right Column: Authentic PDF Paper Preview */}
            <div className="lg:col-span-5 lg:sticky lg:top-6 space-y-3">
              <div className="flex items-center justify-between px-1">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[var(--dashboard-text-primary)]">
                  <Eye className="w-4 h-4 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                  <span>PDF Cover Preview</span>
                </span>
                <span className="text-[11px] font-medium text-[var(--dashboard-text-muted)]">
                  Mirrors PDF export properties
                </span>
              </div>

              {/* Paper Sheet Preview (deliberately light paper surface matching printed PDF) */}
              <div className="bg-white text-slate-900 rounded-2xl border border-[var(--dashboard-border)] shadow-[var(--dashboard-shadow)] p-6 space-y-5">
                <div className="flex items-center justify-between pb-3 border-b border-slate-200">
                  <div className="h-8 flex items-center">
                    {localLogoPreview && !imageLoadError ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={localLogoPreview}
                        alt="PDF Header Logo"
                        onError={() => setImageLoadError(true)}
                        className="h-7 max-w-[130px] object-contain"
                      />
                    ) : (
                      <div className="flex items-center gap-1.5 font-extrabold text-sm text-slate-900">
                        <Shield className="w-4 h-4" style={{ color: previewColor }} aria-hidden="true" />
                        <span>{displayBrand}</span>
                      </div>
                    )}
                  </div>
                  <span className="text-[10px] font-mono text-slate-400">RPT-YYYYMMDD-XXXXXX</span>
                </div>

                <div className="h-1.5 rounded-full" style={{ backgroundColor: previewColor }} />

                <div className="space-y-1">
                  <h3 className="text-base font-extrabold tracking-tight" style={{ color: previewColor }}>
                    Website Security Assessment Report
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    Automated Defensive Posture, Infrastructure &amp; Vulnerability Analysis
                  </p>
                </div>

                <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 text-[11px] space-y-1">
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-500">Prepared By:</span>
                    <span className="font-bold text-slate-900 truncate">{displayBrand}</span>
                  </div>
                  <div className="flex justify-between gap-2">
                    <span className="text-slate-500">Assessed Target:</span>
                    <span className="font-semibold text-slate-800">https://client-domain.example</span>
                  </div>
                </div>

                <div className="p-4 rounded-xl border border-slate-200 flex items-center justify-between gap-3">
                  <div>
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400 block">
                      Posture Score
                    </span>
                    <span className="text-2xl font-black text-slate-900">94 / 100</span>
                  </div>
                  <span
                    className="px-3 py-1.5 rounded-lg text-white font-bold text-xs"
                    style={{ backgroundColor: previewColor }}
                  >
                    Good Posture
                  </span>
                </div>

                <div className="pt-3 border-t border-slate-200 text-[10px] text-slate-500 flex items-center justify-between gap-2 font-mono">
                  <span className="truncate">{displayFooter}</span>
                  <span className="shrink-0">Page 1 of 6</span>
                </div>
              </div>
            </div>
          </div>
            )}
          </>
        )}
      </div>

      {/* Delete Logo Modal */}
      {deleteLogoConfirmOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-logo-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
        >
          <div
            className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
            onClick={() => {
              if (!uploadingLogo) setDeleteLogoConfirmOpen(false);
            }}
            aria-hidden="true"
          />
          <div className="relative z-10 w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] p-6 shadow-[var(--dashboard-shadow)] space-y-4">
            <div className="flex items-start justify-between gap-3">
              <h2 id="delete-logo-title" className="text-base font-bold text-[var(--dashboard-text-primary)]">
                Remove Custom Agency Logo?
              </h2>
              <button
                type="button"
                disabled={uploadingLogo}
                onClick={() => setDeleteLogoConfirmOpen(false)}
                aria-label="Close modal"
                className="p-1 text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
            <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
              Future and recompiled PDF reports will fall back to the default SiteSecura vector mark until you upload a new custom logo.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={uploadingLogo}
                onClick={() => setDeleteLogoConfirmOpen(false)}
                className="h-9 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={uploadingLogo}
                onClick={() => void handleConfirmDeleteLogo()}
                className="h-9 px-4 rounded-xl bg-[var(--dashboard-critical)] text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
              >
                {uploadingLogo ? "Removing..." : "Remove Logo"}
              </button>
            </div>
          </div>
        </div>
      )}

      <UpgradeModal
        isOpen={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        contextType="white_label"
        featureName="Agency White-Labeling"
        recommendedPlan="agency"
      />
    </DashboardLayout>
  );
}
