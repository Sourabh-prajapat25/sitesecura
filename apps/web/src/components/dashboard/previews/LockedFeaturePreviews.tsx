"use client";

import React from "react";
import {
  Activity,
  Bell,
  Calendar,
  CheckCircle2,
  Clock,
  Lock,
  Mail,
  ShieldCheck,
  Users,
} from "lucide-react";

/**
 * Controlled illustrative previews for locked premium dashboard pages.
 * All data shown here uses RFC 2606 example domains and fictional sample values.
 * Never loads or exposes real customer websites, users, or scan reports.
 */

export function MonitoringLockedPreview() {
  const sampleTargets = [
    {
      domain: "app.example.com",
      status: "Active",
      cadence: "Daily",
      nextRun: "Tomorrow · 09:00 UTC",
      score: "92/100",
      risk: "Low risk",
      sslNote: "TLS valid · 54d remaining",
    },
    {
      domain: "shop.example.org",
      status: "Active",
      cadence: "Weekly",
      nextRun: "Mon · 09:00 UTC",
      score: "78/100",
      risk: "Medium risk",
      sslNote: "Header drift alert enabled",
    },
  ];

  const sampleEvents = [
    {
      title: "Scheduled posture scan completed",
      detail: "app.example.com · Score 92/100 (no regression)",
      time: "Sample event",
    },
    {
      title: "SSL certificate expiry check passed",
      detail: "Cert valid across next 54 days · 14-day threshold active",
      time: "Sample event",
    },
    {
      title: "CSP header change alert configured",
      detail: "Instant email notification on policy drift",
      time: "Sample event",
    },
  ];

  return (
    <div className="space-y-4">
      {/* Sample Top Summary Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3">
          <div className="flex items-center justify-between text-[11px] text-[var(--dashboard-text-muted)]">
            <span>Schedule Cadence</span>
            <Calendar className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
          </div>
          <p className="text-sm font-bold text-[var(--dashboard-text-primary)] mt-1">
            Daily / Weekly
          </p>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3">
          <div className="flex items-center justify-between text-[11px] text-[var(--dashboard-text-muted)]">
            <span>SSL Expiry Alerts</span>
            <ShieldCheck className="w-3.5 h-3.5 text-[var(--dashboard-success)]" aria-hidden="true" />
          </div>
          <p className="text-sm font-bold text-[var(--dashboard-text-primary)] mt-1">
            Automated Tracking
          </p>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3">
          <div className="flex items-center justify-between text-[11px] text-[var(--dashboard-text-muted)]">
            <span>Change Detection</span>
            <Bell className="w-3.5 h-3.5 text-[var(--dashboard-warning)]" aria-hidden="true" />
          </div>
          <p className="text-sm font-bold text-[var(--dashboard-text-primary)] mt-1">
            Score &amp; Header Diffs
          </p>
        </div>
      </div>

      {/* Sample Monitored Targets */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] divide-y divide-[var(--dashboard-border-subtle)]">
        {sampleTargets.map((item) => (
          <div
            key={item.domain}
            className="p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5"
          >
            <div className="min-w-0 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-semibold font-mono text-[var(--dashboard-text-primary)]">
                  {item.domain}
                </span>
                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[10px] font-semibold text-[var(--dashboard-success)]">
                  <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                  <span>{item.status}</span>
                </span>
                <span className="px-2 py-0.5 rounded-md border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[10px] font-medium text-[var(--dashboard-text-secondary)]">
                  {item.cadence}
                </span>
              </div>
              <p className="text-[11px] text-[var(--dashboard-text-muted)] flex items-center gap-1.5">
                <Clock className="w-3 h-3 shrink-0" aria-hidden="true" />
                <span>Next scan: {item.nextRun} · {item.sslNote}</span>
              </p>
            </div>

            <div className="sm:text-right shrink-0">
              <p className="text-xs font-bold text-[var(--dashboard-text-primary)] tabular-nums">
                {item.score}
              </p>
              <p className="text-[10px] text-[var(--dashboard-text-muted)]">{item.risk}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Sample Timeline Activity */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3.5 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-[11px] font-bold uppercase tracking-[0.06em] text-[var(--dashboard-text-muted)] flex items-center gap-1.5">
            <Activity className="w-3.5 h-3.5 text-[var(--dashboard-cyan)]" aria-hidden="true" />
            <span>Example Monitoring Activity</span>
          </span>
        </div>
        <div className="space-y-2">
          {sampleEvents.map((ev) => (
            <div
              key={ev.title}
              className="flex items-start justify-between gap-3 text-xs border-l-2 border-[var(--dashboard-info-border)] pl-3 py-0.5"
            >
              <div className="min-w-0">
                <p className="font-semibold text-[var(--dashboard-text-primary)]">{ev.title}</p>
                <p className="text-[11px] text-[var(--dashboard-text-muted)]">{ev.detail}</p>
              </div>
              <span className="text-[10px] text-[var(--dashboard-text-muted)] shrink-0">
                {ev.time}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function TeamLockedPreview() {
  const sampleMembers = [
    {
      name: "Alex Rivera",
      email: "alex@example.com",
      role: "Owner",
      scope: "Full administration & billing",
      badgeClass:
        "bg-[var(--dashboard-warning-bg)] text-[var(--dashboard-warning)] border-[var(--dashboard-warning-border)]",
    },
    {
      name: "Jordan Patel",
      email: "jordan@example.com",
      role: "Admin",
      scope: "Team, domains, monitoring & billing",
      badgeClass:
        "bg-[var(--dashboard-info-bg)] text-[var(--dashboard-cyan)] border-[var(--dashboard-info-border)]",
    },
    {
      name: "Sam Chen",
      email: "sam@example.com",
      role: "Member",
      scope: "Register websites, run scans & reports",
      badgeClass:
        "bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border-[var(--dashboard-success-border)]",
    },
  ];

  return (
    <div className="space-y-4">
      {/* Sample Seat Bar */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3.5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-[var(--dashboard-info-bg)] border border-[var(--dashboard-info-border)] text-[var(--dashboard-cyan)] flex items-center justify-center">
            <Users className="w-4 h-4" aria-hidden="true" />
          </div>
          <div>
            <p className="text-xs font-semibold text-[var(--dashboard-text-primary)]">
              Sample Workspace · 3 of 3 seats shown
            </p>
            <p className="text-[11px] text-[var(--dashboard-text-muted)]">
              Pro supports up to 3 invited seats · Agency supports up to 15
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[var(--dashboard-info-bg)] border border-[var(--dashboard-info-border)] text-[10.5px] font-semibold text-[var(--dashboard-cyan)]">
          <Mail className="w-3 h-3 shrink-0" aria-hidden="true" />
          <span>Invite Member Flow</span>
        </span>
      </div>

      {/* Sample Members List */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] divide-y divide-[var(--dashboard-border-subtle)]">
        {sampleMembers.map((member) => (
          <div
            key={member.email}
            className="p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
          >
            <div className="flex items-center gap-3 min-w-0">
              <div
                aria-hidden="true"
                className="w-8 h-8 rounded-full bg-[var(--dashboard-card-elevated)] border border-[var(--dashboard-border)] flex items-center justify-center text-xs font-bold text-[var(--dashboard-text-primary)] shrink-0"
              >
                {member.name.charAt(0)}
              </div>
              <div className="min-w-0">
                <p className="text-xs font-semibold text-[var(--dashboard-text-primary)] truncate">
                  {member.name}
                </p>
                <p className="text-[11px] font-mono text-[var(--dashboard-text-muted)] truncate">
                  {member.email}
                </p>
              </div>
            </div>

            <div className="flex flex-col sm:items-end gap-0.5 shrink-0">
              <span
                className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[10px] font-semibold w-fit ${member.badgeClass}`}
              >
                {member.role}
              </span>
              <span className="text-[10px] text-[var(--dashboard-text-muted)]">
                {member.scope}
              </span>
            </div>
          </div>
        ))}
      </div>

      {/* Sample Pending Invite */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3.5 flex flex-wrap items-center justify-between gap-2">
        <div className="min-w-0">
          <p className="text-xs font-semibold font-mono text-[var(--dashboard-text-primary)] truncate">
            auditor@example.org
          </p>
          <p className="text-[11px] text-[var(--dashboard-text-muted)]">
            Pending invitation · Viewer role (Read-only dashboard visibility)
          </p>
        </div>
        <span className="px-2 py-0.5 rounded-full border border-[var(--dashboard-border)] bg-[var(--dashboard-card-elevated)] text-[10px] font-semibold text-[var(--dashboard-text-secondary)]">
          Invited
        </span>
      </div>
    </div>
  );
}

export function WhiteLabelLockedPreview() {
  const sampleAccent = "#0284c7";

  return (
    <div className="space-y-4">
      {/* Sample Brand Configuration Summary */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs">
        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3">
          <span className="text-[10px] uppercase tracking-wider text-[var(--dashboard-text-muted)] font-semibold">
            Display Name
          </span>
          <p className="font-semibold text-[var(--dashboard-text-primary)] mt-1 truncate">
            Northstar Security
          </p>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3">
          <span className="text-[10px] uppercase tracking-wider text-[var(--dashboard-text-muted)] font-semibold">
            Accent Hex
          </span>
          <p className="font-mono font-semibold text-[var(--dashboard-text-primary)] mt-1 flex items-center gap-2">
            <span
              className="w-3.5 h-3.5 rounded-sm border border-[var(--dashboard-border)] shrink-0"
              style={{ backgroundColor: sampleAccent }}
              aria-hidden="true"
            />
            <span>{sampleAccent}</span>
          </p>
        </div>

        <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3">
          <span className="text-[10px] uppercase tracking-wider text-[var(--dashboard-text-muted)] font-semibold">
            Logo Support
          </span>
          <p className="font-semibold text-[var(--dashboard-text-primary)] mt-1">
            PNG, JPG, WebP, SVG
          </p>
        </div>
      </div>

      {/* Fictional Branded Client PDF Preview Card */}
      <div className="rounded-xl border border-[var(--dashboard-border)] bg-white text-slate-900 overflow-hidden shadow-xs">
        <div className="h-1.5 w-full" style={{ backgroundColor: sampleAccent }} />
        <div className="p-4 sm:p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-200">
            <div className="flex items-center gap-2.5">
              <div
                className="w-9 h-9 rounded-lg text-white font-bold text-xs flex items-center justify-center shrink-0"
                style={{ backgroundColor: sampleAccent }}
                aria-hidden="true"
              >
                NS
              </div>
              <div>
                <p className="text-xs font-bold text-slate-900">Northstar Security (Sample Agency)</p>
                <p className="text-[11px] text-slate-600">Executive PDF Report Header</p>
              </div>
            </div>
            <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-semibold">
              Example PDF Layout
            </span>
          </div>

          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                Website Security Assessment
              </p>
              <p className="text-sm font-bold text-slate-900 font-mono">client.example.org</p>
            </div>
            <div className="px-3 py-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-emerald-800 text-right w-fit">
              <p className="text-[10px] font-semibold uppercase">Sample Score</p>
              <p className="text-base font-extrabold tabular-nums">91 / 100</p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
            <div className="p-2 rounded-lg bg-slate-50 border border-slate-200/80 flex items-center gap-1.5 text-slate-800">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" aria-hidden="true" />
              <span>TLS 1.3 Certificate Valid</span>
            </div>
            <div className="p-2 rounded-lg bg-slate-50 border border-slate-200/80 flex items-center gap-1.5 text-slate-800">
              <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0" aria-hidden="true" />
              <span>HSTS &amp; SPF Verified</span>
            </div>
          </div>

          <div className="pt-2.5 border-t border-slate-200 flex flex-wrap items-center justify-between gap-2 text-[10.5px] text-slate-600">
            <span>Prepared by Northstar Security · Custom Agency Footer</span>
            <span>Page 1 · Sample Preview</span>
          </div>
        </div>
      </div>
    </div>
  );
}

export function SecurityBadgeLockedPreview() {
  return (
    <div className="space-y-4">
      {/* Sample Verification Bar */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3.5 flex flex-wrap items-center justify-between gap-2.5">
        <div>
          <p className="text-xs font-semibold font-mono text-[var(--dashboard-text-primary)]">
            example.com
          </p>
          <p className="text-[11px] text-[var(--dashboard-text-muted)]">
            Sample domain · Policy eligibility verified
          </p>
        </div>
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full border border-[var(--dashboard-success-border)] bg-[var(--dashboard-success-bg)] text-[10px] font-semibold text-[var(--dashboard-success)]">
          <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
          <span>Eligible Example</span>
        </span>
      </div>

      {/* Live Badge Visual Preview */}
      <div className="rounded-xl border border-[var(--dashboard-border)] bg-[var(--dashboard-surface)] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-[var(--dashboard-success-bg)] border border-[var(--dashboard-success-border)] text-[var(--dashboard-success)] flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <span className="text-sm font-bold text-[var(--dashboard-text-primary)]">
                SiteSecura
              </span>
              <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-[var(--dashboard-success-bg)] text-[var(--dashboard-success)] border border-[var(--dashboard-success-border)]">
                VERIFIED
              </span>
            </div>
            <p className="text-[11px] text-[var(--dashboard-text-muted)]">
              Dynamic SVG Seal &amp; Public Verification Record
            </p>
          </div>
        </div>

        <div className="sm:text-right border-t sm:border-t-0 sm:border-l border-[var(--dashboard-border-subtle)] pt-2.5 sm:pt-0 sm:pl-4">
          <p className="text-[10px] uppercase tracking-wider text-[var(--dashboard-text-muted)] font-semibold">
            Sample Score
          </p>
          <p className="text-xl font-extrabold text-[var(--dashboard-success)] tabular-nums">
            94 <span className="text-xs font-normal text-[var(--dashboard-text-muted)]">/ 100</span>
          </p>
        </div>
      </div>

      {/* Sample Policy Verification Criteria */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
        <div className="rounded-lg border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-2.5 flex items-center gap-2 text-[var(--dashboard-text-secondary)]">
          <CheckCircle2 className="w-3.5 h-3.5 text-[var(--dashboard-success)] shrink-0" aria-hidden="true" />
          <span>HTTPS &amp; TLS Health Verified</span>
        </div>
        <div className="rounded-lg border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-2.5 flex items-center gap-2 text-[var(--dashboard-text-secondary)]">
          <CheckCircle2 className="w-3.5 h-3.5 text-[var(--dashboard-success)] shrink-0" aria-hidden="true" />
          <span>Automated Score Threshold Met</span>
        </div>
        <div className="rounded-lg border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-2.5 flex items-center gap-2 text-[var(--dashboard-text-secondary)]">
          <CheckCircle2 className="w-3.5 h-3.5 text-[var(--dashboard-success)] shrink-0" aria-hidden="true" />
          <span>Public Verification Token Issued</span>
        </div>
        <div className="rounded-lg border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-2.5 flex items-center gap-2 text-[var(--dashboard-text-secondary)]">
          <CheckCircle2 className="w-3.5 h-3.5 text-[var(--dashboard-success)] shrink-0" aria-hidden="true" />
          <span>One-Click Revocation Ready</span>
        </div>
      </div>

      {/* Embed Snippet Preview */}
      <div className="rounded-xl border border-[var(--dashboard-border-subtle)] bg-[var(--dashboard-card)] p-3.5 space-y-2">
        <div className="flex items-center justify-between text-[11px]">
          <span className="font-semibold text-[var(--dashboard-text-secondary)]">
            Embeddable Badge Snippet (Example)
          </span>
          <span className="inline-flex items-center gap-1 text-[10px] text-[var(--dashboard-text-muted)]">
            <Lock className="w-3 h-3" aria-hidden="true" />
            <span>Dynamic SVG</span>
          </span>
        </div>
        <div className="p-2.5 rounded-lg border border-[var(--dashboard-border)] bg-[var(--dashboard-surface)] font-mono text-[11px] text-[var(--dashboard-text-secondary)] overflow-x-auto whitespace-nowrap">
          &lt;img src=&quot;https://sitesecura.com/badges/sample-token.svg&quot; alt=&quot;SiteSecura Verified&quot; /&gt;
        </div>
      </div>
    </div>
  );
}
