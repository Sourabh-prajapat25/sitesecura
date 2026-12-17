"use client";

import React from "react";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock,
  FileText,
  PauseCircle,
  RefreshCw,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import type { PartnerPayoutProfileStatus, PartnerPayoutStatus } from "@/types";

const ADMIN_PAYOUT_STATUS_META: Record<
  PartnerPayoutStatus,
  {
    label: string;
    badgeClass: string;
    Icon: LucideIcon;
  }
> = {
  draft: { label: "Draft", badgeClass: "bg-slate-800 text-slate-200 border-slate-700", Icon: FileText },
  pending_review: { label: "Pending Review", badgeClass: "bg-amber-950/70 text-amber-200 border-amber-700/70", Icon: Clock },
  approved: { label: "Approved", badgeClass: "bg-sky-950/70 text-sky-200 border-sky-700/70", Icon: CheckCircle2 },
  processing: { label: "Processing", badgeClass: "bg-indigo-950/70 text-indigo-200 border-indigo-700/70", Icon: RefreshCw },
  paid: { label: "Paid", badgeClass: "bg-emerald-950/70 text-emerald-200 border-emerald-700/70", Icon: CheckCircle2 },
  rejected: { label: "Rejected", badgeClass: "bg-red-950/70 text-red-200 border-red-700/70", Icon: XCircle },
  failed: { label: "Failed", badgeClass: "bg-rose-950/70 text-rose-200 border-rose-700/70", Icon: AlertTriangle },
  cancelled: { label: "Cancelled", badgeClass: "bg-slate-800 text-slate-300 border-slate-700", Icon: Ban },
  on_hold: { label: "On Hold", badgeClass: "bg-orange-950/70 text-orange-200 border-orange-700/70", Icon: PauseCircle },
};

const ADMIN_PROFILE_STATUS_META: Record<
  PartnerPayoutProfileStatus,
  { label: string; badgeClass: string }
> = {
  not_submitted: { label: "Not Submitted", badgeClass: "bg-slate-800 text-slate-300 border-slate-700" },
  pending_review: { label: "Pending Verification", badgeClass: "bg-amber-950/70 text-amber-200 border-amber-700/70" },
  verified: { label: "Verified", badgeClass: "bg-emerald-950/70 text-emerald-200 border-emerald-700/70" },
  rejected: { label: "Rejected", badgeClass: "bg-red-950/70 text-red-200 border-red-700/70" },
  needs_update: { label: "Needs Update", badgeClass: "bg-orange-950/70 text-orange-200 border-orange-700/70" },
};

export function AdminPartnerPayoutStatusBadge({
  status,
  className = "",
}: {
  status: PartnerPayoutStatus;
  className?: string;
}) {
  const cfg = ADMIN_PAYOUT_STATUS_META[status] || ADMIN_PAYOUT_STATUS_META.pending_review;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${cfg.badgeClass} ${className}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function AdminPartnerPayoutProfileStatusBadge({
  status,
  className = "",
}: {
  status: PartnerPayoutProfileStatus;
  className?: string;
}) {
  const cfg = ADMIN_PROFILE_STATUS_META[status] || ADMIN_PROFILE_STATUS_META.pending_review;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${cfg.badgeClass} ${className}`}
    >
      <span>{cfg.label}</span>
    </span>
  );
}
