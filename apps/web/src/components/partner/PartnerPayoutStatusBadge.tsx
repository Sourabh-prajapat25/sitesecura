"use client";

import React from "react";
import {
  AlertTriangle,
  Ban,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  PauseCircle,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import type { PartnerPayoutProfileStatus, PartnerPayoutStatus } from "@/types";

const PAYOUT_STATUS_META: Record<
  PartnerPayoutStatus,
  {
    label: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
    Icon: LucideIcon;
  }
> = {
  draft: {
    label: "Draft",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
    Icon: FileText,
  },
  pending_review: {
    label: "Pending Review",
    bgClass: "bg-amber-50",
    textClass: "text-amber-800",
    borderClass: "border-amber-200",
    Icon: Clock,
  },
  approved: {
    label: "Approved (Unpaid)",
    bgClass: "bg-sky-50",
    textClass: "text-sky-800",
    borderClass: "border-sky-200",
    Icon: CheckCircle2,
  },
  processing: {
    label: "Processing Transfer",
    bgClass: "bg-indigo-50",
    textClass: "text-indigo-800",
    borderClass: "border-indigo-200",
    Icon: Loader2,
  },
  paid: {
    label: "Paid",
    bgClass: "bg-emerald-50",
    textClass: "text-emerald-800",
    borderClass: "border-emerald-200",
    Icon: CheckCircle2,
  },
  rejected: {
    label: "Rejected",
    bgClass: "bg-red-50",
    textClass: "text-red-800",
    borderClass: "border-red-200",
    Icon: XCircle,
  },
  failed: {
    label: "Transfer Failed",
    bgClass: "bg-rose-50",
    textClass: "text-rose-800",
    borderClass: "border-rose-200",
    Icon: AlertTriangle,
  },
  cancelled: {
    label: "Cancelled",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
    Icon: Ban,
  },
  on_hold: {
    label: "On Hold",
    bgClass: "bg-orange-50",
    textClass: "text-orange-800",
    borderClass: "border-orange-200",
    Icon: PauseCircle,
  },
};

const PROFILE_STATUS_META: Record<
  PartnerPayoutProfileStatus,
  {
    label: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
  }
> = {
  not_submitted: {
    label: "Not Submitted",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
  },
  pending_review: {
    label: "Pending Verification",
    bgClass: "bg-amber-50",
    textClass: "text-amber-800",
    borderClass: "border-amber-200",
  },
  verified: {
    label: "Verified",
    bgClass: "bg-emerald-50",
    textClass: "text-emerald-800",
    borderClass: "border-emerald-200",
  },
  rejected: {
    label: "Rejected",
    bgClass: "bg-red-50",
    textClass: "text-red-800",
    borderClass: "border-red-200",
  },
  needs_update: {
    label: "Update Needed",
    bgClass: "bg-orange-50",
    textClass: "text-orange-800",
    borderClass: "border-orange-200",
  },
};

export function PartnerPayoutStatusBadge({
  status,
  className = "",
}: {
  status: PartnerPayoutStatus;
  className?: string;
}) {
  const cfg = PAYOUT_STATUS_META[status] || PAYOUT_STATUS_META.pending_review;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${cfg.bgClass} ${cfg.textClass} ${cfg.borderClass} ${className}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}

export function PartnerPayoutProfileStatusBadge({
  status,
  className = "",
}: {
  status: PartnerPayoutProfileStatus;
  className?: string;
}) {
  const cfg = PROFILE_STATUS_META[status] || PROFILE_STATUS_META.not_submitted;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border whitespace-nowrap ${cfg.bgClass} ${cfg.textClass} ${cfg.borderClass} ${className}`}
    >
      <span>{cfg.label}</span>
    </span>
  );
}
