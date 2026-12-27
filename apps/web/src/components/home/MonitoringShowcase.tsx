import React from "react";
import {
  Activity,
  Bell,
  BellRing,
  AlertTriangle,
  ShieldCheck,
  ArrowRight,
  ArrowDown,
  CalendarClock,
  TrendingDown,
  LineChart,
  ScanSearch,
  Wrench,
} from "lucide-react";
import Link from "next/link";

export function MonitoringShowcase() {
  const monitoringFeatures = [
    {
      icon: CalendarClock,
      accentBar: "border-t-[#0866E9]/70",
      iconBox: "bg-[#EAF2FF] border-[#BFD7FA] text-[#0866E9]",
      title: "Scheduled Recurring Scans",
      description:
        "Weekly automated background scans on Basic; daily automated scans on Pro. Your perimeter is checked continuously without manual intervention.",
    },
    {
      icon: BellRing,
      accentBar: "border-t-amber-500/75",
      iconBox: "bg-amber-50 border-amber-200 text-[#B45309]",
      title: "Early SSL Expiration Alerts",
      description:
        "Automated email warnings flag certificates entering 30-, 14-, and 7-day renewal windows alongside a weekly automated expiry check within 14 days.",
    },
    {
      icon: TrendingDown,
      accentBar: "border-t-rose-500/70",
      iconBox: "bg-rose-50 border-rose-200 text-[#BE123C]",
      title: "Score Drop & Drift Detection",
      description:
        "Automated email alerts when a scheduled daily or weekly scan detects a 5+ point score drop or when monitored security headers regress.",
    },
    {
      icon: LineChart,
      accentBar: "border-t-emerald-500/75",
      iconBox: "bg-emerald-50 border-emerald-200 text-[#15803D]",
      title: "Historical Posture Timeline",
      description:
        "Track your security score progression over 30 days (Basic), 90 days (Pro), or 365 days (Agency) to demonstrate continuous compliance improvements.",
    },
  ];

  const monitoringPipeline = [
    {
      step: "01",
      icon: ScanSearch,
      stageTag: "Baseline",
      iconStyle: "bg-[#EAF2FF] text-[#0866E9] border-[#BFD7FA]",
      label: "Initial Security Scan",
      caption: "Baseline TLS, header, DNS & cookie score",
    },
    {
      step: "02",
      icon: CalendarClock,
      stageTag: "Recurring",
      iconStyle: "bg-sky-50 text-[#0284C7] border-sky-200",
      label: "Continuous Monitoring",
      caption: "Scheduled daily or weekly checks",
    },
    {
      step: "03",
      icon: Activity,
      stageTag: "Detection",
      iconStyle: "bg-amber-50 text-[#B45309] border-amber-200",
      label: "Change Detection",
      caption: "Detects score drops & header/SSL drift",
    },
    {
      step: "04",
      icon: BellRing,
      stageTag: "Alerting",
      iconStyle: "bg-rose-50 text-[#BE123C] border-rose-200",
      label: "Security Alert",
      caption: "Notifies team via email & dashboard",
    },
    {
      step: "05",
      icon: Wrench,
      stageTag: "Remediation",
      iconStyle: "bg-emerald-50 text-[#15803D] border-emerald-200",
      label: "Recommended Action",
      caption: "Clear fix directive for engineering",
    },
  ];

  return (
    <section
      id="continuous-monitoring"
      aria-labelledby="monitoring-heading"
      className="reveal-on-scroll py-14 sm:py-20 lg:py-24 bg-white border-b border-[#DCE7F5] scroll-mt-24 overflow-hidden"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12 sm:space-y-14">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 sm:gap-12 items-center">
          {/* Left Column: Value Proposition */}
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-emerald-50 text-[#15803D] text-xs font-bold border border-emerald-200 shadow-2xs">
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
              {monitoringFeatures.map((feat, idx) => {
                const Icon = feat.icon;
                return (
                  <div
                    key={idx}
                    className={`p-4 sm:p-5 rounded-2xl bg-[#F5F8FF] border border-[#DCE7F5] border-t-2 ${feat.accentBar} hover:border-[#93BDF8] home-card-interactive space-y-2`}
                  >
                    <h3 className="flex items-center gap-2.5 text-[#0B1733] font-bold text-sm">
                      <span
                        className={`w-8 h-8 rounded-xl border flex items-center justify-center shrink-0 shadow-2xs ${feat.iconBox}`}
                      >
                        <Icon className="w-4 h-4" aria-hidden="true" />
                      </span>
                      <span>{feat.title}</span>
                    </h3>
                    <p className="text-xs text-[#475569] leading-relaxed">
                      {feat.description}
                    </p>
                  </div>
                );
              })}
            </div>

            <div className="pt-2 flex flex-wrap items-center gap-3">
              <Link
                href="/pricing"
                className="min-h-[44px] inline-flex items-center justify-center gap-2 px-6 py-3 bg-[#0866E9] hover:bg-[#0652BD] text-white font-bold rounded-xl text-sm transition-all duration-200 shadow-[0_10px_22px_-10px_rgba(8,102,233,0.55)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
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

          {/* Right Column: Clean Light Monitoring Alert Preview Card with Ambient Halo */}
          <div className="lg:col-span-6 relative">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute -inset-3 rounded-[32px] bg-gradient-to-tr from-[#0866E9]/[0.10] via-[#38BDF8]/[0.07] to-transparent blur-2xl"
            />
            <div className="relative bg-[#F4F8FF] rounded-3xl p-4 sm:p-7 border border-[#CBDDF4] shadow-[0_18px_48px_-18px_rgba(11,23,51,0.14)] space-y-4 sm:space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#DCE7F5]">
                <div className="flex items-center gap-2.5">
                  <div className="w-8 h-8 rounded-xl bg-white border border-[#CBDDF4] flex items-center justify-center shadow-2xs">
                    <Activity className="w-4 h-4 text-[#0866E9]" aria-hidden="true" />
                  </div>
                  <div>
                    <span className="text-xs font-bold uppercase tracking-wider text-[#0B1733] block">
                      Monitoring Alert Feed
                    </span>
                    <span className="text-[11px] text-[#475569] block">
                      Illustrative posture notification preview
                    </span>
                  </div>
                </div>
                <span className="text-[10px] font-mono font-bold uppercase tracking-wider text-[#0866E9] bg-white px-2.5 py-1 rounded-full border border-[#CBDDF4]">
                  SAMPLE DATA
                </span>
              </div>

              {/* Sample Alert 1: Score Drop */}
              <div className="p-4 rounded-2xl bg-white border border-amber-200 border-l-4 border-l-amber-500 shadow-2xs hover:border-amber-300 transition-colors space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-[#F59E0B] shrink-0" aria-hidden="true" />
                    <span className="text-xs font-bold text-[#B45309]">Score Drift Detected</span>
                  </div>
                  <span className="text-[11px] text-[#475569] font-mono">14 mins ago</span>
                </div>
                <p className="text-xs text-[#475569] leading-relaxed">
                  Security score dropped from <strong className="text-[#0B1733]">82 to 74</strong> following an automated scan. Strict-Transport-Security (HSTS) header is no longer observed.
                </p>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-[11px] font-mono">
                  <span className="px-2 py-0.5 rounded-md bg-[#F5F8FF] border border-[#DCE7F5] text-[#0B1733]">
                    Target: api.sample-app.com
                  </span>
                  <span className="text-[#15803D] font-semibold">Email dispatched</span>
                </div>
              </div>

              {/* Sample Alert 2: SSL Expiry Warning */}
              <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] border-l-4 border-l-[#0866E9] shadow-2xs hover:border-[#93BDF8] transition-colors space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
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
              <div className="p-4 rounded-2xl bg-white border border-[#DCE7F5] border-l-4 border-l-emerald-500 shadow-2xs hover:border-emerald-300 transition-colors space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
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

        {/* 5-Stage Monitoring & Drift Loop Diagram (Horizontal on Desktop, Vertical Pipeline on Mobile/Tablet) */}
        <div className="reveal-card rounded-3xl bg-[#F8FBFF] border border-[#CBDDF4] p-5 sm:p-7 shadow-[0_12px_32px_-18px_rgba(11,23,51,0.12)]">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-6">
            <span className="text-xs font-extrabold uppercase tracking-wider text-[#0B1733]">
              Continuous Monitoring &amp; Alert Loop
            </span>
            <span className="text-[11px] font-medium text-[#475569]">
              Initial baseline through drift detection and guided remediation
            </span>
          </div>

          <div className="relative">
            {/* Desktop connecting trace line aligned to icon center (16px padding + 22px icon half = 38px) */}
            <div
              aria-hidden="true"
              className="hidden lg:block absolute top-[38px] left-[9%] right-[9%] h-[2px] bg-[#DCE7F5] overflow-hidden rounded-full"
            >
              <div className="home-flow-connector-bar h-full w-full bg-gradient-to-r from-[#0866E9] via-[#38BDF8] to-[#16A34A]" />
            </div>

            <ol className="grid grid-cols-1 lg:grid-cols-5 gap-1.5 lg:gap-6 relative z-10 max-w-2xl mx-auto lg:max-w-none">
              {monitoringPipeline.map((stage, idx) => {
                const Icon = stage.icon;
                const isLast = idx === monitoringPipeline.length - 1;
                return (
                  <li key={stage.step} className="relative flex flex-col items-stretch">
                    <div className="flex lg:flex-col items-center lg:text-center justify-between lg:justify-start gap-3.5 lg:gap-2.5 p-4 rounded-2xl bg-white border border-[#DCE7F5] hover:border-[#93BDF8] shadow-2xs transition-colors h-full">
                      <div className="flex lg:flex-col items-center gap-3.5 lg:gap-2.5 min-w-0">
                        <div
                          className={`relative w-11 h-11 rounded-xl border flex items-center justify-center shrink-0 shadow-2xs ${stage.iconStyle}`}
                        >
                          <Icon className="w-5 h-5" aria-hidden="true" />
                          <span className="absolute -top-2 -right-2 px-1.5 py-0.5 rounded-full bg-[#0B1733] text-white text-[9px] font-mono font-bold ring-2 ring-white">
                            {stage.step}
                          </span>
                        </div>
                        <div className="min-w-0">
                          <span className="text-xs sm:text-sm font-bold text-[#0B1733] block leading-snug">
                            {stage.label}
                          </span>
                          <span className="text-[11px] text-[#475569] block mt-0.5 leading-snug">
                            {stage.caption}
                          </span>
                        </div>
                      </div>
                      <span className="sm:inline-flex hidden lg:hidden shrink-0 px-2.5 py-1 rounded-md bg-[#F5F8FF] border border-[#DCE7F5] text-[10px] font-mono font-bold uppercase tracking-wider text-[#0866E9]">
                        {stage.stageTag}
                      </span>
                    </div>

                    {!isLast && (
                      <div aria-hidden="true" className="flex lg:hidden flex-col items-center py-0.5">
                        <div className="w-[2px] h-2 bg-[#BFD7FA]" />
                        <span className="w-6 h-6 rounded-full bg-[#EAF2FF] border border-[#BFD7FA] flex items-center justify-center text-[#0866E9] shadow-2xs">
                          <ArrowDown className="w-3.5 h-3.5" />
                        </span>
                        <div className="w-[2px] h-2 bg-[#BFD7FA]" />
                      </div>
                    )}
                    {!isLast && (
                      <div
                        aria-hidden="true"
                        className="hidden lg:flex absolute top-[26px] left-[calc(100%+12px)] -translate-x-1/2 w-6 h-6 rounded-full bg-white border border-[#BFD7FA] shadow-2xs items-center justify-center z-20"
                      >
                        <ArrowRight className="w-3.5 h-3.5 text-[#0866E9]" />
                      </div>
                    )}
                  </li>
                );
              })}
            </ol>
          </div>
        </div>
      </div>
    </section>
  );
}
