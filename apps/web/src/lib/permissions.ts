import type { UserProfile, WorkspaceMembershipRole } from "@/types";

/**
 * Authoritative SiteSecura Workspace Membership Roles.
 * Distinct from UserProfile.role (which represents the subscription tier or platform 'admin' role).
 */
export type WorkspaceRole = WorkspaceMembershipRole;

const VALID_WORKSPACE_ROLES = new Set<WorkspaceRole>([
  "owner",
  "admin",
  "member",
  "viewer",
]);

const ROLE_DISPLAY_LABELS: Record<WorkspaceRole, string> = {
  owner: "Owner",
  admin: "Admin",
  member: "Member",
  viewer: "Viewer",
};

/**
 * Normalizes a candidate workspace role string into a strict WorkspaceRole or null.
 * Deliberately rejects subscription tier values ('free', 'basic', 'pro', 'agency')
 * and unrecognized strings so plan tiers can never masquerade as workspace roles.
 */
export function normalizeWorkspaceRole(raw?: string | null): WorkspaceRole | null {
  if (!raw || typeof raw !== "string") return null;
  const cleaned = raw.trim().toLowerCase();
  if (VALID_WORKSPACE_ROLES.has(cleaned as WorkspaceRole)) {
    return cleaned as WorkspaceRole;
  }
  return null;
}

/**
 * Extracts the authoritative workspace membership role from the authenticated profile
 * or an explicit membershipRole override from AuthResponse/OrganizationMember.
 *
 * Security invariants:
 * - Never reads profile.role (subscription tier).
 * - Never infers permissions from subscription plan or platform-admin status alone.
 * - Returns null when membership role is missing so callers fail closed.
 */
export function getMembershipRole(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): WorkspaceRole | null {
  return (
    normalizeWorkspaceRole(explicitMembershipRole) ??
    normalizeWorkspaceRole(profile?.membership_role)
  );
}

/**
 * Returns true strictly when the user holds the 'admin' platform role on User.role.
 * Do not use this alone to grant workspace-level ownership without valid membership.
 */
export function isPlatformAdmin(
  profile?: Pick<UserProfile, "role"> | null
): boolean {
  return (profile?.role || "").trim().toLowerCase() === "admin";
}

export function isWorkspaceOwner(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): boolean {
  return getMembershipRole(profile, explicitMembershipRole) === "owner";
}

export function isWorkspaceAdmin(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): boolean {
  return getMembershipRole(profile, explicitMembershipRole) === "admin";
}

export function isWorkspaceViewer(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): boolean {
  return getMembershipRole(profile, explicitMembershipRole) === "viewer";
}

/**
 * Workspace administration permission (owner or admin only):
 * - Deleting websites
 * - Renaming workspace/organization
 * - Managing team invitations & member roles
 * - Configuring agency white-label branding
 * - Onboarding checkout / onboarding cancellation
 *
 * Fails closed (returns false) when membership_role is missing.
 */
export function canManageWorkspace(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): boolean {
  const role = getMembershipRole(profile, explicitMembershipRole);
  return role === "owner" || role === "admin";
}

/**
 * General workspace resource mutation permission (owner, admin, or member):
 * - Creating/editing websites, triggering scans, configuring monitoring,
 *   acknowledging/resolving/dismissing alerts, generating reports.
 *
 * Returns false for 'viewer' and when membership_role is missing.
 */
export function canMutateWorkspaceResources(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): boolean {
  const role = getMembershipRole(profile, explicitMembershipRole);
  return role === "owner" || role === "admin" || role === "member";
}

/**
 * Shared workspace billing operations permission (Phase 1 product policy):
 * All authenticated workspace members (owner, admin, member, viewer) can access
 * shared organization billing operations (checkout, verification, session status,
 * cancellation, customer portal, and payment history), independent of plan tier.
 *
 * Onboarding checkout & onboarding cancel-checkout remain restricted via canManageWorkspace.
 * Returns false when membership_role is missing.
 */
export function canManageBilling(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): boolean {
  return getMembershipRole(profile, explicitMembershipRole) !== null;
}

/**
 * Human-readable label for displaying the user's authoritative workspace role in UI.
 * Never returns subscription tier names such as FREE, PRO, or AGENCY.
 */
export function getWorkspaceRoleLabel(
  profile?: Pick<UserProfile, "membership_role"> | null,
  explicitMembershipRole?: string | null
): string {
  const role = getMembershipRole(profile, explicitMembershipRole);
  return role ? ROLE_DISPLAY_LABELS[role] : "No Workspace Role";
}
