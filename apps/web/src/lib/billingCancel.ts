import { canManageWorkspace } from "@/lib/permissions";
import type { OnboardingStatus, UserProfile } from "@/types";

export interface OnboardingCancelDecisionInput {
  authLoading: boolean;
  isAuthenticated: boolean;
  profile?: Pick<UserProfile, "membership_role"> | null;
  membershipRole?: string | null;
  onboardingStatus?: OnboardingStatus | null;
  correlationId?: string;
}

/**
 * Determines whether the /billing/cancel page should record an onboarding
 * checkout cancellation via POST /api/v1/onboarding/cancel-checkout.
 *
 * Security & correctness invariants:
 * - Waits until authentication state has settled (!authLoading).
 * - Never calls owner/admin-only onboarding cancel-checkout for members, viewers,
 *   or users lacking valid workspace membership.
 * - Preserves onboarding cancellation recording for authenticated owners/admins
 *   when onboarding is incomplete or a checkout session correlation ID exists.
 */
export function shouldRecordOnboardingCancel({
  authLoading,
  isAuthenticated,
  profile,
  membershipRole,
  onboardingStatus,
  correlationId,
}: OnboardingCancelDecisionInput): boolean {
  if (authLoading || !isAuthenticated) {
    return false;
  }
  if (!canManageWorkspace(profile, membershipRole)) {
    return false;
  }
  return onboardingStatus !== "completed" || Boolean(correlationId);
}

/**
 * Resolves the safe "Try Checkout Again" destination on /billing/cancel:
 * - Owners/admins with incomplete onboarding return to /onboarding/plan.
 * - Established workspace members (including member/viewer) return to /dashboard/billing.
 */
export function resolveBillingCancelRetryHref(opts: {
  profile?: Pick<UserProfile, "membership_role"> | null;
  membershipRole?: string | null;
  onboardingStatus?: OnboardingStatus | null;
  preferredCurrency?: "inr" | "usd" | null;
}): string {
  const canOnboard =
    canManageWorkspace(opts.profile, opts.membershipRole) &&
    opts.onboardingStatus !== "completed";
  if (canOnboard) {
    return opts.preferredCurrency
      ? `/onboarding/plan?currency=${opts.preferredCurrency}`
      : "/onboarding/plan";
  }
  return "/dashboard/billing";
}
