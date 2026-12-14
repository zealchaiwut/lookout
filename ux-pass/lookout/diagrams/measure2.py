from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
U = "http://127.0.0.1:9150/perf-coach/diagrams/index.html"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.goto(U + "#screen-frontend-pages-training-log-html-performance"); pg.wait_for_timeout(300)
    print(pg.evaluate("(()=>{const e=document.querySelector(':target');const c=getComputedStyle(e);return [e.id,c.outlineStyle,c.outlineWidth,c.borderStyle]})()"))
    print(pg.evaluate("[...document.querySelectorAll('.dx-reason')].map(e=>e.textContent)"))
    print(pg.evaluate("[getComputedStyle(document.querySelector('.dx-chips .chip.on')).fontWeight, getComputedStyle(document.querySelector('.dx-chips .chip.on')).color, getComputedStyle(document.querySelector('.dx-card.dx-missing .chip')).cursor, getComputedStyle(document.querySelector('.shell')).position, document.querySelector('.dx-chips .chip.on').getAttribute('aria-pressed')]"))
    print(pg.evaluate("(()=>{const e=document.querySelector('.dx-card:not(.dx-missing)');e.focus();const c=getComputedStyle(e);return [c.outlineStyle,c.outlineColor,c.outlineWidth]})()"))
    print("scrollY after hash", pg.evaluate("scrollY"))
    pg.close()
    pg = b.new_page(viewport={"width": 390, "height": 900})
    pg.goto(U); pg.wait_for_timeout(300)
    print("phone: header height", pg.evaluate("document.querySelector('header.shell').getBoundingClientRect().height"), "sidebar h", pg.evaluate("document.querySelector('aside.sidebar').getBoundingClientRect().height"), "h1 y", pg.evaluate("document.querySelector('h1').getBoundingClientRect().y"), "first card y", pg.evaluate("document.querySelector('.dx-card').getBoundingClientRect().y"))
    print("phone: search w", pg.evaluate("document.querySelector('header.shell input').getBoundingClientRect().width"))
    b.close()
