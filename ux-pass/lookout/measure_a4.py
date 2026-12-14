"""A4 helper: measure diagram scale / scroll containers on the three pages."""
import sys
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
B = "http://127.0.0.1:9251"
pages = ["/perf-coach/trace/race-finish-estimate.html", "/perf-coach/trace/plan-matching.html",
         "/perf-coach/diagrams/feature-race-finish-estimate.html", "/perf-coach/diagrams/feature-plan-matching.html",
         "/perf-coach/map/race-finish-estimate.html", "/perf-coach/map/plan-matching.html"]
JS = """()=>[...document.querySelectorAll('.trace-diagram svg,.dx-view svg,figure>svg,.mp-diagram .mp-canvas')].map(s=>{
const r=s.getBoundingClientRect();const vb=s.viewBox&&s.viewBox.baseVal;
const sc=vb&&vb.width?r.width/vb.width:1;const sp=s.parentElement;
const a=s.querySelector('a, .node-link');const ar=a?a.getBoundingClientRect():null;
return [Math.round(r.width),Math.round(r.height),sc.toFixed(2),sp.scrollWidth>sp.clientWidth+1?'scroll':'fit',sp.className||sp.tagName,getComputedStyle(sp).overflowX,ar?Math.round(ar.width)+'x'+Math.round(ar.height):'']})"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (390, 1440):
        pg = b.new_page(viewport={"width": w, "height": 900})
        for u in pages:
            pg.goto(B + u)
            print(w, u.split('/')[-2:], pg.evaluate(JS))
    b.close()
