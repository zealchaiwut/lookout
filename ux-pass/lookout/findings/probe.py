"""Console errors, JS-off row state, contrast of real tokens. Read only."""
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
URL = "http://127.0.0.1:9150/perf-coach/findings/index.html"


def lum(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def cr(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


pairs = {
    "muted on white (detail, labels)": ("#4f5d75", "#ffffff"),
    "muted on paper": ("#4f5d75", "#f5f5f5"),
    "kind-doc": ("#2e5aa8", "#eef1f7"),
    "kind-bug": ("#a63a19", "#fbeee8"),
    "kind-contradiction": ("#6a3fa0", "#f3eefa"),
    "link on white": ("#2e5aa8", "#ffffff"),
    "accent on white (Review suggestions link)": ("#bf4520", "#ffffff"),
    "accent on tint-2": ("#bf4520", "#fdf6f3"),
    "accent on paper": ("#bf4520", "#f5f5f5"),
    "on-ink on ink (active chip, Confirm)": ("#ffffff", "#2d3142"),
    "badge new muted on paper": ("#4f5d75", "#f5f5f5"),
    "ok on ok-bg": ("#1f6b3d", "#e6f2ea"),
    "soft on white": ("#9a9aa4", "#ffffff"),
    "dark muted on dark paper-2": ("#9a9aa8", "#1e1e24"),
    "dark kind-doc": ("#8fb0e0", "#232b3a"),
}
for k, (a, b) in pairs.items():
    print(f"{cr(a, b):>6}  {k}")

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    ctx = b.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append("console." + m.type + ": " + m.text) if m.type in ("error", "warning") else None)
    pg.goto(URL, wait_until="load")
    pg.wait_for_timeout(500)
    print("ERRORS:", errs)
    print("collapsed rows:", pg.evaluate("document.querySelectorAll('.finding-row.is-collapsed').length"), "of", pg.evaluate("document.querySelectorAll('.finding-row').length"))
    print("showing text:", pg.evaluate("document.querySelector('[data-showing]').textContent"))
    print("rows w/ iframe sink:", pg.evaluate("!!document.querySelector('iframe[name=finding-sink]')"))
    # focus ring on chip and row buttons
    print("focus outline chip:", pg.evaluate("(()=>{const b=document.querySelector('.filter-chip');b.focus();const s=getComputedStyle(b);return [s.outlineStyle,s.outlineWidth,s.outlineColor,s.boxShadow]})()"))
    print("focus outline btn:", pg.evaluate("(()=>{const b=document.querySelector('.finding-row button');b.focus();const s=getComputedStyle(b);return [s.outlineStyle,s.outlineWidth,s.outlineColor,s.boxShadow]})()"))
    print("findings-page container css:", pg.evaluate("(()=>{const e=document.querySelector('.findings-page');const s=getComputedStyle(e);const m=getComputedStyle(document.querySelector('main'));return {w:s.width,max:s.maxWidth,mainMax:m.maxWidth,mainPad:m.padding,mainGrid:m.display, parent:e.parentElement.tagName+'.'+e.parentElement.className, parentW:e.parentElement.getBoundingClientRect().width, parentMax:getComputedStyle(e.parentElement).maxWidth}})()"))
    print("h1 count/outline:", pg.evaluate("[...document.querySelectorAll('h1')].map(h=>h.className+':'+h.textContent.trim()+':'+getComputedStyle(h).fontSize)"))
    print("h1 font sizes", pg.evaluate("getComputedStyle(document.querySelector('.page-title')).fontSize"))
    print("detail font", pg.evaluate("getComputedStyle(document.querySelector('.finding-detail')).fontSize"))
    print("link target sizes in row 1/2:", pg.evaluate("[...document.querySelectorAll('.finding-row:nth-of-type(2) .finding-more a')].map(a=>[a.textContent.trim(),Math.round(a.getBoundingClientRect().height),Math.round(a.getBoundingClientRect().width)])"))
    print("link underline:", pg.evaluate("getComputedStyle(document.querySelector('.finding-links a')).textDecorationLine"), pg.evaluate("getComputedStyle(document.querySelector('.finding-links a')).color"))
    print("badge:", pg.evaluate("(()=>{const s=getComputedStyle(document.querySelector('[data-status-badge]'));return [s.backgroundColor,s.color,s.fontSize]})()"))
    print("kind:", pg.evaluate("(()=>{const s=getComputedStyle(document.querySelector('.finding-row .kind'));return [s.borderRadius,s.fontFamily,s.fontSize]})()"))
    print("commit code font:", pg.evaluate("getComputedStyle(document.querySelector('.finding-commits code')).fontSize"))
    print("feature col cell is link?", pg.evaluate("document.querySelector('.finding-row .finding-head > span:nth-child(3)').innerHTML"))
    print("feature chips values:", pg.evaluate("[...document.querySelectorAll('[data-filter-feature] option')].map(o=>o.textContent)"))
    print("long-title row text:", pg.evaluate("[...document.querySelectorAll('.finding-row b')].filter(b=>b.textContent.length>70).slice(0,2).map(b=>b.textContent)"))
    print("contradiction rows:", pg.evaluate("[...document.querySelectorAll('.finding-row[data-kind^=Code]')].map(r=>r.querySelector('b').textContent+' | '+r.querySelector('.finding-detail').textContent+' | feat='+r.dataset.feature)"))
    print("verify blocks:", pg.evaluate("document.querySelectorAll('.verify').length"))
    print("wiki-notes details open?", pg.evaluate("document.querySelector('.findings-notes').open"), pg.evaluate("document.querySelector('.findings-notes').getBoundingClientRect().y"))
    # with JS toggling row 2 to see expansion
    ctx2 = b.new_context(viewport={"width": 1440, "height": 900}, java_script_enabled=False)
    p2 = ctx2.new_page()
    p2.goto(URL, wait_until="load")
    print("NOJS filters/chips clickable but inert:", p2.evaluate("document.querySelectorAll('.filter-chip').length"), "rows", p2.evaluate("document.querySelectorAll('.finding-row').length"), "doc h", p2.evaluate("document.documentElement.scrollHeight"))
    ctx3 = b.new_context(viewport={"width": 390, "height": 844}, java_script_enabled=True)
    p3 = ctx3.new_page()
    p3.goto(URL, wait_until="load")
    p3.wait_for_timeout(400)
    print("390 first row y (finding list start):", p3.evaluate("document.querySelector('.findings-table').getBoundingClientRect().y"), "h1 y", p3.evaluate("document.querySelector('h1').getBoundingClientRect().y"))
    print("390 kind column width/visible title col:", p3.evaluate("[...getComputedStyle(document.querySelector('.finding-head')).gridTemplateColumns.split(' ')]"))
    print("390 table visible width:", p3.evaluate("document.querySelector('.findings-table').clientWidth"))
    print("390 sidebar before h1:", p3.evaluate("document.querySelector('aside').getBoundingClientRect().bottom"))
    b.close()
