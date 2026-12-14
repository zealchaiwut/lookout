"""Lists direct children of .inner with widths, per page (read-only)."""
import json
from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
pages = json.load(open("ux-pass/lookout/pages.json")); pages.pop("note")
JS = "() => [...document.querySelector('.inner').children].map(e => e.tagName + '.' + e.className + ':' + Math.round(e.getBoundingClientRect().width))"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    for n, u in pages.items():
        pg.goto("http://127.0.0.1:9251" + u)
        print(n, pg.evaluate(JS))
