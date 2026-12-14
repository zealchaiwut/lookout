"""Read-only: touch target sizes and layout positions at 390 px."""
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
J = """()=>[...document.querySelectorAll('.fp a,.fp button,.fp input,.chip,header a,header button,header input,aside button,aside a,summary')]
 .filter(e=>{const b=e.getBoundingClientRect();return b.width>0})
 .map(e=>{const b=e.getBoundingClientRect();return (e.innerText||e.value||e.getAttribute('aria-label')||e.className||'').trim().slice(0,22)+' '+Math.round(b.width)+'x'+Math.round(b.height)})"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    pg = b.new_context(viewport={"width": 390, "height": 900}).new_page()
    pg.goto("http://127.0.0.1:9150/perf-coach/features/index.html")
    print("\n".join(pg.evaluate(J)))
    print(pg.evaluate("()=>[document.querySelector('.fp-cols').getBoundingClientRect().top+scrollY, document.querySelector('.detail.sel').getBoundingClientRect().top+scrollY, document.documentElement.scrollHeight, document.querySelector('.fp').getBoundingClientRect().top+scrollY]"))
    print(pg.evaluate("()=>document.fonts.check('16px Geist')+' '+document.fonts.check('16px Instrument Serif')"))
    print(pg.evaluate("()=>[...document.querySelectorAll('.detail.sel .rq-actions form')].map(f=>f.getBoundingClientRect().width|0)"))
    pg2 = b.new_context(viewport={"width": 1440, "height": 900}).new_page()
    pg2.goto("http://127.0.0.1:9150/perf-coach/features/index.html")
    print(pg2.evaluate("()=>[document.querySelector('.fp').getBoundingClientRect().width, document.querySelector('.fp-cols').getBoundingClientRect().width, document.querySelector('.fp-list').getBoundingClientRect().width, document.querySelector('.details').getBoundingClientRect().width, document.querySelector('main, .inner').getBoundingClientRect().width]"))
    print(pg2.evaluate("()=>document.querySelector('.inner')?getComputedStyle(document.querySelector('.inner')).maxWidth:'noinner'"))
    b.close()
