"""
Responsive Design and Cross-Device Verification Script
Validates all responsive enhancements and touch target ergonomics across SiteSecura frontend components.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent
WEB = ROOT / "apps" / "web"

passed = 0
failed = 0

def test(name: str, condition: bool, details: str = ""):
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        print(f"  [FAIL] {name} - {details}")

print("=== SITESECURA RESPONSIVE DESIGN & TOUCH TARGET VERIFICATION ===\n")

# 1. Viewport & Global CSS
layout_content = (WEB / "src" / "app" / "layout.tsx").read_text(encoding="utf-8")
globals_css = (WEB / "src" / "app" / "globals.css").read_text(encoding="utf-8")

print("1. Viewport and Global Styles:")
test("Viewport width=device-width defined", 'width: "device-width"' in layout_content)
test("Viewport initialScale: 1 defined", "initialScale: 1" in layout_content)
test("-webkit-text-size-adjust: 100% defined", "-webkit-text-size-adjust: 100%" in globals_css)
test("-webkit-tap-highlight-color transparent defined", "-webkit-tap-highlight-color: transparent" in globals_css)
test("iOS Safari 16px input font safeguard (@media max-width: 640px)", "font-size: 16px !important" in globals_css)

# 2. Navbar Mobile Drawer & Accordion UX
navbar_content = (WEB / "src" / "components" / "Navbar.tsx").read_text(encoding="utf-8")
print("\n2. Navbar & Mobile Drawer UX:")
test("Mobile menu toggle has aria-label", 'aria-label="Toggle navigation menu"' in navbar_content)
test("Mobile accordion state implemented", "mobileAccordion" in navbar_content and "toggleMobileAccordion" in navbar_content)
test("Mobile accordion accessibility aria-expanded", 'aria-expanded={mobileAccordion ===' in navbar_content)
test("Mobile drawer body scroll lock implemented", 'document.body.style.overflow = "hidden"' in navbar_content)
test("Mobile drawer Escape key listener", 'e.key === "Escape"' in navbar_content)
test("All 9 security tools present in mobile drawer", all(
    tool_id in navbar_content for tool_id in [
        "/tools/website-security-checker",
        "/tools/ssl-checker",
        "/tools/dns-checker",
        "/tools/security-headers-checker",
        "/tools/email-security-checker",
        "/tools/csp-policy-analyzer",
        "/tools/robots-sitemap-checker",
        "/tools/security-txt-validator",
        "/tools/http-status-checker",
    ]
))
test("All 5 solutions + white-label reports in mobile drawer", all(
    sol_url in navbar_content for sol_url in [
        "/solutions/agencies",
        "/solutions/small-businesses",
        "/solutions/developers",
        "/solutions/saas-startups",
        "/solutions/ecommerce",
        "/features/white-label-pdf-reports",
    ]
))
test("Mobile touch targets min-h-[44px] implemented in Navbar", 'min-h-[44px]' in navbar_content)

# 3. Footer Tap Targets
footer_content = (WEB / "src" / "components" / "Footer.tsx").read_text(encoding="utf-8")
print("\n3. Footer Tap Targets:")
test("Footer link mobile touch padding (py-1.5 sm:py-1)", "py-1.5 sm:py-1" in footer_content)
test("CSP Policy Analyzer present in footer tools", "/tools/csp-policy-analyzer" in footer_content)

# 4. Homepage Hero Scanner
landing_scanner = (WEB / "src" / "components" / "home" / "LandingScanner.tsx").read_text(encoding="utf-8")
print("\n4. Homepage Hero Scanner:")
test("Scanner input has text-base (16px base font)", "text-base" in landing_scanner)
test("Scan button expands full width on mobile (w-full sm:w-auto)", "w-full sm:w-auto" in landing_scanner)

# 5. Pricing Comparison & Selectors
pricing_content = (WEB / "src" / "components" / "pricing" / "PricingContent.tsx").read_text(encoding="utf-8")
print("\n5. Pricing Page, Selectors & Table Containment:")
test("Pricing table horizontal scroll cue present", "Swipe to compare" in pricing_content)
test("Pricing table container has overflow-x-auto", "overflow-x-auto" in pricing_content)
test("Pricing currency selector has 44px mobile touch target (min-h-[44px])", "min-h-[44px]" in pricing_content)
test("Pricing billing interval selector has 44px mobile touch target", "min-h-[44px] px-5" in pricing_content)

# 6. Feature Page: White-Label PDF Reports
pdf_page = (WEB / "src" / "app" / "features" / "white-label-pdf-reports" / "page.tsx").read_text(encoding="utf-8")
print("\n6. White-Label PDF Reports Page:")
test("Preview categories grid uses grid-cols-1 sm:grid-cols-2", "grid-cols-1 sm:grid-cols-2" in pdf_page)

# 7. Glossary Alphabet Bar & Category Touch Targets
glossary_client = (WEB / "src" / "components" / "glossary" / "GlossaryClient.tsx").read_text(encoding="utf-8")
print("\n7. Glossary Touch Targets:")
test("Alphabet buttons have 44x44px mobile touch target (min-w-[44px] min-h-[44px])", "min-w-[44px] min-h-[44px]" in glossary_client)
test("Alphabet buttons preserve compact 34x34px on desktop (sm:min-w-[34px])", "sm:min-w-[34px]" in glossary_client)
test("Category filter buttons have min-h-[44px] mobile touch target", "min-h-[44px] sm:min-h-0" in glossary_client)

# 8. Contact Form Touch Targets
contact_page = (WEB / "src" / "app" / "contact" / "page.tsx").read_text(encoding="utf-8")
print("\n8. Contact Form Controls:")
test("Contact form inputs use min-h-[44px]", "min-h-[44px]" in contact_page)
test("Contact form inputs use text-base", "text-base" in contact_page)

# 9. Custom 404 Page:
not_found_page = (WEB / "src" / "app" / "not-found.tsx").read_text(encoding="utf-8")
print("\n9. Custom 404 Page:")
test("404 card grid uses grid-cols-1 sm:grid-cols-2 md:grid-cols-3", "grid-cols-1 sm:grid-cols-2 md:grid-cols-3" in not_found_page)

# 10. Public Security Tools Launcher
tool_launcher = (WEB / "src" / "components" / "tools" / "ToolScannerLauncher.tsx").read_text(encoding="utf-8")
print("\n10. Public Security Tools Launcher:")
test("Tool launcher input has text-base", "text-base" in tool_launcher)
test("Tool launcher button has w-full sm:w-auto", "w-full sm:w-auto" in tool_launcher)

# 11. Upgrade Modal & Razorpay Modal Touch Targets
modal_content = (WEB / "src" / "components" / "UpgradeModal.tsx").read_text(encoding="utf-8")
razorpay_modal = (WEB / "src" / "components" / "pricing" / "RazorpayCheckoutModal.tsx").read_text(encoding="utf-8")
print("\n11. Modal Viewport Safety & Touch Targets:")
test("Upgrade modal dialog has max-h-[calc(100vh-2rem)]", "max-h-[calc(100vh-2rem)]" in modal_content)
test("Upgrade modal dialog has overflow-y-auto", "overflow-y-auto" in modal_content)
test("Upgrade modal close button has 44x44px touch target (min-w-[44px] min-h-[44px])", "min-w-[44px] min-h-[44px]" in modal_content)
test("Upgrade modal secondary plan buttons have min-h-[44px]", "min-h-[44px]" in modal_content)
test("Razorpay modal action buttons have min-h-[44px]", "min-h-[44px]" in razorpay_modal)

print(f"\n==========================================")
print(f"TOTAL TESTS: {passed + failed}")
print(f"PASSED: {passed}")
print(f"FAILED: {failed}")
print(f"==========================================")

if failed > 0:
    sys.exit(1)
sys.exit(0)
