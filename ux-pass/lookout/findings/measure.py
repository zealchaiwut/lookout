"""Read-only DOM measurements for the findings page. Run: .venv/bin/python -I ux-pass/lookout/findings/measure.py"""
import json
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
URL = "http://127.0.0.1:9150/perf-coach/findings/index.html"
JS = r"""
() => {
  const r = e => { if(!e) return null; const b = e.getBoundingClientRect(); return {x:Math.round(b.x),y:Math.round(b.y),w:Math.round(b.width),h:Math.round(b.height)}; };
  const q = s => document.querySelector(s);
  const all = s => [...document.querySelectorAll(s)];
  const vis = e => { const b=e.getBoundingClientRect(); return b.width>0&&b.height>0; };
  const out = {};
  out.viewport = innerWidth;
  out.docScrollW = document.documentElement.scrollWidth;
  out.main = r(q('main')); out.page = r(q('.findings-page'));
  out.table = r(q('.findings-table')); out.tableScroll = q('.findings-table') && [q('.findings-table').scrollWidth, q('.findings-table').clientWidth];
  const row = q('.finding-row'); out.row = r(row);
  const head = row && row.querySelector('.finding-head');
  out.headCols = head && getComputedStyle(head).gridTemplateColumns;
  out.headBox = r(head);
  out.rows = all('.finding-row').length;
  out.rowsVisible = all('.finding-row').filter(e=>!e.hidden && vis(e)).length;
  out.rowStatus = {};
  all('.finding-row').forEach(e=>{const s=e.dataset.status; out.rowStatus[s]=(out.rowStatus[s]||0)+1;});
  out.kinds = {}; all('.finding-row').forEach(e=>{const s=e.dataset.kind; out.kinds[s]=(out.kinds[s]||0)+1;});
  out.features = {}; all('.finding-row').forEach(e=>{const s=e.dataset.feature; out.features[s]=(out.features[s]||0)+1;});
  out.firstActions = r(row.querySelector('.finding-actions'));
  out.confirmBtn = r(row.querySelector('button.btn-primary'));
  out.dismissBtn = r(row.querySelector('button.btn-secondary'));
  out.confirmBtnVisibleInTable = (()=>{const t=q('.findings-table').getBoundingClientRect(); const b=row.querySelector('button.btn-primary').getBoundingClientRect(); return b.right<=t.right;})();
  out.chips = all('.filter-chip').map(e=>({t:e.textContent.trim(),h:Math.round(e.getBoundingClientRect().height),w:Math.round(e.getBoundingClientRect().width),active:e.classList.contains('filter-chip--active'),tag:e.tagName,pressed:e.getAttribute('aria-pressed')}));
  out.select = r(q('[data-filter-feature]'));
  out.selectLabelFor = q('.findings-feature') && q('.findings-feature').tagName;
  out.buttons = all('.finding-row button').slice(0,2).map(e=>({t:e.textContent.trim(),h:e.getBoundingClientRect().height,w:e.getBoundingClientRect().width,minH:getComputedStyle(e).minHeight}));
  out.smallTargets = all('a,button,select,input,summary').filter(e=>vis(e)).map(e=>{const b=e.getBoundingClientRect();return {tag:e.tagName,t:(e.textContent||e.name||'').trim().slice(0,30),cls:e.className&&e.className.toString().slice(0,30),w:Math.round(b.width),h:Math.round(b.height)}}).filter(o=>o.h<44||o.w<44);
  out.h1 = all('h1').map(e=>e.textContent.trim()); out.h2 = all('h2').map(e=>e.textContent.trim().slice(0,40)); out.h3 = all('h3').map(e=>e.textContent.trim().slice(0,40));
  out.fonts = [...new Set(all('.findings-page *').map(e=>getComputedStyle(e).fontFamily.split(',')[0]))];
  out.title = document.title;
  out.landmarks = all('main,nav,header,footer,aside,[role]').map(e=>e.tagName+(e.getAttribute('role')?'['+e.getAttribute('role')+']':'')+(e.getAttribute('aria-label')?'('+e.getAttribute('aria-label')+')':''));
  out.rowHead = row.querySelector('.finding-head').getAttribute('role')+'|tabindex='+row.querySelector('.finding-head').getAttribute('tabindex')+'|aria-expanded='+row.querySelector('.finding-head').getAttribute('aria-expanded');
  out.toggleFocusable = !!row.querySelector('.finding-head[tabindex],.finding-head button');
  out.statusBadge = row.querySelector('[data-status-badge]').textContent;
  out.chipSepAria = q('.chip-sep').getAttribute('aria-hidden');
  out.filtersLabel = q('.findings-filters').getAttribute('aria-label')+' role='+q('.findings-filters').getAttribute('role');
  out.listRole = q('.findings-table').getAttribute('role');
  out.iframe = !!q('iframe[name=finding-sink]');
  out.sinceVals = [...new Set(all('.finding-row .finding-head > span:nth-child(4)').map(e=>e.textContent))].slice(0,8);
  out.emptySince = all('.finding-row .finding-head > span:nth-child(4)').filter(e=>!e.textContent.trim()).length;
  out.titlesLong = all('.finding-row b').map(e=>e.textContent).filter(t=>t.length>60).length;
  out.titleMax = Math.max(...all('.finding-row b').map(e=>e.textContent.length));
  const feat = row.querySelectorAll('.finding-head > span')[2]; out.featureCol = r(feat);
  out.overlapRow2 = (()=>{const hs=all('.finding-row')[1].querySelectorAll('.finding-head > span'); const a=hs[1], b=hs[2]; const ta=document.createRange(); ta.selectNodeContents(a.querySelector('b')); const ra=ta.getBoundingClientRect(); const rb=b.getBoundingClientRect(); return {titleRight:Math.round(ra.right), titleW:Math.round(ra.width), colRight:Math.round(a.getBoundingClientRect().right), featLeft:Math.round(rb.left), overflowing:a.scrollWidth>a.clientWidth, aScroll:[a.scrollWidth,a.clientWidth]};})();
  out.foot = r(q('.findings-foot')); out.exportBtn = r(q('.findings-export .btn'));
  out.notes = !!q('.findings-notes');
  out.notesText = q('.findings-notes') ? q('.findings-notes').textContent.length : 0;
  out.sidebar = r(q('.sidebar,aside,[class*=side]'));
  out.rowTotalH = all('.finding-row').reduce((s,e)=>s+e.getBoundingClientRect().height,0);
  out.rowH = all('.finding-row').slice(0,6).map(e=>Math.round(e.getBoundingClientRect().height));
  out.collapsedCount = all('.finding-row.is-collapsed').length;
  const bw=document.body.getBoundingClientRect(); out.bodyW = bw.width;
  out.cssLinks = all('link[rel=stylesheet]').map(l=>l.getAttribute('href'));
  out.scripts = all('script').map(s=>s.getAttribute('src')||'inline');
  return out;
}
"""
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=EXE)
    for w in (1440, 390):
        for js in (True, False):
            if not js and w == 390:
                pass
            ctx = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=js)
            pg = ctx.new_page()
            pg.goto(URL, wait_until="load")
            pg.wait_for_timeout(400)
            if js:
                res[str(w)] = pg.evaluate(JS)
            else:
                # JS off: just geometry that matters
                pass
            ctx.close()
    b.close()
print(json.dumps(res, indent=1))
