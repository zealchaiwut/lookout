from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
JS = """() => {
const o = {};
const cs = (s) => { const e = document.querySelector(s); return e ? getComputedStyle(e) : null; };
const st = cs('.ph-strip'); o.strip = st && [st.display, st.gridTemplateColumns];
o.rt = [...document.querySelectorAll('.ph-rt')].map(e => { const r = e.getBoundingClientRect(); return [Math.round(r.x), Math.round(r.y), Math.round(r.width)]; });
o.arrow = cs('.ph-arrow') && cs('.ph-arrow').display;
o.h1 = [cs('h1').fontFamily.slice(0, 20), cs('h1').fontSize];
o.card = getComputedStyle(document.querySelector('.ph-card a')).backgroundColor;
o.small = [...document.querySelectorAll('.content a, .inner a')].filter(a => !a.closest('.sidebar')).map(a => { const r = a.getBoundingClientRect(); return [a.textContent.trim().slice(0, 25), Math.round(r.width), Math.round(r.height)]; }).filter(x => x[2] < 44 || x[1] < 44);
o.scrollW = document.documentElement.scrollWidth;
return o; }"""
FOCUS = """() => { const e = document.activeElement; const s = getComputedStyle(e);
return (e.textContent || e.placeholder || '').trim().slice(0, 18) + ' | ' + s.outlineStyle + ' ' + s.outlineWidth + ' ' + s.boxShadow.slice(0, 25); }"""
U = "http://127.0.0.1:9266/perf-coach/index.html"
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (1440, 390):
        for js in (True, False):
            pg = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=js).new_page()
            pg.goto(U); pg.wait_for_timeout(400)
            print(w, js, pg.evaluate(JS))
    pg = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
    pg.goto(U)
    for i in range(24):
        pg.keyboard.press("Tab")
        print(pg.evaluate(FOCUS))
