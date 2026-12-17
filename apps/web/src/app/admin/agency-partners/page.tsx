"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { AdminLayout } from "@/components/AdminLayout";
import { AgencyPartnerSectionNav } from "@/components/admin/AgencyPartnerSectionNav";
import { api } from "@/lib/api";
import type { AdminAgencyPartnerOverviewResponse } from "@/types";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Banknote,
  GitBranch,
  Handshake,
  Landmark,
  Layers,
  Loader2,
  Mail,
  Receipt,
  RefreshCw,
  Settings,
  ShieldCheck,
  TrendingUp,
  UserCheck,
} from "lucide-react";

function formatAdminDateTime(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function formatAdminAuditAction(action: string): string {
  return action
    .replace(/^PARTNER_/, "Partner ")
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function formatMinorAmount(currency: string, amountMinor: number): string {
  const curr = currency.toUpperCase();
  const value = amountMinor / 100;
  try {
    return new Intl.NumberFormat(curr === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency: curr,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
    }).format(value);
  } catch {
    return `${curr} ${value.toFixed(2)}`;
  }
}

export default function AdminAgencyPartnersOverviewPage() {
  const [data, setData] = useState<AdminAgencyPartnerOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getAdminAgencyPartnerOverview();
      setData(res);
    } catch (err: any) {
      setError(err?.message || "Failed to load Agency Partner overview metrics.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const sections = [
    {
      title: "Partner Applications",
      href: "/admin/partner-applications",
      icon: Handshake,
      metric: data ? `${data.applications_total} total` : "—",
      sub: data
        ? `${data.pending_actions.pending_applications} pending · ${data.pending_actions.approved_awaiting_invitation} awaiting invite`
        : "Review agency applications and issue activation invitations",
    },
    {
      title: "Active & Invited Partners",
      href: "/admin/partners",
      icon: UserCheck,
      metric: data ? `${data.partners_total} profiles` : "—",
      sub: data
        ? `${data.partners_by_status.active || 0} active · ${data.partners_by_status.invited || 0} invited`
        : "Directory of partner accounts separated from Agency SaaS",
    },
    {
      title: "Client Referrals",
      href: "/admin/partner-referrals",
      icon: GitBranch,
      metric: data ? `${data.referrals_total} referrals` : "—",
      sub: data
        ? `${data.pending_actions.referrals_awaiting_admin_review} awaiting review · ${data.active_attributions} active attributions`
        : "Verify customer confirmations and attribution eligibility",
    },
    {
      title: "Commission Ledger",
      href: "/admin/partner-commissions",
      icon: Receipt,
      metric: data
        ? Object.keys(data.commission_totals_by_currency).length > 0
          ? Object.entries(data.commission_totals_by_currency)
              .map(([c, m]) => formatMinorAmount(c, m))
              .join(" · ")
          : "0 entries"
        : "—",
      sub: "50% first payment & 20% lifetime recurring ledger entries",
    },
    {
      title: "Partner Payouts",
      href: "/admin/partner-payouts",
      icon: Banknote,
      metric: data
        ? `${data.pending_actions.pending_payouts} in queue`
        : "—",
      sub: data
        ? Object.keys(data.payout_paid_by_currency).length > 0
          ? `Paid: ${Object.entries(data.payout_paid_by_currency)
              .map(([c, m]) => formatMinorAmount(c, m))
              .join(" · ")}`
          : "Approve & record external bank/UPI settlement transfers"
        : "Settlement queue & external payment references",
    },
    {
      title: "Payout Batches",
      href: "/admin/partner-payouts/batches",
      icon: Layers,
      metric: data ? `${data.pending_actions.draft_or_pending_batches} open batches` : "—",
      sub: "Monthly currency-isolated payout batches",
    },
    {
      title: "Payout Profiles",
      href: "/admin/partner-payout-profiles",
      icon: Landmark,
      metric: data ? `${data.pending_actions.pending_payout_profiles} pending verification` : "—",
      sub: "Verify encrypted partner banking and UPI details",
    },
    {
      title: "Partner Analytics",
      href: "/admin/agency-partners/analytics",
      icon: TrendingUp,
      metric: data ? `${data.email_deliveries.total} partner emails` : "—",
      sub: "Funnel conversion, currency commissions & delivery metrics",
    },
    {
      title: "Program Settings",
      href: "/admin/agency-partners/settings",
      icon: Settings,
      metric: "Read-only policy",
      sub: "Commission rates, expiry rules & Resend email configuration",
    },
  ];

  return (
    <AdminLayout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-sky-400">
              <Handshake className="w-4 h-4" aria-hidden="true" />
              <span>Agency Partner Command Center</span>
            </div>
            <h1 className="text-2xl font-bold text-white tracking-tight">
              Agency Partner Program Overview
            </h1>
            <p className="text-sm text-slate-400">
              Unified workspace for partner applications, invitations, referrals, commissions, payouts, and email observability.
            </p>
          </div>
          <button
            type="button"
            onClick={loadOverview}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 text-xs font-semibold text-slate-200 transition-colors self-start"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
            <span>Refresh Metrics</span>
          </button>
        </div>

        <AgencyPartnerSectionNav />

        {loading && !data ? (
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-12 flex items-center justify-center gap-3 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin text-sky-400" />
            <span className="text-sm">Loading Agency Partner overview...</span>
          </div>
        ) : error ? (
          <div className="bg-rose-950/30 border border-rose-500/40 rounded-2xl p-5 flex items-start gap-3 text-rose-200">
            <AlertCircle className="w-5 h-5 text-rose-400 shrink-0 mt-0.5" />
            <div className="space-y-1 text-sm">
              <p className="font-semibold">Unable to load Agency Partner metrics</p>
              <p className="text-rose-200/80">{error}</p>
            </div>
          </div>
        ) : data ? (
          <>
            {/* Top-Level Operational KPIs */}
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
              <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-1">
                <p className="text-xs font-medium text-slate-400">Pending Applications</p>
                <p className="text-2xl font-bold text-amber-300">
                  {data.pending_actions.pending_applications}
                </p>
                <p className="text-[11px] text-slate-400">
                  {data.applications_by_status.under_review || 0} under review · {data.applications_by_status.approved || 0} approved
                </p>
              </div>
              <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-1">
                <p className="text-xs font-medium text-slate-400">Approved Awaiting Invite</p>
                <p className="text-2xl font-bold text-sky-300">
                  {data.pending_actions.approved_awaiting_invitation}
                </p>
                <p className="text-[11px] text-slate-400">
                  {data.invitations_by_status.pending || 0} active invitations sent
                </p>
              </div>
              <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-1">
                <p className="text-xs font-medium text-slate-400">Active Partners</p>
                <p className="text-2xl font-bold text-emerald-300">
                  {data.partners_by_status.active || 0}
                </p>
                <p className="text-[11px] text-slate-400">
                  {data.active_attributions} active client attribution(s)
                </p>
              </div>
              <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4 space-y-1">
                <p className="text-xs font-medium text-slate-400">Partner Email Health</p>
                <p className="text-2xl font-bold text-white">
                  {data.email_deliveries.sent_or_delivered}
                </p>
                <p className="text-[11px] text-slate-400">
                  {data.email_deliveries.queued_or_pending} queued ·{" "}
                  <span className={data.email_deliveries.failed_or_bounced > 0 ? "text-rose-400 font-semibold" : ""}>
                    {data.email_deliveries.failed_or_bounced} failed/bounced
                  </span>
                </p>
              </div>
            </div>

            {/* Workflow Directory Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {sections.map((section) => {
                const Icon = section.icon;
                return (
                  <Link
                    key={section.href}
                    href={section.href}
                    className="group rounded-2xl bg-slate-900 border border-slate-800 hover:border-sky-500/50 p-5 transition-colors flex flex-col justify-between gap-4"
                  >
                    <div className="space-y-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center justify-center w-9 h-9 rounded-xl bg-slate-800 text-sky-400 group-hover:bg-sky-500/20">
                          <Icon className="w-4 h-4" aria-hidden="true" />
                        </span>
                        <ArrowRight className="w-4 h-4 text-slate-500 group-hover:text-sky-400 transition-colors" aria-hidden="true" />
                      </div>
                      <div>
                        <h2 className="text-sm font-bold text-white">{section.title}</h2>
                        <p className="text-xs text-slate-400 mt-1">{section.sub}</p>
                      </div>
                    </div>
                    <div className="pt-3 border-t border-slate-800/80 text-xs font-semibold text-sky-300">
                      {section.metric}
                    </div>
                  </Link>
                );
              })}
            </div>

            {/* Pending Admin Action Items + Recent Partner Activity */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <section className="lg:col-span-5 rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-4">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-sky-400" aria-hidden="true" />
                  <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                    Action Queue
                  </h2>
                </div>
                <div className="space-y-2.5 text-xs">
                  {[
                    {
                      label: "Applications pending initial review",
                      count: data.pending_actions.pending_applications,
                      href: "/admin/partner-applications?status=pending",
                    },
                    {
                      label: "Approved applications awaiting first invitation",
                      count: data.pending_actions.approved_awaiting_invitation,
                      href: "/admin/partner-applications?status=approved",
                    },
                    {
                      label: "Customer-confirmed referrals awaiting review",
                      count: data.pending_actions.referrals_awaiting_admin_review,
                      href: "/admin/partner-referrals",
                    },
                    {
                      label: "Payout profiles awaiting verification",
                      count: data.pending_actions.pending_payout_profiles,
                      href: "/admin/partner-payout-profiles",
                    },
                    {
                      label: "Partner payouts in approval/settlement queue",
                      count: data.pending_actions.pending_payouts,
                      href: "/admin/partner-payouts",
                    },
                  ].map((item) => (
                    <Link
                      key={item.label}
                      href={item.href}
                      className="flex items-center justify-between gap-3 rounded-xl bg-slate-950/60 hover:bg-slate-800/70 border border-slate-800 px-3.5 py-2.5 transition-colors"
                    >
                      <span className="text-slate-300">{item.label}</span>
                      <span
                        className={`px-2 py-0.5 rounded-full font-bold ${
                          item.count > 0
                            ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                            : "bg-slate-800 text-slate-400"
                        }`}
                      >
                        {item.count}
                      </span>
                    </Link>
                  ))}
                </div>
                <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3 flex items-center gap-2.5 text-[11px] text-slate-400">
                  <Mail className="w-4 h-4 text-sky-400 shrink-0" aria-hidden="true" />
                  <span>
                    Agency Partner Program accounts are strictly isolated from SiteSecura&apos;s paid Agency SaaS tier.
                  </span>
                </div>
              </section>

              <section className="lg:col-span-7 rounded-2xl bg-slate-900 border border-slate-800 p-5 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Activity className="w-4 h-4 text-sky-400" aria-hidden="true" />
                    <h2 className="text-sm font-bold text-white uppercase tracking-wider">
                      Recent Partner Audit Activity
                    </h2>
                  </div>
                  <Link
                    href="/admin/audit-logs"
                    className="text-xs font-semibold text-sky-400 hover:text-sky-300"
                  >
                    Full Audit Logs
                  </Link>
                </div>

                {data.recent_activity.length === 0 ? (
                  <p className="text-xs text-slate-400 py-4">
                    No Agency Partner audit events recorded yet.
                  </p>
                ) : (
                  <ul className="space-y-2.5">
                    {data.recent_activity.map((event) => (
                      <li
                        key={event.id}
                        className="rounded-xl bg-slate-950/60 border border-slate-800 px-3.5 py-2.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                      >
                        <div>
                          <p className="font-semibold text-white">
                            {formatAdminAuditAction(event.action)}
                          </p>
                          <p className="text-[11px] text-slate-400 mt-0.5">
                            {event.actor_email || "System"}
                            {event.metadata?.application_reference
                              ? ` · ${event.metadata.application_reference}`
                              : event.metadata?.partner_reference
                              ? ` · ${event.metadata.partner_reference}`
                              : ""}
                          </p>
                        </div>
                        <span className="text-[11px] text-slate-400 shrink-0">
                          {formatAdminDateTime(event.created_at)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          </>
        ) : null}
      </div>
    </AdminLayout>
  );
}
