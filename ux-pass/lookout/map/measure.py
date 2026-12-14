import json
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
JS = """() => {
const r = e => { const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; };
const out = {};
out.headings = [...document.querySelectorAll('h1,h2,h3')].map(e => [e.tagName, e.textContent.trim().slice(0, 40), getComputedStyle(e).fontSize, getComputedStyle(e).fontFamily.slice(0, 20)]);
out.docW = document.documentElement.scrollWidth;
out.small = [...document.querySelectorAll('a,button,input,summary')].filter(e => e.offsetParent).map(e => ({t: (e.textContent || e.placeholder || '').trim().slice(0, 28), c: e.className.toString().slice(0, 24), s: r(e)})).filter(o => o.s[1] < 44);
out.landmarks = [...document.querySelectorAll('main,nav,header,footer,aside,[role]')].map(e => e.tagName + '.' + e.className.toString().slice(0, 20) + '|' + (e.getAttribute('aria-label') || ''));
out.overflow = [...document.querySelectorAll('[class*=mp-],[class*=map]')].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => [e.className.toString().slice(0, 30), e.scrollWidth, e.clientWidth, getComputedStyle(e).overflowX]);
const sm = [...document.querySelectorAll('body *')].filter(e => e.children.length == 0 && e.textContent.trim() && parseFloat(getComputedStyle(e).fontSize) < 12).map(e => [e.textContent.trim().slice(0, 25), getComputedStyle(e).fontSize, getComputedStyle(e).color]);
out.sub12 = sm.slice(0, 25); out.sub12n = sm.length;
out.focal = [...document.querySelectorAll('[aria-current]')].map(e => e.className.toString() + '|' + e.tagName + '|' + e.textContent.trim().slice(0, 20));
out.edgesSvg = [...document.querySelectorAll('svg')].map(e => [e.getAttribute('class'), e.getAttribute('role'), e.getAttribute('aria-label'), e.getAttribute('aria-hidden')]);
out.links = document.querySelectorAll('main a, .mp a').length;
return out; }"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (1440, 390):
        pg = b.new_context(viewport={"width": w, "height": 900}).new_page()
        pg.goto("http://127.0.0.1:9150/perf-coach/map/race-finish-estimate.html")
        pg.wait_for_timeout(500)
        print(w, json.dumps(pg.evaluate(JS), indent=1))
        for _ in range(3):
            pg.keyboard.press("Tab")
        print("focus", pg.evaluate("() => { const e = document.activeElement; const s = getComputedStyle(e); return [e.tagName, e.textContent.trim().slice(0, 20), s.outlineStyle, s.outlineWidth, s.boxShadow.slice(0, 40)]; }"))
    b.close()
