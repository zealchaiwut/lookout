from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
JS = """() => ['.ph-chip', '.ph-start', '.ph-card a', '.ph-rt', '.ph-feat', '.ph-sources', '.ph-cause'].map(s => { const c = getComputedStyle(document.querySelector(s)); return s + ' bg ' + c.backgroundColor + ' border ' + c.borderTopColor + ' color ' + c.color + ' radius ' + c.borderTopLeftRadius; })"""
with sync_playwright() as p:
    pg = p.chromium.launch(executable_path=EXE).new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:9266/perf-coach/index.html")
    print("\n".join(pg.evaluate(JS)))
