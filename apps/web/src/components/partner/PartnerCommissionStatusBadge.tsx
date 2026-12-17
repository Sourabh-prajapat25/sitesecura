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

const COMMISSION_STATUS_META: Record<
  PartnerCommissionStatus,
  {
    label: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
    Icon: LucideIcon;
  }
> = {
  pending: {
    label: "Pending Verification",
    bgClass: "bg-amber-50",
    textClass: "text-amber-800",
    borderClass: "border-amber-200",
    Icon: Clock,
  },
  eligible: {
    label: "Eligible",
    bgClass: "bg-emerald-50",
    textClass: "text-emerald-800",
    borderClass: "border-emerald-200",
    Icon: CheckCircle2,
  },
  held: {
    label: "On Hold",
    bgClass: "bg-orange-50",
    textClass: "text-orange-800",
    borderClass: "border-orange-200",
    Icon: PauseCircle,
  },
  settled: {
    label: "Settled",
    bgClass: "bg-indigo-50",
    textClass: "text-indigo-800",
    borderClass: "border-indigo-200",
    Icon: CheckCircle2,
  },
  reversed: {
    label: "Reversed",
    bgClass: "bg-red-50",
    textClass: "text-red-800",
    borderClass: "border-red-200",
    Icon: RotateCcw,
  },
  adjusted: {
    label: "Adjusted",
    bgClass: "bg-sky-50",
    textClass: "text-sky-800",
    borderClass: "border-sky-200",
    Icon: SlidersHorizontal,
  },
  voided: {
    label: "Voided",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
    Icon: XCircle,
  },
};

export const COMMISSION_ENTRY_TYPE_LABELS: Record<PartnerCommissionEntryType, string> = {
  first_payment: "First Payment (50%)",
  recurring_payment: "Recurring Payment (20%)",
  refund_reversal: "Refund Reversal",
  chargeback_reversal: "Chargeback Reversal",
  adjustment: "Manual Adjustment",
};

export function PartnerCommissionStatusBadge({
  status,
  className = "",
}: {
  status: PartnerCommissionStatus;
  className?: string;
}) {
  const cfg = COMMISSION_STATUS_META[status] || COMMISSION_STATUS_META.pending;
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
