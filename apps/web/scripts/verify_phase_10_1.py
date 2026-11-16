import os
import re
import sys

REPO_ROOT = os.path.abspath(".")
WEB_SRC = os.path.join(REPO_ROOT, "apps", "web", "src")
APP_DIR = os.path.join(WEB_SRC, "app")

errors = []
passes = []

def check(condition, desc):
    if condition:
        passes.append(desc)
        print(f"  [PASS] {desc}")
    else:
        errors.append(desc)
        print(f"  [FAIL] {desc}")

print("=================================================================")
print("SITESECURA PHASE 10.1 COMPREHENSIVE VERIFICATION SUITE")
print("=================================================================")

# 1. Check /tools page
print("\n--- 1. Tools Directory Hub (/tools) ---")
tools_page = os.path.join(APP_DIR, "tools", "page.tsx")
check(os.path.exists(tools_page), "apps/web/src/app/tools/page.tsx exists")

if os.path.exists(tools_page):
    with open(tools_page, "r", encoding="utf-8") as f:
        t_content = f.read()
    check("Free Website Security Tools" in t_content, "Hero title is 'Free Website Security Tools'")
    check("canonical = `${siteUrl}/tools`" in t_content or "canonical: `${siteUrl}/tools`" in t_content, "Canonical declared for /tools")
    check("/tools/website-security-checker" in t_content, "Links to Website Security Checker")
    check("/tools/ssl-checker" in t_content, "Links to SSL Checker")
    check("/tools/dns-checker" in t_content, "Links to DNS Checker")
    check("/tools/security-headers-checker" in t_content, "Links to Security Headers Checker")
    check("/tools/email-security-checker" in t_content, "Links to Email Security Checker")
    check("/tools/csp-policy-analyzer" in t_content, "Links to CSP Policy Analyzer")
    check("/tools/robots-sitemap-checker" in t_content, "Links to Robots & Sitemap Checker")
    check("/tools/security-txt-validator" in t_content, "Links to security.txt Validator")
    check("/tools/http-status-checker" in t_content, "Links to HTTP Status Checker")
    check("ItemList" in t_content, "Includes ItemList structured data")
    check("BreadcrumbList" in t_content, "Includes BreadcrumbList structured data")

# 2. Check next.config.mjs Redirects
print("\n--- 2. next.config.mjs Redirect Rules ---")
next_config = os.path.join(REPO_ROOT, "apps", "web", "next.config.mjs")
with open(next_config, "r", encoding="utf-8") as f:
    config_txt = f.read()

# Extract redirect objects
redirect_matches = re.findall(r'\{\s*source:\s*["\']([^"\']+)["\'],\s*destination:\s*["\']([^"\']+)["\'],\s*permanent:\s*(true|false),?\s*\}', config_txt)
print(f"Total redirects configured in next.config.mjs: {len(redirect_matches)}")

redirect_dict = {}
for src, dst, perm in redirect_matches:
    redirect_dict[src] = (dst, perm == "true")
    print(f"  Redirect: {src} -> {dst} (permanent={perm})")

check("/scan-hero" in redirect_dict and redirect_dict["/scan-hero"][1] == True, "/scan-hero is permanent 308 redirect")
check("/tools/dns-lookup" in redirect_dict and redirect_dict["/tools/dns-lookup"][1] == True, "/tools/dns-lookup redirects permanently to /tools/dns-checker")
check("/features/white-label-pdf-reports" in redirect_dict and redirect_dict["/features/white-label-pdf-reports"][0] == "/features/white-label-branding", "white-label-pdf-reports redirects to white-label-branding")
check("/checker" in redirect_dict and redirect_dict["/checker"][0] == "/tools/website-security-checker", "/checker redirects to website-security-checker")
check("/scanner" in redirect_dict and redirect_dict["/scanner"][0] == "/tools/website-security-checker", "/scanner redirects to website-security-checker")
check("/tools/dns" in redirect_dict and redirect_dict["/tools/dns"][0] == "/tools/dns-checker", "/tools/dns redirects to dns-checker")
check("/tools/ssl" in redirect_dict and redirect_dict["/tools/ssl"][0] == "/tools/ssl-checker", "/tools/ssl redirects to ssl-checker")
check("/guides" in redirect_dict and redirect_dict["/guides"][0] == "/docs", "/guides redirects to /docs")
check("/guides/ssl-handshake" in redirect_dict and redirect_dict["/guides/ssl-handshake"][0] == "/docs/security-checks/ssl-tls-certificates", "/guides/ssl-handshake redirects to ssl doc")
check("/pricing.html" in redirect_dict and redirect_dict["/pricing.html"][0] == "/pricing", "/pricing.html redirects to /pricing")
check("/about-us" in redirect_dict and redirect_dict["/about-us"][0] == "/about", "/about-us redirects to /about")
check("/contact-us" in redirect_dict and redirect_dict["/contact-us"][0] == "/contact", "/contact-us redirects to /contact")

# Verify zero redirect chains or loops
chain_found = False
for src, (dst, _) in redirect_dict.items():
    clean_dst = dst.split("#")[0]
    if clean_dst in redirect_dict:
        print(f"  [ERROR] Chain detected: {src} -> {dst} which is also redirected to {redirect_dict[clean_dst][0]}")
        chain_found = True
check(not chain_found, "Zero redirect chains or loops detected")

# Check that /scan is not redirected
check("/scan" not in redirect_dict, "/scan is NOT redirected (preserves /scan/[id] integrity)")

# 3. Canonical & Metadata Integrity
print("\n--- 3. Canonical & Metadata Integrity ---")
root_layout = os.path.join(APP_DIR, "layout.tsx")
with open(root_layout, "r", encoding="utf-8") as f:
    layout_txt = f.read()
check('canonical: "/"' not in layout_txt and "canonical: '/'" not in layout_txt, "Root layout does NOT declare global canonical: '/'")

not_found_file = os.path.join(APP_DIR, "not-found.tsx")
with open(not_found_file, "r", encoding="utf-8") as f:
    nf_txt = f.read()
check("index: false" in nf_txt and "follow: true" in nf_txt, "not-found.tsx exports robots noindex, follow")
check('canonical: "/"' not in nf_txt and "canonical: '/'" not in nf_txt, "not-found.tsx does NOT point canonical to '/'")

# 4. XML Sitemap Verification
print("\n--- 4. XML Sitemaps Verification ---")
sm_tools = os.path.join(APP_DIR, "sitemap-tools.xml", "route.ts")
with open(sm_tools, "r", encoding="utf-8") as f:
    sm_tools_txt = f.read()
check("loc: `${CANONICAL_ORIGIN}/tools`" in sm_tools_txt, "sitemap-tools.xml includes /tools")

sm_static = os.path.join(APP_DIR, "sitemap-static.xml", "route.ts")
with open(sm_static, "r", encoding="utf-8") as f:
    sm_static_txt = f.read()
check("white-label-pdf-reports" not in sm_static_txt, "sitemap-static.xml excludes legacy white-label-pdf-reports")
check("loc: `${CANONICAL_ORIGIN}/glossary`" in sm_static_txt, "sitemap-static.xml includes /glossary")

sm_resources = os.path.join(APP_DIR, "sitemap-resources.xml", "route.ts")
with open(sm_resources, "r", encoding="utf-8") as f:
    sm_res_txt = f.read()
check("loc: `${CANONICAL_ORIGIN}/glossary`" not in sm_res_txt, "sitemap-resources.xml removes duplicate /glossary")

# 5. Content Quality Improvements
print("\n--- 5. Content Quality Enhancements ---")
docs_page = os.path.join(APP_DIR, "docs", "page.tsx")
with open(docs_page, "r", encoding="utf-8") as f:
    d_txt = f.read()
check("Getting Started with SiteSecura" in d_txt, "docs/page.tsx has Getting Started section")
check("How the SiteSecura Scanner Works" in d_txt, "docs/page.tsx has Scanner Architecture section")
check("Module 1: SSL/TLS Handshake Inspection" in d_txt, "docs/page.tsx details SSL module")
check("Module 2: Defensive HTTP Response Headers" in d_txt, "docs/page.tsx details headers module")
check("Module 3: DNS & Email Authentication" in d_txt or "Module 3: DNS &amp; Email Authentication" in d_txt, "docs/page.tsx details DNS/email module")
check("Deterministic Deduction Model" in d_txt or "Deterministic Scoring Model" in d_txt, "docs/page.tsx details scoring model")
check("/docs/getting-started/first-security-scan" in d_txt, "docs/page.tsx links to real getting started article")

resources_page = os.path.join(APP_DIR, "resources", "page.tsx")
with open(resources_page, "r", encoding="utf-8") as f:
    r_txt = f.read()
check("Structured Learning Paths" in r_txt, "resources/page.tsx has Structured Learning Paths section")
check("Web Transport & SSL/TLS Hardening" in r_txt, "resources/page.tsx details transport path")
check("Defensive Response Headers & Browser Policies" in r_txt, "resources/page.tsx details headers path")

status_page = os.path.join(APP_DIR, "status", "page.tsx")
with open(status_page, "r", encoding="utf-8") as f:
    s_txt = f.read()
check("99.98%" not in s_txt and "99.95%" not in s_txt, "status/page.tsx omits unverified uptime percentages")
check("What Service Status Means" in s_txt, "status/page.tsx explains What Service Status Means")
check("Incident Communication" in s_txt, "status/page.tsx explains Incident Communication")
check("Scheduled Maintenance" in s_txt, "status/page.tsx explains Scheduled Maintenance")
check("How to Report a Service Issue" in s_txt, "status/page.tsx explains How to Report a Service Issue")

# Final summary
print("\n=================================================================")
print(f"VERIFICATION RESULTS: {len(passes)} PASSED, {len(errors)} FAILED")
print("=================================================================")

if errors:
    print("\nFAILED CHECKS:")
    for err in errors:
        print(f"  - {err}")
    sys.exit(1)
else:
    print("\nALL PHASE 10.1 IMPLEMENTATION AND SEO CHECKS PASSED PERFECTLY!")
    sys.exit(0)
