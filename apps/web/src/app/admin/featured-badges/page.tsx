"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  Award,
  CheckCircle2,
  Code2,
  Edit3,
  ExternalLink,
  Eye,
  EyeOff,
  Globe,
  Image as ImageIcon,
  Loader2,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import { AdminLayout } from "@/components/AdminLayout";
import { useToast } from "@/components/ui/Toast";
import {
  api,
  FeaturedBadgeAdminItem,
  FeaturedBadgeAssetType,
  FeaturedBadgeCreateInput,
  FeaturedBadgeSnippetParseResponse,
  FeaturedBadgeSummaryCounts,
  FeaturedBadgeSurfaceTheme,
  FeaturedBadgeVerificationStatus,
} from "@/lib/api";

const ASSET_TYPE_LABELS: Record<FeaturedBadgeAssetType, string> = {
  uploaded_asset: "Uploaded Asset",
  custom_emblem_text: "Custom Emblem + Text",
  text_pill: "Text-Only Pill",
  external_url: "External Image URL",
  parsed_snippet: "Parsed Snippet",
};

const VERIFICATION_STYLES: Record<
  FeaturedBadgeVerificationStatus,
  { label: string; className: string }
> = {
  verified_live: {
    label: "Verified Live",
    className: "bg-emerald-950/70 text-emerald-300 border-emerald-800/80",
  },
  pending_listing: {
    label: "Pending Listing",
    className: "bg-amber-950/70 text-amber-300 border-amber-800/80",
  },
  needs_review: {
    label: "Needs Review",
    className: "bg-orange-950/70 text-orange-300 border-orange-800/80",
  },
  unavailable: {
    label: "Unavailable",
    className: "bg-red-950/70 text-red-300 border-red-800/80",
  },
  unverified: {
    label: "Unverified",
    className: "bg-slate-800 text-slate-300 border-slate-700",
  },
};

function safeHttpsUrlOrNull(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    return parsed.protocol === "https:" ? trimmed : null;
  } catch {
    return null;
  }
}

function safeImageSrc(raw: string | null | undefined): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed) return null;
  if (trimmed.startsWith("/api/v1/media/featured-badges/")) {
    return trimmed;
  }
  return safeHttpsUrlOrNull(trimmed);
}

function slugifyPlatform(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9-]+/g, "-")
    .replace(/-{2,}/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 100);
}

interface PreviewPillProps {
  badge: {
    platform_name: string;
    slug: string;
    eyebrow_text: string | null;
    asset_type: FeaturedBadgeAssetType;
    image_url?: string | null;
    alt_text: string;
    surface_theme: FeaturedBadgeSurfaceTheme;
    custom_emblem_json?: Record<string, any> | null;
  };
  canvasMode: "light" | "dark";
}

function AdminBadgePreviewPill({ badge, canvasMode }: PreviewPillProps) {
  const [imgFailed, setImgFailed] = useState(false);

  const imgUrl = safeImageSrc(badge.image_url);
  useEffect(() => {
    setImgFailed(false);
  }, [imgUrl, badge.asset_type]);

  const effectiveDark =
    badge.surface_theme === "dark" ||
    (badge.surface_theme === "auto" && canvasMode === "dark");

  const pillSurface = effectiveDark
    ? "bg-[#081426] border-[#1E3354] text-white"
    : "bg-white border-[#DCE7F5] text-[#0F172A]";
  const eyebrowClass = effectiveDark ? "text-sky-300/90" : "text-[#475569]";

  const customCfg = badge.custom_emblem_json || {};
  const emblemKind = customCfg.emblem_kind;

  if (
    !imgFailed &&
    imgUrl &&
    (badge.asset_type === "uploaded_asset" ||
      badge.asset_type === "external_url" ||
      badge.asset_type === "parsed_snippet")
  ) {
    return (
      <div
        className={`inline-flex h-11 max-w-[210px] items-center justify-center rounded-xl border px-3 shadow-sm ${pillSurface}`}
      >
        <img
          src={imgUrl}
          alt={badge.alt_text || badge.platform_name}
          onError={() => setImgFailed(true)}
          className="max-h-7 w-auto max-w-[172px] object-contain"
        />
      </div>
    );
  }

  return (
    <div
      className={`inline-flex h-11 max-w-[230px] items-center gap-2.5 rounded-xl border px-3.5 shadow-sm ${pillSurface}`}
    >
      {emblemKind === "launched_tools" ? (
        <span
          className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md"
          style={{ backgroundColor: customCfg.accent_bg || "#C6F94E" }}
          aria-hidden="true"
        >
          <svg width="13" height="13" viewBox="128 120 264 264">
            <path d="M214 120 L392 120 L392 298 Z" fill="#15170F" />
            <path
              d="M156 356 L322 190"
              stroke="#15170F"
              strokeWidth="78"
              fill="none"
            />
          </svg>
        </span>
      ) : imgUrl && !imgFailed ? (
        <img
          src={imgUrl}
          alt=""
          onError={() => setImgFailed(true)}
          className="h-5 w-5 shrink-0 rounded object-contain"
        />
      ) : (
        <span
          className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-[11px] font-bold ${
            effectiveDark
              ? "bg-sky-500/20 text-sky-300"
              : "bg-[#EAF2FF] text-[#0866E9]"
          }`}
          aria-hidden="true"
        >
          {(customCfg.monogram || badge.platform_name.slice(0, 1) || "S").toUpperCase()}
        </span>
      )}

      <div className="min-w-0 leading-tight text-left">
        {badge.eyebrow_text && (
          <div
            className={`truncate text-[9px] font-semibold uppercase tracking-[0.08em] ${eyebrowClass}`}
          >
            {badge.eyebrow_text}
          </div>
        )}
        <div className="truncate text-xs font-bold">
          {customCfg.display_title || badge.platform_name}
        </div>
      </div>
    </div>
  );
}

interface BadgeFormState {
  platform_name: string;
  slug: string;
  eyebrow_text: string;
  listing_url: string;
  asset_type: FeaturedBadgeAssetType;
  badge_image_path: string;
  external_image_url: string;
  alt_text: string;
  surface_theme: FeaturedBadgeSurfaceTheme;
  open_in_new_tab: boolean;
  rel_policy: string;
  display_order: number;
  is_active: boolean;
  verification_status: FeaturedBadgeVerificationStatus;
  verification_notes: string;
  embed_snippet_raw: string;
  custom_display_title: string;
  custom_emblem_kind: string;
}

const EMPTY_FORM: BadgeFormState = {
  platform_name: "",
  slug: "",
  eyebrow_text: "Featured on",
  listing_url: "",
  asset_type: "text_pill",
  badge_image_path: "",
  external_image_url: "",
  alt_text: "",
  surface_theme: "light",
  open_in_new_tab: true,
  rel_policy: "noopener noreferrer",
  display_order: 0,
  is_active: false,
  verification_status: "unverified",
  verification_notes: "",
  embed_snippet_raw: "",
  custom_display_title: "",
  custom_emblem_kind: "monogram",
};

export default function AdminFeaturedBadgesPage() {
  const { toast } = useToast();

  const [badges, setBadges] = useState<FeaturedBadgeAdminItem[]>([]);
  const [summary, setSummary] = useState<FeaturedBadgeSummaryCounts>({
    total: 0,
    active: 0,
    pending_verification: 0,
    needs_review_or_unavailable: 0,
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [previewCanvas, setPreviewCanvas] = useState<"light" | "dark">("light");
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [reorderingId, setReorderingId] = useState<string | null>(null);
  const [revalidating, setRevalidating] = useState(false);

  // Modal state
  const [modalOpen, setModalOpen] = useState(false);
  const [editingBadge, setEditingBadge] = useState<FeaturedBadgeAdminItem | null>(
    null
  );
  const [form, setForm] = useState<BadgeFormState>(EMPTY_FORM);
  const [slugTouched, setSlugTouched] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploadingAsset, setUploadingAsset] = useState(false);

  // Snippet helper state inside modal
  const [parsingSnippet, setParsingSnippet] = useState(false);
  const [parsedPreview, setParsedPreview] =
    useState<FeaturedBadgeSnippetParseResponse | null>(null);

  // Confirmation dialogs
  const [activateWarningBadge, setActivateWarningBadge] =
    useState<FeaturedBadgeAdminItem | null>(null);
  const [deleteTarget, setDeleteTarget] =
    useState<FeaturedBadgeAdminItem | null>(null);
  const [deleting, setDeleting] = useState(false);

  const loadBadges = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await api.getAdminFeaturedBadges();
      setBadges(data.items || []);
      setSummary(
        data.summary || {
          total: 0,
          active: 0,
          pending_verification: 0,
          needs_review_or_unavailable: 0,
        }
      );
    } catch (err: any) {
      setError(err?.message || "Failed to load Featured On directory badges.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBadges();
  }, [loadBadges]);

  const activeBadges = useMemo(
    () => badges.filter((b) => b.is_active),
    [badges]
  );

  const openCreateModal = () => {
    setEditingBadge(null);
    setForm({
      ...EMPTY_FORM,
      display_order: badges.length,
    });
    setSlugTouched(false);
    setFormError(null);
    setParsedPreview(null);
    setModalOpen(true);
  };

  const openEditModal = (badge: FeaturedBadgeAdminItem) => {
    setEditingBadge(badge);
    setForm({
      platform_name: badge.platform_name,
      slug: badge.slug,
      eyebrow_text: badge.eyebrow_text || "",
      listing_url: badge.listing_url,
      asset_type: badge.asset_type,
      badge_image_path: badge.badge_image_path || "",
      external_image_url: badge.external_image_url || "",
      alt_text: badge.alt_text,
      surface_theme: badge.surface_theme,
      open_in_new_tab: badge.open_in_new_tab,
      rel_policy: badge.rel_policy || "noopener noreferrer",
      display_order: badge.display_order,
      is_active: badge.is_active,
      verification_status: badge.verification_status,
      verification_notes: badge.verification_notes || "",
      embed_snippet_raw: badge.embed_snippet_raw || "",
      custom_display_title:
        badge.custom_emblem_json?.display_title || badge.platform_name,
      custom_emblem_kind: badge.custom_emblem_json?.emblem_kind || "monogram",
    });
    setSlugTouched(true);
    setFormError(null);
    setParsedPreview(null);
    setModalOpen(true);
  };

  const handleUploadFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFormError(null);
    setUploadingAsset(true);
    try {
      const res = await api.uploadAdminFeaturedBadgeAsset(file);
      setForm((prev) => ({
        ...prev,
        badge_image_path: res.storage_key,
        asset_type:
          prev.asset_type === "text_pill" || prev.asset_type === "external_url"
            ? "uploaded_asset"
            : prev.asset_type,
      }));
      toast.success(
        "Badge asset uploaded",
        `${res.mime_type} (${Math.round(res.file_size / 1024)} KB) validated and stored safely.`
      );
    } catch (err: any) {
      setFormError(err?.message || "Failed to validate and upload badge image.");
    } finally {
      setUploadingAsset(false);
      e.target.value = "";
    }
  };

  const handleParseSnippet = async () => {
    if (!form.embed_snippet_raw.trim()) {
      setFormError("Paste an HTML snippet first before parsing.");
      return;
    }
    setFormError(null);
    setParsingSnippet(true);
    try {
      const parsed = await api.parseAdminFeaturedBadgeSnippet(
        form.embed_snippet_raw
      );
      setParsedPreview(parsed);
      setForm((prev) => ({
        ...prev,
        listing_url: parsed.listing_url || prev.listing_url,
        external_image_url: parsed.image_url || prev.external_image_url,
        alt_text: parsed.alt_text || prev.alt_text,
        asset_type: parsed.has_image ? "parsed_snippet" : "text_pill",
      }));
      toast.success(
        "Snippet parsed safely",
        "Extracted HTTPS URLs and metadata without saving executable HTML."
      );
    } catch (err: any) {
      setParsedPreview(null);
      setFormError(err?.message || "Failed to parse HTML snippet.");
    } finally {
      setParsingSnippet(false);
    }
  };

  const handleSaveForm = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);

    if (!form.platform_name.trim() || form.platform_name.trim().length < 2) {
      setFormError("Platform name must be at least 2 characters.");
      return;
    }
    const validListing = safeHttpsUrlOrNull(form.listing_url);
    if (!validListing) {
      setFormError("Listing URL must be a valid HTTPS URL (https://...).");
      return;
    }
    if (form.asset_type === "uploaded_asset" && !form.badge_image_path.trim()) {
      setFormError("Upload a PNG, WebP, JPG, or sanitized SVG asset first.");
      return;
    }
    if (
      form.asset_type === "external_url" &&
      !safeHttpsUrlOrNull(form.external_image_url)
    ) {
      setFormError("External image URL must be a valid HTTPS URL.");
      return;
    }
    if (
      form.asset_type === "parsed_snippet" &&
      !form.badge_image_path.trim() &&
      !safeHttpsUrlOrNull(form.external_image_url)
    ) {
      setFormError(
        "Parsed snippet mode requires a valid HTTPS image URL or uploaded asset."
      );
      return;
    }

    const customMeta =
      editingBadge?.custom_emblem_json ||
      form.asset_type === "custom_emblem_text" ||
      form.asset_type === "text_pill"
        ? {
            ...(editingBadge?.custom_emblem_json || {}),
            display_title:
              form.custom_display_title.trim() || form.platform_name.trim(),
            emblem_kind: form.custom_emblem_kind || "monogram",
          }
        : undefined;

    const payload: FeaturedBadgeCreateInput = {
      platform_name: form.platform_name.trim(),
      slug: (form.slug.trim() || slugifyPlatform(form.platform_name)).trim(),
      eyebrow_text: form.eyebrow_text.trim() || null,
      listing_url: validListing,
      asset_type: form.asset_type,
      badge_image_path: form.badge_image_path.trim() || null,
      external_image_url: form.external_image_url.trim()
        ? form.external_image_url.trim()
        : null,
      alt_text:
        form.alt_text.trim() || `Featured on ${form.platform_name.trim()}`,
      surface_theme: form.surface_theme,
      open_in_new_tab: form.open_in_new_tab,
      rel_policy: form.rel_policy.trim() || "noopener noreferrer",
      display_order: Number(form.display_order) || 0,
      is_active: form.is_active,
      verification_status: form.verification_status,
      verification_notes: form.verification_notes.trim() || null,
      embed_snippet_raw: form.embed_snippet_raw.trim() || null,
      custom_emblem_json: customMeta ?? null,
    };

    try {
      setSaving(true);
      if (editingBadge) {
        await api.updateAdminFeaturedBadge(editingBadge.id, payload);
        toast.success(
          "Badge updated",
          `${payload.platform_name} saved and audit logged.`
        );
      } else {
        await api.createAdminFeaturedBadge(payload);
        toast.success(
          "Badge created",
          `${payload.platform_name} added (inactive until activated).`
        );
      }
      setModalOpen(false);
      await loadBadges();
    } catch (err: any) {
      setFormError(err?.message || "Failed to save featured badge.");
    } finally {
      setSaving(false);
    }
  };

  const handleVerifyUrl = async (badge: FeaturedBadgeAdminItem) => {
    setVerifyingId(badge.id);
    try {
      const res = await api.verifyAdminFeaturedBadgeUrl(badge.id);
      toast.info(`Verified ${badge.platform_name}`, res.summary);
      await loadBadges();
    } catch (err: any) {
      toast.error(
        `Verification failed (${badge.platform_name})`,
        err?.message || "Unable to verify directory URL."
      );
      await loadBadges();
    } finally {
      setVerifyingId(null);
    }
  };

  const executeToggleActive = async (
    badge: FeaturedBadgeAdminItem,
    nextActive: boolean
  ) => {
    setTogglingId(badge.id);
    try {
      await api.updateAdminFeaturedBadge(badge.id, { is_active: nextActive });
      toast.success(
        nextActive ? "Badge activated" : "Badge deactivated",
        nextActive
          ? `${badge.platform_name} is now active for homepage rendering.`
          : `${badge.platform_name} is now hidden from the homepage.`
      );
      await loadBadges();
    } catch (err: any) {
      toast.error(
        "Status update failed",
        err?.message || "Unable to update homepage visibility."
      );
    } finally {
      setTogglingId(null);
      setActivateWarningBadge(null);
    }
  };

  const handleToggleActiveClick = (badge: FeaturedBadgeAdminItem) => {
    const nextActive = !badge.is_active;
    if (nextActive && badge.verification_status !== "verified_live") {
      setActivateWarningBadge(badge);
      return;
    }
    executeToggleActive(badge, nextActive);
  };

  const handleMoveOrder = async (index: number, direction: -1 | 1) => {
    const targetIdx = index + direction;
    if (targetIdx < 0 || targetIdx >= badges.length) return;
    const reordered = [...badges];
    const [moved] = reordered.splice(index, 1);
    reordered.splice(targetIdx, 0, moved);

    setReorderingId(moved.id);
    try {
      const data = await api.reorderAdminFeaturedBadges(
        reordered.map((b) => b.id)
      );
      setBadges(data.items);
      setSummary(data.summary);
      toast.success("Display order updated");
    } catch (err: any) {
      toast.error("Reorder failed", err?.message || "Could not update order.");
    } finally {
      setReorderingId(null);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteAdminFeaturedBadge(deleteTarget.id);
      toast.success(
        "Badge deleted",
        `${deleteTarget.platform_name} removed and homepage cache notified.`
      );
      setDeleteTarget(null);
      await loadBadges();
    } catch (err: any) {
      toast.error("Delete failed", err?.message || "Unable to delete badge.");
    } finally {
      setDeleting(false);
    }
  };

  const handleManualRevalidate = async () => {
    setRevalidating(true);
    try {
      const res = await api.revalidateAdminFeaturedBadges();
      if (res.revalidated) {
        toast.success("Homepage cache refreshed");
      } else {
        toast.info(
          "Revalidation request skipped/unavailable",
          "Database state is saved; Next.js revalidate URL/secret is optional in local dev."
        );
      }
    } catch (err: any) {
      toast.error("Revalidation failed", err?.message || "Unexpected error.");
    } finally {
      setRevalidating(false);
    }
  };

  const computedModalImageUrl = useMemo(() => {
    if (form.asset_type === "uploaded_asset" && form.badge_image_path.trim()) {
      const clean = form.badge_image_path.trim().replace(/^\/+/, "");
      return clean.startsWith("api/v1/media/") ? `/${clean}` : `/api/v1/media/${clean}`;
    }
    if (
      (form.asset_type === "external_url" ||
        form.asset_type === "parsed_snippet") &&
      form.external_image_url.trim()
    ) {
      return form.external_image_url.trim();
    }
    if (form.badge_image_path.trim()) {
      const clean = form.badge_image_path.trim().replace(/^\/+/, "");
      return clean.startsWith("api/v1/media/") ? `/${clean}` : `/api/v1/media/${clean}`;
    }
    return null;
  }, [form.asset_type, form.badge_image_path, form.external_image_url]);

  return (
    <AdminLayout>
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-sky-500/15 text-sky-400 border border-sky-500/30">
                <Award className="h-5 w-5" />
              </div>
              <h1 className="text-2xl font-bold tracking-tight text-white">
                Featured On Badges
              </h1>
            </div>
            <p className="mt-1.5 text-sm text-slate-400">
              Manage external SaaS directory listings, official badge assets,
              URL verification, and homepage visibility. Distinct from customer{" "}
              <span className="text-slate-300 font-medium">Security Badge Policy</span>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={handleManualRevalidate}
              disabled={revalidating}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-800/80 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 transition-colors disabled:opacity-60"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${revalidating ? "animate-spin" : ""}`}
              />
              Refresh Cache
            </button>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500 transition-colors shadow-sm"
            >
              <Plus className="h-4 w-4" />
              Add Badge
            </button>
          </div>
        </div>

        {/* Summary KPI Cards */}
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
            <div className="text-xs font-medium text-slate-400">Total Badges</div>
            <div className="mt-1.5 text-2xl font-bold text-white">
              {summary.total}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
            <div className="text-xs font-medium text-slate-400">
              Active on Homepage
            </div>
            <div className="mt-1.5 text-2xl font-bold text-emerald-400">
              {summary.active}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
            <div className="text-xs font-medium text-slate-400">
              Pending Verification
            </div>
            <div className="mt-1.5 text-2xl font-bold text-amber-400">
              {summary.pending_verification}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-4">
            <div className="text-xs font-medium text-slate-400">
              Unavailable / Review
            </div>
            <div className="mt-1.5 text-2xl font-bold text-orange-400">
              {summary.needs_review_or_unavailable}
            </div>
          </div>
        </div>

        {/* Admin Live Pill Strip Preview (Phase 2 preview only) */}
        <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-sky-400" />
                Active Homepage Strip Preview ({activeBadges.length} active)
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Admin preview of planned homepage badge pills. Public homepage
                rendering connects in Phase 3.
              </p>
            </div>
            <div className="inline-flex rounded-xl border border-slate-800 bg-slate-900 p-1 text-xs">
              <button
                type="button"
                onClick={() => setPreviewCanvas("light")}
                className={`rounded-lg px-3 py-1 font-medium transition-colors ${
                  previewCanvas === "light"
                    ? "bg-white text-slate-900"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Light Canvas
              </button>
              <button
                type="button"
                onClick={() => setPreviewCanvas("dark")}
                className={`rounded-lg px-3 py-1 font-medium transition-colors ${
                  previewCanvas === "dark"
                    ? "bg-sky-600 text-white"
                    : "text-slate-400 hover:text-white"
                }`}
              >
                Dark Canvas
              </button>
            </div>
          </div>

          <div
            className={`mt-4 rounded-xl border p-4 transition-colors ${
              previewCanvas === "light"
                ? "border-[#DCE7F5] bg-[#F8FBFF]"
                : "border-[#1E3354] bg-[#071426]"
            }`}
          >
            {activeBadges.length === 0 ? (
              <div
                className={`text-xs py-2 text-center ${
                  previewCanvas === "light" ? "text-slate-500" : "text-slate-400"
                }`}
              >
                No badges are currently active. All unverified drafts stay hidden
                from the homepage until explicitly activated.
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-3">
                {activeBadges.map((b) => (
                  <AdminBadgePreviewPill
                    key={b.id}
                    badge={b}
                    canvasMode={previewCanvas}
                  />
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Main Table / States */}
        {loading ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-12 flex flex-col items-center justify-center gap-3 text-slate-400">
            <Loader2 className="h-7 w-7 animate-spin text-sky-400" />
            <p className="text-xs font-medium">Loading directory badges...</p>
          </div>
        ) : error ? (
          <div className="rounded-2xl border border-red-900/60 bg-red-950/30 p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div className="flex items-start gap-3">
              <ShieldAlert className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
              <div>
                <h3 className="text-sm font-semibold text-red-200">
                  Failed to load badges
                </h3>
                <p className="text-xs text-red-300/80 mt-0.5">{error}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={loadBadges}
              className="inline-flex items-center gap-2 rounded-xl bg-red-900/60 hover:bg-red-900 px-3.5 py-2 text-xs font-semibold text-white"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Retry
            </button>
          </div>
        ) : badges.length === 0 ? (
          <div className="rounded-2xl border border-slate-800 bg-slate-950/60 p-12 text-center space-y-3">
            <Award className="h-8 w-8 text-slate-500 mx-auto" />
            <h3 className="text-sm font-semibold text-white">
              No directory badges configured yet
            </h3>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              Add your first external SaaS directory listing or upload an official
              badge asset to prepare it for verification and activation.
            </p>
            <button
              type="button"
              onClick={openCreateModal}
              className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-500"
            >
              <Plus className="h-4 w-4" />
              Add Badge
            </button>
          </div>
        ) : (
          <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-slate-950/60">
            <table className="w-full min-w-[920px] text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-950/90 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="px-4 py-3.5">Preview</th>
                  <th className="px-4 py-3.5">Platform</th>
                  <th className="px-4 py-3.5">Badge Type</th>
                  <th className="px-4 py-3.5">Listing URL</th>
                  <th className="px-4 py-3.5">Verification</th>
                  <th className="px-4 py-3.5">Homepage</th>
                  <th className="px-4 py-3.5">Order</th>
                  <th className="px-4 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {badges.map((badge, idx) => {
                  const vStyle =
                    VERIFICATION_STYLES[badge.verification_status] ||
                    VERIFICATION_STYLES.unverified;
                  const safeHref = safeHttpsUrlOrNull(badge.listing_url);

                  return (
                    <tr
                      key={badge.id}
                      className="hover:bg-slate-900/50 transition-colors"
                    >
                      <td className="px-4 py-3.5">
                        <AdminBadgePreviewPill
                          badge={badge}
                          canvasMode={previewCanvas}
                        />
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="font-semibold text-white">
                          {badge.platform_name}
                        </div>
                        <div className="text-[11px] font-mono text-slate-400">
                          {badge.slug}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <span className="inline-flex items-center rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-medium text-slate-200">
                          {ASSET_TYPE_LABELS[badge.asset_type] || badge.asset_type}
                        </span>
                      </td>
                      <td className="px-4 py-3.5 max-w-[210px]">
                        {safeHref ? (
                          <a
                            href={safeHref}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1.5 text-sky-400 hover:text-sky-300 truncate max-w-[200px]"
                            title={safeHref}
                          >
                            <span className="truncate">{safeHref}</span>
                            <ExternalLink className="h-3 w-3 shrink-0" />
                          </a>
                        ) : (
                          <span className="text-red-400">Invalid URL</span>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex flex-col gap-1 items-start">
                          <span
                            className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${vStyle.className}`}
                          >
                            {vStyle.label}
                          </span>
                          {badge.last_http_status !== null && (
                            <span className="text-[10px] text-slate-400">
                              HTTP {badge.last_http_status}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <button
                          type="button"
                          onClick={() => handleToggleActiveClick(badge)}
                          disabled={togglingId === badge.id}
                          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                            badge.is_active
                              ? "border-emerald-700 bg-emerald-950/70 text-emerald-300 hover:bg-emerald-900/60"
                              : "border-slate-700 bg-slate-900 text-slate-400 hover:text-white"
                          }`}
                        >
                          {togglingId === badge.id ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : badge.is_active ? (
                            <Eye className="h-3 w-3" />
                          ) : (
                            <EyeOff className="h-3 w-3" />
                          )}
                          {badge.is_active ? "Active" : "Inactive"}
                        </button>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="inline-flex items-center gap-1">
                          <span className="w-5 text-center font-mono text-slate-300">
                            {badge.display_order}
                          </span>
                          <button
                            type="button"
                            onClick={() => handleMoveOrder(idx, -1)}
                            disabled={idx === 0 || reorderingId === badge.id}
                            aria-label={`Move ${badge.platform_name} up`}
                            className="rounded-md border border-slate-800 bg-slate-900 p-1 text-slate-400 hover:text-white disabled:opacity-30"
                          >
                            <ArrowUp className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleMoveOrder(idx, 1)}
                            disabled={
                              idx === badges.length - 1 ||
                              reorderingId === badge.id
                            }
                            aria-label={`Move ${badge.platform_name} down`}
                            className="rounded-md border border-slate-800 bg-slate-900 p-1 text-slate-400 hover:text-white disabled:opacity-30"
                          >
                            <ArrowDown className="h-3 w-3" />
                          </button>
                        </div>
                      </td>
                      <td className="px-4 py-3.5 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handleVerifyUrl(badge)}
                            disabled={verifyingId === badge.id}
                            title="Verify live listing URL safely"
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-slate-200 hover:bg-slate-800 disabled:opacity-50"
                          >
                            {verifyingId === badge.id ? (
                              <Loader2 className="h-3 w-3 animate-spin" />
                            ) : (
                              <Globe className="h-3 w-3 text-sky-400" />
                            )}
                            Verify
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditModal(badge)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium text-slate-200 hover:bg-slate-800"
                          >
                            <Edit3 className="h-3 w-3" />
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => setDeleteTarget(badge)}
                            aria-label={`Delete ${badge.platform_name}`}
                            className="inline-flex items-center rounded-lg border border-red-900/60 bg-red-950/30 p-1.5 text-red-300 hover:bg-red-900/50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add / Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-800 bg-slate-900 shadow-2xl">
            <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-800 bg-slate-900/95 px-6 py-4 backdrop-blur">
              <h2 className="text-base font-bold text-white">
                {editingBadge
                  ? `Edit Badge — ${editingBadge.platform_name}`
                  : "Add Directory Badge"}
              </h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                aria-label="Close modal"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveForm} className="space-y-6 p-6 text-xs">
              {formError && (
                <div className="rounded-xl border border-red-800 bg-red-950/50 p-3 text-red-200 flex items-start gap-2">
                  <ShieldAlert className="h-4 w-4 shrink-0 text-red-400 mt-0.5" />
                  <span>{formError}</span>
                </div>
              )}

              {/* Live Form Preview */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/80 p-4 space-y-2">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Live Pill Preview
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div className="rounded-lg border border-[#DCE7F5] bg-[#F8FBFF] p-3 flex items-center justify-center">
                    <AdminBadgePreviewPill
                      badge={{
                        platform_name: form.platform_name || "Directory Name",
                        slug: form.slug || "preview",
                        eyebrow_text: form.eyebrow_text || null,
                        asset_type: form.asset_type,
                        image_url: computedModalImageUrl,
                        alt_text:
                          form.alt_text || form.platform_name || "Preview",
                        surface_theme: form.surface_theme,
                        custom_emblem_json: {
                          ...(editingBadge?.custom_emblem_json || {}),
                          display_title:
                            form.custom_display_title ||
                            form.platform_name ||
                            "Directory Name",
                          emblem_kind: form.custom_emblem_kind,
                        },
                      }}
                      canvasMode="light"
                    />
                  </div>
                  <div className="rounded-lg border border-[#1E3354] bg-[#071426] p-3 flex items-center justify-center">
                    <AdminBadgePreviewPill
                      badge={{
                        platform_name: form.platform_name || "Directory Name",
                        slug: form.slug || "preview",
                        eyebrow_text: form.eyebrow_text || null,
                        asset_type: form.asset_type,
                        image_url: computedModalImageUrl,
                        alt_text:
                          form.alt_text || form.platform_name || "Preview",
                        surface_theme: form.surface_theme,
                        custom_emblem_json: {
                          ...(editingBadge?.custom_emblem_json || {}),
                          display_title:
                            form.custom_display_title ||
                            form.platform_name ||
                            "Directory Name",
                          emblem_kind: form.custom_emblem_kind,
                        },
                      }}
                      canvasMode="dark"
                    />
                  </div>
                </div>
              </div>

              {/* Snippet Helper */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-white flex items-center gap-1.5">
                    <Code2 className="h-4 w-4 text-sky-400" />
                    Official HTML Snippet Extractor (Non-Executable)
                  </span>
                  <button
                    type="button"
                    onClick={handleParseSnippet}
                    disabled={parsingSnippet}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 px-3 py-1.5 font-semibold text-sky-300 border border-slate-700"
                  >
                    {parsingSnippet && (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    )}
                    Parse & Extract
                  </button>
                </div>
                <textarea
                  rows={3}
                  value={form.embed_snippet_raw}
                  onChange={(e) =>
                    setForm((prev) => ({
                      ...prev,
                      embed_snippet_raw: e.target.value,
                    }))
                  }
                  placeholder='<a href="https://example.com/item/sitesecura" target="_blank" rel="noopener noreferrer"><img src="https://example.com/badge.svg" alt="Listed on Example" /></a>'
                  className="w-full rounded-xl border border-slate-800 bg-slate-900 px-3 py-2 font-mono text-[11px] text-slate-200 placeholder:text-slate-600 focus:border-sky-500 focus:outline-none"
                />
                {parsedPreview && (
                  <div className="rounded-lg border border-emerald-900/70 bg-emerald-950/30 p-3 text-[11px] space-y-1 text-emerald-200">
                    <div className="font-semibold flex items-center gap-1.5">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      Extracted Structured Fields ({parsedPreview.recommended_asset_type})
                    </div>
                    <div>Listing: {parsedPreview.listing_url}</div>
                    <div>Image: {parsedPreview.image_url || "(None — text pill)"}</div>
                    <div>Alt: {parsedPreview.alt_text || "(None)"}</div>
                    {parsedPreview.warnings.map((w, i) => (
                      <div key={i} className="text-amber-300">
                        • {w}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Basic Information */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Platform Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={form.platform_name}
                    onChange={(e) => {
                      const val = e.target.value;
                      setForm((prev) => ({
                        ...prev,
                        platform_name: val,
                        slug: slugTouched ? prev.slug : slugifyPlatform(val),
                      }));
                    }}
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Unique Slug *
                  </label>
                  <input
                    type="text"
                    required
                    value={form.slug}
                    onChange={(e) => {
                      setSlugTouched(true);
                      setForm((prev) => ({ ...prev, slug: e.target.value }));
                    }}
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-white focus:border-sky-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Eyebrow Label
                  </label>
                  <input
                    type="text"
                    value={form.eyebrow_text}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        eyebrow_text: e.target.value,
                      }))
                    }
                    placeholder="Featured on / Listed on"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Alt Text *
                  </label>
                  <input
                    type="text"
                    value={form.alt_text}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, alt_text: e.target.value }))
                    }
                    placeholder="Featured on ToolDirs"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Destination Listing URL (HTTPS only) *
                  </label>
                  <input
                    type="url"
                    required
                    value={form.listing_url}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        listing_url: e.target.value,
                      }))
                    }
                    placeholder="https://example.com/tools/sitesecura"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  />
                </div>
              </div>

              {/* Appearance & Assets */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Badge Format *
                  </label>
                  <select
                    value={form.asset_type}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        asset_type: e.target.value as FeaturedBadgeAssetType,
                      }))
                    }
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  >
                    <option value="uploaded_asset">Uploaded Asset (PNG/WebP/SVG)</option>
                    <option value="custom_emblem_text">Custom Emblem + Text</option>
                    <option value="text_pill">Text-Only Pill</option>
                    <option value="external_url">External HTTPS Image URL</option>
                    <option value="parsed_snippet">Parsed Snippet Asset</option>
                  </select>
                </div>
                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Surface Theme
                  </label>
                  <select
                    value={form.surface_theme}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        surface_theme: e.target
                          .value as FeaturedBadgeSurfaceTheme,
                      }))
                    }
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  >
                    <option value="light">Light Pill</option>
                    <option value="dark">Dark Pill</option>
                    <option value="auto">Auto (Match Surface)</option>
                  </select>
                </div>

                <div className="sm:col-span-2">
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Upload Managed Badge Image (PNG/WebP/JPG &le; 1 MB or sanitized SVG &le; 100 KB)
                  </label>
                  <div className="flex flex-wrap items-center gap-3">
                    <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3.5 py-2 font-semibold text-white hover:bg-slate-700">
                      {uploadingAsset ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Upload className="h-3.5 w-3.5 text-sky-400" />
                      )}
                      {uploadingAsset ? "Validating..." : "Choose Badge File"}
                      <input
                        type="file"
                        accept=".png,.webp,.jpg,.jpeg,.svg,image/png,image/webp,image/jpeg,image/svg+xml"
                        onChange={handleUploadFile}
                        className="sr-only"
                      />
                    </label>
                    {form.badge_image_path && (
                      <span className="inline-flex items-center gap-1.5 rounded-lg bg-slate-950 border border-slate-800 px-2.5 py-1 font-mono text-[11px] text-emerald-300">
                        <ImageIcon className="h-3 w-3" />
                        {form.badge_image_path}
                      </span>
                    )}
                  </div>
                </div>

                <div className="sm:col-span-2">
                  <label className="block font-medium text-slate-300 mb-1.5">
                    External Image URL (HTTPS only)
                  </label>
                  <input
                    type="url"
                    value={form.external_image_url}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        external_image_url: e.target.value,
                      }))
                    }
                    placeholder="https://img.example.com/badge.svg"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                  />
                </div>

                {(form.asset_type === "custom_emblem_text" ||
                  form.asset_type === "text_pill") && (
                  <>
                    <div>
                      <label className="block font-medium text-slate-300 mb-1.5">
                        Pill Display Title
                      </label>
                      <input
                        type="text"
                        value={form.custom_display_title}
                        onChange={(e) =>
                          setForm((prev) => ({
                            ...prev,
                            custom_display_title: e.target.value,
                          }))
                        }
                        placeholder="e.g. Listed on Launchtory"
                        className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block font-medium text-slate-300 mb-1.5">
                        Emblem Style
                      </label>
                      <select
                        value={form.custom_emblem_kind}
                        onChange={(e) =>
                          setForm((prev) => ({
                            ...prev,
                            custom_emblem_kind: e.target.value,
                          }))
                        }
                        className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                      >
                        <option value="monogram">Clean Monogram</option>
                        <option value="launched_tools">Launched.tools Vector Mark</option>
                        <option value="tooldirs">ToolDirs Frame</option>
                      </select>
                    </div>
                  </>
                )}
              </div>

              {/* Publishing Controls */}
              <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 space-y-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <div>
                    <label className="block font-medium text-slate-300 mb-1.5">
                      Verification Status
                    </label>
                    <select
                      value={form.verification_status}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          verification_status: e.target
                            .value as FeaturedBadgeVerificationStatus,
                        }))
                      }
                      className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                    >
                      <option value="unverified">Unverified</option>
                      <option value="pending_listing">Pending Listing</option>
                      <option value="verified_live">Verified Live</option>
                      <option value="needs_review">Needs Review</option>
                      <option value="unavailable">Unavailable</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-medium text-slate-300 mb-1.5">
                      Display Order
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={10000}
                      value={form.display_order}
                      onChange={(e) =>
                        setForm((prev) => ({
                          ...prev,
                          display_order: Number(e.target.value) || 0,
                        }))
                      }
                      className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-white focus:border-sky-500 focus:outline-none"
                    />
                  </div>
                  <div className="flex flex-col justify-end gap-2">
                    <label className="inline-flex items-center gap-2 cursor-pointer text-white font-medium">
                      <input
                        type="checkbox"
                        checked={form.is_active}
                        onChange={(e) =>
                          setForm((prev) => ({
                            ...prev,
                            is_active: e.target.checked,
                          }))
                        }
                        className="h-4 w-4 rounded border-slate-700 bg-slate-900 text-sky-500"
                      />
                      Active on Homepage
                    </label>
                    <label className="inline-flex items-center gap-2 cursor-pointer text-slate-300">
                      <input
                        type="checkbox"
                        checked={form.open_in_new_tab}
                        onChange={(e) =>
                          setForm((prev) => ({
                            ...prev,
                            open_in_new_tab: e.target.checked,
                          }))
                        }
                        className="h-4 w-4 rounded border-slate-700 bg-slate-900 text-sky-500"
                      />
                      Open in new tab
                    </label>
                  </div>
                </div>

                {form.is_active &&
                  form.verification_status !== "verified_live" && (
                    <div className="rounded-lg border border-amber-700/80 bg-amber-950/40 p-2.5 text-[11px] text-amber-200 flex items-start gap-2">
                      <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
                      <span>
                        Listing status is currently{" "}
                        <strong>{form.verification_status}</strong>. Activating
                        will mark this badge ready for homepage display once
                        Phase 3 connects.
                      </span>
                    </div>
                  )}

                <div>
                  <label className="block font-medium text-slate-300 mb-1.5">
                    Administrator Verification Notes (Private — Never Shown Publicly)
                  </label>
                  <textarea
                    rows={3}
                    value={form.verification_notes}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        verification_notes: e.target.value,
                      }))
                    }
                    className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-slate-200 focus:border-sky-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-3 border-t border-slate-800 pt-4">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-xl border border-slate-700 bg-slate-800 px-4 py-2 font-semibold text-slate-200 hover:bg-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 rounded-xl bg-sky-600 px-5 py-2 font-semibold text-white hover:bg-sky-500 disabled:opacity-60"
                >
                  {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  {editingBadge ? "Save Changes" : "Create Badge"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Activation Safety Confirmation Modal */}
      {activateWarningBadge && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-amber-800/70 bg-slate-900 p-6 shadow-2xl space-y-4">
            <div className="flex items-start gap-3">
              <AlertTriangle className="h-6 w-6 text-amber-400 shrink-0" />
              <div>
                <h3 className="text-sm font-bold text-white">
                  Activate Unverified Directory Badge?
                </h3>
                <p className="mt-1.5 text-xs text-slate-300 leading-relaxed">
                  <strong>{activateWarningBadge.platform_name}</strong>{" "}
                  currently has verification status{" "}
                  <span className="font-mono text-amber-300">
                    {activateWarningBadge.verification_status}
                  </span>
                  {activateWarningBadge.last_http_status
                    ? ` (HTTP ${activateWarningBadge.last_http_status})`
                    : ""}
                  . Only activate if you have confirmed the listing URL or need
                  temporary reciprocal verification.
                </p>
              </div>
            </div>
            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setActivateWarningBadge(null)}
                className="rounded-xl border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700"
              >
                Keep Inactive
              </button>
              <button
                type="button"
                onClick={() => executeToggleActive(activateWarningBadge, true)}
                className="rounded-xl bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-500"
              >
                Activate Anyway
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border border-red-900/70 bg-slate-900 p-6 shadow-2xl space-y-4">
            <div className="flex items-start gap-3">
              <Trash2 className="h-6 w-6 text-red-400 shrink-0" />
              <div>
                <h3 className="text-sm font-bold text-white">
                  Delete {deleteTarget.platform_name}?
                </h3>
                <p className="mt-1.5 text-xs text-slate-300 leading-relaxed">
                  Deleting this record permanently removes it from the database
                  and triggers homepage cache revalidation, removing it from the
                  public homepage once Phase 3 is active.
                </p>
              </div>
            </div>
            <div className="flex justify-end gap-2.5 pt-2">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="rounded-xl border border-slate-700 bg-slate-800 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmDelete}
                disabled={deleting}
                className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-xs font-semibold text-white hover:bg-red-500 disabled:opacity-60"
              >
                {deleting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Delete Badge
              </button>
            </div>
          </div>
        </div>
      )}
    </AdminLayout>
  );
}
