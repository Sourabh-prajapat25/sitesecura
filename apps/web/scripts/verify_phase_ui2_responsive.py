"""
Phase UI-2 Responsive, Accessibility, and UI Architecture Verification
Tests responsive ergonomics, touch targets, accessibility semantics, and layout bounds
across the Scanning View, Report Header Actions, and Guest Conversion Modal.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
WEB = Path(__file__).resolve().parent.parent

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

print("=== SITESECURA PHASE UI-2 RESPONSIVE & ACCESSIBILITY AUDIT ===\n")

# 1. Scanning View Architecture (Phase UI-2 & UI-2.1 Polish)
scanning_content = (WEB / "src" / "components" / "scan" / "ScanningView.tsx").read_text(encoding="utf-8")
print("1. Scanning View (Phase UI-2.1) Architecture & Responsive Layout:")
test("ScanningView max width bounded (max-w-2xl)", "max-w-2xl mx-auto" in scanning_content)
test("Mobile-first container padding (p-4 sm:p-7 md:p-9)", "p-4 sm:p-7 md:p-9" in scanning_content)
test("Domain overflow protection with break-all", "break-all" in scanning_content)
test("Honest indeterminate progress (no fake % numbers)", "indeterminate" in scanning_content and "100%" not in scanning_content[:scanning_content.find("style jsx")])
test("Visible numerical timer removed (no Clock icon or {elapsedSeconds}s)", "Clock" not in scanning_content and "{elapsedSeconds}s" not in scanning_content)
test("Live assessment indicator present (ASSESSMENT ACTIVE / IN QUEUE)", "ASSESSMENT ACTIVE" in scanning_content and "IN QUEUE" in scanning_content and "Updates automatically" in scanning_content)
test("Responsive scaled radar (w-28 h-28 sm:w-36 sm:h-36 md:w-40 md:h-40)", "w-28 h-28 sm:w-36 sm:h-36 md:w-40 md:h-40" in scanning_content)
test("Accessible progressbar ARIA semantics", 'role="progressbar"' in scanning_content and 'aria-label="Security assessment progress"' in scanning_content and 'aria-valuetext' in scanning_content)
test("Rotating educational insights with categories and pause support", "EDUCATIONAL_INSIGHTS" in scanning_content and "SSL / TLS" in scanning_content and "setIsPaused" in scanning_content)
test("Educational card aria-live polite semantics", 'aria-live="polite"' in scanning_content)
test("Long-scan advisory notification (> 25s)", "isLongScan" in scanning_content and "taking longer than usual" in scanning_content)
test("Reduced motion support (motion-safe prefixes)", "motion-safe:animate-spin" in scanning_content and "motion-safe:animate-ping" in scanning_content)
test("Return to scanner button has 44px min touch height", "Return to scanner" in scanning_content and "min-h-[44px]" in scanning_content)

# 2. Report Header & Action Alignment
report_content = (WEB / "src" / "app" / "scan" / "[id]" / "page.tsx").read_text(encoding="utf-8")
print("\n2. Report Header & Actions (Part B, C, D) Ergonomics:")
test("Horizontal desktop action group (flex flex-col sm:flex-row)", "flex flex-col sm:flex-row items-stretch sm:items-center gap-2.5 w-full lg:w-auto" in report_content)
test("Touch-friendly 44px min button height (min-h-[44px] h-11)", "min-h-[44px] h-11" in report_content)
test("Scan Again button has double-click protection (disabled={isScanningAgain", "disabled={isScanningAgain || downloadingPdf}" in report_content)
test("Download PDF button has concurrency protection (disabled={downloadingPdf", "disabled={downloadingPdf || isScanningAgain}" in report_content)
test("Target domain heading wrapped with break-all", '<span className="break-all">{targetDomain}</span>' in report_content)
test("Dashboard button present with high contrast", "bg-slate-900" in report_content and "Dashboard" in report_content)

# 3. Guest Conversion Modal Accessibility & Semantics
modal_content = (WEB / "src" / "components" / "scan" / "GuestConversionModal.tsx").read_text(encoding="utf-8")
print("\n3. Guest Conversion Modal (Part E & F) Semantics & A11y:")
test("Accessible dialog role attribute (role=\"dialog\")", 'role="dialog"' in modal_content)
test("Modal aria-modal set to true", 'aria-modal="true"' in modal_content)
test("Aria labeledby references modal title", 'aria-labelledby="guest-conversion-title"' in modal_content)
test("Aria describedby references description", 'aria-describedby="guest-conversion-description"' in modal_content)
test("Focus trapping implemented with Tab listener", 'e.key === "Tab"' in modal_content)
test("Escape key dismisses dialog", 'e.key === "Escape"' in modal_content)
test("Body scroll locked on modal open", 'document.body.style.overflow = "hidden"' in modal_content)
test("Touch-friendly full-width register button", "w-full inline-flex items-center justify-center" in modal_content and "py-3.5" in modal_content)
test("Safe return URL parameters passed (redirect, scan_id, domain)", "scan_id=" in modal_content and "redirect=" in modal_content)

# 4. Auth & Redirect Sanitization
login_content = (WEB / "src" / "app" / "login" / "page.tsx").read_text(encoding="utf-8")
register_content = (WEB / "src" / "app" / "register" / "page.tsx").read_text(encoding="utf-8")
print("\n4. Auth Flow Security & Return Navigation:")
test("Login page sanitizes redirect to prevent open redirects", "sanitizeRedirect" in login_content)
test("Register page sanitizes redirect to prevent open redirects", "sanitizeRedirect" in register_content)
test("Register page preserves scan context via savePendingScan", "savePendingScan" in register_content)

print(f"\n============================================================")
print(f"PHASE UI-2 RESPONSIVE AUDIT RESULTS: {passed} PASSED, {failed} FAILED")
print(f"============================================================")

if failed > 0:
    exit(1)
else:
    exit(0)
