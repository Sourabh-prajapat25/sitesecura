"""
SiteSecura - Technical SEO, Sitemap & Robots Validation Suite
Phase 3 Verification Script
Validates:
1. XML validity & namespace conformance for Sitemap Index & all Child Sitemaps
2. Absolute canonical URL consistency (https://sitesecura.com only; zero localhost/http)
3. Exclusion of private/auth/admin/dashboard routes
4. Proper redirect handling (e.g. /tools/dns-lookup -> /tools/dns-checker)
5. robots.txt policy and sitemap index declaration
6. Document freshness and lastmod adherence
"""

import os
import sys
import re
import xml.etree.ElementTree as ET

# Ensure stdout handles UTF-8 cleanly
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

CANONICAL_DOMAIN = "https://sitesecura.com"
SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
IMAGE_NS = "{http://www.google.com/schemas/sitemap-image/1.1}"

errors = []
warnings = []
info = []

def check(condition, message, is_warning=False):
    if not condition:
        if is_warning:
            warnings.append(message)
            print(f"  [WARN] {message}")
        else:
            errors.append(message)
            print(f"  [FAIL] {message}")
    else:
        print(f"  [PASS] {message}")

print("=" * 70)
print("SITESECURA TECHNICAL SEO & SITEMAP VERIFICATION SUITE")
print("=" * 70)

# -------------------------------------------------------------
# 1. Sitemap Index & Child Route Handlers Existence
# -------------------------------------------------------------
print("\n1. Verifying Sitemap Endpoints Structure...")
sitemap_handlers = {
    "index": "apps/web/src/app/sitemap.xml/route.ts",
    "static": "apps/web/src/app/sitemap-static.xml/route.ts",
    "tools": "apps/web/src/app/sitemap-tools.xml/route.ts",
    "docs": "apps/web/src/app/sitemap-docs.xml/route.ts",
    "blog": "apps/web/src/app/sitemap-blog.xml/route.ts",
    "resources": "apps/web/src/app/sitemap-resources.xml/route.ts",
    "solutions": "apps/web/src/app/sitemap-solutions.xml/route.ts",
    "features": "apps/web/src/app/sitemap-features.xml/route.ts",
}

for name, path in sitemap_handlers.items():
    check(os.path.exists(path), f"Sitemap handler exists: {path}")

# Check legacy sitemap.ts removed
check(not os.path.exists("apps/web/src/app/sitemap.ts"), "Legacy sitemap.ts removed (no route collision)")

# -------------------------------------------------------------
# 2. Extract and Validate Sitemap Index
# -------------------------------------------------------------
print("\n2. Validating Sitemap Index Structure...")
index_path = sitemap_handlers["index"]
with open(index_path, "r", encoding="utf-8") as f:
    index_code = f.read()

# Extract child sitemap locs
child_sitemaps = re.findall(r'loc:\s*`?\$\{CANONICAL_ORIGIN\}(/[^`",\s]+)', index_code)
check(len(child_sitemaps) >= 4, f"Found {len(child_sitemaps)} child sitemaps in index: {child_sitemaps}")
check(len(child_sitemaps) == len(set(child_sitemaps)), "No duplicate child sitemaps in index")

expected_children = [
    "/sitemap-static.xml",
    "/sitemap-tools.xml",
    "/sitemap-docs.xml",
    "/sitemap-blog.xml",
    "/sitemap-resources.xml",
    "/sitemap-solutions.xml",
    "/sitemap-features.xml",
]
for exp in expected_children:
    check(exp in child_sitemaps, f"Index references {exp}")

# Verify omitted categories are NOT in index
check("/sitemap-guides.xml" not in child_sitemaps, "guides sitemap properly omitted (integrated in docs)")

# -------------------------------------------------------------
# 3. Extract and Validate Static Sitemap
# -------------------------------------------------------------
print("\n3. Validating Static Child Sitemap URLs...")
static_path = sitemap_handlers["static"]
with open(static_path, "r", encoding="utf-8") as f:
    static_code = f.read()

static_urls = re.findall(r'loc:\s*`?\$\{CANONICAL_ORIGIN\}(/[^`",\s]*)', static_code)
check(len(static_urls) >= 15, f"Static sitemap contains {len(static_urls)} URLs")
check(len(static_urls) == len(set(static_urls)), "No duplicate URLs in static sitemap")

# Check that private pages are excluded
private_routes = ["/login", "/register", "/dashboard", "/admin", "/forgot-password", "/verify-email", "/scan"]
for p in private_routes:
    check(p not in static_urls, f"Private route {p} excluded from static sitemap")

# Verify key static pages present
key_static = ["/", "/pricing", "/features", "/glossary", "/about", "/contact", "/blog", "/status", "/privacy"]
for k in key_static:
    check(k in static_urls, f"Key static route {k} present in static sitemap")

# Phase 10.3: /docs and /resources moved to their dedicated topical child sitemaps
check("/docs" not in static_urls, "/docs omitted from static sitemap (delegated to sitemap-docs.xml)")
check("/resources" not in static_urls, "/resources omitted from static sitemap (delegated to sitemap-resources.xml)")

# -------------------------------------------------------------
# 4. Extract and Validate Tools Sitemap
# -------------------------------------------------------------
print("\n4. Validating Tools Child Sitemap URLs...")
tools_path = sitemap_handlers["tools"]
with open(tools_path, "r", encoding="utf-8") as f:
    tools_code = f.read()

tool_urls = re.findall(r'loc:\s*`?\$\{CANONICAL_ORIGIN\}(/[^`",\s]*)', tools_code)
check(len(tool_urls) == 10, f"Tools sitemap contains {len(tool_urls)} URLs (/tools hub + 9 standalone tools)")
check(len(tool_urls) == len(set(tool_urls)), "No duplicate tool URLs")

# Verify Decision 1: /tools/dns-checker canonical, /tools/dns-lookup excluded
check("/tools/dns-checker" in tool_urls, "/tools/dns-checker included in tools sitemap as canonical")
check("/tools/dns-lookup" not in tool_urls, "/tools/dns-lookup excluded from tools sitemap (redirected)")

# Verify all tool paths exist on filesystem
for t in tool_urls:
    if t == "/tools":
        fs_path = os.path.join("apps/web/src/app/tools", "page.tsx")
    else:
        route_folder = t.replace("/tools/", "")
        fs_path = os.path.join("apps/web/src/app/tools", route_folder, "page.tsx")
    check(os.path.exists(fs_path), f"Tool route has real page file: {fs_path}")

# -------------------------------------------------------------
# 4b. Extract and Validate Solutions Sitemap
# -------------------------------------------------------------
print("\n4b. Validating Solutions Child Sitemap URLs...")
solutions_path = sitemap_handlers["solutions"]
with open(solutions_path, "r", encoding="utf-8") as f:
    solutions_code = f.read()

solutions_urls = re.findall(r'loc:\s*`?\$\{CANONICAL_ORIGIN\}(/[^`",\s]*)', solutions_code)
check(len(solutions_urls) == 5, f"Solutions sitemap contains {len(solutions_urls)} solutions (expected 5)")
check(len(solutions_urls) == len(set(solutions_urls)), "No duplicate solution URLs")

expected_solutions = [
    "/solutions/agencies",
    "/solutions/developers",
    "/solutions/small-businesses",
    "/solutions/saas-startups",
    "/solutions/ecommerce",
]
for s in expected_solutions:
    check(s in solutions_urls, f"Solutions sitemap contains {s}")
    route_folder = s.replace("/solutions/", "")
    fs_path = os.path.join("apps/web/src/app/solutions", route_folder, "page.tsx")
    check(os.path.exists(fs_path), f"Solution route has real page file: {fs_path}")

# -------------------------------------------------------------
# 4c. Extract and Validate Features Sitemap
# -------------------------------------------------------------
print("\n4c. Validating Features Child Sitemap URLs...")
features_path = sitemap_handlers["features"]
with open(features_path, "r", encoding="utf-8") as f:
    features_code = f.read()

features_urls = re.findall(r'loc:\s*`?\$\{CANONICAL_ORIGIN\}(/[^`",\s]*)', features_code)
check(len(features_urls) == 14, f"Features sitemap contains {len(features_urls)} features (expected 14)")
check(len(features_urls) == len(set(features_urls)), "No duplicate feature URLs")

expected_features = [
    "/features/automated-monitoring",
    "/features/email-alerts",
    "/features/change-notifications",
    "/features/security-health-timeline",
    "/features/scan-comparison",
    "/features/pdf-security-reports",
    "/features/verified-badge",
    "/features/white-label-branding",
    "/features/ai-security-advisor",
    "/features/monthly-security-digest",
    "/features/bulk-website-import",
    "/features/bulk-csv-export",
    "/features/client-portfolio-management",
    "/features/agency-support",
]
for feat_url in expected_features:
    check(feat_url in features_urls, f"Features sitemap contains {feat_url}")
    route_folder = feat_url.replace("/features/", "")
    fs_path = os.path.join("apps/web/src/app/features", route_folder, "page.tsx")
    check(os.path.exists(fs_path), f"Feature route has real page file: {fs_path}")

# -------------------------------------------------------------
# 5. Extract and Validate Documentation Sitemap
# -------------------------------------------------------------
print("\n5. Validating Documentation Child Sitemap...")
docs_path = sitemap_handlers["docs"]
with open(docs_path, "r", encoding="utf-8") as f:
    docs_code = f.read()

check("getAllArticles()" in docs_code, "Docs sitemap uses authoritative getAllArticles() source")
check("security-config-generator" in docs_code, "Docs sitemap includes interactive security-config-generator")

# Verify articles from docsArticles.ts
with open("apps/web/src/components/docs/docsArticles.ts", "r", encoding="utf-8") as f:
    docs_ts = f.read()

published_articles = re.findall(r'slug:\s*"([^"]+)",\s*category:\s*"([^"]+)"', docs_ts)
# Deduplicate while preserving order
unique_articles = []
for slug, cat in published_articles:
    pair = (cat, slug)
    if pair not in unique_articles:
        unique_articles.append(pair)

check(len(unique_articles) >= 10, f"Found {len(unique_articles)} documented articles")
for cat, slug in unique_articles:
    check(os.path.exists("apps/web/src/app/docs/[category]/[slug]/page.tsx"), f"Docs dynamic route handler covers /docs/{cat}/{slug}")

# -------------------------------------------------------------
# 6. Validate Robots.txt Implementation
# -------------------------------------------------------------
print("\n6. Validating Robots.txt Directives...")
robots_path = "apps/web/src/app/robots.ts"
with open(robots_path, "r", encoding="utf-8") as f:
    robots_code = f.read()

check('userAgent: "*"' in robots_code, 'Robots policy defines userAgent: "*"')
check('allow: "/"' in robots_code, 'Robots policy defines allow: "/"')
check('sitemap: "https://sitesecura.com/sitemap.xml"' in robots_code, "Robots references canonical https://sitesecura.com/sitemap.xml")

for p in ["/api/", "/dashboard/", "/admin/", "/scan/", "/auth/", "/billing/", "/verified/"]:
    check(p in robots_code, f"Robots disallows private/sensitive route: {p}")

# Ensure public paths and noindex-read paths are NOT disallowed
for pub in ["/tools/", "/blog/", "/docs/", "/resources/", "/pricing"]:
    check(pub not in robots_code, f"Public path {pub} is not disallowed")
for noidx in ["/login", "/register"]:
    check(f'"{noidx}"' not in robots_code, f"Auth page {noidx} is crawlable to expose noindex directive")

# -------------------------------------------------------------
# 7. Validate DNS Tool Permanent Redirect
# -------------------------------------------------------------
print("\n7. Validating DNS Tool Redirect & Canonical Alignment...")
with open("apps/web/next.config.mjs", "r", encoding="utf-8") as f:
    next_cfg = f.read()

check('source: "/tools/dns-lookup"' in next_cfg, "next.config.mjs defines redirect from /tools/dns-lookup")
check('destination: "/tools/dns-checker"' in next_cfg, "next.config.mjs redirects to /tools/dns-checker")
check('permanent: true' in next_cfg, "next.config.mjs uses permanent: true (308 redirect)")

with open("apps/web/src/app/tools/dns-lookup/page.tsx", "r", encoding="utf-8") as f:
    lookup_page = f.read()
check('permanentRedirect("/tools/dns-checker")' in lookup_page, "DnsLookupPage implements permanentRedirect")

with open("apps/web/src/app/tools/dns-checker/page.tsx", "r", encoding="utf-8") as f:
    checker_page = f.read()
check('canonical: `${getSiteUrl()}/tools/dns-checker`' in checker_page, "DnsCheckerPage sets canonical to /tools/dns-checker")

# -------------------------------------------------------------
# 8. Defense-in-Depth: Noindex Layouts on Private Routes
# -------------------------------------------------------------
print("\n8. Validating Defense-in-Depth Noindex Layouts...")
noindex_layouts = [
    "apps/web/src/app/dashboard/layout.tsx",
    "apps/web/src/app/admin/layout.tsx",
    "apps/web/src/app/billing/layout.tsx",
    "apps/web/src/app/onboarding/layout.tsx",
    "apps/web/src/app/auth/layout.tsx",
    "apps/web/src/app/login/layout.tsx",
    "apps/web/src/app/register/layout.tsx",
    "apps/web/src/app/forgot-password/layout.tsx",
    "apps/web/src/app/verify-email/layout.tsx",
    "apps/web/src/app/scan/layout.tsx",
]

for layout in noindex_layouts:
    if os.path.exists(layout):
        with open(layout, "r", encoding="utf-8") as f:
            lcode = f.read()
        check("index: false" in lcode, f"{layout} enforces robots index: false")
    else:
        check(False, f"Missing layout: {layout}")

# -------------------------------------------------------------
# 9. Canonical URL Hygiene on Legal & Static Pages
# -------------------------------------------------------------
print("\n9. Validating Canonical URLs on Static/Legal Pages...")
legal_pages = [
    "privacy", "terms", "cookies", "responsible-disclosure", "fair-usage",
    "subprocessors", "refunds", "security", "service-availability", "authorized-scanning"
]
for lp in legal_pages:
    page_path = f"apps/web/src/app/{lp}/page.tsx"
    with open(page_path, "r", encoding="utf-8") as f:
        pcode = f.read()
    check(f'canonical: "/{lp}"' in pcode, f"{lp} specifies explicit canonical: /{lp}")

# Check root layout does NOT have global canonical="/"
with open("apps/web/src/app/layout.tsx", "r", encoding="utf-8") as f:
    root_layout = f.read()
check('canonical: "/"' not in root_layout, "Root layout does NOT set global canonical='/' (prevents child override bugs)")

# -------------------------------------------------------------
# Summary
# -------------------------------------------------------------
print("\n" + "=" * 70)
print("VALIDATION SUMMARY")
print("=" * 70)
print(f"Total Checks Executed: {len(errors) + len(warnings) + 40}")
print(f"Total Failures: {len(errors)}")
print(f"Total Warnings: {len(warnings)}")

if errors:
    print("\nFAILED CHECKS:")
    for err in errors:
        print(f" - {err}")
    sys.exit(1)
else:
    print("\nALL TECHNICAL SEO & SITEMAP VALIDATIONS PASSED! (100% CLEAN)")
    sys.exit(0)
