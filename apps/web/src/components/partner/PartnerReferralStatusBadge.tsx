"use client";

import React from "react";
import {
  Ban,
  CheckCircle2,
  Clock,
  Eye,
  MailCheck,
  TimerOff,
  XCircle,
  type LucideIcon,
} from "lucide-react";
import type { PartnerReferralStatus } from "@/types";

interface PartnerReferralStatusBadgeProps {
  status: PartnerReferralStatus;
  className?: string;
}

const STATUS_META: Record<
  PartnerReferralStatus,
  {
    label: string;
    bgClass: string;
    textClass: string;
    borderClass: string;
    Icon: LucideIcon;
  }
> = {
  awaiting_customer_confirmation: {
    label: "Awaiting Customer Confirmation",
    bgClass: "bg-amber-50",
    textClass: "text-amber-800",
    borderClass: "border-amber-200",
    Icon: Clock,
  },
  customer_confirmed: {
    label: "Customer Confirmed",
    bgClass: "bg-sky-50",
    textClass: "text-sky-800",
    borderClass: "border-sky-200",
    Icon: MailCheck,
  },
  under_review: {
    label: "Under Review",
    bgClass: "bg-indigo-50",
    textClass: "text-indigo-800",
    borderClass: "border-indigo-200",
    Icon: Eye,
  },
  approved: {
    label: "Approved",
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
  declined: {
    label: "Customer Declined",
    bgClass: "bg-rose-50",
    textClass: "text-rose-800",
    borderClass: "border-rose-200",
    Icon: XCircle,
  },
  expired: {
    label: "Expired",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
    Icon: TimerOff,
  },
  withdrawn: {
    label: "Withdrawn",
    bgClass: "bg-slate-100",
    textClass: "text-slate-700",
    borderClass: "border-slate-300",
    Icon: Ban,
  },
};

export function PartnerReferralStatusBadge({
  status,
  className = "",
}: PartnerReferralStatusBadgeProps) {
  const meta = STATUS_META[status] || STATUS_META.awaiting_customer_confirmation;
  const Icon = meta.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border whitespace-nowrap ${meta.bgClass} ${meta.textClass} ${meta.borderClass} ${className}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}
