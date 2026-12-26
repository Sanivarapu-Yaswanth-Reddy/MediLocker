"""Screenshots of the demo app for the investigatory project report.

Needs the SQLite demo running on port 5001 (launch config "health-portfolio-demo") and Playwright
(uses the installed Microsoft Edge). Logs in with the fictional demo patient from seed_demo.py.

    python dev/report_screens.py <output folder>
"""
import os
import re
import sys

from playwright.sync_api import sync_playwright

OUT = sys.argv[1]
BASE = "http://localhost:5001"
HERE = os.path.dirname(os.path.abspath(__file__))
SEED = open(os.path.join(HERE, "..", "HealthPortfolio", "seed_demo.py"), encoding="utf-8").read()
DEMO_PASSWORD = re.search(r'DEMO_PASSWORD = "([^"]+)"', SEED).group(1)

PAGES = [  # (file name, path, full page?)
    ("02_today", "/dashboard", False),
    ("03_results", "/health", False),
    ("04_history", "/history?test_id=22", False),
    ("05_lab_report", "/health/lab-report", False),
    ("06_lifestyle", "/lifestyle", False),
    ("07_record", "/record", False),
    ("08_checkups", "/checkups", False),
    ("09_family", "/family", False),
    ("10_share", "/share", False),
    ("11_more", "/more", False),
]

os.makedirs(OUT, exist_ok=True)
with sync_playwright() as p:
    browser = p.chromium.launch(channel="msedge")
    page = browser.new_page(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, color_scheme="light")
    page.goto(BASE + "/login")
    page.screenshot(path=os.path.join(OUT, "01_login.png"))
    page.fill("input[name=username]", "demo_asha")
    page.fill("input[name=password]", DEMO_PASSWORD)
    page.click("button[type=submit]")
    page.wait_for_load_state("networkidle")
    for name, path, full in PAGES:
        page.goto(BASE + path)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(900)  # let the short entrance animations finish
        if name == "03_results":  # scroll to the list of saved results
            page.locator("table").first.evaluate("t => t.closest('section, .card, div').scrollIntoView({block: 'start'})")
            page.evaluate("window.scrollBy(0, -24)")
            page.wait_for_timeout(500)
        page.screenshot(path=os.path.join(OUT, name + ".png"), full_page=full)
        print(name, page.url)
    # a linked family member's record (version 6.1)
    page.goto(BASE + "/family")
    page.click("text=View record")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(900)
    page.screenshot(path=os.path.join(OUT, "09b_family_view.png"))
    print("09b_family_view", page.url)
    # suggested check-ups (Ravi's results have stayed off)
    ravi = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, color_scheme="light").new_page()
    ravi.goto(BASE + "/login")
    ravi.fill("input[name=username]", "demo_ravi")
    ravi.fill("input[name=password]", DEMO_PASSWORD)
    ravi.click("button[type=submit]")
    ravi.wait_for_load_state("networkidle")
    ravi.goto(BASE + "/checkups#suggested")
    ravi.wait_for_timeout(900)
    ravi.screenshot(path=os.path.join(OUT, "08b_suggested.png"))
    # phone view of Today
    phone = browser.new_page(viewport={"width": 390, "height": 800}, device_scale_factor=2, color_scheme="light")
    phone.context.add_cookies(page.context.cookies())
    phone.goto(BASE + "/dashboard")
    phone.wait_for_timeout(900)
    phone.screenshot(path=os.path.join(OUT, "12_phone_today.png"))
    browser.close()
