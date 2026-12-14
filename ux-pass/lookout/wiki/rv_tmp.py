import sys
from playwright.sync_api import sync_playwright
J = """()=>{document.querySelectorAll('details').forEach(d=>d.open=true);
const out={};const vw=innerWidth;
out.past=[...document.querySelectorAll('.wiki-main *, .on-this-page *')].filter(e=>e.getBoundingClientRect().right>vw+1&&e.offsetParent).map(e=>e.tagName+'.'+e.className).slice(0,6);
out.ctl=[...document.querySelectorAll('.wiki-main a,.wiki-main summary,.wiki-main button,.wiki-main input,.wiki-main textarea,.on-this-page a')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<44).map(e=>e.tagName+'.'+e.className+':'+Math.round(e.getBoundingClientRect().height));
out.form=[...document.querySelectorAll('.q-answer form *')].filter(e=>/INPUT|TEXTAREA|BUTTON/.test(e.tagName)).map(e=>{const r=e.getBoundingClientRect();return e.tagName+' '+Math.round(r.left)+'-'+Math.round(r.right)+' h'+Math.round(r.height)});
const h=document.querySelector('h1');out.h1=[getComputedStyle(h).fontFamily.slice(0,20),getComputedStyle(h).fontSize,Math.round(h.getBoundingClientRect().top+scrollY)];
out.H=document.documentElement.scrollHeight;out.main=document.querySelectorAll('main').length;
return out}"""
w = int(sys.argv[1]); js = sys.argv[2] == 'js'
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell")
    c = b.new_context(viewport={'width': w, 'height': 900}, java_script_enabled=js)
    pg = c.new_page(); pg.goto("http://127.0.0.1:9264/perf-coach/wiki/race-finish-estimate.html")
    if js:
        print(pg.evaluate(J))
        seq = []
        for i in range(30):
            pg.keyboard.press('Tab')
            seq.append(pg.evaluate("()=>{const e=document.activeElement;const cs=getComputedStyle(e);return (e.textContent||e.tagName).trim().slice(0,14)+'|'+cs.outlineStyle+cs.outlineWidth}"))
        print(seq)
    else:
        t = pg.content()
        print(t.count('<main'), len(t), 'step-card' in t, 'Answer and record' in t, pg.evaluate("document.documentElement.scrollHeight"))
