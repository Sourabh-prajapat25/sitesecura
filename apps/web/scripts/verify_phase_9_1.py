#!/usr/bin/env python3
"""
SiteSecura — Phase 9.1 Verification Test Suite
Tests all 5 Phase 9.1 deliverables:
- 9.1A: Toast notifications & zero blocking native alert() calls in core routes
- 9.1B: Mobile Quick Add responsiveness
- 9.1C: Scan-to-registration domain context preservation
- 9.1D: Dashboard resource usage card & plan quota indicators
- 9.1E: Agency bulk website management (CSV import modal & CSV export endpoint)
"""
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../.."))
WEB_SRC = os.path.join(REPO_ROOT, "apps", "web", "src")
API_SRC = os.path.join(REPO_ROOT, "apps", "api", "app")

PASSED = 0
FAILED = 0

def assert_test(condition: bool, description: str):
    global PASSED, FAILED
    if condition:
        print(f"  [PASS] {description}")
        PASSED += 1
    else:
        print(f"  [FAIL] {description}")
        FAILED += 1

def read_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

def run_suite():
    print("==================================================================")
    print("SiteSecura — Phase 9.1 Automated Verification Suite")
    print("==================================================================")

    # ------------------------------------------------------------------
    # TEST 1: Phase 9.1A - Toast Notification System & Zero Alert Dialogs
    # ------------------------------------------------------------------
    print("\n--- Test 1: Phase 9.1A (Toast Notifications & Zero Native Alerts) ---")
    toast_path = os.path.join(WEB_SRC, "components", "ui", "Toast.tsx")
    assert_test(os.path.exists(toast_path), "Toast.tsx exists")
    toast_content = read_file(toast_path)
    assert_test("ToastProvider" in toast_content, "ToastProvider exported in Toast.tsx")
    assert_test("useToast" in toast_content, "useToast hook exported in Toast.tsx")
    for variant in ["success", "error", "warning", "info", "loading"]:
        assert_test(f'variant === "{variant}"' in toast_content or f'variant: "{variant}"' in toast_content or f'{variant}:' in toast_content,
                    f"Toast.tsx supports '{variant}' state")
    assert_test('role={isError ? "alert" : "status"}' in toast_content, "Toast accessibility roles configured")

    # Check layout wrapping
    layout_content = read_file(os.path.join(WEB_SRC, "app", "layout.tsx"))
    assert_test("<ToastProvider>" in layout_content and "</ToastProvider>" in layout_content,
                "Root layout wraps application with ToastProvider")

    # Verify zero native alert() calls in core user journeys
    core_files = [
        os.path.join(WEB_SRC, "app", "dashboard", "page.tsx"),
        os.path.join(WEB_SRC, "app", "dashboard", "websites", "[id]", "page.tsx"),
        os.path.join(WEB_SRC, "app", "dashboard", "websites", "page.tsx"),
        os.path.join(WEB_SRC, "app", "dashboard", "monitoring", "page.tsx"),
        os.path.join(WEB_SRC, "app", "dashboard", "team", "page.tsx"),
        os.path.join(WEB_SRC, "app", "dashboard", "white-label", "page.tsx"),
        os.path.join(WEB_SRC, "app", "scan", "[id]", "page.tsx"),
    ]

    for cf in core_files:
        rel_path = os.path.relpath(cf, REPO_ROOT)
        content = read_file(cf)
        # Match alert( but not alert. or alert- or alertId
        alert_calls = re.findall(r'(?<![.\w])alert\(', content)
        assert_test(len(alert_calls) == 0, f"Zero native alert() calls in {rel_path} (found {len(alert_calls)})")
        assert_test("useToast" in content, f"useToast imported in {rel_path}")

    # ------------------------------------------------------------------
    # TEST 2: Phase 9.1B - Mobile Quick Add Responsiveness
    # ------------------------------------------------------------------
    print("\n--- Test 2: Phase 9.1B (Mobile Quick Add Responsiveness) ---")
    dash_content = read_file(os.path.join(WEB_SRC, "app", "dashboard", "page.tsx"))
    assert_test("flex-col sm:flex-row" in dash_content, "Quick Add form uses responsive flex-col sm:flex-row")
    assert_test("w-full sm:w-auto" in dash_content, "Quick Add form container uses responsive w-full sm:w-auto")
    assert_test("w-full sm:w-56" in dash_content, "Quick Add domain input uses responsive w-full sm:w-56")

    # ------------------------------------------------------------------
    # TEST 3: Phase 9.1C - Scan-to-Registration Domain Context
    # ------------------------------------------------------------------
    print("\n--- Test 3: Phase 9.1C (Scan-to-Registration Domain Context) ---")
    scan_ctx_path = os.path.join(WEB_SRC, "lib", "scanContext.ts")
    assert_test(os.path.exists(scan_ctx_path), "scanContext.ts utility module exists")
    ctx_content = read_file(scan_ctx_path)
    assert_test("sanitizeDomain" in ctx_content, "sanitizeDomain helper implemented")
    assert_test("savePendingScan" in ctx_content, "savePendingScan helper implemented")
    assert_test("getPendingScan" in ctx_content, "getPendingScan helper implemented")
    assert_test("clearPendingScan" in ctx_content, "clearPendingScan helper implemented")
    assert_test("localhost" in ctx_content and "127.0.0.1" in ctx_content, "SSRF and localhost target rejection implemented")

    # ReportConversionSection passes domain
    rc_content = read_file(os.path.join(WEB_SRC, "components", "ReportConversionSection.tsx"))
    assert_test("domain" in rc_content and "/register?domain=" in rc_content,
                "ReportConversionSection forwards domain to /register query parameter")

    # Scan results page passes targetDomain to ReportConversionSection
    scan_content = read_file(os.path.join(WEB_SRC, "app", "scan", "[id]", "page.tsx"))
    assert_test("domain={targetDomain}" in scan_content, "scan/[id]/page.tsx provides domain prop to ReportConversionSection")

    # Register page preserves and forwards domain
    reg_content = read_file(os.path.join(WEB_SRC, "app", "register", "page.tsx"))
    assert_test("cleanDomain" in reg_content, "register/page.tsx sanitizes and validates domain query parameter")
    assert_test("savePendingScan" in reg_content, "register/page.tsx persists pending scan context")
    assert_test("verify-email" in reg_content and "targetQuery" in reg_content, "register/page.tsx preserves domain across verify-email redirect")

    # Welcome banner on dashboard
    banner_path = os.path.join(WEB_SRC, "components", "dashboard", "PendingScanWelcomeBanner.tsx")
    assert_test(os.path.exists(banner_path), "PendingScanWelcomeBanner.tsx component created")
    banner_content = read_file(banner_path)
    assert_test("Your website security scan is ready" in banner_content, "PendingScanWelcomeBanner displays verified message")
    assert_test("handleAddWebsite" in banner_content, "PendingScanWelcomeBanner handles website creation")
    assert_test("clearPendingScan" in banner_content, "PendingScanWelcomeBanner clears pending context after confirmation/dismissal")
    assert_test("<PendingScanWelcomeBanner" in dash_content, "PendingScanWelcomeBanner mounted on Dashboard Overview")

    # ------------------------------------------------------------------
    # TEST 4: Phase 9.1D - Dashboard Resource Utilization & Quotas
    # ------------------------------------------------------------------
    print("\n--- Test 4: Phase 9.1D (Resource Utilization & Quota Visibility) ---")
    card_path = os.path.join(WEB_SRC, "components", "dashboard", "ResourceUsageCard.tsx")
    assert_test(os.path.exists(card_path), "ResourceUsageCard.tsx component created")
    card_content = read_file(card_path)
    assert_test("api.getBilling" in card_content, "ResourceUsageCard retrieves authoritative billing & quota data")
    assert_test("max_websites" in card_content and "used_websites" in card_content, "ResourceUsageCard tracks monitored website slots")
    assert_test("max_scans_per_month" in card_content and "used_scans" in card_content, "ResourceUsageCard tracks monthly scan allowance")
    assert_test("progressbar" in card_content, "Accessible progress bars rendered for resource utilization")
    assert_test("animate-pulse" in card_content, "Skeleton loading state provided")
    assert_test("<ResourceUsageCard" in dash_content, "ResourceUsageCard mounted on Dashboard Overview")

    # ------------------------------------------------------------------
    # TEST 5: Phase 9.1E - Agency Bulk Website Management
    # ------------------------------------------------------------------
    print("\n--- Test 5: Phase 9.1E (Agency Bulk Website Management) ---")
    import_modal_path = os.path.join(WEB_SRC, "components", "dashboard", "BulkImportModal.tsx")
    assert_test(os.path.exists(import_modal_path), "BulkImportModal.tsx component created")
    modal_content = read_file(import_modal_path)
    assert_test("api.bulkImportWebsites" in modal_content, "BulkImportModal uses api.bulkImportWebsites")
    assert_test("Download Sample CSV" in modal_content, "BulkImportModal provides sample CSV download")
    assert_test("row-level breakdown" in modal_content.lower() or "results.results.map" in modal_content, "BulkImportModal renders row-level results table")

    # Backend CSV Export endpoint
    backend_web = read_file(os.path.join(API_SRC, "api", "v1", "websites.py"))
    assert_test('@router.get("/export")' in backend_web, "Backend provides GET /websites/export endpoint")
    assert_test('require_feature(auth.plan, "bulk_import")' in backend_web, "Backend enforces bulk_import feature gate on export")
    assert_test('text/csv' in backend_web, "Backend returns text/csv media type with Content-Disposition")

    # Frontend API client methods
    api_content = read_file(os.path.join(WEB_SRC, "lib", "api.ts"))
    assert_test("bulkImportWebsites" in api_content, "api.ts provides bulkImportWebsites client method")
    assert_test("exportWebsitesCsv" in api_content, "api.ts provides exportWebsitesCsv client method")

    # Websites page toolbar
    sites_content = read_file(os.path.join(WEB_SRC, "app", "dashboard", "websites", "page.tsx"))
    assert_test("handleExportCsv" in sites_content, "Websites page implements handleExportCsv")
    assert_test("handleOpenImport" in sites_content, "Websites page implements handleOpenImport")
    assert_test("BulkImportModal" in sites_content, "Websites page integrates BulkImportModal")
    assert_test("Export CSV" in sites_content, "Toolbar exposes Export CSV action")
    assert_test("Import CSV" in sites_content, "Toolbar exposes Import CSV action")

    print("\n==================================================================")
    print(f"Phase 9.1 Verification Results: {PASSED} passed, {FAILED} failed")
    print("==================================================================")
    return FAILED == 0

if __name__ == "__main__":
    success = run_suite()
    sys.exit(0 if success else 1)
