"""Measure targets/overflow. Usage: .venv/bin/python ux-pass/lookout/screens/measure.py BASE PATH [--nojs]"""
import sys
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
JS = """()=>{const out=[];
document.querySelectorAll('a,button,summary,input,select').forEach(e=>{const r=e.getBoundingClientRect();
 if(r.width&&r.height&&e.offsetParent!==null)out.push([e.tagName,(e.className||'').toString().slice(0,26),(e.textContent||'').trim().slice(0,26),Math.round(r.width),Math.round(r.height)])});
const h1=document.querySelector('h1');const pre=document.querySelector('pre');
return {sw:document.documentElement.scrollWidth,cw:document.documentElement.clientWidth,t:out,
 h1:getComputedStyle(h1).fontSize+' '+getComputedStyle(h1).fontFamily.slice(0,30),
 pre:pre?[pre.scrollWidth,pre.clientWidth]:null,cards:document.querySelectorAll('.sc-card').length,
 over:[...document.querySelectorAll('.inner *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>e.tagName+'.'+e.className).slice(0,8)}}"""
base, path = sys.argv[1], sys.argv[2]
nojs = "--nojs" in sys.argv
for w in (1440, 390):
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=EXE)
        ctx = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=not nojs)
        pg = ctx.new_page()
        pg.goto(base + path)
        pg.wait_for_timeout(500)
        d = pg.evaluate(JS)
        print(w, {k: v for k, v in d.items() if k != "t"})
        small = [t for t in d["t"] if t[4] < 44 or t[3] < 44]
        print(" targets", len(d["t"]), "under44", len(small))
        for t in small[:45]:
            print("  ", t)
        b.close()
