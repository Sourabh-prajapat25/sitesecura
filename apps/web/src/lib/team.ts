import { normalizePlan } from "./entitlements";
import type { TeamInvitation } from "@/types";

export interface TeamMemberRecord {
  id: string;
  user_id: string;
  email: string;
  name?: string | null;
  role: "owner" | "admin" | "member" | "viewer" | string;
  created_at: string;
}

export interface TeamSeatMetrics {
  totalMembers: number;
  pendingInvitations: number;
  maxAdditionalSeats: number;
  totalSeatCapacity: number;
  usedSeats: number;
  availableSeats: number;
  isUnlimited: boolean;
}

export function getMaxAdditionalTeamSeats(plan?: string | null): number {
  const norm = normalizePlan(plan);
  switch (norm) {
    case "pro":
      return 3;
    case "agency":
      return 15;
    case "admin":
      return 999;
    case "basic":
    case "free":
    default:
      return 0;
  }
}

/**
 * Matches backend `_enforce_seat_limit` (`total_capacity = max_additional + 1`, counting owner + active + valid pending invites).
 */
export function computeTeamSeatMetrics(
  plan: string | null | undefined,
  members: TeamMemberRecord[],
  invitations: TeamInvitation[]
): TeamSeatMetrics {
  const norm = normalizePlan(plan);
  const maxAdditional = getMaxAdditionalTeamSeats(norm);
  const isUnlimited = norm === "admin";
  const totalSeatCapacity = maxAdditional + 1;
  const pendingInvitations = invitations.filter((i) => i.status === "pending").length;
  const totalMembers = members.length;
  const usedSeats = totalMembers + pendingInvitations;
  const availableSeats = isUnlimited ? 999 : Math.max(0, totalSeatCapacity - usedSeats);

  return {
    totalMembers,
    pendingInvitations,
    maxAdditionalSeats: maxAdditional,
    totalSeatCapacity,
    usedSeats,
    availableSeats,
    isUnlimited,
  };
}

export function filterAndSortTeamMembers(
  members: TeamMemberRecord[],
  options: {
    search?: string;
    role?: string;
    sort?: "newest" | "name" | "role";
    ownerId?: string | null;
  } = {}
): TeamMemberRecord[] {
  const q = (options.search || "").trim().toLowerCase();
  const roleFilter = (options.role || "all").toLowerCase();

  const filtered = members.filter((m) => {
    const isOwner = m.role === "owner" || Boolean(options.ownerId && options.ownerId === m.user_id);
    const effectiveRole = isOwner ? "owner" : (m.role || "member").toLowerCase();
    if (roleFilter !== "all" && effectiveRole !== roleFilter) {
      return false;
    }
    if (q) {
      const name = (m.name || "").toLowerCase();
      const email = (m.email || "").toLowerCase();
      if (!name.includes(q) && !email.includes(q)) return false;
    }
    return true;
  });

  const roleRank: Record<string, number> = { owner: 0, admin: 1, member: 2, viewer: 3 };
  return [...filtered].sort((a, b) => {
    if (options.sort === "name") {
      return (a.name || a.email).localeCompare(b.name || b.email);
    }
    if (options.sort === "role") {
      const ra = roleRank[a.role === "owner" || (options.ownerId && options.ownerId === a.user_id) ? "owner" : a.role] ?? 9;
      const rb = roleRank[b.role === "owner" || (options.ownerId && options.ownerId === b.user_id) ? "owner" : b.role] ?? 9;
      if (ra !== rb) return ra - rb;
      return (a.name || a.email).localeCompare(b.name || b.email);
    }
    return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
  });
}

export function filterTeamInvitations(
  invitations: TeamInvitation[],
  options: { search?: string; status?: string } = {}
): TeamInvitation[] {
  const q = (options.search || "").trim().toLowerCase();
  const st = (options.status || "all").toLowerCase();
  return invitations.filter((inv) => {
    if (st !== "all" && (inv.status || "").toLowerCase() !== st) return false;
    if (q && !(inv.invited_email || "").toLowerCase().includes(q)) return false;
    return true;
  });
}
