// Drives the features-page script from lookout.js against a minimal fake DOM (no network, no browser).
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.argv[2], 'utf8');
const a = src.indexOf('/* Features review page (#170'), b = src.indexOf('/* Features review (#171)');
const code = src.slice(a, b);

function mkEl(o) {
  const cls = new Set((o.cls || '').split(' ').filter(Boolean));
  const e = {
    dataset: o.dataset || {}, hidden: false, children: [], listeners: {}, parentNode: null, open: true, value: '', textContent: o.textContent || '',
    classList: { add: c => cls.add(c), remove: c => cls.delete(c), contains: c => cls.has(c),
      toggle: (c, f) => { const on = f === undefined ? !cls.has(c) : !!f; on ? cls.add(c) : cls.delete(c); return on; } },
    addEventListener(t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); },
    setAttribute() {}, scrollIntoView() {}, offsetParent: null,
    querySelector(s) { return this.querySelectorAll(s)[0] || null; },
    querySelectorAll(s) { return (o.q && o.q(s)) || []; },
    closest() { return null; },
  };
  return e;
}
const ids = ['a', 'b', 'c', 'd'];
const rows = ids.map((id, i) => { const r = mkEl({ dataset: { id, status: 'candidate' }, textContent: id + ' label' }); if (i === 0) r.classList.add('sel'); return r; });
const details = ids.map(id => mkEl({ dataset: { id } }));
const pos = mkEl({}), nav = mkEl({}), filter = mkEl({}), list = mkEl({});
const sec = mkEl({ dataset: { project: 'p' }, q: s => ({
  '.fp-row': rows, '.detail': details, '.fp-area': [], '.chip': [], '.fp-row a': [],
  '.fp-row.sel': rows.filter(r => r.classList.contains('sel')),
  '.fp-pos': [pos], '.fp-nav': [nav], '.fp-filter': [filter], '.fp-list': [list], '.fp-prev': [], '.fp-next': [], '.fp-groupby': [],
}[s] || (s.startsWith('.detail[') ? details.filter(d => s.includes('"' + d.dataset.id + '"')) : [])) });
const docEl = { classList: { add() {} } };
const ctx = { document: { documentElement: docEl, querySelectorAll: s => s === 'section.fp' ? [sec] : [], createElement: () => mkEl({}) },
  window: { addEventListener() {} }, location: { hash: '' }, decodeURIComponent, Array, Object };
vm.createContext(ctx);
vm.runInContext(code, ctx);

const sel = () => rows.filter(r => r.classList.contains('sel')).map(r => r.dataset.id).join();
const assert = (c, m) => { if (!c) { console.error('FAIL', m); process.exit(1); } };
assert(sel() === 'a', 'starts on first: ' + sel());
assert(pos.textContent === '1 of 4', 'pos ' + pos.textContent);
sec._fp.go(-1);
assert(sel() === 'd', 'K from first wraps to last: ' + sel());
assert(pos.textContent === '4 of 4', pos.textContent);
sec._fp.go(1);
assert(sel() === 'a', 'next from last wraps to first');
// filter keeps selection when still visible
sec._fp.show('c');
filter.value = 'c label';
filter.listeners.input.forEach(f => f());
assert(sel() === 'c', 'selection kept under filter: ' + sel());
assert(rows.filter(r => !r.hidden).length === 1 && pos.textContent === '1 of 1', 'filtered: ' + pos.textContent);
// filter hides selection -> moves to first visible
filter.value = 'a label';
filter.listeners.input.forEach(f => f());
assert(sel() === 'a', 'moves when hidden: ' + sel());
console.log('OK');
