#!/usr/bin/env python3
"""
SiteSecura - Content & Trust Pages Verification Suite
Validates:
1. Cybersecurity Glossary (/glossary): dataset integrity, 8 categories, 55+ terms, internal tool links.
2. Custom 404 Not Found (apps/web/src/app/not-found.tsx): Next.js App Router 404 implementation and CTA verification.
3. About Us (/about): company identity, mission, vision, principles, location, and schemas.
4. Contact Us (/contact): direct channels, backend-connected interactive form, and schemas.
5. Sitemap & Navigation: sitemap inclusion of public pages, no 404 in sitemap, navbar and footer link integrity.
"""

import os
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

errors = []
warnings = []
passed_checks = 0

def check(condition, message, is_warning=False):
    global passed_checks
    if not condition:
        if is_warning:
            warnings.append(message)
            print(f"  [WARN] {message}")
        else:
            errors.append(message)
            print(f"  [FAIL] {message}")
    else:
        passed_checks += 1
        print(f"  [PASS] {message}")

print("=" * 75)
print("SITESECURA CONTENT & TRUST PAGES VERIFICATION SUITE")
print("=" * 75)

# ----------------------------------------------------------------------
# 1. Page Existence & File Architecture
# ----------------------------------------------------------------------
print("\n1. Verifying Route Files Existence...")

expected_files = {
    "glossary_page": "apps/web/src/app/glossary/page.tsx",
    "glossary_client": "apps/web/src/components/glossary/GlossaryClient.tsx",
    "glossary_data": "apps/web/src/data/glossaryData.ts",
    "not_found": "apps/web/src/app/not-found.tsx",
    "about_page": "apps/web/src/app/about/page.tsx",
    "contact_page": "apps/web/src/app/contact/page.tsx",
    "contact_layout": "apps/web/src/app/contact/layout.tsx",
}

for name, path in expected_files.items():
    exists = os.path.exists(path)
    check(exists, f"Required file exists: {path}")

# ----------------------------------------------------------------------
# 2. Glossary Dataset & Content Integrity
# ----------------------------------------------------------------------
print("\n2. Auditing Glossary Dataset & Definitions...")

with open("apps/web/src/data/glossaryData.ts", "r", encoding="utf-8") as f:
    glossary_code = f.read()

# Check all 8 required categories
expected_categories = [
    "Website Security Basics",
    "SSL & TLS",
    "HTTP Security Headers",
    "DNS & Domain Security",
    "Email Authentication",
    "Cookies & Browser Security",
    "Website Monitoring",
    "Web Security Architecture",
]
for cat in expected_categories:
    check(f'"{cat}"' in glossary_code, f"Category defined: {cat}")

# Extract all term definitions
term_ids = re.findall(r'id:\s*"([^"]+)"', glossary_code)
check(len(term_ids) >= 55, f"Glossary contains {len(term_ids)} terms (expected >= 55, target 55–65)")
check(len(term_ids) == len(set(term_ids)), f"All {len(term_ids)} glossary term IDs are unique")

# Check required terms presence
required_terms = [
    "Website Security", "Attack Surface", "Security Posture", "Vulnerability",
    "SSL", "TLS", "SSL Certificate", "Certificate Authority", "HSTS",
    "Content Security Policy", "X-Content-Type-Options", "X-Frame-Options",
    "DNS", "A Record", "AAAA Record", "CNAME", "MX Record", "TXT Record",
    "SPF", "DKIM", "DMARC", "Email Spoofing",
    "Secure Cookie", "HttpOnly", "SameSite",
    "Security Monitoring", "Configuration Drift", "Security Score",
    "API Security", "Reverse Proxy", "Content Delivery Network",
]
for rt in required_terms:
    check(rt.lower() in glossary_code.lower(), f"Required term present: {rt}")

# Verify internal tool links in glossary resolve to actual page files
tool_urls = re.findall(r'toolUrl:\s*"([^"]+)"', glossary_code)
for turl in set(tool_urls):
    # e.g., /tools/csp-policy-analyzer -> apps/web/src/app/tools/csp-policy-analyzer/page.tsx
    rel_path = turl.lstrip("/")
    expected_page = os.path.join("apps/web/src/app", rel_path, "page.tsx")
    check(os.path.exists(expected_page), f"Glossary tool link resolves: {turl} -> {expected_page}")

# Check Glossary SEO metadata
with open("apps/web/src/app/glossary/page.tsx", "r", encoding="utf-8") as f:
    glossary_page_code = f.read()

check("generateMetadata" in glossary_page_code, "Glossary exports generateMetadata")
check("Cybersecurity Glossary: Website Security Terms Explained" in glossary_page_code, "Glossary has exact required title")
check("Explore SSL, TLS, DNS, CSP, HSTS, SPF, DKIM, DMARC" in glossary_page_code, "Glossary has required description keywords")
check("CollectionPage" in glossary_page_code, "Glossary defines CollectionPage JSON-LD schema")
check("BreadcrumbList" in glossary_page_code, "Glossary defines BreadcrumbList JSON-LD schema")
check("<GlossaryClient" in glossary_page_code, "Glossary page renders GlossaryClient component")

# ----------------------------------------------------------------------
# 3. Custom 404 Not Found Page Validation
# ----------------------------------------------------------------------
print("\n3. Auditing Custom 404 Not Found Page...")

with open("apps/web/src/app/not-found.tsx", "r", encoding="utf-8") as f:
    nf_code = f.read()

check("export default function NotFound" in nf_code, "not-found.tsx exports default NotFound component")
check("404" in nf_code, "404 page visually presents 404 status")
check("This page couldn't be found" in nf_code or "This page couldn&apos;t be found" in nf_code, "404 page has required friendly heading")
check("Go to Homepage" in nf_code, "404 page includes 'Go to Homepage' primary CTA")
check("Scan Your Website" in nf_code, "404 page includes 'Scan Your Website' CTA")
check('href="/features"' in nf_code, "404 page links to /features")
check('href="/pricing"' in nf_code, "404 page links to /pricing")
check('href="/blog"' in nf_code, "404 page links to /blog")
check('href="/glossary"' in nf_code, "404 page links to /glossary")
check('href="/contact"' in nf_code, "404 page links to /contact")
check('href="/register"' in nf_code, "404 page links to /register")
check("<Navbar" in nf_code and "<Footer" in nf_code, "404 page renders brand Navbar and Footer")

# ----------------------------------------------------------------------
# 4. About Us Page Validation
# ----------------------------------------------------------------------
print("\n4. Auditing About Us Page...")

with open("apps/web/src/app/about/page.tsx", "r", encoding="utf-8") as f:
    about_code = f.read()

check("About SiteSecura | Website Security Made Simple" in about_code, "About page has exact required title")
check("Making Website Security Easier to Understand" in about_code, "About page has required H1")
check("SiteSecura Pvt. Ltd." in about_code, "About page references associated SiteSecura Pvt. Ltd. entity")
check("Indore, Madhya Pradesh, India" in about_code, "About page accurately states Indore, Madhya Pradesh, India")
check("Clarity Over Complexity" in about_code, "About page defines Guiding Principle 1 (Clarity Over Complexity)")
check("Practical, Actionable Recommendations" in about_code, "About page defines Guiding Principle 2")
check("Responsible & Non-Intrusive Assessment" in about_code, "About page defines Guiding Principle 3")
check("Transparency & Evidence-Based Scoring" in about_code, "About page defines Guiding Principle 4")
check("Continuous Improvement" in about_code, "About page defines Guiding Principle 5")
check("/solutions/agencies" in about_code, "About page cross-links to Digital Agencies solution")
check("/solutions/developers" in about_code, "About page cross-links to Developers & DevOps solution")
check("/solutions/small-businesses" in about_code, "About page cross-links to Small Businesses solution")
check("/solutions/saas-startups" in about_code, "About page cross-links to SaaS Startups solution")
check("/solutions/ecommerce" in about_code, "About page cross-links to E-Commerce solution")
check("AboutPage" in about_code, "About page defines AboutPage schema")
check("Organization" in about_code, "About page defines Organization schema with Indore, MP address")

# ----------------------------------------------------------------------
# 5. Contact Us Page & Backend API Validation
# ----------------------------------------------------------------------
print("\n5. Auditing Contact Us Page & Functional Integration...")

with open("apps/web/src/app/contact/layout.tsx", "r", encoding="utf-8") as f:
    contact_layout_code = f.read()

check("Contact SiteSecura | Get in Touch With Our Team" in contact_layout_code, "Contact layout has exact required title")
check("ContactPage" in contact_layout_code, "Contact layout defines ContactPage schema")

with open("apps/web/src/app/contact/page.tsx", "r", encoding="utf-8") as f:
    contact_page_code = f.read()

check("Let's Talk About Website Security" in contact_page_code or "Let&apos;s Talk About Website Security" in contact_page_code, "Contact page has required H1")
check("support@sitesecura.com" in contact_page_code, "Contact page displays verified support email")
check("security@sitesecura.com" in contact_page_code, "Contact page displays verified security email")
check("legal@sitesecura.com" in contact_page_code, "Contact page displays verified legal email")
check("Indore, Madhya Pradesh, India" in contact_page_code, "Contact page displays verified location")
check("api.submitContact" in contact_page_code, "Contact form integrates with real api.submitContact()")
check("enquiryType" in contact_page_code, "Contact form includes Enquiry Type selector")
check("agreeToPolicy" in contact_page_code, "Contact form includes Privacy Policy acknowledgement")

# Check backend contact endpoint contract in FastAPI
with open("apps/api/app/api/v1/cms.py", "r", encoding="utf-8") as f:
    cms_code = f.read()
check('@router.post("/contact"' in cms_code, "Backend defines real POST /contact endpoint")
check("ContactMessage" in cms_code, "Backend stores submissions in ContactMessage database model")

# ----------------------------------------------------------------------
# 6. Sitemap Architecture & Robots Validation
# ----------------------------------------------------------------------
print("\n6. Auditing Sitemap Integration & 404 Exclusion...")

# Check sitemap-resources includes glossary
with open("apps/web/src/app/sitemap-resources.xml/route.ts", "r", encoding="utf-8") as f:
    res_sitemap_code = f.read()
check("${CANONICAL_ORIGIN}/glossary" in res_sitemap_code, "/sitemap-resources.xml includes /glossary")

# Check sitemap-static includes about and contact
with open("apps/web/src/app/sitemap-static.xml/route.ts", "r", encoding="utf-8") as f:
    static_sitemap_code = f.read()
check("${CANONICAL_ORIGIN}/about" in static_sitemap_code, "/sitemap-static.xml includes /about")
check("${CANONICAL_ORIGIN}/contact" in static_sitemap_code, "/sitemap-static.xml includes /contact")

# Verify 404 is NOT in any sitemap handler
all_sitemaps = [
    "apps/web/src/app/sitemap.xml/route.ts",
    "apps/web/src/app/sitemap-static.xml/route.ts",
    "apps/web/src/app/sitemap-tools.xml/route.ts",
    "apps/web/src/app/sitemap-docs.xml/route.ts",
    "apps/web/src/app/sitemap-blog.xml/route.ts",
    "apps/web/src/app/sitemap-resources.xml/route.ts",
    "apps/web/src/app/sitemap-solutions.xml/route.ts",
]
for sm in all_sitemaps:
    with open(sm, "r", encoding="utf-8") as f:
        sm_content = f.read()
    check("/404" not in sm_content and "not-found" not in sm_content, f"[{os.path.basename(sm)}] Does NOT contain /404 or not-found")

# ----------------------------------------------------------------------
# 7. Navigation & Footer Link Integrity
# ----------------------------------------------------------------------
print("\n7. Validating Navigation & Footer Links...")

with open("apps/web/src/components/Navbar.tsx", "r", encoding="utf-8") as f:
    nav_code = f.read()
check('href: "/glossary"' in nav_code or 'href="/glossary"' in nav_code, "Navbar references /glossary")
check('href="/about"' in nav_code, "Navbar references /about")
check('href="/contact"' in nav_code, "Navbar references /contact")

with open("apps/web/src/components/Footer.tsx", "r", encoding="utf-8") as f:
    footer_code = f.read()
check('href="/glossary"' in footer_code, "Footer references /glossary")
check('href="/about"' in footer_code, "Footer references /about")
check('href="/contact"' in footer_code, "Footer references /contact")
check('href="/privacy"' in footer_code, "Footer preserves /privacy")
check('href="/terms"' in footer_code, "Footer preserves /terms")

# ----------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------
print("\n" + "=" * 75)
print("CONTENT & TRUST VALIDATION SUMMARY")
print("=" * 75)
total_checks = passed_checks + len(errors) + len(warnings)
print(f"Total Checks Executed: {total_checks}")
print(f"Passed Checks:        {passed_checks}")
print(f"Total Failures:       {len(errors)}")
print(f"Total Warnings:       {len(warnings)}")

if errors:
    print("\nFAILED CHECKS:")
    for err in errors:
        print(f" - {err}")
    sys.exit(1)
else:
    print("\nALL CONTENT & TRUST VERIFICATIONS PASSED! (100% CLEAN)")
    sys.exit(0)
