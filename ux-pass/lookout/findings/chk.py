import sys
from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    pg = b.new_page(viewport={'width': 1440, 'height': 900})
    errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:9160/perf-coach/findings/index.html')
    print(errs, pg.evaluate("[document.querySelectorAll('.finding-row.is-collapsed').length, !!document.querySelector('iframe[name=finding-sink]'), document.querySelectorAll('h1').length, document.querySelector('.finding-actions .btn').getBoundingClientRect().height, document.querySelector('.finding-actions').getBoundingClientRect().right, innerWidth, document.querySelector('.findings-table').scrollWidth]"))
    pg.focus('.finding-row:nth-of-type(2) .finding-toggle')
    pg.keyboard.press('Enter')
    print(pg.evaluate("document.querySelectorAll('.finding-toggle[aria-expanded=true]').length"))
    pg.set_viewport_size({'width': 390, 'height': 800})
    print(pg.evaluate("document.documentElement.scrollWidth"))
