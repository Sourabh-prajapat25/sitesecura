"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  Eye,
  Mail,
  Plus,
  RefreshCw,
  Search,
  Shield,
  Trash2,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import {
  DashboardLoadError,
  DashboardLoadErrorBanner,
  extractDashboardLoadError,
} from "@/components/dashboard/DashboardLoadErrorBanner";
import { UpgradeModal } from "@/components/UpgradeModal";
import { FeatureUpgradePage } from "@/components/dashboard/FeatureUpgradePage";
import { TeamLockedPreview } from "@/components/dashboard/previews/LockedFeaturePreviews";
import { api } from "@/lib/api";
import {
  computeTeamSeatMetrics,
  filterAndSortTeamMembers,
  filterTeamInvitations,
  type TeamMemberRecord,
} from "@/lib/team";
import { canAccessTeam } from "@/lib/entitlements";
import { getMembershipRole } from "@/lib/permissions";
import { useAuth } from "@/components/auth/AuthProvider";
import { useToast } from "@/components/ui/Toast";
import type { Organization, TeamInvitation, UserProfile } from "@/types";

function getRoleBadgeStyle(role: string, isOwner: boolean): string {
  if (isOwner) {
    return "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]";
  }
  if (role === "admin") {
    return "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]";
  }
  if (role === "member") {
    return "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]";
  }
  return "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]";
}

function getRoleDescription(role: string, isOwner: boolean): string {
  if (isOwner) return "Workspace Owner · Full administration & billing";
  if (role === "admin") return "Admin · Team, domains, monitoring & billing";
  if (role === "member") return "Member · Register websites, run scans & reports";
  return "Viewer · Read-only visibility across dashboard";
}

export default function TeamPage() {
  const { isAuthenticated, loading: authLoading, plan, membershipRole } = useAuth();
  const { toast } = useToast();

  const [members, setMembers] = useState<TeamMemberRecord[]>([]);
  const [invitations, setInvitations] = useState<TeamInvitation[]>([]);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [org, setOrg] = useState<Organization | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [loadError, setLoadError] = useState<DashboardLoadError | null>(null);

  // Filters & search
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [sortBy, setSortBy] = useState<"newest" | "name" | "role">("newest");
  const [inviteStatusFilter, setInviteStatusFilter] = useState("all");

  // Invite modal state
  const [isInviteModalOpen, setIsInviteModalOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<"admin" | "member" | "viewer">("member");
  const [submittingInvite, setSubmittingInvite] = useState(false);
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [inviteSuccess, setInviteSuccess] = useState<string | null>(null);

  // Detail & Confirmation modals
  const [detailMember, setDetailMember] = useState<TeamMemberRecord | null>(null);
  const [confirmAction, setConfirmAction] = useState<{
    kind: "remove_member" | "revoke_invite";
    id: string;
    label: string;
  } | null>(null);
  const [confirmSubmitting, setConfirmSubmitting] = useState(false);
  const [upgradeModalOpen, setUpgradeModalOpen] = useState(false);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);

  const isRestricted = !canAccessTeam(plan);

  const loadTeam = useCallback(
    async (isBgRefresh = false) => {
      if (isBgRefresh) setRefreshing(true);
      else setLoading(true);
      setLoadError(null);

      try {
        const userRes = await api.getCurrentUser();
        setProfile({
          ...userRes.user,
          membership_role: userRes.membership_role ?? userRes.user.membership_role ?? null,
        });
        setOrg(userRes.organization);

        if (canAccessTeam(userRes.plan || plan)) {
          const [mems, invites] = await Promise.all([
            api.getTeamMembers(),
            api.getTeamInvitations(),
          ]);
          setMembers(mems || []);
          setInvitations(invites || []);
        } else {
          setMembers([]);
          setInvitations([]);
        }
      } catch (err) {
        setLoadError(extractDashboardLoadError(err, "Failed to load team workspace."));
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [plan]
  );

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      void loadTeam(false);
    }
  }, [authLoading, isAuthenticated, loadTeam]);

  // Close dialogs on Escape
  useEffect(() => {
    if (!isInviteModalOpen && !detailMember && !confirmAction) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      if (confirmAction && !confirmSubmitting) setConfirmAction(null);
      else if (detailMember) setDetailMember(null);
      else if (isInviteModalOpen && !submittingInvite) setIsInviteModalOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isInviteModalOpen, detailMember, confirmAction, confirmSubmitting, submittingInvite]);

  const selfMember = useMemo(
    () => members.find((m) => m.user_id === profile?.id),
    [members, profile?.id]
  );
  const resolvedMembershipRole = useMemo(
    () =>
      getMembershipRole(profile, selfMember?.role) ??
      getMembershipRole(profile, membershipRole),
    [profile, selfMember?.role, membershipRole]
  );
  const effectiveRole = resolvedMembershipRole ?? "unavailable";
  const isOwner = resolvedMembershipRole === "owner";
  const canManageTeam =
    resolvedMembershipRole === "owner" || resolvedMembershipRole === "admin";

  const seatMetrics = useMemo(
    () => computeTeamSeatMetrics(plan, members, invitations),
    [plan, members, invitations]
  );

  const filteredMembers = useMemo(
    () =>
      filterAndSortTeamMembers(members, {
        search: searchQuery,
        role: roleFilter,
        sort: sortBy,
        ownerId: org?.owner_id,
      }),
    [members, searchQuery, roleFilter, sortBy, org?.owner_id]
  );

  const filteredInvites = useMemo(
    () =>
      filterTeamInvitations(invitations, {
        search: searchQuery,
        status: inviteStatusFilter,
      }),
    [invitations, searchQuery, inviteStatusFilter]
  );

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inviteEmail.trim() || !canManageTeam) return;
    setSubmittingInvite(true);
    setInviteError(null);
    setInviteSuccess(null);
    try {
      await api.inviteTeamMember(inviteEmail.trim(), inviteRole);
      setInviteSuccess(
        `Invitation queued for ${inviteEmail.trim()}. Access activates after they sign in and accept.`
      );
      setInviteEmail("");
      await loadTeam(true);
      window.setTimeout(() => {
        setIsInviteModalOpen(false);
        setInviteSuccess(null);
      }, 1300);
    } catch (err: unknown) {
      setInviteError(err instanceof Error ? err.message : "Failed to invite member.");
    } finally {
      setSubmittingInvite(false);
    }
  };

  const handleRoleChange = async (memberId: string, newRole: string) => {
    if (!canManageTeam) return;
    setActionLoadingId(memberId);
    try {
      await api.updateTeamMemberRole(memberId, newRole);
      await loadTeam(true);
      toast.success("Role Updated", "Team member role saved.");
    } catch (err: unknown) {
      toast.error("Update Failed", err instanceof Error ? err.message : "Failed to update role.");
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleResendInvite = async (invitationId: string, email: string) => {
    if (!canManageTeam) return;
    setActionLoadingId(invitationId);
    try {
      await api.resendTeamInvitation(invitationId);
      await loadTeam(true);
      toast.success("Invitation Resent", `A fresh invitation link was sent to ${email}.`);
    } catch (err: unknown) {
      toast.error("Resend Failed", err instanceof Error ? err.message : "Failed to resend invitation.");
    } finally {
      setActionLoadingId(null);
    }
  };

  const handleExecuteConfirm = async () => {
    if (!confirmAction || !canManageTeam) return;
    setConfirmSubmitting(true);
    try {
      if (confirmAction.kind === "remove_member") {
        await api.removeTeamMember(confirmAction.id);
        toast.success("Member Removed", `${confirmAction.label} was removed from this workspace.`);
      } else {
        await api.revokeTeamInvitation(confirmAction.id);
        toast.success("Invitation Revoked", `Pending invitation for ${confirmAction.label} revoked.`);
      }
      setConfirmAction(null);
      await loadTeam(true);
    } catch (err: unknown) {
      toast.error(
        "Action Failed",
        err instanceof Error ? err.message : "Could not complete requested change."
      );
    } finally {
      setConfirmSubmitting(false);
    }
  };

  const activeMemberCount = members.length;
  const adminOwnerCount = members.filter(
    (m) => m.role === "owner" || m.role === "admin" || (org?.owner_id && org.owner_id === m.user_id)
  ).length;

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        {isRestricted ? (
          <FeatureUpgradePage
            icon={Users}
            badgeText="Available on Pro & Agency Plans"
            title="Team Collaboration"
            description="Manage your workspace with teammates, assign access levels, and collaborate on website security operations."
            requiredPlanLabel="Pro (3 seats) · Agency (15 seats)"
            benefits={[
              "Invite team members via email with secure token onboarding",
              "Assign workspace roles: Owner, Admin, Member, and Viewer",
              "Collaborate within one shared organization portfolio",
              "Manage active member roles or revoke pending invitations",
              "Centralized workspace management with organization isolation",
            ]}
            primaryCtaLabel="Upgrade to Pro"
            onPrimaryCta={() => setUpgradeModalOpen(true)}
            secondaryCtaLabel="View Plans"
            previewTitle="Illustrative Preview · Team Roster & Role Access"
            previewBadge="Sample Preview"
            footnote="Sample preview using example.com collaborators. Actual workspace member data stays restricted to entitled Pro & Agency plans."
          >
            <TeamLockedPreview />
          </FeatureUpgradePage>
        ) : (
          <>
            {/* Header */}
            <section
              aria-labelledby="team-page-title"
              className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1
                    id="team-page-title"
                    className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
                  >
                    Team Management
                  </h1>

                  <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-xs font-semibold text-[var(--dashboard-cyan)] tabular-nums">
                    <Users className="w-3.5 h-3.5" aria-hidden="true" />
                    {seatMetrics.isUnlimited
                      ? `${seatMetrics.totalMembers} active · Unlimited seats`
                      : `${seatMetrics.usedSeats} of ${seatMetrics.totalSeatCapacity} seats reserved`}
                  </span>
                </div>

                <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
                  Manage workspace collaborators, role-based access permissions, and pending team invitations.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 shrink-0">
                <button
                  type="button"
                  onClick={() => void loadTeam(true)}
                  disabled={refreshing || loading}
                  aria-label="Refresh team members"
                  className="inline-flex items-center justify-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] transition-colors disabled:opacity-50 cursor-pointer"
                >
                  <RefreshCw
                    className={`w-3.5 h-3.5 ${refreshing ? "animate-spin text-[var(--dashboard-cyan)]" : ""}`}
                    aria-hidden="true"
                  />
                  <span>Refresh</span>
                </button>

                {canManageTeam && (
                  <button
                    type="button"
                    onClick={() => {
                      setInviteError(null);
                      setInviteSuccess(null);
                      setInviteRole("member");
                      setIsInviteModalOpen(true);
                    }}
                    disabled={!seatMetrics.isUnlimited && seatMetrics.availableSeats <= 0}
                    data-testid="invite-member-btn"
                    className="inline-flex items-center justify-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white transition-colors disabled:opacity-45 cursor-pointer"
                  >
                    <Plus className="w-4 h-4" aria-hidden="true" />
                    <span>Invite Member</span>
                  </button>
                )}
              </div>
            </section>

            {loadError ? (
              <DashboardLoadErrorBanner
                title="Could not load team workspace"
                error={loadError}
                onRetry={() => void loadTeam(false)}
              />
            ) : (
              <>
            {!canManageTeam && (
              <div className="rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] px-4 py-3 text-xs text-[var(--dashboard-text-secondary)]">
                Your role is <span className="font-semibold text-[var(--dashboard-text-primary)] capitalize">{effectiveRole}</span>. You can inspect collaborators and invitations, while workspace Owners and Admins manage invites and role changes.
              </div>
            )}

            {/* 4 KPI Cards */}
            <section aria-label="Team seat metrics" className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
              <DashboardMetricCard
                title="Total Members"
                value={seatMetrics.totalMembers}
                statusLabel={org?.name || "Workspace"}
                statusTone="info"
                subtitle={`${adminOwnerCount} admin/owner`}
                icon={Users}
                iconTone="primary"
                loading={loading}
                testId="metric-team-members"
              />

              <DashboardMetricCard
                title="Active Members"
                value={activeMemberCount}
                statusLabel="Active access"
                statusTone="success"
                subtitle="Verified collaborators"
                icon={UserCheck}
                iconTone="success"
                loading={loading}
                testId="metric-active-members"
              />

              <DashboardMetricCard
                title="Pending Invites"
                value={seatMetrics.pendingInvitations}
                statusLabel={seatMetrics.pendingInvitations > 0 ? "Awaiting accept" : "None pending"}
                statusTone={seatMetrics.pendingInvitations > 0 ? "warning" : "neutral"}
                subtitle="Reserves seat while valid"
                icon={Clock}
                iconTone={seatMetrics.pendingInvitations > 0 ? "warning" : "primary"}
                loading={loading}
                testId="metric-pending-invites"
              />

              <DashboardMetricCard
                title="Available Seats"
                value={seatMetrics.isUnlimited ? "Unlimited" : seatMetrics.availableSeats}
                statusLabel={`${plan.toUpperCase()} tier`}
                statusTone={seatMetrics.availableSeats > 0 || seatMetrics.isUnlimited ? "success" : "warning"}
                subtitle={
                  seatMetrics.isUnlimited
                    ? "Admin seat allocation"
                    : `${seatMetrics.totalSeatCapacity} total seat capacity`
                }
                icon={Shield}
                iconTone={seatMetrics.availableSeats > 0 || seatMetrics.isUnlimited ? "success" : "warning"}
                loading={loading}
                testId="metric-available-seats"
              />
            </section>

            {/* Search & Filter Toolbar */}
            <section
              aria-label="Filter team members and invitations"
              className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-4 sm:p-5 grid grid-cols-1 md:grid-cols-12 gap-3 shadow-[var(--dashboard-shadow-sm)]"
            >
              <div className="md:col-span-5 relative">
                <Search
                  className="w-4 h-4 text-[var(--dashboard-text-muted)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search members or invitations by name or email..."
                  aria-label="Search team"
                  className="w-full h-10 pl-10 pr-9 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] focus:outline-none focus:border-[var(--dashboard-cyan)] focus:ring-2 focus:ring-[var(--dashboard-focus-ring)]"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery("")}
                    aria-label="Clear search"
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
                  >
                    <X className="w-3.5 h-3.5" aria-hidden="true" />
                  </button>
                )}
              </div>

              <div className="md:col-span-2">
                <select
                  value={roleFilter}
                  onChange={(e) => setRoleFilter(e.target.value)}
                  aria-label="Filter members by role"
                  className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                >
                  <option value="all">All Roles</option>
                  <option value="owner">Owner</option>
                  <option value="admin">Admin</option>
                  <option value="member">Member</option>
                  <option value="viewer">Viewer</option>
                </select>
              </div>

              <div className="md:col-span-3">
                <select
                  value={inviteStatusFilter}
                  onChange={(e) => setInviteStatusFilter(e.target.value)}
                  aria-label="Filter invitations by status"
                  className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                >
                  <option value="all">All Invitation Statuses</option>
                  <option value="pending">Pending</option>
                  <option value="accepted">Accepted</option>
                  <option value="revoked">Revoked</option>
                  <option value="expired">Expired</option>
                </select>
              </div>

              <div className="md:col-span-2">
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as "newest" | "name" | "role")}
                  aria-label="Sort members"
                  className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                >
                  <option value="newest">Newest Joined</option>
                  <option value="name">Name (A–Z)</option>
                  <option value="role">Role Hierarchy</option>
                </select>
              </div>
            </section>

            {/* Members Section */}
            <section
              aria-labelledby="team-members-heading"
              className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] overflow-hidden"
            >
              <div className="px-4 sm:px-5 py-3.5 border-b border-[var(--dashboard-border)] flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 id="team-members-heading" className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                    Workspace Members
                  </h2>
                  <p className="text-xs text-[var(--dashboard-text-muted)]">
                    Showing {filteredMembers.length} of {members.length} collaborators
                  </p>
                </div>
              </div>

              {loading ? (
                <div className="p-5 space-y-3">
                  {Array.from({ length: 3 }).map((_, idx) => (
                    <div
                      key={idx}
                      className="h-14 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] animate-pulse"
                    />
                  ))}
                </div>
              ) : filteredMembers.length === 0 ? (
                <div className="p-8 text-center text-xs text-[var(--dashboard-text-secondary)]">
                  No workspace members match your current filters.
                </div>
              ) : (
                <>
                  {/* Desktop Table */}
                  <div className="hidden lg:block overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                          <th className="py-3 pl-5 pr-4">Member</th>
                          <th className="py-3 px-4">Role</th>
                          <th className="py-3 px-4">Permissions</th>
                          <th className="py-3 px-4">Joined</th>
                          <th className="py-3 pr-5 pl-4 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--dashboard-border-subtle)] text-xs">
                        {filteredMembers.map((m) => {
                          const isSelf = profile?.id === m.user_id;
                          const rowIsOwner =
                            m.role === "owner" || Boolean(org?.owner_id && org.owner_id === m.user_id);
                          const canEditThisRow = canManageTeam && !rowIsOwner && !isSelf;

                          return (
                            <tr key={m.id} className="hover:bg-[var(--dashboard-card-hover)] transition-colors">
                              <td className="py-3.5 pl-5 pr-4">
                                <div className="flex items-center gap-3">
                                  <div className="w-9 h-9 rounded-full bg-[var(--dashboard-info-bg)] border border-[var(--dashboard-info-border)] text-[var(--dashboard-cyan)] font-bold flex items-center justify-center shrink-0">
                                    {(m.name || m.email || "U")[0].toUpperCase()}
                                  </div>
                                  <div className="min-w-0">
                                    <div className="flex items-center gap-2">
                                      <span className="font-semibold text-[var(--dashboard-text-primary)] truncate">
                                        {m.name || m.email.split("@")[0]}
                                      </span>
                                      {isSelf && (
                                        <span className="px-1.5 py-0.5 rounded-md border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[10px] font-semibold text-[var(--dashboard-text-muted)]">
                                          You
                                        </span>
                                      )}
                                    </div>
                                    <div className="text-[11px] text-[var(--dashboard-text-muted)] truncate">
                                      {m.email}
                                    </div>
                                  </div>
                                </div>
                              </td>

                              <td className="py-3.5 px-4 whitespace-nowrap">
                                <span
                                  className={`inline-flex items-center px-2.5 py-0.5 rounded-full border text-xs font-semibold capitalize ${getRoleBadgeStyle(m.role, rowIsOwner)}`}
                                >
                                  {rowIsOwner ? "Owner" : m.role}
                                </span>
                              </td>

                              <td className="py-3.5 px-4 text-[var(--dashboard-text-secondary)]">
                                {getRoleDescription(m.role, rowIsOwner)}
                              </td>

                              <td className="py-3.5 px-4 text-[var(--dashboard-text-secondary)] tabular-nums whitespace-nowrap">
                                {m.created_at ? new Date(m.created_at).toLocaleDateString() : "Not recorded"}
                              </td>

                              <td className="py-3.5 pr-5 pl-4 text-right whitespace-nowrap">
                                <div className="inline-flex items-center justify-end gap-1.5">
                                  <button
                                    type="button"
                                    onClick={() => setDetailMember(m)}
                                    className="inline-flex items-center gap-1 h-8 px-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                                  >
                                    <Eye className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                                    <span>Details</span>
                                  </button>

                                  {canEditThisRow && (
                                    <>
                                      <select
                                        disabled={actionLoadingId === m.id}
                                        value={m.role}
                                        aria-label={`Change role for ${m.email}`}
                                        onChange={(e) => void handleRoleChange(m.id, e.target.value)}
                                        className="h-8 px-2 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-xs text-[var(--dashboard-text-primary)] cursor-pointer disabled:opacity-50"
                                      >
                                        {isOwner && <option value="admin">Admin</option>}
                                        <option value="member">Member</option>
                                        <option value="viewer">Viewer</option>
                                      </select>

                                      <button
                                        type="button"
                                        disabled={actionLoadingId === m.id}
                                        onClick={() =>
                                          setConfirmAction({
                                            kind: "remove_member",
                                            id: m.id,
                                            label: m.email,
                                          })
                                        }
                                        aria-label={`Remove ${m.email}`}
                                        className="p-2 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-critical)] transition-colors disabled:opacity-50 cursor-pointer"
                                      >
                                        <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                                      </button>
                                    </>
                                  )}
                                </div>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  {/* Mobile Cards */}
                  <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
                    {filteredMembers.map((m) => {
                      const isSelf = profile?.id === m.user_id;
                      const rowIsOwner =
                        m.role === "owner" || Boolean(org?.owner_id && org.owner_id === m.user_id);
                      const canEditThisRow = canManageTeam && !rowIsOwner && !isSelf;

                      return (
                        <article key={m.id} className="p-4 space-y-2.5 text-xs">
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <div className="font-bold text-[var(--dashboard-text-primary)] truncate">
                                {m.name || m.email.split("@")[0]} {isSelf ? "(You)" : ""}
                              </div>
                              <div className="text-[11px] text-[var(--dashboard-text-muted)] truncate">
                                {m.email}
                              </div>
                            </div>
                            <span
                              className={`inline-flex items-center px-2.5 py-0.5 rounded-full border text-[11px] font-semibold capitalize shrink-0 ${getRoleBadgeStyle(m.role, rowIsOwner)}`}
                            >
                              {rowIsOwner ? "Owner" : m.role}
                            </span>
                          </div>

                          <div className="text-[11px] text-[var(--dashboard-text-secondary)]">
                            {getRoleDescription(m.role, rowIsOwner)}
                          </div>

                          <div className="flex flex-wrap items-center gap-2 pt-1">
                            <button
                              type="button"
                              onClick={() => setDetailMember(m)}
                              className="inline-flex items-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                            >
                              <Eye className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
                              <span>Details</span>
                            </button>

                            {canEditThisRow && (
                              <>
                                <select
                                  disabled={actionLoadingId === m.id}
                                  value={m.role}
                                  aria-label={`Change role for ${m.email}`}
                                  onChange={(e) => void handleRoleChange(m.id, e.target.value)}
                                  className="h-9 px-2.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-xs text-[var(--dashboard-text-primary)]"
                                >
                                  {isOwner && <option value="admin">Admin</option>}
                                  <option value="member">Member</option>
                                  <option value="viewer">Viewer</option>
                                </select>
                                <button
                                  type="button"
                                  disabled={actionLoadingId === m.id}
                                  onClick={() =>
                                    setConfirmAction({
                                      kind: "remove_member",
                                      id: m.id,
                                      label: m.email,
                                    })
                                  }
                                  className="inline-flex items-center gap-1 h-9 px-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs font-semibold text-[var(--dashboard-critical)] cursor-pointer"
                                >
                                  <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                                  <span>Remove</span>
                                </button>
                              </>
                            )}
                          </div>
                        </article>
                      );
                    })}
                  </div>
                </>
              )}
            </section>

            {/* Invitations Section */}
            <section
              aria-labelledby="team-invites-heading"
              className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] shadow-[var(--dashboard-shadow-sm)] overflow-hidden"
            >
              <div className="px-4 sm:px-5 py-3.5 border-b border-[var(--dashboard-border)] flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 id="team-invites-heading" className="text-sm font-semibold text-[var(--dashboard-text-primary)]">
                    Team Invitations
                  </h2>
                  <p className="text-xs text-[var(--dashboard-text-muted)]">
                    Showing {filteredInvites.length} of {invitations.length} invitations
                  </p>
                </div>
              </div>

              {filteredInvites.length === 0 ? (
                <div className="p-8 text-center text-xs text-[var(--dashboard-text-secondary)]">
                  No invitations match the active status or search filters.
                </div>
              ) : (
                <>
                  <div className="hidden lg:block overflow-x-auto">
                    <table className="w-full text-left border-collapse">
                      <thead>
                        <tr className="border-b border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[11px] font-semibold uppercase tracking-wider text-[var(--dashboard-text-muted)]">
                          <th className="py-3 pl-5 pr-4">Invited Email</th>
                          <th className="py-3 px-4">Role</th>
                          <th className="py-3 px-4">Status</th>
                          <th className="py-3 px-4">Expires</th>
                          <th className="py-3 pr-5 pl-4 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[var(--dashboard-border-subtle)] text-xs">
                        {filteredInvites.map((inv) => (
                          <tr key={inv.id} className="hover:bg-[var(--dashboard-card-hover)] transition-colors">
                            <td className="py-3.5 pl-5 pr-4 font-semibold text-[var(--dashboard-text-primary)]">
                              {inv.invited_email}
                              {inv.resend_count > 0 && (
                                <span className="ml-2 text-[11px] text-[var(--dashboard-text-muted)]">
                                  ({inv.resend_count} resent)
                                </span>
                              )}
                            </td>
                            <td className="py-3.5 px-4 capitalize text-[var(--dashboard-text-secondary)]">
                              {inv.role}
                            </td>
                            <td className="py-3.5 px-4">
                              <span
                                className={`inline-flex items-center px-2.5 py-0.5 rounded-full border text-[11px] font-semibold uppercase ${
                                  inv.status === "pending"
                                    ? "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]"
                                    : inv.status === "accepted"
                                      ? "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]"
                                      : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)] border-[var(--dashboard-border)]"
                                }`}
                              >
                                {inv.status}
                              </span>
                            </td>
                            <td className="py-3.5 px-4 text-[var(--dashboard-text-secondary)] tabular-nums">
                              {new Date(inv.expires_at).toLocaleString()}
                            </td>
                            <td className="py-3.5 pr-5 pl-4 text-right whitespace-nowrap">
                              {canManageTeam && inv.status === "pending" ? (
                                <div className="inline-flex items-center gap-1.5">
                                  <button
                                    type="button"
                                    disabled={actionLoadingId === inv.id}
                                    onClick={() => void handleResendInvite(inv.id, inv.invited_email)}
                                    className="h-8 px-2.5 rounded-lg border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-xs font-semibold text-[var(--dashboard-cyan)] hover:opacity-90 disabled:opacity-50 cursor-pointer"
                                  >
                                    Resend
                                  </button>
                                  <button
                                    type="button"
                                    disabled={actionLoadingId === inv.id}
                                    onClick={() =>
                                      setConfirmAction({
                                        kind: "revoke_invite",
                                        id: inv.id,
                                        label: inv.invited_email,
                                      })
                                    }
                                    className="h-8 px-2.5 rounded-lg border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs font-semibold text-[var(--dashboard-critical)] hover:opacity-90 disabled:opacity-50 cursor-pointer"
                                  >
                                    Revoke
                                  </button>
                                </div>
                              ) : (
                                <span className="text-[var(--dashboard-text-muted)]">—</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  <div className="lg:hidden divide-y divide-[var(--dashboard-border-subtle)]">
                    {filteredInvites.map((inv) => (
                      <article key={inv.id} className="p-4 space-y-2.5 text-xs">
                        <div className="flex items-start justify-between gap-2">
                          <div className="font-semibold text-[var(--dashboard-text-primary)] break-all">
                            {inv.invited_email}
                          </div>
                          <span className="px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[10px] font-semibold uppercase shrink-0">
                            {inv.status}
                          </span>
                        </div>
                        <div className="text-[11px] text-[var(--dashboard-text-secondary)] capitalize">
                          Role: {inv.role} · Expires: {new Date(inv.expires_at).toLocaleDateString()}
                        </div>
                        {canManageTeam && inv.status === "pending" && (
                          <div className="flex items-center gap-2 pt-1">
                            <button
                              type="button"
                              disabled={actionLoadingId === inv.id}
                              onClick={() => void handleResendInvite(inv.id, inv.invited_email)}
                              className="h-9 px-3 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-xs font-semibold text-[var(--dashboard-cyan)] cursor-pointer"
                            >
                              Resend
                            </button>
                            <button
                              type="button"
                              disabled={actionLoadingId === inv.id}
                              onClick={() =>
                                setConfirmAction({
                                  kind: "revoke_invite",
                                  id: inv.id,
                                  label: inv.invited_email,
                                })
                              }
                              className="h-9 px-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs font-semibold text-[var(--dashboard-critical)] cursor-pointer"
                            >
                              Revoke
                            </button>
                          </div>
                        )}
                      </article>
                    ))}
                  </div>
                </>
              )}
            </section>
          </>
            )}
          </>
        )}
      </div>

      {/* Invite Collaborator Modal */}
      {isInviteModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="invite-member-modal-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
        >
          <div
            className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
            onClick={() => {
              if (!submittingInvite) setIsInviteModalOpen(false);
            }}
            aria-hidden="true"
          />
          <div className="relative z-10 w-full max-w-md max-h-[90vh] overflow-y-auto rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] shadow-[var(--dashboard-shadow)]">
            <div className="p-5 border-b border-[var(--dashboard-border)] flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-info-bg)] border border-[var(--dashboard-info-border)] text-[var(--dashboard-cyan)] flex items-center justify-center">
                  <Mail className="w-5 h-5" aria-hidden="true" />
                </div>
                <div>
                  <h2 id="invite-member-modal-title" className="text-base font-bold text-[var(--dashboard-text-primary)]">
                    Invite Team Member
                  </h2>
                  <p className="text-xs text-[var(--dashboard-text-muted)]">
                    Send an encrypted workspace invitation
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setIsInviteModalOpen(false)}
                disabled={submittingInvite}
                aria-label="Close modal"
                className="p-1.5 rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] hover:bg-[var(--dashboard-card-hover)] cursor-pointer"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>

            <form onSubmit={handleInvite} className="p-5 space-y-4 text-xs">
              {inviteError && (
                <div className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-[var(--dashboard-critical)] flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span>{inviteError}</span>
                </div>
              )}

              {inviteSuccess && (
                <div className="p-3 rounded-xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
                  <span>{inviteSuccess}</span>
                </div>
              )}

              <div>
                <label htmlFor="invite-email-input" className="block font-semibold text-[var(--dashboard-text-primary)] mb-1.5">
                  Email Address
                </label>
                <input
                  id="invite-email-input"
                  type="email"
                  required
                  value={inviteEmail}
                  onChange={(e) => setInviteEmail(e.target.value)}
                  placeholder="collaborator@company.com"
                  className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                />
              </div>

              <div className="space-y-2">
                <span className="block font-semibold text-[var(--dashboard-text-primary)]">
                  Assigned Role
                </span>

                {(
                  [
                    {
                      value: "member" as const,
                      label: "Member",
                      desc: "Can add websites, trigger scans, acknowledge alerts, and export reports.",
                    },
                    ...(isOwner
                      ? [
                          {
                            value: "admin" as const,
                            label: "Admin",
                            desc: "Full workspace access including team invitations, branding, and billing.",
                          },
                        ]
                      : []),
                    {
                      value: "viewer" as const,
                      label: "Viewer",
                      desc: "Read-only access to security posture, alerts, and existing reports.",
                    },
                  ] as const
                ).map((opt) => (
                  <label
                    key={opt.value}
                    className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-colors ${
                      inviteRole === opt.value
                        ? "border-[var(--dashboard-cyan)] bg-[var(--dashboard-info-bg)]"
                        : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)]"
                    }`}
                  >
                    <input
                      type="radio"
                      name="inviteRole"
                      checked={inviteRole === opt.value}
                      onChange={() => setInviteRole(opt.value)}
                      className="mt-0.5 accent-[var(--dashboard-primary)]"
                    />
                    <div>
                      <span className="font-bold text-[var(--dashboard-text-primary)] block">
                        {opt.label}
                      </span>
                      <span className="text-[11px] text-[var(--dashboard-text-secondary)]">
                        {opt.desc}
                      </span>
                    </div>
                  </label>
                ))}
              </div>

              <div className="pt-2 flex items-center justify-end gap-2 border-t border-[var(--dashboard-border-subtle)]">
                <button
                  type="button"
                  onClick={() => setIsInviteModalOpen(false)}
                  disabled={submittingInvite}
                  className="h-9 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingInvite || !inviteEmail.trim()}
                  className="h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
                >
                  {submittingInvite ? "Sending Invite..." : "Send Invitation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Member Details Modal */}
      {detailMember && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="member-detail-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
        >
          <div
            className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
            onClick={() => setDetailMember(null)}
            aria-hidden="true"
          />
          <div className="relative z-10 w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] p-6 shadow-[var(--dashboard-shadow)] space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2 id="member-detail-title" className="text-base font-bold text-[var(--dashboard-text-primary)]">
                  {detailMember.name || detailMember.email.split("@")[0]}
                </h2>
                <p className="text-xs text-[var(--dashboard-text-muted)]">{detailMember.email}</p>
              </div>
              <button
                type="button"
                onClick={() => setDetailMember(null)}
                aria-label="Close details"
                className="p-1.5 rounded-lg text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
            <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] p-4 space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-[var(--dashboard-text-muted)]">Workspace Role</span>
                <span className="font-semibold capitalize text-[var(--dashboard-text-primary)]">
                  {detailMember.role === "owner" || (org?.owner_id && org.owner_id === detailMember.user_id)
                    ? "Owner"
                    : detailMember.role}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--dashboard-text-muted)]">Joined Date</span>
                <span className="font-semibold text-[var(--dashboard-text-primary)]">
                  {detailMember.created_at ? new Date(detailMember.created_at).toLocaleString() : "Not recorded"}
                </span>
              </div>
              <div className="pt-2 border-t border-[var(--dashboard-border-subtle)] text-[var(--dashboard-text-secondary)]">
                {getRoleDescription(
                  detailMember.role,
                  detailMember.role === "owner" || Boolean(org?.owner_id && org.owner_id === detailMember.user_id)
                )}
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setDetailMember(null)}
                className="h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] text-xs font-semibold text-white cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Confirmation Modal (Remove Member / Revoke Invitation) */}
      {confirmAction && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="team-confirm-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
        >
          <div
            className="fixed inset-0 bg-[var(--dashboard-overlay)] backdrop-blur-xs"
            onClick={() => {
              if (!confirmSubmitting) setConfirmAction(null);
            }}
            aria-hidden="true"
          />
          <div className="relative z-10 w-full max-w-md rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-modal)] p-6 shadow-[var(--dashboard-shadow)] space-y-4">
            <h2 id="team-confirm-title" className="text-base font-bold text-[var(--dashboard-text-primary)]">
              {confirmAction.kind === "remove_member" ? "Remove Team Member?" : "Revoke Invitation?"}
            </h2>
            <p className="text-xs text-[var(--dashboard-text-secondary)] leading-relaxed">
              {confirmAction.kind === "remove_member"
                ? `Removing ${confirmAction.label} immediately revokes their access to websites, alerts, and reports in this workspace.`
                : `Revoking the pending invitation invalidates the email invite link previously sent to ${confirmAction.label}.`}
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={confirmSubmitting}
                onClick={() => setConfirmAction(null)}
                className="h-9 px-4 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={confirmSubmitting}
                onClick={() => void handleExecuteConfirm()}
                className="h-9 px-4 rounded-xl bg-[var(--dashboard-critical)] text-xs font-semibold text-white disabled:opacity-50 cursor-pointer"
              >
                {confirmSubmitting
                  ? "Processing..."
                  : confirmAction.kind === "remove_member"
                    ? "Remove Member"
                    : "Revoke Invitation"}
              </button>
            </div>
          </div>
        </div>
      )}

      <UpgradeModal
        isOpen={upgradeModalOpen}
        onClose={() => setUpgradeModalOpen(false)}
        contextType="team"
        featureName="Team Members & Collaboration"
        recommendedPlan="pro"
      />
    </DashboardLayout>
  );
}
