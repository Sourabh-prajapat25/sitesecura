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

const ADMIN_REFERRAL_STATUS_CONFIG: Record<
  PartnerReferralStatus,
  {
    label: string;
    badgeClass: string;
    Icon: LucideIcon;
  }
> = {
  awaiting_customer_confirmation: {
    label: "Awaiting Confirmation",
    badgeClass: "bg-amber-950/70 text-amber-200 border-amber-700/70",
    Icon: Clock,
  },
  customer_confirmed: {
    label: "Customer Confirmed",
    badgeClass: "bg-sky-950/70 text-sky-200 border-sky-700/70",
    Icon: MailCheck,
  },
  under_review: {
    label: "Under Review",
    badgeClass: "bg-indigo-950/70 text-indigo-200 border-indigo-700/70",
    Icon: Eye,
  },
  approved: {
    label: "Approved",
    badgeClass: "bg-emerald-950/70 text-emerald-200 border-emerald-700/70",
    Icon: CheckCircle2,
  },
  rejected: {
    label: "Rejected",
    badgeClass: "bg-red-950/70 text-red-200 border-red-700/70",
    Icon: XCircle,
  },
  declined: {
    label: "Customer Declined",
    badgeClass: "bg-rose-950/70 text-rose-200 border-rose-700/70",
    Icon: XCircle,
  },
  expired: {
    label: "Expired",
    badgeClass: "bg-slate-800 text-slate-300 border-slate-700",
    Icon: TimerOff,
  },
  withdrawn: {
    label: "Withdrawn",
    badgeClass: "bg-slate-800 text-slate-300 border-slate-700",
    Icon: Ban,
  },
};

export function AdminPartnerReferralStatusBadge({
  status,
  className = "",
}: {
  status: PartnerReferralStatus;
  className?: string;
}) {
  const cfg =
    ADMIN_REFERRAL_STATUS_CONFIG[status] ||
    ADMIN_REFERRAL_STATUS_CONFIG.awaiting_customer_confirmation;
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
