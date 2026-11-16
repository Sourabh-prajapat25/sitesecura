import React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { ShieldCheck, Mail, ExternalLink, Activity } from "lucide-react";

export function Footer() {
  return (
    <footer className="bg-[#071426] text-slate-400 border-t border-slate-800 selection:bg-sky-500 selection:text-white">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 lg:py-16">
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-5 gap-10 lg:gap-12">
          {/* Brand & Mission */}
          <div className="col-span-1 sm:col-span-2 md:col-span-1 space-y-4">
            <Link href="/" className="inline-block" aria-label="SiteSecura Home">
              <BrandLogo variant="light" size="md" />
            </Link>
            <p className="text-xs text-sky-400 font-semibold uppercase tracking-wider">
              Website Security Should Be Simple.
            </p>
            <p className="text-sm text-slate-400 leading-relaxed">
              Automated, defensive website security posture platform. Real cryptographic checks, deterministic scoring, plain-English fixes, and continuous monitoring.
            </p>
            <div className="pt-2 flex items-center gap-3 text-xs text-slate-400">
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-800/80 border border-slate-700/80 text-emerald-400">
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
                <Link href="/status" className="hover:text-emerald-300 transition-colors">
                  Systems Operational
                </Link>
              </span>
            </div>
          </div>

          {/* Product */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              Product &amp; Tools
            </h4>
            <ul className="space-y-1.5 text-sm">
              <li>
                <Link href="/tools/website-security-checker" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Website Security Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/ssl-checker" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  SSL Certificate Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/dns-checker" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  DNS Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/security-headers-checker" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Security Headers Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/email-security-checker" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  SPF &amp; DMARC Checker
                </Link>
              </li>
              <li>
                <Link href="/tools/csp-policy-analyzer" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  CSP Policy Analyzer
                </Link>
              </li>
              <li>
                <Link href="/features" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Continuous Monitoring
                </Link>
              </li>
              <li>
                <Link href="/pricing" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Pricing Plans
                </Link>
              </li>
            </ul>
          </div>

          {/* Solutions */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              Solutions
            </h4>
            <ul className="space-y-1.5 text-sm">
              <li>
                <Link href="/solutions/agencies" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Digital Agencies
                </Link>
              </li>
              <li>
                <Link href="/solutions/developers" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Developers &amp; DevOps
                </Link>
              </li>
              <li>
                <Link href="/solutions/small-businesses" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Small Businesses
                </Link>
              </li>
              <li>
                <Link href="/solutions/saas-startups" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  SaaS Startups
                </Link>
              </li>
              <li>
                <Link href="/solutions/ecommerce" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  E-Commerce Platforms
                </Link>
              </li>
              <li>
                <Link href="/features/white-label-branding" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  White-Label Custom Branding
                </Link>
              </li>
            </ul>
          </div>

          {/* Resources */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              Resources
            </h4>
            <ul className="space-y-1.5 text-sm">
              <li>
                <Link href="/blog" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Security Blog
                </Link>
              </li>
              <li>
                <Link href="/resources" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Guides &amp; Checklists
                </Link>
              </li>
              <li>
                <Link href="/docs" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Documentation
                </Link>
              </li>
              <li>
                <Link href="/glossary" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Security Glossary
                </Link>
              </li>
              <li>
                <Link href="/security" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Security Methodology
                </Link>
              </li>
              <li>
                <Link href="/status" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Platform Status
                </Link>
              </li>
            </ul>
          </div>

          {/* Company & Trust */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200">
              Company &amp; Legal
            </h4>
            <ul className="space-y-1.5 text-sm">
              <li>
                <Link href="/about" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  About SiteSecura
                </Link>
              </li>
              <li>
                <Link href="/contact" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Contact Support
                </Link>
              </li>
              <li>
                <Link href="/privacy" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Privacy Policy
                </Link>
              </li>
              <li>
                <Link href="/terms" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Terms of Service
                </Link>
              </li>
              <li>
                <Link href="/cookies" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Cookie Policy
                </Link>
              </li>
              <li>
                <Link href="/responsible-disclosure" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Responsible Disclosure
                </Link>
              </li>
              <li>
                <Link href="/fair-usage" className="inline-block py-1.5 sm:py-1 hover:text-white transition-colors">
                  Fair Usage Policy
                </Link>
              </li>
            </ul>
          </div>
        </div>

        {/* Bottom bar with contact and responsible disclaimer */}
        <div className="mt-12 pt-8 border-t border-slate-800/80 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 text-xs text-slate-500">
          <div>
            © {new Date().getFullYear()} SiteSecura. All rights reserved. Built for modern web security.
          </div>
          <div className="flex items-center gap-4">
            <a
              href="mailto:support@sitesecura.com"
              className="inline-flex items-center gap-1.5 hover:text-slate-300 transition-colors"
            >
              <Mail className="w-3.5 h-3.5 text-sky-400" />
              <span>support@sitesecura.com</span>
            </a>
          </div>
        </div>
      </div>
    </footer>
  );
}
