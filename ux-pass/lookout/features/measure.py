"""Read-only measurement of the features page (no code changes)."""
import json
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
URL = "http://127.0.0.1:9150/perf-coach/features/index.html"
JS = """() => {
 const q=(s)=>[...document.querySelectorAll(s)];
 const r=(e)=>{const b=e.getBoundingClientRect();return [Math.round(b.width),Math.round(b.height)]};
 const vis=(e)=>{const b=e.getBoundingClientRect();return b.width>0&&b.height>0};
 const out={};
 out.scrollW=document.documentElement.scrollWidth; out.vw=innerWidth;
 const sel='.fp button, .fp a, .fp input, .fp select, .chip, header a, header button, header input, nav a, nav button';
 out.small=q(sel).filter(vis).map(e=>({t:e.tagName+'.'+e.className,txt:(e.innerText||e.value||e.getAttribute('aria-label')||'').slice(0,24),wh:r(e)})).filter(x=>x.wh[0]<44||x.wh[1]<44);
 out.totalInteractive=q(sel).filter(vis).length;
 const fs={};
 q('.fp *').filter(vis).forEach(e=>{
   if([...e.childNodes].some(n=>n.nodeType==3&&n.textContent.trim())){
     const s=getComputedStyle(e);const k=s.fontSize+' '+s.fontFamily.split(',')[0];fs[k]=(fs[k]||0)+1}});
 out.fontSizes=fs;
 const cs=(s)=>{const e=document.querySelector(s);if(!e)return null;const c=getComputedStyle(e);
   return {color:c.color,bg:c.backgroundColor,fs:c.fontSize,ff:c.fontFamily.split(',')[0],bw:c.borderTopWidth,bc:c.borderTopColor,br:c.borderTopLeftRadius,wh:r(e)}};
 for(const s of ['h1','.fp h2','.fp-lead','.fp-counts','.fp-note','.strip li','.chip','.chip.on','.fp-row .entry','.fp-row .badge','.detail.sel h3','.detail.sel .kind','.rq-actions button','.rq-actions input','.hint','.tile.off','.shot-cap','.fp-areahead','.next-area','.detail.sel .summary','.fp-all summary','.rq-h']) out[s]=cs(s);
 out.h=q('h1,h2,h3,h4,h5').filter(vis).map(e=>e.tagName+':'+e.innerText.trim().slice(0,30));
 out.counts={rows:q('.fp-row').length,details:q('.detail').length,visibleDetails:q('.detail').filter(vis).length,chips:q('.chip').length,areas:q('.fp-area').length,forms:q('.rq-actions form').length};
 out.chipTags=q('.chip').map(e=>e.tagName+' '+(e.getAttribute('href')||'')+' | '+e.className+' | '+e.innerText.trim());
 out.landmarks=q('main,nav,header,footer,aside,[role]').map(e=>e.tagName+(e.getAttribute('aria-label')?'['+e.getAttribute('aria-label')+']':''));
 out.inputsNoLabel=q('.fp input:not([type=hidden]),.fp select').filter(e=>!e.labels.length&&!e.getAttribute('aria-label')).map(e=>e.name||e.tagName);
 out.hasKeyHint=/J\\/K|C confirm/i.test(document.body.innerText);
 out.bodyFont=getComputedStyle(document.body).fontFamily;
 out.h1Font=getComputedStyle(document.querySelector('h1')).fontFamily;
 return out}"""
NOJS = """()=>({docH:document.documentElement.scrollHeight,sw:document.documentElement.scrollWidth,
 details:document.querySelectorAll('.detail').length,
 visibleDetails:[...document.querySelectorAll('.detail')].filter(e=>e.getBoundingClientRect().height>0).length,
 areas:document.querySelectorAll('.fp-area').length,
 visibleAreas:[...document.querySelectorAll('.fp-area')].filter(e=>e.getBoundingClientRect().height>0).length,
 rows:document.querySelectorAll('.fp-row').length})"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w, nojs in ((1440, False), (390, False), (1440, True)):
        ctx = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=not nojs)
        pg = ctx.new_page()
        pg.goto(URL, wait_until="load")
        if nojs:
            print("NOJS", w, pg.evaluate(NOJS))
            continue
        print("==", w)
        print(json.dumps(pg.evaluate(JS), indent=1))
    b.close()
