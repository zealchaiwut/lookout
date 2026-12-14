from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
J = """() => { const e = document.activeElement; const o = getComputedStyle(e); const r = e.querySelector && e.querySelector('rect');
return e.tagName + '.' + (e.getAttribute('class') || '') + ' ' + (e.textContent || '').trim().slice(0, 20) + ' | ' + o.outlineStyle + ' ' + o.outlineWidth + (r ? ' stroke ' + getComputedStyle(r).strokeWidth : ''); }"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto("http://127.0.0.1:9161/perf-coach/trace/activity-sync-and-reconcile.html")
    for i in range(34):
        pg.keyboard.press("Tab")
        print(i, pg.evaluate(J))
    pg.goto("http://127.0.0.1:9161/perf-coach/trace/index.html?q=duplicate+activity+after+sync")
    pg.wait_for_timeout(300)
    print("header h", pg.evaluate("document.querySelector('header').getBoundingClientRect().height"))
