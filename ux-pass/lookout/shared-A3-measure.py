"""A3 measurement (read-only): .venv/bin/python ux-pass/lookout/shared-A3-measure.py BASE"""
import json, sys
from playwright.sync_api import sync_playwright
EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
base = sys.argv[1]
pages = json.load(open("ux-pass/lookout/pages.json"))
pages.pop("note"); pages["resync-page"] = "/resync.html"
JS = """() => {
 const q=(s)=>[...document.querySelectorAll(s)];
 const h1=q('h1'); const f=h1[0]; const cs=f?getComputedStyle(f):null;
 const crumb=document.querySelector('.crumb');
 const inner=document.querySelector('.inner');
 const kids=[...inner.children].map(e=>Math.round(e.getBoundingClientRect().width));
 const small=q('header a, header button, header summary, .sidebar a, .sidebar summary, .sidebar button, .shell-projects li a').filter(e=>{const b=e.getBoundingClientRect();return b.width>0&&b.height>0&&b.height<44}).length;
 const s=document.querySelector('.shell-search input');
 return {h1:h1.length, h1font:cs&&cs.fontFamily.split(',')[0], h1px:cs&&cs.fontSize, h1y:f?Math.round(f.getBoundingClientRect().top):null,
  crumb:crumb?crumb.innerText:null, crumbShown:crumb?crumb.getBoundingClientRect().height>0:false,
  maxChild:Math.max(...kids), contentW:Math.round(document.querySelector('.content').getBoundingClientRect().width),
  sw:document.documentElement.scrollWidth, vw:innerWidth, headerH:Math.round(document.querySelector('header.shell').getBoundingClientRect().height),
  small, ph:s?[s.placeholder, s.scrollWidth>s.clientWidth]:null, sbBrand:!!document.querySelector('.sidebar .brand'),
  stamp:(document.querySelector('.version-stamp')||{}).innerText, mains:q('main').length,
  codePx:(()=>{const c=document.querySelector('.inner code');return c?getComputedStyle(c).fontSize:null})()}}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (1440, 390):
        for nojs in (False, True):
            ctx = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=not nojs)
            for name, path in pages.items():
                pg = ctx.new_page(); pg.goto(base + path, wait_until="load"); pg.wait_for_timeout(300)
                print(w, "nojs" if nojs else "js", name, json.dumps(pg.evaluate(JS)))
                pg.close()
            ctx.close()
    b.close()
