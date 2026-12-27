"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Check,
  CheckCircle2,
  Clock,
  Compass,
  CreditCard,
  Globe,
  HelpCircle,
  Loader2,
  Mail,
  MessageSquare,
  Radar,
  RefreshCw,
  Search,
  Send,
  Settings,
  ShieldCheck,
  Ticket,
  Users,
  X,
} from "lucide-react";
import { DashboardLayout } from "@/components/DashboardLayout";
import { DashboardMetricCard } from "@/components/dashboard/DashboardMetricCard";
import { useDashboardTour } from "@/components/dashboard/tour/DashboardTourContext";
import {
  DashboardLoadError,
  DashboardLoadErrorBanner,
  extractDashboardLoadError,
} from "@/components/dashboard/DashboardLoadErrorBanner";
import { api } from "@/lib/api";
import { useAuth } from "@/components/auth/AuthProvider";
import type { SupportTicketDetail, SupportTicketItem } from "@/types";

const CATEGORIES = [
  {
    id: "security",
    title: "Website Security & Checks",
    description: "SSL/TLS checks, headers, DNS posture, and remediation details.",
    href: "/docs",
    icon: ShieldCheck,
    tag: "Documentation",
    keywords: ["security", "checks", "ssl", "tls", "hsts", "remediation", "headers"],
  },
  {
    id: "scanning",
    title: "Scanning Engine & Reports",
    description: "Deep scans, score breakdowns, and executive PDF report downloads.",
    href: "/dashboard/reports",
    icon: Radar,
    tag: "Reports",
    keywords: ["scan", "scanner", "reports", "pdf", "deep scan"],
  },
  {
    id: "billing",
    title: "Billing & Subscriptions",
    description: "Plans, Razorpay/Dodo receipts, billing cycle, and quotas.",
    href: "/dashboard/billing",
    icon: CreditCard,
    tag: "Billing",
    keywords: ["billing", "subscription", "razorpay", "dodo", "invoices", "pricing"],
  },
  {
    id: "websites",
    title: "Websites & Monitoring",
    description: "Monitored domains, automated schedules, and security alerts.",
    href: "/dashboard/websites",
    icon: Globe,
    tag: "Assets",
    keywords: ["websites", "domains", "monitoring", "alerts"],
  },
  {
    id: "team",
    title: "Team & Access Control",
    description: "Collaborators, role permissions, and team invitations.",
    href: "/dashboard/team",
    icon: Users,
    tag: "Team",
    keywords: ["team", "members", "roles", "invites"],
  },
  {
    id: "settings",
    title: "Account & Settings",
    description: "Profile identity, notification toggles, and theme preferences.",
    href: "/dashboard/settings",
    icon: Settings,
    tag: "Account",
    keywords: ["settings", "profile", "notifications", "theme"],
  },
];

const RESOURCES = [
  {
    id: "docs",
    title: "Documentation",
    description: "Read how SiteSecura inspects domains and recommends defensive fixes.",
    href: "/docs",
    actionLabel: "Open Documentation",
    icon: BookOpen,
  },
  {
    id: "articles",
    title: "Security Guides",
    description: "Practical articles covering HTTPS, CSP, SPF, DMARC, and headers.",
    href: "/blog",
    actionLabel: "Browse Guides",
    icon: MessageSquare,
  },
  {
    id: "email",
    title: "Direct Email",
    description: "Email support@sitesecura.com directly for compliance or account inquiries.",
    href: "mailto:support@sitesecura.com",
    actionLabel: "Email support@sitesecura.com",
    icon: Mail,
    isExternal: true,
  },
];

export default function SupportPage() {
  const { isAuthenticated, loading: authLoading } = useAuth();
  const { startTour } = useDashboardTour();

  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [priority, setPriority] = useState<"low" | "normal" | "high" | "urgent">("normal");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState("");
  const [ticketStatusFilter, setTicketStatusFilter] = useState<"all" | "open" | "in_progress" | "resolved">("all");
  const [tickets, setTickets] = useState<SupportTicketItem[]>([]);
  const [ticketsLoading, setTicketsLoading] = useState(true);
  const [ticketsError, setTicketsError] = useState<DashboardLoadError | null>(null);

  const [selectedTicket, setSelectedTicket] = useState<SupportTicketDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [replyText, setReplyText] = useState("");
  const [replySending, setReplySending] = useState(false);

  const loadTickets = useCallback(async () => {
    setTicketsLoading(true);
    setTicketsError(null);
    try {
      const list = await api.getSupportTickets(50, 0);
      setTickets(list || []);
    } catch (err) {
      setTicketsError(extractDashboardLoadError(err, "Unable to load support tickets."));
    } finally {
      setTicketsLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && isAuthenticated) {
      void loadTickets();
    }
  }, [authLoading, isAuthenticated, loadTickets]);

  const openTicket = async (ticketId: string) => {
    setDetailLoading(true);
    setDetailError(null);
    try {
      const detail = await api.getSupportTicketDetail(ticketId);
      setSelectedTicket(detail);
    } catch (err: unknown) {
      setDetailError(err instanceof Error ? err.message : "Failed to load ticket conversation.");
    } finally {
      setDetailLoading(false);
    }
  };

  const handleCustomerReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTicket || !replyText.trim()) return;
    setReplySending(true);
    setFormError(null);
    try {
      const created = await api.replyToSupportTicket(selectedTicket.id, replyText.trim());
      setSelectedTicket((prev) =>
        prev ? { ...prev, messages: [...prev.messages, created] } : prev
      );
      setReplyText("");
      await loadTickets();
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : "Failed to send support reply.");
    } finally {
      setReplySending(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (subject.trim().length < 3 || message.trim().length < 5) {
      setFormError("Please enter a subject (3+ characters) and description (5+ characters).");
      return;
    }
    setSubmitting(true);
    setFormError(null);
    try {
      await api.createSupportTicket({
        subject: subject.trim(),
        message: message.trim(),
        priority,
      });
      setSubmitted(true);
      setSubject("");
      setMessage("");
      await loadTickets();
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : "Failed to submit support ticket.");
    } finally {
      setSubmitting(false);
    }
  };

  const ticketMetrics = useMemo(() => {
    const openCount = tickets.filter((t) => t.status === "open").length;
    const pendingCount = tickets.filter(
      (t) => t.status === "in_progress" || t.status === "pending"
    ).length;
    const resolvedCount = tickets.filter(
      (t) => t.status === "resolved" || t.status === "closed"
    ).length;
    return { openCount, pendingCount, resolvedCount };
  }, [tickets]);

  const normalizedQuery = searchQuery.trim().toLowerCase();
  const filteredCategories = CATEGORIES.filter((cat) => {
    if (!normalizedQuery) return true;
    return (
      cat.title.toLowerCase().includes(normalizedQuery) ||
      cat.description.toLowerCase().includes(normalizedQuery) ||
      cat.keywords.some((k) => k.includes(normalizedQuery))
    );
  });

  const filteredTickets = useMemo(() => {
    return tickets.filter((t) => {
      if (ticketStatusFilter !== "all") {
        const st = (t.status || "").toLowerCase();
        if (ticketStatusFilter === "resolved" && st !== "resolved" && st !== "closed") return false;
        if (ticketStatusFilter === "in_progress" && st !== "in_progress" && st !== "pending") return false;
        if (ticketStatusFilter === "open" && st !== "open") return false;
      }
      if (normalizedQuery) {
        return (
          t.subject.toLowerCase().includes(normalizedQuery) ||
          t.message.toLowerCase().includes(normalizedQuery)
        );
      }
      return true;
    });
  }, [tickets, ticketStatusFilter, normalizedQuery]);

  return (
    <DashboardLayout>
      <div className="space-y-6 pb-8">
        {/* Header */}
        <section
          aria-labelledby="support-page-title"
          className="flex flex-col xl:flex-row xl:items-center justify-between gap-4"
        >
          <div className="space-y-1.5">
            <h1
              id="support-page-title"
              className="text-2xl sm:text-[30px] font-bold tracking-tight text-[var(--dashboard-text-primary)] leading-tight"
            >
              Support Center
            </h1>
            <p className="text-sm text-[var(--dashboard-text-secondary)] max-w-2xl">
              Search help topics, track customer support tickets, and contact the SiteSecura team.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={startTour}
              className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)] cursor-pointer outline-none focus-visible:ring-2 focus-visible:ring-[var(--dashboard-focus-ring)]"
            >
              <Compass className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
              <span>Take Dashboard Tour</span>
            </button>

            <button
              type="button"
              onClick={() => void loadTickets()}
              disabled={ticketsLoading}
              className="inline-flex items-center gap-1.5 h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-secondary)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${ticketsLoading ? "animate-spin" : ""}`} aria-hidden="true" />
              <span>Refresh Tickets</span>
            </button>

            <a
              href="#contact-support"
              className="inline-flex items-center gap-1.5 h-10 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-xs font-semibold text-white"
            >
              <Send className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Contact Support</span>
            </a>
          </div>
        </section>

        {/* Real Ticket Metrics */}
        <section aria-label="Support ticket metrics" className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <DashboardMetricCard
            title="Open Tickets"
            value={ticketMetrics.openCount}
            statusLabel={ticketMetrics.openCount > 0 ? "Active" : "None open"}
            statusTone={ticketMetrics.openCount > 0 ? "info" : "neutral"}
            subtitle="Submitted inquiries awaiting triage"
            icon={Ticket}
            iconTone="primary"
            loading={ticketsLoading}
          />
          <DashboardMetricCard
            title="Pending Responses"
            value={ticketMetrics.pendingCount}
            statusLabel="In Progress"
            statusTone={ticketMetrics.pendingCount > 0 ? "warning" : "neutral"}
            subtitle="Currently under review by support"
            icon={Clock}
            iconTone="warning"
            loading={ticketsLoading}
          />
          <DashboardMetricCard
            title="Resolved Tickets"
            value={ticketMetrics.resolvedCount}
            statusLabel="Closed"
            statusTone="success"
            subtitle="Completed support requests"
            icon={CheckCircle2}
            iconTone="success"
            loading={ticketsLoading}
          />
        </section>

        {/* Search Input */}
        <div className="relative">
          <Search
            className="w-4 h-4 text-[var(--dashboard-text-muted)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none"
            aria-hidden="true"
          />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search help topics or your support tickets (e.g., SSL, billing, PDF)..."
            aria-label="Search help topics and support tickets"
            className="w-full h-11 pl-10 pr-10 rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] text-sm text-[var(--dashboard-text-primary)] placeholder:text-[var(--dashboard-text-muted)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => setSearchQuery("")}
              aria-label="Clear support search"
              className="absolute right-3 top-1/2 -translate-y-1/2 p-1 text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          )}
        </div>

        {/* Help Categories */}
        {filteredCategories.length > 0 && (
          <section className="space-y-3">
            <h2 className="text-base font-bold text-[var(--dashboard-text-primary)]">Quick Navigation</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {filteredCategories.map((cat) => {
                const Icon = cat.icon;
                return (
                  <Link
                    key={cat.id}
                    href={cat.href}
                    className="group rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] hover:border-[var(--dashboard-cyan)] p-5 shadow-[var(--dashboard-shadow-sm)] flex flex-col justify-between transition-colors"
                  >
                    <div>
                      <div className="flex items-center justify-between mb-3">
                        <div className="w-9 h-9 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] flex items-center justify-center">
                          <Icon className="w-4 h-4" aria-hidden="true" />
                        </div>
                        <span className="text-[10px] font-semibold uppercase px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-muted)]">
                          {cat.tag}
                        </span>
                      </div>
                      <h3 className="text-sm font-bold text-[var(--dashboard-text-primary)] group-hover:text-[var(--dashboard-cyan)]">
                        {cat.title}
                      </h3>
                      <p className="text-xs text-[var(--dashboard-text-secondary)] mt-1 leading-relaxed">
                        {cat.description}
                      </p>
                    </div>
                    <div className="mt-4 pt-3 border-t border-[var(--dashboard-border-subtle)] flex items-center justify-between text-xs font-semibold text-[var(--dashboard-text-secondary)] group-hover:text-[var(--dashboard-cyan)]">
                      <span>Open</span>
                      <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                    </div>
                  </Link>
                );
              })}
            </div>
          </section>
        )}

        {/* Resources */}
        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {RESOURCES.map((res) => {
            const Icon = res.icon;
            return (
              <div
                key={res.id}
                className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 shadow-[var(--dashboard-shadow-sm)] flex flex-col justify-between space-y-4"
              >
                <div>
                  <div className="w-10 h-10 rounded-xl border border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] flex items-center justify-center mb-3">
                    <Icon className="w-5 h-5" aria-hidden="true" />
                  </div>
                  <h3 className="text-sm font-bold text-[var(--dashboard-text-primary)]">{res.title}</h3>
                  <p className="text-xs text-[var(--dashboard-text-secondary)] mt-1">{res.description}</p>
                </div>
                {res.isExternal ? (
                  <a
                    href={res.href}
                    className="inline-flex items-center justify-center h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)]"
                  >
                    {res.actionLabel}
                  </a>
                ) : (
                  <Link
                    href={res.href}
                    className="inline-flex items-center justify-center h-9 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)] text-xs font-semibold text-[var(--dashboard-text-primary)]"
                  >
                    {res.actionLabel}
                  </Link>
                )}
              </div>
            );
          })}
        </section>

        {/* Your Support Tickets */}
        <section id="my-tickets" className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-6 shadow-[var(--dashboard-shadow-sm)] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-[var(--dashboard-text-primary)]">Your Support Tickets</h2>
              <p className="text-xs text-[var(--dashboard-text-secondary)]">
                Tenant-scoped ticket history and staff replies.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-1.5">
              {(
                [
                  { id: "all", label: "All" },
                  { id: "open", label: "Open" },
                  { id: "in_progress", label: "Pending" },
                  { id: "resolved", label: "Resolved" },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setTicketStatusFilter(tab.id)}
                  className={`min-h-[36px] px-3 py-1.5 rounded-xl border text-xs font-semibold cursor-pointer ${
                    ticketStatusFilter === tab.id
                      ? "bg-[var(--dashboard-primary)] text-white border-[var(--dashboard-primary)]"
                      : "bg-[var(--dashboard-card-elevated)] text-[var(--dashboard-text-secondary)] border-[var(--dashboard-border)]"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {ticketsError ? (
            <DashboardLoadErrorBanner
              title="Could not load support tickets"
              error={ticketsError}
              onRetry={() => void loadTickets()}
            />
          ) : ticketsLoading ? (
            <div className="space-y-2.5">
              {Array.from({ length: 3 }).map((_, idx) => (
                <div key={idx} className="h-14 rounded-xl bg-[var(--dashboard-card-elevated)] animate-pulse" />
              ))}
            </div>
          ) : filteredTickets.length === 0 ? (
            <div className="p-6 text-center rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs text-[var(--dashboard-text-secondary)] space-y-1">
              <HelpCircle className="w-5 h-5 mx-auto text-[var(--dashboard-text-muted)]" aria-hidden="true" />
              <p className="font-semibold text-[var(--dashboard-text-primary)]">
                {tickets.length === 0 ? "No support tickets submitted yet" : "No tickets match your filter"}
              </p>
              <p>Use the form below whenever you need help from our team.</p>
            </div>
          ) : (
            <div className="space-y-2.5">
              {filteredTickets.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => void openTicket(t.id)}
                  className={`w-full text-left p-4 rounded-xl border transition-colors cursor-pointer ${
                    selectedTicket?.id === t.id
                      ? "border-[var(--dashboard-cyan)] bg-[var(--dashboard-info-bg)]"
                      : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] hover:bg-[var(--dashboard-card-hover)]"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-xs text-[var(--dashboard-text-primary)]">{t.subject}</span>
                    <div className="flex items-center gap-2 text-[11px]">
                      <span className="px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] font-semibold uppercase text-[var(--dashboard-text-secondary)]">
                        {t.status}
                      </span>
                      <span className="text-[var(--dashboard-text-muted)]">
                        {new Date(t.created_at).toLocaleDateString()}
                      </span>
                    </div>
                  </div>
                  <p className="text-xs text-[var(--dashboard-text-secondary)] line-clamp-1 mt-1">{t.message}</p>
                </button>
              ))}
            </div>
          )}

          {detailError && (
            <div className="p-3 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)]">
              {detailError}
            </div>
          )}

          {detailLoading && (
            <p className="text-xs text-[var(--dashboard-text-secondary)]">Loading conversation thread...</p>
          )}

          {selectedTicket && !detailLoading && (
            <div className="pt-4 border-t border-[var(--dashboard-border-subtle)] space-y-4">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-bold text-[var(--dashboard-text-primary)]">{selectedTicket.subject}</h3>
                <button
                  type="button"
                  onClick={() => setSelectedTicket(null)}
                  className="text-xs text-[var(--dashboard-text-muted)] hover:text-[var(--dashboard-text-primary)] cursor-pointer"
                >
                  Close Thread
                </button>
              </div>

              <div className="space-y-2.5 max-h-80 overflow-y-auto">
                <div className="p-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-xs">
                  <div className="flex justify-between text-[11px] text-[var(--dashboard-text-muted)] mb-1">
                    <span className="font-semibold text-[var(--dashboard-text-primary)]">You</span>
                    <span>{new Date(selectedTicket.created_at).toLocaleString()}</span>
                  </div>
                  <p className="text-[var(--dashboard-text-secondary)] whitespace-pre-wrap">{selectedTicket.message}</p>
                </div>

                {selectedTicket.messages.map((m) => (
                  <div
                    key={m.id}
                    className={`p-3.5 rounded-xl border text-xs ${
                      m.author_type === "staff"
                        ? "border-[var(--dashboard-info-border)] bg-[var(--dashboard-info-bg)]"
                        : "border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)]"
                    }`}
                  >
                    <div className="flex justify-between text-[11px] text-[var(--dashboard-text-muted)] mb-1">
                      <span className="font-semibold text-[var(--dashboard-text-primary)]">
                        {m.author_type === "staff" ? m.author_name || "SiteSecura Support" : "You"}
                      </span>
                      <span>{new Date(m.created_at).toLocaleString()}</span>
                    </div>
                    <p className="text-[var(--dashboard-text-secondary)] whitespace-pre-wrap">{m.body}</p>
                  </div>
                ))}
              </div>

              <form onSubmit={handleCustomerReply} className="space-y-2.5 text-xs">
                <textarea
                  rows={3}
                  required
                  maxLength={5000}
                  value={replyText}
                  onChange={(e) => setReplyText(e.target.value)}
                  placeholder="Write a reply to your support ticket..."
                  className="w-full p-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-xs text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={replySending || !replyText.trim()}
                    className="inline-flex items-center gap-1.5 h-9 px-4 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white font-semibold disabled:opacity-50 cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" aria-hidden="true" />
                    <span>{replySending ? "Sending..." : "Send Reply"}</span>
                  </button>
                </div>
              </form>
            </div>
          )}
        </section>

        {/* Contact Support Form */}
        <section id="contact-support" className="rounded-2xl border border-[var(--dashboard-border)] bg-[var(--dashboard-card)] p-5 sm:p-7 shadow-[var(--dashboard-shadow-sm)] space-y-5">
          <div>
            <h2 className="text-base font-bold text-[var(--dashboard-text-primary)]">Submit a Support Request</h2>
            <p className="text-xs text-[var(--dashboard-text-secondary)] mt-0.5">
              Creates a tracked ticket scoped to your organization and notifies SiteSecura support.
            </p>
          </div>

          {formError && (
            <div role="alert" className="p-3.5 rounded-xl border border-[var(--dashboard-critical-border)] bg-[var(--dashboard-critical-bg)] text-xs text-[var(--dashboard-critical)] flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" aria-hidden="true" />
              <span>{formError}</span>
            </div>
          )}

          {submitted ? (
            <div role="status" className="p-5 rounded-2xl border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-xs text-[var(--dashboard-success)] space-y-2.5">
              <div className="flex items-center gap-2 font-bold text-sm">
                <Check className="w-4 h-4" aria-hidden="true" />
                <span>Support Ticket Submitted</span>
              </div>
              <p>Your inquiry has been saved and queued for our team.</p>
              <button
                type="button"
                onClick={() => {
                  setSubmitted(false);
                  setFormError(null);
                }}
                className="underline font-semibold cursor-pointer"
              >
                Submit another request
              </button>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="space-y-4 text-xs">
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="md:col-span-2 space-y-1.5">
                  <label htmlFor="support-subject" className="block font-semibold text-[var(--dashboard-text-primary)]">
                    Subject *
                  </label>
                  <input
                    id="support-subject"
                    type="text"
                    required
                    minLength={3}
                    maxLength={200}
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="e.g. Question about HSTS or monitoring alerts"
                    className="w-full h-10 px-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                  />
                </div>

                <div className="space-y-1.5">
                  <label htmlFor="support-priority" className="block font-semibold text-[var(--dashboard-text-primary)]">
                    Priority
                  </label>
                  <select
                    id="support-priority"
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as "low" | "normal" | "high" | "urgent")}
                    className="w-full h-10 px-3 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)]"
                  >
                    <option value="low">Low</option>
                    <option value="normal">Normal</option>
                    <option value="high">High</option>
                    <option value="urgent">Urgent</option>
                  </select>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex justify-between">
                  <label htmlFor="support-message" className="font-semibold text-[var(--dashboard-text-primary)]">
                    Description *
                  </label>
                  <span className="text-[11px] text-[var(--dashboard-text-muted)] tabular-nums">
                    {message.length}/5000
                  </span>
                </div>
                <textarea
                  id="support-message"
                  required
                  minLength={5}
                  maxLength={5000}
                  rows={5}
                  value={message}
                  onChange={(e) => setMessage(e.target.value)}
                  placeholder="Describe the domain, finding, or issue in detail..."
                  className="w-full p-3.5 rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-input)] text-sm text-[var(--dashboard-text-primary)] focus:outline-none focus:border-[var(--dashboard-cyan)]"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <span className="text-[11px] text-[var(--dashboard-text-muted)]">
                  Replies appear above and are sent to your verified account email.
                </span>
                <button
                  type="submit"
                  disabled={submitting || !subject.trim() || !message.trim()}
                  data-testid="submit-support-btn"
                  className="inline-flex items-center gap-2 h-10 px-5 rounded-xl bg-[var(--dashboard-primary)] hover:bg-[var(--dashboard-primary-hover)] text-white font-semibold text-xs disabled:opacity-50 cursor-pointer"
                >
                  {submitting ? <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> : <Send className="w-4 h-4" aria-hidden="true" />}
                  <span>{submitting ? "Submitting..." : "Send Support Request"}</span>
                </button>
              </div>
            </form>
          )}
        </section>
      </div>
    </DashboardLayout>
  );
}
