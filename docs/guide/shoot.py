import sys
from playwright.sync_api import sync_playwright

BASE = "http://localhost:8510"
PAGES = ["overview", "camera", "time", "places", "findings", "quality"]


def page_height(page):
    return page.evaluate("Math.max(...[...document.querySelectorAll('section,div')].map(e => e.scrollHeight))")


def shoot(page, name, out):
    page.goto(f"{BASE}/" if name == "overview" else f"{BASE}/{name}", wait_until="domcontentloaded")
    page.wait_for_selector("h1", timeout=60000)
    page.wait_for_timeout(6000)
    height = min(page_height(page), 1700 if name == "places" else 6000)
    page.set_viewport_size({"width": 1600, "height": height})
    page.wait_for_timeout(4000)
    page.screenshot(path=f"{out}/{name}.png")
    errors = page.locator("[data-testid='stException']").count()
    print(name, height, "exceptions:", errors)


def main(out):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path="/usr/bin/chromium", args=["--use-gl=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1)
        for name in PAGES:
            page.set_viewport_size({"width": 1600, "height": 1000})
            shoot(page, name, out)
        browser.close()


main(sys.argv[1])
