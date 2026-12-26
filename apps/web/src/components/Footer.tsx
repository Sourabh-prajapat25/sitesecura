import React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { Mail } from "lucide-react";

const FOOTER_LINK_CLASS =
  "inline-block py-1.5 sm:py-1 text-slate-300/90 hover:text-white transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 focus-visible:rounded";

export function Footer() {
  return (
    <footer className="relative bg-[#071426] text-slate-400 border-t border-[#1A2D49] selection:bg-sky-500 selection:text-white overflow-hidden">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-0 inset-x-0 h-[1px] bg-gradient-to-r from-transparent via-[#0866E9]/45 to-transparent"
      />
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 sm:py-12 lg:py-16">
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-x-6 gap-y-8 md:gap-8 lg:gap-10">
          {/* Brand & Mission */}
          <div className="col-span-2 md:col-span-4 lg:col-span-1 space-y-3 sm:space-y-4">
            <Link
              href="/"
              className="inline-block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 focus-visible:rounded-lg"
              aria-label="SiteSecura Home"
            >
              <BrandLogo variant="light" size="md" />
            </Link>
            <p className="text-xs text-sky-400 font-semibold uppercase tracking-wider">
              Website Security Should Be Simple.
            </p>
            <p className="text-sm text-slate-300/85 leading-relaxed max-w-sm lg:max-w-none">
              Automated, defensive website security posture platform. Real cryptographic checks, deterministic scoring, plain-English fixes, and continuous monitoring.
            </p>
            <div className="pt-1.5 flex items-center gap-3 text-xs text-slate-300">
              <Link
                href="/status"
                className="min-h-[36px] inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-[#0D1E36] border border-[#1E3352] hover:border-emerald-500/40 text-emerald-400 hover:text-emerald-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 transition-colors"
              >
                <span className="w-2 h-2 rounded-full bg-emerald-400 ring-4 ring-emerald-400/20" aria-hidden="true" />
                <span>Systems Operational</span>
              </Link>
            </div>
          </div>

          {/* Product */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200 pb-2 border-b border-slate-800/80">
              Product &amp; Tools
            </h3>
            <ul className="space-y-1 text-sm">
              <li>
                <Link href="/tools/website-security-checker" className={FOOTER_LINK_CLASS}>
                  Website Security Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/ssl-checker" className={FOOTER_LINK_CLASS}>
                  SSL Certificate Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/dns-checker" className={FOOTER_LINK_CLASS}>
                  DNS Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/security-headers-checker" className={FOOTER_LINK_CLASS}>
                  Security Headers Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/email-security-checker" className={FOOTER_LINK_CLASS}>
                  SPF &amp; DMARC Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/csp-policy-analyzer" className={FOOTER_LINK_CLASS}>
                  CSP Policy Analyzer
                </Link>
              </li>
              <li>
                <Link href="/tools/http-status-checker" className={FOOTER_LINK_CLASS}>
                  HTTP Status Checker
                </Link>
              </li>
              <li>
                <Link href="/tools" className={FOOTER_LINK_CLASS}>
                  All Security Tools
                </Link>
              </li>
              <li>
                <Link href="/features" className={FOOTER_LINK_CLASS}>
                  Continuous Monitoring
                </Link>
              </li>
              <li>
                <Link href="/pricing" className={FOOTER_LINK_CLASS}>
                  Pricing Plans
                </Link>
              </li>
            </ul>
          </div>

          {/* Solutions */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200 pb-2 border-b border-slate-800/80">
              Solutions
            </h3>
            <ul className="space-y-1 text-sm">
              <li>
                <Link href="/solutions/agencies" className={FOOTER_LINK_CLASS}>
                  Digital Agencies
                </Link>
              </li>
              <li>
                <Link href="/partners" className={FOOTER_LINK_CLASS}>
                  Agency Partner Program
                </Link>
              </li>
              <li>
                <Link href="/solutions/developers" className={FOOTER_LINK_CLASS}>
                  Developers &amp; DevOps
                </Link>
              </li>
              <li>
                <Link href="/solutions/small-businesses" className={FOOTER_LINK_CLASS}>
                  Small Businesses
                </Link>
              </li>
              <li>
                <Link href="/solutions/saas-startups" className={FOOTER_LINK_CLASS}>
                  SaaS Startups
                </Link>
              </li>
              <li>
                <Link href="/solutions/ecommerce" className={FOOTER_LINK_CLASS}>
                  E-Commerce Platforms
                </Link>
              </li>
              <li>
                <Link href="/features/white-label-branding" className={FOOTER_LINK_CLASS}>
                  White-Label Custom Branding
                </Link>
              </li>
            </ul>
          </div>

          {/* Resources */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200 pb-2 border-b border-slate-800/80">
              Resources
            </h3>
            <ul className="space-y-1 text-sm">
              <li>
                <Link href="/blog" className={FOOTER_LINK_CLASS}>
                  Security Blog
                </Link>
              </li>
              <li>
                <Link href="/resources" className={FOOTER_LINK_CLASS}>
                  Guides &amp; Checklists
                </Link>
              </li>
              <li>
                <Link href="/docs" className={FOOTER_LINK_CLASS}>
                  Documentation
                </Link>
              </li>
              <li>
                <Link href="/glossary" className={FOOTER_LINK_CLASS}>
                  Security Glossary
                </Link>
              </li>
              <li>
                <Link href="/security" className={FOOTER_LINK_CLASS}>
                  Security Methodology
                </Link>
              </li>
              <li>
                <Link href="/status" className={FOOTER_LINK_CLASS}>
                  Platform Status
                </Link>
              </li>
            </ul>
          </div>

          {/* Company & Trust */}
          <div className="space-y-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-200 pb-2 border-b border-slate-800/80">
              Company &amp; Legal
            </h3>
            <ul className="space-y-1 text-sm">
              <li>
                <Link href="/about" className={FOOTER_LINK_CLASS}>
                  About SiteSecura
                </Link>
              </li>
              <li>
                <Link href="/contact" className={FOOTER_LINK_CLASS}>
                  Contact Support
                </Link>
              </li>
              <li>
                <Link href="/privacy" className={FOOTER_LINK_CLASS}>
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link href="/terms" className={FOOTER_LINK_CLASS}>
                  Terms of Service
                </Link>
              </li>
              <li>
                <Link href="/cookies" className={FOOTER_LINK_CLASS}>
                  Cookie Policy
                </Link>
              </li>
              <li>
                <Link href="/responsible-disclosure" className={FOOTER_LINK_CLASS}>
                  Responsible Disclosure
                </Link>
              </li>
              <li>
                <Link href="/fair-usage" className={FOOTER_LINK_CLASS}>
                  Fair Usage Policy
                </Link>
              </li>
              <li>
                <Link href="/refunds" className={FOOTER_LINK_CLASS}>
                  Refund &amp; Cancellation Policy
                </Link>
              </li>
            </ul>
          </div>
        </div>

        {/* Bottom bar with contact and responsible disclaimer */}
        <div className="mt-8 sm:mt-10 pt-6 sm:pt-8 border-t border-slate-800/80 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 text-xs text-slate-300/85">
          <div>
            © {new Date().getFullYear()} SiteSecura. All rights reserved. Built for modern web security.
          </div>
          <div className="flex items-center gap-4">
            <a
              href="mailto:support@sitesecura.com"
              className="min-h-[36px] inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-[#0D1E36] border border-[#1E3352] text-slate-200 hover:text-white hover:border-[#2C4870] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400 transition-colors"
            >
              <Mail className="w-3.5 h-3.5 text-sky-400" aria-hidden="true" />
              <span>support@sitesecura.com</span>
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}
