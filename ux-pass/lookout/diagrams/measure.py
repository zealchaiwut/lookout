"""Read-only measurement of the diagrams index page. Usage: .venv/bin/python ux-pass/lookout/diagrams/measure.py"""
import json
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
URL = "http://127.0.0.1:9150/perf-coach/diagrams/index.html"
JS = """()=>{
const r=e=>{if(!e)return null;const b=e.getBoundingClientRect();const c=getComputedStyle(e);return {w:Math.round(b.width),h:Math.round(b.height),x:Math.round(b.x),fs:c.fontSize,ff:c.fontFamily.slice(0,30),color:c.color,bg:c.backgroundColor,fw:c.fontWeight}};
const q=s=>document.querySelector(s), qa=s=>[...document.querySelectorAll(s)];
return {
sw:document.documentElement.scrollWidth, vw:innerWidth, docH:document.documentElement.scrollHeight,
h1:r(q('h1')), lead:r(q('.dx-lead')), inner:r(q('main .inner')),
chips:qa('.dx-chips .chip').map(e=>({t:e.textContent,...r(e),pressed:e.getAttribute('aria-pressed')})),
build:qa('.dx-card form button').map(e=>({...r(e),disabled:e.disabled,needs:e.dataset.needsServer})),
cards:qa('.dx-card').map(e=>({t:e.querySelector('b').textContent,miss:e.classList.contains('dx-missing'),...r(e),thumbH:r(e.querySelector('.dx-thumb')).h,hasSvg:!!e.querySelector('svg')})),
kind:r(q('.dx-kind')), sum:r(q('.dx-sum')), reason:r(q('.dx-reason')), h2:qa('h2').map(e=>({t:e.textContent,...r(e)})),
grids:qa('.dx-grid').map(e=>({cols:getComputedStyle(e).gridTemplateColumns,w:Math.round(e.getBoundingClientRect().width)})),
shot:qa('.dx-shot').length, forms:qa('form').length,
shellLinks:qa('header.shell a').map(e=>({t:e.textContent.trim().slice(0,12),...r(e)})),
search:r(q('header.shell input')), resync:r(q('[data-resync-toggle]')),
sideTabs:qa('.ft-tabs button').map(e=>({t:e.textContent,...r(e)})),
sidebar:r(q('aside.sidebar')), stamp:r(q('.version-stamp')),
landmarks:{main:qa('main').length,nav:qa('nav').length,aside:qa('aside').length,header:qa('header').length},
heads:qa('h1,h2,h3').map(e=>e.tagName+':'+e.textContent.trim().slice(0,30)),
thumbSvg:qa('.dx-thumb svg').map(e=>{const b=e.getBoundingClientRect();return Math.round(b.width)+'x'+Math.round(b.height)}),
};}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (1440, 390):
        pg = b.new_page(viewport={"width": w, "height": 900})
        pg.goto(URL); pg.wait_for_timeout(400)
        print("=== width", w)
        print(json.dumps(pg.evaluate(JS)))
        pg.click("[data-dx-filter=feature]")
        print("feature filter: visible cards", pg.evaluate("[...document.querySelectorAll('.dx-card')].filter(e=>!e.hidden).length"),
              "hidden sections", pg.evaluate("[...document.querySelectorAll('.dx-section')].filter(e=>e.hidden).length"),
              "aria-pressed", pg.evaluate("document.querySelector('[data-dx-filter=feature]').getAttribute('aria-pressed')"))
        pg.click("[data-dx-filter=screen]")
        print("screen filter: visible cards", pg.evaluate("[...document.querySelectorAll('.dx-card')].filter(e=>!e.hidden).length"))
        pg.click("[data-dx-filter=system]")
        print("system filter: visible cards", pg.evaluate("[...document.querySelectorAll('.dx-card')].filter(e=>!e.hidden).length"))
        pg.goto(URL + "#screen-training-log-performance"); pg.wait_for_timeout(200)
        print("target", pg.evaluate("(()=>{const e=document.querySelector(':target');return e?[e.id,getComputedStyle(e).outlineStyle,getComputedStyle(e).borderStyle]:null})()"))
        pg.goto(URL)
        print("focus chip", pg.evaluate("(()=>{const e=document.querySelector('.dx-chips .chip');e.focus();const c=getComputedStyle(e);return c.outlineStyle+' '+c.outlineWidth})()"))
        print("focus card", pg.evaluate("(()=>{const e=document.querySelector('a.dx-card');e.focus();const c=getComputedStyle(e);return c.outlineStyle+' '+c.outlineWidth})()"))
        pg.close()
    b.close()
