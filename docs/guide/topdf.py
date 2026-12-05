import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

source, target = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/chromium")
    page = browser.new_page()
    page.goto(source.as_uri())
    page.wait_for_load_state("load")
    page.pdf(path=str(target), format="A4", print_background=True, prefer_css_page_size=True)
    browser.close()
print(target, target.stat().st_size // 1024, "KB")
