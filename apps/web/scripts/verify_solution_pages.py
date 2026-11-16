#!/usr/bin/env python3
"""
SiteSecura - Solutions & White-Label Feature Verification Suite
Validates existence, SEO metadata, JSON-LD schemas, sitemap integration,
navigation links, and factual consistency across all 5 solution landing pages
and the dedicated White-Label PDF Reports feature page.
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
print("SITESECURA SOLUTIONS & WHITE-LABEL VERIFICATION SUITE")
print("=" * 75)

# ----------------------------------------------------------------------
# 1. Page Existence & File Architecture
# ----------------------------------------------------------------------
print("\n1. Verifying Route Files Existence...")

expected_pages = {
    "agencies": {
        "path": "apps/web/src/app/solutions/agencies/page.tsx",
        "canonical": "/solutions/agencies",
        "plan": "Agency",
        "price": "$99",
    },
    "developers": {
        "path": "apps/web/src/app/solutions/developers/page.tsx",
        "canonical": "/solutions/developers",
        "plan": "Pro",
        "price": "$49",
    },
    "small-businesses": {
        "path": "apps/web/src/app/solutions/small-businesses/page.tsx",
        "canonical": "/solutions/small-businesses",
        "plan": "Basic",
        "price": "$9",
    },
    "saas-startups": {
        "path": "apps/web/src/app/solutions/saas-startups/page.tsx",
        "canonical": "/solutions/saas-startups",
        "plan": "Pro",
        "price": "$49",
    },
    "ecommerce": {
        "path": "apps/web/src/app/solutions/ecommerce/page.tsx",
        "canonical": "/solutions/ecommerce",
        "plan": "Agency",
        "price": "$99",
    },
    "white-label-pdf-reports": {
        "path": "apps/web/src/app/features/white-label-pdf-reports/page.tsx",
        "canonical": "/features/white-label-pdf-reports",
        "plan": "Agency",
        "price": "$99",
    },
}

for name, meta in expected_pages.items():
    exists = os.path.exists(meta["path"])
    check(exists, f"Route page exists: {meta['path']}")

# Check shared component existence
check(
    os.path.exists("apps/web/src/components/solutions/SolutionSharedComponents.tsx"),
    "Shared solution components module exists (SolutionSharedComponents.tsx)",
)

# ----------------------------------------------------------------------
# 2. SEO Metadata, Canonical & JSON-LD Validation
# ----------------------------------------------------------------------
print("\n2. Validating SEO Metadata and JSON-LD Schemas...")

for name, meta in expected_pages.items():
    if not os.path.exists(meta["path"]):
        continue

    with open(meta["path"], "r", encoding="utf-8") as f:
        content = f.read()

    # Metadata checks
    check("generateMetadata" in content, f"[{name}] Exports generateMetadata function")
    check(f'canonical = `${{siteUrl}}{meta["canonical"]}`' in content or f'canonical = `${{siteUrl}}{meta["canonical"]}' in content, f"[{name}] Sets proper canonical URL")
    check("openGraph:" in content and "twitter:" in content, f"[{name}] Configures OpenGraph and Twitter cards")

    # Structured Data
    check("breadcrumbSchema" in content, f"[{name}] Defines BreadcrumbList JSON-LD schema")
    check("faqSchema" in content, f"[{name}] Defines FAQPage JSON-LD schema")
    check("<JsonLd data={breadcrumbSchema}" in content, f"[{name}] Injects BreadcrumbList JsonLd component")
    check("<JsonLd data={faqSchema}" in content, f"[{name}] Injects FAQPage JsonLd component")

    # Shared UI Components
    check("<SolutionBreadcrumb" in content, f"[{name}] Renders SolutionBreadcrumb UI")
    check("<SolutionHero" in content, f"[{name}] Renders SolutionHero UI with H1")
    check("<SolutionProblemSection" in content, f"[{name}] Renders SolutionProblemSection UI")
    check("<SolutionCapabilityGrid" in content, f"[{name}] Renders SolutionCapabilityGrid UI")
    check("<SolutionWorkflow" in content, f"[{name}] Renders SolutionWorkflow UI")
    check("<SolutionAudienceSection" in content, f"[{name}] Renders SolutionAudienceSection UI")
    check("<SolutionFaqAccordion" in content, f"[{name}] Renders SolutionFaqAccordion UI")
    check("<SolutionFinalCta" in content, f"[{name}] Renders SolutionFinalCta UI")

# ----------------------------------------------------------------------
# 3. Navigation & Footer Link Integrity
# ----------------------------------------------------------------------
print("\n3. Validating Navigation & Footer Links...")

navbar_path = "apps/web/src/components/Navbar.tsx"
with open(navbar_path, "r", encoding="utf-8") as f:
    navbar_content = f.read()

solutions_nav_links = [
    "/solutions/agencies",
    "/solutions/small-businesses",
    "/solutions/developers",
    "/solutions/saas-startups",
    "/solutions/ecommerce",
]
for link in solutions_nav_links:
    check(f'href: "{link}"' in navbar_content, f"Navbar links to {link}")

footer_path = "apps/web/src/components/Footer.tsx"
with open(footer_path, "r", encoding="utf-8") as f:
    footer_content = f.read()

for link in solutions_nav_links:
    check(f'href="{link}"' in footer_content, f"Footer links to {link}")

check(
    'href="/features/white-label-pdf-reports"' in footer_content,
    "Footer links 'White-Label PDF Reports' directly to /features/white-label-pdf-reports",
)
check(
    'href="/features/white-label-pdf-reports"' in open("apps/web/src/app/features/page.tsx", "r", encoding="utf-8").read(),
    "Features index page cross-links to /features/white-label-pdf-reports",
)

# ----------------------------------------------------------------------
# 4. Sitemap Architecture Validation
# ----------------------------------------------------------------------
print("\n4. Validating Sitemap Integration...")

sitemap_index_path = "apps/web/src/app/sitemap.xml/route.ts"
with open(sitemap_index_path, "r", encoding="utf-8") as f:
    index_xml_code = f.read()
check(
    "${CANONICAL_ORIGIN}/sitemap-solutions.xml" in index_xml_code,
    "Sitemap index (/sitemap.xml) includes /sitemap-solutions.xml",
)

sitemap_solutions_path = "apps/web/src/app/sitemap-solutions.xml/route.ts"
check(os.path.exists(sitemap_solutions_path), "Sitemap solutions handler exists (sitemap-solutions.xml/route.ts)")

with open(sitemap_solutions_path, "r", encoding="utf-8") as f:
    solutions_sitemap_code = f.read()

for link in solutions_nav_links:
    check(
        f"${{CANONICAL_ORIGIN}}{link}" in solutions_sitemap_code,
        f"/sitemap-solutions.xml lists {link}",
    )

sitemap_static_path = "apps/web/src/app/sitemap-static.xml/route.ts"
with open(sitemap_static_path, "r", encoding="utf-8") as f:
    static_sitemap_code = f.read()
check(
    "${CANONICAL_ORIGIN}/features/white-label-pdf-reports" in static_sitemap_code,
    "/sitemap-static.xml lists /features/white-label-pdf-reports",
)

# ----------------------------------------------------------------------
# 5. Factual Consistency & Content Integrity
# ----------------------------------------------------------------------
print("\n5. Validating Factual Accuracy & Technical Integrity...")

# Check developers page defensive notice
with open("apps/web/src/app/solutions/developers/page.tsx", "r", encoding="utf-8") as f:
    dev_content = f.read()
check(
    "Non-Destructive Perimeter Auditing vs. Penetration Testing" in dev_content,
    "Developers page includes clear non-destructive posture vs pentesting disclaimer",
)
check(
    "/tools/csp-policy-analyzer" in dev_content and "/tools/ssl-checker" in dev_content,
    "Developers page cross-links to developer tools (CSP analyzer, SSL checker)",
)

# Check ecommerce page disclaimer
with open("apps/web/src/app/solutions/ecommerce/page.tsx", "r", encoding="utf-8") as f:
    ecom_content = f.read()
check(
    "PCI-DSS" in ecom_content and "Compliance Notice" in ecom_content,
    "E-commerce page includes clear disclaimer regarding PCI-DSS and storefront posture",
)

# Check white-label features fidelity with pdf_service.py
with open("apps/web/src/app/features/white-label-pdf-reports/page.tsx", "r", encoding="utf-8") as f:
    wl_content = f.read()
check("logo" in wl_content.lower() and "color" in wl_content.lower(), "White-label page highlights custom logo & brand colors")
check("running header" in wl_content.lower() or "running headers" in wl_content.lower(), "White-label page mentions running headers")
check("custom footer" in wl_content.lower(), "White-label page highlights custom footer text")

# Pricing fidelity checks
check("$9" in open("apps/web/src/app/solutions/small-businesses/page.tsx", "r", encoding="utf-8").read(), "Small business highlights $9 Basic plan")
check("$49" in open("apps/web/src/app/solutions/saas-startups/page.tsx", "r", encoding="utf-8").read(), "SaaS startups highlights $49 Pro plan")
check("$99" in open("apps/web/src/app/solutions/agencies/page.tsx", "r", encoding="utf-8").read(), "Agencies page highlights $99 Agency plan")

# Check for no fabricated ratings or fake testimonials
for name, meta in expected_pages.items():
    with open(meta["path"], "r", encoding="utf-8") as f:
        c = f.read()
    check("5/5 stars" not in c and "5.0 out of 5" not in c, f"[{name}] No fake star ratings fabricated")
    check("testimonial" not in c.lower(), f"[{name}] No fabricated user testimonials")

# ----------------------------------------------------------------------
# 6. Phase 6 Product Claims, Scoring & Reserved Domains Audit
# ----------------------------------------------------------------------
print("\n6. Auditing Phase 6 Feature Claims, Scoring & Reserved Domains...")

# Letter grades check: ensure no letter grades (Grade A, Grade B+, etc.)
letter_grade_regex = re.compile(r'\b(Grade\s+[A-F]|GRADE\s+[A-F]|letter\s+grade)', re.IGNORECASE)
for name, meta in expected_pages.items():
    with open(meta["path"], "r", encoding="utf-8") as f:
        c = f.read()
    matches = letter_grade_regex.findall(c)
    check(
        len(matches) == 0,
        f"[{name}] No unsupported letter grades advertised (found: {matches})",
    )

# Disallowed non-reserved sample domains check
disallowed_sample_domains = [
    "pulsemetrics.io",
    "aurora-apparel.com",
    "acme-holdings.com",
    "acmedigital.com",
    "mytechclient.com",
    "localbakery.com",
    "boutiquehotel.com",
    "dentistclinic.com",
]
for name, meta in expected_pages.items():
    with open(meta["path"], "r", encoding="utf-8") as f:
        c = f.read()
    for domain in disallowed_sample_domains:
        check(
            domain not in c,
            f"[{name}] Does not contain unreserved domain '{domain}'",
        )

# Check agencies page does not claim non-existent client folders
with open("apps/web/src/app/solutions/agencies/page.tsx", "r", encoding="utf-8") as f:
    agencies_c = f.read()
check("FolderTree" not in agencies_c, "[agencies] FolderTree component not imported or advertised")
check("client folders" not in agencies_c.lower(), "[agencies] Does not claim unbuilt client folders feature")
check("portfolio dashboard" in agencies_c.lower(), "[agencies] Accurately describes multi-domain portfolio dashboard")

# Dual currency check across pricing callouts
check("₹7,999" in agencies_c and "$99" in agencies_c, "[agencies] Dual currency ($99 / ₹7,999) represented")
with open("apps/web/src/app/solutions/developers/page.tsx", "r", encoding="utf-8") as f:
    dev_c = f.read()
check("₹3,999" in dev_c and "$49" in dev_c, "[developers] Dual currency ($49 / ₹3,999) represented")
with open("apps/web/src/app/solutions/small-businesses/page.tsx", "r", encoding="utf-8") as f:
    sb_c = f.read()
check("₹799" in sb_c and "$9" in sb_c, "[small-businesses] Dual currency ($9 / ₹799) represented")
with open("apps/web/src/app/solutions/saas-startups/page.tsx", "r", encoding="utf-8") as f:
    saas_c = f.read()
check("₹3,999" in saas_c and "$49" in saas_c, "[saas-startups] Dual currency ($49 / ₹3,999) represented")

# ----------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------
print("\n" + "=" * 75)
print("SOLUTIONS & WHITE-LABEL VALIDATION SUMMARY")
print("=" * 75)
print(f"Total Checks Executed: {passed_checks + len(errors) + len(warnings)}")
print(f"Passed Checks:        {passed_checks}")
print(f"Total Failures:       {len(errors)}")
print(f"Total Warnings:       {len(warnings)}")

if errors:
    print("\nFAILED CHECKS:")
    for err in errors:
        print(f" - {err}")
    sys.exit(1)
else:
    print("\nALL SOLUTIONS & WHITE-LABEL VERIFICATIONS PASSED! (100% CLEAN)")
    sys.exit(0)
