import json
from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
B = "http://127.0.0.1:9150"
OUT = "ux-pass/lookout/resync/shots/"
JS = """()=>{const q=s=>[...document.querySelectorAll(s)];
const r=e=>{const b=e.getBoundingClientRect();return [Math.round(b.width),Math.round(b.height)]};
const out={};
const P=document.getElementById('resync-panel');const pb=P.getBoundingClientRect();
out.panel=[pb.x,pb.y,pb.width,pb.height,getComputedStyle(P).backgroundColor,getComputedStyle(P).position];
out.h1inpanel=!!P.querySelector('h1');out.closeBtn=!!P.querySelector('[aria-label=Close]');
out.role=P.getAttribute('role');out.ariaModal=P.getAttribute('aria-modal');out.ariaLabel=P.getAttribute('aria-label');
out.scrollW=document.documentElement.scrollWidth;
out.targets=q('#resync-panel input, #resync-panel button, #resync-panel label').map(e=>[e.tagName+(e.type?':'+e.type:''),(e.textContent||e.name||'').trim().slice(0,28),...r(e)]);
out.fonts=q('#resync-panel legend, #resync-panel .rs-sub, #resync-panel .rs-est, #resync-panel .rs-note, #resync-panel .rs-label, #resync-panel .resync-hint, #resync-panel button').map(e=>[e.className||e.tagName,getComputedStyle(e).fontSize,getComputedStyle(e).color]);
out.disabled=q('#resync-panel button').map(b=>[b.textContent.trim(),b.disabled]);
out.order=[...P.querySelectorAll('.rs-form > *, .resync-hint')].map(e=>e.tagName+'.'+e.className);
out.liveRegion=!!P.querySelector('[aria-live],[role=status]');
out.signin=P.querySelector('[data-signin]')?.textContent.trim();
out.scroll=P.scrollHeight+'/'+P.clientHeight;
out.headerH=document.querySelector('header.shell').getBoundingClientRect().height;
return out}"""
STATES = """()=>{const f=document.querySelector('#resync-panel .rs-form');const s=f.querySelectorAll('.rs-step');
s[0].className='rs-step rs-done';s[0].querySelector('.rs-note').textContent='done';
s[1].className='rs-step rs-done';s[2].className='rs-step rs-running';s[2].querySelector('.rs-note').textContent='running';
s[3].className='rs-step rs-failed';s[3].querySelector('.rs-note').textContent='UAT session expired';
s[4].className='rs-step rs-needs_login';s[4].querySelector('.rs-note').textContent='needs login'}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w, h in ((1440, 900), (390, 844)):
        c = b.new_context(viewport={"width": w, "height": h})
        pg = c.new_page()
        pg.goto(B + "/perf-coach/index.html")
        pg.wait_for_timeout(400)
        pg.screenshot(path=f"{OUT}home-closed-{w}.png")
        pg.click("[data-resync-toggle]")
        pg.wait_for_timeout(300)
        pg.screenshot(path=f"{OUT}panel-{w}.png")
        print(w, json.dumps(pg.evaluate(JS)))
        pg.keyboard.press("Tab")
        print("active after click+tab:", pg.evaluate("document.activeElement.outerHTML.slice(0,90)"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(100)
        print("open after Esc:", pg.evaluate("document.getElementById('resync-panel').classList.contains('open')"))
        pg.evaluate("document.getElementById('resync-panel').scrollTop=9999")
        pg.wait_for_timeout(100)
        pg.screenshot(path=f"{OUT}panel-{w}-scrolled.png")
        pg.evaluate(STATES)
        pg.evaluate("document.getElementById('resync-panel').scrollTop=9999")
        pg.wait_for_timeout(100)
        pg.screenshot(path=f"{OUT}panel-{w}-states-sim.png")
        c.close()
    for w in (1440, 390):
        c = b.new_context(viewport={"width": w, "height": 900})
        pg = c.new_page()
        pg.goto("file:///Users/zeal-server/dev/lookout/.worktrees/ux-pass/docs/design/ui-v2/Resync.dc.html")
        pg.wait_for_timeout(1500)
        pg.screenshot(path=f"{OUT}mock-{w}.png", full_page=True)
        c.close()
    for w in (1440, 390):
        c = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=False)
        pg = c.new_page()
        pg.goto(B + "/resync.html")
        pg.wait_for_timeout(300)
        pg.screenshot(path=f"{OUT}nojs-page-{w}.png", full_page=True)
        pg.goto(B + "/perf-coach/index.html")
        pg.wait_for_timeout(300)
        pg.screenshot(path=f"{OUT}nojs-home-{w}.png")
        c.close()
    b.close()
