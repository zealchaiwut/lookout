import sys
from playwright.sync_api import sync_playwright
w = int(sys.argv[1])
JS = """()=>{const r={sw:document.documentElement.scrollWidth,main:document.querySelectorAll('main').length,
over:[...document.querySelectorAll('.wiki-main *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).length};
r.ov=[...document.querySelectorAll('.wiki-main *')].filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,4).map(e=>e.tagName+'.'+e.className+Math.round(e.getBoundingClientRect().right)+e.parentElement.className+e.textContent.slice(0,15));r.sm2=[...document.querySelectorAll('.wiki-main a')].filter(e=>e.getBoundingClientRect().height<44).slice(0,3).map(e=>e.parentElement.tagName+e.textContent.slice(0,20));r.small=[...document.querySelectorAll('.wiki-main a, .wiki-main summary, .on-this-page a')].filter(e=>e.offsetParent&&e.getBoundingClientRect().height<44).map(e=>(e.className||e.tagName)+':'+Math.round(e.getBoundingClientRect().height)).reduce((a,k)=>{a[k]=(a[k]||0)+1;return a},{});
const t=document.querySelector('.settings-table');r.tbl=t&&[t.scrollWidth,t.parentElement.clientWidth];return r}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell")
    pg = b.new_page(viewport={'width': w, 'height': 900})
    pg.goto("http://127.0.0.1:9264/perf-coach/wiki/race-finish-estimate.html")
    print(pg.evaluate(JS))
