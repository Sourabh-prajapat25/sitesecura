import React from "react";
import { Activity, Bell, AlertTriangle, ShieldCheck, ArrowRight, CheckCircle2 } from "lucide-react";
import Link from "next/link";

export function MonitoringShowcase() {
  const monitoringFeatures = [
    {
      title: "Scheduled Recurring Scans",
      description:
        "Weekly automated background scans on Basic; daily automated scans on Pro. Your perimeter is checked continuously without manual intervention.",
    },
    {
      title: "Early SSL Expiration Alerts",
      description:
        "Automated email warnings delivered 14 days and 7 days prior to certificate expiration, giving your team ample time to resolve ACME or registrar renewal issues.",
    },
    {
      title: "Score Drop & Drift Detection",
      description:
        "Instant notifications when your security score drops below your chosen threshold or when a deployment inadvertently strips critical response headers.",
    },
    {
      title: "Historical Posture Timeline",
      description:
        "Track your security score progression over 30 days (Basic), 90 days (Pro), or 365 days (Agency) to demonstrate continuous compliance improvements.",
    },
  ];

  return (
    <section
      id="continuous-monitoring"
      aria-labelledby="monitoring-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24 overflow-hidden"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 sm:gap-12 items-center">
          {/* Left Column: Value Proposition */}
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-emerald-50 text-[#15803D] text-xs font-bold border border-emerald-200">
              <Activity className="w-3.5 h-3.5 text-[#16A34A]" aria-hidden="true" />
              <span>Continuous Posture Vigilance</span>
            </div>

            <h2
              id="monitoring-heading"
              className="text-3xl sm:text-4xl lg:text-[42px] font-extrabold text-[#0B1733] tracking-tight leading-tight"
            >
              One Scan Shows Today.
              <br />
              <span className="text-[#0866E9]">Monitoring Shows What Changes.</span>
            </h2>

            <p className="text-[#475569] text-base leading-relaxed">
              Website configurations drift over time. A Friday afternoon deployment removes a response header, an ACME renewal daemon fails silently, or a DNS record is altered during an email migration. SiteSecura monitors your web perimeter so issues never go unnoticed.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-1">
              {monitoringFeatures.map((feat, idx) => (
                <div
                  key={idx}
                  className="p-4 rounded-2xl bg-[#F5F8FF] border border-[#DCE7F5] space-y-1.5"
                >
                  <h3 className="flex items-center gap-2 text-[#0B1733] font-bold text-sm">
                    <CheckCircle2 className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
                    <span>{feat.title}</span>
                  </h3>
                  <p className="text-xs text-[#475569] leading-relaxed">
                    {feat.description}
                  </p>
                </div>
              ))}
            </div>

            <div className="pt-2 flex flex-wrap items-center gap-3">
              <Link
                href="/pricing"
                className="min-h-[44px] inline-flex items-center justify-center gap-2 px-6 py-3 bg-[#0866E9] hover:bg-[#0652BD] text-white font-bold rounded-xl text-sm transition-colors shadow-sm shadow-[#0866E9]/20 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
              >
                <span>View Monitoring Plans</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
              <Link
                href="/features/automated-monitoring"
                className="min-h-[44px] inline-flex items-center justify-center gap-2 px-5 py-3 bg-white hover:bg-[#F5F8FF] text-[#0B1733] border border-[#DCE7F5] font-semibold rounded-xl text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9]"
              >
                <span>Automated Monitoring Details</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          </div>

          {/* Right Column: Clean White Monitoring Alert Preview Card */}
          <div className="lg:col-span-6">
            <div className="bg-[#F4F8FF] rounded-3xl p-4 sm:p-7 border border-[#CBDDF4] shadow-[0_18px_48px_-18px_rgba(11,23,51,0.12)] space-y-4 sm:space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#DCE7F5]">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-[#EAF2FF] border border-[#DCE7F5] flex items-center justify-center">
                    <Activity className="w-4 h-4 text-[#0866E9]" aria-hidden="true" />
                  </div>
                  <span className="text-xs font-bold uppercase tracking-wider text-[#0B1733]">
                    Monitoring Alert Feed
                  </span>
                </div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-[#0866E9] bg-[#EAF2FF] px-2.5 py-1 rounded-full border border-[#DCE7F5]">
                  SAMPLE DATA
                </span>
              </div>

              {/* Sample Alert 1: Score Drop */}
              <div className="p-4 rounded-2xl bg-white border border-amber-200 shadow-2xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-[#F59E0B] shrink-0" aria-hidden="true" />
                    <span className="text-xs font-bold text-[#B45309]">Score Drift Detected</span>
                  </div>
                  <span className="text-[11px] text-[#475569] font-mono">14 mins ago</span>
                </div>
                <p className="text-xs text-[#475569] leading-relaxed">
                  Security score dropped from <strong className="text-[#0B1733]">82 to 74</strong> following an automated scan. Strict-Transport-Security (HSTS) header is no longer observed.
                </p>
                <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px] font-mono">
                  <span className="px-2 py-0.5 rounded-md bg-[#F5F8FF] border border-[#DCE7F5] text-[#0B1733]">
                    Target: api.sample-app.com
                  </span>
                  <span className="text-[#15803D] font-semibold">Email dispatched</span>
                </div>
              </div>

              {/* Sample Alert 2: SSL Expiry Warning */}
              <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Bell className="w-4 h-4 text-[#0866E9] shrink-0" aria-hidden="true" />
                    <span className="text-xs font-bold text-[#0B1733]">SSL Expiration Notice</span>
                  </div>
                  <span className="text-[11px] text-[#475569] font-mono">Yesterday</span>
                </div>
                <p className="text-xs text-[#475569] leading-relaxed">
                  SSL certificate for <span className="font-mono text-[#0B1733]">sample-app.com</span> will expire in <strong className="text-[#B45309]">14 days</strong>. Next alert in 7 days.
                </p>
              </div>

              {/* Sample Alert 3: Clean Daily Scan */}
              <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] shadow-2xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-[#16A34A] shrink-0" aria-hidden="true" />
                    <span className="text-xs font-bold text-[#15803D]">Scheduled Daily Scan Clean</span>
                  </div>
                  <span className="text-[11px] text-[#475569] font-mono">3 days ago</span>
                </div>
                <p className="text-xs text-[#475569] leading-relaxed">
                  Apex and subdomain checks passed. Verified 301 HTTPS redirection and DMARC enforcement.
                </p>
              </div>

              <div className="pt-1 text-center text-xs text-[#475569]">
                <span>Alerts sent via email to designated team members on Basic, Pro, and Agency tiers.</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
