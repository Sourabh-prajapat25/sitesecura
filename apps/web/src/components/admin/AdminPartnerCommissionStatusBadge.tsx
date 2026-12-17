"use client";

import React from "react";
import {
  CheckCircle2,
  Clock,
  PauseCircle,
  RotateCcw,
  SlidersHorizontal,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import type { PartnerCommissionEntryType, PartnerCommissionStatus } from "@/types";

const ADMIN_COMMISSION_STATUS_META: Record<
  PartnerCommissionStatus,
  {
    label: string;
    badgeClass: string;
    Icon: LucideIcon;
  }
> = {
  pending: {
    label: "Pending",
    badgeClass: "bg-amber-950/70 text-amber-200 border-amber-700/70",
    Icon: Clock,
  },
  eligible: {
    label: "Eligible",
    badgeClass: "bg-emerald-950/70 text-emerald-200 border-emerald-700/70",
    Icon: CheckCircle2,
  },
  held: {
    label: "Held",
    badgeClass: "bg-orange-950/70 text-orange-200 border-orange-700/70",
    Icon: PauseCircle,
  },
  settled: {
    label: "Settled",
    badgeClass: "bg-indigo-950/70 text-indigo-200 border-indigo-700/70",
    Icon: CheckCircle2,
  },
  reversed: {
    label: "Reversed",
    badgeClass: "bg-red-950/70 text-red-200 border-red-700/70",
    Icon: RotateCcw,
  },
  adjusted: {
    label: "Adjusted",
    badgeClass: "bg-sky-950/70 text-sky-200 border-sky-700/70",
    Icon: SlidersHorizontal,
  },
  voided: {
    label: "Voided",
    badgeClass: "bg-slate-800 text-slate-300 border-slate-700",
    Icon: XCircle,
  },
};

export const ADMIN_COMMISSION_ENTRY_TYPE_LABELS: Record<PartnerCommissionEntryType, string> = {
  first_payment: "First Payment (50%)",
  recurring_payment: "Recurring (20%)",
  refund_reversal: "Refund Reversal",
  chargeback_reversal: "Chargeback Reversal",
  adjustment: "Manual Adjustment",
};

export function AdminPartnerCommissionStatusBadge({
  status,
  className = "",
}: {
  status: PartnerCommissionStatus;
  className?: string;
}) {
  const cfg = ADMIN_COMMISSION_STATUS_META[status] || ADMIN_COMMISSION_STATUS_META.pending;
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
