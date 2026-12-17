"use client";

import React, { useCallback, useEffect, useState } from "react";
import { AdminLayout } from "@/components/AdminLayout";
import {
  AdminSubscriptionDetailDrawer,
  AdminSubscriptionStatusBadge,
  formatMinorMoney,
} from "@/components/admin/AdminSubscriptionDetailDrawer";
import { api } from "@/lib/api";
import { PRICING_PLANS } from "@/lib/constants";
import type {
  AdminSubscriptionActionResponse,
  AdminSubscriptionDetailResponse,
  AdminSubscriptionItem,
  AdminSubscriptionOverviewResponse,
} from "@/types";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  CreditCard,
  Eye,
  Loader2,
  RefreshCw,
  Search,
  ShieldCheck,
  Sliders,
  Webhook,
  X,
} from "lucide-react";

const PAGE_SIZE = 25;

function formatShortDate(iso?: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

export default function AdminSubscriptionsPage() {
  const [overview, setOverview] = useState<AdminSubscriptionOverviewResponse | null>(null);
  const [items, setItems] = useState<AdminSubscriptionItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(0);

  // Filters & sorting
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [planFilter, setPlanFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [providerFilter, setProviderFilter] = useState("all");
  const [currencyFilter, setCurrencyFilter] = useState("all");
  const [cancelScheduledOnly, setCancelScheduledOnly] = useState(false);
  const [failedWebhookOnly, setFailedWebhookOnly] = useState(false);
  const [sortBy, setSortBy] = useState("created_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Detail Drawer state
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [selectedSubId, setSelectedSubId] = useState<string | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detail, setDetail] = useState<AdminSubscriptionDetailResponse | null>(null);

  // Override Plan modal state
  const [overrideTarget, setOverrideTarget] = useState<{
    orgId: string;
    orgName: string;
    currentPlan: string;
  } | null>(null);
  const [newPlan, setNewPlan] = useState("pro");
  const [reason, setReason] = useState("");
  const [overriding, setOverriding] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(0);
    }, 300);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const [ov, dir] = await Promise.all([
        api.getAdminSubscriptionOverview(),
        api.getAdminSubscriptionsDirectory({
          search: debouncedSearch || undefined,
          plan: planFilter !== "all" ? planFilter : undefined,
          status: statusFilter !== "all" ? statusFilter : undefined,
          provider: providerFilter !== "all" ? providerFilter : undefined,
          currency: currencyFilter !== "all" ? currencyFilter : undefined,
          cancel_at_period_end: cancelScheduledOnly ? true : undefined,
          has_failed_webhook: failedWebhookOnly ? true : undefined,
          sort_by: sortBy,
          sort_dir: sortDir,
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
        }),
      ]);
      setOverview(ov);
      setItems(dir.items);
      setTotal(dir.total);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load subscription billing data.");
    } finally {
      setLoading(false);
    }
  }, [
    debouncedSearch,
    planFilter,
    statusFilter,
    providerFilter,
    currencyFilter,
    cancelScheduledOnly,
    failedWebhookOnly,
    sortBy,
    sortDir,
    page,
  ]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const loadSubscriptionDetail = useCallback(async (subscriptionId: string) => {
    setSelectedSubId(subscriptionId);
    setDrawerOpen(true);
    setDetailLoading(true);
    setDetailError(null);
    try {
      const data = await api.getAdminSubscriptionDetail(subscriptionId);
      setDetail(data);
    } catch (err: unknown) {
      setDetailError(err instanceof Error ? err.message : "Failed to load subscription details.");
    } finally {
      setDetailLoading(false);
    }
  }, []);

  const openOverrideModal = (orgId: string, orgName: string, currentPlan: string) => {
    setOverrideTarget({ orgId, orgName, currentPlan });
    setNewPlan(currentPlan);
    setReason("");
  };

  const handleOverride = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!overrideTarget || overriding) return;
    if (!reason.trim()) {
      alert("Please enter an explicit justification reason.");
      return;
    }

    try {
      setOverriding(true);
      await api.overrideAdminPlan({
        organization_id: overrideTarget.orgId,
        new_plan: newPlan,
        reason: reason.trim(),
      });
      const activeSubId = selectedSubId;
      setOverrideTarget(null);
      await loadData();
      if (drawerOpen && activeSubId) {
        await loadSubscriptionDetail(activeSubId);
      }
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to override subscription tier.");
    } finally {
      setOverriding(false);
    }
  };

  const handleReconcile = async (
    subscriptionId: string,
    opReason: string
  ): Promise<AdminSubscriptionActionResponse> => {
    const res = await api.reconcileAdminSubscription(subscriptionId, opReason);
    await Promise.all([loadData(), loadSubscriptionDetail(subscriptionId)]);
    return res;
  };

  const handleCancel = async (
    subscriptionId: string,
    cancelAtPeriodEnd: boolean,
    opReason: string
  ): Promise<AdminSubscriptionActionResponse> => {
    const res = await api.cancelAdminSubscription(subscriptionId, {
      cancel_at_period_end: cancelAtPeriodEnd,
      reason: opReason,
    });
    await Promise.all([loadData(), loadSubscriptionDetail(subscriptionId)]);
    return res;
  };

  const handleRetryWebhook = async (
    webhookEventId: string,
    opReason: string
  ): Promise<AdminSubscriptionActionResponse> => {
    const res = await api.retryAdminSubscriptionWebhook(webhookEventId, opReason);
    if (selectedSubId) {
      await Promise.all([loadData(), loadSubscriptionDetail(selectedSubId)]);
    } else {
      await loadData();
    }
    return res;
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const inrVol = overview?.currency_breakdown.find((c) => c.currency === "inr");
  const usdVol = overview?.currency_breakdown.find((c) => c.currency === "usd");

  return (
    <AdminLayout>
      <div className="max-w-7xl mx-auto space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white flex items-center gap-2.5">
              <CreditCard className="w-6 h-6 text-cyan-400" />
              Subscriptions &amp; Billing Operations
            </h1>
            <p className="text-slate-400 text-sm mt-1">
              Inspect Razorpay (INR), Dodo Payments (USD), and legacy tenant billing with audited controls.
            </p>
          </div>
          <button
            type="button"
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-50 self-start"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>

        {/* Overview KPI Grid + Strictly Separated INR vs USD Volume */}
        {overview && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4">
                <div className="text-xs text-slate-400">Total Tenants</div>
                <div className="text-2xl font-bold text-white mt-1">{overview.total_subscriptions}</div>
              </div>
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4">
                <div className="text-xs text-slate-400">Active Paid</div>
                <div className="text-2xl font-bold text-emerald-400 mt-1">
                  {overview.active_paid_subscriptions}
                </div>
              </div>
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4">
                <div className="text-xs text-slate-400">Cancel Scheduled</div>
                <div className="text-2xl font-bold text-amber-300 mt-1">
                  {overview.cancel_at_period_end_count}
                </div>
              </div>
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4">
                <div className="text-xs text-slate-400">Past Due / Hold</div>
                <div className="text-2xl font-bold text-orange-400 mt-1">
                  {overview.past_due_or_on_hold_count}
                </div>
              </div>
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4">
                <div className="text-xs text-slate-400">Failed Webhooks</div>
                <div className="text-2xl font-bold text-red-400 mt-1">{overview.failed_webhooks_count}</div>
              </div>
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4">
                <div className="text-xs text-slate-400">Failed / Disputed 30d</div>
                <div className="text-2xl font-bold text-slate-200 mt-1">
                  {overview.failed_payments_30d_count}{" "}
                  <span className="text-xs font-normal text-slate-400">
                    ({overview.disputed_open_count} open disputes)
                  </span>
                </div>
              </div>
            </div>

            {/* Strictly Isolated Currency Breakdown (INR vs USD) */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4 flex items-center justify-between gap-4">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-blue-300">
                    Domestic INR (Razorpay) — 30d Billed Charge Volume
                  </div>
                  <div className="text-xl font-bold text-white mt-1">
                    {formatMinorMoney(inrVol?.succeeded_volume_30d_minor ?? 0, "inr")}
                  </div>
                  <div className="text-xs text-slate-400 mt-0.5">
                    Active INR Paid: {inrVol?.active_paid_count ?? 0} • 30d Refunded:{" "}
                    {formatMinorMoney(inrVol?.refunded_volume_30d_minor ?? 0, "inr")}
                  </div>
                </div>
                <span className="px-2.5 py-1 rounded-lg bg-blue-500/10 border border-blue-500/20 text-xs font-bold text-blue-300">
                  INR
                </span>
              </div>

              <div className="bg-[#0d1527] border border-slate-800 rounded-xl p-4 flex items-center justify-between gap-4">
                <div>
                  <div className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
                    International USD (Dodo Payments) — 30d Billed Charge Volume
                  </div>
                  <div className="text-xl font-bold text-white mt-1">
                    {formatMinorMoney(usdVol?.succeeded_volume_30d_minor ?? 0, "usd")}
                  </div>
                  <div className="text-xs text-slate-400 mt-0.5">
                    Active USD Paid: {usdVol?.active_paid_count ?? 0} • 30d Refunded:{" "}
                    {formatMinorMoney(usdVol?.refunded_volume_30d_minor ?? 0, "usd")}
                  </div>
                </div>
                <span className="px-2.5 py-1 rounded-lg bg-cyan-500/10 border border-cyan-500/20 text-xs font-bold text-cyan-300">
                  USD
                </span>
              </div>
            </div>
          </div>
        )}

        {/* Search, Filter & Sort Toolbar */}
        <div className="bg-[#0d1527] border border-slate-800 rounded-2xl p-4 space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <div className="lg:col-span-2 relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search org, owner email, or gateway ID..."
                className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-white placeholder:text-slate-500 focus:outline-none focus:border-cyan-500"
              />
            </div>

            <select
              aria-label="Filter by plan"
              value={planFilter}
              onChange={(e) => {
                setPlanFilter(e.target.value);
                setPage(0);
              }}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="all">All Plans</option>
              <option value="free">Free</option>
              <option value="basic">Basic</option>
              <option value="pro">Pro</option>
              <option value="agency">Agency</option>
            </select>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(0);
              }}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="all">All Statuses</option>
              <option value="active">Active</option>
              <option value="trialing">Trialing</option>
              <option value="past_due">Past Due</option>
              <option value="on_hold">On Hold</option>
              <option value="paused">Paused</option>
              <option value="canceled">Canceled</option>
              <option value="expired">Expired</option>
            </select>

            <select
              aria-label="Filter by provider"
              value={providerFilter}
              onChange={(e) => {
                setProviderFilter(e.target.value);
                setPage(0);
              }}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="all">All Providers</option>
              <option value="razorpay">Razorpay</option>
              <option value="dodo">Dodo Payments</option>
              <option value="none">None (Free)</option>
              <option value="stripe">Stripe (Legacy)</option>
            </select>

            <select
              aria-label="Filter by currency"
              value={currencyFilter}
              onChange={(e) => {
                setCurrencyFilter(e.target.value);
                setPage(0);
              }}
              className="px-3 py-2 rounded-xl bg-slate-900 border border-slate-700 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
            >
              <option value="all">All Currencies</option>
              <option value="inr">INR (₹)</option>
              <option value="usd">USD ($)</option>
            </select>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300">
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={cancelScheduledOnly}
                  onChange={(e) => {
                    setCancelScheduledOnly(e.target.checked);
                    setPage(0);
                  }}
                  className="rounded border-slate-600 bg-slate-900 text-cyan-500"
                />
                Scheduled cancellations only
              </label>
              <label className="inline-flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={failedWebhookOnly}
                  onChange={(e) => {
                    setFailedWebhookOnly(e.target.checked);
                    setPage(0);
                  }}
                  className="rounded border-slate-600 bg-slate-900 text-red-500"
                />
                Has failed webhooks
              </label>
            </div>

            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-400">Sort:</span>
              <select
                aria-label="Sort subscriptions"
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value);
                  setPage(0);
                }}
                className="px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-200"
              >
                <option value="created_at">Created Date</option>
                <option value="updated_at">Last Updated</option>
                <option value="current_period_end">Period End</option>
                <option value="amount_cents">Amount</option>
                <option value="plan">Plan</option>
                <option value="status">Status</option>
              </select>
              <button
                type="button"
                onClick={() => setSortDir((d) => (d === "desc" ? "asc" : "desc"))}
                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-xs text-slate-200 hover:bg-slate-800"
              >
                <ArrowUpDown className="w-3.5 h-3.5" />
                {sortDir.toUpperCase()}
              </button>
            </div>
          </div>
        </div>

        {/* Error banner */}
        {error && (
          <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-300 text-sm flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Directory Table */}
        <div className="bg-[#0d1527] border border-slate-800 rounded-2xl overflow-hidden">
          {loading ? (
            <div className="p-12 flex items-center justify-center text-slate-400">
              <Loader2 className="w-6 h-6 animate-spin mr-3 text-cyan-400" />
              Loading subscriptions directory...
            </div>
          ) : items.length === 0 ? (
            <div className="p-12 text-center space-y-2">
              <div className="text-slate-300 font-medium">No matching subscriptions found</div>
              <div className="text-xs text-slate-500">
                Try clearing filters or broadening your search query.
              </div>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-slate-900/60 border-b border-slate-800 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                    <th className="py-3.5 px-5">Organization</th>
                    <th className="py-3.5 px-4">Plan &amp; Status</th>
                    <th className="py-3.5 px-4">Provider &amp; Billing</th>
                    <th className="py-3.5 px-4">Scan Quota</th>
                    <th className="py-3.5 px-4">Period &amp; Health</th>
                    <th className="py-3.5 px-5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80 text-sm">
                  {items.map((sub) => {
                    const usagePct =
                      sub.scans_limit > 0
                        ? Math.min(100, Math.round((sub.scans_used / sub.scans_limit) * 100))
                        : 0;

                    return (
                      <tr key={sub.id} className="hover:bg-slate-800/30 transition-colors">
                        <td className="py-3.5 px-5">
                          <div className="font-semibold text-white">{sub.organization_name}</div>
                          <div className="text-xs text-slate-400">{sub.owner_email || "—"}</div>
                          <div className="text-[11px] text-slate-500 font-mono">
                            {sub.provider_subscription_id_masked ||
                              sub.razorpay_subscription_id_masked ||
                              sub.stripe_subscription_id ||
                              sub.organization_id.slice(0, 8)}
                          </div>
                        </td>
                        <td className="py-3.5 px-4 space-y-1">
                          <div>
                            <span
                              className={`px-2 py-0.5 rounded-full text-xs font-bold uppercase ${
                                sub.plan === "agency"
                                  ? "bg-purple-500/20 text-purple-300 border border-purple-500/30"
                                  : sub.plan === "pro"
                                  ? "bg-cyan-500/20 text-cyan-300 border border-cyan-500/30"
                                  : sub.plan === "basic"
                                  ? "bg-blue-500/20 text-blue-300 border border-blue-500/30"
                                  : "bg-slate-800 text-slate-300 border border-slate-700"
                              }`}
                            >
                              {sub.plan}
                            </span>
                          </div>
                          <div>
                            <AdminSubscriptionStatusBadge status={sub.status} />
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-xs">
                          <div className="font-semibold text-slate-200 uppercase">
                            {sub.provider} • {sub.currency}
                          </div>
                          <div className="text-slate-400">
                            {formatMinorMoney(sub.amount_cents, sub.currency)} / {sub.billing_interval}
                          </div>
                        </td>
                        <td className="py-3.5 px-4">
                          <div className="w-32 space-y-1">
                            <div className="flex justify-between text-xs text-slate-300">
                              <span>{sub.scans_used} used</span>
                              <span className="text-slate-500">
                                {sub.scans_limit >= 999999 ? "∞" : `/ ${sub.scans_limit}`}
                              </span>
                            </div>
                            <div className="w-full bg-slate-800 h-1.5 rounded-full overflow-hidden">
                              <div
                                className={`h-full rounded-full ${
                                  usagePct > 90
                                    ? "bg-red-500"
                                    : usagePct > 70
                                    ? "bg-amber-500"
                                    : "bg-cyan-500"
                                }`}
                                style={{ width: `${sub.scans_limit >= 999999 ? 10 : usagePct}%` }}
                              />
                            </div>
                          </div>
                        </td>
                        <td className="py-3.5 px-4 text-xs text-slate-400 space-y-1">
                          <div>Ends: {formatShortDate(sub.current_period_end)}</div>
                          {sub.cancel_at_period_end && (
                            <div className="inline-flex items-center gap-1 text-[11px] text-amber-300 font-semibold">
                              <AlertTriangle className="w-3 h-3" /> Cancels at period end
                            </div>
                          )}
                          {sub.failed_webhook_count > 0 && (
                            <div className="inline-flex items-center gap-1 text-[11px] text-red-400 font-semibold">
                              <Webhook className="w-3 h-3" /> {sub.failed_webhook_count} failed webhook(s)
                            </div>
                          )}
                        </td>
                        <td className="py-3.5 px-5 text-right">
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => loadSubscriptionDetail(sub.id)}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/30 text-cyan-300 text-xs font-semibold transition-colors"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              Inspect
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                openOverrideModal(sub.organization_id, sub.organization_name, sub.plan)
                              }
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 text-xs font-semibold transition-colors"
                            >
                              <Sliders className="w-3.5 h-3.5" />
                              Override
                            </button>
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {/* Pagination Footer */}
          {!loading && total > 0 && (
            <div className="px-4 sm:px-5 py-3.5 border-t border-slate-800 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
              <span>
                Showing {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, total)} of {total}{" "}
                subscriptions
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-slate-300 disabled:opacity-40 hover:bg-slate-800"
                >
                  <ChevronLeft className="w-3.5 h-3.5" /> Prev
                </button>
                <span className="text-slate-300 font-medium">
                  Page {page + 1} of {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page + 1 >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-900 border border-slate-700 text-slate-300 disabled:opacity-40 hover:bg-slate-800"
                >
                  Next <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}
        </div>

        {/* Gateway Operations Architecture Note */}
        <div className="bg-[#0d1527] border border-slate-800 rounded-2xl p-5 flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 text-cyan-400 shrink-0 mt-0.5" />
          <div className="text-xs text-slate-400 leading-relaxed space-y-1">
            <div className="text-sm font-semibold text-white">
              Dual-Gateway Billing &amp; Audit Enforcement
            </div>
            <p>
              Domestic INR plans run on Razorpay and international USD plans run on Dodo Payments, with
              legacy Stripe kept read-only for historical compatibility. Refunds remain read-only/deferred
              to provider dashboards in this release, and every administrative override, reconciliation,
              cancellation, or webhook retry appends an immutable record to Security Audit Logs.
            </p>
          </div>
        </div>

        {/* Subscription Detail Drawer */}
        <AdminSubscriptionDetailDrawer
          open={drawerOpen}
          loading={detailLoading}
          error={detailError}
          detail={detail}
          onClose={() => setDrawerOpen(false)}
          onOpenOverride={openOverrideModal}
          onReconcile={handleReconcile}
          onCancel={handleCancel}
          onRetryWebhook={handleRetryWebhook}
        />

        {/* Manual Plan Override Modal */}
        {overrideTarget && (
          <div
            role="dialog"
            aria-modal="true"
            className="fixed inset-0 z-[60] flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm"
          >
            <div className="w-full max-w-md max-h-[90vh] overflow-y-auto bg-[#0d1527] border border-slate-700 rounded-2xl p-5 sm:p-6 shadow-2xl">
              <div className="flex items-center justify-between gap-2 mb-4">
                <h3 className="text-lg font-bold text-white flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-cyan-400 shrink-0" />
                  Manual Plan Override
                </h3>
                <button
                  type="button"
                  onClick={() => setOverrideTarget(null)}
                  className="min-h-[36px] min-w-[36px] inline-flex items-center justify-center rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
                  aria-label="Close modal"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="mb-4 p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-xs">
                <div className="text-slate-400">Organization</div>
                <div className="text-white font-semibold mt-0.5">{overrideTarget.orgName}</div>
                <div className="text-slate-400 mt-1">
                  Current Plan:{" "}
                  <span className="text-cyan-400 font-bold uppercase">{overrideTarget.currentPlan}</span>
                </div>
              </div>

              <form onSubmit={handleOverride} className="space-y-4">
                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">Target Tier</label>
                  <select
                    value={newPlan}
                    onChange={(e) => setNewPlan(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-white text-sm focus:outline-none focus:border-cyan-500"
                  >
                    {PRICING_PLANS.map((tier) => (
                      <option key={tier.id} value={tier.id}>
                        {tier.name} Tier ({tier.websiteLimit} {tier.websiteLimit === 1 ? "Site" : "Sites"} /{" "}
                        {tier.scansLimit.toLocaleString("en-US")} Scans/mo)
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-300 mb-1.5">
                    Mandatory Audit Justification Reason *
                  </label>
                  <textarea
                    required
                    rows={3}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder="e.g., Enterprise sales pilot agreement approved by billing ops..."
                    className="w-full px-3 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-white text-sm focus:outline-none focus:border-cyan-500"
                  />
                </div>

                <div className="flex items-start gap-2 p-2.5 rounded-xl bg-amber-500/10 border border-amber-500/20 text-xs text-amber-300">
                  <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
                  <span>
                    Plan changes take effect immediately and are immutably recorded in Security Audit
                    Logs.
                  </span>
                </div>

                <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => setOverrideTarget(null)}
                    className="px-4 py-2 rounded-xl text-sm font-medium text-slate-400 hover:text-white bg-slate-800 hover:bg-slate-700 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={overriding || !reason.trim()}
                    className="flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 text-white transition-all"
                  >
                    {overriding && <Loader2 className="w-4 h-4 animate-spin" />}
                    Apply Override
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </AdminLayout>
  );
}
