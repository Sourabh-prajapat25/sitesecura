"use client";

import React, { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Menu,
  X,
  ArrowRight,
  User as UserIcon,
  ChevronDown,
  Shield,
  Lock,
  FileCode,
  Mail,
  Search,
  Globe,
  FileCheck,
  Cpu,
  Layers,
  Sparkles,
  BookOpen,
  Briefcase,
  Code2,
  Building2,
  Rocket,
  ShoppingCart,
  CheckCircle2,
  ExternalLink,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { BrandLogo } from "@/components/BrandLogo";

interface NavDropdownItem {
  name: string;
  href: string;
  description: string;
  icon: React.ElementType;
  badge?: string;
}

const FREE_TOOLS_ITEMS: NavDropdownItem[] = [
  {
    name: "Website Security Checker",
    href: "/tools/website-security-checker",
    description: "Full perimeter scan for SSL, headers, DNS & configuration",
    icon: Shield,
    badge: "Popular",
  },
  {
    name: "SSL Certificate Checker",
    href: "/tools/ssl-checker",
    description: "Verify expiration, certificate chain, issuer & TLS protocols",
    icon: Lock,
  },
  {
    name: "DNS Checker",
    href: "/tools/dns-checker",
    description: "Inspect A, AAAA, MX, TXT, NS, SOA, and CAA records",
    icon: Globe,
  },
  {
    name: "Security Headers Checker",
    href: "/tools/security-headers-checker",
    description: "Inspect HSTS, CSP, X-Frame-Options & defensive headers",
    icon: FileCode,
  },
  {
    name: "Email Security (SPF & DMARC)",
    href: "/tools/email-security-checker",
    description: "Audit domain spoofing protection and email validation records",
    icon: Mail,
  },
  {
    name: "CSP Policy Analyzer",
    href: "/tools/csp-policy-analyzer",
    description: "Analyze Content-Security-Policy against W3C Level 3 rules",
    icon: Cpu,
  },
  {
    name: "Robots & Sitemap Checker",
    href: "/tools/robots-sitemap-checker",
    description: "Validate robots.txt crawl rules and discover XML sitemaps",
    icon: Search,
  },
  {
    name: "security.txt Validator",
    href: "/tools/security-txt-validator",
    description: "Validate RFC 9116 responsible disclosure policy files",
    icon: FileCheck,
  },
  {
    name: "HTTP Status & Redirects",
    href: "/tools/http-status-checker",
    description: "Trace redirect chains, status codes, and SSL downgrades",
    icon: Layers,
  },
];

const SOLUTIONS_ITEMS: NavDropdownItem[] = [
  {
    name: "Digital Agencies",
    href: "/solutions/agencies",
    description: "Multi-client security management and white-label PDF reports",
    icon: Briefcase,
    badge: "Agency",
  },
  {
    name: "Small Businesses",
    href: "/solutions/small-businesses",
    description: "Automated website protection with plain-English fix guidance",
    icon: Building2,
  },
  {
    name: "Developers & DevOps",
    href: "/solutions/developers",
    description: "Header configuration snippets and CI-friendly validation",
    icon: Code2,
  },
  {
    name: "SaaS Startups",
    href: "/solutions/saas-startups",
    description: "Baseline compliance readiness and continuous monitoring",
    icon: Rocket,
  },
  {
    name: "Agency Partner Program",
    href: "/partners",
    description: "Earn 50% first payment & 20% recurring client commissions",
    icon: Sparkles,
    badge: "Partner",
  },
  {
    name: "E-Commerce",
    href: "/solutions/ecommerce",
    description: "Customer checkout trust, encryption & spoofing prevention",
    icon: ShoppingCart,
  },
];

const RESOURCES_ITEMS: NavDropdownItem[] = [
  {
    name: "Cybersecurity Glossary",
    href: "/glossary",
    description: "Definitive A–Z dictionary of website security terminology",
    icon: BookOpen,
    badge: "65+ Terms",
  },
  {
    name: "Resource Hub & Guides",
    href: "/resources",
    description: "Downloadable checklists, templates, and hardening playbooks",
    icon: Sparkles,
  },
  {
    name: "Documentation",
    href: "/docs",
    description: "Comprehensive product guides, API reference & check catalog",
    icon: BookOpen,
  },
  {
    name: "Security Blog",
    href: "/blog",
    description: "Analysis, vulnerability breakdowns, and web security guides",
    icon: Layers,
  },
  {
    name: "Security Methodology",
    href: "/security",
    description: "How our passive scanning and deterministic scoring work",
    icon: Shield,
  },
  {
    name: "System Status",
    href: "/status",
    description: "Real-time scanner nodes and platform availability",
    icon: CheckCircle2,
  },
];

export function Navbar() {
  const pathname = usePathname() || "/";
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [mobileAccordion, setMobileAccordion] = useState<string | null>(null);
  const [isScrolled, setIsScrolled] = useState(false);
  const [activeDropdown, setActiveDropdown] = useState<string | null>(null);
  const [pinnedDropdown, setPinnedDropdown] = useState<string | null>(null);
  const dropdownTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const desktopNavRef = useRef<HTMLElement | null>(null);
  const mobileMenuTriggerRef = useRef<HTMLButtonElement | null>(null);
  const firstMobileLinkRef = useRef<HTMLAnchorElement | null>(null);
  const drawerRef = useRef<HTMLDialogElement>(null);
  const closeDrawerRef = useRef<HTMLButtonElement>(null);
  const { user } = useAuth();

  const isHomeActive = pathname === "/";
  const isFeaturesActive = pathname.startsWith("/features");
  const isToolsActive = pathname.startsWith("/tools");
  const isSolutionsActive = pathname.startsWith("/solutions") || pathname.startsWith("/partners");
  const isResourcesActive =
    pathname.startsWith("/resources") ||
    pathname.startsWith("/glossary") ||
    pathname === "/security" ||
    pathname === "/status";
  const isBlogActive = pathname.startsWith("/blog");
  const isDocsActive = pathname.startsWith("/docs");
  const isPricingActive = pathname.startsWith("/pricing");

  const toggleMobileAccordion = (section: string) => {
    setMobileAccordion((prev) => (prev === section ? null : section));
  };

  useEffect(() => {
    const handleScroll = () => {
      setIsScrolled(window.scrollY > 20);
    };
    window.addEventListener("scroll", handleScroll, { passive: true });
    handleScroll();
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  // Native modal semantics keep the rest of the document inert while open.
  useEffect(() => {
    const drawer = drawerRef.current;
    if (!mobileMenuOpen || !drawer) return;

    const trigger = mobileMenuTriggerRef.current;
    const previousOverflow = document.body.style.overflow;
    const desktop = window.matchMedia("(min-width: 1280px)");
    const closeOnDesktop = () => {
      if (desktop.matches) setMobileMenuOpen(false);
    };

    drawer.showModal();
    firstMobileLinkRef.current?.focus();
    document.body.style.overflow = "hidden";
    desktop.addEventListener("change", closeOnDesktop);
    return () => {
      desktop.removeEventListener("change", closeOnDesktop);
      drawer.close();
      document.body.style.overflow = previousOverflow;
      trigger?.focus({ preventScroll: true });
    };
  }, [mobileMenuOpen]);

  const cycleDrawerFocus = (event: React.KeyboardEvent<HTMLDialogElement>) => {
    if (event.key !== "Tab") return;
    const first = firstMobileLinkRef.current;
    const last = closeDrawerRef.current;
    if (event.target === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first)?.focus();
    }
  };

  // Each desktop dropdown is a disclosure with ordinary, tabbable links.
  const closeOnFocusExit = (event: React.FocusEvent<HTMLDivElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget)) {
      setActiveDropdown(null);
      setPinnedDropdown(null);
    }
  };

  // Support Escape key and click-outside dismissal for open menus
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        if (activeDropdown || pinnedDropdown) {
          const trigger = desktopNavRef.current?.querySelector<HTMLButtonElement>(
            `[aria-controls="desktop-menu-${activeDropdown || pinnedDropdown}"]`
          );
          if (desktopNavRef.current?.contains(document.activeElement)) trigger?.focus();
          setActiveDropdown(null);
          setPinnedDropdown(null);
        }
      }
    };
    const handlePointerDown = (e: MouseEvent) => {
      if (
        (activeDropdown || pinnedDropdown) &&
        desktopNavRef.current &&
        !desktopNavRef.current.contains(e.target as Node)
      ) {
        setActiveDropdown(null);
        setPinnedDropdown(null);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    document.addEventListener("mousedown", handlePointerDown);
    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.removeEventListener("mousedown", handlePointerDown);
    };
  }, [activeDropdown, pinnedDropdown]);

  // Close mobile menu and dropdown on route transitions
  useEffect(() => {
    setActiveDropdown(null);
    setPinnedDropdown(null);
    setMobileMenuOpen(false);
  }, [pathname]);

  const handleDropdownEnter = (menu: string) => {
    if (dropdownTimeoutRef.current) {
      clearTimeout(dropdownTimeoutRef.current);
    }
    setActiveDropdown(menu);
  };

  const handleDropdownLeave = (menu: string) => {
    dropdownTimeoutRef.current = setTimeout(() => {
      if (pinnedDropdown !== menu) {
        setActiveDropdown((prev) => (prev === menu ? null : prev));
      }
    }, 150);
  };

  const handleDropdownToggle = (menu: string, e: React.MouseEvent<HTMLButtonElement>) => {
    if (dropdownTimeoutRef.current) {
      clearTimeout(dropdownTimeoutRef.current);
    }
    // Pointer click (detail > 0) after hover-open pins the menu open; second pinned click or keyboard toggle closes it
    const isKeyboardActivation = e.detail === 0;
    if (isKeyboardActivation) {
      if (activeDropdown === menu) {
        setActiveDropdown(null);
        setPinnedDropdown(null);
      } else {
        setActiveDropdown(menu);
        setPinnedDropdown(menu);
      }
      return;
    }

    if (pinnedDropdown === menu) {
      setActiveDropdown(null);
      setPinnedDropdown(null);
    } else {
      setActiveDropdown(menu);
      setPinnedDropdown(menu);
    }
  };

  return (
    <>
    <header
      className={`sticky top-0 z-50 w-full transition-colors duration-200 ${
        isScrolled
          ? "bg-white/95 backdrop-blur-md shadow-[0_6px_24px_-16px_rgba(11,23,51,0.14)] border-b border-[#DCE7F5]"
          : "bg-white/95 backdrop-blur-sm border-b border-[#DCE7F5]/75"
      }`}
    >
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex items-center justify-between h-16 sm:h-20">
        {/* Left: Brand Logo */}
        <Link
          href="/"
          className="flex items-center group focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] rounded-lg p-1 transition-transform"
          aria-label="SiteSecura Home"
        >
          <BrandLogo variant="dark-text" size="md" priority />
        </Link>

        {/* Center: Desktop Navigation (>=1280px prevents 1024px crowding/wrapping) */}
        <nav
          ref={desktopNavRef}
          className="hidden xl:flex items-center gap-1 text-sm font-medium text-slate-700"
          aria-label="Main Navigation"
        >
          <Link
            href="/"
            aria-current={isHomeActive ? "page" : undefined}
            className={`px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
              isHomeActive
                ? "text-sky-700 bg-sky-50 font-semibold"
                : "hover:text-sky-700 hover:bg-slate-50"
            }`}
          >
            Home
          </Link>

          <Link
            href="/features"
            aria-current={isFeaturesActive ? "page" : undefined}
            className={`px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
              isFeaturesActive
                ? "text-sky-700 bg-sky-50 font-semibold"
                : "hover:text-sky-700 hover:bg-slate-50"
            }`}
          >
            Features
          </Link>

          {/* Dropdown: Free Tools */}
          <div
            className="relative"
            onBlur={closeOnFocusExit}
            onMouseEnter={() => handleDropdownEnter("tools")}
            onMouseLeave={() => handleDropdownLeave("tools")}
          >
            <button
              type="button"
              onClick={(e) => handleDropdownToggle("tools", e)}
              className={`inline-flex items-center gap-1 px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
                activeDropdown === "tools" || isToolsActive
                  ? "text-sky-700 bg-sky-50 font-semibold"
                  : "hover:text-sky-700 hover:bg-slate-50"
              }`}
              aria-expanded={activeDropdown === "tools"}
              aria-controls="desktop-menu-tools"
            >
              <span>Free Tools</span>
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform duration-200 ${
                  activeDropdown === "tools" ? "rotate-180 text-sky-700" : "text-slate-500"
                }`}
                aria-hidden="true"
              />
            </button>

            {activeDropdown === "tools" && (
              <div
                id="desktop-menu-tools"
                className="absolute left-1/2 -translate-x-1/2 top-full mt-2 w-[580px] bg-white rounded-2xl border border-[#DCE7F5] shadow-[0_20px_48px_-18px_rgba(11,23,51,0.18)] p-4 grid grid-cols-2 gap-2 animate-in fade-in slide-in-from-top-1 duration-150"
                role="group"
                aria-label="Free Tools Menu"
              >
                <div className="col-span-2 pb-2 mb-1 border-b border-[#DCE7F5]/75 flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Standalone Security Utilities
                  </span>
                  <Link
                    href="/tools"
                    onClick={() => setActiveDropdown(null)}
                    className="text-xs font-semibold text-sky-700 hover:text-sky-800 flex items-center gap-1"
                  >
                    View All Tools <ArrowRight className="w-3 h-3" />
                  </Link>
                </div>

                {FREE_TOOLS_ITEMS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.name}
                      href={item.href}
                      onClick={() => setActiveDropdown(null)}
                      className="group flex items-start gap-3 p-2.5 rounded-xl hover:bg-slate-50 transition-colors"
                    >
                      <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center shrink-0 mt-0.5 group-hover:bg-sky-600 group-hover:text-white transition-colors">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="text-sm font-semibold text-slate-900 group-hover:text-sky-700 transition-colors">
                            {item.name}
                          </span>
                          {item.badge && (
                            <span className="px-1.5 py-0.2 rounded text-[10px] font-bold bg-sky-100 text-sky-700">
                              {item.badge}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-500 line-clamp-1 leading-snug">
                          {item.description}
                        </p>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          {/* Dropdown: Solutions */}
          <div
            className="relative"
            onBlur={closeOnFocusExit}
            onMouseEnter={() => handleDropdownEnter("solutions")}
            onMouseLeave={() => handleDropdownLeave("solutions")}
          >
            <button
              type="button"
              onClick={(e) => handleDropdownToggle("solutions", e)}
              className={`inline-flex items-center gap-1 px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
                activeDropdown === "solutions" || isSolutionsActive
                  ? "text-sky-700 bg-sky-50 font-semibold"
                  : "hover:text-sky-700 hover:bg-slate-50"
              }`}
              aria-expanded={activeDropdown === "solutions"}
              aria-controls="desktop-menu-solutions"
            >
              <span>Solutions</span>
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform duration-200 ${
                  activeDropdown === "solutions" ? "rotate-180 text-sky-700" : "text-slate-500"
                }`}
                aria-hidden="true"
              />
            </button>

            {activeDropdown === "solutions" && (
              <div
                id="desktop-menu-solutions"
                className="absolute left-1/2 -translate-x-1/2 top-full mt-2 w-80 bg-white rounded-2xl border border-[#DCE7F5] shadow-[0_20px_48px_-18px_rgba(11,23,51,0.18)] p-3 flex flex-col gap-1 animate-in fade-in slide-in-from-top-1 duration-150"
                role="group"
                aria-label="Solutions Menu"
              >
                <div className="px-2 py-1.5 mb-1 border-b border-[#DCE7F5]/75">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Use Cases & Teams
                  </span>
                </div>

                {SOLUTIONS_ITEMS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.name}
                      href={item.href}
                      onClick={() => setActiveDropdown(null)}
                      className="group flex items-start gap-3 p-2.5 rounded-xl hover:bg-slate-50 transition-colors"
                    >
                      <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center shrink-0 mt-0.5 group-hover:bg-sky-600 group-hover:text-white transition-colors">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-1.5">
                          <span className="text-sm font-semibold text-slate-900 group-hover:text-sky-700 transition-colors">
                            {item.name}
                          </span>
                          {item.badge && (
                            <span className="px-1.5 py-0.2 rounded text-[10px] font-bold bg-emerald-100 text-emerald-800">
                              {item.badge}
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-500 line-clamp-1 leading-snug">
                          {item.description}
                        </p>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          {/* Dropdown: Resources */}
          <div
            className="relative"
            onBlur={closeOnFocusExit}
            onMouseEnter={() => handleDropdownEnter("resources")}
            onMouseLeave={() => handleDropdownLeave("resources")}
          >
            <button
              type="button"
              onClick={(e) => handleDropdownToggle("resources", e)}
              className={`inline-flex items-center gap-1 px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
                activeDropdown === "resources" || isResourcesActive
                  ? "text-sky-700 bg-sky-50 font-semibold"
                  : "hover:text-sky-700 hover:bg-slate-50"
              }`}
              aria-expanded={activeDropdown === "resources"}
              aria-controls="desktop-menu-resources"
            >
              <span>Resources</span>
              <ChevronDown
                className={`w-3.5 h-3.5 transition-transform duration-200 ${
                  activeDropdown === "resources" ? "rotate-180 text-sky-700" : "text-slate-500"
                }`}
                aria-hidden="true"
              />
            </button>

            {activeDropdown === "resources" && (
              <div
                id="desktop-menu-resources"
                className="absolute left-1/2 -translate-x-1/2 top-full mt-2 w-80 bg-white rounded-2xl border border-[#DCE7F5] shadow-[0_20px_48px_-18px_rgba(11,23,51,0.18)] p-3 flex flex-col gap-1 animate-in fade-in slide-in-from-top-1 duration-150"
                role="group"
                aria-label="Resources Menu"
              >
                <div className="px-2 py-1.5 mb-1 border-b border-[#DCE7F5]/75">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-600">
                    Knowledge & Trust
                  </span>
                </div>

                {RESOURCES_ITEMS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.name}
                      href={item.href}
                      onClick={() => setActiveDropdown(null)}
                      className="group flex items-start gap-3 p-2.5 rounded-xl hover:bg-slate-50 transition-colors"
                    >
                      <div className="w-8 h-8 rounded-lg bg-sky-50 text-sky-600 flex items-center justify-center shrink-0 mt-0.5 group-hover:bg-sky-600 group-hover:text-white transition-colors">
                        <Icon className="w-4 h-4" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <span className="text-sm font-semibold text-slate-900 group-hover:text-sky-700 transition-colors">
                          {item.name}
                        </span>
                        <p className="text-xs text-slate-500 line-clamp-1 leading-snug">
                          {item.description}
                        </p>
                      </div>
                    </Link>
                  );
                })}
              </div>
            )}
          </div>

          <Link
            href="/blog"
            aria-current={isBlogActive ? "page" : undefined}
            className={`px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
              isBlogActive
                ? "text-sky-700 bg-sky-50 font-semibold"
                : "hover:text-sky-700 hover:bg-slate-50"
            }`}
          >
            Blog
          </Link>

          <Link
            href="/docs"
            aria-current={isDocsActive ? "page" : undefined}
            className={`px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
              isDocsActive
                ? "text-sky-700 bg-sky-50 font-semibold"
                : "hover:text-sky-700 hover:bg-slate-50"
            }`}
          >
            Docs
          </Link>

          <Link
            href="/pricing"
            aria-current={isPricingActive ? "page" : undefined}
            className={`px-3 py-2 rounded-lg whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
              isPricingActive
                ? "text-sky-700 bg-sky-50 font-semibold"
                : "hover:text-sky-700 hover:bg-slate-50"
            }`}
          >
            Pricing
          </Link>
        </nav>

        {/* Right: Desktop & Tablet Actions + Hamburger Trigger */}
        <div className="flex items-center gap-2 sm:gap-3 shrink-0">
          {user ? (
            <Link
              href="/dashboard"
              className="hidden md:inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold text-sky-700 bg-sky-50 hover:bg-sky-100 border border-sky-200 whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500"
            >
              <UserIcon className="w-4 h-4" aria-hidden="true" />
              <span>Dashboard</span>
            </Link>
          ) : (
            <div className="hidden md:flex items-center gap-2.5">
              <Link
                href="/login"
                className="px-3.5 py-2 rounded-xl text-sm font-semibold text-slate-700 hover:text-slate-900 hover:bg-slate-100/80 whitespace-nowrap transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500"
              >
                Sign In
              </Link>
              <Link
                href="/register"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-bold bg-[#0866E9] hover:bg-[#0652BD] active:bg-[#0544A1] text-white shadow-sm shadow-[#0866E9]/25 hover:-translate-y-0.5 active:translate-y-0 whitespace-nowrap transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-[#0866E9] focus-visible:ring-offset-2"
              >
                <span>Get Started</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Link>
            </div>
          )}

          {/* Tablet & Mobile Hamburger Button */}
          <button
            ref={mobileMenuTriggerRef}
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            className="xl:hidden min-h-[44px] min-w-[44px] p-2 rounded-lg text-slate-700 hover:text-slate-900 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500 flex items-center justify-center transition-colors"
            aria-haspopup="dialog"
            aria-expanded={mobileMenuOpen}
            aria-controls="mobile-nav-menu"
            aria-label={mobileMenuOpen ? "Close navigation menu" : "Toggle navigation menu"}
          >
            {!mobileMenuOpen && <Menu className="w-6 h-6" aria-hidden="true" />}
          </button>
        </div>
      </div>
    </header>

      {/* Tablet & Mobile Drawer Menu */}
      {mobileMenuOpen && (
        <dialog
          ref={drawerRef}
          id="mobile-nav-menu"
          onCancel={() => setMobileMenuOpen(false)}
          onKeyDown={cycleDrawerFocus}
          className="xl:hidden fixed inset-x-0 top-16 sm:top-20 bottom-0 m-0 w-full h-auto max-h-none max-w-none text-inherit backdrop:bg-transparent z-50 bg-white overflow-y-auto px-4 sm:px-6 pt-4 pb-16 space-y-4 shadow-2xl border-t border-[#DCE7F5] animate-in fade-in duration-200"
          aria-label="Mobile navigation menu"
        >
          {/* Primary Top Nav Links */}
          <div className="flex flex-col space-y-1">
            <Link
              ref={firstMobileLinkRef}
              href="/"
              aria-current={isHomeActive ? "page" : undefined}
              className={`px-3 min-h-[44px] flex items-center rounded-xl text-base font-semibold transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-sky-500 ${
                isHomeActive
                  ? "text-sky-700 bg-sky-50"
                  : "text-slate-800 hover:text-sky-700 hover:bg-slate-50"
              }`}
              onClick={() => setMobileMenuOpen(false)}
            >
              Home
            </Link>
            <Link
              href="/features"
              aria-current={isFeaturesActive ? "page" : undefined}
              className={`px-3 min-h-[44px] flex items-center rounded-xl text-base font-semibold transition-colors ${
                isFeaturesActive
                  ? "text-sky-700 bg-sky-50"
                  : "text-slate-800 hover:text-sky-700 hover:bg-slate-50"
              }`}
              onClick={() => setMobileMenuOpen(false)}
            >
              Features
            </Link>
            <Link
              href="/pricing"
              aria-current={isPricingActive ? "page" : undefined}
              className={`px-3 min-h-[44px] flex items-center rounded-xl text-base font-semibold transition-colors ${
                isPricingActive
                  ? "text-sky-700 bg-sky-50"
                  : "text-slate-800 hover:text-sky-700 hover:bg-slate-50"
              }`}
              onClick={() => setMobileMenuOpen(false)}
            >
              Pricing
            </Link>
            <Link
              href="/blog"
              aria-current={isBlogActive ? "page" : undefined}
              className={`px-3 min-h-[44px] flex items-center rounded-xl text-base font-semibold transition-colors ${
                isBlogActive
                  ? "text-sky-700 bg-sky-50"
                  : "text-slate-800 hover:text-sky-700 hover:bg-slate-50"
              }`}
              onClick={() => setMobileMenuOpen(false)}
            >
              Blog
            </Link>
            <Link
              href="/docs"
              aria-current={isDocsActive ? "page" : undefined}
              className={`px-3 min-h-[44px] flex items-center rounded-xl text-base font-semibold transition-colors ${
                isDocsActive
                  ? "text-sky-700 bg-sky-50"
                  : "text-slate-800 hover:text-sky-700 hover:bg-slate-50"
              }`}
              onClick={() => setMobileMenuOpen(false)}
            >
              Documentation
            </Link>
          </div>

          {/* Accordion 1: Free Security Tools (All 9 Tools) */}
          <div className="pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => toggleMobileAccordion("tools")}
              aria-expanded={mobileAccordion === "tools"}
              aria-controls="mobile-accordion-tools"
              className="w-full px-3 min-h-[44px] flex items-center justify-between rounded-xl hover:bg-slate-50 transition-colors text-left"
            >
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Free Security Tools
                </span>
                <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-sky-100 text-sky-700">
                  9 Tools
                </span>
              </div>
              <ChevronDown
                className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${
                  mobileAccordion === "tools" ? "rotate-180 text-sky-600" : ""
                }`}
              />
            </button>

            {mobileAccordion === "tools" && (
              <div id="mobile-accordion-tools" className="mt-1 space-y-1 pl-1">
                {FREE_TOOLS_ITEMS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.name}
                      href={item.href}
                      onClick={() => setMobileMenuOpen(false)}
                      className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center justify-between transition-colors"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <Icon className="w-4 h-4 text-sky-500 shrink-0" />
                        <span className="truncate">{item.name}</span>
                      </div>
                      {item.badge && (
                        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-sky-100 text-sky-700 shrink-0 ml-2">
                          {item.badge}
                        </span>
                      )}
                    </Link>
                  );
                })}
                <Link
                  href="/tools"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] text-xs font-bold text-sky-700 hover:text-sky-800 flex items-center gap-1.5"
                >
                  <span>View All Tools &amp; Checkers</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            )}
          </div>

          {/* Accordion 2: Solutions */}
          <div className="pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => toggleMobileAccordion("solutions")}
              aria-expanded={mobileAccordion === "solutions"}
              aria-controls="mobile-accordion-solutions"
              className="w-full px-3 min-h-[44px] flex items-center justify-between rounded-xl hover:bg-slate-50 transition-colors text-left"
            >
              <div className="flex items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Solutions &amp; Teams
                </span>
                <span className="text-[10px] font-bold px-1.5 py-0.5 rounded-full bg-slate-100 text-slate-600">
                  5 Roles
                </span>
              </div>
              <ChevronDown
                className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${
                  mobileAccordion === "solutions" ? "rotate-180 text-sky-600" : ""
                }`}
              />
            </button>

            {mobileAccordion === "solutions" && (
              <div id="mobile-accordion-solutions" className="mt-1 space-y-1 pl-1">
                {SOLUTIONS_ITEMS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.name}
                      href={item.href}
                      onClick={() => setMobileMenuOpen(false)}
                      className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center justify-between transition-colors"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <Icon className="w-4 h-4 text-sky-500 shrink-0" />
                        <span className="truncate">{item.name}</span>
                      </div>
                      {item.badge && (
                        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800 shrink-0 ml-2">
                          {item.badge}
                        </span>
                      )}
                    </Link>
                  );
                })}
                <Link
                  href="/features/white-label-branding"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] text-xs font-bold text-sky-700 hover:text-sky-800 flex items-center gap-1.5"
                >
                  <span>White-Label Custom Branding</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </Link>
              </div>
            )}
          </div>

          {/* Accordion 3: Knowledge, Trust & Company */}
          <div className="pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => toggleMobileAccordion("resources")}
              aria-expanded={mobileAccordion === "resources"}
              aria-controls="mobile-accordion-resources"
              className="w-full px-3 min-h-[44px] flex items-center justify-between rounded-xl hover:bg-slate-50 transition-colors text-left"
            >
              <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Knowledge &amp; Company
              </span>
              <ChevronDown
                className={`w-4 h-4 text-slate-400 transition-transform duration-200 ${
                  mobileAccordion === "resources" ? "rotate-180 text-sky-600" : ""
                }`}
              />
            </button>

            {mobileAccordion === "resources" && (
              <div id="mobile-accordion-resources" className="mt-1 space-y-1 pl-1">
                <Link
                  href="/glossary"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center justify-between transition-colors"
                >
                  <div className="flex items-center gap-2.5">
                    <BookOpen className="w-4 h-4 text-sky-500 shrink-0" />
                    <span>Cybersecurity Glossary</span>
                  </div>
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-sky-100 text-sky-700">
                    65+ Terms
                  </span>
                </Link>
                <Link
                  href="/resources"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center gap-2.5 transition-colors"
                >
                  <Sparkles className="w-4 h-4 text-sky-500 shrink-0" />
                  <span>Resource Hub &amp; Checklists</span>
                </Link>
                <Link
                  href="/about"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center gap-2.5 transition-colors"
                >
                  <Building2 className="w-4 h-4 text-sky-500 shrink-0" />
                  <span>About SiteSecura</span>
                </Link>
                <Link
                  href="/contact"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center gap-2.5 transition-colors"
                >
                  <Mail className="w-4 h-4 text-sky-500 shrink-0" />
                  <span>Contact Support</span>
                </Link>
                <Link
                  href="/security"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center gap-2.5 transition-colors"
                >
                  <Shield className="w-4 h-4 text-sky-500 shrink-0" />
                  <span>Security Methodology</span>
                </Link>
                <Link
                  href="/status"
                  onClick={() => setMobileMenuOpen(false)}
                  className="px-3 py-2.5 min-h-[44px] rounded-xl text-sm text-slate-700 hover:bg-slate-50 hover:text-sky-700 flex items-center gap-2.5 transition-colors"
                >
                  <CheckCircle2 className="w-4 h-4 text-emerald-500 shrink-0" />
                  <span>Platform Status</span>
                </Link>
              </div>
            )}
          </div>

          {/* Quick Scanner Shortcut */}
          <div className="pt-2 border-t border-slate-100">
            <Link
              href="/#scan-hero"
              onClick={() => setMobileMenuOpen(false)}
              className="px-3 min-h-[44px] flex items-center gap-2 rounded-xl text-sm font-semibold text-sky-700 bg-sky-50 hover:bg-sky-100 transition-colors"
            >
              <Shield className="w-4 h-4 text-sky-600 shrink-0" />
              <span>Instant Free Website Scan</span>
            </Link>
          </div>

          {/* Mobile Auth Actions */}
          <div className="pt-4 border-t border-slate-200 flex flex-col gap-2.5">
            {user ? (
              <Link
                href="/dashboard"
                onClick={() => setMobileMenuOpen(false)}
                className="w-full text-center min-h-[44px] flex items-center justify-center py-2.5 px-4 rounded-xl bg-sky-50 text-sky-700 font-bold text-sm border border-sky-200 hover:bg-sky-100 transition-colors"
              >
                Go to Dashboard
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  onClick={() => setMobileMenuOpen(false)}
                  className="w-full text-center min-h-[44px] flex items-center justify-center py-2.5 px-4 rounded-xl border border-slate-200 text-slate-700 font-semibold text-sm hover:bg-slate-50 transition-colors"
                >
                  Sign In
                </Link>
                <Link
                  href="/register"
                  onClick={() => setMobileMenuOpen(false)}
                  className="w-full inline-flex items-center justify-center gap-1.5 min-h-[44px] py-2.5 px-4 rounded-xl bg-[#0866E9] hover:bg-[#0652BD] text-white font-bold text-sm shadow-sm transition-colors"
                >
                  <span>Get Started Free</span>
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </>
            )}
          </div>
          <button
            ref={closeDrawerRef}
            type="button"
            aria-label="Close navigation menu"
            onClick={() => setMobileMenuOpen(false)}
            className="fixed !mt-0 top-2.5 sm:top-[18px] right-4 sm:right-6 lg:right-8 min-h-[44px] min-w-[44px] flex items-center justify-center rounded-lg text-slate-700 hover:bg-slate-100 focus-visible:ring-2 focus-visible:ring-sky-500"
          >
            <X className="w-6 h-6" aria-hidden="true" />
          </button>
        </dialog>
      )}
    </>
  );
}
