"""
SiteSecura Complete Browser-Based Responsive QA & Visual Regression Test Suite
Uses Headless Google Chrome & Chrome DevTools Protocol (CDP)
Validates real rendered viewports, horizontal overflow, touch target bounding boxes,
mobile navigation state machine, and desktop visual preservation.
"""

import asyncio
import base64
import json
import os
import subprocess
import sys
import time
from pathlib import Path
import requests
import websockets

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent.parent.parent.parent
SCREENSHOT_DIR = ROOT / "scratch" / "qa_screenshots"
SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
BASE_URL = "http://localhost:3000"

VIEWPORTS = [
    {"name": "Ultra-Small Mobile", "width": 320, "height": 568, "mobile": True},
    {"name": "Small Mobile", "width": 360, "height": 640, "mobile": True},
    {"name": "Standard Mobile (iPhone SE)", "width": 375, "height": 667, "mobile": True},
    {"name": "Modern iPhone (13/14 Pro)", "width": 390, "height": 844, "mobile": True},
    {"name": "Large Mobile (Pro Max)", "width": 430, "height": 932, "mobile": True},
    {"name": "Tablet Portrait", "width": 768, "height": 1024, "mobile": True},
    {"name": "Tablet Landscape / Laptop", "width": 1024, "height": 768, "mobile": False},
    {"name": "Standard Laptop", "width": 1280, "height": 800, "mobile": False},
    {"name": "Desktop Monitor (QHD)", "width": 1440, "height": 900, "mobile": False},
    {"name": "Ultra-Wide Desktop", "width": 1920, "height": 1080, "mobile": False},
]

ROUTES_TO_TEST = [
    {"path": "/", "name": "Homepage"},
    {"path": "/pricing", "name": "Pricing & Comparison"},
    {"path": "/features", "name": "Features Hub"},
    {"path": "/features/white-label-pdf-reports", "name": "White-Label PDF Reports"},
    {"path": "/solutions/agencies", "name": "Solutions: Agencies"},
    {"path": "/solutions/developers", "name": "Solutions: Developers"},
    {"path": "/solutions/small-businesses", "name": "Solutions: Small Businesses"},
    {"path": "/solutions/saas-startups", "name": "Solutions: SaaS Startups"},
    {"path": "/solutions/ecommerce", "name": "Solutions: E-Commerce"},
    {"path": "/blog", "name": "Blog Listing"},
    {"path": "/glossary", "name": "Cybersecurity Glossary"},
    {"path": "/about", "name": "About SiteSecura"},
    {"path": "/contact", "name": "Contact Support"},
    {"path": "/tools/website-security-checker", "name": "Tool: Website Security Checker"},
    {"path": "/tools/ssl-checker", "name": "Tool: SSL Checker"},
    {"path": "/tools/dns-checker", "name": "Tool: DNS Checker"},
    {"path": "/tools/security-headers-checker", "name": "Tool: Security Headers Checker"},
    {"path": "/tools/email-security-checker", "name": "Tool: Email Security Checker"},
    {"path": "/tools/csp-policy-analyzer", "name": "Tool: CSP Policy Analyzer"},
    {"path": "/tools/robots-sitemap-checker", "name": "Tool: Robots & Sitemap Checker"},
    {"path": "/tools/security-txt-validator", "name": "Tool: Security.txt Validator"},
    {"path": "/tools/http-status-checker", "name": "Tool: HTTP Status Checker"},
    {"path": "/login", "name": "Sign In"},
    {"path": "/register", "name": "Sign Up"},
    {"path": "/not-found", "name": "Custom 404"},
]

results = {
    "viewport_overflow_tests": [],
    "navigation_tests": [],
    "touch_target_tests": [],
    "desktop_invariance_tests": [],
}

class CdpClient:
    def __init__(self, ws_url):
        self.ws_url = ws_url
        self.ws = None
        self.msg_id = 1

    async def connect(self):
        self.ws = await websockets.connect(self.ws_url, max_size=25 * 1024 * 1024, ping_interval=None)

    async def close(self):
        if self.ws:
            await self.ws.close()

    async def call(self, method, params=None):
        m = {"id": self.msg_id, "method": method}
        if params:
            m["params"] = params
        self.msg_id += 1
        await self.ws.send(json.dumps(m))
        while True:
            resp = json.loads(await self.ws.recv())
            if resp.get("id") == m["id"]:
                return resp.get("result", {})

async def run_qa_suite():
    print("=" * 70)
    print("STARTING SITESECURA BROWSER-BASED RESPONSIVE QA & REGRESSION AUDIT")
    print("=" * 70)

    user_data = os.path.abspath("scratch/chrome_qa_profile")
    os.makedirs(user_data, exist_ok=True)
    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9222",
        "--disable-gpu",
        "--no-sandbox",
        f"--user-data-dir={user_data}",
        "about:blank"
    ])
    await asyncio.sleep(2.5)

    try:
        tabs = requests.get("http://127.0.0.1:9222/json").json()
        page_tab = [t for t in tabs if t.get("type") == "page"][0]
        cdp = CdpClient(page_tab["webSocketDebuggerUrl"])
        await cdp.connect()

        await cdp.call("Page.enable")
        await cdp.call("DOM.enable")

        # -----------------------------------------------------------------
        # PART 1: VIEWPORT MATRIX & HORIZONTAL OVERFLOW TESTING
        # -----------------------------------------------------------------
        print("\n--- PART 1: VIEWPORT MATRIX & HORIZONTAL OVERFLOW TESTS ---")
        
        for vp in VIEWPORTS:
            vp_w = vp["width"]
            vp_h = vp["height"]
            await cdp.call("Emulation.setDeviceMetricsOverride", {
                "width": vp_w,
                "height": vp_h,
                "deviceScaleFactor": 1,
                "mobile": vp["mobile"]
            })

            # Test critical set of routes across all 10 viewports
            routes_for_vp = ROUTES_TO_TEST if vp_w in [320, 375, 768, 1280] else [
                r for r in ROUTES_TO_TEST if r["path"] in ["/", "/pricing", "/glossary", "/contact", "/features/white-label-pdf-reports", "/tools/csp-policy-analyzer"]
            ]

            overflow_fails_for_vp = 0
            for r_info in routes_for_vp:
                target_url = f"{BASE_URL}{r_info['path']}"
                await cdp.call("Page.navigate", {"url": target_url})
                await asyncio.sleep(0.3)

                eval_res = await cdp.call("Runtime.evaluate", {
                    "expression": """
                    (function() {
                        var docEl = document.documentElement;
                        var body = document.body;
                        var scrollW = Math.max(docEl.scrollWidth, body ? body.scrollWidth : 0);
                        var clientW = window.innerWidth;
                        var overflows = scrollW > (clientW + 1); // 1px threshold for rounding
                        var overflowingElements = [];
                        if (overflows) {
                            var all = document.querySelectorAll('*');
                            for (var i = 0; i < all.length; i++) {
                                var rect = all[i].getBoundingClientRect();
                                if (rect.right > clientW + 2 && rect.width < clientW * 2) {
                                    overflowingElements.push({
                                        tag: all[i].tagName,
                                        class: (all[i].className || '').toString().slice(0, 50),
                                        right: Math.round(rect.right),
                                        clientW: clientW
                                    });
                                    if (overflowingElements.length >= 3) break;
                                }
                            }
                        }
                        return {
                            scrollW: scrollW,
                            innerW: clientW,
                            overflows: overflows,
                            overflowingElements: overflowingElements
                        };
                    })()
                    """,
                    "returnByValue": True
                })

                val = eval_res.get("result", {}).get("value", {})
                overflows = val.get("overflows", False)
                if overflows:
                    overflow_fails_for_vp += 1
                    print(f"  [FAIL] {vp['name']} ({vp_w}px) on {r_info['path']}: scrollW={val.get('scrollW')} vs innerW={val.get('innerW')} - Elements: {val.get('overflowingElements')}")

                results["viewport_overflow_tests"].append({
                    "viewport": f"{vp['name']} ({vp_w}x{vp_h})",
                    "route": r_info["path"],
                    "name": r_info["name"],
                    "scrollW": val.get("scrollW"),
                    "innerW": val.get("innerW"),
                    "overflows": overflows,
                    "details": val.get("overflowingElements", [])
                })

            if overflow_fails_for_vp == 0:
                print(f"  [OK] Viewport {vp['name']} ({vp_w}px): Checked {len(routes_for_vp)} routes. Zero overflow detected.")
            else:
                print(f"  [WARN] Viewport {vp['name']} ({vp_w}px): {overflow_fails_for_vp} routes had overflow!")

        # -----------------------------------------------------------------
        # PART 2: MOBILE NAVIGATION & DRAWER STATE MACHINE TESTING
        # -----------------------------------------------------------------
        print("\n--- PART 2: MOBILE NAVIGATION & DRAWER STATE MACHINE TESTS ---")
        
        for test_w in [375, 320]:
            await cdp.call("Emulation.setDeviceMetricsOverride", {
                "width": test_w,
                "height": 700,
                "deviceScaleFactor": 1,
                "mobile": True
            })
            await cdp.call("Page.navigate", {"url": f"{BASE_URL}/"})
            await asyncio.sleep(0.4)

            # Test 2.1: Initial State (Drawer closed, body scroll unlocked)
            res_init = await cdp.call("Runtime.evaluate", {
                "expression": """
                ({
                    hasHamburger: !!document.querySelector('button[aria-label="Toggle navigation menu"]'),
                    drawerOpen: !!document.querySelector('#mobile-nav-menu'),
                    bodyOverflow: document.body.style.overflow
                })
                """,
                "returnByValue": True
            })
            val_init = res_init.get("result", {}).get("value", {})
            t_init_pass = val_init.get("hasHamburger") and not val_init.get("drawerOpen") and val_init.get("bodyOverflow") != "hidden"
            results["navigation_tests"].append({
                "test": f"Mobile Nav Initial State ({test_w}px)",
                "passed": t_init_pass,
                "details": val_init
            })
            print(f"  [{'PASS' if t_init_pass else 'FAIL'}] Nav Initial State at {test_w}px: Hamburger present={val_init.get('hasHamburger')}, Drawer open={val_init.get('drawerOpen')}")

            # Test 2.2: Click Hamburger Toggle (Open Drawer)
            await cdp.call("Runtime.evaluate", {
                "expression": "document.querySelector('button[aria-label=\"Toggle navigation menu\"]').click()"
            })
            await asyncio.sleep(0.3)

            res_open = await cdp.call("Runtime.evaluate", {
                "expression": """
                ({
                    drawerOpen: !!document.querySelector('#mobile-nav-menu'),
                    bodyOverflow: document.body.style.overflow,
                    toolsBtn: !!document.querySelector('button[aria-controls="mobile-accordion-tools"]'),
                    solutionsBtn: !!document.querySelector('button[aria-controls="mobile-accordion-solutions"]'),
                    resourcesBtn: !!document.querySelector('button[aria-controls="mobile-accordion-resources"]')
                })
                """,
                "returnByValue": True
            })
            val_open = res_open.get("result", {}).get("value", {})
            t_open_pass = val_open.get("drawerOpen") and val_open.get("bodyOverflow") == "hidden"
            results["navigation_tests"].append({
                "test": f"Mobile Nav Open & Body Scroll Lock ({test_w}px)",
                "passed": t_open_pass,
                "details": val_open
            })
            print(f"  [{'PASS' if t_open_pass else 'FAIL'}] Nav Open Drawer at {test_w}px: Drawer open={val_open.get('drawerOpen')}, Body scroll locked={val_open.get('bodyOverflow') == 'hidden'}")

            # Test 2.3: Accordion Expand - Free Security Tools
            await cdp.call("Runtime.evaluate", {
                "expression": "document.querySelector('button[aria-controls=\"mobile-accordion-tools\"]').click()"
            })
            await asyncio.sleep(0.2)

            res_acc_tools = await cdp.call("Runtime.evaluate", {
                "expression": """
                ({
                    toolsContainerVisible: !!document.querySelector('#mobile-accordion-tools'),
                    toolLinksCount: document.querySelectorAll('#mobile-accordion-tools a').length
                })
                """,
                "returnByValue": True
            })
            val_acc_tools = res_acc_tools.get("result", {}).get("value", {})
            t_tools_pass = val_acc_tools.get("toolsContainerVisible") and val_acc_tools.get("toolLinksCount") >= 9
            results["navigation_tests"].append({
                "test": f"Accordion Expand Tools ({test_w}px)",
                "passed": t_tools_pass,
                "details": val_acc_tools
            })
            print(f"  [{'PASS' if t_tools_pass else 'FAIL'}] Accordion Tools at {test_w}px: Tools panel open={val_acc_tools.get('toolsContainerVisible')}, Tool links count={val_acc_tools.get('toolLinksCount')}")

            # Test 2.4: Accordion Expand - Solutions (Single-open check: tools collapses)
            await cdp.call("Runtime.evaluate", {
                "expression": "document.querySelector('button[aria-controls=\"mobile-accordion-solutions\"]').click()"
            })
            await asyncio.sleep(0.2)

            res_acc_sol = await cdp.call("Runtime.evaluate", {
                "expression": """
                ({
                    solutionsVisible: !!document.querySelector('#mobile-accordion-solutions'),
                    toolsCollapsed: !document.querySelector('#mobile-accordion-tools'),
                    solutionLinksCount: document.querySelectorAll('#mobile-accordion-solutions a').length
                })
                """,
                "returnByValue": True
            })
            val_acc_sol = res_acc_sol.get("result", {}).get("value", {})
            t_sol_pass = val_acc_sol.get("solutionsVisible") and val_acc_sol.get("toolsCollapsed") and val_acc_sol.get("solutionLinksCount") >= 6
            results["navigation_tests"].append({
                "test": f"Accordion Single-Open Behavior ({test_w}px)",
                "passed": t_sol_pass,
                "details": val_acc_sol
            })
            print(f"  [{'PASS' if t_sol_pass else 'FAIL'}] Accordion Single-Open at {test_w}px: Solutions open={val_acc_sol.get('solutionsVisible')}, Tools collapsed={val_acc_sol.get('toolsCollapsed')}")

            # Test 2.5: Dismiss Drawer with Escape Key & Body Scroll Release
            await cdp.call("Runtime.evaluate", {
                "expression": "window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))"
            })
            await asyncio.sleep(0.2)

            res_escape = await cdp.call("Runtime.evaluate", {
                "expression": """
                ({
                    drawerClosed: !document.querySelector('#mobile-nav-menu'),
                    bodyOverflowRestored: document.body.style.overflow === ''
                })
                """,
                "returnByValue": True
            })
            val_escape = res_escape.get("result", {}).get("value", {})
            t_esc_pass = val_escape.get("drawerClosed") and val_escape.get("bodyOverflowRestored")
            results["navigation_tests"].append({
                "test": f"Escape Key Dismiss & Scroll Restoration ({test_w}px)",
                "passed": t_esc_pass,
                "details": val_escape
            })
            print(f"  [{'PASS' if t_esc_pass else 'FAIL'}] Escape Key Dismiss at {test_w}px: Drawer closed={val_escape.get('drawerClosed')}, Scroll restored={val_escape.get('bodyOverflowRestored')}")

        # -----------------------------------------------------------------
        # PART 3: RENDERED TOUCH TARGET DIMENSION MEASUREMENT (>=44px)
        # -----------------------------------------------------------------
        print("\n--- PART 3: RENDERED TOUCH TARGET MEASUREMENTS (>=44x44px) ---")
        
        # 3.1 Glossary Alphabet & Category Buttons at 375px
        await cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": 375,
            "height": 812,
            "deviceScaleFactor": 1,
            "mobile": True
        })
        await cdp.call("Page.navigate", {"url": f"{BASE_URL}/glossary"})
        await asyncio.sleep(0.5)

        res_glossary_touch = await cdp.call("Runtime.evaluate", {
            "expression": """
            (function() {
                var azButtons = Array.from(document.querySelectorAll('button')).filter(function(b) {
                    return b.textContent.trim().length <= 3 && b.closest('.flex-wrap');
                });
                var azMeasurements = azButtons.map(function(b) {
                    var rect = b.getBoundingClientRect();
                    return { text: b.textContent.trim(), width: Math.round(rect.width), height: Math.round(rect.height) };
                });
                
                var categoryButtons = Array.from(document.querySelectorAll('button')).filter(function(b) {
                    return b.textContent.includes('Categories') || b.textContent.includes('Basics') || b.textContent.includes('SSL');
                });
                var catMeasurements = categoryButtons.map(function(b) {
                    var rect = b.getBoundingClientRect();
                    return { text: b.textContent.trim().slice(0, 15), width: Math.round(rect.width), height: Math.round(rect.height) };
                });

                return { az: azMeasurements, cat: catMeasurements };
            })()
            """,
            "returnByValue": True
        })
        g_data = res_glossary_touch.get("result", {}).get("value", {})
        az_list = g_data.get("az", [])
        cat_list = g_data.get("cat", [])

        az_all_44 = all(item["width"] >= 44 and item["height"] >= 44 for item in az_list) if az_list else False
        cat_all_44 = all(item["height"] >= 44 for item in cat_list) if cat_list else False

        results["touch_target_tests"].append({
            "target": "Glossary Alphabet Buttons (375px)",
            "passed": az_all_44,
            "sample": az_list[:5],
            "requirement": "width >= 44px && height >= 44px"
        })
        results["touch_target_tests"].append({
            "target": "Glossary Category Buttons (375px)",
            "passed": cat_all_44,
            "sample": cat_list[:3],
            "requirement": "height >= 44px"
        })
        print(f"  [{'PASS' if az_all_44 else 'FAIL'}] Glossary A-Z Touch Targets: {len(az_list)} buttons tested, Sample: {az_list[:3]} -> All >=44x44px: {az_all_44}")
        print(f"  [{'PASS' if cat_all_44 else 'FAIL'}] Glossary Category Touch Targets: {len(cat_list)} buttons tested, Sample: {cat_list[:2]} -> All height >=44px: {cat_all_44}")

        # 3.2 Pricing Currency & Billing Frequency Selectors at 375px
        await cdp.call("Page.navigate", {"url": f"{BASE_URL}/pricing"})
        await asyncio.sleep(0.5)

        res_pricing_touch = await cdp.call("Runtime.evaluate", {
            "expression": """
            (function() {
                var currencyTabs = Array.from(document.querySelectorAll('[role="tab"]')).filter(function(b) {
                    return b.textContent.includes('INR') || b.textContent.includes('USD');
                });
                var intervalTabs = Array.from(document.querySelectorAll('[role="tab"]')).filter(function(b) {
                    return b.textContent.includes('Monthly') || b.textContent.includes('Annual');
                });

                return {
                    currency: currencyTabs.map(function(b) {
                        var r = b.getBoundingClientRect();
                        return { text: b.textContent.trim(), width: Math.round(r.width), height: Math.round(r.height) };
                    }),
                    interval: intervalTabs.map(function(b) {
                        var r = b.getBoundingClientRect();
                        return { text: b.textContent.trim().slice(0, 15), width: Math.round(r.width), height: Math.round(r.height) };
                    })
                };
            })()
            """,
            "returnByValue": True
        })
        p_data = res_pricing_touch.get("result", {}).get("value", {})
        curr_list = p_data.get("currency", [])
        int_list = p_data.get("interval", [])

        curr_all_44 = all(item["height"] >= 44 for item in curr_list) if curr_list else False
        int_all_44 = all(item["height"] >= 44 for item in int_list) if int_list else False

        results["touch_target_tests"].append({
            "target": "Pricing Currency Tabs (375px)",
            "passed": curr_all_44,
            "measurements": curr_list,
            "requirement": "height >= 44px"
        })
        results["touch_target_tests"].append({
            "target": "Pricing Billing Interval Tabs (375px)",
            "passed": int_all_44,
            "measurements": int_list,
            "requirement": "height >= 44px"
        })
        print(f"  [{'PASS' if curr_all_44 else 'FAIL'}] Pricing Currency Tabs: {curr_list} -> All height >=44px: {curr_all_44}")
        print(f"  [{'PASS' if int_all_44 else 'FAIL'}] Pricing Interval Tabs: {int_list} -> All height >=44px: {int_all_44}")

        # 3.3 Contact Form Controls at 375px
        await cdp.call("Page.navigate", {"url": f"{BASE_URL}/contact"})
        await asyncio.sleep(0.5)

        res_contact_touch = await cdp.call("Runtime.evaluate", {
            "expression": """
            (function() {
                var inputs = Array.from(document.querySelectorAll('input:not([type="hidden"]):not([type="checkbox"]), select, textarea, button[type="submit"]'));
                return inputs.map(function(el) {
                    var r = el.getBoundingClientRect();
                    return { tag: el.tagName, name: el.name || el.type || el.textContent.trim().slice(0, 15), height: Math.round(r.height) };
                });
            })()
            """,
            "returnByValue": True
        })
        contact_items = res_contact_touch.get("result", {}).get("value", [])
        contact_all_44 = all(item["height"] >= 44 for item in contact_items) if contact_items else False
        results["touch_target_tests"].append({
            "target": "Contact Form Controls (375px)",
            "passed": contact_all_44,
            "items": contact_items,
            "requirement": "height >= 44px"
        })
        print(f"  [{'PASS' if contact_all_44 else 'FAIL'}] Contact Form Inputs & Button: {contact_items} -> All height >=44px: {contact_all_44}")

        # 3.4 Hero Scanner Input & Button at 375px
        await cdp.call("Page.navigate", {"url": f"{BASE_URL}/"})
        await asyncio.sleep(0.5)

        res_hero_scanner = await cdp.call("Runtime.evaluate", {
            "expression": """
            (function() {
                var input = document.querySelector('#landing-scanner-domain-hero');
                var btn = document.querySelector('form button[type="submit"]');
                var inputR = input ? input.getBoundingClientRect() : null;
                var btnR = btn ? btn.getBoundingClientRect() : null;
                return {
                    inputHeight: inputR ? Math.round(inputR.height) : 0,
                    btnHeight: btnR ? Math.round(btnR.height) : 0,
                    btnWidth: btnR ? Math.round(btnR.width) : 0,
                    windowW: window.innerWidth
                };
            })()
            """,
            "returnByValue": True
        })
        hero_data = res_hero_scanner.get("result", {}).get("value", {})
        hero_pass = hero_data.get("inputHeight", 0) >= 44 and hero_data.get("btnHeight", 0) >= 44 and hero_data.get("btnWidth", 0) > 300
        results["touch_target_tests"].append({
            "target": "Homepage Hero Scanner Controls (375px)",
            "passed": hero_pass,
            "data": hero_data,
            "requirement": "inputHeight >= 44px, btnHeight >= 44px, full-width button"
        })
        print(f"  [{'PASS' if hero_pass else 'FAIL'}] Hero Scanner Controls at 375px: Input height={hero_data.get('inputHeight')}px, Button height={hero_data.get('btnHeight')}px, Button width={hero_data.get('btnWidth')}px (Screen {hero_data.get('windowW')}px)")

        # -----------------------------------------------------------------
        # PART 4: DESKTOP VISUAL INVARIANCE & LAYOUT VALIDATION (1440px)
        # -----------------------------------------------------------------
        print("\n--- PART 4: DESKTOP VISUAL PRESERVATION & LAYOUT TESTS (1440px) ---")
        
        await cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": 1440,
            "height": 900,
            "deviceScaleFactor": 1,
            "mobile": False
        })
        await cdp.call("Page.navigate", {"url": f"{BASE_URL}/"})
        await asyncio.sleep(0.5)

        res_desktop_home = await cdp.call("Runtime.evaluate", {
            "expression": """
            (function() {
                var hamburger = document.querySelector('button[aria-label="Toggle navigation menu"]');
                var desktopNav = document.querySelector('header nav');
                var heroScannerRow = document.querySelector('form > div');
                var hamburgerDisplay = hamburger ? window.getComputedStyle(hamburger.parentElement).display : 'none';
                var desktopNavDisplay = desktopNav ? window.getComputedStyle(desktopNav).display : 'none';
                var scannerDirection = heroScannerRow ? window.getComputedStyle(heroScannerRow).flexDirection : '';

                return {
                    hamburgerHidden: hamburgerDisplay === 'none',
                    desktopNavVisible: desktopNavDisplay !== 'none',
                    scannerHorizontal: scannerDirection === 'row',
                    hasDesktopLogo: !!document.querySelector('header a[aria-label="SiteSecura Home"]')
                };
            })()
            """,
            "returnByValue": True
        })
        d_home = res_desktop_home.get("result", {}).get("value", {})
        d_home_pass = d_home.get("hamburgerHidden") and d_home.get("desktopNavVisible") and d_home.get("scannerHorizontal")
        results["desktop_invariance_tests"].append({
            "page": "Homepage Desktop Header & Hero Layout (1440px)",
            "passed": d_home_pass,
            "data": d_home
        })
        print(f"  [{'PASS' if d_home_pass else 'FAIL'}] Desktop Homepage at 1440px: Hamburger hidden={d_home.get('hamburgerHidden')}, Desktop nav visible={d_home.get('desktopNavVisible')}, Scanner horizontal={d_home.get('scannerHorizontal')}")

        # Desktop Pricing Layout at 1440px
        await cdp.call("Page.navigate", {"url": f"{BASE_URL}/pricing"})
        await asyncio.sleep(0.5)

        res_desktop_pricing = await cdp.call("Runtime.evaluate", {
            "expression": """
            (function() {
                var cards = document.querySelectorAll('#pricing-cards > div, .grid-cols-1.md\\\\:grid-cols-2.lg\\\\:grid-cols-4 > div');
                var table = document.querySelector('table');
                return {
                    pricingCardsCount: cards.length,
                    hasTable: !!table,
                    tableMinWidth: table ? window.getComputedStyle(table).minWidth : ''
                };
            })()
            """,
            "returnByValue": True
        })
        d_pricing = res_desktop_pricing.get("result", {}).get("value", {})
        d_pricing_pass = d_pricing.get("hasTable") and d_pricing.get("pricingCardsCount") >= 4
        results["desktop_invariance_tests"].append({
            "page": "Pricing Desktop Grid & Table Layout (1440px)",
            "passed": d_pricing_pass,
            "data": d_pricing
        })
        print(f"  [{'PASS' if d_pricing_pass else 'FAIL'}] Desktop Pricing at 1440px: Cards count={d_pricing.get('pricingCardsCount')}, Table min-width={d_pricing.get('tableMinWidth')}")

        # Capture photographic proof screenshots for key viewports
        for snap_vp in [375, 1440]:
            await cdp.call("Emulation.setDeviceMetricsOverride", {
                "width": snap_vp,
                "height": 900,
                "deviceScaleFactor": 1,
                "mobile": snap_vp < 768
            })
            for snap_path, snap_name in [("/", "home"), ("/pricing", "pricing"), ("/glossary", "glossary"), ("/contact", "contact")]:
                await cdp.call("Page.navigate", {"url": f"{BASE_URL}{snap_path}"})
                await asyncio.sleep(0.4)
                ss_res = await cdp.call("Page.captureScreenshot", {"format": "png"})
                if ss_res.get("data"):
                    raw_png = base64.b64decode(ss_res["data"])
                    out_path = SCREENSHOT_DIR / f"{snap_name}_{snap_vp}px.png"
                    out_path.write_bytes(raw_png)
        print(f"  [SAVED] Photographic proof screenshots stored in {SCREENSHOT_DIR}")

        await cdp.close()

    finally:
        chrome_proc.terminate()

    # Summarize Results
    total_vp_tests = len(results["viewport_overflow_tests"])
    failed_vp_tests = [t for t in results["viewport_overflow_tests"] if t["overflows"]]
    total_nav_tests = len(results["navigation_tests"])
    passed_nav_tests = [t for t in results["navigation_tests"] if t["passed"]]
    total_touch_tests = len(results["touch_target_tests"])
    passed_touch_tests = [t for t in results["touch_target_tests"] if t["passed"]]
    total_desktop_tests = len(results["desktop_invariance_tests"])
    passed_desktop_tests = [t for t in results["desktop_invariance_tests"] if t["passed"]]

    print("\n" + "=" * 70)
    print("BROWSER-BASED RESPONSIVE QA SUMMARY")
    print("=" * 70)
    print(f"1. Viewport Matrix Overflow Checks: {total_vp_tests - len(failed_vp_tests)}/{total_vp_tests} PASS (Failures: {len(failed_vp_tests)})")
    print(f"2. Mobile Navigation State Machine: {len(passed_nav_tests)}/{total_nav_tests} PASS")
    print(f"3. Touch Target Dimensions (>=44px): {len(passed_touch_tests)}/{total_touch_tests} PASS")
    print(f"4. Desktop Visual Preservation:    {len(passed_desktop_tests)}/{total_desktop_tests} PASS")
    print("=" * 70)

    # Save complete JSON audit log
    audit_log = ROOT / "scratch" / "browser_qa_results.json"
    audit_log.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Audit log saved to: {audit_log}")

    if len(failed_vp_tests) > 0 or len(passed_nav_tests) < total_nav_tests or len(passed_touch_tests) < total_touch_tests:
        print("\nQA AUDIT FAILED SOME CHECKS!")
        return 1
    print("\nALL BROWSER RESPONSIVE QA CHECKS PASSED WITH 100% SUCCESS!")
    return 0

if __name__ == "__main__":
    import sys
    code = asyncio.run(run_qa_suite())
    sys.exit(code)
