import json
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
URL = "http://127.0.0.1:9165/perf-coach/map/race-finish-estimate.html"
JS = """() => {
const r = e => { const b = e.getBoundingClientRect(); return [Math.round(b.width), Math.round(b.height)]; };
const o = {};
o.docW = document.documentElement.scrollWidth; o.docH = document.documentElement.scrollHeight;
o.h = [...document.querySelectorAll('h1,h2,h3')].map(e => e.tagName + ':' + e.textContent.trim().slice(0,40));
o.small = [...document.querySelectorAll('a,button,input,summary')].filter(e => e.offsetParent).map(e => (e.textContent||e.placeholder||'').trim().slice(0,24)+'|'+e.className.toString().slice(0,18)+'|'+r(e).join('x')).filter(s => parseInt(s.split('x').pop()) < 44);
o.canvas = [...document.querySelectorAll('.mp-diagram,.mp-canvas')].map(e => [e.className, e.scrollWidth, e.clientWidth, getComputedStyle(e).overflowX, e.getAttribute('tabindex'), e.getAttribute('aria-label')]);
o.sidebar = (()=>{const s=document.querySelector('aside.sidebar');return s? getComputedStyle(s).display : 'none-el'})();
o.switch = [...document.querySelectorAll('.mp-switch')].map(e => getComputedStyle(e).display);
o.details = [...document.querySelectorAll('details')].map(e => e.className + ':' + e.open);
o.boxes = document.querySelectorAll('.mp-box').length;
o.sub12 = [...document.querySelectorAll('body *')].filter(e => e.children.length == 0 && e.textContent.trim() && parseFloat(getComputedStyle(e).fontSize) < 11).map(e => e.textContent.trim().slice(0,20)+':'+getComputedStyle(e).fontSize);
o.bg = ['.mp-diagram','.mp-band','.mp-box','.mp-table','.mp-selected','.mp-also'].map(s => { const e=document.querySelector(s); return e? s+' '+getComputedStyle(e).backgroundColor+' '+getComputedStyle(e).borderColor : s+' none'});
o.link = (()=>{const e=document.querySelector('.mp-selected a, .mp-links a');return e?getComputedStyle(e).color:null})();
return o; }"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for js in (True, False):
        for w in (1440, 390):
            pg = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=js).new_page()
            pg.goto(URL)
            pg.wait_for_timeout(500)
            if js:
                print(w, "JS", json.dumps(pg.evaluate(JS), indent=1))
                seq = []
                for _ in range(14):
                    pg.keyboard.press("Tab")
                    seq.append(pg.evaluate("() => { const e = document.activeElement; const s = getComputedStyle(e); return e.tagName+':'+(e.textContent||'').trim().slice(0,18)+'|'+s.outlineStyle+' '+s.outlineWidth+' '+s.outlineColor; }"))
                print(seq)
            else:
                print(w, "NOJS", json.dumps(pg.evaluate(JS.replace("o.small","o.small0")) if False else {}))
            pg.screenshot(path=f"/Users/zeal-server/dev/lookout/.worktrees/ux-map/ux-pass/lookout/map/rv-{w}-{'js' if js else 'nojs'}.png", full_page=True)
    b.close()
