import React from "react";
import { Activity, Bell, AlertTriangle, ShieldCheck, Clock, ArrowRight, CheckCircle2 } from "lucide-react";
import Link from "next/link";

export function MonitoringShowcase() {
  const monitoringFeatures = [
    {
      title: "Scheduled Recurring Scans",
      description: "Weekly automated background scans on Basic; daily automated scans on Pro. Your perimeter is checked continuously without manual intervention.",
    },
    {
      title: "Early SSL Expiration Alerts",
      description: "Automated email warnings delivered 14 days and 7 days prior to certificate expiration, giving your team ample time to resolve ACME or registrar renewal issues.",
    },
    {
      title: "Score Drop & Drift Detection",
      description: "Instant notifications when your security score drops below your chosen threshold or when a deployment inadvertently strips critical response headers.",
    },
    {
      title: "Historical Posture Timeline",
      description: "Track your security score progression over 30 days (Basic), 90 days (Pro), or 365 days (Agency) to demonstrate continuous compliance improvements.",
    },
  ];

  return (
    <section
      id="continuous-monitoring"
      aria-labelledby="monitoring-heading"
      className="reveal-on-scroll py-16 sm:py-20 lg:py-24 bg-[#071426] text-white border-b border-slate-800 scroll-mt-24 overflow-hidden"
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
          {/* Left Column: Value Proposition */}
          <div className="lg:col-span-6 space-y-6">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-emerald-950/80 text-emerald-400 text-xs font-bold border border-emerald-800">
              <Activity className="w-3.5 h-3.5 text-emerald-400" />
              <span>Continuous Posture Vigilance</span>
            </div>

            <h2
              id="monitoring-heading"
              className="text-3xl sm:text-4xl lg:text-5xl font-extrabold text-white tracking-tight leading-tight"
            >
              One Scan Shows Today.
              <br />
              <span className="text-sky-400">Monitoring Shows What Changes.</span>
            </h2>

            <p className="text-slate-300 text-base leading-relaxed">
              Website configurations drift over time. A Friday afternoon deployment removes a response header, an ACME renewal daemon fails silently, or a DNS record is altered during an email migration. SiteSecura monitors your web perimeter so issues never go unnoticed.
            </p>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 pt-2">
              {monitoringFeatures.map((feat, idx) => (
                <div key={idx} className="p-4 rounded-xl bg-[#0B1E36] border border-slate-700/80 space-y-1.5">
                  <div className="flex items-center gap-2 text-white font-bold text-sm">
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    <span>{feat.title}</span>
                  </div>
                  <p className="text-xs text-slate-400 leading-relaxed">
                    {feat.description}
                  </p>
                </div>
              ))}
            </div>

            <div className="pt-2">
              <Link
                href="/pricing"
                className="inline-flex items-center gap-2 px-6 py-3.5 bg-sky-500 hover:bg-sky-400 active:bg-sky-600 text-slate-950 font-extrabold rounded-xl text-sm transition-colors shadow-lg shadow-sky-500/20"
              >
                <span>View Monitoring Plans</span>
                <ArrowRight className="w-4 h-4" />
              </Link>
            </div>
          </div>

          {/* Right Column: Dark Navy Monitoring Alert Card Preview */}
          <div className="lg:col-span-6">
            <div className="bg-[#0B1E36] rounded-3xl p-6 sm:p-8 border border-slate-700/80 shadow-2xl space-y-6">
              <div className="flex items-center justify-between pb-4 border-b border-slate-800">
                <div className="flex items-center gap-2.5">
                  <div className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse" />
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-200">
                    Live Monitoring Activity Feed
                  </span>
                </div>
                <span className="text-[10px] font-bold uppercase tracking-wider text-sky-400 bg-sky-500/10 px-2 py-0.5 rounded border border-sky-500/20">
                  SAMPLE DATA
                </span>
              </div>

              {/* Sample Alert 1: Score Drop */}
              <div className="p-4 rounded-2xl bg-[#071426] border border-amber-500/30 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="w-4 h-4 text-amber-400" />
                    <span className="text-xs font-bold text-amber-300">Score Drift Detected</span>
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">14 mins ago</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Security score dropped from <strong className="text-white">82 to 74</strong> following an automated scan. Strict-Transport-Security (HSTS) header is no longer observed.
                </p>
                <div className="flex items-center gap-2 pt-1 text-[11px] text-slate-400 font-mono">
                  <span className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-300">Target: api.sample-app.com</span>
                  <span className="text-emerald-400">Email dispatched</span>
                </div>
              </div>

              {/* Sample Alert 2: SSL Expiry Warning */}
              <div className="p-4 rounded-2xl bg-[#071426] border border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Bell className="w-4 h-4 text-sky-400" />
                    <span className="text-xs font-bold text-white">SSL Expiration Notice</span>
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">Yesterday</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">
                  SSL certificate for <span className="font-mono text-slate-200">sample-app.com</span> will expire in <strong className="text-amber-400">14 days</strong>. Next alert in 7 days.
                </p>
              </div>

              {/* Sample Alert 3: Clean Daily Scan */}
              <div className="p-4 rounded-2xl bg-[#071426] border border-slate-800 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-emerald-400" />
                    <span className="text-xs font-bold text-emerald-400">Scheduled Daily Scan Clean</span>
                  </div>
                  <span className="text-[11px] text-slate-400 font-mono">3 days ago</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Apex and subdomain checks passed. Verified 301 HTTPS redirection and DMARC enforcement.
                </p>
              </div>

              <div className="pt-2 text-center text-xs text-slate-400">
                <span>Alerts sent via email to designated team members on Basic, Pro, and Agency tiers.</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
