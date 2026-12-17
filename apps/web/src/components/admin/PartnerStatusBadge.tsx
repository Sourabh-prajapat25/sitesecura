import React from "react";
import { CheckCircle2, Clock, Eye, MinusCircle, XCircle } from "lucide-react";
import type { PartnerApplicationStatus } from "@/types";

interface PartnerStatusBadgeProps {
  status: PartnerApplicationStatus;
}

const STATUS_META: Record<
  PartnerApplicationStatus,
  { label: string; classes: string; Icon: React.ComponentType<{ className?: string }> }
> = {
  pending: {
    label: "Pending Review",
    classes: "bg-amber-950/80 text-amber-200 border-amber-700/70",
    Icon: Clock,
  },
  under_review: {
    label: "Under Review",
    classes: "bg-sky-950/80 text-sky-200 border-sky-700/70",
    Icon: Eye,
  },
  approved: {
    label: "Approved",
    classes: "bg-emerald-950/80 text-emerald-200 border-emerald-700/70",
    Icon: CheckCircle2,
  },
  rejected: {
    label: "Rejected",
    classes: "bg-red-950/80 text-red-200 border-red-700/70",
    Icon: XCircle,
  },
  withdrawn: {
    label: "Withdrawn",
    classes: "bg-slate-800 text-slate-200 border-slate-600",
    Icon: MinusCircle,
  },
};

export function PartnerStatusBadge({ status }: PartnerStatusBadgeProps) {
  const cfg = STATUS_META[status] || STATUS_META.pending;
  const Icon = cfg.Icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border whitespace-nowrap ${cfg.classes}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
}
