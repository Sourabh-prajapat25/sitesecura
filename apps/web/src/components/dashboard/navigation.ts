import type { ComponentType } from "react";
import {
  LayoutDashboard,
  Globe,
  FileText,
  Activity,
  ShieldCheck,
  Users,
  Palette,
  CreditCard,
  Settings,
  HelpCircle,
} from "lucide-react";
import {
  canAccessMonitoring,
  canAccessSecurityBadge,
  canAccessTeam,
  canAccessWhiteLabel,
  normalizePlan,
} from "@/lib/entitlements";

export interface DashboardNavItem {
  id: string;
  label: string;
  href: string;
  icon: ComponentType<{ className?: string }>;
  locked?: boolean;
  lockTooltip?: string;
}

export interface DashboardNavGroup {
  id: string;
  title: string;
  items: DashboardNavItem[];
}

/**
 * Normalizes route matching so nested routes highlight their parent section
 * (e.g., /dashboard/websites/123 -> Websites) while /dashboard only highlights
 * when strictly on /dashboard.
 */
export function isDashboardNavActive(pathname: string | null, href: string): boolean {
  if (!pathname) return false;
  if (href === "/dashboard") {
    return pathname === "/dashboard";
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

/**
 * Builds grouped customer navigation using existing routes and centralized entitlements.
 * Note: Frontend lock indicators reflect subscription hints only; backend APIs enforce real authorization.
 */
export function getDashboardNavGroups(plan?: string | null): DashboardNavGroup[] {
  const normalized = normalizePlan(plan);

  return [
    {
      id: "overview",
      title: "Overview",
      items: [
        {
          id: "overview-home",
          label: "Overview",
          href: "/dashboard",
          icon: LayoutDashboard,
        },
      ],
    },
    {
      id: "security",
      title: "Security",
      items: [
        {
          id: "websites",
          label: "Websites",
          href: "/dashboard/websites",
          icon: Globe,
        },
        {
          id: "reports",
          label: "Reports",
          href: "/dashboard/reports",
          icon: FileText,
        },
        {
          id: "monitoring",
          label: "Monitoring",
          href: "/dashboard/monitoring",
          icon: Activity,
          locked: !canAccessMonitoring(normalized),
          lockTooltip: "Available on Basic, Pro & Agency plans",
        },
        {
          id: "security-badge",
          label: "Security Badge",
          href: "/dashboard/security-badge",
          icon: ShieldCheck,
          locked: !canAccessSecurityBadge(normalized),
          lockTooltip: "Available on Basic, Pro & Agency plans",
        },
      ],
    },
    {
      id: "workspace",
      title: "Workspace",
      items: [
        {
          id: "team",
          label: "Team",
          href: "/dashboard/team",
          icon: Users,
          locked: !canAccessTeam(normalized),
          lockTooltip: "Available on Pro & Agency plans",
        },
        {
          id: "white-label",
          label: "White Label",
          href: "/dashboard/white-label",
          icon: Palette,
          locked: !canAccessWhiteLabel(normalized),
          lockTooltip: "Available on Agency plan",
        },
      ],
    },
    {
      id: "account",
      title: "Account",
      items: [
        {
          id: "billing",
          label: "Billing",
          href: "/dashboard/billing",
          icon: CreditCard,
        },
        {
          id: "settings",
          label: "Settings",
          href: "/dashboard/settings",
          icon: Settings,
        },
        {
          id: "support",
          label: "Support",
          href: "/dashboard/support",
          icon: HelpCircle,
        },
      ],
    },
  ];
}
