import React from "react";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: { absolute: "Page Not Found | SiteSecura" },
  description: "The requested page could not be found on SiteSecura.",
  robots: {
    index: false,
    follow: true,
  },
};
import {
  ShieldAlert,
  ArrowRight,
  Home,
  Shield,
  Layers,
  Sparkles,
  BookOpen,
  Mail,
  UserPlus,
  HelpCircle,
} from "lucide-react";
import { Navbar } from "@/components/Navbar";
import { Footer } from "@/components/Footer";

export default function NotFound() {
  return (
    <div className="min-h-screen bg-slate-50/70 flex flex-col justify-between selection:bg-sky-500 selection:text-white">
      <Navbar />

      <main className="flex-1 py-16 sm:py-24 flex items-center justify-center">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 text-center space-y-10">
          {/* Visual 404 Badge with Shield Icon */}
          <div className="relative inline-flex items-center justify-center">
            {/* Subtle Cyan Glow */}
            <div className="absolute -inset-4 bg-gradient-to-r from-sky-400/20 via-cyan-400/15 to-blue-500/20 rounded-full blur-2xl pointer-events-none" />

            <div className="relative flex flex-col items-center">
              <div className="w-16 h-16 sm:w-20 sm:h-20 rounded-2xl bg-white border border-sky-100 shadow-xl shadow-sky-500/10 flex items-center justify-center mb-4 text-sky-600">
                <ShieldAlert className="w-8 h-8 sm:w-10 sm:h-10 text-sky-600" />
              </div>

              <div className="text-7xl sm:text-9xl font-black tracking-tight text-slate-900 select-none">
                4<span className="text-sky-600">0</span>4
              </div>
            </div>
          </div>

          {/* Heading & Friendly Description */}
          <div className="space-y-3 max-w-lg mx-auto">
            <h1 className="text-2xl sm:text-3xl lg:text-4xl font-extrabold text-slate-900 tracking-tight">
              This page couldn&apos;t be found.
            </h1>
            <p className="text-sm sm:text-base text-slate-600 leading-relaxed">
              The page you are looking for may have been moved, renamed, or is temporarily unavailable. Let&apos;s get you back on safe ground.
            </p>
          </div>

          {/* Primary Action Buttons */}
          <div className="flex flex-col sm:flex-row items-center justify-center gap-3 max-w-md mx-auto">
            <Link
              href="/"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-white bg-sky-600 hover:bg-sky-500 shadow-md shadow-sky-600/30 transition-all"
            >
              <Home className="w-4 h-4" />
              <span>Go to Homepage</span>
            </Link>

            <Link
              href="/"
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl font-bold text-sm text-slate-700 bg-white hover:bg-slate-50 border border-slate-300 shadow-xs transition-all"
            >
              <Shield className="w-4 h-4 text-sky-600" />
              <span>Scan Your Website</span>
            </Link>
          </div>

          {/* Helpful Destination Quick Links */}
          <div className="pt-8 border-t border-slate-200/80 space-y-4">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-400">
              Popular Destinations & Helpful Resources
            </span>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3 text-left">
              <Link
                href="/features"
                className="p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs hover:border-sky-300 hover:bg-sky-50/30 transition-all group"
              >
                <div className="flex items-center gap-2 font-semibold text-xs sm:text-sm text-slate-900 group-hover:text-sky-600">
                  <Sparkles className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>Platform Features</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">Perimeter scan & monitoring</p>
              </Link>

              <Link
                href="/pricing"
                className="p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs hover:border-sky-300 hover:bg-sky-50/30 transition-all group"
              >
                <div className="flex items-center gap-2 font-semibold text-xs sm:text-sm text-slate-900 group-hover:text-sky-600">
                  <Layers className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>Pricing & Plans</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">Free, Basic, Pro & Agency</p>
              </Link>

              <Link
                href="/blog"
                className="p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs hover:border-sky-300 hover:bg-sky-50/30 transition-all group"
              >
                <div className="flex items-center gap-2 font-semibold text-xs sm:text-sm text-slate-900 group-hover:text-sky-600">
                  <BookOpen className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>Security Blog</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">Technical guides & articles</p>
              </Link>

              <Link
                href="/glossary"
                className="p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs hover:border-sky-300 hover:bg-sky-50/30 transition-all group"
              >
                <div className="flex items-center gap-2 font-semibold text-xs sm:text-sm text-slate-900 group-hover:text-sky-600">
                  <BookOpen className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>Security Glossary</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">65+ technical terms explained</p>
              </Link>

              <Link
                href="/contact"
                className="p-3.5 rounded-xl bg-white border border-slate-200/80 shadow-xs hover:border-sky-300 hover:bg-sky-50/30 transition-all group"
              >
                <div className="flex items-center gap-2 font-semibold text-xs sm:text-sm text-slate-900 group-hover:text-sky-600">
                  <Mail className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>Contact Support</span>
                </div>
                <p className="text-[11px] text-slate-500 mt-1">Reach out to our team</p>
              </Link>

              <Link
                href="/register"
                className="p-3.5 rounded-xl bg-sky-50/60 border border-sky-200 shadow-xs hover:bg-sky-100/70 transition-all group"
              >
                <div className="flex items-center gap-2 font-semibold text-xs sm:text-sm text-sky-900 group-hover:text-sky-700">
                  <UserPlus className="w-4 h-4 text-sky-600 shrink-0" />
                  <span>Get Started Free</span>
                </div>
                <p className="text-[11px] text-sky-700/80 mt-1">No credit card required</p>
              </Link>
            </div>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}
