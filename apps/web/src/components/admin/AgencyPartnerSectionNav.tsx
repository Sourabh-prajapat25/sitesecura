"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Banknote,
  GitBranch,
  Handshake,
  Landmark,
  Layers,
  LayoutDashboard,
  Receipt,
  Settings,
  TrendingUp,
  UserCheck,
} from "lucide-react";

const TABS = [
  { label: "Overview", href: "/admin/agency-partners", icon: LayoutDashboard, exact: true },
  { label: "Applications", href: "/admin/partner-applications", icon: Handshake },
  { label: "Partners", href: "/admin/partners", icon: UserCheck },
  { label: "Referrals", href: "/admin/partner-referrals", icon: GitBranch },
  { label: "Commissions", href: "/admin/partner-commissions", icon: Receipt },
  {
    label: "Payouts",
    href: "/admin/partner-payouts",
    icon: Banknote,
    excludePrefix: "/admin/partner-payouts/batches",
  },
  { label: "Payout Batches", href: "/admin/partner-payouts/batches", icon: Layers },
  { label: "Payout Profiles", href: "/admin/partner-payout-profiles", icon: Landmark },
  { label: "Analytics", href: "/admin/agency-partners/analytics", icon: TrendingUp },
  { label: "Settings", href: "/admin/agency-partners/settings", icon: Settings },
];

export function AgencyPartnerSectionNav() {
  const pathname = usePathname();

  return (
    <nav
      aria-label="Agency Partner Program sections"
      className="flex items-center gap-1.5 overflow-x-auto pb-1 scrollbar-thin"
    >
      {TABS.map((tab) => {
        const Icon = tab.icon;
        const active =
          pathname === tab.href ||
          (!tab.exact &&
            pathname?.startsWith(`${tab.href}/`) &&
            (!tab.excludePrefix || !pathname.startsWith(tab.excludePrefix)));
        return (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={active ? "page" : undefined}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap border transition-colors shrink-0 ${
              active
                ? "bg-sky-700 border-sky-600 text-white"
                : "bg-slate-900 border-slate-800 text-slate-300 hover:bg-slate-800 hover:text-white"
            }`}
          >
            <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
            <span>{tab.label}</span>
          </Link>
        );
      })}
    </nav>
  );
}
