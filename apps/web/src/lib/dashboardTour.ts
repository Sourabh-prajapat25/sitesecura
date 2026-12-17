export const LEGACY_DASHBOARD_TOUR_V1_VERSION = "sitesecura-dashboard-tour-v1";
export const DASHBOARD_TOUR_VERSION = "sitesecura-dashboard-tour-v2";

export type DashboardTourStatus = "completed" | "dismissed";

export interface DashboardTourRecord {
  version: string;
  status: DashboardTourStatus;
  updatedAt: string;
}

export type DashboardTourPlacement = "bottom" | "top" | "right" | "left";

export interface DashboardTourStep {
  id: string;
  stepNumber: number;
  categoryLabel: string;
  target: string;
  /** Additional selectors merged into the primary spotlight bounding box when visible (e.g. Add Domain + Add Website). */
  unionTargets?: string[];
  /** Optional secondary target rendered with a subtle reference ring without clutter (e.g. notification bell on Step 4). */
  secondaryTarget?: string;
  /** Fallback selector when primary target is unavailable/hidden. */
  fallbackTarget?: string;
  /** Indicates this target lives in the dashboard sidebar navigation (opens mobile drawer on <1024px viewports). */
  isSidebarTarget?: boolean;
  title: string;
  description: string;
  supportingPoints: string[];
  completionTitle?: string;
  completionDescription?: string;
  preferredPlacement: DashboardTourPlacement;
}

export const DASHBOARD_TOUR_STEPS: readonly DashboardTourStep[] = [
  {
    id: "add-website",
    stepNumber: 1,
    categoryLabel: "QUICK START",
    target: "add-domain",
    unionTargets: ["add-website"],
    title: "Start by Adding Your Website",
    description:
      "Protect your website with SiteSecura. Add your domain or website to begin a security assessment and bring it into your security workspace.",
    supportingPoints: [
      "Enter a domain in Add Domain to register it immediately",
      "Or select Add Website for the full registration workflow",
      "Registered sites appear automatically inside Protected Websites",
    ],
    preferredPlacement: "bottom",
  },
  {
    id: "overview-kpis",
    stepNumber: 2,
    categoryLabel: "SECURITY POSTURE",
    target: "overview-kpis",
    title: "Your Security Overview",
    description:
      "Get a quick snapshot of your website security posture from one place. Track your average security score, protected websites, critical issues and SSL expiration alerts.",
    supportingPoints: [
      "Average Posture Score across assessed domains",
      "Protected Websites count & active monitoring summary",
      "Active Critical Issues & SSL Expiration Alerts",
    ],
    preferredPlacement: "bottom",
  },
  {
    id: "protected-websites",
    stepNumber: 3,
    categoryLabel: "PORTFOLIO",
    target: "protected-websites",
    title: "Manage Your Protected Websites",
    description:
      "View your registered websites, review their latest security scores, check monitoring status and open detailed security information whenever you need it.",
    supportingPoints: [
      "Latest security score, monitoring state & last scan date",
      "Click Inspect on any domain or View All to manage every site",
    ],
    preferredPlacement: "top",
  },
  {
    id: "reports-alerts",
    stepNumber: 4,
    categoryLabel: "REPORTING & ALERTS",
    target: "reports-nav",
    secondaryTarget: "notification-bell",
    fallbackTarget: "notification-bell",
    isSidebarTarget: true,
    title: "Reports & Security Alerts",
    description:
      "Review your website security reports, access available PDF reports and stay informed about important security findings through your notification center.",
    supportingPoints: [
      "Reports holds scan history & downloadable PDF exports",
      "Alerts highlights security findings and renewal warnings",
      "The notification bell gives instant access to recent alerts",
    ],
    preferredPlacement: "right",
  },
  {
    id: "monitoring",
    stepNumber: 5,
    categoryLabel: "AUTOMATION",
    target: "monitoring-nav",
    isSidebarTarget: true,
    title: "Continuous Website Monitoring",
    description:
      "Keep track of your website's security over time. Configure automatic security checks, review upcoming scans and monitor the activity of your protected websites.",
    supportingPoints: [
      "View active vs paused monitoring status per domain",
      "Track upcoming scheduled scans, frequency & activity logs",
    ],
    preferredPlacement: "right",
  },
  {
    id: "team",
    stepNumber: 6,
    categoryLabel: "COLLABORATION",
    target: "team-nav",
    isSidebarTarget: true,
    title: "Collaborate With Your Team",
    description:
      "Invite your teammates and manage workspace access from one place. Depending on your plan and permissions, you can manage team members, invitations and roles.",
    supportingPoints: [
      "Manage workspace members, pending invitations & access roles",
      "Seat capacity and invite permissions scale with your plan",
    ],
    preferredPlacement: "right",
  },
  {
    id: "white-label",
    stepNumber: 7,
    categoryLabel: "BRANDING",
    target: "white-label-nav",
    isSidebarTarget: true,
    title: "Make SiteSecura Your Own",
    description:
      "Customize supported branding options for your security reports and create a more professional experience for your clients using White Label settings.",
    supportingPoints: [
      "Configure organization name, logo, accent color & report footer",
      "Available white-label capabilities depend on your active plan",
    ],
    completionTitle: "You're Ready to Secure Your Websites!",
    completionDescription:
      "You're all set. Explore your SiteSecura workspace, add your websites and start monitoring their security.",
    preferredPlacement: "right",
  },
] as const;

export function getTourStorageKey(
  userId: string,
  version: string = DASHBOARD_TOUR_VERSION
): string {
  return `${version}:${userId}`;
}

export function readTourState(
  userId?: string | null,
  version: string = DASHBOARD_TOUR_VERSION
): DashboardTourRecord | null {
  if (!userId || typeof window === "undefined") return null;
  try {
    const raw = window.localStorage?.getItem(getTourStorageKey(userId, version));
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<DashboardTourRecord>;
    if (
      parsed &&
      parsed.version === version &&
      (parsed.status === "completed" || parsed.status === "dismissed")
    ) {
      return {
        version: parsed.version,
        status: parsed.status,
        updatedAt: typeof parsed.updatedAt === "string" ? parsed.updatedAt : "",
      };
    }
    return null;
  } catch {
    return null;
  }
}

export function saveTourState(
  userId: string | null | undefined,
  status: DashboardTourStatus,
  version: string = DASHBOARD_TOUR_VERSION
): DashboardTourRecord | null {
  if (!userId) return null;
  const record: DashboardTourRecord = {
    version,
    status,
    updatedAt: new Date().toISOString(),
  };
  if (typeof window !== "undefined") {
    try {
      window.localStorage?.setItem(getTourStorageKey(userId, version), JSON.stringify(record));
    } catch {
      // Ignore storage failures cleanly (e.g. restricted private browsing)
    }
  }
  return record;
}

/**
 * Checks eligibility for the automatic V2 welcome popup.
 * Only checks `sitesecura-dashboard-tour-v2:<userId>` so new users as well as
 * users who previously completed or dismissed V1 see V2 once while leaving V1 intact.
 */
export function shouldShowWelcomeTour(params: {
  authLoading: boolean;
  isAuthenticated: boolean;
  userId?: string | null;
  onboardingStatus?: string | null;
  pathname?: string | null;
}): boolean {
  if (params.authLoading || !params.isAuthenticated || !params.userId) {
    return false;
  }
  if (params.onboardingStatus === "pending_plan_selection") {
    return false;
  }
  if (params.pathname !== "/dashboard") {
    return false;
  }
  return readTourState(params.userId, DASHBOARD_TOUR_VERSION) === null;
}

export interface RectBox {
  top: number;
  left: number;
  width: number;
  height: number;
  right: number;
  bottom: number;
}

export function mergeRectBoxes(rects: RectBox[], pad = 6): RectBox | null {
  if (rects.length === 0) return null;
  let minTop = Infinity;
  let minLeft = Infinity;
  let maxRight = -Infinity;
  let maxBottom = -Infinity;
  for (const r of rects) {
    if (r.top < minTop) minTop = r.top;
    if (r.left < minLeft) minLeft = r.left;
    if (r.right > maxRight) maxRight = r.right;
    if (r.bottom > maxBottom) maxBottom = r.bottom;
  }
  const top = minTop - pad;
  const left = minLeft - pad;
  const right = maxRight + pad;
  const bottom = maxBottom + pad;
  return {
    top,
    left,
    right,
    bottom,
    width: Math.max(0, right - left),
    height: Math.max(0, bottom - top),
  };
}

export interface PopoverLayout {
  top: number;
  left: number;
  placement: DashboardTourPlacement | "center";
  centered: boolean;
}

/**
 * Computes a viewport-clamped popover coordinate pair near `targetRect` without covering it.
 * Supports desktop sidebar offsets, compact tablets, and narrow mobile viewports cleanly.
 */
export function calculateTourPopoverPosition(params: {
  targetRect: RectBox | null;
  viewport: { width: number; height: number };
  popover: { width: number; height: number };
  preferredPlacement?: DashboardTourPlacement;
  gap?: number;
  margin?: number;
}): PopoverLayout {
  const gap = params.gap ?? 14;
  const margin = params.margin ?? 12;
  const { targetRect, viewport, popover } = params;

  const maxLeft = Math.max(margin, viewport.width - popover.width - margin);
  const maxTop = Math.max(margin, viewport.height - popover.height - margin);
  const clampLeft = (val: number) => Math.min(maxLeft, Math.max(margin, val));
  const clampTop = (val: number) => Math.min(maxTop, Math.max(margin, val));

  const centerLayout = (): PopoverLayout => ({
    top: Math.round(clampTop((viewport.height - popover.height) / 2)),
    left: Math.round(clampLeft((viewport.width - popover.width) / 2)),
    placement: "center",
    centered: true,
  });

  if (!targetRect || viewport.width < popover.width + margin * 2) {
    return centerLayout();
  }

  const order: DashboardTourPlacement[] =
    viewport.width < 640
      ? ["bottom", "top"]
      : params.preferredPlacement === "right"
      ? ["right", "bottom", "top", "left"]
      : params.preferredPlacement === "left"
      ? ["left", "bottom", "top", "right"]
      : params.preferredPlacement === "top"
      ? ["top", "bottom", "right", "left"]
      : ["bottom", "top", "right", "left"];

  for (const placement of order) {
    if (placement === "bottom") {
      const top = targetRect.bottom + gap;
      if (top + popover.height <= viewport.height - margin) {
        const centeredX = targetRect.left + targetRect.width / 2 - popover.width / 2;
        return { top: Math.round(top), left: Math.round(clampLeft(centeredX)), placement, centered: false };
      }
    } else if (placement === "top") {
      const top = targetRect.top - gap - popover.height;
      if (top >= margin) {
        const centeredX = targetRect.left + targetRect.width / 2 - popover.width / 2;
        return { top: Math.round(top), left: Math.round(clampLeft(centeredX)), placement, centered: false };
      }
    } else if (placement === "right") {
      const left = targetRect.right + gap;
      if (left + popover.width <= viewport.width - margin) {
        const centeredY = targetRect.top + targetRect.height / 2 - popover.height / 2;
        return { top: Math.round(clampTop(centeredY)), left: Math.round(left), placement, centered: false };
      }
    } else if (placement === "left") {
      const left = targetRect.left - gap - popover.width;
      if (left >= margin) {
        const centeredY = targetRect.top + targetRect.height / 2 - popover.height / 2;
        return { top: Math.round(clampTop(centeredY)), left: Math.round(left), placement, centered: false };
      }
    }
  }

  // Fallback for tall targets: anchor cleanly at the bottom edge of the viewport without clipping.
  return {
    top: Math.round(clampTop(viewport.height - popover.height - margin)),
    left: Math.round(clampLeft(targetRect.left + targetRect.width / 2 - popover.width / 2)),
    placement: "bottom",
    centered: false,
  };
}
