/* lookout.js — the single progressive-enhancement script.
   Every page is complete without it: this only toggles tabs, filters and
   highlights over content that is already in the HTML. */
(function () {
  "use strict";
  var doc = document;

  // Tabs: <div data-tabs><button data-tab="a">..</button><section data-tab-panel="a">..</section></div>
  // Without JS all panels stay visible; JS hides the inactive ones.
  doc.querySelectorAll("[data-tabs]").forEach(function (root) {
    var tabs = root.querySelectorAll("[data-tab]");
    var panels = root.querySelectorAll("[data-tab-panel]");
    function show(name) {
      panels.forEach(function (p) { p.hidden = p.getAttribute("data-tab-panel") !== name; });
      tabs.forEach(function (t) {
        t.setAttribute("aria-selected", String(t.getAttribute("data-tab") === name));
      });
    }
    tabs.forEach(function (t) {
      t.addEventListener("click", function () { show(t.getAttribute("data-tab")); });
    });
    if (tabs.length) show(tabs[0].getAttribute("data-tab"));
  });

  // Filters: <input data-filter="#list li"> hides non-matching items.
  doc.querySelectorAll("input[data-filter]").forEach(function (input) {
    var items = doc.querySelectorAll(input.getAttribute("data-filter"));
    input.addEventListener("input", function () {
      var q = input.value.trim().toLowerCase();
      items.forEach(function (el) {
        el.hidden = q !== "" && el.textContent.toLowerCase().indexOf(q) === -1;
      });
    });
  });

  // Resync: the top-bar link opens the panel in place (dimmed backdrop, title and close button at the
  // top, focus kept inside, Escape closes); without JS it is a plain link to resync.html.
  (function () {
    var panel = doc.getElementById("resync-panel");
    var toggles = doc.querySelectorAll("[data-resync-toggle]");
    if (!panel || !toggles.length) return;
    var backdrop = doc.querySelector(".resync-backdrop");
    var opener = null;
    var FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select, textarea, [tabindex]:not([tabindex="-1"])';
    function isOpen() { return panel.classList.contains("open"); }
    function setOpen(on) {
      panel.classList.toggle("open", on);
      if (backdrop) backdrop.classList.toggle("open", on);
      toggles.forEach(function (t) { t.setAttribute("aria-expanded", String(on)); });
      if (on) {
        opener = doc.activeElement;
        var close = panel.querySelector(".resync-close");
        if (close) close.focus();
      } else if (opener && opener.focus) {
        opener.focus();
      }
    }
    toggles.forEach(function (a) {
      a.addEventListener("click", function (e) { e.preventDefault(); setOpen(!isOpen()); });
    });
    doc.querySelectorAll("[data-resync-close]").forEach(function (b) {
      b.addEventListener("click", function () { if (isOpen()) setOpen(false); });
    });
    doc.addEventListener("keydown", function (e) {
      if (!isOpen()) return;
      if (e.key === "Escape") { e.preventDefault(); setOpen(false); return; }
      if (e.key !== "Tab") return;
      var items = Array.prototype.filter.call(panel.querySelectorAll(FOCUSABLE),
        function (el) { return el.offsetParent !== null; });
      if (!items.length) return;
      var first = items[0], last = items[items.length - 1];
      if (!panel.contains(doc.activeElement)) { e.preventDefault(); first.focus(); }
      else if (e.shiftKey && doc.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && doc.activeElement === last) { e.preventDefault(); first.focus(); }
    });
  })();

  // Phone layout: the tab strip scrolls; bring the active tab into view and fade the edge while more tabs follow.
  (function () {
    var nav = doc.querySelector(".shell-nav");
    if (!nav) return;
    function edge() { nav.classList.toggle("at-end", nav.scrollLeft + nav.clientWidth >= nav.scrollWidth - 2); }
    var act = nav.querySelector("a.active");
    if (act && nav.scrollWidth > nav.clientWidth) {
      nav.scrollLeft = Math.max(0, act.offsetLeft - (nav.clientWidth - act.offsetWidth) / 2);
    }
    nav.classList.add("has-more");
    nav.addEventListener("scroll", edge);
    edge();
  })();

  // Phone layout: the Features button opens the sidebar as a drawer (inline when JS is off).
  (function () {
    var btn = doc.querySelector("[data-sidebar-toggle]");
    var side = doc.querySelector("aside.sidebar");
    if (!btn || !side) return;
    var back = doc.querySelector(".drawer-backdrop");
    doc.documentElement.classList.add("js-drawer");
    function set(on) {
      side.classList.toggle("open", on);
      if (back) back.classList.toggle("open", on);
      btn.setAttribute("aria-expanded", String(on));
    }
    btn.addEventListener("click", function () { set(!side.classList.contains("open")); });
    if (back) back.addEventListener("click", function () { set(false); });
    doc.addEventListener("keydown", function (e) { if (e.key === "Escape") set(false); });
    side.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("a")) set(false); });
  })();

  // Old links to a suggestion (features/#d-<project>-<id>) now open that name on the sort page.
  (function () {
    if (!/\/features\/(index\.html)?$/.test(location.pathname) || location.hash.indexOf("#d-") !== 0) return;
    if (doc.querySelector("[data-ref='ft.sort-banner']")) location.replace("sort.html" + location.hash);
  })();

  // Highlight: mark the element targeted by the URL hash.
  function highlight() {
    doc.querySelectorAll(".hl").forEach(function (e) { e.classList.remove("hl"); });
    if (location.hash.length > 1) {
      var el = doc.getElementById(decodeURIComponent(location.hash.slice(1)));
      if (el) el.classList.add("hl");
    }
  }
  // Calculation steps: clicking a step shows its detail panel. Without JS every
  // panel is visible and the step links are plain #step-N anchors.
  doc.querySelectorAll(".calc-steps").forEach(function (root) {
    var panels = root.querySelectorAll(".step-detail");
    root.classList.add("js");
    function open(id) {
      panels.forEach(function (p) { p.classList.toggle("open", p.id === id); });
    }
    root.querySelectorAll(".step-link").forEach(function (a) {
      a.addEventListener("click", function (e) {
        e.preventDefault();
        var id = a.getAttribute("href").slice(1);
        open(id);
        if (history.replaceState) history.replaceState(null, "", "#" + id);
        var el = doc.getElementById(id);
        if (el && el.scrollIntoView) el.scrollIntoView({ block: "nearest" });
      });
    });
    if (location.hash.indexOf("#step-") === 0) open(location.hash.slice(1));
  });

  // History filter: All changes / Decisions only. Without JS both groups show.
  doc.querySelectorAll("[data-history]").forEach(function (root) {
    var groups = root.querySelectorAll("[data-hist-group]");
    root.querySelectorAll("[data-hist-filter]").forEach(function (a) {
      a.addEventListener("click", function (e) {
        e.preventDefault();
        var only = a.getAttribute("data-hist-filter") === "decisions";
        groups.forEach(function (g) {
          g.hidden = only && g.getAttribute("data-hist-group") !== "decisions";
        });
        root.querySelectorAll("[data-hist-filter]").forEach(function (b) {
          b.setAttribute("aria-current", String(b === a));
        });
      });
    });
  });

  // Screen diagrams: clicking a node reveals its entry in the figure's node
  // list. Without JS the whole list is visible.
  doc.querySelectorAll("figure[data-diagram]").forEach(function (fig) {
    var items = fig.querySelectorAll("[data-node]");
    fig.classList.add("js");
    function pick(id) {
      items.forEach(function (li) {
        li.hidden = li.getAttribute("data-node") !== id;
      });
    }
    fig.querySelectorAll("svg g.node").forEach(function (g) {
      g.style.cursor = "pointer";
      g.addEventListener("click", function () { pick(g.getAttribute("data-id")); });
    });
    items.forEach(function (li, i) { li.hidden = i !== 0; });
  });

  // Map view: focus mode dims every node and edge not directly connected to
  // the selected node. Without JS the static diagram and node list are complete.
  doc.querySelectorAll("figure[data-map]").forEach(function (fig) {
    var on = false;
    function focus(id) {
      var near = {};
      near[id] = true;
      fig.querySelectorAll(".map-edge").forEach(function (e) {
        var hit = e.getAttribute("data-from") === id || e.getAttribute("data-to") === id;
        if (hit) { near[e.getAttribute("data-from")] = true; near[e.getAttribute("data-to")] = true; }
        e.style.opacity = !on || hit ? "" : "0.15";
      });
      fig.querySelectorAll(".map-node").forEach(function (g) {
        g.style.opacity = !on || near[g.getAttribute("data-node")] ? "" : "0.2";
      });
    }
    fig.querySelectorAll(".map-node").forEach(function (g) {
      g.style.cursor = "pointer";
      g.addEventListener("click", function () { on = true; focus(g.getAttribute("data-node")); });
    });
    fig.addEventListener("dblclick", function () { on = false; focus(""); });
  });

  // Trace view: filter the index as you type; ?q= prefills and opens the best match.
  // Without JS the form submits to the same page and the server answers.
  doc.querySelectorAll("input[data-trace-search]").forEach(function (box) {
    var items = doc.querySelectorAll(".trace-index li");
    var best = doc.querySelector("[data-trace-results][data-best]");
    var m = /[?&]q=([^&]*)/.exec(location.search);
    if (m && !box.value) { try { box.value = decodeURIComponent(m[1].replace(/\+/g, " ")); } catch (e) {} }
    box.addEventListener("input", function () {
      var qs = box.value.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
      items.forEach(function (li) {
        var t = li.getAttribute("data-index") || "";
        li.hidden = qs.length > 0 && !qs.some(function (q) { return t.indexOf(q) >= 0; });
      });
    });
  });

  // Trace text list is a closed <details>; a link to it opens it.
  function openTextList() {
    var t = location.hash.length > 1 && doc.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (t && t.tagName === "DETAILS") t.open = true;
  }
  window.addEventListener("hashchange", openTextList);
  openTextList();
  window.addEventListener("hashchange", highlight);
  highlight();
  // Feature sidebar: By area / By screen / By code. Without JS all three lists are
  // present as <details> (area open); JS turns them into tabs and remembers the choice.
  doc.querySelectorAll("[data-sidebar-tabs]").forEach(function (root) {
    var bar = root.querySelector(".ft-tabs");
    var panels = root.querySelectorAll(".ft-variant");
    if (!bar || !panels.length) return;
    var KEY = "lookout.sidebar.tab";
    var buttons = bar.querySelectorAll("[data-ft-tab]");
    function show(id) {
      panels.forEach(function (p) { p.open = p.id === id; p.hidden = p.id !== id; });
      buttons.forEach(function (b) {
        b.setAttribute("aria-selected", String(b.getAttribute("data-ft-tab") === id));
      });
    }
    var saved = null;
    try { saved = localStorage.getItem(KEY); } catch (e) {}
    var ids = Array.prototype.map.call(panels, function (p) { return p.id; });
    root.classList.add("ft-js");
    buttons.forEach(function (b) {
      b.addEventListener("click", function () {
        var id = b.getAttribute("data-ft-tab");
        try { localStorage.setItem(KEY, id); } catch (e) {}
        show(id);
      });
    });
    show(ids.indexOf(saved) >= 0 ? saved : ids[0]);
  });

  // One JSON loader shared by search and the glossary.
  window.lookoutJSON = function (url) { return fetch(url).then(function (r) { return r.json(); }); };

  // Search: header field queries <project>/search-index.json, grouped by kind. Without JS the
  // form submits to search.html. Cmd/Ctrl+K or "/" focuses the field on every page.
  (function () {
    var form = doc.querySelector("form.shell-search");
    if (!form) return;
    var input = form.querySelector("input[name=q]");
    var url = form.getAttribute("data-search-index"), prefix = form.getAttribute("data-prefix") || "";
    var KINDS = [["features", "Features"], ["pages", "Pages"], ["glossary", "Glossary"], ["wiki", "Wiki"], ["findings", "Findings"], ["apis", "APIs"], ["files", "Files"]];
    var projects = (form.getAttribute("data-search-projects") || "").split(",").filter(Boolean);
    var current = form.getAttribute("data-search-project") || "";
    var scopeBox = form.querySelector("input[name=scope]");
    var data = {}, loading = {}, box = doc.createElement("div"), active = -1, links = [];
    box.className = "search-results"; box.hidden = true; box.setAttribute("role", "listbox");
    form.appendChild(box);
    function words(t) { return (t || "").toLowerCase().match(/[a-z0-9]+/g) || []; }
    // Mirrors search_index.score(): every query word must match; best matches first; 0 = not listed.
    function score(e, q) {
      var qw = words(q); if (!qw.length) return 0;
      var title = words(e.t), detail = words(e.s), tl = e.t.toLowerCase(), dl = (e.s || "").toLowerCase(), total = 0;
      for (var i = 0; i < qw.length; i++) {
        var w = qw[i];
        if (title.indexOf(w) >= 0) total += 50;
        else if (title.some(function (t) { return t.indexOf(w) === 0; })) total += 40;
        else if (tl.indexOf(w) >= 0) total += 25;
        else if (detail.some(function (t) { return t.indexOf(w) === 0; })) total += 10;
        else if (dl.indexOf(w) >= 0) total += 5;
        else return 0;
      }
      if (title.join(" ").indexOf(qw.join(" ")) >= 0) total += 60;
      if (title.length && title[0] === qw[0]) total += 5;
      return total;
    }
    function allScope() { return !!(scopeBox && scopeBox.checked) || !current; }
    function scopeProjects() { return allScope() ? (projects.length ? projects : [current]) : [current]; }
    function load(cb) {
      var need = scopeProjects().filter(function (p) { return p && !data[p] && !loading[p]; });
      if (!need.length) return cb();
      need.forEach(function (p) {
        loading[p] = true;
        window.lookoutJSON(prefix + p + "/search-index.json")
          .then(function (d) { data[p] = d; delete loading[p]; render(); }).catch(function () { delete loading[p]; });
      });
      render();
    }
    function setActive(i) {
      if (!links.length) return;
      active = (i + links.length) % links.length;
      links.forEach(function (a, n) { a.classList.toggle("active", n === active); });
    }
    function mark(el, text, qw) {
      var lower = text.toLowerCase(), spans = [];
      qw.forEach(function (w) { var at = lower.indexOf(w); if (at >= 0) spans.push([at, at + w.length]); });
      spans.sort(function (x, y) { return x[0] - y[0]; });
      var pos = 0;
      spans.forEach(function (sp) {
        if (sp[0] < pos) return;
        el.appendChild(doc.createTextNode(text.slice(pos, sp[0])));
        var m = doc.createElement("mark"); m.textContent = text.slice(sp[0], sp[1]); el.appendChild(m); pos = sp[1];
      });
      el.appendChild(doc.createTextNode(text.slice(pos)));
    }
    function render() {
      var q = input.value.trim();
      box.textContent = ""; links = []; active = -1;
      if (!q) { box.hidden = true; return; }
      var qw = words(q), multi = allScope() && scopeProjects().length > 1;
      var entries = [];
      scopeProjects().forEach(function (p) { (data[p] || []).forEach(function (e) { entries.push([p, e]); }); });
      KINDS.forEach(function (k) {
        var hits = entries.map(function (pe, n) { return [score(pe[1], q), n, pe]; })
          .filter(function (x) { return x[2][1].k === k[0] && x[0] > 0; })
          .sort(function (x, y) { return y[0] - x[0] || x[1] - y[1]; });
        if (!hits.length) return;
        var h = doc.createElement("div"); h.className = "search-kind";
        h.textContent = k[1] + " (" + hits.length + ")"; box.appendChild(h);
        hits.slice(0, 8).forEach(function (x) {
          var e = x[2][1], a = doc.createElement(e.h ? "a" : "span");
          a.className = "search-hit"; a.setAttribute("role", "option");
          if (e.h) a.href = prefix + e.h;
          mark(a, e.t, qw);
          var tail = (e.s || "") + (multi ? " · " + x[2][0] : "");
          if (tail) { var s = doc.createElement("small"); s.appendChild(doc.createTextNode(" ")); mark(s, tail, qw); a.appendChild(s); }
          box.appendChild(a); links.push(a);
        });
      });
      if (!links.length) {
        var n = doc.createElement("div"); n.className = "search-kind";
        n.textContent = Object.keys(loading).length ? "Searching…" : "No matches"; box.appendChild(n);
      }
      box.hidden = false;
    }
    if (scopeBox) scopeBox.addEventListener("change", function () { load(render); input.focus(); });
    input.addEventListener("input", function () { load(render); });
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown") { e.preventDefault(); setActive(active + 1); }
      else if (e.key === "ArrowUp") { e.preventDefault(); setActive(active - 1); }
      else if (e.key === "Escape") { box.hidden = true; input.blur(); }
      else if (e.key === "Enter" && active >= 0 && links[active].href) { e.preventDefault(); location.href = links[active].href; }
    });
    doc.addEventListener("keydown", function (e) {
      var t = e.target, typing = t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.isContentEditable);
      if (((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") || (e.key === "/" && !typing && !e.metaKey && !e.ctrlKey)) {
        e.preventDefault(); input.focus(); input.select();
      }
    });
  })();
})();

/* Features review page (#170, #247): one grouped list, filter box, chips, group-by, previous/next; without JS rows are anchor links. */
(function(){document.documentElement.classList.add('js');
document.querySelectorAll('section.fp').forEach(function(sec){
 var filt='candidate',q='',group='source',list=sec.querySelector('.fp-list'),nav=sec.querySelector('.fp-nav');
 var all=Array.prototype.slice.call(sec.querySelectorAll('.fp-row'));
 all.forEach(function(r){var g=r.closest&&r.closest('.fp-area');if(g)r.dataset.source=g.dataset.area;});
 function ok(r){var s=r.dataset.status;
  if(filt==='candidate'||filt==='confirmed'||filt==='dismissed'){if(s!==filt)return false;}
  else if(filt==='screen'){if(!r.classList.contains('has-screen'))return false;}
  else if(filt==='dup'){if(!r.classList.contains('dup'))return false;}
  else if(filt==='linked'){if(!r.classList.contains('linked'))return false;}
  return !q||(r.textContent+' '+(r.dataset.source||'')).toLowerCase().indexOf(q)>=0;}
 function visible(){return all.filter(function(r){return !r.hidden;});}
 function curId(){var r=sec.querySelector('.fp-row.sel');return r?r.dataset.id:null;}
 function pos(){var v=visible(),id=curId(),i=v.findIndex(function(r){return r.dataset.id===id;});
  var p=sec.querySelector('.fp-pos');if(!nav||!p)return;nav.hidden=!v.length;
  p.textContent=(i<0?'–':(i+1))+' of '+v.length;}
 function show(id){sec.querySelectorAll('.detail').forEach(function(d){d.classList.toggle('sel',d.dataset.id===id)});
  all.forEach(function(r){r.classList.toggle('sel',r.dataset.id===id)});
  var r=all.find(function(x){return x.dataset.id===id;}),g=r&&r.closest('details');if(g&&!g.open)g.open=true;pos();}
 function counts(){sec.querySelectorAll('.fp-area').forEach(function(g){var n=g.querySelectorAll('.fp-row:not([hidden])').length;
  var c=g.querySelector('summary .count');if(c)c.textContent=n;g.hidden=!n;});}
 function regroup(){var keyOf={source:'source',code:'code'}[group];list.classList.toggle('flat',!keyOf);
  var open={};sec.querySelectorAll('.fp-area').forEach(function(g){open[g.dataset.area]=g.open;});
  list.textContent='';var groups={},order=[];
  all.forEach(function(r){var k=keyOf?r.dataset[keyOf]:'All suggestions';if(!groups[k]){groups[k]=[];order.push(k);}groups[k].push(r);});
  order.sort();order.forEach(function(k){var g=document.createElement('details'),sm=document.createElement('summary'),ul=document.createElement('ul');
   g.className='fp-area';g.dataset.area=k;g.open=open[k]!==false;sm.className='fp-areahead';
   var gcb=document.createElement('input');gcb.type='checkbox';gcb.className='fp-checkgroup';gcb.setAttribute('aria-label','Select all in '+k);sm.appendChild(gcb);
   var t=document.createElement('span');t.textContent=group==='code'?'Code area: ':group==='source'?'Source: ':'';
   var b=document.createElement('b');b.textContent=k;
   t.appendChild(b);var c=document.createElement('span');c.className='count';sm.appendChild(t);sm.appendChild(c);
   ul.className='fp-rows';groups[k].forEach(function(r){ul.appendChild(r);});g.appendChild(sm);g.appendChild(ul);list.appendChild(g);});
  counts();}
 function apply(){var keep=curId();all.forEach(function(r){r.hidden=!ok(r);});counts();
  var v=visible(),still=v.some(function(r){return r.dataset.id===keep;});
  if(still)show(keep);else if(v.length)show(v[0].dataset.id);else pos();}
 function go(dir){var v=visible();if(!v.length)return null;var id=curId(),i=v.findIndex(function(r){return r.dataset.id===id;});
  var n=v[i<0?(dir>0?0:v.length-1):(i+dir+v.length)%v.length];show(n.dataset.id);
  var d=sec.querySelector('.detail[data-id="'+n.dataset.id+'"]');if(d&&d.scrollIntoView&&sec.offsetParent)d.scrollIntoView({block:'nearest'});return n.dataset.id;}
 sec._fp={go:go,visible:visible,show:show};
 sec.querySelectorAll('.chip').forEach(function(c){c.addEventListener('click',function(e){e.preventDefault();
  filt=c.dataset.filter;sec.querySelectorAll('.chip').forEach(function(x){x.classList.toggle('on',x===c)});apply();});});
 var fi=sec.querySelector('.fp-filter');if(fi)fi.addEventListener('input',function(){q=fi.value.trim().toLowerCase();apply();});
 var gb=sec.querySelector('.fp-groupby');if(gb)gb.addEventListener('change',function(){group=gb.value;regroup();apply();});
 sec.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('.fp-row a');if(!a)return;e.preventDefault();show(a.parentNode.dataset.id);});
 var pv=sec.querySelector('.fp-prev'),nx=sec.querySelector('.fp-next');
 if(pv)pv.addEventListener('click',function(){go(-1);});if(nx)nx.addEventListener('click',function(){go(1);});
 sec.addEventListener('keydown',function(e){if(e.target===fi&&e.key==='Escape'){fi.value='';q='';apply();fi.blur();}});
 function hash(){var h=decodeURIComponent(location.hash.slice(1)),pre='d-'+sec.dataset.project+'-',id=null;
  if(h.indexOf('area-')===0){var ar=sec.querySelector('.fp-area[id="'+h+'"]');if(ar){ar.open=true;if(ar.scrollIntoView)ar.scrollIntoView();}return;}
  if(h.indexOf(pre)===0)id=h.slice(pre.length);else if(h.indexOf('d-')===0)id=h.slice(2);
  if(!id)return;var row=all.find(function(r){return r.dataset.id===id;});if(!row)return;
  row.hidden=false;show(id);counts();var d=sec.querySelector('.detail[data-id="'+id+'"]');if(d&&d.scrollIntoView)d.scrollIntoView();}
 apply();hash();window.addEventListener('hashchange',hash);
});})();

/* Features review (#171): fetch actions in place, undo toast, keyboard shortcuts. */
window.lookoutReviewPost=function(proj,action,body){
  return fetch('/features/'+encodeURIComponent(proj)+'/'+action,{method:'POST',body:body,
   headers:{'Accept':'application/json','Content-Type':'application/x-www-form-urlencoded'}})
   .then(function(r){if(!r.ok)return r.text().then(function(t){throw new Error(t||r.status);});return r.json();});};
(function(){
document.querySelectorAll('section.fp').forEach(function(sec){
 var proj=sec.dataset.project,toast=null,timer=null;
 var acts={};sec.querySelectorAll('.detail').forEach(function(d){var a=d.querySelector('.rq-actions');if(a)acts[d.dataset.id]=a;});
 function rows(){return Array.prototype.slice.call(sec.querySelectorAll('.fp-row'));}
 function cur(){return sec.querySelector('.detail.sel');}
 function pick(id){var r=sec.querySelector('.fp-row[data-id="'+id+'"] a');if(r)r.click();}
 function nextPending(fromId,dir){var rs=rows().filter(function(r){return r.dataset.status==='candidate'&&!r.hidden;});
  if(!rs.length)return null;var i=rs.findIndex(function(r){return r.dataset.id===fromId;});
  if(i<0){var all=rows(),k=all.findIndex(function(r){return r.dataset.id===fromId;});
   for(var j=k+1;j<all.length;j++)if(all[j].dataset.status==='candidate'&&!all[j].hidden)return all[j].dataset.id;return rs[0].dataset.id;}
  return rs[(i+dir+rs.length)%rs.length].dataset.id;}
 function apply(d){var id=d.id,lab={confirmed:'Confirmed',dismissed:'Dismissed',candidate:'To review'}[d.status]||d.status;
  var r=sec.querySelector('.fp-row[data-id="'+id+'"]'),det=sec.querySelector('.detail[data-id="'+id+'"]');
  if(r){r.dataset.status=d.status;var b=r.querySelector('.badge');b.className='badge '+d.status;b.textContent=lab;r.querySelector('.rl b').textContent=d.label;}
  if(det){det.dataset.status=d.status;var s=det.querySelector('.status');s.className='status '+d.status;s.textContent=lab;
   if(d.status==='candidate'&&!det.querySelector('.rq-actions')&&acts[id])det.querySelector('h3').insertAdjacentElement('afterend',acts[id]);
   var h=det.querySelector('h3');h.firstChild.nodeValue=d.label+' ';var inp=det.querySelector('input[name=label]');if(inp)inp.value=d.label;}
  var c=d.counts;
  Object.keys(c).forEach(function(k){sec.querySelectorAll('[data-c="'+k+'"]').forEach(function(e){
   if(e.classList.contains('count'))e.textContent=c[k];else e.textContent=e.textContent.replace(/\d+$/,c[k]);});});
  var f=sec.querySelector('.chip.on');if(f)f.click();}
 function send(action,body){return window.lookoutReviewPost(proj,action,body);}
 sec._fpSend=send;
 function post(action,id,extra){var body=new URLSearchParams(extra||{});body.set('id',id);return send(action,body);}
 function say(msg,undo){if(toast)toast.remove();clearTimeout(timer);
  toast=document.createElement('div');toast.className='rv-toast';toast.setAttribute('role','status');
  toast.appendChild(document.createTextNode(msg+' '));
  if(undo){var b=document.createElement('button');b.type='button';b.textContent='Undo';b.addEventListener('click',function(){
   toast.remove();toast=null;clearTimeout(timer);
   post('undo',undo.id,{chunk:undo.chunk}).then(function(d){apply(d);pick(d.id);say('Undone');}).catch(function(e){say('Undo failed: '+e.message);});});
   toast.appendChild(b);}
  document.body.appendChild(toast);timer=setTimeout(function(){if(toast){toast.remove();toast=null;}},8000);}
 function run(action,id,extra,verb){return post(action,id,extra).then(function(d){
   var undo=d.undo?{id:id,chunk:d.undo}:null;apply(d);
   var n=nextPending(id,1);if(n&&n!==id)pick(n);say(verb+' '+d.label+'.',undo);}).catch(function(e){say('Failed: '+e.message);});}
 sec.addEventListener('submit',function(e){var f=e.target;if(!f.classList||!f.classList.contains('rv'))return;
  e.preventDefault();var action=f.action.split('/').pop(),id=f.querySelector('input[name=id]').value,extra={};
  var sel=f.querySelector('select'),inp=f.querySelector('input[name=label]');
  if(sel){if(!sel.value)return;extra.into=sel.value;}if(inp)extra.label=inp.value;
  run(action,id,extra,{confirm:'Confirmed',dismiss:'Dismissed',merge:'Merged',rename:'Renamed'}[action]);});
 sec.addEventListener('keydown',function(e){var t=e.target;
  if(t.name==='label'&&e.key==='Escape'){var d=t.closest('.detail'),h=d&&d.querySelector('h3').firstChild.nodeValue.trim();t.value=h||t.value;t.blur();e.preventDefault();}});
 sec.addEventListener('change',function(e){if(e.target.tagName==='SELECT'&&e.target.closest('.rv')&&e.target.value){
  e.target.closest('form').requestSubmit();}});
 sec.addEventListener('focusin',function(){});
 document.addEventListener('keydown',function(e){
  var t=e.target;if(t&&(/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)||t.isContentEditable))return;
  if(e.metaKey||e.ctrlKey||e.altKey)return;if(!sec.offsetParent)return;
  var d=cur(),k=e.key.toLowerCase(),q=function(s){return d&&d.querySelector(s);};
  if(k==='j'||k==='k'){if(sec._fp)sec._fp.go(k==='j'?1:-1);e.preventDefault();return;}
  if(k==='x'){var cr=sec.querySelector('.fp-row.sel');if(cr){var on=cr.classList.toggle('checked');cr.setAttribute('aria-checked',on?'true':'false');}e.preventDefault();return;}
  if(!d||d.dataset.status!=='candidate')return;
  if(k==='c'){var b=q('form[action$="/confirm"] button');if(b)b.click();}
  else if(k==='d'){var b2=q('form[action$="/dismiss"] button');if(b2)b2.click();}
  else if(k==='m'){var s=q('input[name=into]')||q('select');if(s)s.focus();else return;}
  else if(k==='r'){var i=q('input[name=label]');if(i){i.focus();i.select();}}
  else return;
  e.preventDefault();});
});})();

/* Bulk actions (#248): row/group checkboxes, dark bar, one batch POST, one undo toast. */
(function(){
document.querySelectorAll('section.fp').forEach(function(sec){
 var bar=sec.querySelector('.fp-bulk');if(!bar)return;
 var proj=sec.dataset.project,toast=null,timer=null,n=bar.querySelector('.fp-bulkn');
 sec.querySelectorAll('.fp-row').forEach(function(r){if(r.querySelector('.fp-check'))return;var c=document.createElement('input');
  c.type='checkbox';c.className='fp-check';c.value=r.dataset.id;c.setAttribute('aria-label','Select '+r.querySelector('.rl b').textContent);r.insertBefore(c,r.firstChild);});
 function checks(){return Array.prototype.slice.call(sec.querySelectorAll('.fp-check'));}
 function picked(){return checks().filter(function(c){return c.checked;});}
 function refresh(){var p=picked();n.textContent=p.length+' selected';bar.hidden=!p.length;
  sec.querySelectorAll('.fp-area').forEach(function(g){var cs=Array.prototype.slice.call(g.querySelectorAll('.fp-check')).filter(function(c){return !c.closest('.fp-row').hidden;}),
   gc=g.querySelector('.fp-checkgroup');if(gc)gc.checked=cs.length>0&&cs.every(function(c){return c.checked;});});}
 function say(msg,undo){if(toast)toast.remove();clearTimeout(timer);
  toast=document.createElement('div');toast.className='rv-toast';toast.setAttribute('role','status');toast.appendChild(document.createTextNode(msg+' '));
  if(undo){var b=document.createElement('button');b.type='button';b.textContent='Undo';b.addEventListener('click',function(){
   toast.remove();toast=null;clearTimeout(timer);
   send({action:'undo',chunk:undo}).then(function(){location.reload();}).catch(function(e){say('Undo failed: '+e.message);});});toast.appendChild(b);}
  document.body.appendChild(toast);timer=setTimeout(function(){if(toast){toast.remove();toast=null;}},8000);}
 function send(o,ids){var body=new URLSearchParams();Object.keys(o).forEach(function(k){body.set(k,o[k]);});(ids||[]).forEach(function(i){body.append('id',i);});
  return sec._fpSend('batch',body);}
 sec.addEventListener('change',function(e){var t=e.target;
  if(t.classList.contains('fp-checkgroup')){t.closest('.fp-area').querySelectorAll('.fp-check').forEach(function(c){if(!c.closest('.fp-row').hidden)c.checked=t.checked;});}
  else if(!t.classList.contains('fp-check'))return;
  refresh();});
 sec.addEventListener('click',function(e){if(e.target.classList.contains('fp-checkgroup'))e.stopPropagation();},true);
 bar.addEventListener('click',function(e){var b=e.target.closest('button[data-bulk]');if(!b)return;
  var act=b.dataset.bulk,ids=picked().map(function(c){return c.value;}),o={action:act};
  if(!ids.length)return;
  if(act==='merge'){var v=bar.querySelector('.fp-bulk-into').value.trim();if(!v)return;o.into=v;}
  send(o,ids).then(function(d){
   var lab={confirm:'Confirmed',dismiss:'Dismissed',merge:'Merged'}[act];
   d.items.forEach(function(it){var r=sec.querySelector('.fp-row[data-id="'+it.id+'"]');if(r){r.dataset.status=it.status;
    var bd=r.querySelector('.badge');if(bd){bd.className='badge '+it.status;bd.textContent={confirmed:'Confirmed',dismissed:'Dismissed'}[it.status]||'To review';}
    var c=r.querySelector('.fp-check');if(c)c.checked=false;}});
   var f=sec.querySelector('.chip.on');if(f)f.click();refresh();
   say(lab+' '+d.items.length+' suggestion'+(d.items.length===1?'':'s')+'.',d.undo);
  }).catch(function(e){say('Failed: '+e.message);});});
});})();

/* Diagrams index (#173): chips hide cards by kind; without JS everything shows. */
(function () {
  document.querySelectorAll("[data-dx-chips]").forEach(function (bar) {
    var chips = bar.querySelectorAll("[data-dx-filter]");
    chips.forEach(function (c) {
      c.hidden = false;
      c.addEventListener("click", function () {
        var f = c.getAttribute("data-dx-filter");
        chips.forEach(function (x) { x.classList.toggle("filter-chip--active", x === c); x.setAttribute("aria-pressed", x === c ? "true" : "false"); });
        document.querySelectorAll(".dx-card").forEach(function (card) {
          card.hidden = f !== "all" && card.getAttribute("data-kind") !== f;
        });
        document.querySelectorAll(".dx-section").forEach(function (sec) {
          sec.hidden = !sec.querySelector(".dx-card:not([hidden])");
        });
      });
    });
  });
})();

// Map page (#176): picker filter, one feature at a time, box selection, Focus view.
(function () {
  "use strict";
  var root = document.querySelector("[data-mp]");
  if (!root) return;
  root.classList.add("mp-js");
  var feats = root.querySelectorAll("[data-mp-feature]");
  if (!feats.length) return;
  var picks = root.querySelectorAll("[data-pick]");
  function show(slug) {
    feats.forEach(function (s) { s.hidden = s.getAttribute("data-mp-feature") !== slug; });
    picks.forEach(function (a) {
      if (a.getAttribute("data-pick") === slug) a.setAttribute("aria-current", "true");
      else a.removeAttribute("aria-current");
    });
  }
  function fromHash() {
    var m = /^#feature-(.+)$/.exec(location.hash || "");
    var ok = m && root.querySelector('[data-mp-feature="' + m[1] + '"]');
    show(ok ? m[1] : feats[0].getAttribute("data-mp-feature"));
  }
  picks.forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      history.replaceState(null, "", "#feature-" + a.getAttribute("data-pick"));
      show(a.getAttribute("data-pick"));
    });
  });
  window.addEventListener("hashchange", fromHash);
  var filter = root.querySelector("[data-mp-filter]");
  if (filter) filter.addEventListener("input", function () {
    var q = filter.value.trim().toLowerCase();
    picks.forEach(function (a) { a.hidden = q && a.textContent.toLowerCase().indexOf(q) < 0; });
    root.querySelectorAll("[data-area]").forEach(function (g) {
      g.hidden = !g.querySelector("[data-pick]:not([hidden])");
    });
  });
  feats.forEach(function (sec) {
    var focusOn = false, sel = null;
    var boxes = sec.querySelectorAll(".mp-box"), edges = sec.querySelectorAll(".mp-edge");
    function paint() {
      var near = {};
      if (sel) near[sel] = true;
      edges.forEach(function (e) {
        var hit = sel && (e.getAttribute("data-from") === sel || e.getAttribute("data-to") === sel);
        if (hit) { near[e.getAttribute("data-from")] = true; near[e.getAttribute("data-to")] = true; }
        e.classList.toggle("mp-dim", !!(focusOn && sel && !hit));
      });
      boxes.forEach(function (b) {
        var id = b.getAttribute("data-node");
        b.classList.toggle("mp-sel", id === sel);
        b.classList.toggle("mp-dim", !!(focusOn && sel && !near[id]));
      });
    }
    function select(b) {
      sel = b.getAttribute("data-node");
      var p = sec.querySelector(".mp-selected");
      p.querySelector('[data-p="kind"]').textContent = b.getAttribute("data-kind").toLowerCase();
      p.querySelector('[data-p="name"]').textContent = b.getAttribute("data-name");
      p.querySelector('[data-p="desc"]').textContent = b.getAttribute("data-desc");
      var links = p.querySelector(".mp-links");
      links.textContent = "";
      [["Open code", b.getAttribute("data-code")], ["Wiki", p.getAttribute("data-wiki")],
       ["Trace from here", p.getAttribute("data-trace")]].forEach(function (l) {
        if (!l[1]) return;
        var a = document.createElement("a");
        a.textContent = l[0]; a.href = l[1];
        links.appendChild(a);
      });
      paint();
    }
    function variant(g) {
      sec.querySelectorAll(".mp-variant").forEach(function (v) {
        v.hidden = v.getAttribute("data-expand") !== g;
      });
    }
    boxes.forEach(function (b) {
      b.addEventListener("click", function (e) {
        e.preventDefault();
        if (b.getAttribute("data-group")) { variant(b.getAttribute("data-group")); return; }
        select(b);
      });
    });
    sec.querySelectorAll("[data-collapse]").forEach(function (c) {
      c.addEventListener("click", function () { variant(""); });
    });
    sec.querySelectorAll("[data-view]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        focusOn = btn.getAttribute("data-view") === "focus";
        sec.querySelectorAll("[data-view]").forEach(function (o) {
          o.setAttribute("aria-pressed", o === btn ? "true" : "false");
        });
        paint();
      });
    });
  });
  fromHash();
})();

// Trace side panel (#178): clicking a box swaps the panel; without JS the link navigates
// and the panel shows the focal node.
(function () {
  "use strict";
  document.querySelectorAll(".trace-feature").forEach(function (sec) {
    var panels = sec.querySelectorAll("[data-panel-node]");
    if (!panels.length) return;
    function show(id) {
      var hit = false;
      id = (id || "").replace(/^table:/, "tbl:");
      panels.forEach(function (p) { if (p.getAttribute("data-panel-node") === id) hit = true; });
      if (hit) panels.forEach(function (p) { p.hidden = p.getAttribute("data-panel-node") !== id; });
      sec.querySelectorAll(".node").forEach(function (n) {
        n.classList.toggle("sel", n.getAttribute("data-id") === id);
      });
      sec.querySelectorAll("figure.trace-diagram .shape").forEach(function (n) {
        n.classList.toggle("sel", n.getAttribute("data-id").replace(/^table:/, "tbl:") === id);
      });
      sec.querySelectorAll("[data-tree-node]").forEach(function (r) {
        var on = r.getAttribute("data-tree-node") === id;
        r.classList.toggle("sel", on);
        if (on) r.setAttribute("aria-current", "true"); else r.removeAttribute("aria-current");
      });
      return hit;
    }
    // Option 6 boxes (#266): click or Enter on a box selects it and its tree row.
    sec.querySelectorAll("figure.trace-diagram svg").forEach(function (svg) {
      function boxOf(e) { return e.target && e.target.closest ? e.target.closest(".shape") : null; }
      svg.addEventListener("click", function (e) { var b = boxOf(e); if (b) show(b.getAttribute("data-id")); });
      svg.addEventListener("keydown", function (e) {
        var b = boxOf(e);
        if (b && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); show(b.getAttribute("data-id")); }
      });
    });
    sec.querySelectorAll(".node-link").forEach(function (a) {
      a.addEventListener("click", function (e) {
        var g = a.querySelector(".node");
        if (g && show(g.getAttribute("data-id"))) e.preventDefault();
      });
    });
    sec.querySelectorAll("[data-tree-node]").forEach(function (r) {
      r.addEventListener("click", function () {
        var id = r.getAttribute("data-tree-node");
        show(id);
        var fig = sec.querySelector("figure.trace-diagram");
        var g = sec.querySelector('.shape[data-id="' + id.replace(/^tbl:/, "table:").replace(/"/g, '\\"') + '"]')
          || sec.querySelector('.node[data-id="' + id.replace(/"/g, '\\"') + '"]');
        if (fig && fig.pzCenter && g) fig.pzCenter(g);
      });
    });
    sec.querySelectorAll("[data-copy-text]").forEach(function (b) {
      b.addEventListener("click", function () {
        var t = document.getElementById(b.getAttribute("data-copy-text"));
        if (!t) return;
        var done = function () { var o = b.textContent; b.textContent = "Copied"; setTimeout(function () { b.textContent = o; }, 1500); };
        if (navigator.clipboard) navigator.clipboard.writeText(t.value).then(done);
        else { t.hidden = false; t.select(); document.execCommand("copy"); t.hidden = true; done(); }
      });
    });
    sec.querySelectorAll("[data-pick-node]").forEach(function (a) {
      a.addEventListener("click", function (e) { e.preventDefault(); show(a.getAttribute("data-pick-node")); });
    });
  });
})();

// Trace, one action at a time (#329): the picker swaps the steps and the diagram, Previous and Next
// walk the steps, a step highlights its numbered box and a click on a box selects its step.
// Without JS every action lists its steps and the first diagram shows. DOM calls only.
(function () {
  "use strict";
  document.querySelectorAll("[data-trace-actions]").forEach(function (root) {
    var pick = root.querySelector("[data-action-pick]");
    var lists = root.querySelectorAll("[data-action-steps]");
    var panels = root.querySelectorAll("[data-step-panel]");
    var fig = root.querySelector("figure.trace-diagram");
    var stage = null, cur = 0, step = 1;
    root.classList.add("js");
    function count() { return root.querySelectorAll('[data-action-steps="' + cur + '"] .ts-step').length; }
    function svg() { return fig.querySelector("svg"); }
    function paint() {
      var n = count();
      lists.forEach(function (l) { l.hidden = l.getAttribute("data-action-steps") !== String(cur); });
      root.querySelectorAll(".ts-step").forEach(function (b) {
        var on = b.parentNode.parentNode.parentNode.getAttribute("data-action-steps") === String(cur) && +b.getAttribute("data-step") === step;
        b.classList.toggle("sel", on);
        if (on) b.setAttribute("aria-current", "step"); else b.removeAttribute("aria-current");
      });
      panels.forEach(function (p) {
        p.hidden = !(p.getAttribute("data-action-panel") === String(cur) && +p.getAttribute("data-step-panel") === step);
      });
      var sv = svg();
      if (sv) {
        sv.querySelectorAll(".shape.sel").forEach(function (g) { g.classList.remove("sel"); });
        var badge = sv.querySelector('.step-badge[data-step="' + step + '"]');
        if (badge) badge.parentNode.classList.add("sel");
      }
      var prev = root.querySelector("[data-step-prev]"), next = root.querySelector("[data-step-next]");
      prev.disabled = step <= 1; next.disabled = step >= n;
    }
    function setStep(n) { step = Math.max(1, Math.min(count(), n)); paint(); }
    function setAction(i) {
      cur = i; step = 1;
      swap(i);
      paint();
    }
    var first = null;
    function swap(i) {
      var host = fig.querySelector(".pz-stage") || fig;
      var old = svg();
      if (!first && old) first = old;   // action 0 is the svg that came with the page
      var next = i === 0 ? first : null;
      if (!next) {
        var t = root.querySelector('template[data-action-diagram="' + i + '"]');
        if (!t) return;
        next = document.importNode(t.content.firstElementChild, true);
      }
      if (old && old !== next) host.replaceChild(next, old);
      if (fig.pzFit) fig.pzFit();
    }
    if (pick) pick.addEventListener("change", function () { setAction(+pick.value); });
    root.querySelector("[data-step-prev]").addEventListener("click", function () { setStep(step - 1); });
    root.querySelector("[data-step-next]").addEventListener("click", function () { setStep(step + 1); });
    root.addEventListener("click", function (e) {
      var t = e.target;
      var b = t.closest && t.closest(".ts-step");
      if (b) { setStep(+b.getAttribute("data-step")); return; }
      var go = t.closest && t.closest("[data-step-go]");
      if (go) { e.preventDefault(); setStep(+go.getAttribute("data-step-go")); return; }
      var shape = t.closest && t.closest("figure.trace-diagram .shape");
      if (shape) {
        var bd = shape.querySelector(".step-badge");
        if (bd) setStep(+bd.getAttribute("data-step"));
      }
    });
    root.addEventListener("keydown", function (e) {
      var shape = e.target.closest && e.target.closest("figure.trace-diagram .shape");
      if (shape && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); shape.dispatchEvent(new MouseEvent("click", {bubbles: true})); }
    });
    var copy = root.querySelector("[data-copy-steps]");
    if (copy) copy.addEventListener("click", function () {
      var src = document.getElementById("trace-copy-" + root.getAttribute("data-slug") + "-" + cur);
      if (!src) return;
      var done = function () { var o = copy.textContent; copy.textContent = "Copied"; setTimeout(function () { copy.textContent = o; }, 1500); };
      if (navigator.clipboard) navigator.clipboard.writeText(src.value).then(done);
      else { src.hidden = false; src.select(); document.execCommand("copy"); src.hidden = true; done(); }
    });
    // Phone: the steps come first and the diagram sits behind a button.
    var phone = window.matchMedia && window.matchMedia("(max-width: 600px)");
    var viewer = root.querySelector(".trace-viewer");
    var tog = document.createElement("button");
    tog.type = "button"; tog.className = "btn tv-toggle"; tog.textContent = "Show the diagram";
    tog.setAttribute("aria-expanded", "false");
    viewer.parentNode.insertBefore(tog, viewer);
    function layout() {
      var small = phone && phone.matches;
      tog.hidden = !small;
      viewer.hidden = small && tog.getAttribute("aria-expanded") !== "true";
      if (!viewer.hidden && fig.pzFit) fig.pzFit();
    }
    tog.addEventListener("click", function () {
      var open = tog.getAttribute("aria-expanded") === "true";
      tog.setAttribute("aria-expanded", open ? "false" : "true");
      tog.textContent = open ? "Show the diagram" : "Hide the diagram";
      layout();
    });
    if (phone && phone.addEventListener) phone.addEventListener("change", layout);
    layout();
    setAction(0);
    if (pick) pick.value = "0";
  });
})();

// Findings page (#181): filters, expand, and Confirm/Dismiss without reload.
// Without JS every row is expanded and the buttons are plain forms.
(function () {
  "use strict";
  var page = document.querySelector("[data-findings-page]");
  if (!page) return;
  var rows = [].slice.call(page.querySelectorAll(".finding-row"));
  var state = {status: "new", kind: "", feature: ""};
  function apply() {
    var shown = 0;
    rows.forEach(function (r) {
      var ok = r.getAttribute("data-status") === state.status &&
        (!state.kind || r.getAttribute("data-kind") === state.kind) &&
        (!state.feature || r.getAttribute("data-feature") === state.feature);
      r.hidden = !ok; if (ok) shown++;
    });
    var s = page.querySelector("[data-showing]");
    if (s) s.textContent = "Showing " + shown + " of " + rows.length + ".";
  }
  function counts() {
    ["new", "confirmed"].forEach(function (k) {
      var el = page.querySelector('[data-count="' + k + '"]');
      if (el) el.textContent = rows.filter(function (r) { return r.getAttribute("data-status") === k; }).length;
    });
  }
  function chip(sel, attr, key, toggle) {
    page.querySelectorAll(sel).forEach(function (b) {
      b.addEventListener("click", function () {
        var v = b.getAttribute(attr);
        state[key] = toggle && state[key] === v ? "" : v;
        page.querySelectorAll(sel).forEach(function (o) {
          o.classList.toggle("filter-chip--active", state[key] === o.getAttribute(attr));
          o.setAttribute("aria-pressed", state[key] === o.getAttribute(attr) ? "true" : "false");
        });
        apply();
      });
    });
  }
  chip("[data-filter-status]", "data-filter-status", "status", false);
  chip("[data-filter-kind]", "data-filter-kind", "kind", true);
  var sel = page.querySelector("[data-filter-feature]");
  if (sel) sel.addEventListener("change", function () { state.feature = sel.value; apply(); });
  var LABEL = {confirmed: "Confirmed", dismissed: "Dismissed"};
  page.classList.add("js");
  function setOpen(r, open) {
    r.classList.toggle("is-collapsed", !open);
    var t = r.querySelector("[data-finding-toggle]");
    if (t) t.setAttribute("aria-expanded", open ? "true" : "false");
  }
  rows.forEach(function (r, i) {
    setOpen(r, i === 0);
    r.querySelector("[data-finding-toggle]").addEventListener("click", function () {
      setOpen(r, r.classList.contains("is-collapsed"));
    });
    var err = r.querySelector(".finding-error");
    r.querySelectorAll("form[data-finding-action]").forEach(function (f) {
      // Post into a hidden frame: the JSON reply updates the row, the page never reloads.
      var fr = page.querySelector("iframe[name=finding-sink]");
      if (!fr) {
        fr = document.createElement("iframe"); fr.name = "finding-sink"; fr.hidden = true;
        fr.title = "Saving"; page.appendChild(fr);
      }
      f.target = "finding-sink";
      f.addEventListener("submit", function () {
        var redirect = f.querySelector("input[name=redirect]");
        if (redirect) redirect.disabled = true;  // ask for JSON, not the 303 back to the page
        if (err) err.hidden = true;
        fr.onload = function () {
          var j = null;
          try { j = JSON.parse(fr.contentDocument.body.textContent); } catch (e2) { j = null; }
          if (redirect) redirect.disabled = false;
          if (!j || !j.ok) {
            if (err) { err.textContent = "Could not save this change. Try again."; err.hidden = false; }
            return;
          }
          r.setAttribute("data-status", j.status);
          var bd = r.querySelector("[data-status-badge]");
          bd.textContent = LABEL[j.status] || ""; bd.hidden = !LABEL[j.status];
          bd.className = "badge badge-" + j.status;
          counts(); apply();
        };
      });
    });
  });
  apply();
})();

/* Resync panel: start in place, poll /resync/status, reload the site when the run finishes. */
(function () {
  var send = window.fetch.bind(window);
  var GLYPH = { done: "✓", running: "•", failed: "!", needs_login: "!" };
  var NOTE = { running: "running", done: "done", failed: "failed", needs_login: "needs login", skipped: "skipped" };
  document.querySelectorAll(".rs-form").forEach(function (form) {
    var timer = null;
    var start = form.querySelector("[data-start]");
    function paint(st) {
      (st.steps || []).forEach(function (s) {
        var li = form.querySelector('[data-step="' + s.key + '"]');
        if (!li) return;
        li.className = "rs-step rs-" + s.state;
        var mk = li.querySelector(".rs-mark");
        if (mk) mk.textContent = GLYPH[s.state] || li.getAttribute("data-n") || mk.textContent;
        li.querySelector(".rs-note").textContent = s.note || NOTE[s.state] || "";
      });
      var live = form.querySelector("[data-rs-status]");
      if (live) {
        var all = st.steps || [];
        var dn = all.filter(function (s) { return s.state === "done"; }).length;
        var bad = all.filter(function (s) { return s.state === "failed" || s.state === "needs_login"; }).length;
        live.textContent = !all.length ? "" : st.running ? "Running: " + dn + " of " + all.length + " steps done."
          : bad ? "Finished with " + bad + (bad === 1 ? " step" : " steps") + " needing attention."
          : dn ? "Finished: " + dn + " of " + all.length + " steps done." : "";
      }
      var any = Object.keys(st.signin || {})[0];
      var lab = form.querySelector("[data-signin-label]");
      if (any && lab) {
        lab.textContent = st.signin[any].label;
        var dot = form.querySelector("[data-signin-dot]");
        if (dot) dot.className = "rs-dot " + (st.signin[any].state === "needs_login" ? "rs-dot-bad" : "rs-dot-ok");
      }
    }
    function poll() {
      send("/resync/status", { headers: { Accept: "application/json" } })
        .then(function (r) { return r.json(); })
        .then(function (st) {
          paint(st);
          if (st.running) return;
          clearInterval(timer);
          if (start) { start.disabled = false; start.textContent = "Run again"; }
          var failed = (st.steps || []).some(function (s) { return s.state === "failed" || s.state === "needs_login"; });
          if (!failed) {
            var done = form.querySelector("[data-rs-status]");
            if (done) done.textContent = "Done. Reloading the pages with the new data.";
            setTimeout(function () { location.assign(location.href); }, 1500);
          }
        })
        .catch(function () {});
    }
    form.addEventListener("submit", function (e) {
      var btn = e.submitter;
      var isLogin = btn && btn.hasAttribute("data-login");
      e.preventDefault();
      var body = new URLSearchParams(new FormData(form)).toString();
      var url = isLogin ? btn.getAttribute("formaction") : form.getAttribute("action");
      send(url, { method: "POST", body: body, headers: { Accept: "application/json",
        "Content-Type": "application/x-www-form-urlencoded" } }).then(function () {
        if (isLogin) return;
        if (start) { start.disabled = true; start.textContent = "Running…"; }
        clearInterval(timer);
        timer = setInterval(poll, 1000);
        poll();
        var ol = form.querySelector(".rs-steps");
        if (ol && ol.scrollIntoView) ol.scrollIntoView({ block: "nearest" });
      });
    });
    if (location.protocol === "file:") return; // opened from disk: there is no server to ask
    send("/resync/status", { headers: { Accept: "application/json" } }).then(function (r) { return r.json(); })
      .then(function (st) { if (st.running) { timer = setInterval(poll, 1000); paint(st); } }).catch(function () {});
  });
})();

/* Screens page (#187): Desktop/Phone switch and filters toggle visibility only; no reload. */
(function () {
  var root = document.querySelector("[data-sc]");
  if (!root) return;
  var vp = "desktop", flt = "all";
  document.querySelectorAll("[data-sc-js]").forEach(function (n) { n.hidden = false; });
  document.querySelectorAll("[data-sc-nojs]").forEach(function (n) { n.hidden = true; });
  function apply() {
    root.querySelectorAll("[data-sc-grid]").forEach(function (g) { g.hidden = g.getAttribute("data-vp") !== vp; });
    root.querySelectorAll(".sc-card").forEach(function (c) {
      c.hidden = flt !== "all" && c.getAttribute("data-flag") !== flt;
    });
    var none = root.querySelector("[data-sc-none]");
    if (none) none.hidden = !!root.querySelector("[data-sc-grid]:not([hidden]) .sc-card:not([hidden])");
  }
  document.querySelectorAll("[data-sc-vp]").forEach(function (b) {
    b.addEventListener("click", function () {
      vp = b.getAttribute("data-sc-vp");
      document.querySelectorAll("[data-sc-vp]").forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      apply();
    });
  });
  document.querySelectorAll("[data-sc-filter]").forEach(function (b) {
    b.addEventListener("click", function () {
      flt = b.getAttribute("data-sc-filter");
      document.querySelectorAll("[data-sc-filter]").forEach(function (x) { x.classList.toggle("on", x === b); x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      apply();
    });
  });
  apply();
})();

/* Capture now: open the Resync panel and tick the capture checkbox when there is one. */
document.querySelectorAll("[data-capture]").forEach(function (a) {
  a.addEventListener("click", function () {
    var box = document.querySelector("#resync-panel [data-resync-capture]");
    if (box) box.checked = true;
  });
});

/* #208: "Write it" in the wiki sidebar posts to the local server (wiki stages for one feature), then reloads. */
document.querySelectorAll("button[data-write-wiki]").forEach(function (b) {
  b.addEventListener("click", function (ev) {
    var f = b.form;
    if (!f || !window.fetch) return;
    ev.preventDefault();
    b.disabled = true; b.textContent = "Writing…";
    fetch(f.getAttribute("action"), { method: "POST", headers: { "Accept": "application/json" } })
      .then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
      .then(function (x) {
        if (x.ok && x.d.ok) { location.href = x.d.id + ".html"; return; }
        b.disabled = false; b.textContent = "Write it";
        var li = b.closest("li"), m = li.querySelector(".ft-reason");
        if (m) m.textContent = "Could not write: " + ((x.d && x.d.note) || "see the server log");
      })
      .catch(function () { b.disabled = false; b.textContent = "Write it"; });
  });
});

/* #251: draft wiki pages post Confirm / Dismiss to the local server, then go back to the wiki index. */
document.querySelectorAll("button[data-draft-action]").forEach(function (b) {
  b.addEventListener("click", function (ev) {
    var f = b.form;
    if (!f || !window.fetch) return;
    ev.preventDefault();
    var label = b.textContent;
    b.disabled = true; b.textContent = "Saving…";
    fetch(f.getAttribute("action"), { method: "POST", headers: { "Accept": "application/json",
      "Content-Type": "application/x-www-form-urlencoded" }, body: new URLSearchParams(new FormData(f)).toString() })
      .then(function (r) { if (!r.ok) throw new Error(r.status); location.href = "index.html"; })
      .catch(function () { b.disabled = false; b.textContent = label; });
  });
});

/* #251: "On this page" highlights the section in view. */
(function () {
  var nav = document.querySelector("nav.on-this-page");
  if (!nav) return;
  var links = Array.prototype.slice.call(nav.querySelectorAll('a[href^="#"]'));
  var targets = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
  function mark(id) {
    links.forEach(function (a) {
      var on = a.getAttribute("href") === "#" + id;
      a.classList.toggle("nav-current", on);
      if (on) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
    });
  }
  function update() {
    var cur = null;
    targets.forEach(function (t) { if (t && t.getBoundingClientRect().top <= 120) cur = t; });
    if (!cur) cur = targets.filter(Boolean)[0];
    if (cur) mark(cur.id);
  }
  window.addEventListener("scroll", update, { passive: true });
  window.addEventListener("hashchange", update);
  update();
})();

// Pan and zoom viewer (#253): one viewer shared by the Map and Trace diagrams.
// Drag empty space or Space + drag to pan, Ctrl/Cmd + scroll or pinch to zoom, toolbar,
// F fits, arrow keys pan, minimap in the corner. Without JS the figure is a scrollable panel.
(function () {
  "use strict";
  var MIN = 0.1, MAX = 4;
  function el(tag, cls, txt) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (txt) e.textContent = txt;
    return e;
  }
  function init(fig) {
    var content = fig.firstElementChild;
    if (!content) return;
    var view = el("div", "pz-view"), stage = el("div", "pz-stage"), bar = el("div", "pz-bar");
    var mini = el("div", "pz-mini"), box = el("div", "pz-mini-box");
    view.tabIndex = 0;
    view.setAttribute("role", "group");
    view.setAttribute("aria-label", "Diagram viewer. Drag to pan, Ctrl or Cmd and scroll to zoom, F to fit.");
    while (fig.firstChild) stage.appendChild(fig.firstChild);
    var pct = el("span", "pz-pct", "100%");
    pct.setAttribute("aria-live", "polite");
    function btn(label, text, fn) {
      var b = el("button", "pz-btn", text);
      b.type = "button"; b.setAttribute("aria-label", label);
      b.addEventListener("click", function () { fn(); view.focus(); });
      bar.appendChild(b); return b;
    }
    var s = 1, x = 0, y = 0, cw = 1, ch = 1;
    function vw() { return view.clientWidth; }
    function vh() { return view.clientHeight; }
    function measure() {
      cw = stage.offsetWidth || 1; ch = stage.offsetHeight || 1;
    }
    function apply() {
      stage.style.transform = "translate(" + x + "px," + y + "px) scale(" + s + ")";
      pct.textContent = Math.round(s * 100) + "%";
      var k = mini.clientWidth / cw, kh = mini.clientHeight / ch;
      k = Math.min(k, kh);
      box.style.left = Math.max(0, -x / s * k) + "px";
      box.style.top = Math.max(0, -y / s * k) + "px";
      box.style.width = Math.min(mini.clientWidth, vw() / s * k) + "px";
      box.style.height = Math.min(mini.clientHeight, vh() / s * k) + "px";
      mini.hidden = (cw * s <= vw() && ch * s <= vh());
    }
    function zoomAt(f, px, py) {
      touched = true;
      var n = Math.max(MIN, Math.min(MAX, s * f));
      x = px - (px - x) * (n / s); y = py - (py - y) * (n / s); s = n; apply();
    }
    function center() { x = (vw() - cw * s) / 2; y = Math.max(0, (vh() - ch * s) / 2); }
    // #320: two layouts are drawn (wide = three columns, tall = two). Fit shows whichever fills more
    // of the panel, opens at 80% to 150% (top left, pannable, if 80% still does not fit) and is
    // centred. It refits on resize until the user zooms or pans.
    var FIT_MIN = 0.8, FIT_MAX = 1.5, touched = false;
    var holder = stage.querySelector("[data-wide-layout]");
    if (holder) {   // the wide layout ships as escaped markup so a page without JS holds one svg
      var doc = new DOMParser().parseFromString(holder.getAttribute("data-wide-layout"), "text/html");
      var wide = doc.body.firstElementChild;
      if (wide) holder.parentNode.insertBefore(document.importNode(wide, true), holder);
      holder.parentNode.removeChild(holder);
    }
    var layouts = Array.prototype.slice.call(stage.querySelectorAll("svg[data-layout]"));
    function show(o, on) { if (on) o.removeAttribute("hidden"); else o.setAttribute("hidden", ""); }
    function pick() {
      if (layouts.length < 2) return null;
      var best = null, bestCover = -1;
      layouts.forEach(function (l) {
        layouts.forEach(function (o) { show(o, o === l); });
        measure();
        var k = Math.max(FIT_MIN, Math.min(FIT_MAX, (vw() - 16) / cw, (vh() - 16) / ch));
        var cover = Math.min(cw * k, vw()) * Math.min(ch * k, vh());
        if (cover > bestCover) { bestCover = cover; best = l; }
      });
      layouts.forEach(function (o) { show(o, o === best); });
      return best;
    }
    function fit() {
      touched = false;
      if (layouts.length) fig.style.height = "";   // measure against the default panel height
      pick(); measure();
      var k = Math.min((vw() - 16) / cw, (vh() - 16) / ch);
      if (layouts.length) {
        s = Math.max(FIT_MIN, Math.min(FIT_MAX, k));
      } else s = Math.max(MIN, Math.min(1, k));
      if (layouts.length && ch * s + 16 < vh()) {   // a drawing shorter than its panel: trim the panel to it
        fig.style.height = Math.max(420, Math.ceil(ch * s + 16)) + "px";
      }
      if (layouts.length && k < FIT_MIN) { x = 8; y = 8; apply(); return; }   // 80% still too big: top left, pan
      center(); apply();
    }
    function one() { touched = true; measure(); s = 1; x = 0; y = 0; apply(); }
    btn("Zoom out", "−", function () { zoomAt(1 / 1.25, vw() / 2, vh() / 2); });
    bar.appendChild(pct);
    btn("Zoom in", "+", function () { zoomAt(1.25, vw() / 2, vh() / 2); });
    btn("Fit to view", "Fit", fit);
    btn("Actual size", "100%", one);
    mini.appendChild(box);
    view.appendChild(stage); view.appendChild(bar); view.appendChild(mini);
    fig.appendChild(view);
    fig.classList.add("pz");

    var space = false, drag = null, moved = false;
    view.addEventListener("keydown", function (e) {
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      var k = e.key, step = 60, h = true;
      if (k === " ") { space = true; view.classList.add("pz-space"); }
      else if (k === "f" || k === "F") fit();
      else if (k === "+" || k === "=") zoomAt(1.25, vw() / 2, vh() / 2);
      else if (k === "-") zoomAt(1 / 1.25, vw() / 2, vh() / 2);
      else if (k === "ArrowLeft") { touched = true; x += step; apply(); }
      else if (k === "ArrowRight") { touched = true; x -= step; apply(); }
      else if (k === "ArrowUp") { touched = true; y += step; apply(); }
      else if (k === "ArrowDown") { touched = true; y -= step; apply(); }
      else h = false;
      if (h) e.preventDefault();
    });
    view.addEventListener("keyup", function (e) {
      if (e.key === " ") { space = false; view.classList.remove("pz-space"); }
    });
    view.addEventListener("blur", function () { space = false; view.classList.remove("pz-space"); });
    view.addEventListener("wheel", function (e) {
      if (!(e.ctrlKey || e.metaKey)) return; // plain scroll keeps scrolling the page
      e.preventDefault();
      var r = view.getBoundingClientRect();
      zoomAt(Math.exp(-e.deltaY * 0.01), e.clientX - r.left, e.clientY - r.top);
    }, {passive: false});
    var pts = {}, pinch = 0;
    function dist() {
      var p = Object.keys(pts).map(function (k) { return pts[k]; });
      return Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y);
    }
    view.addEventListener("pointerdown", function (e) {
      if (e.target.closest(".pz-bar, .pz-mini")) return;
      pts[e.pointerId] = {x: e.clientX, y: e.clientY};
      if (Object.keys(pts).length === 2) { pinch = dist(); drag = null; return; }
      var onNode = e.target.closest(".mp-box, .node-link, .shape, a, button");
      if (onNode && !space) return;
      drag = {x: e.clientX, y: e.clientY, ox: x, oy: y}; moved = false;
      view.classList.add("pz-drag");
      try { view.setPointerCapture(e.pointerId); } catch (_) {}
      e.preventDefault(); view.focus();
    });
    view.addEventListener("pointermove", function (e) {
      if (pts[e.pointerId]) pts[e.pointerId] = {x: e.clientX, y: e.clientY};
      if (Object.keys(pts).length === 2 && pinch) {
        var d = dist(), r = view.getBoundingClientRect(), p = Object.keys(pts).map(function (k) { return pts[k]; });
        zoomAt(d / pinch, (p[0].x + p[1].x) / 2 - r.left, (p[0].y + p[1].y) / 2 - r.top);
        pinch = d; return;
      }
      if (!drag) return;
      var dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) moved = true;
      touched = true; x = drag.ox + dx; y = drag.oy + dy; apply();
    });
    function up(e) {
      delete pts[e.pointerId]; pinch = 0;
      if (drag) { drag = null; view.classList.remove("pz-drag"); }
    }
    view.addEventListener("pointerup", up);
    view.addEventListener("pointercancel", up);
    view.addEventListener("click", function (e) {
      if (moved) { e.preventDefault(); e.stopPropagation(); moved = false; }
    }, true);
    mini.addEventListener("pointerdown", function (e) {
      e.preventDefault();
      var r = mini.getBoundingClientRect(), k = Math.min(mini.clientWidth / cw, mini.clientHeight / ch);
      touched = true;
      x = vw() / 2 - ((e.clientX - r.left) / k) * s;
      y = vh() / 2 - ((e.clientY - r.top) / k) * s; apply();
    });
    window.addEventListener("resize", function () { if (touched || !vw()) apply(); else fit(); });
    if (window.ResizeObserver) new ResizeObserver(function () { if (!touched && vw()) fit(); }).observe(view);
    // Centre a diagram element in the view at a readable zoom (#255).
    fig.pzFit = function () { touched = false; if (vw()) fit(); };
    fig.pzCenter = function (node) {
      measure();
      if (s < 1) s = 1;
      var sr = stage.getBoundingClientRect(), nr = node.getBoundingClientRect();
      var cx = (nr.left - sr.left + nr.width / 2) / (stage.getBoundingClientRect().width / cw || 1);
      var cy = (nr.top - sr.top + nr.height / 2) / (stage.getBoundingClientRect().height / ch || 1);
      x = vw() / 2 - cx * s; y = vh() / 2 - cy * s; apply();
    };
    // A feature section can start hidden; fit the first time it has a size.
    if (view.clientWidth) fit();
    else if (window.ResizeObserver) {
      var ro = new ResizeObserver(function () {
        if (view.clientWidth) { ro.disconnect(); fit(); }
      });
      ro.observe(view);
    }
  }
  document.querySelectorAll("figure.mp-diagram, figure.trace-diagram").forEach(init);
})();

// Option 6 diagrams (#266): a file box with more than ten functions starts collapsed; "+N more" opens it.
(function () {
  "use strict";
  document.querySelectorAll("figure.mp-diagram svg, figure.trace-diagram svg").forEach(function (svg) {
    svg.classList.add("js");
    svg.querySelectorAll(".module[data-more]").forEach(function (m) {
      m.classList.add("collapsed");
      var b = m.querySelector(".more");
      if (!b) return;
      function open() { m.classList.remove("collapsed"); }
      b.addEventListener("click", open);
      b.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") open(); });
    });
  });
})();

// Outline view (#267): the outline HTML is the no-JS default; JS reveals the SVG (default at
// widths above 600 px) and adds an Outline toggle next to Fit. The choice persists per page.
(function () {
  "use strict";
  var KEY = "lookout.diagram.view:" + location.pathname;
  function stored() { try { return localStorage.getItem(KEY); } catch (_) { return null; } }
  function save(v) { try { localStorage.setItem(KEY, v); } catch (_) {} }
  function init(dg) {
    var fig = dg.querySelector("figure");
    if (!fig) return;
    var pref = stored();
    var phone = window.matchMedia && window.matchMedia("(max-width: 600px)").matches;
    var outline = pref ? pref === "outline" : phone;
    var btn = document.createElement("button");
    btn.type = "button"; btn.className = "pz-btn dg-toggle"; btn.textContent = "Outline";
    var sw = null;
    if (phone && dg.hasAttribute("data-ref")) {   // map.phone-switch: List / Diagram
      sw = document.createElement("div"); sw.className = "dg-switch"; sw.setAttribute("data-ref", "map.phone-switch");
      ["List", "Diagram"].forEach(function (t) {
        var b = document.createElement("button"); b.type = "button"; b.textContent = t;
        b.addEventListener("click", function () { outline = t === "List"; save(outline ? "outline" : "diagram"); show(); });
        sw.appendChild(b);
      });
      dg.parentNode.insertBefore(sw, dg);
    }
    function place() {   // next to Fit when the diagram shows; on top of the cards in outline
      var bar = fig.querySelector(".pz-bar");
      if (!outline && bar) {
        var fit = bar.querySelectorAll(".pz-btn")[2];
        bar.insertBefore(btn, fit ? fit.nextSibling : null); btn.classList.remove("dg-solo");
      } else { btn.classList.add("dg-solo"); dg.insertBefore(btn, dg.firstChild); }
    }
    function show() {
      dg.classList.toggle("dg-svg", !outline);
      place();
      if (sw) {
        sw.querySelectorAll("button").forEach(function (b) {
          b.setAttribute("aria-pressed", (b.textContent === "List") === outline ? "true" : "false");
        });
        btn.hidden = true;
      }
      btn.setAttribute("aria-pressed", outline ? "true" : "false");
      btn.title = outline ? "Show the diagram" : "Show the outline";
      if (!outline) window.dispatchEvent(new Event("resize"));
    }
    btn.addEventListener("click", function () { outline = !outline; save(outline ? "outline" : "diagram"); show(); });
    show();
  }
  document.querySelectorAll("[data-dg]").forEach(init);
})();

// Glossary (#294): first use of each project term on a page gets a dotted underline; the
// definition shows on hover, keyboard focus and tap. Terms come from <project>/glossary.json.
(function () {
  var form = document.querySelector("form.shell-search[data-glossary]");
  var root = document.querySelector("main.content .inner");
  if (!form || !root || document.querySelector(".gl-list")) return;
  window.lookoutJSON(form.getAttribute("data-glossary")).then(function (terms) {
    var prefix = form.getAttribute("data-prefix") || "";
    var SKIP = /^(A|CODE|PRE|H1|H2|H3|H4|H5|H6|FORM|BUTTON|INPUT|TEXTAREA|SCRIPT|STYLE|SVG|SELECT|ABBR)$/i;
    var tip = document.createElement("div");
    tip.className = "gl-tip"; tip.setAttribute("role", "tooltip"); tip.id = "gl-tip"; tip.hidden = true;
    document.body.appendChild(tip);
    function esc(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
    function show(el) {
      tip.textContent = el.getAttribute("data-def") + (el.getAttribute("data-status") === "suggested" ? " (not confirmed)" : "");
      var src = el.getAttribute("data-src");
      if (src) {
        tip.appendChild(document.createTextNode(" "));
        var h = el.getAttribute("data-href");
        var n = document.createElement(h ? "a" : "span");
        if (h) n.href = prefix + h;
        n.textContent = src; tip.appendChild(n);
      }
      tip.hidden = false;
      var r = el.getBoundingClientRect();
      tip.style.top = (window.scrollY + r.bottom + 4) + "px";
      tip.style.left = Math.max(8, Math.min(window.scrollX + r.left, window.scrollX + document.documentElement.clientWidth - 320)) + "px";
      el.setAttribute("aria-describedby", "gl-tip");
    }
    function hide(el) { tip.hidden = true; if (el) el.removeAttribute("aria-describedby"); }
    terms.sort(function (a, b) { return b.t.length - a.t.length; });
    var done = {};
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (n) {
        for (var p = n.parentNode; p && p !== root; p = p.parentNode) if (SKIP.test(p.nodeName) || (p.classList && p.classList.contains("gl-term"))) return NodeFilter.FILTER_REJECT;
        return n.nodeValue.trim() ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
      }
    });
    var nodes = [], n;
    while ((n = walker.nextNode())) nodes.push(n);
    nodes.forEach(function (node) {
      terms.forEach(function (t) {
        if (done[t.t] || !node.parentNode) return;
        var abbr = /^[A-Z][A-Z0-9]+$/.test(t.t);
        var m = new RegExp("(^|[^\\w-])(" + esc(t.t) + ")(?![\\w-])", abbr ? "" : "i").exec(node.nodeValue);
        if (!m) return;
        done[t.t] = true;
        var at = m.index + m[1].length;
        var rest = node.splitText(at);
        var after = rest.splitText(m[2].length);
        var span = document.createElement("span");
        span.className = "gl-term"; span.tabIndex = 0;
        span.setAttribute("data-def", t.d); span.setAttribute("data-status", t.s);
        span.setAttribute("data-src", t.src || ""); span.setAttribute("data-href", t.h || "");
        rest.parentNode.replaceChild(span, rest); span.appendChild(rest);
        span.addEventListener("mouseenter", function () { show(span); });
        span.addEventListener("mouseleave", function () { hide(span); });
        span.addEventListener("focus", function () { show(span); });
        span.addEventListener("blur", function () { hide(span); });
        span.addEventListener("click", function () { tip.hidden ? show(span) : hide(span); });
        node = after;
      });
    });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") hide(); });
  }).catch(function () {});
})();

// Selected panel (#322): beside the diagram from 1600 px, a closed overlay below that. A click on a
// box shows its panel (Map) or opens it (Trace has its own swap); Escape and Close shut it.
(function () {
  "use strict";
  var wide = window.matchMedia ? window.matchMedia("(min-width: 1600px)") : {matches: true};
  document.querySelectorAll(".tp").forEach(function (aside) {
    if (aside.parentNode.hasAttribute("data-trace-actions")) return;   // Trace has its own step panel (#329)
    var host = aside.parentNode, onMap = host.hasAttribute("data-panel-host");
    var panels = aside.querySelectorAll("[data-panel-node]");
    var close = aside.querySelector(".tp-close");
    host.classList.add("tp-js");
    function open(on) {
      host.classList.toggle("tp-open", on);
      if (close) close.hidden = !on || wide.matches;
    }
    function pick(id) {
      var hit = false;
      panels.forEach(function (p) { if (p.getAttribute("data-panel-node") === id) hit = true; });
      if (!hit) return false;
      panels.forEach(function (p) { p.hidden = p.getAttribute("data-panel-node") !== id; });
      host.querySelectorAll("svg .shape").forEach(function (n) {
        n.classList.toggle("sel", n.getAttribute("data-id") === id);
      });
      return true;
    }
    if (onMap) {
      host.querySelectorAll("svg").forEach(function (svg) {
        svg.addEventListener("click", function (e) {
          var b = e.target && e.target.closest ? e.target.closest(".shape") : null;
          if (b && pick(b.getAttribute("data-id"))) open(true);
        });
      });
      aside.querySelectorAll("[data-pick-node]").forEach(function (a) {
        a.addEventListener("click", function (e) { e.preventDefault(); pick(a.getAttribute("data-pick-node")); });
      });
    } else {
      host.addEventListener("click", function (e) {
        if (e.target.closest && e.target.closest(".tp")) return;
        if (e.target.closest && e.target.closest("svg .shape, .node-link, [data-tree-node]")) open(true);
      });
    }
    if (close) close.addEventListener("click", function () { open(false); });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && host.classList.contains("tp-open")) open(false);
    });
    if (wide.addEventListener) wide.addEventListener("change", function () { open(host.classList.contains("tp-open")); });
  });
})();

/* Sort names (#326): one name at a time, keys 1/2/3 then Enter, Undo after every answer. Text only. */
(function () {
  "use strict";
  var root = document.querySelector(".sort[data-project]");
  if (!root || !root.querySelector(".sort-item")) return;
  var proj = root.getAttribute("data-project");
  var doc = document, toast = null, timer = null;
  doc.documentElement.classList.add("js");
  var items = Array.prototype.slice.call(root.querySelectorAll(".sort-item"));
  var skipped = {}, cur = null, total = items.length;
  var left = root.querySelector("[data-left]"), feats = root.querySelector("[data-feats]"), hid = root.querySelector("[data-hidden]");
  var prog = root.querySelector("progress"), empty = root.querySelector(".sort-empty");

  function pending() { return items.filter(function (i) { return !i.hasAttribute("data-done"); }); }
  function pileCount(slug, d) {
    var a = root.querySelector('.sort-pile[data-panel="' + slug + '"] .n');
    if (a) a.textContent = Math.max(0, parseInt(a.textContent, 10) + d);
  }
  function pileOf(i) { return i.getAttribute("data-pile"); }
  var panels = Array.prototype.slice.call(root.querySelectorAll(".sort-panel"));
  function showPanel(pn) {
    cur = null;
    items.forEach(function (i) { i.classList.remove("cur"); });
    panels.forEach(function (x) { x.classList.toggle("cur", x === pn); });
    root.querySelectorAll(".sort-pile").forEach(function (p) {
      p.classList.toggle("on", p.getAttribute("data-panel") === pn.getAttribute("data-slug"));
    });
    if (empty) empty.hidden = true;
  }
  function show(item) {
    cur = item;
    panels.forEach(function (x) { x.classList.remove("cur"); });
    items.forEach(function (i) { i.classList.toggle("cur", i === item); });
    var rest = pending();
    if (empty) empty.hidden = !!item;
    if (!item) return;
    var same = rest.filter(function (i) { return pileOf(i) === pileOf(item); });
    item.querySelector("[data-pos]").textContent = (same.indexOf(item) + 1) + " of " + same.length + " in this pile";
    root.querySelectorAll(".sort-pile").forEach(function (p) {
      p.classList.toggle("on", p.getAttribute("href") === "#n-" + same[0].getAttribute("data-id"));
    });
  }
  function next(from) {
    var rest = pending(), i = rest.indexOf(from);
    var order = rest.slice(i + 1).concat(rest.slice(0, i + 1)).filter(function (x) { return x !== from || rest.length === 1; });
    var fresh = order.filter(function (x) { return !skipped[x.id]; });
    return (fresh[0] || order[0]) || null;
  }
  function say(msg, undo) {
    if (toast) toast.remove();
    clearTimeout(timer);
    toast = doc.createElement("div");
    toast.className = "sort-toast"; toast.setAttribute("role", "status"); toast.setAttribute("data-ref", "sort.undo");
    var t = doc.createElement("span"); t.textContent = msg; toast.appendChild(t);
    if (undo) {
      var b = doc.createElement("button"); b.type = "button"; b.textContent = "Undo";
      b.addEventListener("click", undo); toast.appendChild(b);
    }
    doc.body.appendChild(toast);
    timer = setTimeout(function () { if (toast) { toast.remove(); toast = null; } }, 15000);
  }
  function send(action, params) { return window.lookoutReviewPost(proj, action, new URLSearchParams(params)); }
  function counts(c) {
    if (!c) return;
    if (left) left.textContent = pending().length;
    if (feats) feats.textContent = c.confirmed;
    if (hid) hid.textContent = c.hidden;
    if (prog) { prog.value = c.confirmed; }
  }
  function answer(item, form) {
    var a = form.querySelector("input[name=answer]:checked");
    if (!a) { say("Choose what this is first."); return; }
    var id = item.getAttribute("data-id"), name = item.querySelector("[data-name]").textContent;
    var params = { id: id, answer: a.value };
    if (a.value === "part") {
      var sel = form.querySelector("select[name=into]");
      if (!sel || !sel.value) { say("Pick the feature it belongs to."); return; }
      params.into = sel.value;
    }
    var intoName = a.value === "part" ? form.querySelector("select[name=into]").selectedOptions[0].textContent : "";
    send("answer", params).then(function (d) {
      item.setAttribute("data-done", "1");
      var nx = next(item);
      var msg = a.value === "own" ? name + " is now a feature of its own" :
        a.value === "part" ? name + " is now part of " + intoName : name + " is hidden";
      counts(d.counts);
      show(nx);
      say(msg, function () {
        send("undo", { id: id, chunk: d.undo }).then(function (u) {
          item.removeAttribute("data-done"); delete skipped[item.id];
          counts(u.counts); show(item); say("Undone: " + name + " is back");
        }).catch(function (e) { say("Undo failed: " + e.message); });
      });
    }).catch(function (e) { say("Failed: " + e.message); });
  }
  items.forEach(function (item) {
    var form = item.querySelector(".sort-form");
    form.addEventListener("submit", function (e) { e.preventDefault(); answer(item, form); });
    item.querySelector(".sort-skip").addEventListener("click", function () {
      skipped[item.id] = 1; var nx = next(item); if (nx) show(nx);
    });
    var rf = item.querySelector(".sort-rename-form"), det = item.querySelector(".sort-rename");
    rf.addEventListener("reset", function () { setTimeout(function () { det.open = false; }, 0); });
    rf.addEventListener("submit", function (e) {
      e.preventDefault();
      var v = rf.querySelector("input[name=label]").value.trim();
      if (!v) return;
      var old = item.querySelector("[data-name]").textContent;
      send("rename", { id: item.getAttribute("data-id"), label: v }).then(function (d) {
        item.querySelector("[data-name]").textContent = d.label; det.open = false;
        say("Name changed to " + d.label, function () {
          send("rename", { id: item.getAttribute("data-id"), label: old }).then(function () {
            item.querySelector("[data-name]").textContent = old;
            rf.querySelector("input[name=label]").value = old; say("Name is back to " + old);
          });
        });
      }).catch(function (e2) { say("Failed: " + e2.message); });
    });
  });
  function bringBack(pn, ids, rowIds) {
    ids.forEach(function (i) { var it = itemOf(i); if (it) it.removeAttribute("data-done"); });
    (rowIds || ids).forEach(function (i) {
      pn.querySelectorAll('.sort-row, .sort-twice').forEach(function (r) {
        var c = r.querySelector("input[name=id]");
        if ((c && c.value === i) || r.getAttribute("data-id") === i) r.hidden = false;
      });
    });
    var c2 = root.querySelector('.sort-pile[data-panel="' + pn.getAttribute("data-slug") + '"] .n');
    if (c2) c2.textContent = pn.querySelectorAll(".sort-row:not([hidden]), .sort-twice:not([hidden])").length;
    var btn = pn.querySelector("[data-hide]");
    if (btn) { btn.hidden = false; btn.textContent = "Hide these " + pn.querySelectorAll(".sort-row:not([hidden])").length; }
  }
  function itemOf(id) { return doc.getElementById("n-" + id); }
  function dropRow(row, panel, id) {
    var it = itemOf(id); if (it) it.setAttribute("data-done", "1");
    if (row) row.hidden = true;
    var n = panel.querySelectorAll(".sort-row:not([hidden]), .sort-twice:not([hidden])").length;
    var c = root.querySelector('.sort-pile[data-panel="' + panel.getAttribute("data-slug") + '"] .n');
    if (c) c.textContent = n;
  }
  panels.forEach(function (pn) {
    var f = pn.querySelector(".sort-pile-form");
    if (f) f.addEventListener("submit", function (e) {
      e.preventDefault();
      var ids = Array.prototype.slice.call(f.querySelectorAll("input[name=id]:checked")).map(function (c) { return c.value; });
      if (!ids.length) { say("Tick at least one name first."); return; }
      var body = new URLSearchParams(); body.set("action", "dismiss");
      ids.forEach(function (i) { body.append("id", i); });
      window.lookoutReviewPost(proj, "batch", body).then(function (d) {
        var rows = ids.map(function (i) { var c = f.querySelector('input[value="' + i + '"]'); return [i, c && c.closest(".sort-row")]; });
        rows.forEach(function (r) { dropRow(r[1], pn, r[0]); });
        counts(d.counts);
        var btn = f.querySelector("[data-hide]"), left2 = pn.querySelectorAll(".sort-row:not([hidden])").length;
        btn.textContent = "Hide these " + left2; if (!left2) btn.hidden = true;
        say(ids.length + " names are hidden", function () {
          var u = new URLSearchParams(); u.set("action", "undo"); u.set("chunk", d.undo);
          window.lookoutReviewPost(proj, "batch", u).then(function (r2) {
            bringBack(pn, ids);
            counts(r2.counts); say("Undone: " + ids.length + " names are back");
          }).catch(function (e2) { say("Undo failed: " + e2.message); });
        });
      }).catch(function (e3) { say("Failed: " + e3.message); });
    });
    pn.querySelectorAll(".sort-keep-form").forEach(function (kf) {
      kf.addEventListener("submit", function (e) {
        e.preventDefault();
        var id = kf.querySelector("input[name=id]").value, into = kf.querySelector("input[name=into]").value;
        var gone = kf.querySelector("button").getAttribute("data-gone");
        var nm = kf.querySelector("button").textContent.replace(/^Keep /, "");
        send("answer", { id: id, answer: "part", into: into }).then(function (d) {
          var row = kf.closest(".sort-twice"); var rid = row && row.getAttribute("data-id");
          dropRow(row, pn, id);
          pn.querySelectorAll(".sort-twice").forEach(function (r) {  // a pair listed both ways loses its other half
            if (r !== row && r.getAttribute("data-id") === into) { r.hidden = true; }
          });
          var pc = root.querySelector('.sort-pile[data-panel="' + pn.getAttribute("data-slug") + '"] .n');
          if (pc) pc.textContent = pn.querySelectorAll(".sort-twice:not([hidden])").length;
          counts(d.counts);
          say("Kept " + nm + ". The other name is now part of it", function () {
            send("undo", { id: id, chunk: d.undo }).then(function (u) {
              bringBack(pn, [id], [id, into]);
              counts(u.counts); say("Undone: " + nm + " is no longer kept over the other name");
            }).catch(function (e2) { say("Undo failed: " + e2.message); });
          });
        }).catch(function (e3) { say("Failed: " + e3.message); });
      });
    });
  });
  root.querySelectorAll(".sort-row a").forEach(function (a) {
    a.addEventListener("click", function (e) {
      e.preventDefault();
      var t = doc.getElementById((a.getAttribute("href") || "").slice(1));
      if (t) show(t);
    });
  });
  root.querySelectorAll(".sort-pile[data-panel]").forEach(function (p) {
    p.addEventListener("click", function (e) {
      e.preventDefault();
      var pn = doc.getElementById(p.getAttribute("data-panel")); if (pn) showPanel(pn);
    });
  });
  root.querySelectorAll(".sort-pile:not([data-panel])").forEach(function (p) {
    p.addEventListener("click", function (e) {
      e.preventDefault();
      var t = doc.getElementById((p.getAttribute("href") || "").slice(1));
      if (t && !t.hasAttribute("data-done")) show(t);
    });
  });
  doc.addEventListener("keydown", function (e) {
    var t = e.target;
    if (!cur || e.metaKey || e.ctrlKey || e.altKey) return;
    if (t && (/^(TEXTAREA|SELECT)$/.test(t.tagName) || (t.tagName === "INPUT" && t.type !== "radio") || t.isContentEditable)) return;
    var map = { "1": "own", "2": "part", "3": "hidden" };
    if (map[e.key]) {
      var r = cur.querySelector("input[name=answer][value=" + map[e.key] + "]");
      if (r) { r.checked = true; r.focus(); }
      e.preventDefault();
    } else if (e.key === "Enter" && !(t && t.tagName === "BUTTON")) {
      e.preventDefault(); answer(cur, cur.querySelector(".sort-form"));
    }
  });
  var h = location.hash && doc.getElementById(location.hash.slice(1));
  if (panels.length && !(h && h.classList && h.classList.contains("sort-item"))) showPanel(panels[0]);
  else show(h && h.classList && h.classList.contains("sort-item") ? h : items[0]);
})();
