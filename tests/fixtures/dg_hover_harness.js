// Runs the real lookout.js diagram hover/click code against SVG parsed by a tiny DOM stub (no browser, no network).
const fs = require('fs'), vm = require('vm');
const [,, jsPath, svgPath, ghBase] = process.argv;
const src = fs.readFileSync(jsPath, 'utf8');
const a = src.indexOf('// Diagram hover and click (#265)');
const code = src.slice(a);
const svgText = fs.readFileSync(svgPath, 'utf8');

function mk(tag, attrs, parent) {
  const cls = new Set((attrs.class || '').split(' ').filter(Boolean));
  const e = { tag, attrs, parent, kids: [], listeners: {}, hidden: false, innerHTML: '',
    classList: { add: c => cls.add(c), remove: c => cls.delete(c), contains: c => cls.has(c),
      toggle(c, f) { const on = f === undefined ? !cls.has(c) : !!f; on ? cls.add(c) : cls.delete(c); return on; } },
    getAttribute: k => (k in attrs ? attrs[k] : null), setAttribute: (k, v) => { attrs[k] = v; },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
    closest(sel) { const c = sel.replace('.', ''); for (let n = this; n; n = n.parent) if (n.classList.contains(c)) return n; return null; },
    appendChild(k) { k.parent = this; this.kids.push(k); return k; },
    querySelectorAll(sel) { return all(this).filter(n => sel.split(',').some(s => match(n, s.trim()))); },
    querySelector(sel) { return this.querySelectorAll(sel)[0] || null; } };
  if (parent) parent.kids.push(e);
  return e;
}
function all(n) { return n.kids.flatMap(k => [k, ...all(k)]); }
function match(n, s) { return s.startsWith('.') ? n.classList.contains(s.slice(1)) : n.tag === s; }
const root = mk('root', {});
const svg = mk('svg', { class: 'dg6' }, root);
let cur = svg;
const unesc = s => s.replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
const body = svgText.replace(/<style>[\s\S]*?<\/style>|<script>[\s\S]*?<\/script>/g, '');
for (const m of body.matchAll(/<(\/?)([a-zA-Z]+)([^>]*?)(\/?)>/g)) {
  if (m[1]) { if (m[2] === 'g') cur = cur.parent; continue; }
  const attrs = {}; for (const x of m[3].matchAll(/([\w-]+)="([^"]*)"/g)) attrs[x[1]] = unesc(x[2]);
  if (m[2] === 'svg') continue;
  const e = mk(m[2], attrs, cur);
  if (m[2] === 'g' && !m[4]) cur = e;
}
const panel = mk('aside', {}, root);
const doc = { readyState: 'complete', querySelectorAll: s => (s === 'svg.dg6' ? [svg] : []),
  createElement: t => mk(t, {}), addEventListener() {} };
// panelFor looks in the svg's closest section/host: give svg a host with an aside
svg.closest = () => null;
Object.defineProperty(svg, 'parentNode', { get: () => root });
root.querySelector = s => (s === '.dg-panel' ? (root._p || null) : s === 'aside.tp' ? null : null);
root.appendChild = k => { root.kids.push(k); k.parent = root; root._p = k.kids && k.kids.find ? k.kids[0] : k; return k; };
const ctx = { document: doc, window: { addEventListener() {} }, Array };
vm.createContext(ctx);
vm.runInContext(code, ctx);
const api = ctx.window.lookoutDiagram;
const out = {};
const byId = id => svg.querySelectorAll('.shape').find(s => s.attrs['data-id'] === id);
const lit = () => svg.querySelectorAll('.shape, .line, .arrow, .line-label, .chip').filter(n => n.classList.contains('on'));
const fire = (type, target) => (svg.listeners[type] || []).forEach(f => f({ target, key: 'Enter', preventDefault() {} }));
const f = byId(process.argv[5]);
fire('mouseover', f.kids[0]);
out.hover = { hl: svg.classList.contains('hl'),
  shapes: lit().filter(n => n.classList.contains('shape')).map(n => n.attrs['data-id']),
  lines: lit().filter(n => n.classList.contains('line')).map(n => n.attrs['data-to']),
  chips: lit().filter(n => n.classList.contains('chip')).map(n => n.attrs['data-table']) };
fire('mouseout', f.kids[0]);
out.after = { hl: svg.classList.contains('hl'), lit: lit().length };
fire('focusin', f); out.focus = { hl: svg.classList.contains('hl') }; fire('focusout', f);
out.panel = api.panelData(svg, f);
const t = byId('table:Workout');
out.tablePanel = api.panelData(svg, t);
const p = mk('div', {}, null); api.fill(p, out.panel); out.html = p.innerHTML;
console.log(JSON.stringify(out));
