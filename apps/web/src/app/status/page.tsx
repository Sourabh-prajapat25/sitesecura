"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Activity,
  Shield,
  Server,
  Database,
  AlertCircle,
  HelpCircle,
  Mail,
  RefreshCw,
  Bell,
  Clock,
  ArrowRight,
  ChevronRight,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";
import { API_BASE } from "@/lib/api";
import {
  ComponentHealthStatus,
  EvaluatedReadinessState,
  INITIAL_CHECKING_STATE,
  evaluateReadinessResponse,
} from "@/lib/systemStatus";

interface ServiceHealth {
  name: string;
  description: string;
  status: ComponentHealthStatus;
  type: "Core Engine" | "Worker" | "Data Store" | "Integration";
}

export default function SystemStatusPage() {
  const [readiness, setReadiness] = useState<EvaluatedReadinessState>(INITIAL_CHECKING_STATE);
  const [lastChecked, setLastChecked] = useState<string>("");

  const checkHealth = () => {
    setReadiness(INITIAL_CHECKING_STATE);
    const rawApiBase = process.env.NEXT_PUBLIC_API_URL || API_BASE || "http://localhost:8000/api/v1";
    const apiBase = rawApiBase.replace(/\/+$/, "");
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 8000);

    fetch(`${apiBase}/ready`, {
      cache: "no-store",
      signal: controller.signal,
    })
      .then(async (res) => {
        let payload: unknown = null;
        try {
          payload = await res.json();
        } catch {
          payload = null;
        }
        setReadiness(
          evaluateReadinessResponse({
            ok: res.ok,
            statusCode: res.status,
            payload,
          })
        );
        setLastChecked(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
      })
      .catch(() => {
        setReadiness(
          evaluateReadinessResponse({
            ok: false,
            networkError: true,
          })
        );
        setLastChecked(new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
      })
      .finally(() => {
        window.clearTimeout(timeoutId);
      });
  };

  useEffect(() => {
    checkHealth();
  }, []);

  const services: ServiceHealth[] = [
    {
      name: "Public Scanner Engine",
      description: "Passive perimeter inspection for SSL/TLS, DNS records, security headers, and email authentication.",
      status: readiness.apiStatus,
      type: "Core Engine",
    },
    {
      name: "Background Task Queue & Workers",
      description: "Asynchronous Celery workers handling recurring domain scans, change detection, and alert dispatch.",
      status: readiness.workerStatus,
      type: "Worker",
    },
    {
      name: "PostgreSQL Database Service",
      description: "Authoritative data store for organizations, verified domain targets, audit logs, and security scores.",
      status: readiness.databaseStatus,
      type: "Data Store",
    },
    {
      name: "Executive PDF Generation Service",
      description: "Server-side report generator compiling branded and white-label vulnerability summaries.",
      status: readiness.secondaryStatus,
      type: "Core Engine",
    },
    {
      name: "Payment & Webhook Gateways",
      description: "Subscription billing management and webhook event handling via Dodo Payments and Razorpay.",
      status: readiness.secondaryStatus,
      type: "Integration",
    },
  ];

  const allOperational = readiness.overall === "Operational";
  const heroBadgeClass = allOperational
    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
    : readiness.overall === "Checking"
    ? "bg-slate-100 text-slate-700 border-slate-200"
    : readiness.overall === "Unknown"
    ? "bg-slate-100 text-slate-800 border-slate-300"
    : readiness.overall === "Unavailable"
    ? "bg-rose-50 text-rose-800 border-rose-200"
    : "bg-amber-50 text-amber-800 border-amber-200";
  const liveBadgeClass = allOperational
    ? "text-emerald-700 bg-emerald-50 border-emerald-200"
    : readiness.overall === "Checking" || readiness.overall === "Unknown"
    ? "text-slate-700 bg-slate-100 border-slate-200"
    : readiness.overall === "Unavailable"
    ? "text-rose-800 bg-rose-50 border-rose-200"
    : "text-amber-800 bg-amber-50 border-amber-200";

  return (
    <div className="flex flex-col min-h-screen bg-[#F7F9FC] text-slate-900 selection:bg-sky-500 selection:text-white">
      <Navbar />

      <main className="flex-1 py-12 sm:py-16">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
          {/* Breadcrumb Navigation */}
          <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-xs font-medium text-slate-500">
            <Link href="/" className="hover:text-slate-900 transition-colors">
              Home
            </Link>
            <ChevronRight className="w-3.5 h-3.5 text-slate-400" />
            <span className="text-slate-900 font-semibold" aria-current="page">
              System Status
            </span>
          </nav>

          {/* Hero Header */}
          <div className="space-y-4 text-center max-w-2xl mx-auto">
            <div className={`inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full text-xs font-bold border shadow-2xs ${heroBadgeClass}`}>
              {allOperational ? (
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
              ) : readiness.overall === "Checking" ? (
                <RefreshCw className="w-4 h-4 text-slate-600 animate-spin" />
              ) : readiness.overall === "Unknown" ? (
                <HelpCircle className="w-4 h-4 text-slate-600" />
              ) : (
                <AlertCircle className={`w-4 h-4 ${readiness.overall === "Unavailable" ? "text-rose-600" : "text-amber-600"}`} />
              )}
              <span>{readiness.badgeText}</span>
            </div>
            <h1 className="text-3xl sm:text-4xl font-black text-slate-950 tracking-tight">
              SiteSecura Service Health
            </h1>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              Real-time operational status for the SiteSecura defensive security platform, scanning workers, database services, and billing pipelines.
            </p>
            {lastChecked && (
              <div className="flex flex-wrap items-center justify-center gap-2 text-xs text-slate-500 pt-1">
                <span>Last verified: {lastChecked}</span>
                <button
                  type="button"
                  onClick={checkHealth}
                  className="text-sky-700 hover:text-sky-800 font-semibold inline-flex items-center gap-1"
                >
                  <RefreshCw className="w-3 h-3" />
                  <span>Refresh status</span>
                </button>
              </div>
            )}
          </div>

          {/* Live Services Status Table */}
          <section className="bg-white rounded-3xl border border-slate-200/90 shadow-xs overflow-hidden">
            <div className="p-6 border-b border-slate-100 flex items-center justify-between">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Platform Components
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Direct diagnostic checks against backend API health and worker availability.
                </p>
              </div>
              <span className={`text-xs font-semibold border px-2.5 py-1 rounded-full ${liveBadgeClass}`}>
                {readiness.liveCheckLabel}
              </span>
            </div>

            <div className="divide-y divide-slate-100">
              {services.map((svc, i) => (
                <div key={i} className="p-5 sm:px-6 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-slate-50/50 transition-colors">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-sm text-slate-900">{svc.name}</span>
                      <span className="text-[10px] font-semibold text-slate-700 bg-slate-100 px-2 py-0.5 rounded">
                        {svc.type}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 max-w-xl">
                      {svc.description}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {svc.status === "Operational" ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700 bg-emerald-50 border border-emerald-200/80 px-3 py-1 rounded-full">
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
                        <span>Operational</span>
                      </span>
                    ) : svc.status === "Checking" ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 bg-slate-100 px-3 py-1 rounded-full">
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                        <span>Verifying</span>
                      </span>
                    ) : svc.status === "Unknown" ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700 bg-slate-100 border border-slate-300 px-3 py-1 rounded-full">
                        <HelpCircle className="w-3.5 h-3.5 text-slate-600" />
                        <span>Unknown</span>
                      </span>
                    ) : svc.status === "Unavailable" ? (
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-rose-800 bg-rose-50 border border-rose-200 px-3 py-1 rounded-full">
                        <AlertCircle className="w-3.5 h-3.5 text-rose-600" />
                        <span>Unavailable</span>
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 text-xs font-bold text-amber-700 bg-amber-50 border border-amber-200 px-3 py-1 rounded-full">
                        <AlertCircle className="w-3.5 h-3.5 text-amber-600" />
                        <span>Degraded</span>
                      </span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>

          {/* FACTUAL OPERATIONAL POLICIES & INCIDENT HANDLING */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            {/* What Service Status Means */}
            <div className="p-6 rounded-3xl bg-white border border-slate-200/90 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                <Activity className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900">
                What Service Status Means
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                This dashboard displays live operational indicators from our backend infrastructure. Real-time heartbeat checks verify that the public scanner API accepts requests, the database responds to queries, and background Celery task workers process recurring scan queues without backlog latency.
              </p>
            </div>

            {/* How Incidents Are Communicated */}
            <div className="p-6 rounded-3xl bg-white border border-slate-200/90 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                <Bell className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900">
                Incident Communication
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                When an unexpected disruption or service degradation occurs, our operations team posts an incident notification directly to this status page. Active subscribers with monitored domains also receive automated email notices if scheduled audit runs are delayed.
              </p>
            </div>

            {/* Maintenance Announcements */}
            <div className="p-6 rounded-3xl bg-white border border-slate-200/90 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                <Clock className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900">
                Scheduled Maintenance
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                Planned maintenance is generally scheduled during off-peak hours. When practicable, advance notice is provided through dashboard announcements and email notifications to account administrators. Emergency security updates and critical patches may be deployed immediately when necessary to protect platform integrity.
              </p>
            </div>

            {/* How to Report an Issue */}
            <div className="p-6 rounded-3xl bg-white border border-slate-200/90 shadow-xs space-y-3">
              <div className="w-10 h-10 rounded-xl bg-sky-50 text-sky-600 flex items-center justify-center">
                <Mail className="w-5 h-5" />
              </div>
              <h3 className="text-base font-bold text-slate-900">
                How to Report a Service Issue
              </h3>
              <p className="text-xs sm:text-sm text-slate-600 leading-relaxed">
                If you experience unexpected scan timeouts, API errors, or portal latency that is not reflected on this status page, please notify our engineering team immediately at{" "}
                <a href="mailto:support@sitesecura.com" className="text-sky-700 font-bold hover:underline">
                  support@sitesecura.com
                </a>{" "}
                or submit a ticket via our{" "}
                <Link href="/contact" className="text-sky-700 font-bold hover:underline">
                  Contact Support Page
                </Link>.
              </p>
            </div>
          </div>

          {/* Quick Helpful Links */}
          <div className="p-6 rounded-2xl bg-slate-100/70 border border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
            <span className="text-slate-600 text-center sm:text-left">
              Looking for service terms or security disclosure guidelines?
            </span>
            <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 font-bold text-sky-700">
              <Link href="/service-availability" className="hover:underline">
                Service Availability
              </Link>
              <span className="text-slate-400" aria-hidden="true">•</span>
              <Link href="/responsible-disclosure" className="hover:underline">
                Responsible Disclosure
              </Link>
              <span className="text-slate-400" aria-hidden="true">•</span>
              <Link href="/contact" className="hover:underline">
                Contact Support
              </Link>
            </div>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
