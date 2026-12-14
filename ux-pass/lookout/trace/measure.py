"""Read-only measurements for the trace page. Usage: measure.py URL_PATH WIDTH [nojs]"""
import sys, json
from playwright.sync_api import sync_playwright

EXE = "/Users/zeal-server/Library/Caches/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-mac-x64/chrome-headless-shell"
JS = """() => {
const r = {sw: document.documentElement.scrollWidth, cw: document.documentElement.clientWidth};
const wide = [];
document.querySelectorAll('body *').forEach(e => { const b = e.getBoundingClientRect();
  if (b.right > r.cw + 1 && b.width > 0) wide.push(e.tagName + '.' + e.className + ' right=' + Math.round(b.right) + ' w=' + Math.round(b.width)); });
r.wide = wide.slice(0, 12);
const small = [];
document.querySelectorAll('main a, main button, main input, main summary, header a, header button, header input, aside a, aside summary, aside button, footer a').forEach(e => {
  const b = e.getBoundingClientRect();
  if (b.width && (b.height < 44 || b.width < 44)) small.push(e.tagName + '.' + e.className + ' "' + (e.textContent || '').trim().slice(0, 22) + '" ' + Math.round(b.width) + 'x' + Math.round(b.height)); });
r.nsmall = small.length; r.small = small.slice(0, 45);
r.h = [...document.querySelectorAll('h1,h2,h3')].map(e => e.tagName + ':' + e.textContent.trim().slice(0, 40)).slice(0, 8);
const i = document.querySelector('[data-trace-search]');
if (i) { const cs = getComputedStyle(i), b = i.getBoundingClientRect();
  r.input = {w: Math.round(b.width), h: Math.round(b.height), font: cs.fontSize, border: cs.border, radius: cs.borderRadius, label: i.labels ? i.labels.length : 0}; }
const bt = document.querySelector('.trace-search button');
if (bt) { const b = bt.getBoundingClientRect(), cs = getComputedStyle(bt); r.btn = {w: Math.round(b.width), h: Math.round(b.height), bg: cs.backgroundColor, color: cs.color, radius: cs.borderRadius}; }
const svg = document.querySelector('.trace-diagram svg');
if (svg) { const b = svg.getBoundingClientRect(); const t = [...svg.querySelectorAll('text')];
  r.svg = {w: Math.round(b.width), h: Math.round(b.height), vb: svg.getAttribute('viewBox'), role: svg.getAttribute('role'), aria: svg.getAttribute('aria-label'), texts: t.length, fs: [...new Set(t.map(x => getComputedStyle(x).fontSize))]};
  const vb = (svg.getAttribute('viewBox') || '').split(' ').map(Number);
  if (vb[2]) { r.svg.scale = +(b.width / vb[2]).toFixed(2); r.svg.minTextPx = +(Math.min(...t.map(x => parseFloat(getComputedStyle(x).fontSize))) * r.svg.scale).toFixed(1); }
  r.svg.links = svg.querySelectorAll('a').length; }
const fig = document.querySelector('.trace-diagram');
if (fig) { const cs = getComputedStyle(fig); r.fig = {ox: cs.overflowX, w: Math.round(fig.getBoundingClientRect().width)}; }
const tp = document.querySelector('.tp'); if (tp) { const b = tp.getBoundingClientRect(); r.panel = {w: Math.round(b.width), x: Math.round(b.left), visible: document.querySelectorAll('.tp-panel:not([hidden])').length, total: document.querySelectorAll('.tp-panel').length}; }
const bt2 = document.querySelectorAll('.tp-btn'); r.tpbtn = [...bt2].filter(x => x.getBoundingClientRect().width).map(x => Math.round(x.getBoundingClientRect().width) + 'x' + Math.round(x.getBoundingClientRect().height));
const h1 = document.querySelector('h1'); if (h1) { const cs = getComputedStyle(h1); r.h1 = cs.fontFamily + ' ' + cs.fontSize + ' ' + cs.fontWeight; }
r.body = getComputedStyle(document.body).fontFamily;
r.lists = {li: document.querySelectorAll('.trace-index li').length, tags: document.querySelectorAll('.trace-index .tag').length};
r.tagColor = (() => { const t = document.querySelector('.trace-index .tag'); if (!t) return null; const cs = getComputedStyle(t); return cs.color + ' / ' + cs.backgroundColor + ' ' + cs.fontSize; })();
r.linkColor = (() => { const a = document.querySelector('main a'); if (!a) return null; const cs = getComputedStyle(a); return cs.color + ' ' + cs.textDecorationLine; })();
r.mainW = (() => { const m = document.querySelector('main'); return m ? Math.round(m.getBoundingClientRect().width) : null; })();
r.sections = [...document.querySelectorAll('main > *, main > section > *')].slice(0, 12).map(e => e.tagName + '.' + e.className);
return r; }"""
path, w = sys.argv[1], int(sys.argv[2])
nojs = len(sys.argv) > 3
with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path=EXE)
    pg = b.new_context(viewport={"width": w, "height": 900}, java_script_enabled=not nojs).new_page()
    errs = []
    pg.on("console", lambda m: errs.append(m.text) if m.type in ("error", "warning") else None)
    pg.goto("http://127.0.0.1:9150" + path)
    pg.wait_for_timeout(400)
    print(json.dumps(pg.evaluate(JS), indent=1))
    print("console", errs)
    b.close()
